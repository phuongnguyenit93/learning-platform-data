# Safe, idempotent, and cacheable are three distinct properties

In REST API design, choosing an HTTP method is choosing a behavioral contract shared by clients, servers, proxies, and caches. The three properties **safe**, **idempotent**, and **cacheable** answer three different questions:

| Property | Question to answer | Practical meaning |
| --- | --- | --- |
| Safe — semantically safe | Does the client request a state change or a business effect? | Allows retrieval, probing, and prefetching without intending to perform a write operation. |
| Idempotent | If the same request is sent again, does the requested effect on the server differ from sending it once? | Serves as the basis for considering retries when a connection drops or no response is received. |
| Cacheable | May an HTTP cache store the response for later requests, and when may it be reused? | Reduces latency, bandwidth, and processing load within the bounds of the cache contract. |

A request can be unsafe yet idempotent. A method can be safe while a specific response is not cached. A POST operation can be designed to prevent duplicate creation without becoming safe.

This lesson belongs to the **HTTP Methods** chapter of the **INTEGRATION_API_REST** module. The examples use order, profile, and payment resources to connect HTTP semantics with URI design, data contracts, status codes, testing, and implementation in Java/Spring or equivalent technologies.

## 1. Distinguish three layers when reading an API contract

Before analyzing each property, separate three layers:

1. **Standard method semantics:** GET is used for retrieval; PUT sets the state of the target resource; DELETE requests removing the association of the resource with the current URI.
2. **Actual endpoint behavior:** Does the code actually implement that semantics, or does a GET delete data?
3. **Conditions of the specific exchange:** Do authentication, cache headers, preconditions, and network conditions allow caching, reuse, or retrying?

Clients and infrastructure typically see only the method, URI, headers, and response. If a server names an endpoint GET but performs a money transfer, the server has broken the contract that these components rely on. You cannot fix that semantic mismatch with a line in the documentation saying "do not call multiple times."

## 2. Safe: the client does not request a state-changing effect

### 2.1. Safe speaks to the intent of the request

A method is safe when its semantics are essentially read-only: the client does not request and does not expect the server to change state as part of the requested action.

For example:

```http
GET /orders/ord-42 HTTP/1.1
Host: api.example.test
Accept: application/json
```

The client wants to retrieve a representation of order `ord-42`. The client is not requesting to confirm the order, deduct inventory, or send an invoice.

The methods defined as safe are **GET, HEAD, OPTIONS, and TRACE**. This is a semantic classification; it does not mean an application must enable or expose all of those methods.

### 2.2. Safe does not mean the server writes absolutely nothing

A GET may still cause the server to:

- Write access logs or operational monitoring metrics.
- Update internal caches.
- Collect statistics for system observability.

These server-managed incidental activities do not turn GET into a write method. The distinguishing line is **which effect belongs to the behavior requested by the client**. If the requested behavior is incrementing a vote count, marking something as read with business impact, spending money, or updating an order, model it with an appropriate method for a write operation.

"Safe" is also not synonymous with "secure." GET still requires authentication and authorization when retrieving private data; it can still leak information if URIs or caching are poorly designed.

### 2.3. Why must GET not be used to perform write actions?

The following design violates safe semantics:

```http
GET /orders/ord-42?operation=cancel HTTP/1.1
```

A query parameter does not turn GET into a method with different semantics. Browsers, crawlers, link-checking tools, or prefetching mechanisms may access the URL without intending to cancel the order.

If cancelling an order is a business state transition with condition checks and its own audit trail, one way to model it is:

```http
POST /orders/ord-42/cancellations HTTP/1.1
Content-Type: application/json

{"reason":"customer_request"}
```

Using POST here does not by itself decide retry capability or duplicate-cancellation prevention. Those behaviors still need to be defined in the endpoint contract. If a different resource model is chosen, another suitable method may be selected; what is mandatory is not assigning write effects to GET.

## 3. Idempotent: repeating does not multiply the requested effect

### 3.1. Definition via effect on state

A method is idempotent if the intended effect on the server of multiple identical requests is equivalent to the effect of a single such request.

You can picture setting a value:

```text
set email = "new@example.test"
set email = "new@example.test"
set email = "new@example.test"

Requested effect: email has the value "new@example.test".
```

Conversely, incremental addition is usually not idempotent:

```text
increase balance by 100
increase balance by 100
increase balance by 100

Effect: balance increases by 300 in total, instead of 100.
```

This comparison examines the effect of the repeated operation itself. It does not assert that the resource cannot be modified by other clients in the meantime.

According to HTTP semantics, **the safe methods, PUT, and DELETE are idempotent**. POST and PATCH have no general idempotency guarantee across all endpoints.

### 3.2. PUT: set the state of a resource at a known URI

Suppose the contract defines PUT as replacing the client-managed set of attributes of a profile:

```http
PUT /profiles/u-17 HTTP/1.1
Content-Type: application/json

{"displayName":"An","email":"an@example.test"}
```

Sending the same request twice still requests that the profile have those same values. The server may separately manage the ID, update timestamp, or audit information; the contract needs to state clearly which fields are client-controlled and which are read-only.

If calling this endpoint each time creates a new profile at a different URI or adds bonus points as a business effect of "setting the profile," that implementation does not satisfy the expected idempotent semantics of PUT.

PUT also does not implicitly mean "only modify the fields present." A partial update contract is usually a better fit for PATCH. Missing-field handling must be clearly described so clients do not lose data by misunderstanding replacement semantics.

### 3.3. DELETE: different status codes can still be idempotent

Consider a sequence of requests where no client recreates the resource in between:

```text
DELETE /drafts/d-8  → 204 No Content
DELETE /drafts/d-8  → 404 Not Found
DELETE /drafts/d-8  → 404 Not Found
```

The requested effect remains that the resource is no longer available at that URI. The second call may report not found because the first call already succeeded.

An API can also specify that DELETE on an already absent resource continues to return `204`. Either policy can be appropriate; what matters is that the contract is clear and clients do not equate "same effect" with "same response."

DELETE does not require immediately and physically erasing every record and backup. If the system retains audit records or uses soft delete, it must still ensure that the observable behavior of the resource matches the published contract.

### 3.4. Idempotent does not require identical responses

The following elements may differ between calls without breaking idempotency:

- Status codes, for example PUT returning `201` on initial resource creation and `200` or `204` on subsequent updates.
- Timestamp headers, trace IDs, and observability information.
- Representation content that depends on server state at response time.

The server may also log each received request. However, one must not use "logs are allowed to repeat" as an excuse to multiply a business effect such as charging money or sending a new fulfillment request on every retry.

### 3.5. PATCH depends on the specific transformation

Two forms of partial update can behave differently:

| Update operation | When reapplying the same operation | Remarks |
| --- | --- | --- |
| Set `displayName` to `"An"` | Still sets the same value | Can be designed to be idempotent. |
| Increment `quantity` by `1` | Continues incrementing | Not idempotent. |
| Append an item to the end of a list | May keep adding duplicate items | Usually not idempotent without a deduplication mechanism. |

Seeing the word PATCH alone is not enough to conclude that retries are safe. You must read the patch document's media type, its transformations, and the endpoint contract. Similarly, a POST can be designed by the application to be idempotent, but that is an application-specific guarantee, not a default of POST.

## 4. Cacheable: responses can be stored and reused conditionally

### 4.1. Must separate "can be stored" from "can be reused immediately"

An HTTP cache can store a response and then use it to satisfy a subsequent request. This decision depends on the method, status code, headers, cache type, and subsequent request.

Two questions must be asked separately:

1. Is the cache allowed to store this response?
2. If stored, may the cache reuse it immediately, or must it revalidate with the server?

GET and HEAD support caching under HTTP semantics, but that does not mean every GET response is stored or can always be reused. HEAD has no response body like GET; caches may use metadata from HEAD according to the corresponding rules.

Example of a public representation that may allow caches to reuse it for a short period:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
ETag: "catalog-v12"

{"items":[{"id":"p-1","name":"Notebook"}]}
```

`max-age=60` specifies freshness lifetime based on the age of the response, not simply 60 seconds from each time a cache receives a copy. When conditions are met, a cache can serve a fresh representation without calling the origin server again.

### 4.2. Three commonly confused directives

| Response header | Core meaning | Usage example |
| --- | --- | --- |
| `Cache-Control: no-store` | Caches must not store this response. | Response contains information the application does not want stored in HTTP caches. |
| `Cache-Control: no-cache` | May be stored, but must be successfully revalidated before being used to satisfy a subsequent request. | Wanting to leverage validators to save payload bandwidth while still checking with the server. |
| `Cache-Control: private, max-age=60` | Allows a private cache to store and use according to freshness; shared caches must not store the response. | Personal data when product policy permits caching on the user's side. |

`no-cache` does not mean `no-store`. `private` is not an encryption or authorization mechanism. For sensitive data, choose an appropriate policy per endpoint and still enforce authentication and authorization on the server.

### 4.3. ETag and conditional GET

A client that already holds a representation with ETag `"catalog-v12"` can revalidate:

```http
GET /products HTTP/1.1
Host: api.example.test
If-None-Match: "catalog-v12"
```

If the representation still matches the validator, the server may return:

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v12"
Cache-Control: public, max-age=60
```

A `304` response does not resend the representation body. The client/cache uses the stored copy and updates metadata according to HTTP rules. This saves bandwidth during revalidation, unlike the case where a cache is still fresh and serves locally without contacting the server.

### 4.4. Cache key and representation variants

A cache must distinguish stored objects accurately. The method and target URI form the basis of the cache key; the URI includes the query string. When a representation varies by a request header, the server must describe the appropriate distinction using `Vary`.

Example:

```http
GET /products?page=1&size=20 HTTP/1.1
Accept-Language: vi
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: public, max-age=60
Vary: Accept-Language
```

Two different pages must be distinguished by URI; two different languages at the same URI must be distinguished by `Accept-Language` as declared. Do not collapse all pages or all languages into a single cache entry.

User-dependent data also carries constraints around authentication and shared caches. Do not use `public` for personal responses just because the endpoint is GET. Using `Vary` also does not replace access-control checks or automatically solve every cross-user data isolation issue.

### 4.5. POST and PATCH can have cacheable responses under specific conditions

Saying "HTTP only allows caching GET" is overly absolute:

- **POST:** HTTP semantics allow caching a response when explicit freshness information is present and `Content-Location` equals the POST target URI. That response may be used for a suitable subsequent GET or HEAD; it does not allow a cache to skip a new POST simply because it saw an identical POST earlier.
- **PATCH:** the PATCH specification also allows caching a response when explicit freshness and a `Content-Location` matching the target URI are present, with the content being a representation of that resource. The stored entry can serve suitable GET/HEAD requests, not substitute for a new PATCH.

Practical support across libraries, proxies, and CDNs for these cases is uneven. When you want to cache the result of a complex query submitted via POST, one design option is to create a result resource with its own URI so clients can retrieve it with GET. You must clearly define the lifetime, access permissions, and data contract of that resource.

PUT and DELETE responses are not cacheable according to the definitions of these methods. Whether a write operation invalidates stale cached entries is a separate issue from caching the write response itself.

## 5. Method comparison table

| Method | Safe by definition | Idempotent by definition | Response cacheability under HTTP semantics |
| --- | --- | --- | --- |
| GET | Yes | Yes | Yes; still depends on status code, headers, and cache rules. |
| HEAD | Yes | Yes | Yes; response has no content, metadata plays a role in caching. |
| OPTIONS | Yes | Yes | Response is not cacheable. |
| TRACE | Yes | Yes | Response is not cacheable. |
| PUT | No | Yes | Response is not cacheable. |
| DELETE | No | Yes | Response is not cacheable. |
| POST | No | Not guaranteed in general | Conditional as described; practical support is limited. |
| PATCH | No | Not guaranteed in general | Conditional per PATCH specification; practical support is limited. |

The table describes the standard contract; it does not guarantee every server's code is correct. A GET endpoint that deletes data is a design bug; it should not be treated as a valid exception for safe GET.

Relationships to remember:

- **Safe implies idempotent in HTTP method classification.**
- **Idempotent does not imply safe:** PUT and DELETE request state changes.
- **Being safe or idempotent does not determine response cacheability.**
- **Cacheable does not mean requests will never be sent to the server under all circumstances.** Caches still must evaluate freshness, validators, scope of use, and the subsequent request.

## 6. Retry: idempotency handles network uncertainty

### 6.1. A timeout does not indicate that an operation failed

Consider an update whose response is lost:

```text
Client                  Server
  | PUT /profiles/u-17     |
  |----------------------->|
  |                        | saves data successfully
  |     connection lost    |
  |<----------- X ---------|
  | timeout                |
```

The client does not know whether the server never received the request, is still processing it, or has already completed it. With an idempotent operation, resending the same request has the same intended effect as sending it once. This is why idempotence is useful when the connection drops before the client receives a response.

However, **idempotent does not mean retrying every error infinitely**. Retry policies must still account for error type, deadline, attempt count, backoff interval, and server hints. Input validation errors or missing permissions usually require fixing the root cause rather than resending verbatim. Many clients retrying simultaneously can also overload the server even if the operation is completely idempotent.

### 6.2. Idempotence does not solve lost updates

Two clients reading a profile and then successively sending PUT with two different versions can overwrite each other's changes. Each PUT is still idempotent, yet the system lacks concurrency control.

A contract can use ETag and `If-Match`:

```http
PUT /profiles/u-17 HTTP/1.1
Content-Type: application/json
If-Match: "profile-v7"

{"displayName":"An Nguyen","email":"an@example.test"}
```

If the current version no longer matches, the server returns `412 Precondition Failed` instead of blindly overwriting.

Distinguish validators for two purposes:

| Mechanism | Primary purpose in the example |
| --- | --- |
| `If-None-Match` in GET | Check whether the stored copy is still usable; may receive `304`. |
| `If-Match` in PUT | Write only if the resource still matches the version that was read; otherwise `412`. |

If the first PUT succeeded but the response was lost, resending with the same old `If-Match` may receive `412` because the version changed. That does not make PUT lose idempotency: the retry creates no additional write effect. The client must re-read and reconcile state, or use an operation-tracking mechanism if it needs to know the exact result of the previous request.

### 6.3. Payment-creating POST needs its own duplicate-prevention contract

A payment creation request may not be idempotent:

```http
POST /payments HTTP/1.1
Content-Type: application/json

{"orderId":"ord-42","amount":250000,"currency":"VND"}
```

If the server creates a new payment on every receipt, retrying after a timeout can create multiple payments. One application option is to add a deduplication key:

```http
POST /payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: checkout-ord-42-attempt-1

{"orderId":"ord-42","amount":250000,"currency":"VND"}
```

In this example, `Idempotency-Key` is part of the API contract that must be documented. Sending the header alone does not automatically create idempotency; the server must implement the corresponding mechanism:

1. Authenticate and authorize before looking up a stored result for a key.
2. Partition keys by principal/tenant and operation type to avoid cross-context collisions.
3. Record the key, request fingerprint, and processing state atomically or via an equivalent coordination mechanism.
4. For the same key and same data, return the existing result or an in-progress status per the contract; do not create another payment.
5. For the same key but different data, reject with a published error code, such as `409 Conflict`.
6. Publish key retention duration and behavior after expiration. Clients keep the same key when retrying the same operation; a new business operation uses a new key.

Two requests with the same key can arrive concurrently. A "check not exists then insert" approach without atomic constraints can allow both to run. Furthermore, when calling an external payment gateway, local database deduplication is not enough to prevent duplicate charges after a mid-flight failure; provider-side keys or an appropriate recovery workflow must be coordinated.

This is business-effect deduplication, not HTTP caching. Remembering a result by key does not make POST safe, nor does it guarantee every distributed effect occurs exactly once.

## 7. Caching after write operations: the three properties remain independent

Suppose the following responses are currently cached:

```text
GET /products/p-1
GET /products?page=1&size=20
GET /categories/c-2/products
```

After updating the price with `PUT /products/p-1`, related representations may become stale. HTTP caches have rules to invalidate the target URI after a successful response to an unsafe method they observe. However, caches do not automatically infer all business relationships between products, list pages, and categories; other caches may also not see the write operation.

Therefore, the design must decide acceptable staleness, TTL, validators, and how to invalidate related representations. An idempotent PUT can still coexist with a list GET returning stale data while its cache entry remains valid.

Do not use a stale cached result to conclude that a write operation did not occur. Also do not invalidate caches using a GET with business side effects just to keep the UI in sync; preserve proper method semantics and choose a dedicated cache update mechanism.

## 8. Bringing the properties into contracts and testing

When implementing in Java/Spring, mapping a handler to GET or PUT only declares the HTTP method. Correctness also depends on services, database transactions, external system effects, and cache configuration. These commitments can be documented in endpoint docs or OpenAPI alongside header and error code examples.

A contract should answer:

- Which resource does the request read or modify? Which fields are replaced, preserved, or server-managed?
- Does resending the same request create additional resources or business effects?
- Is a deduplication key, validator, or precondition required? What is the key's scope and lifetime?
- May the response be stored by private/shared caches? How are freshness and variants determined?
- Which responses may differ between the first call and a repeated call?

Useful behavioral test scenarios:

| Scenario | What to observe |
| --- | --- |
| Call order GET multiple times | Does not transition order state, create payments, or perform write effects not requested by the client. |
| Send PUT to the same URI with the same data twice | Final business state equals sending once; no duplicate business records generated. |
| Send DELETE twice | Resource remains absent; second status code matches the contract. |
| Resend quantity-increment PATCH | Quantity may increment further; client does not assume retryability without extra guarantees. |
| Send two concurrent payment POSTs with the same key | Only one logical payment operation is created; the other request is handled per contract. |
| Reuse key with different payload | Rejected per policy; does not mistakenly return the result of old data. |
| GET with matching `If-None-Match` | Receives `304` with no representation body and can reuse the stored copy. |
| PUT with stale `If-Match` | Does not overwrite newer data; receives `412` per contract. |
| Retrieve private profile via shared cache | Response and configuration prevent leaking data to other users. |
| Fetch two pages or two languages | Cache distinguishes URI and variants properly, never serving the wrong representation. |

For idempotency tests, compare **business effects** alongside the response: number of payments, resource state, inventory levels, or number of calls sent to external services. Comparing only returned JSON can miss duplicated effects.

## 9. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "Safe means no authentication needed." | Safe refers to requested effects; read permissions must still be checked. |
| "Idempotent means any number of calls returns the same JSON." | This property examines the intended server effect, not identical responses. |
| "Second DELETE returns 404 so it is not idempotent." | The resource remains absent; the effect is not multiplied. |
| "PUT always prevents lost updates." | Preconditions or concurrency control are needed to handle clients overwriting each other. |
| "PATCH is never idempotent." | PATCH has no general guarantee; value-setting operations can be designed to be idempotent. |
| "GET is always cached." | Responses must still satisfy cache rules; `no-store` can forbid storage. |
| "`no-cache` forbids storing the response." | It forces revalidation before use on a subsequent request. |
| "Having an idempotency key means having an HTTP cache." | That is an application deduplication contract; HTTP caching has separate semantics. |
| "Cacheable POST means subsequent POSTs can be skipped." | POST caching conditions do not allow using a stored entry to replace a new POST automatically. |

## 10. Self-check exercises

### Scenario A: unsubscribe link

An API provides `GET /subscriptions/s-3?cancel=true` and immediately cancels the subscription. Is this request safe?

**Suggested answer:** The implementation violates GET's safe semantics. Write actions must be modeled with an appropriate endpoint/method. A confirmation page can be opened via GET, while the cancellation action must be sent separately under a contract with permission checks.

### Scenario B: setting product price

A client sends the same `PUT /products/p-1` twice with the same price representation. The first call returns `200`, and the second returns `204`. Can you conclude the endpoint is not idempotent?

**Suggested answer:** No. You must inspect the intended effect on the resource and related business effects. Different status codes are not enough to draw that conclusion.

### Scenario C: personal profile with `no-store`

`GET /me` returns `Cache-Control: no-store`. How should the three properties be understood?

**Suggested answer:** GET has safe and idempotent semantics. The specific response is forbidden from being stored in HTTP caches by `no-store`; you cannot infer from the GET method that the response is cached.

### Scenario D: timeout when creating a payment

A client did not receive a response from a payment POST and generates a new key to retry. Does that design prevent duplicates?

**Suggested answer:** Not yet. The new key may be interpreted by the server as a new operation. Retrying the same operation must keep the corresponding key and data within the committed retention window, and the server must perform deduplication properly.

When evaluating a REST endpoint, always ask three separate questions: **what effect is the client requesting, does repeating that effect multiply it, and under what conditions may the response be reused?** Answering each with a concrete contract helps you choose the right method, write sound retry policies, and configure caching consistently.
