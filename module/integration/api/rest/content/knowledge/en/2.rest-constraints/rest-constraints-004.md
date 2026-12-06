# Cacheable and Declaring Cacheability

## Scope and Objectives

In the **REST Constraints** chapter of the **INTEGRATION_API_REST** module, this lesson explains the **cacheable** constraint: information in a response must let components know whether the result may be cached and reused. The goal is to reduce network traffic and processing load while preserving accurate data semantics.

The module focuses on REST API design around resources, URIs, HTTP methods, and status codes, with clear data contracts. In this lesson, caching is examined from the perspective of the HTTP contract between clients, origin servers, and intermediaries. Examples use public products and personal profiles; the Java/Spring section illustrates how to declare policies in responses.

After this lesson, you will be able to:

- Distinguish storing a response, reusing it while fresh, and revalidating with the origin.
- Explain `public`, `private`, `no-store`, `no-cache`, `max-age`, `s-maxage`, and `must-revalidate` accurately.
- Use `ETag`, `Last-Modified`, and conditional requests to understand the `304 Not Modified` flow.
- Recognize the roles of cache keys, `Vary`, caller identity, and invalidation.
- Treat cache policy as part of the API contract rather than an optimization toggle tacked on at the end of a project.

## 1. Cacheable Is an Architectural Constraint

### 1.1. The Problem Caching Solves

Suppose many clients read information about the same product:

```http
GET /products/prd-10 HTTP/1.1
Host: api.example.test
Accept: application/json
```

If the data rarely changes, having every request hit the origin, query the database, and transfer the exact same payload wastes resources. A cache can keep an eligible response and serve subsequent requests, or ask the origin whether the stored copy is still usable.

Benefits can include fewer origin hits, lower latency, and reduced data transfer. The trade-off is that clients may read a stale representation within the time window permitted by policy. If cache directives are unclear, components may reuse wrong data or miss valid reuse opportunities.

REST's cacheable constraint requires that cacheability be defined, explicitly or implicitly according to applicable rules. This does not mean every response must be cached, nor does it require every response to invent a header literally named `cacheable`.

For HTTP APIs, methods, status codes, and cache headers work together to supply that information. Although HTTP defines defaults and heuristics for certain cases, declaring policies explicitly generally makes the API contract easier to understand and control.

### 1.2. HTTP Caches vs. In-Application Caches

| Cache Type | Examples | Who Directly Uses It? |
| --- | --- | --- |
| Private HTTP cache | Browser or HTTP client cache dedicated to one user | That client |
| Shared HTTP cache | Reverse proxy, gateway, or CDN storing responses to serve multiple requests | Multiple clients per cache policy |
| In-application data cache | Caching query results or objects in memory, Redis, or Caffeine | Server-side application code |

`Cache-Control` in a response states policy for HTTP caches. It does not turn Redis on or off, clear query caches, or replace client-library cache configurations.

Likewise, `@Cacheable` in Spring relates to caching server-side method call results. Adding that annotation alone does not declare an HTTP cache policy to browsers or proxies.

### 1.3. A Cached Response Is a Specific Representation

The resource `/products/prd-10` can have multiple representations: JSON or another format, Vietnamese or English, public data or data tied to caller permissions.

A cache must reuse the right representation for the right request. Two requests sharing the same path is not enough to prove they may share a response.

## 2. Three Decisions to Separate

Do not replace these three questions with a single claim that "this API has caching":

1. **May the response be stored?** Does the policy permit private or shared caches to retain this response?
2. **May it be reused without asking the origin?** Is the stored copy still fresh and matching all conditions of the current request?
3. **If revalidation is needed, how is it verified?** Is there a validator to query the origin without re-transferring the entire body?

For example:

```http
Cache-Control: private, no-cache
ETag: "profile-v7"
```

A private cache may store the response, but must revalidate successfully before each reuse due to `no-cache`. Shared caches must not store this response due to `private`.

By contrast:

```http
Cache-Control: no-store
```

directs caches not to store the response at all. This does not mean "storable, but must check before use."

Whether a response may be stored also depends on other HTTP rules, including method, status code, request headers, and cache capabilities. A lifetime header does not turn every response into one reusable in every situation.

## 3. Important Cache-Control Directives

### 3.1. Storage Scope and Reuse Conditions

The table below describes response directives without special field-name lists.

| Directive | Primary Meaning | What Must Not Be Inferred |
| --- | --- | --- |
| `public` | Allows shared caches to store the response when remaining rules permit | Does not prove the body is actually public data; does not override `no-store` or `private` |
| `private` | Shared caches must not store; private caches may store absent other restrictions | Does not encrypt data and does not set freshness lifetime by itself |
| `no-store` | Caches must not store this response | Not a command to purge every older copy stored previously |
| `no-cache` | May be stored, but must not be reused without successful revalidation with origin | Not synonymous with prohibiting storage |
| `must-revalidate` | Once stale, must not be reused without successful revalidation | Does not force contacting origin while the response is still fresh |

A helpful mnemonic:

- `no-store` governs **storing**.
- `no-cache` governs **revalidation before reuse**.
- `private` governs **which caches may store**.
- `must-revalidate` constrains **reuse after freshness expires**.

`no-store` is a directive for HTTP-compliant caches. It does not replace authorization, control storage outside HTTP caches, or automatically purge a response previously served under a different policy.

### 3.2. Freshness Lifetime

| Directive or Header | Role |
| --- | --- |
| `max-age=60` | Sets maximum freshness lifetime to 60 seconds based on response age |
| `s-maxage=300` | Sets freshness lifetime for shared caches; there it takes precedence over `max-age` and `Expires` |
| `Expires` | States freshness expiration as an HTTP date/time; `max-age` takes precedence when both appear |
| `Date` | Timestamp associated with message origination at origin, used in age calculation per HTTP rules |
| `Age` | Information about response age per HTTP caching rules, helping recipients compute remaining freshness |

The unit for `max-age` and `s-maxage` is seconds.

For example:

```http
Cache-Control: public, max-age=60, s-maxage=300
```

Private caches apply a 60-second freshness lifetime; shared caches apply 300 seconds. This is not a promise that every recipient gets a fresh 60 or 300 seconds starting from receipt. A response may already have accumulated age when received.

Another example:

```http
Cache-Control: max-age=0
```

does not forbid storage. The response becomes stale immediately; to strictly govern revalidation before reuse, understand directives like `no-cache` or `must-revalidate` rather than treating `max-age=0` as their synonym.

### 3.3. What Does Omitting Cache-Control Mean?

Omitting `Cache-Control` does not mean `no-store`. Under HTTP conditions, certain responses, such as some `200` or `404` responses, can be cached with heuristic freshness applied.

Consequently, an endpoint creating resources can hit a confusing case: a cache previously stored a `404`, and after creation finishes, a client still receives the old `404`. Policies for error responses also need attention, not just success responses.

Do not rely on guessing "clients probably won't cache it." Declare policies explicitly wherever cache behavior affects business correctness.

## 4. Freshness Does Not Mean Absolute Latest Data

### 4.1. Fresh and Stale

A **fresh** response is one still within the period a cache is allowed to reuse under policy and applicable conditions. A **stale** response has exceeded that period.

These two states are caching concepts, not absolute assertions about origin data:

- A response that is still fresh can differ from the latest data if the origin just updated.
- A stale response may still match current data byte-for-byte, yet must go through revalidation or allowed stale-reuse rules.

Conceptually, the check is:

```text
fresh when current_age < freshness_lifetime
```

HTTP specifies age calculation rules accounting for timestamps, transit time, and cache residence time. Do not implement it simply as "now minus when the last client received the body" while ignoring `Date` and `Age`.

### 4.2. Example with Age

```http
HTTP/1.1 200 OK
Date: Tue, 17 Nov 2026 03:00:00 GMT
Cache-Control: public, max-age=60
Age: 50
Content-Type: application/json

{"id":"prd-10","name":"Keyboard"}
```

Ignoring additional transit time for illustration, the response has about 10 seconds of freshness left, not 60 seconds starting at receipt. An intermediary cache must not make a response "younger" by discarding accumulated age.

### 4.3. Choosing Lifetimes Based on Business Needs

| Data | Question Before Choosing Policy |
| --- | --- |
| Rarely changing public catalog | How long is showing stale info acceptable? |
| Reference pricing or inventory | Does displayed data differ from what must be checked at checkout? |
| Order status | Does the client need to see a just-performed change immediately? |
| User profile | May the client store it, and must it revalidate on every reuse? |
| Response containing restricted data | Is `no-store` needed instead of merely a short TTL? |

TTLs must align with API guarantees. Cached inventory shown for browsing cannot replace stock reservation checks when committing an order.

## 5. Validators and Origin Revalidation

### 5.1. ETag and Last-Modified

A **validator** enables a client or cache to ask whether a stored representation is still suitable.

- `ETag` is an opaque value, meaning clients must not infer structure or derive business meaning from the string.
- `Last-Modified` gives a server-published modification timestamp and can be used with time-based conditions.

For example:

```http
ETag: "prd-10-vi-r7"
Last-Modified: Tue, 17 Nov 2026 02:55:00 GMT
```

An ETag is enclosed in double quotes. The string does not have to be a database hash or follow any specific version format. The server must ensure the validator accurately reflects the representation it applies to.

A **strong ETag** (without the `W/` prefix) must satisfy strong comparison semantics for the representation. A **weak ETag**, such as `W/"prd-10-r7"`, indicates semantic equivalence as appropriate without promising byte-for-byte identity.

Do not take a single database row's version number as a strong ETag if the response includes other data that can change without bumping that row version. Language, format, aggregated fields, and representation transforms must also be reflected when generating validators.

`Last-Modified` has limited time resolution; multiple updates within the same second or inaccurate modification timestamps can make it less suitable than a properly designed ETag.

### 5.2. Conditional GET Flow

First read by the client:

```http
GET /products/prd-10 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
```

Origin returns:

```http
HTTP/1.1 200 OK
Date: Tue, 17 Nov 2026 03:00:00 GMT
Cache-Control: public, max-age=60
ETag: "prd-10-vi-r7"
Vary: Accept-Language
Content-Type: application/json

{"id":"prd-10","name":"Keyboard"}
```

When revalidation is required, the client sends:

```http
GET /products/prd-10 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
If-None-Match: "prd-10-vi-r7"
```

If the matching representation still satisfies the validator:

```http
HTTP/1.1 304 Not Modified
Date: Tue, 17 Nov 2026 03:01:05 GMT
Cache-Control: public, max-age=60
ETag: "prd-10-vi-r7"
Vary: Accept-Language
```

`304` has no response body. The cache reuses the stored body, updates metadata per HTTP rules, and determines future reuse eligibility. An application using a cache-aware HTTP client may see the combined content directly instead of handling an empty `304`.

If the representation changed, the origin returns `200` with the new body and validator. Querying the origin still incurs network cost and potentially processing cost; revalidation primarily saves body transmission, not necessarily all backend queries.

### 5.3. Conditions and Limits

`If-Modified-Since` can be used alongside `Last-Modified`. When a request includes `If-None-Match`, that condition takes precedence; do not combine conditions in custom ways that accidentally return `304` for a changed representation.

`304 Not Modified` applies to conditional read requests such as `GET` or `HEAD`; do not use it as a generic signal meaning "no operation changed anything."

`If-None-Match` in read flows uses comparison rules suitable for caching, which can work with weak validators. Do not confuse it with `If-Match` for protecting concurrent writes: strong comparison and write-precondition semantics are a separate topic.

Validators are not authentication credentials. The server must still verify the caller has permission to receive the representation before returning data or confirming the condition. Knowing an ETag beforehand does not grant read access to a resource.

## 6. Cache Keys and Vary: Selecting the Right Stored Copy

### 6.1. URI Is the Starting Point, Not Always the Whole Key

An HTTP cache uses the method and target URI to identify matching responses, alongside other factors per applicable rules. For `GET` APIs, the URI includes the query string:

```text
/products?page=1&size=20
/products?page=2&size=20
```

These are two distinct targets. Cache configurations must not arbitrarily strip query parameters when they alter the representation, such as page, filter, or sort order.

Host also matters. Two URIs across two tenants or two origins must not be merged simply because their paths match.

### 6.2. When Request Headers Alter the Representation

Suppose the same URI returns product names localized by language:

```http
Vary: Accept-Language
```

This header informs caches that response selection depends on the request's `Accept-Language` header. A Vietnamese copy must not be served to an English request merely because the URI matches.

If content negotiation also depends on `Accept`, the response may need:

```http
Vary: Accept, Accept-Language
```

If compression or transformation happens at another layer, layers must coordinate to preserve consistent variance metadata, such as `Vary: Accept-Encoding` when appropriate. Never overwrite and wipe out `Vary` values added by an earlier layer.

`Vary` does not set a TTL and does not grant read authorization. It only declares which header dimensions affect representation selection. Adding unnecessary dimensions fragments the cache and lowers reuse rates.

### 6.3. Validators Must Belong to the Right Variant

If Vietnamese and English responses have different bodies, they cannot share the same strong ETag and be treated as the same representation. During revalidation, the origin must select the right variant before evaluating the validator.

A classic bug:

```text
Request A: Accept-Language: vi → Vietnamese body, ETag "r7"
Request B: Accept-Language: en → English body, ETag "r7"
```

If validators are misapplied and the cache key omits language, clients may receive the wrong body or an invalid `304`. The fix is designing representation selection, `Vary` metadata, and validators together; fixing only one of the three may not resolve the bug.

## 7. Per-User Data and Shared Caches

### 7.1. Same URI Does Not Mean Same Data

```http
GET /me HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
```

The URI `/me` can return two completely different profiles depending on the caller. If a shared cache keys solely on path and stores the response as public data, a subsequent user may receive the previous user's data.

A policy allowing private caches to store while requiring revalidation before each reuse can be:

```http
Cache-Control: private, no-cache
```

If the contract prohibits storing the response in HTTP caches, choose:

```http
Cache-Control: no-store
```

These are two different decisions. Which to choose depends on data and UX requirements, not solely on whether the endpoint is authenticated.

`private` distinguishes private caches from shared caches; it does not create separate per-account keys within the same browser. When a user logs out or switches accounts, reuse policies, current identity, and client behavior must still be considered. A fresh personal response at `/me` does not automatically become valid for the next account.

### 7.2. Authorization and Cookie Do Not Replace Policy

HTTP has specific constraints for shared caches and requests containing `Authorization`. Reuse can be enabled by appropriate response directives, such as `public` or `s-maxage`, under conditions defined by the specification.

Therefore, neither conclude "having Authorization guarantees nothing is cached," nor add `public` just to raise cache hit rates on personal data. Only advertise shared cacheability when the representation truly has the same meaning for all served parties and the policy meets access requirements.

Similarly, the presence of `Cookie` or `Set-Cookie` is not automatically equivalent to `Cache-Control: no-store`. If data depends on session or user, responses need an explicit policy and aligned intermediary configuration.

Do not treat `Vary: Authorization` or `Vary: Cookie` as the sole safeguard replacing a decision on whether caches may store that data. Storage scope, variant selection, and authorization are responsibilities that must work together.

## 8. Data Updates and Invalidation

### 8.1. TTL Accepts a Window of Stale Data

Suppose a product response is cached with `max-age=60`. Ten seconds later, an administrator renames the product at the origin. A cache holding the still-fresh copy may continue serving the old name within the allowed window.

A new ETag on the origin is not automatically pushed to every cache. It takes effect only when a revalidation exchange or fresh fetch occurs. Hence, adding ETag alone cannot promise every client sees changes immediately.

### 8.2. Not Every Related URI Is Automatically Purged

HTTP defines invalidation rules for a target URI when a cache observes write operations and responses meet standard conditions. That does not mean every cache sees the write request, or that every URI containing related data refreshes automatically.

For example, editing `/products/prd-10` can affect:

- The product's detail representation.
- A listing page `/products?page=1&size=20`.
- A search result `/products?category=keyboards`.
- An aggregated category representation.

Caches do not understand all business relationships between URIs. Depending on requirements, systems combine appropriate TTLs, revalidation, infrastructure purging, or versioned URIs for immutable content.

Purging a CDN also does not delete copies residing in private client caches. Freshness commitments must consider the full response delivery path, not just caches directly controlled by the team.

### 8.3. Stale Is Not an Unconditional Right to Reuse

Once a response is stale, a cache normally needs to revalidate or refetch before serving. Certain HTTP conditions or extensions may allow serving stale copies within bounded limits; never assume caches may always serve old copies when the origin fails.

If a response carries `must-revalidate`, caches must obey the revalidation requirement once stale. When revalidation fails, they must not arbitrarily return the stale copy as if still valid.

If an API allows serving stale data for higher availability, publish the exact scope and verify component support. That is a business decision about acceptable staleness, not just a performance switch.

## 9. Declaring Policies in Java/Spring

### 9.1. Public Response with Freshness Lifetime and ETag

The snippet below sits in a Spring MVC controller, illustrating metadata for an endpoint returning a single public JSON representation that does not vary by identity or language. `catalog`, `ProductSnapshot`, and `ProductView` are illustrative domain types; configuration, imports, and service implementation are omitted.

```java
@GetMapping(
    value = "/public/products/{id}",
    produces = MediaType.APPLICATION_JSON_VALUE
)
public ResponseEntity<ProductView> getPublicProduct(
        @PathVariable("id") String id) {
    ProductSnapshot snapshot = catalog.getPublicSnapshot(id);

    CacheControl policy = CacheControl
            .maxAge(60, TimeUnit.SECONDS)
            .cachePublic();

    return ResponseEntity.ok()
            .cacheControl(policy)
            .eTag(snapshot.getEtag())
            .body(snapshot.getBody());
}
```

`CacheControl`, `MediaType`, and `ResponseEntity` come from Spring HTTP; `TimeUnit` is `java.util.concurrent.TimeUnit`. The service must provide a body and consistent ETag for that exact representation; do not generate a new random ETag on every request when the body has not changed.

Spring MVC supports conditional request handling when returning a `ResponseEntity` with an appropriate validator. Test the actual behavior of the endpoint and any filters or proxies involved, rather than writing naive string comparisons that handle only one form of `If-None-Match`.

If the endpoint later chooses language or format from request headers, variant selection, `Vary`, and matching validators must be added. Never keep a "single public representation" assumption once the contract changes.

### 9.2. Non-Storable Response

Example of a profile endpoint with a policy forbidding HTTP cache storage:

```java
@GetMapping("/me")
public ResponseEntity<ProfileView> getProfile(Principal principal) {
    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(profiles.getFor(principal.getName()));
}
```

This example assumes the security layer requires authentication for `/me` and the service performs necessary permission checks. `Principal` is from `java.security`. The snippet only illustrates response policy, not a complete security application.

If the contract permits storing in private caches while requiring revalidation on every reuse, `private, no-cache` can be declared instead of `no-store`. Do not stack directives with different meanings just to make headers look "stronger"; choose the exact desired behavior.

## 10. How to Test a Cache Contract

The scenarios below are example checks during API implementation. They distinguish declared policy, reuse conditions, and read permissions.

| Scenario | What to Verify |
| --- | --- |
| First read of a public product | Does the response have the expected policy, validator, and variant metadata? |
| Repeat read while stored copy is fresh | Does the cache reuse the right copy for the right request and scope? |
| Revalidate with unchanged ETag | Does conditional GET receive `304` with no body and appropriate metadata? |
| Revalidate after content changes | Does it receive `200`, new body, and matching validator? |
| Request changing language | Is the right representation chosen without serving another language's copy? |
| Two accounts calling `/me` | Is serving another identity's response prevented, even when switching accounts on one client? |
| `404` response before resource creation | Does error caching retain non-existence longer than promised? |
| Origin unreachable when copy is stale | Does the cache obey revalidation and stale-serving policies? |
| Updating a resource linked to listings | Does propagation delay for new data stay within commitments across related representations? |

When inspecting responses from a proxy or CDN, examine `Cache-Control`, `Age`, `Date`, `Vary`, and validators together. Diagnostic headers like `X-Cache` can help, though they are infrastructure conventions and do not replace standard HTTP semantics.

Also distinguish different kinds of test requests:

- A normal request may be satisfied from a fresh stored copy.
- A request with `Cache-Control: no-cache` demands revalidation before using a stored response; it is not a purge command for all caches.
- A request with `If-None-Match` tests representation conditions; do not send this header manually unless the client has a matching body to reuse upon receiving `304`.

Testing tools may inject their own directives or disable caching. Therefore, the result of a single browser reload or manual request does not prove the system never caches.

## 11. Common Design Mistakes

| Mistake | Consequence | Contract-Based Fix |
| --- | --- | --- |
| Interpreting `no-cache` as "must not store" | Choosing the wrong policy for data whose storage must be restricted | Use `no-store` when HTTP cache storage is prohibited |
| Omitting headers thinking default means no caching | Unexpected heuristic caching can occur | Declare explicit policies for important responses, including errors |
| Using `public` on personal responses | Shared caches may store inappropriate data | Define storage scope and representation access permissions properly |
| Stripping query parameters from cache keys | Serving wrong page, filter, or sort order | Keep URI components that affect content |
| Missing `Vary` when selecting representations via headers | Serving wrong language or format | Declare required variant dimensions |
| Strong ETag unchanged when body changes | Risk of wrongly returning `304` | Generate validators aligned with the representation and comparison rules |
| Returning `304` with a new JSON body | Clients or caches do not receive content as expected | Use bodyless `304` when conditions match; return `200` if changed |
| Assuming ETag automatically syncs all caches | Clients continue using still-fresh copies | Combine TTL, revalidation, and invalidation per commitments |
| Assuming `@Cacheable` configures HTTP caching | Clients remain unaware of response policy | Configure HTTP metadata explicitly and keep it consistent with server data |

## 12. Defining a Cache Policy Yourself

For each group of responses on an endpoint, answer in order:

1. **Who may receive the same representation?** All clients, a single user, or a specific permission group?
2. **May it be stored?** If so, only in private caches or also in shared caches?
3. **Is stale data acceptable?** For how long, and with what business impact?
4. **When must the origin be asked?** On every reuse, after freshness expires, or under other published conditions?
5. **What verifies freshness?** ETag, Last-Modified, or refetching the full response?
6. **What does the representation depend on?** URI, query string, headers, identity, and data-selection rules?
7. **What happens after an update?** Within what bounds are detail views, lists, and caches across layers refreshed?

For example, a public catalog might accept `public, max-age=60` with an ETag; a personal profile might need `private, no-cache`; a non-storable response needs `no-store`. Directives are meaningful only when they match real data semantics and are honored by participating components.

Cacheability in REST is a commitment about how and when information may be reused. Good design lets clients and infrastructure know precisely when they may store, when they may reuse, and when they must check with the origin, while preserving access permissions and business meaning of representations.
