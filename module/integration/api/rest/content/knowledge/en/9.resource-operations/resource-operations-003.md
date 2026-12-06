# Reading Non-Existent, Deleted, or Forbidden Resources

## 1. Problem: the same URI does not always return data

In a REST API, a client typically reads a resource using GET, or uses HEAD to retrieve only response metadata. However, a read request can encounter at least three situations:

1. **Non-existent resource:** never created, wrong ID, or no longer has a representation at the requested URI.
2. **Deleted resource:** previously existed but was soft-deleted, purged from the active system, or retired at that URI.
3. **Forbidden resource:** the resource may exist, but the caller is not permitted to know about or retrieve it.

All three cases can lead to **404 Not Found**, yet not every case should return 404. Under some API contracts, 410 Gone or 403 Forbidden describes the situation better. When authentication credentials are missing, 401 Unauthorized is normally the right response. The choice also depends on **resource visibility, authorization policy, and business semantics**.

**Running example:** an order service has the URI:

~~~http
GET /api/orders/7a3e3b4a-125c-4f6d-a30d-3d4ffad54a63 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

Here, an identifier in the URL **does not mean the caller is allowed to read it**. The API must verify identity, permission scope, and ownership/tenant relationship before deciding whether to return data or disclose deletion state.

**Lesson objective:** choose the right HTTP status when reading resources, protect hidden resources, handle deletion lifecycles, design consistent responses, and test in Java/Spring or equivalent technologies.

> **Principle:** 404 indicates that the server did not find a current representation **or is unwilling to disclose that one exists**; 410 is for cases where the server knows access to the target resource is no longer available and that condition is likely to be permanent; 401/403 describe authentication or permission issues under published policy.

## 2. Status codes to distinguish

| Code | Name | Meaning for read operations | When to choose |
|---|---|---|---|
| **200 OK** | Success | Client is authorized to read the current representation | Resource currently exists and is visible |
| **401 Unauthorized** | Missing valid authentication | Request requires authentication or token is invalid/expired | Endpoint requires authentication and client failed to provide it |
| **403 Forbidden** | Refused to authorize | Server understands request and refuses despite knowing identity/permissions | Refusal can be disclosed without risking existence disclosure |
| **404 Not Found** | Not found | No representation at URI, **or server chooses not to disclose existence** | Does not exist, hidden by tenant/permission, deleted without public history |
| **410 Gone** | No longer available | Target resource is no longer available, condition known to be likely permanent | Authorized caller is allowed to know the resource stopped existing at the URI |
| **304 Not Modified** | Unchanged | Used only on conditional requests when representation exists, is accessible, and validator matches | Valid conditional GET/HEAD with If-None-Match or If-Modified-Since |

**Crucial distinction:** 404 **does not assert** "this ID has never existed." Conversely, 410 can indirectly reveal that a resource previously existed at that URI; therefore, do not use 410 when the goal is hiding existence from unauthorized callers.

### 2.1. 404 Not Found under HTTP semantics

HTTP defines 404 for when the origin server **did not find a current representation for the target resource, or is not willing to disclose that one exists**. This code does not indicate whether the absence is temporary or permanent.

Example:

~~~http
GET /api/orders/does-not-exist HTTP/1.1
Host: api.example.test

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found"
}
~~~

The response above serves as a pattern for private resources. Cache-Control: no-store is **a data-protection policy choice for this API**, not a mandatory header on every 404.

### 2.2. 410 Gone: knowing the resource is gone and likely permanent

410 expresses that access to the target resource is no longer available at the origin server and that this condition **is likely to be permanent**. The server does not need to use 410 if it does not know how long the absence will last.

~~~http
GET /public/reports/legacy-2024 HTTP/1.1
Host: api.example.test

HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: public, max-age=60

{
  "type": "about:blank",
  "title": "Gone",
  "status": 410,
  "detail": "This report is no longer available"
}
~~~

This pattern suits **public** resources when the business explicitly announces a report has been retired. For private resources, check authorization before deciding whether to disclose "Gone."

410 **does not prove data was physically erased from all backups or archives**. The HTTP status indicates the resource is no longer served at the URI, while physical data retention/erasure is governed by separate lifecycle policies and legal obligations.

### 2.3. 401 and 403: authentication vs. authorization

- **401 Unauthorized:** despite its historical name "Unauthorized," this code relates to **authentication**. The server requires authentication credentials and must send at least one applicable challenge in the **WWW-Authenticate** header.
- **403 Forbidden:** the server understood the request and refuses to authorize it. If credentials were provided, the server considers them insufficient; resending **the same credentials** generally will not help. A 403 can also arise from other policies, not solely token scopes.

Example 401 when token is missing:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders-api"
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Unauthorized",
  "status": 401,
  "detail": "Valid authentication credentials are required"
}
~~~

Example 403 when authenticated but lacking scope to read orders:

~~~http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Forbidden",
  "status": 403,
  "detail": "Insufficient permissions to perform the request"
}
~~~

HTTP also allows an origin server to **use 404 instead of 403** when it wants to hide the existence of a forbidden resource. This policy must be consistent across gateway, application, and data-access layers.

## 3. Decision matrix for single-resource GET

Suppose endpoint GET /api/orders/{id} requires a Bearer token. The service enforces order-read scopes, and each order belongs to a tenant.

| Auth / permission state | Record state | Disclosure policy | Suggested code |
|---|---|---|---|
| No valid token | No record lookup needed | Endpoint requires authentication | **401** with WWW-Authenticate |
| Has token, lacks resource-type read permission | No record lookup needed | Endpoint permission rule may be disclosed | **403** |
| Has read permission, ID absent in allowed scope | Not found | No valid representation | **404** |
| Has read permission, ID belongs to another tenant | Record exists in another tenant | Do not disclose cross-tenant existence | **404**, identical message to absent ID |
| Has read permission, active record in own tenant | Record exists | Permitted to read | **200** |
| Has read permission, soft-deleted order without public deletion status | Tombstone or deleted flag exists | Hidden from standard read API | **404** |
| Has history-read permission, API publishes permanent retirement | Publishable tombstone exists | Allowed to disclose | **410** if contract chooses Gone semantics |
| Has read permission, conditional request matches current representation ETag | Active record | Visible | **304**, only after proper checks |

**There is no rule that "every deleted resource must return 410."** A soft-deleted order may need to return 404 to all regular users to avoid leaking history. Conversely, a retired public documentation page can return 410 with a replacement notice.

### 3.1. Recommended decision algorithm

~~~mermaid
flowchart TD
    A[GET or HEAD /resources/id] --> B{Authentication valid?}
    B -- No --> C[401 + WWW-Authenticate]
    B -- Yes --> D{Authorized to call endpoint?}
    D -- No --> E[403 or 404 per hiding policy]
    D -- Yes --> F[Look up within tenant / ACL scope]
    F --> G{Active readable resource exists?}
    G -- Yes --> H{Valid conditional GET and validator matches?}
    H -- Yes --> I[304 Not Modified]
    H -- No --> J[200 OK]
    G -- No --> K{Allowed to know permanent deletion status?}
    K -- Yes and valid tombstone exists --> L[410 Gone]
    K -- No or unknown --> M[404 Not Found]
~~~

The diagram illustrates business logic. In an implementation, URI validation, authorization checks, and queries may be structured differently, but **information about unauthorized resources must never leak** via error bodies, timing, client-returned logs, or easily exploitable response differences.

## 4. Non-existent resources: 404 and common confusions

### 4.1. Single resource vs. empty collection

~~~http
GET /api/orders/9d141db3-fbc1-4313-8cf9-52c7d3572a30
~~~

If this ID has no readable resource per contract, return **404**.

However, for:

~~~http
GET /api/orders?status=PENDING
~~~

If the query is valid, the caller has collection access, and there simply are **no matching items**, the standard response is:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "items": [],
  "page": 0,
  "size": 20,
  "totalItems": 0
}
~~~

Similarly, a valid customer with 0 orders receives an empty list. **Do not return 404 merely because a collection query result is empty.**

For child resources such as GET /api/customers/{id}/orders, distinguish: parent customer absent/hidden → 404 per policy; valid customer with no orders yet → 200 with an empty collection.

### 4.2. 404 vs. 400 and 405

| Request | Actual error | Typical response |
|---|---|---|
| GET /api/orders/not-a-uuid | ID does not match published format syntax | **400 Bad Request** when validation treats URI parameter as invalid |
| GET /api/orders/{valid-uuid} | Syntactically valid ID, not found | **404 Not Found** |
| POST /api/orders/{id} on a route supporting only GET/HEAD | Method unsupported on target | **405 Method Not Allowed** with Allow header per protocol |
| GET /api/orders/{id} but DB times out | Infrastructure failure | Usually appropriate **5xx**; do not disguise as 404 |

Frameworks may map syntax errors or routes differently if unconfigured; define behavior clearly in the contract and keep tests consistent. **Never arbitrarily return 404 for DB errors**, as clients will wrongly conclude the resource does not exist and may cache the error response.

### 4.3. Changed URI does not mean deleted resource

If a resource genuinely moved to a new URI and the client has permission to reach it, choose **301/308** (permanent move) or **302/307** (temporary) per redirect semantics. Do not use 410 when the resource is still served at a new URI and the API intends to direct clients there.

Redirects carry trade-offs around clients, caching, method preservation, and credentials; design a separate migration contract as needed. For hidden resources, **do not emit a Location revealing the new URI** just to preserve redirect consistency.

## 5. Deleted resources: lifecycle, soft delete, and tombstones

### 5.1. Physical deletion, soft deletion, and URI retirement

| Internal state | Storage example | Meaning in standard read API |
|---|---|---|
| Never existed | No record | 404 |
| Active | row with deleted_at = null | 200 if authorized to read |
| Soft delete | row retained, deleted_at populated | 404 by default to hide; 410 if authorized to publish Gone |
| Record only in archive | Operational data retired | 404/410 on old URI per contract; archive has separate API if permitted |
| Physically deleted, tombstone metadata remains | Tombstone table or history event | Can return 410 when policy and permissions allow |
| Physically deleted, no evidence left | Unknown whether it ever existed | 404 |

A **tombstone** is a minimal status record enabling the system to know a resource previously existed, was deleted, or is no longer served. Tombstones can be useful for sync, preventing ID reuse, handling late events, or returning 410; however, tombstones themselves contain data that requires protection and a retention lifecycle.

### 5.2. Deletion lifecycle illustration

An authorized client sends:

~~~http
DELETE /api/orders/42 HTTP/1.1
Authorization: Bearer <access-token>
~~~

The system completes deletion per contract and returns:

~~~http
HTTP/1.1 204 No Content
~~~

Afterward:

~~~http
GET /api/orders/42 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 404 Not Found
Cache-Control: no-store
~~~

This is valid behavior when the API **does not expose deletion history** on the standard read URI. If policy permits disclosing permanent retirement, GET can return 410:

~~~http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "about:blank",
  "title": "Gone",
  "status": 410,
  "detail": "The resource is no longer available"
}
~~~

**Do not interpret DELETE's 204 as requiring a subsequent GET to also return 204.** 204 only means the previous request succeeded with no response body; it does not represent failing to find a resource.

If deletion is **asynchronous** and the server only accepts the request for processing, DELETE can return 202 Accepted per contract. GET behavior during processing must be published clearly: the resource may remain readable, show a DELETING status, or be hidden early per policy. Do not promise that every GET immediately after 202 must return 404.

### 5.3. "Deleted" at the API layer does not mean erased from all copies

A row with a non-null deleted_at still sits in the DB. Data may also reside in backups, snapshots, audit logs, event stores, or archives under retention policies. GET returning 404/410 is **a representation access state**, not proof that data was erased from storage systems or satisfied a personal-data erasure request.

Separate three concerns:

- **Resource lifecycle:** when a URI is served, hidden, or retired.
- **Data retention/disposition:** what data is kept, until when, under what basis, and when it is safely purged.
- **Authorization:** who is allowed to know a resource ever existed or holds a deleted status.

### 5.4. When should 410 be chosen?

Choose 410 when all of these hold:

1. The API knows access to the resource **is no longer available and is unlikely to resume** at that URI.
2. Publicly indicating that the resource existed/retired **does not violate privacy or authorization policies**.
3. Clients benefit from distinguishing Gone from Not Found, e.g., pruning old bookmarks or syncing state.
4. The server has a reliable way to determine Gone status, such as a valid tombstone.

When lacking evidence of permanence or wanting to avoid disclosure, **404 is the right and safer choice**. Do not use 410 merely because a soft-delete flag exists in the DB; the record might be restored or policy may forbid disclosure.

## 6. Forbidden to see: 401, 403, and hiding with 404

### 6.1. Two permission layers to separate

**Layer 1 — API access permission:** may the client call the order-reading endpoint? For example, the token must carry the orders.read scope. Missing token → 401; valid token missing scope → 403 under a policy that discloses endpoint-level permissions.

**Layer 2 — Per-resource permission:** may the caller see **this specific order**? For example, an order belongs to another tenant. A multi-tenant API typically wants callers unable to tell "ID exists in another tenant" apart from "ID does not exist at all," so it returns 404 in both cases.

~~~mermaid
flowchart LR
    C[Client in tenant A] --> API[GET /api/orders/id]
    API --> AUTH[Verify token and scope]
    AUTH --> LOOKUP[SELECT by id + tenant A + active]
    LOOKUP --> YES{Readable record exists?}
    YES -- Yes --> OK[200 + representation]
    YES -- No --> NF[Generic 404]
    DB[(Tenant B orders)] -. Not queried across A boundary .-> LOOKUP
~~~

Crucially, **queries are scoped by tenant/ACL**, rather than reading the entire database and leaking information via the returned error.

### 6.2. Enumeration risk

An API can leak order existence if it returns:

~~~text
Real ID from another tenant -> 403 "You do not own this order"
ID absent from DB           -> 404 "Order does not exist"
Deleted ID                  -> 410 "Order has been deleted"
~~~

An attacker probing sequential or guessed IDs can build a list of orders that existed, even without reading their contents. If existence is sensitive, a better policy is:

~~~text
Real ID from another tenant       -> 404 "Resource not found"
ID absent from DB                 -> 404 "Resource not found"
Deleted ID caller cannot know     -> 404 "Resource not found"
~~~

**Changing status/body alone is not enough.** Differences in response latency, body size, headers, caching, routing, or rate limits can still leak information. Apply the same policy across read paths, logs, observability, and secondary endpoints, and rate-limit anomalous probing.

### 6.3. When is 403 still appropriate?

403 remains appropriate when **informing the caller that a resource or action is forbidden is acceptable**. For example:

- An admin API returns 403 because a staff member may view a resource yet is barred from exporting sensitive contents.
- The order-reading endpoint requires the orders.read scope; the current token lacks that scope.
- A user has already been explicitly informed about the resource in a business workflow but lacks access under the current state.

Do not force 404 for every permission error without weighing client experience: 401/403 tell clients when to re-authenticate or request higher privileges. **Hiding policies should be driven by a threat model**, not a single blanket status rule across the entire app.

### 6.4. Never infer tenant from arbitrary request data

If tenant_id is passed directly via a query parameter:

~~~http
GET /api/orders/42?tenantId=tenant-b
~~~

the server **must never treat a client-asserted tenantId as proof of ownership**. Tenant must be derived or verified through the authentication context, trusted token claims, and server authorization rules. If cross-tenant administration is supported, that administrative privilege must be explicitly verified and audited.

## 7. Caching: 404 and 410 can be cached

An easily overlooked detail: under HTTP rules, **404 and 410 can be heuristically cached** if no directives prevent it and other caching conditions allow it. Thus, a "not found" response does not automatically vanish as soon as a new resource is created or restored.

Example:

1. Client calls GET /api/reports/42 before the report is created and receives 404.
2. A proxy or cache stores the 404 response under applicable policy.
3. Report 42 is created afterward.
4. The client may still see 404 while the cached entry remains fresh.

### 7.1. Choosing cache policy by resource type

| Resource type | Reference policy | Why |
|---|---|---|
| Personal orders, sensitive profiles | Cache-Control: no-store for 404/410/403 and sensitive data if policy requires | Prevents storing and accidentally sharing authorized responses |
| Public data, temporarily absent | Cache-Control: public, max-age=30 if appropriate | Reduces repeat queries, though creates a negative-cache window |
| Public page permanently retired | 410 with appropriate freshness if intending to publish and cache | Saves origin resources, tolerates update delay |
| Resource expected to be restored soon | no-store or short TTL | Avoids holding stale 404s after restoration |

These max-age values are illustrative only. **Cacheability also depends on method, authentication state, cache directives, and intermediary policies.** Never use public caching for private responses that depend on caller or tenant.

### 7.2. 304 Not Modified does not override 404/410

Suppose the client previously received:

~~~http
HTTP/1.1 200 OK
ETag: "order-v3"
Content-Type: application/json

{"id":"42","status":"PENDING"}
~~~

Next request:

~~~http
GET /api/orders/42 HTTP/1.1
If-None-Match: "order-v3"
~~~

If the resource **still exists, the client is authorized to read it, and the validator matches**, the server can return 304 Not Modified. However, if the order was deleted or the client's permission was revoked, the server must evaluate current state/permissions before deciding cache conditions; **never return 304 merely because the client's ETag matches an old version**.

Caching and ETags are read optimizations; **they never re-grant access** to hidden or revoked resources.

## 8. GET and HEAD must reflect the same status

HEAD requests the metadata corresponding to GET **without a response body**. If GET /api/orders/{id} would return 404 because it is absent or hidden, the corresponding HEAD should also return 404 under the same permission policy. If GET would return 410, HEAD usually returns 410. Never allow HEAD to reveal existence that GET hides.

~~~http
HEAD /api/orders/42 HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 404 Not Found
Cache-Control: no-store
~~~

Do not send a JSON body with HEAD. An application implementing HEAD separately from GET must test both paths to avoid leaking information through headers, status codes, or response times.

### 8.1. Conditions and state races

Between authentication, authorization checks, and DB reads, state can change: permissions revoked, order deleted, or ownership transferred. For sensitive data, determine the required consistency level and how permissions are re-checked within a meaningful read/transaction boundary.

Concurrent changes cannot be eliminated completely when reading from stale caches/replicas; clearly state commitments on data freshness and revocation propagation latency. In distributed systems or read-replica setups, authorization caches must be invalidated promptly to avoid returning 200 for a newly forbidden resource.

## 9. Designing error responses with Problem Details

RFC 9457 defines the **Problem Details for HTTP APIs** format, typically using media type application/problem+json. It gives clients a structured, machine-readable error format:

~~~json
{
  "type": "about:blank",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found",
  "instance": "/api/orders/42"
}
~~~

Fields:

| Field | Purpose | Security note |
|---|---|---|
| type | Identifies the problem type; about:blank uses the status's generic meaning | Do not embed private information in error-type URLs |
| title | Short error title | Consistent with status/problem type |
| status | Corresponding HTTP status code | Must match the response status |
| detail | Explanation for this specific occurrence | Do not leak existence/owner/tenant when returning hiding 404s |
| instance | Reference to the specific error occurrence | Avoid putting sensitive details into the URL |

**Avoid returning:**

~~~json
{
  "status": 404,
  "detail": "Order 42 exists but belongs to tenant-b and was deleted"
}
~~~

This body defeats the hiding goal even though the status is 404. Use a uniform message for both non-existent and forbidden cases, while writing investigation details to internal logs with restricted access and retention policies.

### 9.1. Should internal error codes differ?

Internal codes such as RESOURCE_MISSING, RESOURCE_HIDDEN, or RESOURCE_GONE can be recorded in controlled telemetry to aid operations. However, if the API hides existence, **do not expose those internal codes directly to unauthorized callers**.

Reasonable client handling:

- **401:** inspect token, re-authenticate, or obtain a valid token.
- **403:** report insufficient permissions; do not infinitely retry with the same token.
- **404:** display not found/unavailable; do not automatically create a new resource with that ID.
- **410:** if the contract signals Gone, stop accessing the old URI or remove stale links per workflow.

Do not automatically retry 404/410 in a tight loop; if the domain has eventual consistency and expects the resource to appear shortly, provide an **explicit polling contract**, deadline, and backoff.

## 10. Example implementation with Java/Spring

### 10.1. Design goals

We implement GET /api/orders/{id} with these rules:

- Spring Security OAuth2 Resource Server validates Bearer JWTs.
- Callers need the orders.read scope to reach the endpoint.
- Tenant ID is extracted from the **validated JWT**, not from a self-declared query parameter.
- Queries return only **active orders belonging to the tenant**.
- No record in the readable set → generic 404, even if the real record belongs to another tenant or was soft-deleted.
- 410 is an **optional feature** for resource types whose contract allows disclosing tombstones.

### 10.2. Queries must enforce scope

SQL example illustrating an authoritative read query:

~~~sql
SELECT id, status, total_amount, created_at
FROM orders
WHERE id = :id
  AND tenant_id = :authorized_tenant_id
  AND deleted_at IS NULL;
~~~

The authorized_tenant_id variable must come from a **verified authentication and authorization context**, never accepted arbitrarily from the client. The query returns 0 rows for missing IDs, cross-tenant IDs, and soft-deleted records alike. This design reduces the chance of leaking resources via status decisions.

With complex authorization (shared resources, group ACLs, delegates), the query predicate must incorporate full conditions or an equivalent trusted authorization mechanism. Tenant isolation **does not automatically replace** all resource-level permission checks.

### 10.3. Spring REST controller

The example below uses Spring Web and Spring Security, assuming OrderReadService implements a query that returns only permitted data. Code focuses on statuses and response protection:

~~~java
import java.util.Optional;
import java.util.UUID;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ProblemDetail;
import org.springframework.http.ResponseEntity;
import org.springframework.security.access.AccessDeniedException;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/orders")
public class OrderReadController {
    private final OrderReadService orderReadService;

    public OrderReadController(OrderReadService orderReadService) {
        this.orderReadService = orderReadService;
    }

    @GetMapping("/{id}")
    public ResponseEntity<?> getOrder(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {

        // Spring Security must validate the JWT before invoking the controller.
        String tenantId = jwt.getClaimAsString("tenant_id");
        if (tenantId == null || tenantId.isBlank()) {
            throw new AccessDeniedException("Missing tenant context");
        }

        Optional<OrderView> order =
                orderReadService.findActiveVisibleOrder(id, tenantId);

        if (order.isPresent()) {
            return ResponseEntity.ok()
                    .cacheControl(CacheControl.noStore())
                    .body(order.get());
        }

        ProblemDetail problem = ProblemDetail.forStatusAndDetail(
                HttpStatus.NOT_FOUND,
                "Resource not found"
        );
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
                .cacheControl(CacheControl.noStore())
                .body(problem);
    }
}
~~~

OrderReadService and OrderView are application-specific types to be defined separately. The service **must not** implement `findById(id)` and then return 403 if the record belongs to another tenant, as that can disclose existence. Query criteria must also enforce deletion-status filtering and sharing permissions.

In production configurations, accurately validate JWT signature, issuer, audience, expiration, and scope/tenant claim mappings. Never trust client-supplied JWT fields before passing through reliable verification.

### 10.4. Blocking missing tokens/scopes in the Spring Security layer

Example security configuration for the API (Spring Security 6):

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(
                                HttpMethod.GET,
                                "/api/orders/**"
                        ).hasAuthority("SCOPE_orders.read")
                        .anyRequest().denyAll()
                )
                .oauth2ResourceServer(oauth -> oauth
                        .jwt(Customizer.withDefaults()))
                .build();
    }
}
~~~

The security layer handles authentication and scopes before the controller: **401** with Bearer challenge when lacking valid credentials, **403** when authenticated but lacking scope (depending on error handler configuration). The controller handles missing resources **within the permitted scope** with 404.

In production, configure the full resource server, entry point, access denied handler, client-appropriate session/CSRF policies, authority mapping, and consistent Problem Details error bodies. If you also want to disguise missing-scope errors as 404, design a consistent handler while still honoring authentication challenge obligations.

### 10.5. Optional 410 when tombstone disclosure is permitted

If the API manages **retired public documents**, or has a history endpoint restricted to users with history-read permissions, the controller can add a tombstone check **after confirming permissions**:

~~~java
if (historyPolicy.canRevealDeletion(authenticationContext)
        && tombstoneService.hasGoneMarkerForVisibleResource(
                id, authorizedTenantId)) {

    ProblemDetail gone = ProblemDetail.forStatusAndDetail(
            HttpStatus.GONE,
            "The resource is no longer available"
    );
    return ResponseEntity.status(HttpStatus.GONE)
            .cacheControl(CacheControl.noStore())
            .body(gone);
}
~~~

This snippet is an **illustrative fragment** executed after authorization checks, not a standalone controller. Ensure hasGoneMarkerForVisibleResource **does not query broadly and leak another tenant's record** and that the marker has reliable Gone semantics. When no disclosable tombstone exists, return 404.

410 is not necessary for every soft-deleted record; many applications deliberately keep regular users from detecting that a deleted record existed.

## 11. Testing the API against an access and lifecycle matrix

### 11.1. Minimum test matrix

| No. | Token and permissions | Resource state | Expected outcome |
|---|---|---|---|
| 1 | No token | Any | 401 + WWW-Authenticate |
| 2 | Expired or invalid token | Any | 401, no data leaked |
| 3 | Valid token, missing orders.read | Any | 403, or 404 if contract enforces hiding policy |
| 4 | Tenant A token with orders.read | Active order of tenant A | 200, only permitted fields |
| 5 | Tenant A token with orders.read | ID never existed | Generic 404 |
| 6 | Tenant A token with orders.read | ID belongs to tenant B | 404 identical to case 5 |
| 7 | Tenant A token with orders.read | Tenant A order soft-deleted, hidden | 404 |
| 8 | Role allowed to view history | Valid disclosable tombstone | 410 per contract |
| 9 | Tenant A token with orders.read | Valid collection, zero orders | 200 with empty list |
| 10 | Tenant A token with orders.read | HEAD for missing/hidden order | 404, no body |
| 11 | Tenant A token with orders.read | If-None-Match on active/readable order | 304 if validator matches |
| 12 | Token with revoked permission | Old ETag that used to match | Must not return 304 just for stale validator |
| 13 | Tenant A token with orders.read | DB timeout | Appropriate system error code, not fake 404 |

Tests **comparing cases 5, 6, and 7** must inspect not only status codes but also public Problem Details, Cache-Control, and easily leaked differences. Because response latency has natural jitter, a single timing measurement does not guarantee absence of a timing side channel; security reviews should assess this against the threat model.

### 11.2. Example test with MockMvc and Spring Security Test

The fragment below illustrates a tenant A request attempting to access an ID outside its permitted scope. It assumes the test suite initialized MockMvc, data, and OrderReadService so that no valid record exists for that ID in tenant A.

~~~java
import static org.springframework.security.test.web.servlet.request
        .SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request
        .MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result
        .MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

// Inside a test class configured with MVC, security, and test data:
@Test
void orderFromAnotherTenantIsHidden() throws Exception {
    mockMvc.perform(get(
            "/api/orders/5a009747-e2f2-4417-8700-650b0686e1f1")
            .with(jwt()
                    .jwt(jwt -> jwt.claim("tenant_id", "tenant-a"))
                    .authorities(new SimpleGrantedAuthority(
                            "SCOPE_orders.read"))))
        .andExpect(status().isNotFound())
        .andExpect(header().string(
                "Cache-Control", "no-store"))
        .andExpect(jsonPath("$.status").value(404))
        .andExpect(jsonPath("$.title").value("Not Found"));
}
~~~

**Note:** this is a test fragment inside a class with an injected MockMvc (e.g., a mockMvc field); configure security properly and ensure mocks/data reflect a different tenant. Separate tests for missing/expired tokens should run through real authentication or proper simulation; `jwt()` in Spring Security Test supplies a mock principal and does not by itself verify real JWT signature validation.

### 11.3. Checking GET and HEAD with curl

To inspect status and headers:

~~~bash
curl -i \
  -H 'Authorization: Bearer <test-token>' \
  -H 'Accept: application/problem+json' \
  https://api.example.test/api/orders/42
~~~

Checking HEAD:

~~~bash
curl -I \
  -H 'Authorization: Bearer <test-token>' \
  https://api.example.test/api/orders/42
~~~

Use only authorized test tokens and endpoints; avoid saving or sharing stdout/verbose logs containing secrets. When verifying caching, observe Cache-Control and behavior through a proxy configured like production. Do not infer caching policy solely from a direct curl call.

## 12. OpenAPI: expressing the error contract clearly

Concise OpenAPI example for an order-read endpoint:

~~~yaml
paths:
  /api/orders/{id}:
    get:
      summary: Read an order visible to the caller
      description: >
        Returns 404 when the order does not exist, has been hidden
        after deletion, or is outside the caller's permitted scope.
        A 410 response is reserved for approved history endpoints.
      security:
        - bearerAuth: []
      parameters:
        - name: id
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        '200':
          description: Visible active order
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderView'
        '401':
          description: Missing or invalid authentication
          headers:
            WWW-Authenticate:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '403':
          description: Authenticated but insufficient endpoint permission
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '404':
          description: Missing, deleted, or deliberately hidden resource
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    OrderView:
      type: object
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
      required:
        - id
        - status
    Problem:
      type: object
      properties:
        type:
          type: string
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
~~~

The example omits 410 from the standard order GET contract because the endpoint policy **does not expose deletion state**. If a separate endpoint such as GET /api/order-history/{id} exists and is allowed to return Gone, declare 410 on that endpoint and test its permissions accordingly.

OpenAPI is only the static contract. Tenant authorization, hiding protections, and cache behavior still must be proven through code, tests, and runtime configuration.

## 13. Situations where the wrong status is easily returned

### 13.1. Permissions revoked after the client cached the order

The client previously fetched the order and ETag. The next day permissions are revoked. A GET with the old If-None-Match **must not return 304 simply because the ETag matches**, since 304 allows the client to keep using the cached representation. Authorization must be evaluated against current policy.

### 13.2. Soft-deleted order that can still be restored

The order has deleted_at set, yet admins can restore it within 30 days. If the standard user API shows orders only while active, **404** is the natural response. With admin permissions on a dedicated trash endpoint, returning **200 with the deleted record's representation** can be valid if they are authorized to read that metadata. Do not default to 410 for a recoverable state.

### 13.3. Time-expired resources

An expiring file download link or an expired public document can use **404** to hide existence, or **410** if authorized parties should know it is no longer served and the condition is likely permanent. For signed URLs, signature/expiry checks and responses must not accidentally leak the underlying file.

### 13.4. Record in another tenant with guessable IDs

If the system returns 403 for a real ID in tenant B and 404 for an invalid ID, a caller in tenant A can enumerate IDs. Query scoped to the caller's tenant, return the same 404, and apply rate limiting/auditing for scanning behavior.

### 13.5. Dependent system failure

If the database or authorization service fails, do not treat an indeterminate query result as "not found." Appropriate **5xx/503** errors matching the failure type and contract should be returned with safe messages. If circuit breakers or fallback caches exist, define explicitly when stale data may be served alongside consistency/security requirements.

### 13.6. Deleted record while workers still process events

When an order is deleted/cancelled at the business layer, consumers may still receive late events. The HTTP status on GET is determined by the **current resource model**; event handlers must check versions, idempotency, tombstones, and invariants so they never accidentally recreate a deleted resource. Returning 410 does not by itself stop events from writing to the DB.

## 14. Common implementation mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Returning 403 for another tenant's resource in an API requiring hiding | Leaks existing IDs via enumeration | Query scoped by tenant/ACL and return generic 404 |
| Returning 410 for every soft-delete | Leaks history or contradicts restorable semantics | Separate lifecycle from permission to disclose tombstones |
| Returning 404 when a token is missing on an authenticated endpoint | Client does not know authentication is needed | Return 401 + appropriate WWW-Authenticate |
| Using 401 for an authenticated user lacking scope | Causes pointless login retries | 403, or intentional 404 if hiding is required |
| Returning 404 when a filtered list is empty | Violates collection semantics | 200 with empty items and pagination metadata |
| Returning 404 on DB timeout | Masks outages; prone to negative caching | Return appropriate 5xx error and alert |
| Returning 304 before checking permissions | May let client reuse cache for a newly forbidden resource | Evaluate permissions/state before conditional caching |
| Checking owner only after reading arbitrary data | Risk of leaks via errors, logs, or timing | Enforce scope in queries; defense in depth |
| Taking tenantId from untrusted query/header values | Cross-tenant access | Derive/verify tenant from authentication context |
| 404 body reveals "belongs to customer B, deleted" | Defeats status-based hiding | Generic Problem Details for unauthorized callers |
| Caching private 404/410 without policy | Error responses cached unexpectedly or overly long | Appropriate Cache-Control; evaluate negative caching |
| HEAD returns a different status than GET for identical permissions | Leaks existence information | Test GET/HEAD under the same policy |

## 15. Practice exercises

### Exercise 1 — Choosing status codes

Choose the response and explain:

1. An unauthenticated user calls GET /api/orders/{id} on a private API.
2. An authenticated user lacks the order-reading scope.
3. A tenant A user with order-reading scope queries an ID absent from tenant A.
4. A real ID belonging to tenant B; the API forbids disclosing cross-tenant existence.
5. A public document has been permanently retired; the API knows this and wants clients to drop links.
6. An authorized user calls GET /api/orders, which currently has zero orders.

**Hints:** (1) 401 with challenge; (2) 403 per endpoint policy, or 404 if hiding is designed; (3) 404; (4) 404 with identical body to (3); (5) 410; (6) 200 with empty collection.

### Exercise 2 — Soft delete and caching

A tenant A order was soft-deleted but remains restorable for 14 days. A client previously cached a representation with an ETag and sends If-None-Match after its permission is revoked.

**Question:** What should a normal GET return? May it return 304? How can administrators retrieve deleted data?

**Hints:** Normal GET should return 404 per the deleted-record hiding policy; never return 304 because current permissions and state changed. Administrators need a separate endpoint or permission scope to inspect deleted data (potentially 200 with an appropriate representation) and audit logging.

### Exercise 3 — Find security bugs in the controller

~~~java
Order order = repository.findById(id).orElse(null);
if (order == null) {
    return notFound();
}
if (!order.getTenantId().equals(request.getParameter("tenantId"))) {
    return forbidden("Order belongs to " + order.getTenantId());
}
return ok(order);
~~~

**Question:** What are at least three flaws in this snippet?

**Hints:** trusting client-declared tenantId from the request; querying without scoping to the authenticated tenant; returning 403 with the actual tenant leaks resource existence; returning the entity directly can expose internal fields; missing scope checks, soft-deletion checks, and granular sharing checks. Redesign using authentication context and scoped queries.

### Exercise 4 — HTTP status and deletion lifecycle

A public document is removed from a website yet kept in an audit archive. Regular users cannot access the archive.

**Question:** Can 410 be used at the public URL? Does that mean the data was physically erased?

**Hints:** 410 can be used if URL retirement is permanent and policy allows disclosure; it does not mean data was deleted from archives/backups. Archive authorization must remain independent of the public URL's status.

## 16. Pre-release checklist for resource-reading APIs

- [ ] Distinguished single-resource GET from empty-result collection GET?
- [ ] Clear rules for 401, 403, 404, and 410 covering authentication, authorization, and resource state?
- [ ] For private endpoints, does 401 include an appropriate WWW-Authenticate challenge?
- [ ] Tenant/ACL derived from a trusted source and enforced in queries or an equivalent mechanism?
- [ ] Non-existent, cross-tenant, and hidden deleted IDs produce consistent public responses?
- [ ] 410 published only when Gone status is known to be likely permanent and the caller is permitted to know?
- [ ] Clear lifecycle model for soft-delete, restore, archive, retention, and physical purge?
- [ ] Problem Details structure leaks no owner, tenant, other IDs, deletion state, or stack traces?
- [ ] Proper Cache-Control for 404/410/403 and private data; negative caching evaluated?
- [ ] Conditional GET returns 304 only when the current representation still exists and the caller remains authorized?
- [ ] HEAD has no body and never reveals a different status than GET?
- [ ] Infrastructure failures or DB timeouts are never converted into fake 404s?
- [ ] Tests cover missing/expired tokens, missing scopes, cross-tenant access, soft-delete, Gone, empty collections, and DB errors?
- [ ] Updated OpenAPI, resource lifecycle documentation, rate limiting, telemetry, and auditing?

## 17. Conclusion

When reading a REST resource, **404** can represent non-existence, absence of a current representation, hidden deletion, or existence deliberately concealed by permissions. **410** is used when the server knows the resource is no longer available at the URI, that condition is likely permanent, and disclosure is permitted. **401** requests valid authentication credentials; **403** expresses refusal when the caller lacks permission under policy.

Good design does not choose a status code merely from a single database row's state. It combines **access control, resource lifecycle, consistency, caching, and data contracts**. For multi-user or multi-tenant REST APIs, enforce authorization boundaries within queries and the domain layer, test hiding scenarios, and return only information the caller is authorized to see.
