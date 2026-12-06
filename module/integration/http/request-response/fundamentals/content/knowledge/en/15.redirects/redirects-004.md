# 301 and 302: Method Considerations After Redirection

An application sends an order-creation request:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 25

{"sku":"BOOK-42","qty":1}
~~~

The server returns:

~~~http
HTTP/1.1 302 Found
Location: /orders/new
Content-Length: 0
~~~

In your view, will the next request be **POST /orders/new** with the old JSON or **GET /orders/new** with no body?

**You cannot answer just from seeing 302.** HTTP permits a user agent to change **POST to GET** when automatically following **301 Moved Permanently** or **302 Found**, for compatibility with the historical behavior of many browsers. But this is a **permitted option**, not a requirement that "every client must always convert POST to GET". Another client may preserve POST, stop at the 302 response, or refuse to follow the redirect based on policy. That inconsistency is precisely why 301/302 must be used carefully with APIs that carry bodies and side effects.

In the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module, this lesson dives into **301 and 302: method considerations after redirection**. The topic ties into the entire HTTP request-response journey: target URI, HTTP method, status, Location field, headers, body, protocol version, connections, redirects, caching, and how client-server pairs implement the semantics properly.

**After this lesson, you will be able to:**

- Read the exact meaning of **301** versus **302** without confusing "permanent/temporary" with "preserve/convert method".
- Explain why **POST → GET can occur** when following 301/302, and why you must not assume it always occurs.
- State clearly that when switching POST → GET, the **request body and content-describing fields** cannot be copied as before.
- Choose **303** when needing to view a result after POST, and **307/308** when needing to preserve the method, rather than misusing 301/302.
- Distinguish redirect requests from **retries**, body replay, idempotency, and duplicate-creation handling.
- Test behavior using **curl**, Java **HttpClient**, browser **fetch()**, and **Spring MVC** server examples.
- Predict the impact on **Location, caching, reverse proxies, Authorization, cookies, CORS, and TLS**.
- Debug by tracing the **method at each hop**, not just the final status and URL.

## 1. A Redirect Consists of Multiple Request-Responses, Not an In-Place Edited Request

Documentation navigation example:

~~~text
Client                              Server
  |                                    |
  | GET /old                           |
  |----------------------------------->|
  |                                    |
  | 301 Location: /new                 |
  |<-----------------------------------|
  |                                    |
  | (Client decides to follow redirect)|
  |                                    |
  | GET /new                           |
  |----------------------------------->|
  |                                    |
  | 200 OK + response body             |
  |<-----------------------------------|
~~~

There are **two requests** and **two responses**. The 301 response is the complete result for the first request. It can be cached or handed back to the application for custom handling. Only when the client decides to follow Location is another request created.

What to note during analysis:

| Element | First request/response | Next request/response |
|---|---|---|
| Target URI | **/old** | Determined from **Location** and base URI |
| Method | GET/POST/PUT/... chosen by client | Follows **redirect status and user-agent policy** |
| Body | Can be empty or have content | May be dropped, kept, or unreplayable |
| Headers | Host, Content-Type, Authorization, Cookie, ... | Must be re-selected appropriately for the new URI and method |
| Connection | Connection to initial origin | May be same or different origin, TLS, HTTP version |
| Response status | 301 or 302 | Could be 2xx, 3xx, 4xx, 5xx; **200 is not guaranteed** |

### Not every client follows redirects automatically

An HTTP client may have **NEVER**, **NORMAL**, or **ALWAYS** modes depending on the library; browsers can use different redirect modes for fetch. A 302 response **does not force every API client** to immediately issue a new request. If the client stops, the application reads status 302 and Location instead of automatically receiving a body from the target URL.

## 2. How Do 301 and 302 Differ?

| Property | **301 Moved Permanently** | **302 Found** |
|---|---|---|
| URI relationship | Resource moved to new URI **permanently** | Resource is **temporarily** located at another URI |
| URI clients should treat as primary going forward | May update links to the new URI | Continue using the old URI for future requests |
| Location | URI reference pointing to permanent target | URI reference pointing to temporary target |
| POST across redirect | User agent **may** convert POST to GET | User agent **may** convert POST to GET |
| Method preservation guarantee | **No** | **No** |
| Cacheability | Cacheable under HTTP, including suitable heuristic freshness | Cacheable if conditions met, usually needs explicit freshness |
| Common cases | Changing doc URLs or canonical endpoints | Temporarily redirecting for campaigns, rollouts, beta versions |

### 2.1. "Permanent" does not dictate the method

Example:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /v2/orders
~~~

**301** indicates the URI change is permanent; it **does not** mean "the old POST must be resent intact". How the next request is built also follows method-conversion semantics and client behavior.

### 2.2. "Temporary" does not guarantee POST is preserved

~~~http
HTTP/1.1 302 Found
Location: /temporary/orders
~~~

**302** indicates the target URI is temporary; it **does not** mean "if the request was POST, after the redirect it stays POST". This is a classic source of surprises when developers use 302 to forward a write operation.

### 2.3. Permanent does not mean unchangeable

A system can reverse a decision after returning 301, yet browsers, clients, or caches may remember the new URI. Therefore, **reverting server config does not guarantee every client will automatically return to the old URI**.

### 2.4. Temporary does not mean lasting only a few seconds

302 can be used for many days during an experimental rollout if the source URI is still considered the stable address. Actual cache duration also depends on headers like **Cache-Control** and HTTP caching rules.

## 3. Why Does the POST → GET Exception Exist? Historical Compatibility Context

In web history, many browsers automatically converted POST to **GET** at the new URI when following **301/302**. This behavior became so widespread that HTTP Semantics today **permits** a user agent to change POST to GET for 301/302 redirects in compatibility scenarios.

Consider the flow:

~~~http
POST /legacy-checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"cartId":"C-42"}
~~~

The server returns:

~~~http
HTTP/1.1 302 Found
Location: /checkout-result
Content-Length: 0
~~~

A user agent following the redirect in the **POST → GET** direction will create:

~~~http
GET /checkout-result HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

In this example:

- The first request **POST /legacy-checkout** has a JSON body.
- The **302** response returns Location, carrying no directive forcing POST to be preserved.
- The user agent chooses **GET /checkout-result** per permitted behavior.
- **The JSON body is not reattached to the new GET as if it were still POST**.

Another client might stop at 302 or choose another behavior per policy. Hence, if the server *requires certainty* about the new method, 301/302 is an ambiguous choice.

### 3.1. 301 carries the same method trap

~~~http
POST /api/v1/orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"item":"BK-42"}
~~~

Response:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /api/v2/orders
~~~

The application expects POST at **/api/v2/orders**, yet the user agent may send **GET /api/v2/orders**. The new endpoint might return **405 Method Not Allowed**, **404 Not Found**, or GET the collection instead of creating an order. Even when the redirect target is right, **the post-redirect method can still violate the business contract**.

### 3.2. Do not interpret "may" as "must"

These three statements differ:

1. "Clients **may** switch POST to GET when following 301/302." — accurate per HTTP semantics.
2. "Clients **must** switch POST to GET when following 301/302." — wrong; there is no universal guarantee.
3. "Clients **must preserve** POST when following 301/302." — also wrong; 301/302 provide no preservation guarantee.

If the system needs predictable behavior, design responses using codes that state intent clearly: **303**, **307**, or **308**.

## 4. When the Method Changes, Body and Headers Must Be Re-evaluated

A new request is a different HTTP message. You cannot create the next request by taking the old request, swapping the URL, and changing only the word **POST** to **GET**.

### 4.1. Does the body tag along when POST becomes GET?

In a POST → GET redirect, the body of the prior POST request **is not resent** as the body of the new GET under that redirect behavior.

~~~text
Request A
  POST /orders
  Content-Type: application/json
  Content-Length: 25
  Body: {"sku":"BOOK-42","qty":1}

Response A
  302 Location: /orders/42

Request B (if user agent switches POST -> GET)
  GET /orders/42
  Body: no original POST body
~~~

Accordingly, the GET target should **not** expect the old POST JSON payload to perform the order-creation endpoint's work. If the server wants the client to view a created resource, that resource must be retrievable separately; if forwarding the order-creation operation itself, use a method-preserving status and account for replayability.

### 4.2. Content-specific fields must be updated accordingly

When a redirect converts POST to GET, fields describing the previous POST content **must not be copied verbatim** onto the new GET:

~~~http
Content-Type: application/json
Content-Length: 25
Content-Encoding: gzip
~~~

For example, sending a bodyless **GET** while keeping **Content-Length: 25** produces an inconsistent message that can cause server processing errors or framing issues. The old body's **Content-Type: application/json** also no longer describes any content in the new request.

**Let the HTTP client rebuild the message properly for the new method/body**, instead of manually copying POST's content-describing headers.

### 4.3. Authorization, Cookie, and Host cannot be copied unconditionally

If Location changes origin:

~~~text
POST https://api.example.com/orders
302 Location: https://other.example.net/orders/42
~~~

then the method may change, **and** the hostname differs. You must not arbitrarily forward:

~~~http
Authorization: Bearer <token>
Cookie: session=<value>
Host: api.example.com
~~~

to the URI **other.example.net**. The client must select the Host/authority of the new target, manage credentials per origin policy and cookie scope, and avoid attaching secret headers of the old origin to every post-redirect request.

### 4.4. Other fields must also be constructed for the target request

**Origin**, **Referer**, **Content-Length**, **Transfer-Encoding**, **Expect**, or **Content-Digest** (if present) should not be copied mechanically. Some are recomputed by the client, while others must be dropped or forwarded only when appropriate for the new method, body, and origin.

The core takeaway is not memorizing every header one by one, but understanding that **a redirect creates a new request with independent semantics**. Rely on a trustworthy HTTP client and explicit policies.

## 5. Use 303, 307, or 308 When Clearer Semantics Are Needed

When discovering that 301/302 do not adequately express method intent, you do not always need to "hack the client to keep POST". HTTP provides distinct redirect codes so **the server can state clearly what it wants**.

| Code | URI Persistence | Notable Use Case | POST when client follows |
|---|---|---|---|
| **301 Moved Permanently** | Permanent | Moving canonical URL long-term | **May** switch to GET |
| **302 Found** | Temporary | Temporary URL move | **May** switch to GET |
| **303 See Other** | Points to another resource to view | Viewing operation result (Post/Redirect/Get) | Usually switches to GET |
| **307 Temporary Redirect** | Temporary | Need to preserve method at new target | **Keeps POST** |
| **308 Permanent Redirect** | Permanent | Need to preserve method at permanent replacement URI | **Keeps POST** |

### 5.1. 303: when the intent is "view the result"

Example of a client creating an order:

~~~http
POST /orders HTTP/1.1
Host: shop.example.com
Content-Type: application/json

{"sku":"BOOK-42"}
~~~

The server processed the operation and points to a resource representing the result:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Content-Length: 0
~~~

A client following 303 can send:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

Here **GET is the behavior intentionally directed by the server**, unlike returning **302** and *hoping* the browser converts POST to GET. The **Post/Redirect/Get** pattern separates side-effecting requests from data-display requests.

**303 does not mean the POST operation always succeeded**: you must consider the response and server business handling. It also does not prevent a client from resending the original POST outside the redirect flow.

### 5.2. 307: temporary redirect that preserves the method

A gateway wants to temporarily redirect POST to a new endpoint:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /uploads-node-b
Content-Length: 0
~~~

If the client follows the redirect, the next request's method **remains POST**. If the request has a body, the client must be able to resend the corresponding content; otherwise, it may stop or report an error.

**Do not confuse them:** 302 is also temporary, yet **does not guarantee keeping POST**; 307 is temporary and **guarantees not changing the method**.

### 5.3. 308: permanent URI move that preserves the method

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders
Content-Length: 0
~~~

If an API replaces a POST/PUT endpoint long-term and requires clients not to change the method, **308** states the intent better than **301**. However, the new URI must actually support the same method, body schema, auth mechanism, and business contract, or provide a compatibility layer.

### 5.4. Choosing via two independent questions

~~~text
                          Target URI
                             |
                   Is it another resource
                   to GET/view a result?
                     /             \
                   Yes              No
                   |                 |
                  303         Is new URI permanent?
                                /          \
                              Yes           No
                              |              |
                     Need to keep       Need to keep
                        method?            method?
                       /        \         /        \
                     Yes         No     Yes         No
                     |            |      |           |
                    308          301    307         302
~~~

This diagram helps pick codes in common scenarios. **It does not replace business conditions, client support, body replayability, and cache policy**.

### 5.5. Why not just always use 307/308?

If the server's goal is **POST followed by GET for the result**, 307/308 preserves POST and can cause the result endpoint to receive an unexpected POST. In that case, **303** is better suited.

If a pure GET resource changed path permanently, **301** remains a reasonable option; there is no need to change every GET redirect to 308.

## 6. Method Table: GET, HEAD, POST, PUT, PATCH, DELETE

To avoid "only remembering POST → GET", look at the semantics across methods.

### 6.1. Practice matrix

| Original method | With 301/302 | With 303 | With 307/308 |
|---|---|---|---|
| **GET** | Usually GET if followed | Retrieval to another URI | Keeps GET |
| **HEAD** | Must not arbitrarily switch to GET just due to POST compatibility | May use HEAD to fetch metadata | Keeps HEAD |
| **POST** | User agent **may** switch to GET | Usually uses GET to view result | Keeps POST |
| **PUT** | Do not apply POST exception to arbitrarily change method | Evaluate semantics of switching to retrieval | Keeps PUT |
| **PATCH** | Do not apply POST exception to arbitrarily change method | Evaluate semantics of switching to retrieval | Keeps PATCH |
| **DELETE** | Do not apply POST exception to arbitrarily change method | Evaluate semantics of switching to retrieval | Keeps DELETE |

**Note:** This table summarizes standard messages and status-selection principles; whether a specific library automatically follows or does not follow redirects must be verified separately. Not every client supports every method and redirect scenario.

### 6.2. GET when following 301/302

~~~text
GET /articles/old
  |
  | 301 Location: /articles/new
  v
GET /articles/new
~~~

This is a common situation with low risk of losing a body. Still, verify whether the new target URI is same-origin, whether there is a redirect loop, the final status, and the cache policy.

### 6.3. HEAD is a distinct method

A **HEAD** request is used to retrieve metadata associated with a representation without fetching the body like GET. Do not assume 302 for HEAD also arbitrarily turns into GET and downloads the full representation; the historical exception commonly discussed is **POST → GET**.

Example:

~~~http
HEAD /documents/current HTTP/1.1
Host: docs.example.com
~~~

If the response redirects, check whether the user agent follows HEAD properly, especially when a CLI tool uses **-I** and a browser uses GET for the same URL.

### 6.4. PUT/PATCH can carry large bodies or preconditions

~~~http
PATCH /orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json
If-Match: "v7"

{"status":"paid"}
~~~

When moving an update endpoint's URI, you must preserve **method, body, and preconditions such as If-Match** per contract. If the new URI only allows GET or does not understand the old ETag, the redirect can fail even if Location is valid.

### 6.5. DELETE can cause side effects

A **DELETE** endpoint is not a read query. Never write a redirect engine that turns every method into GET because "302 usually converts POST". If an API wants to move DELETE's URI while preserving the method, 307/308 is clearer.

**Principle:** The HTTP method is part of request semantics, not arbitrary data you can alter just to "get through a redirect".

## 7. Body Replay, Retries, Idempotency, and Duplicate Requests

Redirecting with the right method is still not enough to ensure correctness for write operations.

### 7.1. Can the body be read again?

For example, a client uploads a large file from a one-shot stream:

~~~text
POST /uploads
Body: 500 MB one-shot stream

Response: 307 Location: /uploads-backup
~~~

**307** wants the method to remain POST, yet the client may have already consumed the original stream. Some HTTP clients have replayable body publishers, while others do not. The client may stop following the redirect rather than attempting to resend incorrect data.

Notice the distinction among:

- **Semantic method preservation** of the redirect status.
- **Payload regeneration capability** of the client when creating the new request.
- **Safety of executing the operation an additional time** in business terms.

Those three concepts are not identical.

### 7.2. Redirect is not retry, though it can accompany resent requests

- **Redirect:** server returns 3xx with Location, directing the client to another URI.
- **Retry:** client repeats a request due to timeout, connection error, or a retry strategy.
- **Replay:** client resends method/body for a redirect or retry.

If the first request already created a transaction while the response to the client was lost, a retry can create a duplicate. A 307/308 alone does not change that problem.

### 7.3. Non-idempotent POST and Idempotency-Key

Suppose:

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Idempotency-Key: payment-C-42
Content-Type: application/json

{"amount":1000,"currency":"VND"}
~~~

If the API supports an idempotency key, the server can use it to recognize a single business operation rather than creating a new transaction on each repetition. **Idempotency-Key is not an automatic feature of HTTP redirects**; it is a contract the API must implement and document clearly.

If the request crosses to another origin, verify that forwarding this header is allowed/intended and that both backends share a compatible idempotency mechanism.

### 7.4. Idempotent PUT does not mean zero cost on resend

PUT is defined as idempotent in HTTP semantics regarding the *intended effect of multiple identical requests*, which does not mean re-uploading hundreds of MB is free or causes no side effects in logs, versioning, or billing. Clients still need appropriate timeout, replay, and retry policies.

### 7.5. A 3xx response can arrive before or after the body is sent

Depending on when the server/gateway returns the response, the client may **not have finished sending the request content** or may have sent it completely. Mechanisms like **Expect: 100-continue** can influence how clients send bodies, yet there is no guarantee every client/backend avoids transmitting data before a redirect.

Do not design large redirects as the sole load-balancing mechanism if body retransmission cost is significant; a reverse proxy or upstream routing may be more suitable.

## 8. Caching: Why 301 and 302 Differ Even After the First Request

Beyond the permanent/temporary URI distinction, **301 and 302 have different caching consequences**, which can complicate debugging methods.

### 8.1. 301 can be cached

~~~http
HTTP/1.1 301 Moved Permanently
Location: /docs/new
Cache-Control: public, max-age=86400
Content-Length: 0
~~~

In this example, **max-age=86400** indicates 86,400 seconds (24 hours) of freshness under HTTP caching rules if the response meets the relevant conditions.

A cache can store the **301 response for the old URI** and reuse it when permitted. Next time, the client may not have to ask the origin to learn Location.

### 8.2. 301 belongs to statuses that can use heuristic freshness

In RFC 9111, **301** is one of the statuses for which caches are allowed to use heuristic freshness under appropriate conditions. Hence, the server omitting **Cache-Control: max-age=...** **does not mean** 301 is guaranteed to be re-queried on every visit.

**Permanent** still does not mean "cached forever". Actual reuse duration and conditions depend on caching rules and real-world configuration.

### 8.3. 302 is cacheable if freshness is explicit

~~~http
HTTP/1.1 302 Found
Location: /campaigns/november
Cache-Control: public, max-age=60
Content-Length: 0
~~~

This is a temporary redirect, yet the response has explicit freshness of **60 seconds**. It is incorrect to say "302 is never cached".

On the other hand, if a redirect is selected by user, cookie, or fast-changing upstream state, pick a cautious cache policy, for example:

~~~http
HTTP/1.1 302 Found
Location: /campaigns/variant-b
Cache-Control: private, no-store
Content-Length: 0
~~~

**no-store** instructs caches not to store the response under HTTP semantics; use it when appropriate for data/operational policy.

### 8.4. Caching the redirect differs from caching the final response

~~~text
GET /legacy
   |
   | 301 Location: /current
   | Cache entry A (if permitted)
   v
GET /current
   |
   | 200 OK + HTML
   | Cache entry B (if permitted)
   v
Display content
~~~

A cache storing 301 **does not automatically have** the HTML of **/current**; responses have separate target URIs and cache policies. If the final response is 404 or 500, a successful 301 redirect does not make the business operation succeed.

### 8.5. Vary and queries can change Location

A server might redirect:

~~~text
/docs?lang=vi -> /vi/docs
/docs?lang=en -> /en/docs
~~~

Or use **Accept-Language** to pick the target:

~~~http
HTTP/1.1 302 Found
Location: /vi/docs
Vary: Accept-Language
Cache-Control: private, max-age=120
~~~

Cache keys and response selection must consider the relevant variants. A CDN that strips queries or ignores Vary can serve someone else's redirect or wrong language.

### 8.6. Why does caching affect testing methods?

Once a permanent redirect has been cached, a test client might **stop calling the old URI on the server**. If you only look at new backend access logs, you might think the request never happened.

Inspect the redirect chain from **clients and caches/proxies**, especially right after changing 301 to 302 or vice versa. Also test GET and POST separately with proper HTTP tools; a browser that remembered a permanent redirect may prevent you from seeing the original response.

### 8.7. Do not assume POST and GET share the same cache entry

HTTP caches use **method and target URI** as core components of the cache key along with other selection factors. Caching responses for methods other than GET has specific rules.

If a client switches **POST → GET** when following 301/302, the next request differs in method and target URI from the original POST. You cannot infer from a cached redirect for GET that every POST to the old URI will be handled identically, especially when server state or policies differ.

## 9. Location and the New URL: Right Method with Wrong Target Still Fails

After choosing the status, the server must provide a meaningful **Location URI reference**. Clients resolve the reference against the **target URI of the request that just received the response**.

Suppose:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

| Location | Target URL after resolution |
|---|---|
| **/v2/orders/42** | https://api.example.com/v2/orders/42 |
| **43** | https://api.example.com/v1/orders/43 |
| **../43** | https://api.example.com/v1/43 |
| **?view=summary** | https://api.example.com/v1/orders/42?view=summary |
| **//orders.example.net/items/42** | https://orders.example.net/items/42 |
| **https://other.example.net/a** | https://other.example.net/a |

### 9.1. Trailing slash on the base matters

~~~text
Base A:     https://example.com/docs
Location:   next
Resolved A: https://example.com/next

Base B:     https://example.com/docs/
Location:   next
Resolved B: https://example.com/docs/next
~~~

Do not add or drop a trailing slash on the base without understanding the URI contract. A **302** can be valid yet lead to the wrong path if the server produces a relative Location under wrong assumptions.

### 9.2. Query-only Location replaces old query

~~~text
Base:     https://example.com/search?q=java&page=1
Location: ?page=2
Resolved: https://example.com/search?page=2
~~~

**q=java is not preserved automatically.** If a redirect of a POST or GET needs to retain filters, the server must generate a Location containing the desired query.

### 9.3. Fragment inheritance of HTTP redirects

The user opens:

~~~text
https://docs.example.com/old#install
~~~

The server returns:

~~~http
HTTP/1.1 301 Moved Permanently
Location: /new
Content-Length: 0
~~~

When Location contains no fragment, the user agent must process the redirect as if the old fragment **#install** were inherited, if any:

~~~text
https://docs.example.com/new#install
~~~

If Location is **/new#overview**, the new fragment is used. If Location is **/new#**, an explicit empty fragment **does not inherit** the old fragment.

Fragments are not automatically sent in the HTTP request target; inheritance happens client-side.

### 9.4. Network-path reference can change the host

~~~http
Location: //auth.example.net/login
~~~

With an HTTPS base, the target URI is **https://auth.example.net/login**. This is not a path on the old hostname. Changing origin can require different DNS/TLS and alter Authorization, Cookie, and CORS policies.

### 9.5. Each redirect hop has its own base URI

~~~text
Request A: https://example.com/old
301 Location: /docs/

Request B: https://example.com/docs/
302 Location: next

Request C: https://example.com/docs/next
~~~

Do not resolve **next** against **Request A** anymore. A manual redirect client must use the URI of the **request that received the latest response** as the base for that response's Location.

### 9.6. 301/302 may lack Location or have an invalid Location

When a response contains no valid target URI reference, the client lacks enough data to know the new URL. Do not guess the target from status 301/302. The client can return the raw response, report an error, or stop following.

## 10. Distinguishing 301/302 from 201/304 to Avoid Logic Bugs

### 10.1. 201 Created + Location is not a redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"created"}
~~~

A **201** response says a resource was created. **Location** points to the primary newly created resource and does not implicitly ask the client to send a **new GET**. If the client wants the representation, it can send GET afterward on its own.

### 10.2. 304 Not Modified belongs to 3xx but does not switch target

~~~http
GET /guide HTTP/1.1
Host: docs.example.com
If-None-Match: "guide-v4"
~~~

Response:

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v4"
Cache-Control: max-age=120
~~~

304 provides information for conditional requests and cache validation. Do **not** issue a GET to a new URI just because the status divided by 100 equals 3.

### 10.3. Content-Location has separate semantics

~~~http
HTTP/1.1 200 OK
Content-Location: /orders/123?view=summary
Content-Type: application/json

{"id":123}
~~~

**Content-Location** describes a URI associated with the representation in the response per HTTP Semantics—**not** a redirect directive like Location in 301/302.

### 10.4. 405 Method Not Allowed after a redirect is an investigation signal

The client sends POST to **/legacy/orders**, the server returns 301 Location **/v2/orders**, and the client converts POST to GET; the new endpoint only supports POST, so it may return:

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: POST
~~~

A 405 at the new target does not by itself prove the URI is wrong. **The method change** may be the cause. Log the method at every hop and use 308 if the goal is to preserve POST when moving the URI long-term.

## 11. Cross-Origin Redirects: Method Conversion and Security Occur Together

A server can return:

~~~http
HTTP/1.1 302 Found
Location: https://payments.example.net/receipt/42
Content-Length: 0
~~~

for the request:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Authorization: Bearer <token>
Content-Type: application/json

{"cartId":"C-42"}
~~~

Here there are **two independent changes**:

1. **Method** may change **POST → GET** per user-agent policy when following 302.
2. **Origin** changes from **shop.example.com** to **payments.example.net**, so credentials, cookies, connection, and TLS must be re-evaluated.

Even when the target URI is valid and the new method is GET, do not copy all fields of the original POST to the new host.

### 11.1. Checking origin by scheme, host, and effective port

| URL A | URL B | Same origin? |
|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Yes |
| https://api.example.com/a | https://api.example.com:443/b | Yes |
| https://api.example.com/a | https://api.example.com:8443/b | No |
| https://api.example.com/a | http://api.example.com/b | No |
| https://api.example.com/a | https://auth.example.com/b | No |

**Same IP does not mean same origin.** DNS for two hosts may point to the same load balancer, yet security boundaries are still determined by the URL and relevant HTTP/browser policies.

### 11.2. Authorization must be handled per new origin

A dangerous implementation:

~~~text
POST URL-A with Authorization
  -> receives 302 Location: URL-B
  -> creates GET URL-B
  -> copies Authorization from URL-A
~~~

If URL-B belongs to another domain, the token can leak. Use an HTTP client that manages authentication per policy, or explicitly verify the new origin/host before sending any secret header.

### 11.3. Cookies have their own scope

Browsers pick cookies for the new request based on **Domain, Path, Secure, SameSite**, and related rules. Converting POST to GET **does not mean** all old cookies will continue to be sent.

If a redirect goes from HTTPS to HTTP, **Secure** cookies are not sent over a connection not deemed secure under cookie policy. A login flow can fail due to cookie scope or SameSite even though Location is right.

### 11.4. CORS and redirects in the browser

Browser **fetch()** enforces both redirect policy and CORS. A valid 302 response does not guarantee JavaScript is permitted to read the final response from the new origin. A cross-origin request can require preflight; redirects are also subject to Fetch-specific restrictions.

Do not diagnose CORS errors solely by looking at 302. Inspect **Origin**, CORS response headers, actual method, preflight if any, and target origin.

### 11.5. HTTPS → HTTP is a downgrade

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://api.example.com/new
~~~

If the client follows, the new hop uses HTTP and may lack TLS protection. Browsers, Java HttpClient, and other clients may reject or upgrade it per their own policies. **Do not assume a permanent redirect is always safe**.

### 11.6. Open redirect

A server uses query **next** as Location:

~~~text
GET /login?next=//other.example.net/welcome
~~~

If Location is **//other.example.net/welcome**, when resolved against an HTTPS base, the client goes to hostname **other.example.net**. This is a network-path reference, not a regular path.

Prevent this by parsing/resolving first, checking scheme/host/port, and allowing only accepted targets. Do not validate hostnames using arbitrary substring searches.

### 11.7. SSRF across multiple redirect hops

A backend fetching external URLs can encounter:

~~~text
https://public.example.net/feed
    |
    | 302 Location: http://internal-service.local/admin
    v
http://internal-service.local/admin
~~~

If the client auto-follows without validating the new hop's address, it can reach internal networks against policy (**SSRF**). Validate **every post-redirect URL, scheme, hostname, port, and connection address**, along with hop limits and DNS/timeouts.

There is no fundamental safety distinction that 301 causes SSRF while 302 does not; **both can change targets**.

## 12. Reverse Proxies: Public URL and Upstream URI Can Differ

Public client calls:

~~~text
https://api.example.com/v1/orders
~~~

Reverse proxy forwards:

~~~text
http://orders-service:8080/orders
~~~

Backend returns 301:

~~~http
HTTP/1.1 301 Moved Permanently
Location: http://orders-service:8080/orders-new
~~~

This can be an **invalid Location for Internet clients**: the name **orders-service** is an internal DNS service name that may not resolve externally, and port 8080 may be blocked.

### 12.1. Pick target URLs per public contract

When the proxy exposes the API only under **/v1/**, Location should probably be:

~~~http
Location: /v1/orders-new
~~~

or the configured full public URI:

~~~http
Location: https://api.example.com/v1/orders-new
~~~

Do not build Location from the backend socket's hostname/port without considering the public URL.

### 12.2. Forwarded and X-Forwarded-* headers

The proxy may supply:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

Applications can reconstruct the public scheme/host/prefix from a **trusted proxy's** metadata. However, those headers can be spoofed by clients if the gateway does not filter/overwrite them at the edge.

**Never take an arbitrary X-Forwarded-Host for password-recovery URLs, callbacks, or permanent 301/302 redirects without validation**; open redirects or host header injection can occur.

### 12.3. Redirect loop when the gateway terminates TLS

~~~text
Browser: HTTPS /account
    -> Gateway receives HTTPS, forwards internal HTTP
    -> Backend sees HTTP, returns 301 to HTTPS /account
    -> Browser calls HTTPS /account again
    -> Gateway keeps forwarding internal HTTP
    -> ...
~~~

The bug is caused by the backend **misidentifying the public scheme**, not by HTTP 301 inherently creating loops. Changing 301 to 302 might only make the loop less cache-sticky without **fixing the root cause**. Designate which layer handles HTTPS redirects and how to detect trusted scheme info.

### 12.4. Path rewrites can cause 404 after redirect

~~~text
Public:    /v1/orders
Upstream:  /orders
Backend:   Location: /orders-new
Resolved:  https://api.example.com/orders-new
~~~

If the gateway routes only under **/v1/**, the post-redirect URL lacks the prefix. The result can be **404** even when the 301/302 status and method are right.

### 12.5. Can a proxy change the method?

A proxy forwarding a request from an HTTP/2 leg to HTTP/1.1 **is not permitted to arbitrarily turn POST into GET** merely because the HTTP version changed. The method conversion we are analyzing is the behavior of a **user agent following a 301/302 redirect**, not a rule of HTTP/2/3 framing.

A proxy may return a 301/302 response itself; the client then issues a new request per policy. Log requests at both the **gateway** and the **backend**, because the backend may never see the first request if the proxy redirected at the edge.

## 13. Browser: Form POST, Navigation, and fetch()

### 13.1. Form POST via 302

HTML example:

~~~html
<form action="/checkout" method="post">
  <input type="text" name="orderId" value="C-42">
  <button type="submit">Submit</button>
</form>
~~~

The server returns:

~~~http
HTTP/1.1 302 Found
Location: /receipt/42
~~~

The browser can switch to GET to fetch **/receipt/42** per 302's historical behavior. That is why many web forms "seem to work" with 302. Still, if the clear goal is *after POST, view the result resource*, **303 See Other** expresses intent more clearly and avoids relying on a compatibility exception.

### 13.2. Fetch auto-follow, manual, or error

In browser JavaScript:

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ cartId: "C-42" }),
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
~~~

**redirect: "follow"** allows the browser to handle redirects per Fetch. If the server returns 301/302 and the initial request was POST, the Fetch algorithm has rules for converting method and body appropriately. The response received by code may be the **final response**, not the initial 302 response.

**Do not use response.redirected as a safeguard before sending secret data**: by the time the final response arrives, requests across other hops may already have happened.

### 13.3. Manual redirect in the browser does not guarantee reading Location

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  body: new URLSearchParams({ cartId: "C-42" }),
  redirect: "manual"
});
~~~

In browsers, a redirect response in manual mode can be represented as an **opaqueredirect**. JavaScript **does not have default access to Location**, even though the server sent that header. This is an important difference between **browser fetch** and a **backend HTTP client** with auto-follow disabled.

### 13.4. "error" mode

~~~javascript
await fetch("/checkout", {
  method: "POST",
  body: JSON.stringify({ cartId: "C-42" }),
  redirect: "error"
});
~~~

When a redirect occurs, Fetch with redirect mode **error** does not return a normally followed final response; the application must handle the error per API. This is the choice when an operation **does not allow automatic redirection**.

### 13.5. CORS preflight and method

A cross-origin POST with **Content-Type: application/json** can trigger a preflight before the actual request. If 302 then changes the method to GET on the new hop, debugging must distinguish the **OPTIONS preflight**, the **initial POST**, and the **subsequent GET**; do not mistake OPTIONS for the "post-redirect method" of POST.

## 14. HTTP/1.1, HTTP/2, and HTTP/3 Do Not Change 301/302 Semantics

HTTP/1.1 sends a request line:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sku":"BOOK-42"}
~~~

HTTP/2 can represent the equivalent via pseudo-headers:

~~~http
:method: POST
:scheme: https
:authority: api.example.com
:path: /orders
content-type: application/json

{"sku":"BOOK-42"}
~~~

A 301/302 response in HTTP/2 or HTTP/3 still carries the **same HTTP status and Location semantics**. How frames are transmitted or using QUIC does not eliminate the POST→GET exception.

If the client follows Location and converts POST to GET, the new request will have **:method: GET** in HTTP/2/3 or **GET /path HTTP/1.1** in HTTP/1.1, depending on the connection/protocol chosen.

Redirecting to a different origin can result in a **new DNS/TLS connection** or reusing an eligible connection under pooling rules. **Method conversion does not depend on reusing a TCP connection**.

## 15. Observing Actual Methods with curl

**curl** is useful because you can observe **the status, Location, and method of every hop**, especially when comparing 301/302 against 307/308.

### 15.1. Try POST without following redirects yet

~~~bash
curl -v \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","qty":1}' \
  'http://localhost:8080/demo/redirect-302'
~~~

When using **--data**, curl sends POST by default per that flag. If the test server returns 302, with default following disabled, you can see the 302 response and Location without a second request.

**localhost:8080** is an **illustrative endpoint you need to create** (e.g., with Spring in a later section); the command is not claimed to succeed without starting the matching server first.

### 15.2. Add -L to follow redirects

~~~bash
curl -L -v --max-redirs 5 \
  -H 'Content-Type: application/json' \
  --data '{"sku":"BOOK-42","qty":1}' \
  'http://localhost:8080/demo/redirect-302'
~~~

With curl and status 301/302/303, when doing a normal POST, curl can convert POST to GET per its default redirect behavior. With 307/308, method and body are preserved according to tool policy and capability.

**Check the actual verbose output**: look for request lines or equivalent info such as:

~~~text
> POST /demo/redirect-302 HTTP/1.1
< HTTP/1.1 302 Found
< Location: /demo/target
> GET /demo/target HTTP/1.1
~~~

The trace above is only an **expected result in a test scenario**, not output from a running server. The first response may lack a body; the final response will depend on the target handler.

### 15.3. The --post301 and --post302 flags

curl provides options such as:

~~~bash
curl -L --post301 -v \
  --data 'name=alice' \
  'http://localhost:8080/demo/redirect-301'

curl -L --post302 -v \
  --data 'name=alice' \
  'http://localhost:8080/demo/redirect-302'
~~~

The **--post301** and **--post302** flags instruct curl to keep POST across the respective statuses instead of switching to GET per default behavior. This **controls curl client behavior** and **does not turn server HTTP 301/302 into 307/308**.

In production systems, if the server needs to preserve the method regardless of client, design with **307/308** rather than expecting every API consumer to enable a specific curl flag.

### 15.4. Do not overuse -X POST

~~~bash
curl -L -v -X POST \
  --data 'name=alice' \
  'http://localhost:8080/demo/redirect-302'
~~~

**-X POST** forces a custom method token on requests constructed by curl. When combined with **-L**, forcing the method can make the trace look like it "still sends POST" even when body or redirect handling differs from using **--data** without -X.

Therefore:

- Use **--data** to make a POST in ordinary tests.
- Use **-v** to inspect the actual method at each hop.
- Only use **--post301/--post302** when wanting to test the corresponding explicit behavior.
- Avoid drawing conclusions about the HTTP standard from a single method-forcing command.

### 15.5. -I sends HEAD, not GET

~~~bash
curl -I 'http://localhost:8080/demo/redirect-302'
~~~

**-I** usually sends a HEAD request. The handler/server may return a different status than for POST, and the POST→GET exception does not apply as a test of POST. Thus, **curl -I does not replace actually testing POST**.

### 15.6. Inspecting chains and hop counts

~~~bash
curl -L -v --max-redirs 4 \
  'http://localhost:8080/demo/old'
~~~

**--max-redirs** limits the number of redirects followed. If encountering a loop, record each status, raw Location, resolved URI, and new method.

### 15.7. Do not use --location-trusted carelessly

curl has options that raise trust levels for redirects, which can allow sending credentials across different hosts under certain conditions. **Do not enable flags like --location-trusted just to "make the redirect work"**, especially when Location comes from an untrusted source.

If **-v** output contains Authorization, Cookie, or personal data, filter it before sharing logs.

### 15.8. curl on Windows

In PowerShell, **curl** can be an alias/different command depending on version and environment. Invoke **curl.exe** when you want the real curl CLI. The **\** line continuations in the examples above are Bash-style shell syntax; in PowerShell you can use a single-line command:

~~~powershell
curl.exe -L -v --data 'name=alice' 'http://localhost:8080/demo/redirect-302'
~~~

## 16. Java HttpClient: Separating Receiving 302 from Deciding to Follow

Java **java.net.http.HttpClient** has redirect settings and returns response metadata, allowing you to test client policy options.

### 16.1. Disable auto-follow to inspect 301/302

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectPostRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        URI uri = URI.create(
            "http://localhost:8080/demo/redirect-302"
        );

        HttpRequest request = HttpRequest.newBuilder(uri)
            .timeout(Duration.ofSeconds(10))
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-42\",\"qty\":1}"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Initial method: " + request.method());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());
        System.out.println(
            "Location: " +
            response.headers().firstValue("Location").orElse("(none)")
        );
    }
}
~~~

With a test server returning **302**, the code receives **status 302** without automatically creating a request to Location. This code **makes an HTTP call to localhost when run**, so a running test server is required.

### 16.2. Enable redirects per Java HttpClient policy

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class FollowPostRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/redirect-302")
            )
            .header("Content-Type", "application/json")
            .POST(HttpRequest.BodyPublishers.ofString(
                "{\"sku\":\"BOOK-42\",\"qty\":1}"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URL: " + response.uri());
        response.previousResponse().ifPresent(previous ->
            System.out.println(
                "Previous status: " + previous.statusCode()
            )
        );
    }
}
~~~

**Redirect.NORMAL** allows following redirects per Java policy, excluding certain disallowed transitions such as **HTTPS → HTTP**. **Response URI** can be the final URI; **previousResponse()** lets you trace the prior response if followed.

**Do not infer the next request's method solely from response.uri() or the final status.** Log the method on the test server or verify the behavior on the Java/HTTP client version you actually use.

### 16.3. Redirect modes

| Configuration | Purpose |
|---|---|
| **HttpClient.Redirect.NEVER** | Do not follow redirects automatically |
| **HttpClient.Redirect.NORMAL** | Follow redirects per normal policy; do not follow HTTPS → HTTP |
| **HttpClient.Redirect.ALWAYS** | Broader policy; does not imply bypassing safety rules |

**ALWAYS does not mean "must resend every body stream", "skip certificates", or "copy every credential to every origin".** Those have separate policies and must be tested.

### 16.4. Manual following must read status too, not just Location

Example computing target URI:

~~~java
URI current = URI.create(
    "https://api.example.com/v1/orders"
);
URI next = current.resolve("/v2/orders");
~~~

Here **next** is URI **https://api.example.com/v2/orders**. Yet **URI.resolve() does not decide between POST and GET**. To follow manually:

1. Read status **301, 302, 303, 307, 308**.
2. Choose the new method according to status and application policy.
3. Handle body and content headers accordingly.
4. Check scheme/host/port, credentials, loops, and hop limits.
5. Never send requests automatically to disallowed URIs.

**Do not write a full production redirect engine** just to satisfy a test case. When method preservation is required, a more reliable approach is usually fixing the server to use the proper status and testing a supported HTTP client.

## 17. Spring MVC: Building a Test Server to See Whether POST Becomes GET or Is Preserved

To verify the exact post-redirect method, use a server with endpoints that:

1. Accept **POST** and return status 301, 302, 303, 307, or 308.
2. All statuses use **Location: /demo/target**.
3. The target endpoint returns JSON reporting **the actual method the server received**.

That way learners do not have to guess from the final URL.

### 17.1. Illustrative controller

~~~java
import java.net.URI;
import java.util.Map;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RedirectMethodDemoController {

    private ResponseEntity<Void> redirect(HttpStatus status) {
        return ResponseEntity.status(status)
            .location(URI.create("/demo/target"))
            .build();
    }

    @PostMapping("/demo/redirect-301")
    public ResponseEntity<Void> permanentLegacy() {
        return redirect(HttpStatus.MOVED_PERMANENTLY);
    }

    @PostMapping("/demo/redirect-302")
    public ResponseEntity<Void> temporaryLegacy() {
        return redirect(HttpStatus.FOUND);
    }

    @PostMapping("/demo/redirect-303")
    public ResponseEntity<Void> seeOther() {
        return redirect(HttpStatus.SEE_OTHER);
    }

    @PostMapping("/demo/redirect-307")
    public ResponseEntity<Void> temporaryPreserving() {
        return redirect(HttpStatus.TEMPORARY_REDIRECT);
    }

    @PostMapping("/demo/redirect-308")
    public ResponseEntity<Void> permanentPreserving() {
        return redirect(HttpStatus.PERMANENT_REDIRECT);
    }

    @RequestMapping(
        path = "/demo/target",
        method = {
            RequestMethod.GET,
            RequestMethod.POST,
            RequestMethod.PUT
        }
    )
    public Map<String, String> target(
        HttpServletRequest request
    ) {
        return Map.of(
            "methodReceived", request.getMethod(),
            "pathReceived", request.getRequestURI()
        );
    }
}
~~~

This is an **illustrative controller** placed in a Spring Boot/Spring MVC application with proper web dependencies and configuration. It is **not a production system** and does not handle authentication, rate limits, order creation, or sensitive data controls.

### 17.2. Expectations when testing curl -L

After starting the test server at **localhost:8080**, try:

~~~bash
curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-301'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-302'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-303'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-307'

curl -L -v --data 'x=1' \
  'http://localhost:8080/demo/redirect-308'
~~~

In curl's usual behavior, **301/302/303** on POST can result in GET at the target endpoint, while **307/308** preserve POST. Check the **methodReceived** JSON and verbose output to confirm.

Do not use one client's result to generalize to all clients. To test another policy, compare with **--post301** or **--post302** and with a configured Java HttpClient.

### 17.3. Expected results with default curl and a replayable body

| POST to endpoint | First response | Method likely received by target server with default curl -L |
|---|---|---|
| **/demo/redirect-301** | 301 | GET |
| **/demo/redirect-302** | 302 | GET |
| **/demo/redirect-303** | 303 | GET |
| **/demo/redirect-307** | 307 | POST |
| **/demo/redirect-308** | 308 | POST |

These are **expected lab guidelines**, not a report that the commands were actually run. If your runtime or curl version differs, record your observations and consult the client documentation.

### 17.4. Production Spring example: choosing 303 after successful POST

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutController {
    @PostMapping("/checkout")
    public ResponseEntity<Void> checkout() {
        // Assume business logic created receipt with ID 123.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/receipts/123"))
            .build();
    }
}
~~~

Using **303** in this example makes the code's intent clear: the client should **view the receipt**, not resend POST to create the receipt again.

### 17.5. Production Spring example: preserving POST across a permanent API version move

~~~java
import java.net.URI;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ApiMigrationController {
    @PostMapping("/api/v1/orders")
    public ResponseEntity<Void> migratedOrders() {
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT)
            .location(URI.create("/api/v2/orders"))
            .build();
    }
}
~~~

For an API whose new endpoint **truly supports POST and the corresponding payload**, 308 is clearer than 301. Still, this depends on API client redirect support, body replayability, and authentication contracts.

### 17.6. Gateway configs must also be tested per method

Nginx or an API gateway may return 301/302 before the request reaches Spring. If the test controller never sees the initial POST while the client receives 301, the gateway may have redirected at the edge. Inspect **public routes**, **upstream rewrites**, and **raw responses**.

Illustrative proxy rule:

~~~nginx
location = /api/v1/orders {
    return 308 /api/v2/orders;
}
~~~

If **POST** must be forwarded, **308** fits the method-preservation requirement better than **301**. However, a real gateway needs routing, TLS, auth, timeouts, caching, and policies; this snippet is not a complete Nginx file.

## 18. Troubleshooting When POST "Disappears" After a Redirect

### 18.1. Case study: target server only sees GET

Suppose the backend team reports: "We returned 301 to the new endpoint, yet API clients always report 405."

Trace:

~~~text
Hop 1:
  POST https://api.example.com/v1/orders
  -> 301 Location: /v2/orders

Hop 2:
  GET https://api.example.com/v2/orders
  -> 405 Method Not Allowed
     Allow: POST
~~~

**Immediate cause:** the client used GET after 301, while the new endpoint only accepts POST. That **can be permitted client behavior**, not necessarily a standards violation by the client.

**Resolution:** If migration truly requires keeping POST, consider **308**; verify payload, auth, and replay capability, then test existing clients.

### 18.2. Case study: browser works but Java client does not

The browser submits a form POST, gets 302, and navigates to the receipt page via GET. A Java client configured with **Redirect.NEVER** returns the raw 302 to the application.

**Cause:** Browser and Java client have **different redirect policies**. The server relied on browser behavior without publishing a clear API contract.

**Resolution:** Choose **303** when switching to GET to view a result, or return **201 Created** for a resource-creation API and let the client decide when to GET the new resource.

### 18.3. Case study: stream upload via 307 fails

The client uploads POST to **/uploads**; the server returns **307 Location: /uploads-node-b**. The client stops with a "cannot retry request body" error.

**Cause:** 307 requires preserving POST when following, yet the body stream is not available to send again.

**Resolution:** The upload contract should let the client prepare the destination before uploading data, provide replayable content if needed, or use upstream routing to avoid forcing the client to upload twice. Do not change 307 to 302 just to make the error "disappear", because 302 can drop the body and method.

### 18.4. Case study: redirect loop due to slash

~~~text
POST /orders/
  -> 301 Location: /orders
GET /orders
  -> 302 Location: /orders/
GET /orders/
  -> ...
~~~

A slash-canonicalizer route and another middleware can conflict. If POST is converted to GET on the first hop, the loop becomes even harder to diagnose if you only inspect the final method.

**Resolution:** Trace hop by hop, unify trailing-slash route policies, avoid conflicting rules, and consider the method semantics of canonicalizing POST.

### 18.5. Case study: HTTP to HTTPS behind a proxy

The browser POSTs to an HTTPS URL; the gateway terminates TLS and forwards internal HTTP. The backend sees HTTP and returns **301 Location: HTTPS same URL**. The browser follows, potentially switching POST to GET, then loops or hits a method mismatch.

**Two bugs may exist simultaneously:** misreading the public scheme creates a redirect loop, and using 301 for POST allows the method to change. Fix both the public scheme detection config and the redirect status/logic, not just one of them.

### 18.6. Quick debugging table

| Symptom | Check first |
|---|---|
| POST turned into GET | Status 301/302/303, client redirect policy |
| POST stayed POST after 302 | Client has a POST-preserving policy or equivalent flag |
| GET to new URL then 405 | Endpoint only supports POST; method changed |
| PUT/POST failed to follow 307/308 | Body stream not replayable, redirects disabled, or blocked by policy |
| Location points to wrong host | Public URL vs. upstream host, Forwarded headers |
| New URL lost query | URI reference resolution, query-only Location |
| Redirect loop | Every status/Location, slashes, scheme, and proxy |
| Client does not see new 301 | Stale cache or remembered redirect |
| CORS error after redirect | Target origin, Fetch redirect/CORS policy |
| Cookie disappeared | Domain, Path, Secure, SameSite of target URL |
| Token leaked | Copied Authorization cross-origin |
| Duplicate order created | Retry/replay/idempotency, not just redirect status |

### 18.7. 8-step workflow

1. **Identify the initial request's method/body** (POST, PUT, GET, whether it has a payload).
2. **Record the first response's status and raw Location**.
3. **Check the target URI after resolution**, including scheme/host/port/path/query.
4. **Record the actual method/body of the next request**, without guessing.
5. **Check which fields are dropped/kept** per the new body and origin.
6. **Repeat for every hop** to locate loops, 405, 404, 5xx, or policy failures.
7. **Inspect gateway/cache** if client and backend traces disagree.
8. **Fix server status per contract** and re-test across supported clients; do not just toggle a tool option.

## 19. Practice Exercises with Answers

The following exercises require reasoning from **initial request method + redirect status + Location + client policy**, not just status code names. When an exercise says "if the client follows", assume the client is allowed to stop if policy or sending conditions are unsuitable.

### Exercise 1 — Permanence of 301

A documentation page moves permanently from **/help** to **/docs**. For typical GETs, is 301 or 302 better?

**Answer:** **301 Moved Permanently** is usually appropriate because the new URI is announced as a permanent target. **308** can also be used if method preservation is needed in relevant cases. Choose 302 only when the new target is temporary.

### Exercise 2 — Temporariness of 302

A website sends users from **/offers** to **/weekend-sale** during a campaign, and intends to continue using **/offers** as the main URI afterward. Which code should be considered?

**Answer:** **302 Found** is usually suitable for GET; it describes the current location as temporary. If non-GET requests must preserve their method, consider **307**.

### Exercise 3 — POST through 301

A client POSTs to **/v1/orders**, and the server returns **301 Location: /v2/orders**. Is it guaranteed the client will POST to the new URI?

**Answer:** **No.** A user agent **may** convert POST to GET when following 301 under historical compatibility rules. If POST must be preserved, consider **308**.

### Exercise 4 — POST through 302

A client POSTs to **/orders**, and the server returns **302 Location: /orders/123**. A browser switches to GET. Did the browser necessarily violate the standard?

**Answer:** **No.** POST → GET when following 302 is permitted behavior. However, do not rely on it as a guarantee across all clients.

### Exercise 5 — Does 302 force GET?

An HTTP client follows 302 without changing POST to GET. Can one claim every client is required to match common browsers?

**Answer:** **No.** 301/302 **allow** converting POST → GET, without forcing every user agent to do so. You must check the policy of the client in use.

### Exercise 6 — When needing GET to view a result

Checkout POST succeeds; the server wants the client to retrieve the receipt URI via GET. Does 302 or 303 express this more clearly?

**Answer:** **303 See Other** clearly states the intent to "see another resource", usually via GET, rather than relying on 302's POST→GET exception.

### Exercise 7 — Temporarily preserving POST

For one hour, the backend wants clients to send POST **/uploads** to **/uploads-b** while keeping the method. 302 or 307?

**Answer:** **307 Temporary Redirect**, because it is both temporary and guarantees not changing the method when followed.

### Exercise 8 — Permanently preserving POST

An API moves POST **/api/v1/orders** to POST **/api/v2/orders** permanently. 301 or 308?

**Answer:** **308 Permanent Redirect** if method preservation is required. Verify the new endpoint is body/auth-compatible and clients support following the redirect.

### Exercise 9 — GET on 301 and 308

A documentation GET receives 301 or 308 to a new URI. Why do many people notice no method difference?

**Answer:** When the client follows, GET usually stays GET. The method-preservation difference stands out for POST; both codes must still be evaluated for caching policy and permanence.

### Exercise 10 — HEAD is not POST

A client sends HEAD and receives 302. Can we assume the historical "POST → GET" exception also applies to convert HEAD to GET?

**Answer:** **No.** The exception is specified for POST. HEAD has distinct semantics, and redirect following must match the method/status.

### Exercise 11 — PUT through 301

A resource-updating PUT API returns 301. The server relies on this to "guarantee PUT is resent". Is that reliable?

**Answer:** **Do not rely on 301** for an API's method-preservation requirement. When guaranteeing no method change on follow, use **308** if the new URI is permanent.

### Exercise 12 — Temporary PATCH

A client sends PATCH with JSON Merge Patch; the server wants to redirect temporarily while keeping PATCH and payload. Use 302 or 307?

**Answer:** **307**, along with verifying the body can be resent and the target endpoint understands the patch media type and conditional headers.

### Exercise 13 — DELETE and method conversion

A redirect engine converts every method (including DELETE) to GET upon receiving 301/302. Is that reasonable?

**Answer:** **No.** Do not apply the POST→GET exception to all methods. That can drastically alter request semantics.

### Exercise 14 — Body when POST → GET

A POST has a JSON body, and following 302 the client decides to convert to GET. Should the JSON body remain on the new GET request?

**Answer:** **No.** When choosing POST→GET behavior, the client drops the prior POST body; the new HTTP request must be built properly for GET.

### Exercise 15 — Wrong Content-Length

A client converts POST to GET yet keeps **Content-Length: 25** even though the new request has no body. Is this safe?

**Answer:** **No.** The header describing old framing/content is no longer valid. The new request must be built consistently with the current method and body.

### Exercise 16 — Old body's Content-Type

A POST has **Content-Type: application/json**, and 302 is followed as a bodyless GET. Must the old Content-Type be retained?

**Answer:** **No.** Content-Type describes body content; when the old body is dropped, the client must adjust/remove appropriate content-specific headers.

### Exercise 17 — 405 at the new endpoint

Client POSTs **/v1/orders**, gets 301 Location **/v2/orders**, and then gets **405 Allow: POST** at the new endpoint. What could be the cause?

**Answer:** The client may have switched POST to GET when following 301, while the new endpoint only supports POST. Trace the method at every hop; if preserving POST, consider 308.

### Exercise 18 — Redirect.NEVER in Java

Java HttpClient using **Redirect.NEVER** receives 302 with Location. Will it automatically send GET to Location?

**Answer:** **No.** The application receives the first response and can read Location; to follow, another policy/mechanism is required.

### Exercise 19 — Java NORMAL and method

Java HttpClient uses **Redirect.NORMAL**; the final response has status 200. Can we deduce from status 200 alone that the target request was definitely GET?

**Answer:** **No.** You must inspect each hop's status and the method the server actually received, per client policy and Java version. The final response alone does not prove the method.

### Exercise 20 — curl -L and POST

curl uses **--data** to POST and adds **-L** to follow a 302 redirect. How can we verify the new method?

**Answer:** Inspect **-v** output at every hop, checking request lines or a response body from the target endpoint reflecting the method; do not rely solely on the initial request's **--data** flag.

### Exercise 21 — --post302

What is the curl option **--post302** used for?

**Answer:** It instructs curl to maintain POST across **302** redirects to control curl's behavior, rather than converting POST to GET per its default behavior. It does not turn server status 302 into 307.

### Exercise 22 — The -X POST trap

Why can **-X POST -L --data ...** cause confusion when testing method conversion?

**Answer:** **-X** forces a custom method in curl and can make the request line still look like POST when other redirect/body rules have intervened. Use **--data** normally, inspect verbose output, and only use special flags when needed.

### Exercise 23 — curl -I

Why is **curl -I** insufficient to test POST after 301/302?

**Answer:** Because **-I** usually sends **HEAD**, not POST. HEAD cases do not reflect the POST→GET exception.

### Exercise 24 — Caching of 301

The server fixed Location on a 301, yet the browser still goes to the old cached URL. What could be the cause?

**Answer:** The 301 may have been cached or remembered by browser/proxy/CDN per policy; inspect freshness, cache directives, and the actual chain before concluding the server is still wrong.

### Exercise 25 — Caching of 302

Can a 302 with **Cache-Control: public, max-age=60** be cached?

**Answer:** **It can**, when HTTP caching conditions are met. Temporary does not mean uncacheable.

### Exercise 26 — Relative Location

Client POSTs **https://example.com/docs/old**, receiving 302 **Location: next**. What is the target URL?

**Answer:** **https://example.com/docs/next**. The new method still depends on status/client policy; URI resolution and method conversion are two different concerns.

### Exercise 27 — Cross-origin Location

A client POSTs with Authorization to **api.example.com**, receiving 302 Location **//other.example.net/new**. May the token be copied to the new request?

**Answer:** **Do not copy arbitrarily**. This URI changes host after resolution, so credentials/cross-origin policies must be evaluated; blindly copying can leak the token.

### Exercise 28 — Reverse proxy TLS loop

Browser uses HTTPS, gateway forwards internal HTTP, backend continuously returns 301 Location to the same HTTPS URL. Does replacing 301 with 302 fix the root bug?

**Answer:** **No.** The cause is the backend misreading the public scheme. Fix the config/proxy trust; changing status might only alter cache/method behavior without resolving the loop.

### Exercise 29 — Retries and idempotency

A client sends a payment-creating POST, the response is lost, and the client retries or replays after a redirect. Do 307/308 automatically prevent charging twice?

**Answer:** **No.** Redirect statuses do not automatically make business operations idempotent. An idempotency mechanism per API contract and accurate transaction state handling are required.

### Exercise 30 — Choosing the right code for requirements

Select the most appropriate status for four scenarios:

~~~text
A. Move documentation read URL permanently, mainly GET.
B. Temporarily redirect a POST and require keeping POST.
C. Move a PUT endpoint permanently and require keeping PUT.
D. POST finished; want browser to GET the receipt page.
~~~

**Answer:** A → **301** (308 can also work); B → **307**; C → **308**; D → **303**. All four still require valid Locations and proper client/cache/security policies.

## 20. Summary

~~~text
              Server wants to redirect?
                       |
                       v
            Target is to view result after POST?
                    /         \
                  Yes          No
                  |             |
                 303     Is new URI permanent?
                           /       \
                         Yes        No
                         |           |
                  Need to keep    Need to keep
                    method?         method?
                     /    \          /    \
                   Yes    No       Yes     No
                   |       |        |       |
                  308     301      307     302
~~~

**Four core conclusions:**

1. **301 is permanent, 302 is temporary** regarding URI relationships. This distinction does not determine the new method by itself.
2. **With 301 and 302, user agents may change POST to GET.** This is permitted behavior for historical compatibility, **not an obligation on every client**. If a client chooses POST→GET, the prior POST's body and content-specific fields must not be copied verbatim onto GET.
3. **Use 303 when needing GET to view a result; use 307/308 when needing to preserve the method.** "Preserving the method" does not guarantee body replay succeeds or that the operation is safe to retry.
4. **Inspect the entire redirect chain**, including method, target URI, Location, headers, body, cache, TLS, origin, credentials, and reverse proxies. Right target URL with wrong method can still lead to 405, lost data, or incorrect business behavior.

### One-page cheat sheet

| What do you want? | What to choose? | Watch out for |
|---|---|---|
| Change URI permanently, mainly GET | **301** | Caching/remembered redirects, valid Location |
| Change location temporarily, mainly GET | **302** | POST can turn into GET |
| After POST, view result via GET | **303** | Distinguish from 201 Created |
| Change URI temporarily and preserve method | **307** | Body replay, origin, credentials |
| Change URI permanently and preserve method | **308** | Client migration, caching, body replay |

Semantically sound HTTP client-server interaction requires **a status that states intent clearly**, **a Location that pinpoints the right target URI**, and **a client that constructs the next request with the right method, body, and security constraints**. When a system wrongly turns POST into GET, the most effective check is **tracing the method at every hop**, not changing statuses by guesswork.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): Section 15.4 on 301, 302, 303, 307, 308, method conversion, and Location.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability, freshness, cache key, Vary, 301/302 caching.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, relative resolution, path/query, and fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, framing, and HTTP/1.1 messages.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and HTTP/2 semantics.
- [Fetch Standard](https://fetch.spec.whatwg.org/): redirect statuses, request methods, bodies, and browser fetch policies.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect types and method behaviors.
- [Java SE API — HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): Java client redirect policies.
- [Java SE API — URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): resolving Location URI references.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): creating status and Location in controllers.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--post301**, **--post302**, **--max-redirs**, **--verbose**.
- [NGINX — Rewrite Module](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html): returning redirect statuses in reverse proxies.
