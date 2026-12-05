# Last-Modified

An HTTP cache can keep a downloaded representation for reuse. When the data on the server may have changed, the client needs a way to ask the server whether the cached copy is still fresh without re-downloading the entire response. The **`Last-Modified`** header provides the timestamp when the representation was last modified; the client sends that timestamp in **`If-Modified-Since`** on the next request.

If the representation has not changed since the timestamp stored by the client, the server returns **`304 Not Modified`** and does not resend the body. If it has changed, the server returns `200 OK`, the new body, and a new `Last-Modified`. Spring MVC supports handling conditional requests via `WebRequest.checkNotModified(...)` and via the `Last-Modified` header on `ResponseEntity`.

This lesson belongs to the **Caching** chapter in the **SPRING_HATEOAS** module, focusing on using `Last-Modified` to revalidate hypermedia representations, coordinating `If-Modified-Since`, `304`, `Cache-Control`, and `ETag`, handling timestamps with one-second precision, and testing with MockMvc.

After this lesson, you will be able to:

- Explain the role of `Last-Modified` in HTTP caching.
- Describe the `If-Modified-Since` and `304 Not Modified` flow.
- Choose a timestamp reflecting the last modification of a representation.
- Normalize timestamps to HTTP-date precision.
- Use `WebRequest.checkNotModified(long)` in Spring MVC.
- Use `ResponseEntity.lastModified(...)` to publish the validator.
- Distinguish `Last-Modified` from `Cache-Control`, `ETag`, and `If-Unmodified-Since`.
- Handle HATEOAS links that change by state, association, or user permissions.
- Test fresh responses, unchanged responses, and modified responses with MockMvc.

## 1. What is Last-Modified?

`Last-Modified` is a response header containing the timestamp when the representation was last modified according to the origin server's clock. Its value uses an HTTP-date, for example:

```http
HTTP/1.1 200 OK
Content-Type: application/hal+json
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
Cache-Control: private, max-age=60

{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/42" }
  }
}
```

This header is a time-based validator. The client or cache stores the response together with the `Last-Modified` value. When revalidation is needed, the client sends that value in `If-Modified-Since`.

`Last-Modified` describes when the representation's content was modified. It is not:

- The time the client downloaded the response.
- The time the server received the most recent request.
- The time a user read the resource.
- The time a database connection updated or a backup ran, if the representation data did not change.

The server should only emit `Last-Modified` when there is a reliable modification time for the selected representation. If that timestamp cannot be determined, do not fabricate a value using `Instant.now()` on every request, because caches will then always see a new representation. If the metadata timestamp is later than the response generation time according to the origin server's clock, RFC 9110 requires replacing it with the message origination time (`Date`) before sending.

## 2. The If-Modified-Since and 304 flow

The basic revalidation flow consists of two requests:

```mermaid
sequenceDiagram
    participant C as Client / Cache
    participant S as Spring MVC API
    C->>S: GET /orders/42
    S-->>C: 200 OK + Last-Modified + body
    Note over C: Store body and Last-Modified
    C->>S: GET /orders/42<br/>If-Modified-Since: stored timestamp
    S->>S: Compare current modification time
    alt Representation unchanged
        S-->>C: 304 Not Modified, no body
        Note over C: Reuse cached body
    else Representation changed
        S-->>C: 200 OK + new Last-Modified + new body
        Note over C: Replace cached copy
    end
```

First request:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
```

Server responds:

```http
HTTP/1.1 200 OK
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
Cache-Control: private, max-age=60
Content-Type: application/hal+json
```

Once the cache needs to revalidate, the client sends:

```http
GET /orders/42 HTTP/1.1
Accept: application/hal+json
If-Modified-Since: Wed, 21 Oct 2015 07:28:00 GMT
```

If the current representation's modification time is earlier than or equal to the timestamp in `If-Modified-Since`, the server can return:

```http
HTTP/1.1 304 Not Modified
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
Cache-Control: private, max-age=60
```

A `304` response has no body. The client keeps the cached body and updates cache metadata from the validation response.

If the representation has changed after the timestamp sent by the client, the server returns `200 OK` with the new body and the new `Last-Modified`. The client replaces the stale cached copy.

## 3. If-Modified-Since comparison condition

For `GET` or `HEAD` requests, the `If-Modified-Since` condition is evaluated against the representation's modification time:

| Comparison | Result |
|---|---|
| `lastModified` earlier than `If-Modified-Since` | Unchanged according to validator; may return `304`. |
| `lastModified` equal to `If-Modified-Since` | Unchanged according to validator; may return `304`. |
| `lastModified` later than `If-Modified-Since` | Changed; return new representation with `200`. |
| No reliable timestamp available | Ignore time condition; do not fabricate a fake validator. |

For example, a representation with `Last-Modified` at `10:00:00 GMT`:

- Client sends `If-Modified-Since: 10:00:00 GMT`: server may return `304`.
- Client sends `If-Modified-Since: 09:59:00 GMT`: server returns `200` because the representation is newer.
- Client sends `If-Modified-Since: 10:01:00 GMT`: server may return `304` by date comparison, though a future date usually reflects clock skew or invalid client input; do not use this header as an authorization mechanism.

The server must interpret timestamps according to the origin server's clock. `If-Modified-Since` is not a business-version comparison accurate to the millisecond.

The server must ignore `If-Modified-Since` if the request includes `If-None-Match`, if the value is not a valid HTTP-date, if it contains multiple date values, if the method is not `GET`/`HEAD`, or if the resource has no reliable modification date. If the request has `If-None-Match`, evaluate ETag per the HTTP condition precedence rather than evaluating the date first.

## 4. HTTP-date only has one-second precision

Standard HTTP-date uses IMF-fixdate, representing date and time in GMT/UTC with only one-second precision:

```http
Last-Modified: Thu, 26 Nov 2026 05:27:18 GMT
```

Meanwhile, databases can store timestamps down to milliseconds or microseconds. Comparing a high-precision timestamp directly against an HTTP-date value truncated to seconds can produce inconsistent results.

For example, the database stores:

```text
2026-11-26T05:27:18.850Z
```

The HTTP header can only represent:

```text
Thu, 26 Nov 2026 05:27:18 GMT
```

Normalize the timestamp to seconds before using it as a validator:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;

Instant lastModified = order.getUpdatedAt()
        .truncatedTo(ChronoUnit.SECONDS);

long lastModifiedMillis = lastModified.toEpochMilli();
```

This value aligns with Spring APIs that accept millisecond timestamps and with HTTP-date precision. Do not format dates manually using the machine's locale or timezone; let Spring `HttpHeaders`/`ResponseEntity` write standard HTTP-dates.

## 5. Last-Modified is a weak validator in many cases

HTTP-date only has one-second resolution. If a representation changes twice within the same second, two responses may carry the exact same `Last-Modified` value even though their bodies differ.

For example:

| Actual timestamp in database | Content |
|---|---|
| `10:15:20.100Z` | Order has total amount `100`. |
| `10:15:20.700Z` | Order has total amount `120`. |

Both timestamps can be represented as `10:15:20 GMT`. A client sending the validator from the first response could receive `304` even though the content changed within the same second.

RFC 9110 considers `Last-Modified` a weak validator by default unless the server can prove the conditions required for the timestamp to be strong. If a resource has high update frequency, needs greater accuracy, or can change multiple times in one second, provide `ETag` alongside `Last-Modified`.

`ETag` can be based on a version, content hash, or representation identifier. It distinguishes two versions sharing the same second-level timestamp. `Last-Modified` remains useful as a fallback validator and keeps legacy caches working.

## 6. Choosing a timestamp that reflects the HATEOAS representation

In typical APIs, developers often take the entity's `updatedAt`. With HATEOAS, the response can change even when the primary entity table has not changed:

- The `cancel` link appears or disappears when the order status changes.
- The `customer` link changes when the association is updated.
- The `payment` link changes after a transaction is created.
- Embedded resources change when related data changes.
- The representation changes based on the principal's role or permissions.
- Profiles or serializer configuration alter the representation structure.

Therefore, `Last-Modified` must reflect the last modification of the **selected representation**, not necessarily just `updatedAt` of a single database row.

For instance, if an order response embeds the customer and payment list, the representative timestamp could be the latest timestamp among the data sources affecting the response:

```java
import java.time.Instant;
import java.time.temporal.ChronoUnit;
import java.util.Comparator;
import java.util.Objects;
import java.util.stream.Stream;

Instant representationModifiedAt = Stream.of(
                order.getUpdatedAt(),
                customer.getUpdatedAt(),
                paymentSummary.getUpdatedAt())
        .filter(Objects::nonNull)
        .max(Comparator.naturalOrder())
        .orElse(order.getCreatedAt())
        .truncatedTo(ChronoUnit.SECONDS);
```

This is only an example if the component timestamps truly cover every change affecting the representation. For aggregate data, a `representationVersion` incremented whenever any related component changes may be easier to control.

If relations depend on policies or the principal, entity timestamps do not reflect changes in user permissions. In that case, consider an `ETag` based on the selected representation, private per-principal caching, or disabling caching for sensitive responses.

## 7. Spring MVC: using WebRequest.checkNotModified

Spring MVC provides `WebRequest.checkNotModified(long lastModifiedTimestamp)`. This method compares the validator against conditional request headers and automatically sets `Last-Modified` and status when appropriate.

Example controller:

```java
import java.time.temporal.ChronoUnit;

import org.springframework.hateoas.EntityModel;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.context.request.WebRequest;

@GetMapping("/orders/{id}")
EntityModel<OrderResponse> one(
        @PathVariable Long id,
        WebRequest request) {

    Order order = orderService.findById(id);
    long lastModified = order.getUpdatedAt()
            .truncatedTo(ChronoUnit.SECONDS)
            .toEpochMilli();

    if (request.checkNotModified(lastModified)) {
        return null;
    }

    return orderModelAssembler.toModel(order);
}
```

When the request does not need further processing, `checkNotModified(...)` has already set the response to `304` if conditions match; the controller returns `null` to stop processing and avoid serializing the representation. If the representation must be sent, the method returns `false`, Spring has added the `Last-Modified` response header, and the controller proceeds to build the body.

The example assumes `order.getUpdatedAt()` covers every change affecting the response. If the assembler adds links based on associations or user permissions, use a more representative timestamp as in section 6.

If a controller uses an early return like this, configure `Cache-Control` in a filter/interceptor or on the servlet response so the cache policy is also present on the `304` branch. `CacheControl.noCache()` means caches may store the response but must revalidate before reuse; `.cachePrivate()` restricts caching to private caches such as browsers. It differs from `no-store`, which forbids storing the response.

## 8. Spring MVC: using ResponseEntity.lastModified

If the controller has already built the representation and only needs to publish the validator, you can set `Last-Modified` on `ResponseEntity`:

```java
import java.time.temporal.ChronoUnit;
import java.util.concurrent.TimeUnit;

import org.springframework.hateoas.EntityModel;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;

@GetMapping("/orders/{id}")
ResponseEntity<EntityModel<OrderResponse>> one(@PathVariable Long id) {
    Order order = orderService.findById(id);
    long lastModified = order.getUpdatedAt()
            .truncatedTo(ChronoUnit.SECONDS)
            .toEpochMilli();

    EntityModel<OrderResponse> model = orderModelAssembler.toModel(order);

    return ResponseEntity.ok()
            .lastModified(lastModified)
            .cacheControl(CacheControl.maxAge(30, TimeUnit.SECONDS).cachePrivate())
            .body(model);
}
```

Spring MVC uses conditional headers to return `304 Not Modified` instead of the body when the representation has not changed. This approach is concise, but the controller still loads the entity and builds the model before returning `ResponseEntity`. If building the model is expensive, check early with `WebRequest.checkNotModified(...)` as in section 7 to skip downstream work.

`ResponseEntity.lastModified(long)` takes a millisecond timestamp from the UTC epoch. Pass a timestamp normalized to seconds; do not pass a fresh `System.currentTimeMillis()` value on every request.

## 9. Coordinating Last-Modified with Cache-Control

`Last-Modified` and `Cache-Control` handle two distinct concerns:

| Header | Role |
|---|---|
| `Last-Modified` | Validator indicating when the representation was last modified. |
| `If-Modified-Since` | Request header used by a cache to ask whether the representation is newer than its stored time. |
| `Cache-Control: max-age` | Specifies how long the response stays fresh so caches can reuse it without revalidating. |
| `Cache-Control: no-cache` | Allows storage but requires revalidation before reuse. |
| `Cache-Control: no-store` | Instructs caches not to store the response. |
| `Cache-Control: private` | Only private caches may store it; shared caches must not store the response. |

Example:

```http
Cache-Control: max-age=60, private
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
```

For 60 seconds, the browser can use the fresh cached copy. After that window expires, the cache can send `If-Modified-Since` to revalidate. If the server returns `304`, the browser reuses the old body.

If the response contains personal data or permission-dependent links, do not enable public shared caching just because `Last-Modified` is present. Choose `private` or `no-store` based on sensitivity and application policy.

## 10. Last-Modified and ETag: which validator takes precedence?

`ETag` and `Last-Modified` can appear together:

```http
HTTP/1.1 200 OK
ETag: "order-42-v17"
Last-Modified: Wed, 21 Oct 2015 07:28:00 GMT
Cache-Control: private, no-cache
```

A client may send:

```http
GET /orders/42 HTTP/1.1
If-None-Match: "order-42-v17"
If-Modified-Since: Wed, 21 Oct 2015 07:28:00 GMT
```

Under HTTP semantics, if a request includes `If-None-Match`, the server must ignore `If-Modified-Since`. `If-None-Match` is the more accurate validator and takes precedence. Therefore, never write custom logic that checks `If-Modified-Since` first and returns `304` while ignoring the ETag.

Spring's `WebRequest` provides an overload checking both:

```java
if (request.checkNotModified(etag, lastModifiedMillis)) {
    return null;
}
```

This overload sets both `ETag` and `Last-Modified` while handling conditional requests according to Spring's logic. If your application needs a strong validator, build the ETag from a version or representation content; use Last-Modified as a supplementary validator.

## 11. Distinguishing If-Modified-Since and If-Unmodified-Since

These two request headers have similar names but different purposes:

| Header | Purpose | Typical behavior |
|---|---|---|
| `If-Modified-Since` | Cache revalidation on reads | For `GET`/`HEAD`, returns `304` if unchanged. |
| `If-Unmodified-Since` | Protects operations from overwriting a modified version | For write requests, if the resource changed after the client's known time, may return `412 Precondition Failed`. |

`If-Modified-Since` asks: "Since I stored this copy, has the resource changed?"

`If-Unmodified-Since` asks: "Perform the change only if the resource has not been modified since the timestamp I know."

Do not use `If-Modified-Since` to prevent lost updates on `PUT` or `PATCH`. For optimistic concurrency, prefer `If-Match` with an ETag; if only a timestamp is available, `If-Unmodified-Since` is a weaker option.

Spring's `WebRequest.checkNotModified(long)` also supports certain conditional requests for `POST`, `PUT`, and `DELETE`, but you should understand precondition statuses and semantics before using it. For update APIs, explicitly design `If-Match`/`If-Unmodified-Since` handling and return `412` when the precondition fails.

## 12. Computing Last-Modified accurately when responses contain HATEOAS links

With a HAL representation, the body contains both domain data and hypermedia controls:

```json
{
  "id": 42,
  "status": "PENDING",
  "_links": {
    "self": { "href": "/orders/42" },
    "cancel": { "href": "/orders/42/cancellation" },
    "customer": { "href": "/customers/7" }
  }
}
```

When the status transitions from `PENDING` to `SHIPPED`, the `cancel` link may disappear and a `tracking` link may appear. Even if another field did not change, the HAL representation has changed. The timestamp must be updated when a state transition alters links.

Similarly, if the `customer` association changes or an embedded representation is updated, `Last-Modified` must reflect that change. An `order.updatedAt` field is only sufficient if every related source of change updates that field.

One way to manage this is storing `representationModifiedAt` on the aggregate root and updating it in every use case that changes the representation. Another approach is computing the timestamp from dependent components. For complex representations or multiple variants, an ETag hash over the representation can be more accurate and easier to verify.

## 13. Personalized representations and caching

If links such as `approve`, `cancel`, or `refund` depend on the principal's permissions, two users can receive different bodies at the same URI and the same entity timestamp.

For example:

- User A has `ORDER_CANCEL`; the response includes `_links.cancel`.
- User B only has `ORDER_READ`; the response omits `_links.cancel`.

If both responses share the same `Last-Modified` based on `order.updatedAt`, the validator cannot distinguish the two representations. A shared cache also risks serving user A's links to user B.

For personalized responses:

- Use `Cache-Control: private` or `no-store` according to data policy.
- Consider `Vary: Authorization` if the representation truly depends on that header and caches are configured to distinguish variants.
- With session cookies, evaluate the corresponding cache policy; do not add `Vary: Cookie` mechanically if it explodes cache variants.
- Consider an ETag tied to the representation and policy variant.
- Always enforce permissions at the endpoint; a cache validator is not authorization.

If you cannot construct an accurate validator per principal and policy, `no-store` or `private, no-cache` is usually safer than a shared entity timestamp.

## 14. Handling non-existent resources and unreliable timestamps

The server must verify that the resource exists and the user has access before deciding to return `304` for that representation. Do not return `304` merely because the client sent a future date when the resource does not exist; that case must still follow the `404 Not Found` contract or resource-hiding policy.

Do not emit `Last-Modified` in the following cases:

- No reliable timestamp source is available.
- The timestamp does not represent all changes to the representation.
- There is no authoritative clock or time source to determine the modification date.
- The representation is personalized, yet the timestamp cannot distinguish variants and the cache policy is unsafe.

If the computed timestamp falls after the message origination time on the origin server's clock, RFC 9110 requires replacing it with the response generation time (`Date`) before sending `Last-Modified`; never send a modification date in the future.

If the system imports data from external sources, define which timestamp is the authoritative modification time. Do not mix clocks from multiple unsynchronized machines without clear rules.

## 15. Testing Last-Modified with MockMvc

The first test verifies that the `200` response publishes `Last-Modified`:

```java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.hateoas.MediaTypes;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.MvcResult;

import static org.assertj.core.api.Assertions.assertThat;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class OrderLastModifiedTest {

    @Autowired
    MockMvc mockMvc;

    @Test
    void returnsLastModifiedForOrder() throws Exception {
        MvcResult result = mockMvc.perform(get("/orders/42")
                        .accept(MediaTypes.HAL_JSON))
                .andExpect(status().isOk())
                .andExpect(header().exists(HttpHeaders.LAST_MODIFIED))
                .andReturn();

        assertThat(result.getResponse().getHeader(HttpHeaders.LAST_MODIFIED))
                .isNotBlank();
    }
}
```

The test assumes the fixture for order `42` has a stable `updatedAt` and the controller uses `WebRequest.checkNotModified` or `ResponseEntity.lastModified`.

## 16. Testing unchanged requests returning 304

After receiving `Last-Modified`, the test sends that exact value back in `If-Modified-Since`:

```java
import org.springframework.http.HttpHeaders;

import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.content;

@Test
void returnsNotModifiedWhenOrderHasNotChanged() throws Exception {
    MvcResult first = mockMvc.perform(get("/orders/42")
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andReturn();

    String lastModified = first.getResponse()
            .getHeader(HttpHeaders.LAST_MODIFIED);

    mockMvc.perform(get("/orders/42")
                    .header(HttpHeaders.IF_MODIFIED_SINCE, lastModified)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isNotModified())
            .andExpect(content().string(""));
}
```

The test assumes no changes occurred between the two requests. `304` has no body; do not assert a JSON body on this response.

## 17. Testing when the resource has changed

To test `200` after revalidation, send an `If-Modified-Since` older than the current modification time:

```java
import java.time.Instant;
import org.springframework.http.HttpHeaders;

@Test
void returnsRepresentationWhenModifiedAfterClientTimestamp() throws Exception {
    Instant oldTimestamp = Instant.parse("2025-01-01T00:00:00Z");
    HttpHeaders headers = new HttpHeaders();
    headers.setIfModifiedSince(oldTimestamp.toEpochMilli());

    mockMvc.perform(get("/orders/42")
                    .headers(headers)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk())
            .andExpect(header().exists(HttpHeaders.LAST_MODIFIED));
}
```

The test requires a fixture with `updatedAt` after `2025-01-01T00:00:00Z`. Using `HttpHeaders.setIfModifiedSince(...)` lets Spring format the HTTP-date properly instead of concatenating date strings manually.

## 18. Testing that ETag takes precedence over If-Modified-Since

When a response has both ETag and Last-Modified, a request with `If-None-Match` must be evaluated by ETag; `If-Modified-Since` is ignored according to HTTP semantics.

A test can configure an ETag matching the fixture setup:

```java
import java.time.Instant;
import org.springframework.http.HttpHeaders;

@Test
void ifNoneMatchTakesPrecedenceOverIfModifiedSince() throws Exception {
    HttpHeaders headers = new HttpHeaders();
    headers.setIfNoneMatch("\"order-42-v17\"");
    headers.setIfModifiedSince(Instant.parse("2099-01-01T00:00:00Z").toEpochMilli());

    mockMvc.perform(get("/orders/42")
                    .headers(headers)
                    .accept(MediaTypes.HAL_JSON))
            .andExpect(status().isOk());
}
```

This test assumes the current ETag differs from `"order-42-v17"`. Even though `If-Modified-Since` is a future date, the server must still prioritize `If-None-Match`; since the ETag does not match, the request receives the new representation. If the ETag matches, the `GET` request receives `304`.

## 19. Common pitfalls

| Pitfall | Consequence | How to fix |
|---|---|---|
| Using the current time for every response | Caches always see a fresh representation. | Use a meaningful last-modified timestamp. |
| Using `createdAt` instead of `updatedAt` | Content changes while the validator stays the same. | Update the timestamp whenever the representation changes. |
| Using only the primary entity's timestamp | Links or embedded resources change while Last-Modified stays unchanged. | Use an aggregate timestamp or representation ETag. |
| Comparing nanoseconds against HTTP-date | Validator comparison can be unstable. | Truncate timestamps to seconds. |
| Two changes within the same second | Last-Modified can match even when bodies differ. | Add an ETag or use it as the primary validator. |
| Returning a body with status 304 | Violates Not Modified response semantics. | Stop processing and send no body when `checkNotModified` returns true. |
| Confusing no-cache with no-store | Cache behavior differs from expectations. | `no-cache` allows storage but requires revalidation; `no-store` forbids storage. |
| Ignoring If-None-Match | Server may incorrectly return 304 when ETag does not match. | Prioritize ETag whenever the request carries `If-None-Match`. |
| Using If-Modified-Since to prevent lost updates | Does not reliably protect write operations. | Use `If-Match` or `If-Unmodified-Since` as appropriate. |
| Caching per-user representations in shared caches | Can leak links/actions across principals. | Use private/no-store and proper cache variation. |

## 20. Last-Modified implementation workflow

1. Identify which representation is cached and which media types are returned.
2. Identify the timestamp source reflecting every change to the representation, including fields, associations, embedded resources, and link states.
3. Normalize timestamps to UTC and one-second precision.
4. If timestamps lack sufficient precision or the representation changes rapidly, add an ETag.
5. Use `WebRequest.checkNotModified(...)` if you want to return early before building the representation.
6. Or use `ResponseEntity.lastModified(...)` if you want to publish the validator via the response builder.
7. Set `Cache-Control` appropriately for public, private, or personalized data.
8. Ensure requests with `If-None-Match` prioritize it over `If-Modified-Since`.
9. Test `200`, `304`, timestamp changes, ETag precedence, and empty bodies.
10. Inspect HATEOAS representations across multiple states and principals to ensure validators do not mask link changes.

`Last-Modified` enables clients to check whether a representation has changed since the previous download without re-downloading the body when the data remains unchanged. In Spring HATEOAS, validators must track both data and the representation's hypermedia controls. Combining reliable timestamps, Spring MVC conditional requests, `Cache-Control`, and ETags makes caching effective while keeping responses aligned with resource state.

## References

- [Spring Framework – HTTP Caching](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-caching.html)
- [Spring Framework – WebRequest API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/context/request/WebRequest.html)
- [Spring Framework – ResponseEntity.HeadersBuilder API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.HeadersBuilder.html)
- [RFC 9110 – HTTP Semantics, Last-Modified and Conditional Requests](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 9111 – HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
