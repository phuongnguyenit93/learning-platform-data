# Testing cached responses

## Objectives

After this lesson, you will be able to test HTTP cache policies for Spring HATEOAS representations, choose `Cache-Control` suited to public or personalized data, verify that `ETag` and conditional GET return `304 Not Modified`, check `Vary` when content negotiation changes the representation, and distinguish HTTP response caching from server-side data caching using Spring Cache.

## 1. Why test cached responses?

A Spring HATEOAS response can contain data, embedded resources, links, and affordances. When a response is cached, a client or proxy can reuse the entire representation for a period of time. This reduces request count and processing load, yet can also cause clients to receive stale data or links.

For example, an order in the `PENDING` state with a `cancel` link:

```json
{
  "id": "order-42",
  "status": "PENDING",
  "_links": {
    "self": {
      "href": "/orders/order-42"
    },
    "https://api.example.com/rels/cancel": {
      "href": "/orders/order-42/cancel"
    }
  }
}
```

After the order is paid, the `cancel` link may no longer be valid. If a client keeps using the old representation from cache, it still sees that link. The target endpoint must still check state and permissions, but a proper cache policy reduces how long clients see expired capabilities.

Testing cached responses verifies that:

- Responses carry storage policies appropriate to data sensitivity.
- Caches do not mix up representations across media types or versions.
- Validators accurately reflect representation content, including links.
- Clients can revalidate via `ETag` instead of re-downloading the body.
- Responses after write operations do not suffer from stale cache entries breaking navigation flows.

In hypermedia APIs, caching must be evaluated across the entire representation. `self`, `next`, `cancel`, `approve`, or links to sensitive resources are also part of the cached content.

## 2. Distinguishing HTTP response cache and Spring Cache

Two mechanisms are often confused:

| Mechanism | What is cached? | Typical configuration |
|---|---|---|
| HTTP response caching | HTTP representation and metadata such as freshness and validators | `Cache-Control`, `ETag`, `Last-Modified`, `Vary` |
| Spring Cache abstraction | Server-side method invocation results | `@Cacheable`, `@CachePut`, `@CacheEvict` |

`@Cacheable` can skip repository queries or DTO recomputation, but it does not automatically add `Cache-Control`, `ETag`, or `Vary` headers to an HTTP response. Conversely, an HTTP cache can reuse responses without hitting the controller again while the response remains fresh.

An application can use both mechanisms, but must design them independently:

- Spring Cache controls reusing data or method results on the server.
- HTTP caching controls how clients, browsers, reverse proxies, or CDNs store and revalidate responses.
- When data changes, consider both evicting server-side caches and refreshing HTTP representations.

This lesson focuses on HTTP response caching because it directly affects the hypermedia representations clients receive.

## 3. Choosing Cache-Control by representation type

`Cache-Control` defines where a response may be stored and for how long.

| Directive | Meaning | Typical use case |
|---|---|---|
| `max-age=60` | Response stays fresh for 60 seconds from generation | Slowly changing data |
| `private` | Only private caches such as browsers may store; shared caches must not use the response | User-dependent representations |
| `public` | Allows shared caches to store the response if other conditions are met | Representations genuinely identical across users |
| `no-cache` | May be stored, but must revalidate before reuse | Want to cache body while always verifying with server |
| `no-store` | Do not store the response in any cache | Sensitive data or short-lived links |
| `must-revalidate` | When stale, caches must revalidate before reuse | Must not reuse expired data |
| `s-maxage=...` | Freshness lifetime for shared caches | Dedicated policy for proxies/CDNs |

Some typical choices:

**Public, rarely changing resources**

```http
Cache-Control: public, max-age=300
```

Use `public` only if the body and links do not depend on principal, tenant, permissions, or authentication info.

**Personalized resources**

```http
Cache-Control: private, max-age=30
```

Browsers can store the response briefly; shared caches must not reuse this response for another user.

**Sensitive representations or temporary links**

```http
Cache-Control: no-store
```

Do not store the response in caches. This is appropriate when the representation contains sensitive data or time-limited signed URIs.

**Want to store the body but always check the server before reuse**

```http
Cache-Control: private, no-cache
```

`no-cache` does not mean "do not store". Caches may retain the response, but must revalidate before reusing it. `no-store` is what forbids storing the response.

Do not pick `public` merely to boost performance. If links vary by permissions, owner, tenant, or user state, the response is not a shared public representation.

## 4. How does caching affect hypermedia links?

A HATEOAS representation advertises capabilities at the time the server creates the response. Caches may continue serving that representation after business state changes.

For example:

1. Order is `PENDING`; response contains a `cancel` link.
2. User cancels the order or the order is paid.
3. The new representation no longer includes the `cancel` link.
4. Client still holds the old representation in cache and sees the stale link.

This is no reason to skip permission or state checks at the target endpoint. Links only describe capabilities at the moment the representation was produced. Endpoints must re-authenticate and re-check business conditions when a request actually arrives.

To minimize stale links:

- Use a short `max-age` for resources whose state changes frequently.
- Use `no-cache` if revalidation is needed before every reuse.
- Use `no-store` for representations carrying sensitive data or temporary links.
- Use ETag so clients revalidate with low transfer cost.
- Refresh or purge collection caches when write operations affect items or navigation links.
- Never treat the presence of a link as proof that permission is still valid.

Pay special attention to collection responses. After creating or deleting an item, the collection response can become stale even though the collection's URI did not change. Cache policies must account for the impact of write operations on both items and collections.

## 5. Using CacheControl in ResponseEntity

Spring Framework provides `CacheControl` to construct cache headers without concatenating strings manually.

Example of an endpoint returning a public representation cacheable for one minute:

```java
import java.time.Duration;
import java.util.UUID;

import org.springframework.hateoas.MediaTypes;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping(
        value = "/public/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<OrderModel> getPublicOrder(
        @PathVariable UUID id) {

    Order order = orderService.getPublicOrder(id);
    OrderModel model = assembler.toPublicModel(order);

    return ResponseEntity.ok()
            .cacheControl(CacheControl.maxAge(Duration.ofMinutes(1))
                    .cachePublic())
            .varyBy("Accept")
            .body(model);
}
```

The example assumes the public representation is identical for all clients and the assembler only exposes shareable data and links. `varyBy("Accept")` is needed if the same URI can return different representations depending on the requested media type.

For user-dependent responses:

```java
@GetMapping(
        value = "/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<OrderModel> getOrder(
        @PathVariable UUID id) {

    Order order = orderService.getRequired(id);
    OrderModel model = assembler.toModelForCurrentUser(order);

    return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .varyBy("Accept")
            .body(model);
}
```

The example uses `no-store` because the representation may contain links scoped to the current user's permissions. If the application permits private browser caching with proper revalidation, you can choose `private` with a freshness lifetime or `private, no-cache`. Clarify security requirements and desired behavior before relaxing the policy.

`CacheControl` only produces HTTP policies. It does not automatically evict Spring Cache, refresh repository data, or guarantee that links were built with the right permissions.

## 6. Using ETag as a representation validator

`ETag` is a validator identifying a representation version. Clients store the ETag alongside the response; when checking whether the response changed, clients send `If-None-Match`.

Initial response example:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
ETag: "order-42-v17"
Cache-Control: private, max-age=0, must-revalidate
```

When the client revalidates:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
If-None-Match: "order-42-v17"
```

If the representation has not changed, the server returns:

```http
HTTP/1.1 304 Not Modified
ETag: "order-42-v17"
Cache-Control: private, max-age=0, must-revalidate
```

`304 Not Modified` carries no new representation body. The client cache uses its stored body and updates metadata from the revalidation response.

If the representation has changed, the server returns `200 OK`, a new ETag, and the new representation.

An ETag can be a strong validator or a weak validator:

- Strong ETag, e.g., `"order-42-v17"`, indicates the representation is precisely identified by the validator.
- Weak ETag, e.g., `W/"order-42-v17"`, allows certain differences that do not affect representation semantics under HTTP rules.

For HAL responses, the validator must account for all parts that can change the body: item data, embedded resources, links, affordances, and media type variants. Use an entity's `@Version` as the ETag only when every change affecting the representation increments that version and the representation does not depend on principal or other context.

## 7. Handling conditional GET with WebRequest

Spring MVC provides `WebRequest.checkNotModified(...)` to evaluate request validators. When the ETag matches `If-None-Match`, Spring marks the response as `304 Not Modified`.

Example endpoint with a stable representation using the resource version as validator:

```java
import java.time.Duration;
import java.util.UUID;

import jakarta.servlet.http.HttpServletResponse;

import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.context.request.WebRequest;

@GetMapping(
        value = "/public/orders/{id}",
        produces = MediaTypes.HAL_JSON_VALUE
)
public ResponseEntity<OrderModel> getOrder(
        @PathVariable UUID id,
        WebRequest request,
        HttpServletResponse response) {

    Order order = orderService.getPublicOrder(id);

    String etag = "\"order-" + id + "-v" + order.getVersion() + "\"";
    String cachePolicy = "public, max-age=0, must-revalidate";

    // checkNotModified may terminate the request with 304 before
    // ResponseEntity is created, so set headers required on 304 beforehand.
    response.setHeader(HttpHeaders.CACHE_CONTROL, cachePolicy);
    response.setHeader(HttpHeaders.VARY, HttpHeaders.ACCEPT);

    if (request.checkNotModified(etag)) {
        return null;
    }

    OrderModel model = assembler.toPublicModel(order);

    return ResponseEntity.ok()
            .eTag(etag)
            .cacheControl(CacheControl.maxAge(Duration.ZERO)
                    .cachePublic()
                    .mustRevalidate())
            .varyBy(HttpHeaders.ACCEPT)
            .body(model);
}
```

Spring handles the 304 response when the validator matches; the controller does not need to serialize the representation in that branch. When the validator does not match or is absent, the controller builds the model and returns the body along with the ETag.

This example assumes an ETag derived from the resource version suffices to identify the entire public representation. If the assembler adds links based on permissions, tenant, feature flags, or state outside the resource version, the validator must account for those factors that change the representation. If an accurate validator cannot be produced, do not emit a misleading ETag.

`CacheControl.maxAge(Duration.ZERO).mustRevalidate()` marks the response immediately stale and requires revalidation before reuse. This is useful when you want clients to retain the body while ensuring the server always has a chance to verify the validator.

## 8. ETag must reflect links and affordances

With plain JSON, some systems compute validators solely from a record's version. With HATEOAS, that can be wrong if links change without changing the entity.

For example, order data stays the same, yet a user's permission is revoked:

- Previously, the representation had an `approve` link.
- After permission revocation, the assembler omits the `approve` link.
- The `Order` entity did not change, so `order.getVersion()` remains unchanged.
- If the ETag relies only on entity version, the server may return 304 and the client continues using the stale body containing the `approve` link.

Three ways to handle this:

1. **Do not cache personalized responses:** use `Cache-Control: no-store` if the representation depends on permissions and lacks a safe validator.
2. **Compute validators from the representation:** derive the ETag from the final representation content or a composite version encompassing data and link-affecting factors.
3. **Include policy/visibility versions:** suitable only if the system has explicit versions for all permission and link factors participating in the response.

Never use an entity's ETag as the representation validator if it does not fully reflect those changes. This bug can leave clients holding capabilities that have already been revoked.

## 9. Vary when responses depend on request headers

`Vary` lists the request headers that influence representation selection. Caches use those header values to distinguish response variants.

For example, when the same URI supports both HAL and HAL-FORMS:

```http
Vary: Accept
```

If the same URI selects API version by header:

```http
Vary: Accept, X-API-Version
```

If the representation varies by language:

```http
Vary: Accept, Accept-Language
```

In Spring MVC:

```java
import org.springframework.http.HttpHeaders;

return ResponseEntity.ok()
        .varyBy(
                HttpHeaders.ACCEPT,
                HttpHeaders.ACCEPT_LANGUAGE
        )
        .body(model);
```

Include in `Vary` only headers that actually alter the representation. Do not use `Vary` as a substitute for policies protecting personalized responses. For principal-dependent data, use `private` or `no-store` as required; do not rely on cache keys to isolate users.

If the version is in the URI path such as `/v1/orders` and `/v2/orders`, the URIs already differ, so `Vary: X-API-Version` is unnecessary for path versioning alone. If the version resides in a request header, include that header in `Vary`.

## 10. Last-Modified and If-Modified-Since

Besides ETag, HTTP supports modification-time validators:

- Server returns `Last-Modified`.
- Client sends `If-Modified-Since` on the next request.
- Server returns 304 if the representation has not changed since that time.

Example:

```http
HTTP/1.1 200 OK
Last-Modified: Thu, 26 Nov 2026 04:00:00 GMT
```

Revalidation request:

```http
GET /orders/42 HTTP/1.1
If-Modified-Since: Thu, 26 Nov 2026 04:00:00 GMT
```

Last-Modified is easy to implement when data has a reliable update timestamp. However, HTTP time precision is only one second, and entity timestamps may not reflect changes in link visibility or affordances. ETag is usually a better fit when representations are composed from multiple sources.

Spring MVC can use `WebRequest.checkNotModified(lastModified)` or the overload combining ETag and modification time. When using both ETag and Last-Modified, test validator precedence per HTTP semantics; do not write custom disconnected header comparisons when the framework already supports it.

## 11. Caching collections, pagination, and search links

Collection representations typically vary by query parameters:

```http
GET /orders?page=0&size=20&sort=createdAt,desc
```

Different URIs produce distinct cache keys based on URI and query string. Still, watch out for:

- The first page can become stale after items are created or deleted.
- `next` and `prev` links can change when item counts change.
- Search responses can depend on query parameters and access permissions.
- The `self` link may be a URI template with pagination variables.
- Some proxies are configured to ignore query strings or normalize query parameters; verify your actual cache configuration.

For frequently changing collections, set a short `max-age` or require revalidation. After write operations, the application can purge cache keys of affected collections if using a CDN or reverse proxy that supports invalidation.

Do not evict only the updated item's cache and assume the collection refreshes itself. Hypermedia collections may contain embedded item data, total element counts, and navigation links; all of those may have changed.

## 12. Testing Cache-Control and Vary with MockMvc

MockMvc can verify that responses emit the right cache headers:

```java
import static org.hamcrest.Matchers.containsString;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.hateoas.MediaTypes;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

@WebMvcTest(OrderController.class)
class OrderCacheHeadersTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void publishesCachePolicyAndVaryHeader() throws Exception {
        mockMvc.perform(get("/public/orders/{id}", "42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(header().string(
                        HttpHeaders.CACHE_CONTROL,
                        containsString("public")
                ))
                .andExpect(header().string(
                        HttpHeaders.VARY,
                        containsString("Accept")
                ));
    }
}
```

Actual slice tests need to mock services and import the assembler/configuration used by the controller. Assertions should check only directives belonging to the contract; avoid asserting the entire `Cache-Control` string verbatim if directive ordering is not guaranteed by the API.

Checking that personalized responses are not stored:

```java
@Test
void preventsStorageOfSensitiveRepresentation() throws Exception {
    mockMvc.perform(get("/orders/{id}", "42")
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(header().string(
                    HttpHeaders.CACHE_CONTROL,
                    containsString("no-store")
            ));
}
```

If the policy chooses `private, no-cache`, assert those exact directives instead of `no-store`. Tests must reflect the API's security decisions.

## 13. Testing ETag and conditional GET

The first test extracts the ETag from a 200 response and sends it back in `If-None-Match`:

```java
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

import org.springframework.test.web.servlet.MvcResult;

@Test
void returnsNotModifiedWhenEtagMatches() throws Exception {
    MvcResult firstResponse = mockMvc.perform(
                    get("/public/orders/{id}", "42")
                            .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(header().exists(HttpHeaders.ETAG))
            .andReturn();

    String etag = firstResponse.getResponse()
            .getHeader(HttpHeaders.ETAG);

    mockMvc.perform(get("/public/orders/{id}", "42")
                    .accept(MediaTypes.HAL_JSON)
                    .header(HttpHeaders.IF_NONE_MATCH, etag))
            .andExpect(status().isNotModified())
            .andExpect(header().string(HttpHeaders.ETAG, etag))
            .andExpect(header().string(
                    HttpHeaders.CACHE_CONTROL,
                    containsString("must-revalidate")
            ))
            .andExpect(header().string(
                    HttpHeaders.VARY,
                    containsString("Accept")
            ))
            .andExpect(content().string(""));
}
```

Checking that a stale non-matching validator causes the server to return a new representation:

```java
@Test
void returnsRepresentationWhenEtagDoesNotMatch() throws Exception {
    mockMvc.perform(get("/public/orders/{id}", "42")
                    .accept(MediaTypes.HAL_JSON)
                    .header(HttpHeaders.IF_NONE_MATCH, "\"old-version\""))
            .andExpect(status().isOk())
            .andExpect(header().exists(HttpHeaders.ETAG))
            .andExpect(jsonPath("$._links.self.href").exists());
}
```

These tests assume the controller uses `WebRequest.checkNotModified(etag)` as shown earlier. If using `ShallowEtagHeaderFilter`, ETags are generated by the filter and tests must configure the filter in the test context.

When testing 304, do not check only the status. Verify that the response sends no new body and that the validator is still returned for caches to compare.

## 14. Testing caches after state or permission changes

An essential test for hypermedia APIs ensures new representations do not retain expired links.

For example:

1. Initial request with a principal authorized to receive the `approve` link.
2. Change permissions or order state.
3. Send a new request with the old validator.
4. Server must return the new representation or require revalidation, never 304 based on a validator that ignores link visibility.
5. The new representation no longer contains the `approve` link.

This can be tested at the integration test level:

```java
mockMvc.perform(get("/orders/{id}", orderId)
        .with(user("reviewer").authorities(
                new SimpleGrantedAuthority("ORDER_APPROVE")))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.approve.href").exists());

revokeApprovalPermission("reviewer");

mockMvc.perform(get("/orders/{id}", orderId)
        .with(user("reviewer"))
        .accept(MediaTypes.HAL_JSON))
    .andExpect(status().isOk())
    .andExpect(jsonPath("$._links.approve").doesNotExist());
```

This is test pseudocode; `revokeApprovalPermission(...)`, user fixtures, and security configuration depend on the application. If personalized representations use `no-store`, tests do not need to send validators to check caching; still verify that the link is hidden after permissions change.

If the application uses ETags for permission-dependent responses, tests must prove the ETag changes when the link set changes, even if the entity version stays the same.

## 15. ShallowEtagHeaderFilter and its limitations

Spring Framework provides `ShallowEtagHeaderFilter` to compute ETags from rendered response content. The filter can add validators without manually computing hashes inside controllers.

This works well when representations are small and can be buffered in memory. However:

- The filter must read the response content to compute the ETag, so it does not avoid server-side body construction cost.
- For large responses, buffering can increase memory usage.
- Unsuitable for streaming responses or content written progressively without buffering.
- Check how the filter is registered and ordered among other filters in the application.
- ETag remains useful only if the cache policy allows storing and revalidating responses.

For large representations or when domain-version validators are needed, generate ETags manually from a well-designed composite version. Whichever approach you choose, tests must ensure validators change whenever hypermedia content changes.

## 16. Common pitfalls

**Using `no-cache` to mean do not store responses.** `no-cache` allows storage but forces revalidation; use `no-store` when storage is forbidden.

**Using `public` for representations with permission-based links.** Shared caches can leak links or data belonging to another user. Use `private` or `no-store`.

**Basing ETag solely on entity version.** Links or affordances can change without the entity changing. Validators must reflect the full representation variant.

**Forgetting `Vary: Accept`.** HAL and HAL-FORMS may be cached together under the same URI by mistake. Declare `Vary` when the response media type depends on `Accept`.

**Forgetting `Vary` for version selection headers.** Caches may return the wrong version. Add version headers to `Vary` when the same URI serves different representations.

**Assuming 304 carries a new body.** 304 only confirms the stored representation is still valid. Clients reuse their cached body.

**Evicting only item caches after write operations.** Collection, search, and pagination links may be stale. Identify dependent representations needing revalidation or purging.

**Relying on cached links to determine permissions.** Permissions can change after the response was created. Endpoints must re-authorize every request.

**Confusing `@Cacheable` with HTTP caching.** Method caching does not automatically add response cache headers. Test both separately if the application uses both.

**Using ETag without testing If-None-Match.** The validator header may appear while conditional requests go unhandled. Verify 200, 304, and body behavior.

## 17. Design principles

- Choose `Cache-Control` according to representation sensitivity and volatility.
- Use `public` only when data and links are identical for all users.
- Use `private` for responses intended only for private caches; use `no-store` when storage is forbidden.
- Distinguish `no-cache` (revalidate) from `no-store` (do not store).
- Use ETag when you can generate a validator reflecting the entire representation, including links and affordances.
- Use `WebRequest.checkNotModified(...)` or an equivalent mechanism to handle conditional GETs.
- Use `Vary` for request headers that genuinely alter the representation.
- Update or revalidate collections and items after write operations.
- Never rely on cached links to enforce authorization.
- Distinguish HTTP response caching from Spring Cache abstraction.
- Test cache headers, ETag, 304, stale validators, and link visibility with MockMvc/integration tests.

## Conclusion

Testing cached responses ensures hypermedia representations are stored and reused under the right policy. `Cache-Control` governs storage location and freshness; ETag supports revalidation; `Vary` distinguishes representations selected by request headers. With Spring HATEOAS, validators must account for data, embedded resources, links, and affordances. Permission-dependent representations require appropriate private or no-store policies, while target endpoints must always re-verify authorization. Use MockMvc to verify cache headers, conditional GETs, 304 responses, and behavior when links change, while clearly separating HTTP caching from server-side `@Cacheable`.

## References

- [Spring Framework Reference – HTTP Caching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html)
- [Spring Framework API – CacheControl](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/CacheControl.html)
- [Spring Framework API – WebRequest](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/context/request/WebRequest.html)
- [Spring Framework API – ShallowEtagHeaderFilter](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/filter/ShallowEtagHeaderFilter.html)
- [Spring HATEOAS Reference – Representation models](https://docs.spring.io/spring-hateoas/docs/current/reference/html/#fundamentals.representation-models)
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html)
- [RFC 9110 – HTTP Semantics, Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110.html#section-13)
