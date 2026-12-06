# Changing URIs, Maintaining Aliases, and Controlled Client Migration

## 1. Changing a URI Is More Than Renaming a Route

An API currently serves orders at `GET /api/v1/orders/ord-42` and wants to move to `GET /orders/ord-42`. On the server, changing a route looks trivial; however, the old URI lives inside mobile SDKs, bookmarks, partner apps, caches, webhooks, and scripts. Deleting it immediately causes 404s; redirecting incorrectly can turn POST into GET, lose bodies or credentials, or cause duplicate writes.

**API evolution must preserve resource identity, HTTP semantics, data contracts, and access control throughout client migration.** Three key concepts:

- **Canonical URI:** the preferred path for new clients.
- **Alias:** the legacy URI continuing to locate the same resource/operation; either served directly or redirected safely after verification.
- **Controlled migration:** announcing the change, measuring clients still using the old path, upgrading SDKs in phases, and sunsetting only when risk is acceptable.

This lesson belongs to the **API Evolution** chapter of `INTEGRATION_API_REST`, applying resources/URIs, HTTP methods/status codes, caching, idempotency, OpenAPI, authentication/authorization, and Java/Spring testing.

**Objective:** distinguish 200 aliases from 3xx redirects; choose properly among 301/302/303/307/308; preserve query parameters and canonical links; prevent duplicate side effects across URIs; apply Deprecation/Sunset, Spring MVC, contract tests, telemetry, and rollbacks.

## 2. Defining "Same Resource" Precisely

Example:

```text
Old URI: /api/v1/orders/ord-42
New URI: /orders/ord-42
Resource: order ord-42 belonging to tenant T
```

Two URIs count as aliases in this lesson if they locate **one single business identity**, not two data copies. Keep these invariants consistent:

| Component | Requirement when using an alias |
| --- | --- |
| Identity and data | Never duplicate into two orders with independent state |
| HTTP methods | GET reads; POST/PUT/PATCH/DELETE retain published meaning |
| JSON contract | Never silently change types or required fields just because the path changed |
| Authorization | Identical owner/tenant and permission rules |
| Side effects | Shared service/transaction and idempotency mechanism |
| Responses | Status, errors, ETag, representation, and result URIs clearly defined |
| Related links | Prefer returning the **canonical URI** in new representations |
| Auditing | Record old/new URI to measure migration while executing the same domain operation |

**Changing a URI does not mean changing the entire API version.** If the move also alters domain models or breaks responses, evaluate it as a separate contract change—potentially needing a new version, compatibility adapter, or genuinely distinct endpoint. Never use an "alias" to mask a behavioral change that misleads old clients.

### Two Fundamentally Different Examples

1. `/api/v1/orders/{id} → /orders/{id}`: likely just a path rename with unchanged payloads and semantics; aliasing is relatively straightforward.
2. `/orders/{id} → /fulfillments/{id}`: likely a **different resource**, not a mere rename; if identity, permissions, and lifecycle differ, do not redirect blindly.

A **canonical URI** is an API design and discovery convention. HTTP does not force every resource to have a single URI, yet multiple addresses burden caches, logs, signatures, and documentation, so outputs should converge on one.

## 3. Direct 200 Alias or Redirect? Two Ways to Serve Legacy URIs

### A. Direct Alias Handling Returning 200

```http
GET /api/v1/orders/ord-42 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
ETag: "order-42-v17"
Link: </orders/ord-42>; rel="canonical"
Deprecation: @1799971200
Sunset: Thu, 01 Jul 2027 00:00:00 GMT

{"id":"ord-42","status":"CONFIRMED"}
```

The server accepts the old URI, invokes **the exact same service** as the new URI, and returns a normal response. Old clients need not understand redirects. `Link` with relation `canonical` advertises the preferred address to clients supporting that relation without **forcing** every HTTP client to jump automatically.

`Deprecation` and `Sunset` support the transition plan—they do not turn a 200 response into a redirect. In the example, `Deprecation: @1799971200` represents **January 15, 2027 UTC** as a Structured Field Date; `Sunset` marks planned end-of-support on **July 1, 2027 UTC**. These are **illustrative lesson dates**, not any real system's policy.

**Pros:** highly compatible with old SDKs/crawlers/clients, avoids method changes or token loss on redirects; easy rollback. **Cons:** two routes coexist, risk of diverging business logic, extra cache keys, fragmented telemetry, and long-term maintenance overhead.

### B. Redirect from Old URI to Canonical URI

```http
GET /api/v1/orders/ord-42 HTTP/1.1
Host: api.example.test

HTTP/1.1 307 Temporary Redirect
Location: /orders/ord-42
Cache-Control: no-store
```

Redirect-capable clients follow up with a request to `/orders/ord-42`. With `307`, the method cannot change on automatic redirect; for GET this is simple. Still, **not every client automatically follows redirects**. An SDK might return raw status 307 to callers, mobile HTTP stacks enforce redirect limits, or gateways block them.

**Pros:** server centralizes handling at one URI; clients can migrate automatically. **Cons:** adds a round-trip, depends on client behavior, header/body forwarding, cookies/CORS, and redirect caching. For write requests, these risks are far higher.

### Comparison

| Aspect | Direct 200 alias | 307/308 redirect |
| --- | --- | --- |
| Clients that do not follow 3xx | Keep working | May fail |
| POST with body | Easy to control via shared service | Depends on redirect support, auth, and body replay |
| Latency | No extra HTTP hop | Adds a round-trip unless redirect is cached |
| Measuring legacy URI calls | Count directly at alias | Count redirects, though cached 308s can hide later calls |
| Rollback | Routing change is relatively easy | Permanent redirects may stay cached |
| Representation caching | Can create two cache keys | Redirect and target have separate cache policies |
| Security | Must check permissions on alias | Must check permissions at target and validate `Location` |

**Practical recommendation:** during initial transition, favor **direct alias handling** for SDKs with unverified redirect behavior and for all write operations. After observing live clients, consider redirects for GET/HEAD where they provide clear value.

## 4. Choosing the Right Redirect Status by HTTP Method

You cannot change every URL with a single status while ignoring HTTP semantics:

| Status | Meaning | When clients auto-follow |
| --- | --- | --- |
| **301 Moved Permanently** | Permanent new address | Some user agents rewrite POST to GET for historical compatibility; avoid when method/body must stay intact |
| **302 Found** | Temporary redirect | Like 301: some clients may rewrite POST to GET |
| **303 See Other** | Points to another resource **to retrieve via GET** (except HEAD) | Fits POST-success redirecting to a result resource; **never** use to forward a write operation itself |
| **307 Temporary Redirect** | Temporary redirect | Method stays unchanged when followed; preserves body semantics |
| **308 Permanent Redirect** | Permanent redirect | Method stays unchanged when followed; sticky caching risk on rollback |

Example when migrating a **POST**:

```http
POST /api/v1/orders/ord-42/cancellation-requests HTTP/1.1
Content-Type: application/json
Idempotency-Key: "cancel-ord-42-8f6"

{"reason":"Changed mind"}
```

If the server responds with 301/302, a client may switch to `GET /orders/ord-42/cancellation-requests`, causing the mutation **not to execute** or returning wrong results. 307/308 preserve the method yet **do not guarantee** clients can replay streaming bodies, preserve credentials, or retain idempotency keys.

**Therefore, for write endpoints, keeping an internally handled alias is usually safer** than betting on redirect behavior across every client. If 307/308 is mandatory for writes, test every real client and gateway beforehand.

### 303 Differs from URI-Migration Redirects

A POST starting a report export can return `303 See Other` pointing to a job/result resource that the client subsequently **GETs**. That transitions to a **different read action**, rather than transparently migrating the POST from an old path to a new path. Never use 303 to replace a POST on a canonical path.

### Caching Pitfalls of "Permanent"

301 and 308 are cacheable under HTTP semantics unless directed otherwise; browsers or SDKs may also remember the new address. Emitting 308 prematurely can leave clients hitting the new address **even after a server rollback**. When testing, consider 307 with conservative cache headers, verify client behavior, and only then decide on 308. `Cache-Control: no-store` on redirect responses tells HTTP caches not to store them, though it cannot force every client app to erase saved URLs.

## 5. New URIs: Preserve Identity, Query Parameters, and Encoding

APIs rarely consist of bare paths alone. For example:

```http
GET /api/v1/orders/ord-42?include=items&sort=createdAt HTTP/1.1
```

If those query parameters remain meaningful at the canonical endpoint, the new URI must preserve them:

```http
Location: /orders/ord-42?include=items&sort=createdAt
```

Redirecting to `/orders/ord-42` while dropping `include=items` changes the representation the client expects. On collections, dropping `cursor`, `filter`, or `limit` can cause clients to reread page one or miss records.

**Edge cases to verify:**

- **Path variables:** IDs or slugs may contain characters needing percent-encoding; never concatenate raw untrusted input into URIs.
- **Queries:** preserve supported parameters, multi-value keys, `+` signs, and pre-encoded characters; never drop critical filters.
- **Fragments:** `#fragment` is never sent to the server in HTTP requests; the server cannot recover or forward client fragments.
- **Scheme/host:** moving from one origin to another requires re-verifying auth, CORS, TLS, cookies, signed URLs, and redirect policies.
- **Trailing slashes/casing:** define canonicalization clearly; prevent `/orders/42 → /orders/42/ → /orders/42` redirect loops.
- **Base paths and reverse proxies:** process `Forwarded`/`X-Forwarded-*` through trusted proxies when building absolute URLs; never trust client-controlled `Host` headers to redirect to arbitrary domains.

Prefer framework URI builders with **fixed configured destination paths/hosts** instead of caller-supplied `next` or `redirect` parameters. This also defends against **open redirects**.

## 6. Hypermedia: Guiding New Clients to the Canonical URI

Once the canonical endpoint is live, responses should advertise the new URI in discoverable links:

```json
{
  "id": "ord-42",
  "status": "CONFIRMED",
  "_links": {
    "self": {"href": "/orders/ord-42"},
    "collection": {"href": "/orders"},
    "items": {"href": "/orders/ord-42/items"}
  }
}
```

This is a HAL-style example. Even when accessed through alias `/api/v1/orders/ord-42`, the server can emit the canonical URI in `_links.self` **if the legacy client contract allows it**. Clients following `rel="self"` shift smoothly without hardcoding URL construction. However, older clients that hardcode routes or assert `self` equals the request URI may need a separate compatibility phase—never change it untested.

URI sources that must update in sync: `Location` after POST, `Link`/`_links` in responses, pagination `next/prev` URLs, export/job status links, webhook event payloads, OpenAPI `servers` and examples, client SDK configs, and emails/callbacks where applicable. **Do not let the server emit old URIs indefinitely** after switching canonical paths.

### `Location` vs. `Link` and `Content-Location`

- `Location` on 3xx indicates the redirect target; on 201 it typically indicates the created resource.
- `Link: <...>; rel="canonical"` describes a relation to the preferred URI without **making clients auto-follow like 3xx**.
- `Content-Location` identifies a URI for the enclosed representation under HTTP semantics; **never use it as a redirect mechanism instead of `Location`**.

When changing URIs while still serving JSON over aliases, server-published links are valuable migration tools—provided the client contract supports reading them.

## 7. Deprecation, Sunset, and Upgrade Docs

An active alias **does not mean permanent support**. Publish timelines clearly:

| Signal | Meaning |
| --- | --- |
| `Deprecation` response header | When the endpoint starts or is scheduled to stop being recommended |
| `Sunset` response header | When serving the legacy URI is expected to end |
| `Link rel="canonical"` and docs link | Preferred URI and upgrade guide; does not auto-redirect |
| OpenAPI `deprecated: true` | Marks legacy operation in specs and tooling |
| Changelog/SDK release notes | Proactive notice for clients that do not inspect headers |

```http
HTTP/1.1 200 OK
Deprecation: @1799971200
Sunset: Thu, 01 Jul 2027 00:00:00 GMT
Link: </orders/ord-42>; rel="canonical"
Link: </docs/migrations/orders-uri>; rel="help"
```

`@1799971200` represents **January 15, 2027 UTC** in Structured Field Date syntax; `Sunset` in HTTP-date is **July 1, 2027 UTC**. These are illustrative lesson dates. Deprecation does not immediately block requests; Sunset is a plan requiring support, tracking unmigrated clients, and communicating any adjustments.

## 8. Phased Migration Plan with Stop Criteria

Safe URI migration is not flipping on 308 on an arbitrary date. Break it into **observable, rollback-capable phases**:

| Phase | Server | Client/Contract | Gate criteria to advance |
| --- | --- | --- | --- |
| **0. Discovery** | Inventory routes, methods, ACLs, caches, SDKs, integrations | Identify owners and versions of old clients | Traffic baseline and risk list established |
| **1. Parallel run** | New canonical + old alias on same service; verify parity | Publish updated OpenAPI, deprecation, migration guide | No meaningful behavior or security divergence |
| **2. Migration** | Emit canonical URI in `Location`/links, measure old path | Release SDKs, migrate web/mobile/partners, update callbacks | Legacy traffic drops; no spike in 4xx/5xx |
| **3. Final warning** | Keep compatibility; emit planned Sunset | Remind partners still hitting old routes; handle exceptions | Key clients inventoried and remaining risk assessed |
| **4. Retire alias** | Per policy, return 410/404 or proven safe redirect | Verify new clients never hit legacy route | Incident response and support docs ready |

Dates in this lesson are **illustrative**, not a universal SLA. When legacy clients cannot be observed (e.g., long-offline mobile apps), align support windows with app lifecycles rather than waiting for "absolute zero traffic."

### Rollback Decisions

- With a **direct alias**, keep both routes active after pausing migration push; avoid deleting data or changing IDs.
- With **307**, switching back from redirect to 200 is relatively easy; some clients may have persisted the canonical URL from `Location`.
- With **301/308**, clients/caches may keep using the new URI even after the server stops redirecting; a server-only rollback may not undo client-cached targets.
- With **write endpoints**, rollback must re-verify deduplication and result mapping, not just flip routes.

**Critical gating:** a rollout is not done just because `curl` passes. Monitor old SDKs, mobile OS/browsers, customer integrations, gateways, and confirmed write outcomes.

## 9. Write Operations Across Two URIs: Idempotency by Intent, Not Path

Suppose a cancellation request goes through the legacy alias and times out. Reading the migration guide, the client retries via the new URI:

```http
POST /api/v1/orders/ord-42/cancellation-requests HTTP/1.1
Idempotency-Key: "cancel-ord-42-8f6"
Content-Type: application/json

{"reason":"Changed mind"}
```

Followed by:

```http
POST /orders/ord-42/cancellation-requests HTTP/1.1
Idempotency-Key: "cancel-ord-42-8f6"
Content-Type: application/json

{"reason":"Changed mind"}
```

If the service keys idempotency by **raw URL**, both requests look distinct and create **two cancellation requests**. When two URIs alias **the same operation**, idempotency must key on normalized business intent, for example:

```text
scope = tenantId + authenticatedPrincipal + logicalOperation
        + Idempotency-Key

fingerprint = canonicalizedRequestSemantics
logicalOperation = "create-cancellation-request"
```

This is a suggested model; exact scoping and TTL must be published. Never share keys across non-equivalent operations. Different payloads reusing the same key must be rejected per policy rather than replaying the result of a different intent.

**Guarantees to maintain:**

1. Both paths invoke **the same service/transaction**; zero separate data stores or queues.
2. Unique constraints or transactions prevent races from concurrent requests across the two URIs.
3. `Location` on created results points to the canonical URI, while key replays return the same resource/status per contract.
4. Authorization and quotas apply identically so the legacy alias cannot become a bypass.
5. On timeout, clients check status/idempotency before retrying side-effecting calls.

For PUT/PATCH, also preserve ETag and `If-Match` semantics: resource versions must not split into **two independent version lines** merely because routes differ. Changing URIs must never silently drop precondition checks or change PATCH format.

## 10. Security When Migrating Paths or Origins

URI migration sometimes changes hosts too: from `https://legacy-api.example.test/orders` to `https://api.example.test/orders`. That is far more than a router edit. Review these areas:

| Risk | Scenario | Control |
| --- | --- | --- |
| **Dropped Authorization** | HTTP client strips auth header when following cross-origin redirects | Test per SDK; prefer same-origin alias or explicit new auth config |
| **Credential/body leak** | Redirects to untrusted host via manipulated query or `Host` | Allowlist origins, enforce TLS, hardcode target URLs, never redirect raw input |
| **Cookie/CORS** | Domain, `SameSite`, and preflights change | Design cookie scopes/CORS/CSRF; test in real browsers |
| **ACL bypass** | Legacy route hits old filter; new route hits new filter | Share security policy; test both paths |
| **Shared cache** | Alias and canonical have different cache keys/policies | Prevent private leaks; align `Cache-Control`/`Vary`/ETag |
| **IDOR** | Redirect discloses existence of unauthorized resource ID | Check permissions before disclosing sensitive content; never infer auth from URL |
| **Request signing** | HMAC signs method/path so new URI breaks signature | Define canonical path in signatures; support controlled dual period |
| **Webhooks/callbacks** | Receivers allowlist URLs or refuse 3xx | Update configs/contracts; never assume webhook senders follow redirects |

A 307/308 redirect **preserves HTTP method semantics**, yet does not guarantee streaming bodies replay, tokens stay attached, or CSRF/cookies stay valid. For sensitive APIs, **prefer direct alias handling** or confirmed client upgrades before redirecting write methods.

Never drop tenant checks on an old URI because "it's just a compatibility layer." An alias kept alive for six months remains a production endpoint subject to full authentication, authorization, quota, validation, and audit requirements.

## 11. Java/Spring: Alias and Canonical Sharing One Service

In Spring MVC/Java 17+, keep two GET mappings while **unifying business logic and authorization** in one service. Example omits imports/DI and project abstractions:

```java
record OrderView(UUID id, String status) {}
record VersionedOrder(OrderView body, String strongEtag) {}

@RestController
class OrderController {
    private final OrderQueryService queries;
    private final CancellationService commands;
    OrderController(OrderQueryService queries, CancellationService commands) {
        this.queries = queries;
        this.commands = commands;
    }

    @GetMapping("/orders/{id}")
    ResponseEntity<OrderView> current(@PathVariable UUID id,
                                      Authentication caller) {
        return render(id, caller, false);
    }

    @GetMapping("/api/v1/orders/{id}")
    ResponseEntity<OrderView> legacy(@PathVariable UUID id,
                                     Authentication caller) {
        return render(id, caller, true);
    }

    private ResponseEntity<OrderView> render(
            UUID id, Authentication caller, boolean legacy) {
        VersionedOrder o = queries.findAuthorized(id, caller);
        ResponseEntity.BodyBuilder response = ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .eTag(o.strongEtag());
        if (legacy) {
            response.header("Deprecation", "@1799971200")
                .header("Sunset", "Thu, 01 Jul 2027 00:00:00 GMT")
                .header(HttpHeaders.LINK,
                    "</orders/" + id + ">; rel=\"canonical\"");
        }
        return response.body(o.body());
    }

    @PostMapping(path = {
        "/orders/{id}/cancellation-requests",
        "/api/v1/orders/{id}/cancellation-requests"
    }, consumes = "application/json")
    ResponseEntity<Void> createCancellation(
            @PathVariable UUID id,
            @RequestHeader("Idempotency-Key") String key,
            @Valid @RequestBody CancellationBody body,
            Authentication caller) {
        UUID created = commands.createIdempotently(id, caller, key, body);
        return ResponseEntity.created(URI.create(
            "/orders/" + id + "/cancellation-requests/" + created)).build();
    }
}
record CancellationBody(@NotBlank String reason) {}
```

`findAuthorized` verifies owner/tenant; `createIdempotently` enforces state, permissions, fingerprint by **logical operation**, unique constraints, and transactions. Neither path creates separate resources. `Location` after POST points to the canonical URI. Code uses real UUIDs, while `ord-42` in HTTP snippets is illustrative. ETags must match representations; when adding conditional GET/304, enforce identical precondition rules across both alias and canonical routes.

If redirecting GET on a different route, Spring can return:

```java
return ResponseEntity.status(HttpStatus.TEMPORARY_REDIRECT)
    .location(URI.create("/catalog/items/" + validatedUuid))
    .cacheControl(CacheControl.noStore())
    .build();
```

Do not mount this redirect on the same mapping as the 200 alias above. For complex queries, use URI builders with parameter allowlists and proper encoding rather than concatenating raw input. For POSTs with bodies, keep internal alias handling until client redirect behavior is verified; gateway configs must likewise enforce identical auth, method, and idempotency rules.

## 12. OpenAPI: One Canonical Operation, One Legacy Operation

While the server supports both, **document both paths**. Mark the legacy operation `deprecated: true` and assign distinct `operationId`s to prevent codegen collisions:

```yaml
openapi: 3.0.3
info: {title: Orders API, version: 1.0.0}
paths:
  /orders/{id}:
    get:
      operationId: getOrder
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Order at canonical URI
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
  /api/v1/orders/{id}:
    get:
      operationId: getOrderLegacy
      deprecated: true
      description: Compatibility alias, planned sunset 2027-07-01
      parameters:
        - in: path
          name: id
          required: true
          schema: {type: string, format: uuid}
      responses:
        '200':
          description: Same resource, includes migration metadata
          headers:
            Deprecation: {schema: {type: string}}
            Sunset: {schema: {type: string}}
            Link: {schema: {type: string}}
          content:
            application/json:
              schema: {$ref: '#/components/schemas/Order'}
components:
  schemas:
    Order:
      type: object
      required: [id, status]
      properties:
        id: {type: string, format: uuid}
        status: {type: string}
```

This excerpt omits security schemes, POST, and full status/error sets. If the old route switches to 307, **update OpenAPI responses to 307 + `Location`** rather than still claiming 200. `deprecated: true` is metadata and does not make Spring emit `Deprecation` headers. New generated SDKs can hide legacy methods via generator options, while server compatibility routes remain tested.

## 13. Contract Tests: Valid Requests, Shared Intent, Zero Auth Leaks

Key test groups:

| Case | Assertion |
| --- | --- |
| Old/new GET | Same resource, consistent payload/ETag |
| GET alias | Includes Deprecation, Sunset, and canonical Link |
| Collections | Query filters/sort/cursor preserved |
| 307/308 when used | Valid Location, no redirect loops, clients handle it |
| Old/new writes | Shared operation; resulting Location is canonical |
| Idempotency | POST across both paths with same key creates only one resource |
| Authorization | Alias never bypasses tenant/owner permissions |
| Preconditions | If-Match/ETag retain meaning on both |
| SDK/browser | Method, body, tokens, and cookies survive redirects |
| Retirement | 404/410 and docs follow policy; no ID leaks |

### MockMvc: Alias Returns Identical Data

```java
@Test
void oldGetIsCompatibleWithNew() throws Exception {
    UUID id = seedOrderFor("owner");
    String expected = mockMvc.perform(get("/orders/{id}", id)
            .with(user("owner")))
        .andExpect(status().isOk()).andReturn()
        .getResponse().getContentAsString();

    mockMvc.perform(get("/api/v1/orders/{id}", id)
            .with(user("owner")))
        .andExpect(status().isOk())
        .andExpect(header().string("Deprecation", "@1799971200"))
        .andExpect(header().string("Link",
            containsString("rel=\"canonical\"")))
        .andExpect(content().json(expected));
}
```

### MockMvc: Same-Key POST Across Both URIs

```java
@Test
void legacyAndCanonicalPostDoNotDoubleCreate() throws Exception {
    UUID id = seedCancellableOrder();
    String key = "cancel-42-a";
    String body = "{\"reason\":\"Changed mind\"}";

    String oldLocation = createCancellation(
        "/api/v1/orders/" + id + "/cancellation-requests", key, body);
    String newLocation = createCancellation(
        "/orders/" + id + "/cancellation-requests", key, body);

    assertEquals(oldLocation, newLocation);
    assertEquals(1, countCancellationRequests(id));
}
```

`createCancellation` is a hypothetical fixture issuing an authorized MockMvc POST, asserting 201, and returning `Location`. Add **concurrent** dual-path tests to verify unique constraints, plus negative tests from another tenant. Asserting HTTP 201 alone is insufficient: verify row, event, and side-effect counts.

## 14. Observing and Retiring the Alias

Before closing the legacy route, track **traffic by route template, method, client type/SDK version**, 2xx/3xx/4xx/5xx rates, redirect failures, 401/403s, retry/idempotency collisions, and latency. Separate monthly batch callers from daily traffic; check whether responses/links still emit legacy URIs. Never use resource IDs, tokens, Cookies, or sensitive raw queries as metric labels.

When the old route **genuinely stops being available**, `410 Gone` can communicate that explicitly:

```http
HTTP/1.1 410 Gone
Content-Type: application/problem+json
Cache-Control: no-store
Link: </docs/migrations/orders-uri>; rel="help"

{"type":"https://api.example.test/problems/legacy-uri-retired",
 "title":"Legacy path retired","status":410}
```

`410` is optional: use 404 when policy requires concealing whether a resource ever existed. Keeping 308 still leaves a compatibility route to maintain and monitor—do not treat it as fully deleted. Retire aliases only once critical clients have migrated, security/errors/idempotency are stable, support ownership is assigned, and rollback exists. Sunset dates are plans that may need adjustment based on real impact.

## 15. Exercise: Migrating URIs for an Orders API Suite

Migrating from:

```text
GET  /api/v1/orders/{id}        -> GET  /orders/{id}
GET  /api/v1/orders?cursor=...  -> GET  /orders?cursor=...
POST /api/v1/orders/{id}/cancellation-requests
     -> POST /orders/{id}/cancellation-requests
```

Mobile updates slowly, one partner refuses to follow POST redirects, and data is multi-tenant. **Tasks:**

1. Pick 200 alias or 307/308 per endpoint; explain why 301/302 must not be used for POST.
2. Write HTTP responses for an alias with Deprecation/Sunset/Link and a GET redirect preserving query/cursor.
3. Write a Spring controller using a shared service and cross-path idempotency keys for POST.
4. Design checks for auth/tenant, CORS, caching, ETag, and old/new OpenAPI.
5. Build a timeline: discovery → parallel run → SDK migration → warnings → sunset; define rollback criteria.
6. Write negative tests: different-tenant caller, redirect dropping headers, duplicate POST when retrying via new URI.

**Grading rubric:** URI/redirect semantics 25; write idempotency 20; security/query/cache 20; Java/OpenAPI/tests 20; rollout/rollback 15.

## 16. Self-Check Questions

1. How do a 200 alias and a 307 redirect differ for an SDK that does not follow redirects?
2. Why can 301/302 be dangerous for POST? What is 303 used for?
3. How do 307 and 308 differ when rolling back?
4. Why can scoping idempotency by raw path create duplicates when both old and new URIs are called?
5. What happens if a redirect drops `cursor` or breaks percent-encoding?
6. How do `Location`, `Link rel="canonical"`, and `Content-Location` differ?
7. How does Deprecation differ from Sunset, and does `deprecated: true` in OpenAPI emit headers automatically?
8. Why can redirecting to a new origin drop `Authorization` or cookies?
9. Which test proves an alias does not bypass tenant authorization?
10. When is 410 appropriate vs. 404? How does 308 caching affect rollbacks?
11. Which metrics should inform the decision to shut down a legacy route?

**Key takeaways:** changing a URI is an **integration contract change**, not just a router edit. Use **canonical URIs + compatibility aliases + deprecation/sunset notices + telemetry** to migrate clients gradually. For write requests, prefer internal aliases while preserving authorization, HTTP preconditions, and idempotency; redirect only after verifying clients. Cutover finishes when the ecosystem has transitioned safely and recovery plans remain ready.
