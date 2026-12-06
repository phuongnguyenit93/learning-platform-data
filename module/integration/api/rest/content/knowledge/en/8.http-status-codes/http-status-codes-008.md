# 404, 410, and Resource Existence Disclosure Policies

## 1. Why Can the Same URI Return Either 404 or 410?

In a REST API, a URI identifies a **resource**, while the HTTP status code reports how the server processed the request. For an inaccessible resource, two different questions are often mixed together:

1. **Is the resource still provided at this URI?** For example, a deleted article, a mistyped path, or a resource that changed state.
2. **Should the server disclose whether the resource previously existed or currently exists?** For example, another customer's order, an internal document, a private file, or an account belonging to a different tenant.

The **404 Not Found** and **410 Gone** status codes answer these questions with different levels of disclosure. Choosing accurately affects the API contract, caching, security, client UX, and error testing.

This lesson belongs to the **Status Codes** chapter in the **INTEGRATION_API_REST** module. It follows resource/URI-oriented REST design, methods, and HTTP statuses; explaining data contracts, authorization, caching, OpenAPI documentation, and testing with **Java/Spring** or equivalent platforms.

**Learning outcomes:** after this lesson, you can accurately distinguish 404/410 from 401/403; design policies that avoid leaking resource existence; handle deleted resources; configure caching appropriately; and consistently test status, headers, and bodies across security scenarios.

## 2. Exact HTTP Semantics of 404 and 410

### 2.1. 404 Not Found

Under HTTP semantics described in **RFC 9110, Section 15.5.5**, 404 means the origin server **did not find a current representation for the target resource, or is not willing to disclose that one exists**. This status **does not indicate** whether the missing representation is temporary or permanent.

Examples:

- The client requests a URI that has never existed, such as GET /v1/articles/unknown-slug.
- A resource is in draft state and not yet permitted to be public.
- A resource exists only for tenant A, yet tenant B attempts to access it.
- A private file was deleted; the API does not want to confirm it ever existed.
- The server does not know whether the resource was permanently removed or is only temporarily unavailable.

Important point: **404 does not prove the record is absent from the database**. It can be the result of a resource visibility policy applied after checking permissions.

### 2.2. 410 Gone

Under **RFC 9110, Section 15.5.11**, 410 indicates that access to the target resource **is no longer available at the origin server and that this condition is likely to be permanent**. 410 is meant for cases where the server **knows** the resource was permanently removed. If you do not know or lack a mechanism to verify permanent removal, prefer 404.

Appropriate examples for public resources:

- An API announces that public documentation at an old URI has been permanently withdrawn.
- A public event page was removed and will never be served again at that URI.
- The API contract for a public resource defines a tombstone confirming the resource ceased to exist at the old URI.

410 conveys one extra fact compared to 404: **that URI once held a resource that the server knows was permanently removed**. Consequently, 410 is unsuitable for every deleted resource, especially private ones.

### 2.3. Comparison Table

| Criterion | 404 Not Found | 410 Gone |
|---|---|---|
| Core meaning | No current representation **or unwilling to disclose** existence | Resource no longer available and **likely permanently removed** |
| Needs resource history? | No | Yes, to determine permanent removal status |
| Discloses prior existence? | Not necessarily | Discloses much more strongly |
| Resource owned by another tenant | Usually suitable under an existence-hiding policy | **Should not** return 410 based on private history |
| Public page/doc permanently removed | Usable if permanence is unverified | Appropriate when policy establishes it |
| Caching | Cacheable heuristically unless directed otherwise | Also cacheable heuristically unless directed otherwise |
| What should the client do? | Check URI, permissions, visibility rules; do not infer permanence | Stop referencing old URI or look for a replacement per contract |

**Do not interpret 410 as a technical guarantee that a resource will never return**, nor 404 as proof that a resource never existed. The API only advertises status based on **knowledge and policy at response time**.

## 3. Relationship with 401, 403, and Easily Confused Codes

| Code | Meaning in API Design | Example |
|---|---|---|
| **400 Bad Request** | Request syntax or input data is invalid | orderId must be a UUID, yet client sends a malformed string |
| **401 Unauthorized** | Valid authentication credentials missing for a protected resource; response must carry an appropriate auth challenge | Missing access token, expired token, or invalid token |
| **403 Forbidden** | Server understood the request yet refuses to authorize it; 404 may be used to hide forbidden resources | Authenticated user lacks permission to export a project's reports |
| **404 Not Found** | No current representation or policy withholds resource existence | Order does not exist **or does not belong to the calling tenant** |
| **410 Gone** | Resource is no longer available and likely permanently removed | A public article marked permanently withdrawn |
| **409 Conflict** | Request conflicts with the resource's current state | Update cannot proceed in the current business state |
| **301/308 redirect** | Resource has a replacement URI and system actively redirects per contract | Public document moved to a new canonical URI |

**401 differs from 403 on authentication.** 401 requires an appropriate **WWW-Authenticate** challenge; 403 is normally used when the server already has enough context to judge that the operation is denied. If an endpoint requires a Bearer token, missing tokens are typically handled with 401 by the security layer before the API looks up the resource.

**403 and 404 overlap for security:** RFC 9110 lets a server wishing to hide the existence of a forbidden resource return 404 instead of 403. However, **do not blindly convert every 403 into 404**: many permission failures on capabilities the user already knows about—such as lacking export scope on their own data—are easier to handle with 403.

**410 is not a choice for reporting wrong permissions.** If another account tries to access a deleted document from tenant A, returning 410 leaks that the document once existed; a hiding policy should keep returning 404.

## 4. Defining an Existence Disclosure Policy

The mere existence of a resource is itself **information**. Knowing that URI /v1/patients/123 or /v1/orders/991 exists can leak privacy details, customers, order history, or internal data structures even when the response contains no payload.

### 4.1. Resource Classification

| Resource Group | Example | Suggested Policy |
|---|---|---|
| **Public** | Published articles, public API docs | 200 when active; 404 when unknown; 410 when known permanently removed |
| **Private by owner/tenant** | Orders, invoices, user files | Unified 404 for both missing IDs and IDs the caller may not see; never emit 410 based on another tenant's resource history |
| **Explicitly permissioned actions** | Exporting own orders, managing team members | 403 if authenticated user knows the resource yet lacks action permission; 404 if even existence must be hidden |
| **Internal non-public resources** | Drafts, secret share keys, internal tokens | Never leak private state via 403/410; check permissions and return minimal responses |
| **Relocated resources** | Public guide changing slug | 301/308 if wanting permanent redirection; 410 if old URI retired with no replacement advertised |

### 4.2. Decision Matrix for an Orders API

Suppose GET /v1/orders/{orderId} requires a Bearer token; a resource is visible only to users in the right tenant with view permission.

| Scenario | Status | Discloses Order Existence? |
|---|---|---|
| Missing token on auth-required endpoint | **401** | ID not looked up yet |
| Invalid or expired token | **401** | ID not looked up yet |
| Valid token, ID does not exist | **404** | No |
| Valid token, ID belongs to another tenant | **404** | No |
| Valid token, ID in current tenant but hidden per contract | **404** | No |
| Valid token, resource in tenant and authorized to view | **200** | Yes, to the right caller |
| Valid token, resource in tenant yet missing secondary-action scope and existence may be disclosed | **403** | Yes, within permitted scope |
| Another tenant's resource permanently deleted | **404** | No; avoid leaking history via 410 |

A sound policy must be **written into the contract and applied consistently** across GET, HEAD, sub-resource routes, search endpoints, bulk queries, and related operations. You cannot "hide" on GET while DELETE or an existence-check endpoint reveals different facts.

### 4.3. Decision Flow

~~~mermaid
flowchart TD
  A["Request to resource"] --> B{"Endpoint requires auth?"}
  B -->|Yes| C{"Auth valid?"}
  C -->|No| U["401 + WWW-Authenticate"]
  C -->|Yes| D["Query within visible scope"]
  B -->|No| P["Query public resource"]
  D --> E{"Visible resource found?"}
  E -->|No| N["Unified 404"]
  E -->|Yes| F{"Authorized for action?"}
  F -->|No, disclosure allowed| X["403"]
  F -->|No, must conceal| N
  F -->|Yes| OK["200 or appropriate success code"]
  P --> Q{"Current public representation exists?"}
  Q -->|Yes| OK
  Q -->|No| R{"Known permanently withdrawn and disclosure allowed?"}
  R -->|Yes| G["410"]
  R -->|No| N
~~~

This diagram covers **single-resource reads**. For POST/PUT/DELETE or specialized operations, success and conflict statuses must follow method semantics and the resource contract; they are not always 200.

## 5. Distinguishing Three Easily Confused Cases

### 5.1. Non-Existent or Unknown Resource

~~~http
GET /v1/articles/unknown-slug HTTP/1.1
Host: api.example.com
Accept: application/json

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: public, max-age=60

{
  "type": "https://api.example.com/problems/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found."
}
~~~

This is a **public** endpoint, so caching 404 briefly can be chosen if newly published articles do not require instant visibility. The 60-second value is illustrative only. Never use public caching like this for responses depending on caller identity.

### 5.2. Public Resource Confirmed Permanently Withdrawn

~~~http
GET /v1/articles/old-program HTTP/1.1
Host: api.example.com

HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: public, max-age=300

{
  "type": "https://api.example.com/problems/gone",
  "title": "Gone",
  "status": 410,
  "detail": "This document is no longer available."
}
~~~

410 fits if the server has a **reliable removal record**, the URI was once public, and announcing removal violates no privacy. If the document moved and the system wants the old path to keep working, consider a redirect instead.

### 5.3. Private Resource Belonging to Someone Else

~~~http
GET /v1/orders/0db852ab-87ab-4097-b58a-632fb0b9c229 HTTP/1.1
Host: api.example.com
Authorization: Bearer <access-token>

HTTP/1.1 404 Not Found
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.com/problems/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found."
}
~~~

The response must match in **status, body shape, and header policy** on the same API whether the ID genuinely does not exist or belongs to another tenant. Never let clients infer existence from messages like "The order exists, but does not belong to your account."

## 6. When a Resource Was Deleted: Must You Always Return 410?

**No.** "Deleted" is an **internal data state**, whereas 404/410 is what the **API deliberately advertises** at the URI. Soft deletion, hiding from lists, expiration, long-term archiving, or file removal may each follow different policies.

| Data Lifecycle | Example | Suggested GET Code |
|---|---|---|
| Record never existed | Client-invented UUID | 404 |
| Unpublished draft | Article under review | 404 to outsiders |
| Public document permanently removed, public tombstone kept | Retired guide | 410 |
| Public document temporarily hidden and restorable | Suspended article | 404; 410 misleads about permanence |
| Recently deleted private order | Order history hidden from user | 404 per tenant policy, even if DB keeps a tombstone |
| Resource moved to a new URI | Article changed slug | Consider 301/308 or replacement link per contract |
| Database cannot distinguish "never existed" from "deleted" | Only active records queried | 404; never fabricate history to return 410 |

### 6.1. What Is a Tombstone?

A **tombstone** is a minimal data marker—such as object key, withdrawal timestamp, and permanent-removal flag—allowing the system to know a URI was once published and is now removed. It helps serve 410 for public resources, detect sync deletions, and prevent accidental ID reuse.

Yet tombstones can also be **sensitive data**. Do not retain personal identifiers or deleted contents solely to return 410. Deletion, retention, legal-hold, and privacy policies may force keeping internal records for a period; that **does not mean** the API must announce that data's history.

### 6.2. "Permanent" Is a Contract Decision

If a URI returns 410 and a week later is recreated, clients or caches may still believe the resource is gone forever. Therefore, use 410 only with a clear publishing policy, URL lifecycle governance, and proper cache plan. If restoration happens frequently, 404 expresses more accurately that no representation is **currently** available.

## 7. Anti-Enumeration Policies (Resource Enumeration)

**Enumeration** occurs when a caller probes many IDs/URIs to deduce which resources exist, who owns them, or whether a resource changed state. Callers do not need the resource content; even a single "yes/no" bit is valuable.

Example in a multi-tenant system:

~~~text
GET /v1/orders/1001  -> 404
GET /v1/orders/1002  -> 403
GET /v1/orders/1003  -> 410
~~~

If order IDs outside the caller's ownership return different codes based on real database states, the client can infer:

- **404**: probably never existed.
- **403**: probably exists, blocked by permissions.
- **410**: very likely existed once and was deleted.

This is a **metadata leak**. Switching IDs from sequential integers to random UUIDs reduces guessing, yet **never replaces authorization checks**: IDs still leak in logs, emails, shared links, URLs, or browser history.

### 7.1. Enforce Authorization Together with the Query

A safe pattern for multi-tenant APIs is to **query only within the set of resources the caller is authorized to see**, for example:

~~~sql
SELECT id, tenant_id, total_amount, status
FROM orders
WHERE id = :orderId
  AND tenant_id = :authenticatedTenantId
  AND deleted_at IS NULL;
~~~

If zero rows return, respond with 404. This query prevents a controller from calling **findById first and checking tenant afterward**, accidentally leaking existence via a different status code. `tenantId` must come from **trusted authentication context**, never directly from query parameters, bodies, or client-editable headers.

In complex systems, you may also need checks on owner, sharing relationships, groups, or database row-level security. The core rule is **check visibility scope and action permissions before disclosing any status about the resource**.

### 7.2. Hiding the Status Code Alone Is Not Enough

Returning a uniform 404 can still leak existence through side channels:

| Leak Channel | Example | Mitigation |
|---|---|---|
| **Body** | Missing ID says "Not found"; another's ID says "Permission denied" | Use identical error structure, neutral detail, and shared error code when hiding |
| **Headers** | Only existing resources include ETag, Last-Modified, Location, or resource owner | Do not emit metadata of resources caller cannot see |
| **Response timing** | Existing IDs run extra permission checks and respond noticeably slower | Query within permission scope; measure and limit exploitable timing gaps |
| **Response length** | True 404 is 30 bytes, hidden 404 is 400 bytes | Use equivalent response templates; omit internal fields |
| **Cache/CDN** | Private 404 cached in shared cache | Proper Cache-Control; avoid shared caching for identity-dependent statuses |
| **Lists, search, counts** | Private GET returns 404, yet aggregate search still counts that item | Enforce identical visibility policy across list, filter, count, and pagination |
| **Batch & sub-resources** | GET /orders/{id} returns 404, yet /orders/{id}/items returns 403 | Align status across parent resource and sub-routes |
| **Retry/error diagnostics** | Internal error code "ORDER_BELONGS_TO_OTHER_USER" leaks to client | Log internal reason under access control; keep public response neutral |
| **Monitoring & reporting** | Existence-check endpoints, analytics, event streams emit distinct statuses | Enforce authorization across every resource-exposing channel |

Not every timing difference can be eliminated, yet avoid **deliberately diverging disclosure paths**. Do not add arbitrary fixed sleeps to every 404 for "security"; measure actual risk, optimize queries, and use access controls, rate limiting, and monitoring.

### 7.3. 401 Must Still Be Consistent

If a path requires login, **unauthenticated** requests should pass through the security filter and return 401 with a challenge; the app must not look up the order and pick 404/410 from the record. Distinguishing 401 for **unauthenticated** callers from 404 for **authenticated callers lacking visibility** is a sound policy.

If a policy hides even the existence of an API route itself, carefully evaluate compatibility with authentication challenges, clients, and HTTP conventions. Never rely on "security by obscurity" as the sole defense.

### 7.4. Monitoring Enumeration Behavior

Track 404, 403, and 401 counts, miss ratios on ID queries, and distinct URLs probed per token/IP/tenant within time windows. Apply rate limits and risk-based alerts without exposing customer info in logs. High 404 counts can also stem from search bots, broken links, or new API rollouts; correlate context to avoid mistaking legitimate users for attackers.

## 8. Impact of HTTP Methods

404 and 410 describe the state of the **resource at the URI**, while HTTP method semantics still govern how clients interpret the whole operation.

| Method | Scenario | Policy to Define |
|---|---|---|
| **GET** | Reading a resource with no current representation | 404; if public resource known permanently removed, may return 410 |
| **HEAD** | Checking metadata and availability | Status and headers matching equivalent GET, **no body sent** |
| **DELETE** | Deleting a resource already gone or previously deleted | 204, 404, or 410 may fit per contract; idempotency does not force identical statuses every call |
| **PUT** | Creating/overwriting a resource at a removed URI | Depends on client creation rights, tombstone rules, and state conflicts; do not auto-infer 410 |
| **PATCH** | Updating a non-visible resource | 404 per hiding policy, or 403 if disclosure permitted and lacking rights |
| **POST** | Acting on a collection or sub-resource | Follow endpoint rules; 404 can indicate parent resource is missing/invisible |

### 8.1. Idempotent DELETE Does Not Always Mean Returning 204

A DELETE is **semantically idempotent** when repeating the same request produces no additional intended effect on server state beyond the first call. Example:

~~~http
DELETE /v1/bookmarks/abc HTTP/1.1
Authorization: Bearer <access-token>

HTTP/1.1 204 No Content
~~~

When the client calls a second time, the API can keep returning **204** to simplify state sync, or **404** if the contract signals the bookmark is gone. Differing responses do not violate DELETE idempotency as long as the intended effect remains the same. For resources hiding ownership, ensure neither the first nor subsequent DELETE **exposes** someone else's bookmark.

Do not return 410 for **every** repeated DELETE just because a prior deletion happened: 410 asserts history and permanence that the API may neither wish nor know how to declare.

### 8.2. HEAD and Cache Preconditions

For GET and HEAD, never compute ETag/Last-Modified **before checking permissions**. Never let conditional responses like 304 Not Modified become a side channel confirming a private resource exists. HEAD must obey the exact 404/410/concealment policy as GET regarding what can be disclosed, even though HEAD has no response body.

## 9. Caching 404 and 410: An Easy Mistake

**Both 404 and 410 are heuristically cacheable under HTTP semantics unless specified otherwise.** Therefore, "just returning an error" does not guarantee the next request reaches the server.

### 9.1. Negative Caching

**Negative caching** stores responses indicating a resource is currently absent/unavailable. It reduces load when clients or bots repeatedly hit bad URLs, yet also causes newly created or restored resources to **keep appearing missing** until cached entries expire or are invalidated.

Example:

~~~http
HTTP/1.1 404 Not Found
Cache-Control: public, max-age=60
Content-Type: application/problem+json
~~~

This public 404 response can be served by a CDN/cache for 60 seconds if cache key config and provider allow. If the resource may be created right away and clients need immediate reads, lower the TTL, invalidate caches on events, or choose a stricter policy.

### 9.2. Caching Recommendations by API Type

| Response | Suggested Cache-Control | Reason |
|---|---|---|
| 404 for missing public article/doc | public, max-age=60 (example) | Offloads traffic without keeping negative cache too long |
| 410 for permanently withdrawn public URI | public, max-age=300 (example) | State rarely changes; consider invalidation if exceptions exist |
| 404 for private or per-tenant order/file | **no-store** | Prevents caching or serving identity-dependent states |
| 401/403 carrying auth/permission state | **no-store** is prudent | Prevents storing sensitive info or reusing status across callers |
| Per-user varying response that is cacheable | private or very careful cache key design | Never let shared caches mix data across identities |

**Cache-Control: no-store** tells caches not to store the response per directive. **private** blocks shared caches while permitting the client's private cache; when responses reflect sensitive info or permissions needing immediate effect, **no-store** is easier to govern.

### 9.3. Cache Keys, Authentication, and CDNs

Never put **Cache-Control: public** on 404/410 results depending on access tokens, tenants, roles, or cookies. A CDN keying solely by URL could receive a 404 because tenant A lacked permission and serve that cached 404 to tenant B who **is authorized**—or worse, serve another account's sensitive metadata.

For public content, verify the CDN keys by host, path, needed query params, and contract TTL. For private content, avoid shared caching or only use it with strict identity isolation and headers. **Vary: Authorization** is not a "silver bullet": support and cache policies vary across CDNs and never replace auditing cache keys and credential handling.

## 10. Designing Error Bodies with Problem Details

Using **Problem Details for HTTP APIs** per **RFC 9457** gives clients consistent structured errors. Its media type is **application/problem+json** with standard members: type, title, status, detail, and instance.

Example 404 error for a private resource:

~~~json
{
  "type": "https://api.example.com/problems/not-found",
  "title": "Not Found",
  "status": 404,
  "detail": "Resource not found.",
  "requestId": "req-7fc2"
}
~~~

**requestId** is an illustrative extension field helping support trace logs. Never add the owner's tenant, deletion history, ownerId, full name, disk paths, stack traces, or messages like "You lack permission to view user X's order."

### 10.1. Error Construction Rules

- **Identical scenarios produce identical responses:** non-existent IDs and hidden IDs both return a neutral 404 with identical type and title; differing requestIds are normal.
- **Do not branch program logic on `detail`:** clients rely on status and published codes/types.
- **Separate internal logs:** the backend can log the exact cause under controlled access for ops, while the public body carries only safe details.
- **Do not put URLs containing tokens or sensitive data in `instance`:** use a request ID or generic path if the contract requires it.
- **Ensure `status` in the body matches the HTTP status:** avoid HTTP 200 with a body containing status 404 or 410.

### 10.2. Avoid Using 410 as a Business Workflow State

A "cancelled" order is still an **existing order** whose status CANCELED can be read; do not return 410 merely because payment can no longer proceed. Likewise, an "out of stock" product can still have a detail page and status OUT_OF_STOCK. **A resource's business state** is not equivalent to **no representation existing at the URI**.

## 11. Resource Lifecycle Policy Template

To stay consistent, decide policies per **resource type** before writing controllers. Example contract for an e-commerce app:

~~~text
RESOURCE: /v1/orders/{orderId}
PUBLIC: false
AUTHENTICATION: required
VISIBILITY: authorized tenant/owner only
GET when absent or not visible: unified 404
GET when order removed from UI: unified 404
GET when order business-cancelled: 200 with status=CANCELED if still viewable
GET when missing token: 401 + WWW-Authenticate
CACHE: no-store for identity-scoped responses

RESOURCE: /v1/help/articles/{slug}
PUBLIC: true
GET when published: 200
GET when slug unknown or temporarily hidden: 404
GET when public tombstone marks permanent removal: 410
GET when canonical replacement URI exists: consider redirect
CACHE: allow short-TTL public cache for 404/410 per publishing policy
~~~

These rules align backend, API docs, cache layers, frontend, and tests. **Never decide between 404 and 410 solely from an `isDeleted` column** without classifying privacy and public URI semantics first.

## 12. Java and Spring Boot Implementation Examples

The examples below use **Spring Boot 3 / Spring Framework 6, Java 17+** style with OAuth2 Resource Server to illustrate **responsibility boundaries**. These are design snippets; supply dependencies, entities, repositories, mappers, issuer/JWK config, and test data in a real app.

### 12.1. Security Filter Authenticating Before Controller

~~~java
@Configuration
@EnableWebSecurity
class ApiSecurityConfiguration {

    @Bean
    SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
        http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/help/articles/**").permitAll()
                .requestMatchers("/v1/orders/**").authenticated()
                .anyRequest().denyAll()
            )
            .oauth2ResourceServer(oauth -> oauth.jwt(Customizer.withDefaults()));

        return http.build();
    }
}
~~~

Here, JWTs must be verified for signature, issuer, audience, expiry, and critical claims per app policy. **Never use a client-supplied tenantId** in place of a verified identity claim. Protected endpoints return **401** from the filter when tokens are missing/invalid before the controller ever inspects order IDs.

If the API adds scope, role, or action permissions, clearly separate **route access rights** from **visibility of a specific resource**. Route-level 403 can be helpful, while resource-level 404 avoids confirming another tenant's IDs.

### 12.2. Private Controller: Scoping by Tenant Directly in the Repository

~~~java
@RestController
@RequestMapping("/v1/orders")
class OrderReadController {
    private final OrderReadRepository orders;
    private final OrderMapper mapper;

    OrderReadController(OrderReadRepository orders, OrderMapper mapper) {
        this.orders = orders;
        this.mapper = mapper;
    }

    @GetMapping("/{id}")
    ResponseEntity<OrderDto> get(
        @PathVariable UUID id,
        @AuthenticationPrincipal Jwt jwt
    ) {
        String tenantId = jwt.getClaimAsString("tenant_id");

        // Repository only looks up visible orders belonging to the authenticated tenant.
        OrderDto dto = orders.findVisibleByIdAndTenantId(id, tenantId)
            .map(mapper::toDto)
            .orElseThrow(ResourceNotVisibleException::new);

        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(dto);
    }
}
~~~

For this to be safe, **`tenant_id` must be a mandatory claim validated during authentication**; if missing or invalid, reject the token per policy rather than falling back to a "default tenant." The repository method must embed tenant and visibility filters into the **DB query**, or use an equivalent verified authorization mechanism.

Example repository signature:

~~~java
interface OrderReadRepository {
    Optional<OrderEntity> findVisibleByIdAndTenantId(UUID id, String tenantId);
}
~~~

If actual permissions depend on **owner, shared users, organization, or department** rather than tenant alone, the query method must likewise express the set of visible resources. The repository must return only rows within that set, never returning any row and "patching" it with an `if` in the controller.

### 12.3. Public Controller: 410 Only with Reliable Tombstones

~~~java
@RestController
@RequestMapping("/v1/help/articles")
class PublicArticleController {
    private final PublicArticleRepository articles;
    private final ArticleMapper mapper;

    PublicArticleController(
        PublicArticleRepository articles,
        ArticleMapper mapper
    ) {
        this.articles = articles;
        this.mapper = mapper;
    }

    @GetMapping("/{slug}")
    ResponseEntity<ArticleDto> get(@PathVariable String slug) {
        PublicArticle article = articles.findByPublicSlug(slug)
            .orElseThrow(PublicNotFoundException::new);

        if (article.isPermanentlyWithdrawn()) {
            throw new PublicGoneException();
        }
        if (!article.isPublished()) {
            throw new PublicNotFoundException();
        }
        return ResponseEntity.ok(mapper.toDto(article));
    }
}
~~~

Public repositories may store tombstones to track permanently withdrawn docs. **Public queries must never expose drafts or private data outside the contract.** If an article moved URIs, consider separate redirect logic with safe destination validation; never turn every withdrawn record into 410 automatically.

### 12.4. Returning Neutral Errors via ProblemDetail

~~~java
@RestControllerAdvice
class ApiProblemHandler {

    @ExceptionHandler(ResourceNotVisibleException.class)
    ResponseEntity<ProblemDetail> hiddenNotFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .cacheControl(CacheControl.noStore())
            .body(problem(
                HttpStatus.NOT_FOUND,
                "Resource not found."
            ));
    }

    @ExceptionHandler(PublicNotFoundException.class)
    ResponseEntity<ProblemDetail> publicNotFound() {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .cacheControl(
                CacheControl.maxAge(Duration.ofSeconds(60)).cachePublic()
            )
            .body(problem(
                HttpStatus.NOT_FOUND,
                "Resource not found."
            ));
    }

    @ExceptionHandler(PublicGoneException.class)
    ResponseEntity<ProblemDetail> publicGone() {
        return ResponseEntity.status(HttpStatus.GONE)
            .cacheControl(
                CacheControl.maxAge(Duration.ofMinutes(5)).cachePublic()
            )
            .body(problem(
                HttpStatus.GONE,
                "This document is no longer available."
            ));
    }

    private static ProblemDetail problem(HttpStatus status, String detail) {
        ProblemDetail p = ProblemDetail.forStatusAndDetail(status, detail);
        p.setTitle(status.getReasonPhrase());
        p.setType(URI.create(
            status == HttpStatus.GONE
                ? "https://api.example.com/problems/gone"
                : "https://api.example.com/problems/not-found"
        ));
        return p;
    }
}
~~~

Here ResourceNotVisibleException, PublicNotFoundException, and PublicGoneException are **custom business exceptions to define**. Spring Security's authn/authz layer still owns **401** and **403** where appropriate; the handler simply highlights the difference between private errors and publicly cacheable outcomes.

Imports such as HttpStatus, ResponseEntity, ProblemDetail, CacheControl, Duration, URI, and Spring annotations are omitted to focus on policy. In real apps, one exception mapper can serve both provided private and public responses never receive the wrong cache policy.

### 12.5. Common Implementation Pitfall

Never use this logic:

~~~java
// Unsafe pattern: leaks existence across tenants.
OrderEntity order = orderRepository.findById(id)
    .orElseThrow(ResourceNotVisibleException::new);

if (!order.getTenantId().equals(authenticatedTenantId)) {
    throw new AccessDeniedException("Order exists, but belongs to another tenant");
}
~~~

If the exception yields 403 or a differing body, clients can deduce the ID exists. Replace it with querying the **visible set** and returning a unified 404. Of course, authorization must also be enforced across queries and update operations, not only GET.

## 13. Describing the 404/410 Contract in OpenAPI

OpenAPI should clearly note that private resources can return 404 when **absent or undisclosed**, while 410 is published only for **public** resources with a permanent removal policy.

Condensed OpenAPI 3.1 example:

~~~yaml
openapi: 3.1.0
info:
  title: Resource Visibility API
  version: 1.0.0
paths:
  /v1/orders/{orderId}:
    get:
      operationId: getOrder
      summary: View an accessible order
      description: >
        Returns 404 both when the ID does not exist and when the
        resource is not visible to the current principal.
      security:
        - bearerAuth: []
      parameters:
        - name: orderId
          in: path
          required: true
          schema:
            type: string
            format: uuid
      responses:
        "200":
          description: Order visible to the caller
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Order"
        "401":
          description: Missing or invalid authentication credentials
          headers:
            WWW-Authenticate:
              description: Appropriate Bearer authentication challenge
              schema:
                type: string
        "404":
          description: Resource does not exist or is not disclosed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
  /v1/help/articles/{slug}:
    get:
      operationId: getPublicArticle
      summary: View a public document
      parameters:
        - name: slug
          in: path
          required: true
          schema:
            type: string
      responses:
        "200":
          description: Currently published document
          content:
            application/json:
              schema:
                $ref: "#/components/schemas/Article"
        "404":
          description: No current public representation
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
        "410":
          description: Public document permanently removed
          content:
            application/problem+json:
              schema:
                $ref: "#/components/schemas/Problem"
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
      bearerFormat: JWT
  schemas:
    Order:
      type: object
      properties:
        id:
          type: string
          format: uuid
        status:
          type: string
      required: [id, status]
    Article:
      type: object
      properties:
        slug:
          type: string
        title:
          type: string
      required: [slug, title]
    Problem:
      type: object
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        detail:
          type: string
        requestId:
          type: string
      required: [type, title, status]
~~~

**Contract notes:**

- Never document 410 for private orders if the API always conceals deletions with 404.
- You can add **403** on endpoints for specific action permissions if policy allows disclosing resource existence and missing permission.
- Document **Cache-Control** for 404/410/private responses in API conventions and verify with header tests; OpenAPI does not configure runtime caching itself.
- Separate **consistent error schemas** from **internal messages**. Never include "belongs to another tenant" in public client descriptions.
- Update contracts when changing withdrawal or URI-relocation policies. Changing 404 to 410 can affect crawlers, caches, and automated clients.

## 14. Testing: HTTP Correctness and Non-Disclosure of Existence

Testing must cover **two layers**: HTTP contract checks (status, body, headers) and **authorization security checks** (callers cannot infer resources outside their scope). Testing only "missing ID returns 404" is insufficient.

### 14.1. Recommended Test Matrix

| Test Case | Condition | Expected Outcome |
|---|---|---|
| T01 | GET own tenant's order, authorized | 200 and accurate data |
| T02 | GET non-existent order, valid token | 404, neutral body, Cache-Control: no-store |
| T03 | GET real order belonging to another tenant | **404 with type/title/detail matching T02** |
| T04 | GET order hidden from account owner per contract | 404, leaks no deletion time or history |
| T05 | GET order, missing token | 401 and appropriate WWW-Authenticate |
| T06 | GET order, invalid or expired token | 401 from security layer |
| T07 | GET published public article | 200, public content |
| T08 | GET unknown article slug | 404 |
| T09 | GET public slug with permanent-removal tombstone | 410 |
| T10 | GET public article temporarily hidden | 404, not 410 |
| T11 | GET private cross-tenant document even with deleted tombstone | 404, not 410 |
| T12 | HEAD another tenant's order | 404, no response body |
| T13 | HEAD permanently removed public document | 410, no response body |
| T14 | GET order with If-None-Match of another tenant's resource | Must not return 304 leaking the resource |
| T15 | GET order with malformed ID | 400 if contract requires valid UUID, discloses no resource |
| T16 | Repeated DELETE on caller-owned resource | Contract-accurate result (204/404/410 per model), no extra side effects |
| T17 | GET missing or hidden order via CDN/cache | Not stored and never reused across users |
| T18 | Probe same ID via GET, HEAD, search, count, sub-routes | No side-channel leaking existence |

**Byte-for-byte identical bodies between T02 and T03 are unnecessary** if responses generate unique requestIds or timestamps. Align observable elements that could distinguish cases—especially **status, type, title, detail, security headers, and body structure**. For high-sensitivity systems, run statistical response-timing tests, without expecting zero variance to be easily achievable.

### 14.2. MockMvc Example for a Multi-Tenant API

The snippet is an **integration test example**, assuming fixtures created an order in tenant-a, a non-existent ID, and a public article marked permanently withdrawn. Seeding and imports are omitted:

~~~java
@SpringBootTest
@AutoConfigureMockMvc
class ResourceVisibilityContractTest {
    @Autowired
    MockMvc mvc;

    // Fixtures assumed to seed real records in test DB:
    UUID foreignTenantOrderId;
    UUID unknownOrderId;

    @Test
    void orderOfOtherTenantIsNotFound() throws Exception {
        mvc.perform(
                get("/v1/orders/{id}", foreignTenantOrderId)
                    .with(jwt().jwt(
                        token -> token.claim("tenant_id", "tenant-b")
                    ))
            )
            .andExpect(status().isNotFound())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")
            ))
            .andExpect(jsonPath("$.title").value("Not Found"))
            .andExpect(jsonPath("$.detail")
                .value("Resource not found."));
    }

    @Test
    void unknownOrderHasSameNotFoundContract() throws Exception {
        mvc.perform(
                get("/v1/orders/{id}", unknownOrderId)
                    .with(jwt().jwt(
                        token -> token.claim("tenant_id", "tenant-b")
                    ))
            )
            .andExpect(status().isNotFound())
            .andExpect(header().string(
                "Cache-Control", containsString("no-store")
            ))
            .andExpect(jsonPath("$.title").value("Not Found"))
            .andExpect(jsonPath("$.detail")
                .value("Resource not found."));
    }

    @Test
    void publicPermanentlyWithdrawnArticleIsGone() throws Exception {
        mvc.perform(get("/v1/help/articles/{slug}", "retired-guide"))
            .andExpect(status().isGone())
            .andExpect(jsonPath("$.title").value("Gone"));
    }
}
~~~

`jwt()` in **spring-security-test** creates a mock principal **without running real token signature verification**. Thus, alongside controller/service permission tests, run integration tests against the resource server config with missing/corrupt/expired tokens and invalid claims to verify 401/challenge behavior and trust boundaries.

### 14.3. Tests to Run Beyond Unit Tests

- **Security integration:** verify protected routes, tokens with wrong audience/issuer are rejected, and tenantId cannot be spoofed by clients.
- **Contract tests:** compare responses against OpenAPI, including Content-Type: application/problem+json, Cache-Control, and WWW-Authenticate.
- **Cache tests:** generate a 404 for a public resource, then publish a new document; verify cache delay/invalidation. For private resources, test two users in different tenants through the same CDN to guarantee no cross-tenant cache leaks.
- **Enumeration tests:** probe existing, non-existent, and deleted IDs, confirming status/body/headers do not expose internal classification; measure multi-sample timing if identified as a risk.
- **Lifecycle tests:** transition a public article from PUBLISHED to TEMPORARILY_HIDDEN to PERMANENTLY_WITHDRAWN, verifying codes and cache headers update per contract.
- **HEAD/conditional requests:** verify HEAD has no body and conditional GET never returns 304 for resources the caller cannot see.

Never force a 404 status just to pass a status test while skipping **data-layer permission queries**. A passing test on a non-existent resource does not prove the API resists **IDOR/BOLA** (Broken Object Level Authorization).

## 15. Practice Exercise: Designing a Status Visibility Policy

### 15.1. Problem Statement

An online learning platform exposes:

~~~text
GET    /v1/courses/{courseId}
GET    /v1/courses/{courseId}/lessons/{lessonId}
GET    /v1/me/submissions/{submissionId}
DELETE /v1/me/submissions/{submissionId}
GET    /v1/docs/{slug}
~~~

System rules:

- Courses have states **PUBLIC**, **DRAFT**, or **ARCHIVED**. PUBLIC is viewable by everyone; DRAFT is only for authorized instructors and admins; ARCHIVED may still be viewable by internal authorized staff.
- Submissions are private; students must never discover another student's submission ID.
- Docs at **/v1/docs/{slug}** are public and can be published, temporarily hidden, or permanently withdrawn. The system keeps tombstones for previously published public docs.
- Submission endpoints require Bearer authentication and enforce owner-scoped access.

**Provide the HTTP status and rationale** for these cases:

1. An unauthenticated visitor opens a PUBLIC course.
2. An unauthenticated visitor opens a DRAFT course.
3. A logged-in student without permission opens a DRAFT course.
4. A student calls GET on another student's submission.
5. A student calls GET on a submission ID that never existed.
6. A student calls GET on their own submission that has been hidden from the UI per policy.
7. A student forgets to send a token when calling GET /v1/me/submissions/{id}.
8. A user opens a docs slug that never existed.
9. A user opens a docs slug that was published and permanently withdrawn.
10. A user opens a docs slug that was only temporarily unpublished.
11. A user calls DELETE on their own submission twice.
12. A user sends HEAD to another student's submission.

### 15.2. Suggested Solutions

| Case | Suggested Answer | Explanation |
|---|---|---|
| 1 | **200** | Public course has a current representation |
| 2 | **404** | Policy does not disclose draft courses to external visitors |
| 3 | **404** | Conceals existence from callers without visibility rights |
| 4 | **404** | Private submission owned by someone else |
| 5 | **404** | Response identical to case 4 |
| 6 | **404** | Submission hidden per contract; do not leak history with 410 |
| 7 | **401** | Endpoint requires authentication; must include appropriate WWW-Authenticate |
| 8 | **404** | No public representation and no proof of permanent removal |
| 9 | **410** | Public tombstone confirms permanent withdrawal |
| 10 | **404** | Not confirmed gone forever; 410 does not fit |
| 11 | **204 then 204**, or **204 then 404** | Must align with DELETE contract; side effects must not duplicate |
| 12 | **404** and **no body** | HEAD enforces the same visibility policy as GET |

In case 2, if the system exposes a route requiring login before checking permissions even on draft courses, 401 could be chosen for unauthenticated callers; **the exercise assumes public course endpoints resolve public representations without requiring login**. Stating assumptions clearly prevents applying one status blindly to every architecture.

### 15.3. Extension Exercise: Spotting Leak Channels

The backend team fixed GET /v1/me/submissions/{id} to always return 404 for invisible IDs. However:

~~~text
GET /v1/me/submissions/777                 -> 404
HEAD /v1/me/submissions/777                -> 403
GET /v1/me/submissions?ids=777             -> {"count": 1}
GET /v1/me/submissions/777/attachments     -> 410
~~~

**Task:** identify ways existence leaks, then propose tests and contract fixes.

**Analysis:** HEAD 403 confirms different permission state than GET; count reflects out-of-scope records; 410 on attachments leaks deletion history. Apply the same visibility-scoped query to list/batch endpoints, return 404/conceal on sub-resources when the parent is invisible, align HEAD with GET on disclosable state, and add cross-route tests. **Do not merely tweak error text.**

## 16. Anti-Patterns and Review Checklist

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Returning 410 for every row with `deleted_at` | Leaks private resource history; confuses soft delete with permanent withdrawal | Classify public/private resources and lifecycles |
| Using 403 for "someone else's ID" and 404 for "missing ID" | Allows enumerating valid IDs | Query within visible scope, return unified 404 |
| Returning 404 even when token is missing, skipping WWW-Authenticate | Client does not know authentication is needed; breaks published security contract | Let auth layer return 401 when credentials are missing |
| Looking up by ID first, checking tenant second, returning detailed reason | Metadata leak; vulnerable to BOLA/IDOR | Enforce tenant/ACL condition in query and policy layer |
| 404 body contains ownerId, deletion state, or tenant | Leaks data despite unified status | Neutral ProblemDetail for clients, detailed internal logs |
| Public CDN caching per-user 404 responses | One user receives another's error or metadata | no-store/private policy, audit cache keys |
| Caching 410 too long for restorable URIs | Clients keep treating resource as gone | Use 404 when unsure; appropriate TTL/invalidation |
| Confusing CANCELED order status with missing resource | Loses ability to inspect existing order | 200 with business state, or appropriate action code |
| GET returns 404 while HEAD/batch returns 403/410 | Existence leaks via alternate paths | Contract-test all routes and HTTP methods |
| Relying on random UUIDs to skip authorization | Leaked ID in log/URL enables unauthorized access | Mandatory authorization on every request |

### Project Checklist for REST APIs

- [ ] Every resource group has a clear **public/private visibility, owner/tenant, and lifecycle policy**.
- [ ] Distinguishes **404 absent or undisclosed** from **410 permanently removed and permitted to disclose**.
- [ ] Defines 401/403 alongside 404; **WWW-Authenticate** works properly when auth is required.
- [ ] Filters resources by **trusted principal/tenant/ACL** before returning status for an ID.
- [ ] Error bodies omit **owner, tenant, deletion history, and internals** when concealing existence.
- [ ] GET, HEAD, sub-resources, batch, list, count, and search enforce identical visibility scope.
- [ ] Cache-Control is explicitly set for public 404/410 and private 404/401/403; tested through caches/CDNs.
- [ ] 410 is used only with solid evidence of **permanent removal**, not inferred from every DELETE.
- [ ] DELETE, PUT/PATCH have clear semantics/idempotency rather than forcing one status across methods.
- [ ] OpenAPI lists 404/410/401/403 responses matching real policy and uniform error schemas.
- [ ] Tests distinguish existing cross-tenant IDs, missing IDs, deleted IDs, invalid/expired tokens, HEAD/304, caching, and sub-routes.
- [ ] Logs, metrics, tracing, and rate limits detect enumeration without leaking sensitive data.

**Key takeaway:** **404 answers about both current representation *and* disclosure permission; 410 makes a stronger claim that the resource is permanently unavailable.** Before choosing a status code, ask whether the caller is allowed to know the resource existed or exists. Then express that policy consistently across queries, HTTP status, body, caching, OpenAPI, and test suites.
