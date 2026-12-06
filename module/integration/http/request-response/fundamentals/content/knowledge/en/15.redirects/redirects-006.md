# 307 and 308: Preserving Both Method and Content Across Redirects

An API receives a file upload request:

~~~http
PUT /uploads/42 HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

The server wants the client to send that request to a different URI because the system just changed storage locations. If the server returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/uploads/42
Content-Length: 0
~~~

then **if the client chooses to follow the redirect**, it **must not automatically convert PUT to GET**. The next request must continue carrying the semantics of **PUT with the corresponding content**, directed to the new URI:

~~~http
PUT /storage/uploads/42 HTTP/1.1
Host: files.example.com
Content-Type: application/octet-stream
Content-Length: 5

hello
~~~

The second request illustrates a client **capable of replaying the content**. In practice, the body may come from a one-shot stream or a non-reproducible source; in that case, the client may **not follow the redirect**. This is the core distinction: **307/308 require preserving the method when followed, yet do not guarantee every client can automatically replay the body in all circumstances**.

The lesson **"307 and 308: Preserving Both Method and Content Across Redirects"** belongs to the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the HTTP request-response journey, it connects **URLs, methods, status codes, headers, bodies, HTTP versions, connections, redirects, caching, and transport errors** to help design semantically accurate client-server communication.

**Learning objectives:**

- Accurately distinguish **307 Temporary Redirect** and **308 Permanent Redirect**.
- Explain the constraint **not to change the request method during automatic redirection**, and its impact on request content.
- Understand the boundaries between **must preserve method**, **ability to replay the body**, and **safety of executing the operation again**.
- Choose 307/308 properly compared to **301, 302, 303, 201, and 304**.
- Resolve the target URI properly from absolute/relative **Location** values and trace multiple redirect hops.
- Evaluate the impact of **caching, origin, authentication, CORS, TLS, reverse proxies, and streaming uploads**.
- Practice with **Java HttpClient, Spring MVC, curl**, and inspect the actual request at the target.
- Debug scenarios where POST turns into GET, bodies fail to replay, duplicate requests occur, redirect loops happen, or data leaks.

## 1. Nature of Redirects: A 3xx Response Does Not Retroactively Edit the Prior Request

An HTTP redirect chain involves **at least two exchanges** when the client follows the redirect:

~~~text
Client                                 Server / Gateway
   |                                           |
   | PUT /uploads/42                           |
   | Content: hello                            |
   |------------------------------------------>|
   |                                           |
   | 307 Location: /storage/uploads/42         |
   |<------------------------------------------|
   |                                           |
   | Client checks Location, policy, body      |
   |                                           |
   | PUT /storage/uploads/42                   |
   | Content: hello                            |
   |------------------------------------------>|
   |                                           |
   | 200/201/204 or other response             |
   |<------------------------------------------|
~~~

The **307** response is the response to **PUT /uploads/42**. Only after receiving the response and deciding to follow the redirect does the client create the second request.

**Do not assume the server forwarded the request internally.** Internal proxy forwarding and HTTP redirects are two separate mechanisms. With a redirect, the client sees 3xx + Location and may have to resend content over the network.

| Component | Initial request | Request after 307/308 if followed |
|---|---|---|
| Target URI | Old URI | New URI computed from **Location** |
| Method | PUT, POST, PATCH, ... | **Method preserved** |
| Request content | May or may not be present | Must preserve the meaning of content to send; client needs replay capability |
| Content-specific headers | Describe original content | Must continue accurately describing actual content sent |
| Host/authority | Initial origin | Computed for **target origin** |
| Authorization/Cookie | Per initial request | **Re-evaluated** per target scope and policy |
| Connection | HTTP/1.1, HTTP/2, HTTP/3... | May reuse or open another suitable connection |
| Final response | Unknown | 2xx not guaranteed; could be 3xx/4xx/5xx |

### What if the client does not follow the redirect?

An HTTP client configured with redirects disabled or unable to replay the body can return directly:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /storage/uploads/42
~~~

to application code. **307/308 do not force every client to automatically make a second request**. The method-preservation constraint applies **if the user agent performs automatic redirection**.

## 2. 307 Temporary Redirect: Preserves Method, Temporary Target

**307 Temporary Redirect** informs the client that the resource can temporarily be accessed at a different URI. Clients should continue using the source URI for future requests unless given new information.

Example of an API temporarily routing requests to a processing region:

~~~http
POST /v1/uploads HTTP/1.1
Host: uploads.example.com
Content-Type: application/json

{"fileId":"f-42","size":500}
~~~

Response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v1/uploads-region-b
Cache-Control: no-store
Content-Length: 0
~~~

A client following the redirect and able to resend the content continues with:

~~~http
POST /v1/uploads-region-b HTTP/1.1
Host: uploads.example.com
Content-Type: application/json

{"fileId":"f-42","size":500}
~~~

Here:

- **307 is temporary:** source URI **/v1/uploads** remains the preferred public entry point.
- **Does not convert POST to GET:** does not alter the API operation type.
- **Location** supplies the target URI.
- **no-store** illustrates a cache policy choice when target routes change rapidly.

### 2.1. When is 307 appropriate?

- A write endpoint is **temporarily** moved during an operational window, and clients must preserve the method.
- Upload requests must go to another URI for a short period and **clients are already designed to support body replay**.
- An API temporarily shifts paths during a rollout without wanting clients to permanently change the primary URI.

**Note:** If a gateway already received a large upload, returning 307 late can force the client to re-upload the entire file. Being HTTP-valid does not automatically make a redirect an efficient operational design.

### 2.2. "Temporary" does not mean only a few seconds

A 307 can be deployed for hours or days during a regional shift. It remains **temporary** as long as the old public URI is treated as the address clients should continue using.

### 2.3. 307 and 302 are both temporary, yet differ on method

| Behavior | **302 Found** | **307 Temporary Redirect** |
|---|---|---|
| Source URI | Continues as the URI to use going forward | Continues as the URI to use going forward |
| POST when followed | User agent **may** switch POST → GET | **Must not change POST** |
| PUT/PATCH | Check client method policy; do not rely on 302 to express method preservation | Must not change method when followed |
| Cases with body | Prone to confusion if client converts method | Clear on method, yet needs content replay capability |
| Cache | Cacheable when allowed under HTTP conditions | Cacheable when allowed under HTTP conditions |

**If the goal is to preserve the method, 307 expresses intent more clearly than 302.**

## 3. 308 Permanent Redirect: Preserves Method, Permanent Target

**308 Permanent Redirect** informs the client that the resource has been assigned a new permanent URI, while **prohibiting the user agent from changing the method** when following the redirect.

API migration example:

~~~http
PUT /api/v1/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "version-7"

{"status":"paid"}
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders/42
Content-Length: 0
~~~

If the client follows and the content is replayable, the new request remains **PUT**:

~~~http
PUT /api/v2/orders/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
If-Match: "version-7"

{"status":"paid"}
~~~

This is an **example of the intent to preserve the request**. In a real system, **If-Match** with an API v1 ETag/version might not even be valid in API v2. Redirects do not automatically translate ETags, schemas, authorization, or API version contracts.

### 3.1. When is 308 appropriate?

- Moving a **POST/PUT/PATCH/DELETE endpoint URI** permanently where the new target still understands the same request contract.
- Changing a canonical API path when **preserving the method** is mandatory.
- Changing hostname/path permanently for a resource where the request method must be retained.

### 3.2. Permanent does not mean "eternally immutable"

Administrators can still change routing after issuing 308. However, clients, browsers, proxies, and CDNs may cache or remember this redirect, making rollback complex. Plan migration and caching before announcing 308 for heavy traffic.

### 3.3. 308 and 301 are both permanent, yet differ on POST

| Behavior | **301 Moved Permanently** | **308 Permanent Redirect** |
|---|---|---|
| URI relationship | Permanent | Permanent |
| POST when followed | User agent may convert POST → GET | Preserves POST |
| PUT/PATCH/DELETE | Do not rely on 301 to guarantee request preservation across all clients | Preserves method when followed |
| Cache | Cacheable / heuristic freshness eligible per conditions | Cacheable / heuristic freshness eligible per conditions |
| Typical situation | Moving mostly-GET documentation URLs | Migrating endpoints with write operations |

**If moving a POST API where the new endpoint requires POST, using 301 can cause some clients to call GET and receive 405.** If clients must preserve POST, 308 states the intent more clearly.

## 4. The 301/302/303/307/308 Matrix

Choosing a status should consider **two axes**: whether the URI relationship is permanent or temporary, and whether the client must keep the method or switch to a result-reading request.

| Status | Primary meaning | Preserves method when followed? | Typical POST outcome |
|---|---|---|---|
| **301** | Permanent URI move | Method preservation not guaranteed for POST | May become GET |
| **302** | Temporary URI move | Method preservation not guaranteed for POST | May become GET |
| **303** | See another resource for indirect response | Not meant to preserve write request | Usually GET to result |
| **307** | Temporary URI move | **Yes** | POST stays POST |
| **308** | Permanent URI move | **Yes** | POST stays POST |

~~~text
                     Want client to resend the same method?
                                 |
                   +-------------+-------------+
                   |                           |
                  Yes                          No
                   |                           |
         Is new URI permanent?        Want to view another result?
            /         \                    /       \
          Yes         No                 Yes        No
           |           |                  |          |
          308         307                303     Consider 301/302
                                                 by URL persistence
~~~

**Do not pick 307/308 just because the numbers are higher or to get a "stronger redirect".** If after a successful POST you want the browser to GET the receipt page, **303** expresses that intent; 307/308 would preserve POST, potentially sending POST to a GET-only route.

### 4.1. 201 Created + Location is not a redirect

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123}
~~~

201 says a resource was created; Location can identify the primary newly created resource. It is **not an instruction to automatically send a new request**. Do not replace 201 with 308 just because you want Location.

### 4.2. 304 Not Modified does not go to a new URI

~~~http
HTTP/1.1 304 Not Modified
ETag: "v7"
~~~

304 serves **cache validation**; it does not belong to redirects to another target URI just because its first digit is 3.

## 5. Understanding "Preserving Method and Content" Accurately

The phrase **"preserving method and content"** is commonly used for 307/308, yet three independent aspects must be separated:

1. **Status constraint:** When automatically following 307/308, the user agent **MUST NOT** change the request method at will.
2. **Semantics of the new request:** If the goal is to transfer the same content-bearing operation to another URI, the client must build a new request with appropriate content to preserve operation semantics.
3. **Technical capability:** The client may **decline to follow the redirect** if the content cannot be replayed, the target is forbidden, or policy blocks redirection.

Therefore, the statement **"307 always resends the body 100% of the time" is false**. The accurate statement is: **307/308 forbid changing the method when following; for content-bearing requests, whether content is actually resent depends on request reproducibility and client policy.**

### 5.1. Method must not silently turn into GET

If the original request is:

~~~http
PATCH /profiles/42 HTTP/1.1
Host: api.example.com
Content-Type: application/merge-patch+json

{"displayName":"Lan"}
~~~

The server returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/profiles/42
~~~

A client following the redirect **must not turn it into GET /v2/profiles/42** just to avoid sending a body. If it cannot send the corresponding PATCH, the client should stop/fail per policy rather than corrupting business behavior.

### 5.2. Preserving content semantically does not mean keeping identical bytes on the wire

If the original request carried a JSON string, the new request must represent content matching the same operation. Yet certain wire-level elements can differ:

- HTTP/1.1 may use **Content-Length** or another framing mechanism per applicable rules.
- HTTP/2 and HTTP/3 transmit content via their own framing, without HTTP/1.1's request line or chunked transfer coding.
- Some headers are rebuilt by the client/proxy based on connection, URI, and HTTP version.
- **Host** or **:authority** changes when the target URI has a different origin.

Accordingly, **do not compare raw HTTP messages byte-for-byte** to judge whether the body was preserved. Compare **method, actual content, meaningful content coding/metadata, and business contract**.

### 5.3. Which headers relate to content?

| Header / field | Meaning | When following 307/308 |
|---|---|---|
| **Content-Type** | Media type of content | Must accurately describe the resent content |
| **Content-Encoding** | Content coding, if any | Must match the actual bytes/content coding |
| **Content-Length** | Content length if used | Must match the new request's length; may be recomputed by client |
| **Content-Digest** | Content digest per current spec if used | Must match the actual content sent |
| **If-Match** | Precondition based on resource validator | May require evaluating URI/ETag contract at target |
| **Authorization** | Request credentials | Do not copy to out-of-policy origins |
| **Cookie** | Cookies matching target | Recomputed per Domain/Path/Secure/SameSite |
| **Host / :authority** | Target authority | Must correspond to target URI |

**There is no rule to "copy all request headers"**. Preserving request method and content is distinct from carrying over credentials, hop-by-hop fields, or metadata tied to the previous origin.

### 5.4. Verifying the body with a digest

During testing, a digest such as SHA-256 can verify the body bytes the target endpoint actually received:

~~~text
Request A:
  PUT /old
  Body bytes SHA-256 = H

Response A:
  307 Location: /new

Request B:
  PUT /new
  Body bytes SHA-256 = H
~~~

If the method matches and the body byte digests match, the test provides strong evidence that the **same byte content** reached the target in that test run. However:

- The server may need to verify **media type**, content encoding, and other headers.
- Matching digests do not prove the request was processed **only once**.
- Avoid logging secret bodies just to compare; hashes can aid debugging while still obeying data policies.

### 5.5. Never drop the body just to "make following the redirect succeed"

A custom client written like:

~~~text
If 3xx:
    nextUri = resolve(Location)
    send(GET, nextUri)
~~~

is wrong for 307/308 when the original request is POST/PUT/PATCH. For content-bearing requests, it is also wrong to do:

~~~text
If 307:
    nextUri = resolve(Location)
    send(POST, nextUri, emptyBody)
~~~

when the API contract requires the original payload. If the body is no longer available, report/handle the error, supply a replayable source, or use another protocol instead of turning a payload operation into an empty one.

## 6. Body Replay: The Most Important Technical Limitation

An HTTP client can source a request body in several ways:

| Body source | Replayability | Notes |
|---|---|---|
| In-memory String / byte array | Usually reproducible | Mind sensitive data and size |
| Reopenable file | Replayable if file remains/unchanged and readable | Do not assume files are immutable |
| One-shot stream | Usually cannot be replayed automatically | Needs a supplier creating a fresh stream or another approach |
| Live device-generated data | May be non-reproducible | Should not auto-follow write redirects |
| Multipart body of files and fields | Depends on multipart encoder implementation | Boundaries and content length may change between runs |
| Async publisher / reactive stream | Depends on ability to re-subscribe with identical data | Must test specific client |

### 6.1. One-shot stream example

~~~text
Client starts sending POST /uploads
  - reads chunks sequentially from camera / pipe
  - stream does not support rewind

Server returns 307 Location: /uploads-new

Client:
  - no longer has already-read chunks
  - cannot recreate the same request body at the new target
  - may refuse to follow 307, returning response/error to application
~~~

**This can be the right behavior**: refusing to follow the redirect is better than sending a broken payload or silently converting POST to GET.

### 6.2. How does Expect: 100-continue help?

HTTP/1.1 has a mechanism:

~~~http
POST /uploads HTTP/1.1
Host: files.example.com
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 1000000
~~~

The client can wait for a response before sending the entire content. The server can return 307 early, helping the client **avoid sending a large body to the old URI** in some scenarios.

However:

- Not all proxies/servers/clients coordinate identically.
- Sometimes content has already been partially sent before 307 arrives.
- 100 Continue does not replace replay, redirect, or authentication policies.

**Expect: 100-continue can reduce wasted bandwidth; it does not guarantee eliminating duplicate body transmissions.**

### 6.3. What if the request was partially processed?

When an intermediary or server returns 307, the application needs to know whether side effects occurred at the old endpoint. Do not use 307 as an automatic promise that **the initial request definitely caused no effects**.

A good design returns redirects **before performing business actions**, yet clients still need strategies for network errors, timeouts, or unknown request states.

### 6.4. Replaying large files and transfer cost

~~~text
Client uploads 2 GB to /upload
  -> nearly done
  -> server 307 to /upload-node-2
  -> client must re-upload 2 GB
~~~

307 saves zero bandwidth in this flow. If redirecting to a different upload location is necessary, consider:

- Having the client obtain the **upload destination** or pre-signed URL before sending large data.
- Having the gateway route/forward internally instead of forcing the client to re-upload.
- Multi-part or resumable upload protocols.
- Returning redirects early before the request body when the stack supports it.
- Detecting and handling clients that do not support body replay.

### 6.5. Idempotency and replayability are two different concepts

**Replayable:** the client can recreate the method/content.

**Idempotent:** executing the same request multiple times has the same *intended effect* as executing it once, per operation semantics; it does not mean no logs are written, no network fees are incurred, or no side effects occur.

**Business exactly-once:** a transaction request yields a single real business outcome, typically requiring backend mechanisms.

307/308 **do not create idempotency automatically**. They only specify redirect and method semantics.

## 7. Payment POSTs, Retries, and the Risk of Duplicate Transactions

For a critical request:

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Content-Type: application/json
Idempotency-Key: payment-request-42

{"amount":100000,"currency":"VND"}
~~~

If the server returns 307 or 308, the client can send the corresponding POST to the new target. Yet to avoid **charging twice**, you must also answer:

1. Did the first endpoint truly not process the payment?
2. Does the new endpoint share the same data/idempotency store?
3. Does the client replay the exact same key and content validly?
4. When the prior request succeeded but the response was lost, does the server recognize the resend?
5. Is forwarding payment details to the new origin authorized?

### 7.1. Idempotency-Key is not automatically meaningful to every API

**Idempotency-Key** in the example is a mechanism requiring **an actual server contract and implementation**, not an effect provided automatically by 307/308. A backend that does not support the key may ignore it.

Across multiple servers or geographic regions, the system needs a key partitioning, synchronization, and scoping strategy. Do not assume two origins will recognize the same request automatically.

### 7.2. Redirect and retry are not the same

| Concept | Trigger | Next request |
|---|---|---|
| **HTTP redirect** | 3xx response + Location | New URI provided by Location, method per status |
| **Retry** | Timeout/connection error/app policy | Usually same URI, does not require Location |
| **Replay** | Need to resend content for redirect or retry | Content source must be reproducible |

A client can both handle redirects and retry when a network error occurs on a hop. Without traces and request IDs, it is very hard to tell **two POSTs due to a redirect** apart from **two POSTs due to a retry**.

### 7.3. PUT and DELETE are not completely "risk-free"

PUT and DELETE are designed to be idempotent in **intended effect** under HTTP Semantics. However:

- The target URI may have different version/ETag checks.
- The server may write audit logs or trigger other workflows.
- There may be implementation bugs or non-compliant contracts.
- Replaying still consumes data, connections, and resources.

Therefore, **preserving the method does not replace checking the right endpoint and processing permissions**.

## 8. Situations Where 303 Should Be Used Instead of 307/308

Suppose the server successfully processed a POST creating an order and wants the browser to display the receipt:

~~~text
POST /orders
  -> creates order #123
  -> 303 Location: /orders/123/receipt
GET /orders/123/receipt
  -> 200 OK
~~~

This is **Post/Redirect/Get (PRG)**. If you change 303 to 307 or 308:

~~~text
POST /orders
  -> 307 Location: /orders/123/receipt
POST /orders/123/receipt
  -> likely 405 Method Not Allowed
~~~

Because 307/308 preserve POST, they do not fit a receipt page that only supports GET.

**Selection rule:** If the client needs to **perform the same operation at another URI**, consider 307/308. If the operation was already processed and the client needs to **read the result**, consider 303.

## 9. Location: Determining the Exact Target URI

Status 307/308 decides **whether the method may change**. Yet the target URI comes from **Location**, and this field can contain an absolute or relative **URI reference**.

Suppose the client sends:

~~~text
PUT https://api.example.com/v1/orders/42?view=detail
~~~

The server returns **307** with one of the following Locations:

| Location | Target URI after resolution |
|---|---|
| **/v2/orders/42** | https://api.example.com/v2/orders/42 |
| **43** | https://api.example.com/v1/orders/43 |
| **../43** | https://api.example.com/v1/43 |
| **?view=summary** | https://api.example.com/v1/orders/42?view=summary |
| **//orders.example.net/v2/42** | https://orders.example.net/v2/42 |
| **https://other.example.net/order/42** | https://other.example.net/order/42 |
| **#section** | https://api.example.com/v1/orders/42?view=detail#section |

These outcomes are **URI resolution**, not a guarantee the client will follow Location. Specifically with **Location: #section**, any new HTTP request will not send the fragment in the target; do not issue a fragment-only 307/308 for a write operation, as it easily leads to self-referential redirects or unclear logic.

### 9.1. Base URI is the URL of the immediately preceding request

~~~text
Request A: PUT https://api.example.com/old/42
Response A: 308 Location: /v2/orders/

Request B: PUT https://api.example.com/v2/orders/
Response B: 307 Location: 43

Request C: PUT https://api.example.com/v2/orders/43
~~~

Location in response B is resolved against **Request B's URI**, not Request A. If custom code keeps using the initial URI across multiple hops, it can send requests to the wrong path.

### 9.2. Trailing slash changes relative path resolution

~~~text
Base:     https://example.com/api/orders
Location: next
Resolved: https://example.com/api/next

Base:     https://example.com/api/orders/
Location: next
Resolved: https://example.com/api/orders/next
~~~

If a client uses 307/308 to resend a **resource-creating POST**, computing the wrong path due to a trailing slash can send content to the wrong endpoint, even one with different side effects.

### 9.3. Query-only Location replaces the entire old query

~~~text
Base:     https://example.com/tasks?type=export&page=1
Location: ?page=2
Resolved: https://example.com/tasks?page=2
~~~

Resolution operates on the **query component**, without automatically merging parameters. **type=export** is not kept unless Location includes it. If the query contains authorization tokens or sensitive information, do not automatically copy it to a new URI just because the API wants to keep the method.

### 9.4. Fragment inheritance in HTTP 3xx

The navigation URL has a fragment:

~~~text
https://docs.example.com/old#install
~~~

Response:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /new
~~~

If Location has no fragment component, the user agent must handle it as if the target URI **inherited the fragment** of the reference used to construct the request target, if any:

~~~text
https://docs.example.com/new#install
~~~

If Location is **/new#overview**, the new fragment overrides the old one. If Location is **/new#**, an explicit empty fragment does not inherit the old fragment.

**Fragments are not sent in the HTTP request target**. Thus the server does not see **#install** from the HTTP request; this is user-agent behavior. With cross-origin redirects, fragment inheritance can also affect data readable by JavaScript on the target page.

### 9.5. Percent-encoding and dot segments

~~~text
Location: /files/a%2Fb
Location: /files/a/b
~~~

These two references can carry different path semantics because **%2F** is an escaped slash while **/** is a raw separator. Do not decode/re-encode URIs arbitrarily before checking permissions or routing.

~~~text
Base:      https://example.com/a/b/c
Location:  ../d
Resolved:  https://example.com/a/d
~~~

For dot segments like **..**, URI resolution must also merge paths and remove dot segments. **Do not use string concatenation** between the base URL and Location to build the new request.

### 9.6. Missing or malformed Location

If a 307/308 response has no usable Location, the client has no target URI to follow automatically. It can return the response to the application or raise an error. **Never guess the target URL**, and never turn a write request into GET just to cope with an invalid response.

## 10. Caching: Temporary 307 vs. Permanent 308

The **permanent/temporary** distinction has important consequences for HTTP caching, redirect retention, and rollout planning.

### 10.1. 308 is cacheable and eligible for heuristic freshness

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/orders/42
Cache-Control: public, max-age=3600
Content-Length: 0
~~~

**max-age=3600** specifies 3,600 seconds of freshness per caching rules when the response is eligible. Moreover, 308 belongs to the statuses to which HTTP caches may apply heuristic freshness under suitable conditions.

Consequently, a client/proxy can reuse a 308 redirect without hitting the origin every time. **Permanent does not mean cached forever**, yet a wrong 308 can linger in browsers/CDNs and be hard to roll back.

### 10.2. 307 is cacheable when appropriate freshness is set

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /api/orders-region-b
Cache-Control: private, max-age=60
Content-Length: 0
~~~

This is a temporary redirect, yet it has **60 seconds** of explicit freshness. It can be cached when HTTP caching conditions are met; **temporary does not mean uncacheable**.

If the target URI is chosen based on fast-changing node health:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /api/orders-node-b
Cache-Control: no-store
Content-Length: 0
~~~

**no-store** directs caches not to store the response, suitable when you do not want clients continuing to use stale routing.

### 10.3. Cache status must not alter method choice

If a client gets a 308 from cache when hitting an old URL, it must still follow redirect semantics and construct the new request with the right method. It must not switch a POST to GET merely because the response came from a cache.

However, caching by method/URI and storing responses for POST have specific rules. **Do not assume a GET cache entry can be arbitrarily used for a POST to the same path**, or that a CDN caches every POST redirect response by default.

### 10.4. Redirect response and final response are two distinct responses

~~~text
PUT /v1/orders/42
    |
    | 308 Location: /v2/orders/42
    | Cache metadata for 308 response (if permitted)
    v
PUT /v2/orders/42
    |
    | 204 No Content
    v
Completed at new endpoint
~~~

**308 and 204 are not a single cache object**; target URIs, methods, headers, and caching conditions differ. From a cached 308 response, you cannot conclude the final PUT succeeded or was cached.

### 10.5. Vary and Location depending on request headers

A server can choose where to process a request based on a request header as a product/version feature:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/region-a/orders
Vary: X-Api-Region
Cache-Control: private, max-age=30
~~~

When the response meets caching conditions, **Vary** can govern selecting cached responses for requests with different headers. Do not key a cache solely by path if Location varies by query, region, user, or headers.

### 10.6. 308 and rollback planning

Suppose this is published by mistake:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://wrong.example.net/orders
~~~

Even once the origin is fixed, some caches/clients may still remember the old redirect. For APIs with POST, the fallout is worse than for documentation GETs: clients can send payloads to an unwanted host.

Before rolling out 308, verify the target URI, cache headers, DNS/TLS, cross-origin policies, client support, and a rollback/new-endpoint-maintenance plan.

## 11. 307/308 Across HTTP/1.1, HTTP/2, and HTTP/3

Redirect semantics are part of **HTTP Semantics**, applying regardless of how HTTP messages are encoded on the wire.

### 11.1. HTTP/1.1 request

~~~http
POST /v1/uploads HTTP/1.1
Host: files.example.com
Content-Type: application/json

{"fileId":"f-42"}
~~~

HTTP/1.1 response:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/uploads
Content-Length: 0
~~~

### 11.2. HTTP/2 request

In HTTP/2, target and method are typically represented via pseudo-headers:

~~~http
:method: POST
:scheme: https
:authority: files.example.com
:path: /v2/uploads
content-type: application/json

{"fileId":"f-42"}
~~~

A client following 307/308 must preserve the method at the HTTP semantics level, though HTTP/2's transport framing **is not the same** as HTTP/1.1. HTTP/3 over QUIC uses the same status/method semantics.

### 11.3. The connection can change

If Location changes hostname/port or scheme, the client may need to:

1. Resolve the hostname via DNS.
2. Establish or reuse an eligible connection per origin/connection-pooling policy.
3. Perform a TLS handshake and verify the certificate if using HTTPS.
4. Negotiate a supported HTTP version/transport protocol.
5. Construct a new HTTP request with the matching method and content.

**307/308 do not require keeping the same TCP connection, HTTP version, chunk boundaries, or DATA frame layout.** What must be preserved is the request semantics when following the redirect.

## 12. Reverse Proxies and Gateways: Redirect vs. Internal Forwarding

A system placed behind a gateway might look like:

~~~text
Public URL:   https://api.example.com/v1/uploads
Upstream URL: http://upload-service:8080/uploads
~~~

If the backend returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: http://upload-service:8080/uploads-region-b
~~~

then an Internet client may be unable to resolve hostname **upload-service** and unable to reach port 8080. The server generated an **internal URI**, not a valid public URI for the client.

### 12.1. Location must be constructed per public contract

If the gateway exposes the resource under the **/v1** prefix, an appropriate Location could be:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v1/uploads-region-b
~~~

The client resolves:

~~~text
https://api.example.com/v1/uploads-region-b
~~~

Conversely, if the backend returns **Location: /uploads-region-b**, the client will resolve to **https://api.example.com/uploads-region-b**. That URI can hit the wrong route due to missing **/v1**, even though the 307 status and the next request's method are both right.

### 12.2. Forwarded metadata must be trusted conditionally

A proxy can send:

~~~http
Forwarded: proto=https;host=api.example.com
X-Forwarded-Proto: https
X-Forwarded-Host: api.example.com
X-Forwarded-Prefix: /v1
~~~

These values can help the backend construct absolute URLs/public prefixes, yet must only be trusted when a **trusted proxy controls, filters, or overwrites headers from clients**.

If a user supplies **X-Forwarded-Host: attacker.example**, the application must not use it as the basis for sensitive Locations. That is a **host header injection / open redirect** risk.

### 12.3. HTTPS loop when a proxy terminates TLS

~~~text
Browser HTTPS /upload
  -> Gateway terminates TLS
  -> Backend receives HTTP /upload
  -> Backend sees "http", returns 308 Location HTTPS /upload
  -> Browser calls HTTPS /upload again
  -> Gateway forwards HTTP /upload again
  -> ...
~~~

The loop happens because the backend **misidentifies the public scheme**, not because HTTP 308 has an issue. Changing 308 to 307 does not fix the cause; it may only change caching behavior.

### 12.4. Proxy routing can be more efficient than client redirects

Suppose the gateway already received an 800 MB request body. Returning 307 can force the client to re-upload it to another origin. In some systems, it is better to:

- Pick the upstream **before** the proxy reads/pushes the full body.
- Forward the request internally without forcing the client to make a second HTTP request.
- Return an upload session URI / pre-signed URL **before starting a large upload**.
- Use resumable uploads if switching servers mid-transfer is needed.

**Client redirects do not replace reverse proxy routing**. They differ in data flow, latency, and where security policies are enforced.

### 12.5. Watch out for canonical slashes on POST

Suppose middleware returns:

~~~text
POST /orders  -> 308 Location: /orders/
~~~

This preserves POST better than 301 if canonicalizing URLs with a trailing slash. Yet the client still has to follow 308 and replay the body; therefore, an API contract accepting both URIs or giving clients the exact URI avoids extra network round trips.

## 13. Security: Preserving Content Does Not Mean Permission to Send Content Anywhere

A 307/308 can move a request to a **new host, scheme, or port**. For POST/PUT/PATCH carrying bodies, the risk of **data leakage** is usually higher than for a simple GET.

### 13.1. Same origin vs. cross-origin

The origin of an HTTP(S) URI is based on the tuple **(scheme, hostname, effective port)**:

| Base | Location after resolution | Same origin? |
|---|---|---|
| https://api.example.com/old | https://api.example.com/new | Yes |
| https://api.example.com/old | https://api.example.com:443/new | Yes |
| https://api.example.com/old | https://api.example.com:8443/new | No |
| https://api.example.com/old | https://auth.example.com/new | No |
| https://api.example.com/old | http://api.example.com/new | No |

If a POST carrying personal JSON receives:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example.net/ingest
~~~

the client should not automatically resend content to the new origin unless application policy permits it. **Preserving the method is a semantic requirement when following, not a license to bypass security policies to send data**.

### 13.2. Authorization and API keys

Initial request:

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <token>
Content-Type: application/json

{"item":"BOOK-42"}
~~~

If a 307 Location points to an external hostname, do not arbitrarily copy:

~~~http
Authorization: Bearer <token>
~~~

to the new host. Many HTTP clients drop or adjust credentials on cross-origin redirects, yet **exact behavior must be verified against the library and configuration in use**.

### 13.3. Cookies and SameSite

Browsers evaluate cookies for the new request per target URL, Domain, Path, Secure, SameSite, and related policies. A host-only cookie of **api.example.com** is not automatically sent to **other.example.net**.

If Location switches from HTTPS to HTTP, **Secure** cookies are not sent over an insecure connection per cookie policy. A redirect can lead to **401 Unauthorized** or another login flow, not because 307 "lost the body".

### 13.4. HTTPS → HTTP is a downgrade

~~~http
HTTP/1.1 308 Permanent Redirect
Location: http://api.example.com/v2/orders
~~~

If the client follows, the new hop uses HTTP without TLS protection in the way HTTPS provides. Browsers/Java clients may reject or upgrade it per HSTS/policy.

Do not use 307/308 to route sensitive payloads onto HTTP. A secure HTTP client needs an explicit policy on schemes and downgrades.

### 13.5. CORS and Fetch in browsers

In browsers, JavaScript **fetch()** must also obey **Fetch redirect mode** and CORS. A POST/PATCH can trigger a preflight; if encountering 307/308 to another origin, the browser may:

- Refuse to follow the redirect due to policy.
- Not send a new request if a streaming request body cannot be replayed.
- Block JavaScript from reading the final response due to CORS.

The server returning a valid 307 **does not force browsers to bypass CORS or preflight**.

### 13.6. Open redirect and leading //

A server allows users to pass a **next** value into Location:

~~~text
POST /submit?next=//untrusted.example.net/ingest
~~~

Then the server returns:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: //untrusted.example.net/ingest
~~~

With an HTTPS base, the target URI is **https://untrusted.example.net/ingest**. If the client follows and replays the POST body, data can reach an untrusted host.

To prevent open redirects:

1. Parse/resolve Location or the **next** input into a full URI.
2. Check scheme, hostname, effective port, and path against an allowlist.
3. Prefer validated internal paths; do not check only **startsWith("/")** because **//** changes authority.
4. Do not trust userinfo in URIs: **https://trusted.example@other.example/** has actual host **other.example**.
5. Never redirect requests with sensitive content to an out-of-contract origin.

### 13.7. SSRF via redirect chains

A backend fetches a user-supplied URL:

~~~text
POST https://public.example.net/submit
  -> 307 Location: http://internal-service.local/admin
  -> (client may resend POST with body to internal network)
~~~

If the backend only checks the first URL and then auto-follows all redirects, an attacker can exploit **Server-Side Request Forgery**. You must check **every post-redirect URL and actual connection address**, scheme, host, port, DNS, and IP ranges per policy; cap redirect hops and timeouts.

With 307/308, SSRF can also result in **resending bodies**, not just reading an internal URL. Consider both allowed methods and content access permissions.

### 13.8. CSRF is not solved by redirects

If a browser is tricked into sending a POST to an endpoint using session cookies, returning 307 does not make the initial POST safe. CSRF protection must be enforced at the write endpoint, potentially including CSRF tokens, cookie policies, and proper permission checks.

### 13.9. Fragment inheritance and tokens

With 3xx redirects, a fragment can be inherited when Location lacks a fragment component, even across origins. Fragments are not automatically sent in the HTTP request target, yet JavaScript on the target page can read them.

**Never put secrets in fragments** assuming redirects cannot carry that fragment to another page.

## 14. Error Responses and When Not to Redirect

An unsuccessful request **does not automatically mean 307/308 should be returned**.

| Situation | Status to consider per contract |
|---|---|
| Upload succeeded at current URI | **200**, **201**, or **204** as appropriate |
| Validation failed | **400** or **422** per contract |
| Resource does not exist | **404** |
| Method not supported | **405 Method Not Allowed**, usually with Allow |
| Unauthorized / forbidden | **401/403** per specific meaning |
| Service temporarily unavailable | **503** + Retry-After if appropriate |
| URI moved temporarily, keep method | **307** |
| URI moved permanently, keep method | **308** |
| POST succeeded and want receipt GET | **303** |

### 14.1. 503 is not synonymous with 307

If the server has no alternate endpoint to handle the same request:

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
~~~

may express maintenance status better than a 307 pointing to a route that cannot process it. Clients need to know whether to retry after a delay or move the request to a new URI.

### 14.2. 405 after redirect can be a contract mismatch

~~~text
POST /old
  -> 308 Location: /new
POST /new
  -> 405 Allow: GET
~~~

It is not that 308 changed the method wrongly; **/new itself only supports GET**. If the business intent is reading a result, consider 303; if the intent is moving POST, the new endpoint must be built to accept POST.

### 14.3. 401/403 at the new target

When redirecting across origins, credentials may be invalid or omitted. A **401/403** after 307/308 can be a consequence of new authentication/authorization, not a URI resolution or body replay bug.

## 15. Spring MVC: Building a Server to Inspect Method and Body After Redirect

An effective way to learn is building a first endpoint returning **307 or 308**, and having the target endpoint echo **the method, byte count, and SHA-256 of the body** it received.

The example below uses **Java 17+**, **Spring Boot 3/Spring MVC**, and a web application with appropriate dependencies.

### 15.1. Illustrative controller

~~~java
import java.net.URI;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;
import java.util.Map;

import jakarta.servlet.http.HttpServletRequest;

import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestMethod;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class PreserveMethodRedirectController {

    @RequestMapping(
        path = "/demo/start-307",
        method = {
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH
        }
    )
    public ResponseEntity<Void> temporary() {
        return ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/demo/target"))
            .build();
    }

    @RequestMapping(
        path = "/demo/start-308",
        method = {
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH
        }
    )
    public ResponseEntity<Void> permanent() {
        return ResponseEntity
            .status(HttpStatus.PERMANENT_REDIRECT)
            .location(URI.create("/demo/target"))
            .build();
    }

    @RequestMapping(
        path = "/demo/target",
        method = {
            RequestMethod.POST,
            RequestMethod.PUT,
            RequestMethod.PATCH
        },
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public Map<String, Object> target(
        HttpServletRequest request,
        @RequestBody(required = false) byte[] body
    ) throws NoSuchAlgorithmException {
        byte[] bytes = (body == null) ? new byte[0] : body;
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(bytes);

        return Map.of(
            "methodReceived", request.getMethod(),
            "bytesReceived", bytes.length,
            "sha256", HexFormat.of().formatHex(digest)
        );
    }
}
~~~

This is a **demo reading content and returning a digest**, not a real upload/ordering API. It has no database, authorization, CSRF configuration, upload limits, or transaction handling. In production, do not use a handler accepting an unbounded byte array like this for large files; enforce size limits and use proper streaming/storage.

The **@RequestMapping** annotation on each endpoint explicitly declares the methods allowed for testing. As a result, learners can separately test POST, PUT, and PATCH across redirects instead of only testing GET.

### 15.2. Using curl to send POST through 307

When the Spring demo is running at localhost:8080:

~~~bash
curl -L -v \
  -H 'Content-Type: text/plain' \
  --data-binary 'hello' \
  'http://localhost:8080/demo/start-307'
~~~

Expected trace:

~~~text
> POST /demo/start-307 HTTP/1.1
> Content-Type: text/plain
>
> hello

< HTTP/1.1 307 Temporary Redirect
< Location: /demo/target

> POST /demo/target HTTP/1.1
> Content-Type: text/plain
>
> hello

< HTTP/1.1 200 OK
< Content-Type: application/json
~~~

The target JSON response will report **methodReceived = POST**, **bytesReceived = 5**, and the digest of **hello**. This is an **illustrative expectation**, not the result of an executed command.

### 15.3. Change 307 to 308

~~~bash
curl -L -v \
  -H 'Content-Type: text/plain' \
  --data-binary 'hello' \
  'http://localhost:8080/demo/start-308'
~~~

If curl is allowed to follow the redirect and the body is replayable, the target endpoint also receives **POST** with content **hello**. The key difference between the two tests lies not in method/body, but in **temporary 307** vs. **permanent 308**.

### 15.4. Testing PUT through a redirect

~~~bash
curl -L -v \
  -T sample.txt \
  'http://localhost:8080/demo/start-307'
~~~

**-T** causes curl to upload using the appropriate method (normally PUT for HTTP). To test, create a **sample.txt** file in your environment.

When following 307, the target endpoint should receive **PUT**, and the content depends on the file's contents. A digest cannot be pre-written without knowing the actual file.

### 15.5. Testing PATCH

~~~bash
curl -L -v \
  -X PATCH \
  -H 'Content-Type: application/merge-patch+json' \
  --data-binary '{"displayName":"Lan"}' \
  'http://localhost:8080/demo/start-308'
~~~

Because PATCH requires setting a custom method in common curl syntax, this example intentionally uses **-X PATCH**. When debugging, inspect the **actual request line** and body at each hop; do not infer behavior solely from command flags.

### 15.6. If the client stops at the 307/308 response

Not every client follows. If you omit **-L**:

~~~bash
curl -i \
  --data-binary 'hello' \
  'http://localhost:8080/demo/start-307'
~~~

you will see the **307 response with Location** instead of receiving JSON from the target endpoint, assuming the demo server is running and returning the described response. This is not a server bug: the client was not told to follow.

### 15.7. Preserving body does not mean preserving Authorization

If you change the target URI to another hostname, the test server there might receive **method/body** without receiving **Authorization** from the old origin. That can be sensible security behavior. Do not manually attach credentials to every redirect just to "make the test pass".

## 16. Java HttpClient: Following Redirects and Content Replayability

Java **java.net.http.HttpClient** provides redirect policies and BodyPublishers. Distinguish:

- **Redirect.NEVER/NORMAL/ALWAYS:** whether the client follows redirects automatically within policy.
- **BodyPublisher:** how content is supplied to the request and whether content can be recreated when needed.
- **response.uri()/previousResponse():** information for observing the request-response chain.

### 16.1. Disable automatic following to read the original status

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class InspectRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/start-307")
            )
            .header("Content-Type", "text/plain")
            .POST(HttpRequest.BodyPublishers.ofString("hello"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = response.uri().resolve(location);
                System.out.println("Location: " + location);
                System.out.println("URI next: " + next);
            });
    }
}
~~~

If the demo server returns 307, the Java client with **Redirect.NEVER** stops at that response. **URI.resolve() only computes the target URI**, without sending a new POST or deciding whether resending the body is permitted.

### 16.2. Enable automatic following

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class FollowRedirect {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/start-308")
            )
            .timeout(Duration.ofSeconds(15))
            .header("Content-Type", "text/plain")
            .POST(HttpRequest.BodyPublishers.ofString("hello"))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());
        System.out.println("Final body: " + response.body());
        response.previousResponse().ifPresent(previous ->
            System.out.println(
                "Previous status: " + previous.statusCode()
            )
        );
    }
}
~~~

This code makes a network request to **localhost:8080**, requiring the demo server to be running to test. **BodyPublishers.ofString("hello")** supplies content from an easily reproducible string in the example, yet you must still verify auto-follow behavior with your exact Java version/client.

| Redirect policy | Meaning |
|---|---|
| **NEVER** | Do not follow redirects automatically |
| **NORMAL** | Follow redirects per Java policy; do not follow HTTPS → HTTP |
| **ALWAYS** | Allows a broader policy, yet still has library/protocol constraints |

**ALWAYS does not mean** skipping TLS checks, dropping redirect limits, or automatically resending every one-shot stream.

### 16.3. BodyPublisher reading from a non-reproducible source

~~~java
import java.io.InputStream;
import java.net.http.HttpRequest;

// Conceptual illustration: a stream returned only once.
InputStream oneShot = obtainOneShotStream();
HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofInputStream(() -> oneShot);
~~~

The snippet above **is not a standalone runnable program** because **obtainOneShotStream()** is a placeholder. It illustrates a dangerous pattern: the supplier always returns **the exact same stream**, which may already be exhausted when a redirect happens.

A well-designed supplier for replayable content must **create a fresh reading source on each invocation when needed**, such as reopening a stable file. However, reopening a file still requires the file to exist and **its content not to change** while sending.

### 16.4. BodyPublishers.ofFile()

Java provides an API to send content from a file:

~~~java
import java.net.http.HttpRequest;
import java.nio.file.Path;

HttpRequest.BodyPublisher publisher =
    HttpRequest.BodyPublishers.ofFile(
        Path.of("sample.txt")
    );
~~~

Actual replayability depends on the HTTP client, access permissions, and data source. Never promise that every file-backed upload will succeed across arbitrary redirect chains.

### 16.5. Verify the actual request on the target server

Do not rely only on:

~~~text
Final status: 200
Final URI: /demo/target
~~~

to claim POST and body were preserved. Check the JSON from the target endpoint:

~~~json
{
  "methodReceived": "POST",
  "bytesReceived": 5,
  "sha256": "..."
}
~~~

With the same input body, you can compute SHA-256 on the client and compare it against the returned value. The **...** in the example is a placeholder, not an actual digest.

### 16.6. When redirects must be handled manually

A manual client needs to:

1. Verify the actual status is **307/308** and Location is valid.
2. Resolve Location against the **request URI of the current hop**.
3. Check whether the new origin/scheme/port is permitted.
4. Follow only if it can preserve the **method** and recreate appropriate content.
5. Do not copy all Authorization/Cookie/hop-by-hop headers.
6. Cap hops/timeouts and detect loops.
7. Check SSRF at every hop if the URL is controlled by users or external sources.
8. Inspect the new response; do not assume success just because the client followed 308.

## 17. Browser fetch() and 307/308

For JavaScript in browsers, redirects are handled by the **Fetch Standard**. A browser must not change the method when following 307/308 per redirect semantics, yet **whether the request is actually resent** also depends on redirect mode, CORS, body, and browser policies.

### 17.1. Regular fetch with a string body

~~~javascript
const response = await fetch("/demo/start-307", {
  method: "POST",
  headers: { "Content-Type": "text/plain" },
  body: "hello",
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
~~~

In a same-origin demo app, if the server returns 307 Location **/demo/target**, the body can be replayed and the browser follows the redirect, so the target endpoint receives **POST** with the expected content.

**fetch() does not automatically change the page or update the address bar**. It makes a network request and returns the response to JavaScript, unlike a form navigation or link click that changes the document.

### 17.2. A streaming request body can prevent following the redirect

Browser Fetch has strict rules for streaming request bodies. In cases where a stream-backed request body **cannot be replayed**, Fetch refuses to redirect instead of silently creating a new bodyless POST.

Do not conclude from a small string body succeeding across 307 that **every streaming upload in a browser can follow too**.

### 17.3. redirect: "manual"

~~~javascript
const response = await fetch("/demo/start-308", {
  method: "POST",
  body: "hello",
  redirect: "manual"
});
~~~

In browsers, a manual redirect can appear to JavaScript as **opaqueredirect**; code cannot assume it can read **Location** from `response.headers` like a Java backend client using Redirect.NEVER.

### 17.4. redirect: "error"

~~~javascript
await fetch("/demo/start-307", {
  method: "POST",
  body: "hello",
  redirect: "error"
});
~~~

In this mode, the browser does not automatically send the request to Location; on encountering a redirect, the request can fail per Fetch rules. This can be a suitable choice when the app refuses target URI changes.

### 17.5. CORS and preflight

A cross-origin JSON POST can trigger an **OPTIONS preflight** request. If the server then returns 307 to another origin, distinguish:

~~~text
OPTIONS /api/upload  (preflight if needed)
POST    /api/upload  (application request)
307    Location: https://other.example.net/api/upload
POST    /api/upload  (if browser allows following)
~~~

**OPTIONS is not a method mutated from POST by 307**; it is a CORS exchange. The browser may decline to follow the redirect if CORS/Fetch policy or body streaming does not permit it.

### 17.6. Do not check safety only after fetch already redirected

~~~javascript
if (response.redirected) {
  console.log("Request went through a redirect");
}
~~~

The **response.redirected** property is known **after** Fetch has processed the redirect. Do not rely on it as the sole safeguard to block POST data from going to an out-of-policy origin, because the new request may already have been sent. Control destinations and redirect mode upfront.

## 18. Diagnostic Table and Testing Strategy

A redirect can have the right status yet the wrong URI, body, policy, auth, or connection.

### 18.1. Common symptoms

| Symptom | Cause worth checking | Mitigation |
|---|---|---|
| POST turned into GET at target | Server used 301/302/303 or client had custom logic | Choose **307/308** if POST must be kept |
| 307 returned to app instead of auto-followed | Client has auto-follow disabled | Check redirect policy; do not assume always-follow |
| Upload stops at 307 | Non-replayable stream | Use replayable body source or different upload design |
| Target receives POST with empty body | Faulty custom redirect follow or exhausted publisher | Verify body bytes, fix redirect client |
| Target receives PUT yet returns 405 | New endpoint does not support PUT | Fix contract/route, do not convert PUT to GET |
| 308 remembered too long | Caches/clients stored permanent redirect | Inspect Cache-Control, CDN, browser cache, rollback |
| Temporary 307 still cached | Response has explicit freshness or cache config | Inspect cache policy and HTTP conditions |
| Location points to internal hostname | Backend generated URI from upstream host | Use public base URL or trusted proxy metadata |
| Missing **/v1/** prefix | Reverse proxy stripped path | Construct Location per public path |
| Redirect loop | Slash policy, HTTPS/proxy scheme, conflicting routes | Record every hop and fix conflicting rules |
| Token sent to unknown origin | Blindly copied Authorization/headers | Enforce credential policy per origin |
| CORS error after redirect | New origin blocked by Fetch/CORS | Check preflight, CORS response headers, policy |
| HTTPS → HTTP blocked | Client blocks downgrades | Fix Location to use proper HTTPS |
| Double charge | POST replay/retry lacks idempotency | Design idempotency and duplicate-prevention logic |
| Request costs double bandwidth | 307 sent too late after large upload | Redirect early or route internally at proxy |
| 404 after redirect | Wrong URI resolution or resource doesn't exist | Check resolved target URI |
| 201 with Location followed like redirect | Client treats every Location as 3xx | Check status before following |
| GET differs only in fragment | Fragments do not enter request target | Check client-side fragment inheritance |

### 18.2. Collecting a hop-by-hop trace

A concise trace:

~~~text
requestId       = f42...
hop             = 1
method          = POST
requestUri      = https://api.example.com/v1/uploads
bodyBytes       = 1024
bodySha256      = ...
status          = 307
locationRaw     = /v2/uploads
resolvedUri     = https://api.example.com/v2/uploads

hop             = 2
method          = POST
requestUri      = https://api.example.com/v2/uploads
bodyBytes       = 1024
bodySha256      = ...
status          = 201
~~~

If the body digest and byte count match along with the method, the trace suggests the payload was replayed properly in the test. Still, verify **content type, auth, outcome, and idempotency**.

**Never log raw Authorization, Cookie, passwords, tokens, personal data, or entire uploaded files**. Digest/log metadata must also align with system security policies.

### 18.3. A minimal test matrix

| Test | Input | What to verify |
|---|---|---|
| POST + 307 | Small string body | Target receives **POST** and right body |
| POST + 308 | Small string body | Target receives **POST** and right body |
| PUT + 307 | Re-readable file | Target receives PUT and matching content |
| PATCH + 308 | JSON merge patch | Target receives PATCH, matching content type |
| POST + 302 | String body | Observe whether client switches to GET for comparison |
| POST + 303 | Form body | Target receives retrieval request, does not replay POST |
| POST + 307 | One-shot stream | Observe client refusing/failing or specific behavior |
| POST + 307 | Cross-origin | Are credentials/body allowed to be sent? |
| POST + 308 | New host | DNS/TLS/auth and cache behavior |
| PUT + redirect loop | Two Locations bouncing back and forth | Client limits redirects |
| POST + wrong Location | Relative path/query | Is resolved URI accurate? |
| Large upload | Early/late 307 | Bandwidth, timeouts, and replayability |

### 18.4. Decision flow for whether to follow a redirect

~~~text
Does response have status 307 or 308?
                |
                v
Is Location valid and resolvable?
         /              \
       No               Yes
        |                |
   Do not follow         v
                 Are scheme/host/port allowed?
                       /            \
                     No             Yes
                      |              |
                Do not follow        v
                              Can method be preserved?
                                 /           \
                               No            Yes
                                |             |
                          Do not follow       v
                                      Is body replayable?
                                         /       \
                                       No        Yes
                                        |         |
                                  Do not follow   v
                                          Send new request
                                          with proper headers
                                               |
                                               v
                                          Read new response
~~~

This is a checklist for an HTTP client with clear policies, not a mandatory algorithm to reimplement from scratch in every app.

### 18.5. Do not draw conclusions from the final response alone

For example, the client receives:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
~~~

After a redirect chain, a final **200** status alone does not prove that:

- POST was preserved;
- the file upload had all bytes intact;
- the body was not sent to an external host;
- the request created only one transaction;
- the initial 308 response was not cached.

Verify **method and content at the target**, every hop's status/Location, auth, TLS, and business outcome.

## 19. Practice Exercises with Answers

The exercises below are based on HTTP 307/308 semantics and client-server tests you can run. When a prompt says **"if the client follows"**, assume the redirect is permitted by policy and the body is replayable, unless the exercise asks you to examine that limitation.

### Exercise 1 — Recognizing 307

A PUT must temporarily move from **/uploads/42** to **/storage/42** and keep PUT. Which status is better: 302 or 307?

**Answer:** **307 Temporary Redirect**. It signals a temporary target and forbids automatically changing the request method when the client follows.

### Exercise 2 — Recognizing 308

API POST **/v1/orders** is permanently replaced by **/v2/orders**, and the new endpoint only accepts POST. Which status is clearer: 301 or 308?

**Answer:** **308 Permanent Redirect**. It both expresses that the new URI is permanent and requires keeping POST when following; 301 allows some user agents to convert POST to GET.

### Exercise 3 — POST with body across 307

POST sends JSON **{"sku":"A"}**, receiving 307 Location to **/new**. The client can follow and the body is replayable. What must the next request's method be?

**Answer:** **POST**, not GET. To execute the same operation, the client must send the matching content per contract; it must not drop the JSON just to "succeed in following the redirect".

### Exercise 4 — PATCH across 308

PATCH with **Content-Type: application/merge-patch+json** receives 308. Can it be turned into GET because the target URI is read-only?

**Answer:** **No.** 308 preserves PATCH when followed. If the target resource only supports GET, the server chose the wrong redirect code or the wrong target URI.

### Exercise 5 — Does 307 force the client to follow?

A Java client using Redirect.NEVER receives 307 Location. Does it violate HTTP by not sending a new request?

**Answer:** **No.** 307 stipulates not changing the method when **automatically following**, without forcing every user agent to follow redirects.

### Exercise 6 — One-shot stream

POST transmits data from a one-shot stream and receives 307. Is the client guaranteed to replay the body?

**Answer:** **No.** If the stream is not replayable, the client may stop or error out. 307 does not regenerate the body automatically.

### Exercise 7 — Safety of replay

A payment-creating POST receives 308. The client has a replayable body, so is it guaranteed not to charge twice?

**Answer:** **No.** Replayability is only a technical capability. Transactions/idempotency and knowing the prior request's outcome are required; 308 does not guarantee exactly-once.

### Exercise 8 — Distinguishing redirect and retry

A client sends a second POST due to a timeout without **receiving 3xx Location**. Is this a redirect or a retry?

**Answer:** **Retry**, not a redirect. Redirects are triggered by a 3xx response and Location; retries are decided by the client on errors or retry conditions.

### Exercise 9 — 307 or 303 after creating an order?

The server created order #123 and wants the client to GET the receipt page. Choose 307 or 303?

**Answer:** **303 See Other**; it points to the resource to read the result. 307 would keep POST, possibly POSTing to a GET-only receipt page.

### Exercise 10 — 201 with Location

A resource-creating API returns 201 Created with Location **/orders/123**. Should the client automatically treat it as a 308 redirect?

**Answer:** **No.** 201 indicates resource creation, not a redirect. The client can read the 201 response or explicitly GET per contract.

### Exercise 11 — Leading slash in Location

Base **https://api.example.com/v1/orders/42**, Location **/v2/orders/42**. Target URL?

**Answer:** **https://api.example.com/v2/orders/42**. A path-absolute reference replaces the path from the authority root.

### Exercise 12 — Relative Location

Base **https://api.example.com/v1/orders/42**, Location **43**. Target URL?

**Answer:** **https://api.example.com/v1/orders/43**, because the relative path replaces the base's final segment.

### Exercise 13 — Dot segments

Base **https://api.example.com/v1/orders/42**, Location **../43**. Target URL?

**Answer:** **https://api.example.com/v1/43**. Merge and remove **..** stepping up from the **/v1/orders/** directory.

### Exercise 14 — Trailing slash

What two URLs do Location **next** with base **https://example.com/api/orders** and **https://example.com/api/orders/** produce?

**Answer:** **https://example.com/api/next** and **https://example.com/api/orders/next**, respectively. The trailing slash changes the base directory.

### Exercise 15 — Query-only

Base **https://example.com/tasks?type=export&page=1**, Location **?page=2**. Does the target keep **type=export**?

**Answer:** **No.** The target URL is **https://example.com/tasks?page=2**. The new query replaces the entire old query under URI resolution.

### Exercise 16 — Network-path reference

HTTPS base; the server returns **Location: //upload.example.net/ingest**. Is it a same-hostname URI?

**Answer:** **No.** The target URI is **https://upload.example.net/ingest**, with a new hostname. You must check origin/credential policies before resending a POST body.

### Exercise 17 — Fragment inheritance

The user agent is navigating **https://docs.example.com/old#guide**, and the server returns 308 Location **/new**. Which fragment is used after the redirect?

**Answer:** **#guide** is inherited because Location lacks a fragment component, per HTTP 3xx rules. The HTTP request target does not contain fragments.

### Exercise 18 — Explicit empty fragment

If Location is **/new#** instead of **/new**, is fragment **#guide** inherited?

**Answer:** **No.** Location has an explicit empty fragment, differing from the missing-fragment case.

### Exercise 19 — Encoded slash

Is Location **/files/a%2Fb** guaranteed equivalent to **/files/a/b**?

**Answer:** **No.** Escaped slashes and raw separators can be handled differently by routers/proxies; do not decode the full URI and assume equivalence.

### Exercise 20 — Caching 308

The server previously returned 308 with an old Location. The server was fixed, yet the browser still goes to the earlier target URI. What needs checking?

**Answer:** Check whether the permanent redirect was cached or remembered in the browser/CDN/proxy, freshness directives, and which URI the client actually requests. 308 can be cached without hitting the origin every time.

### Exercise 21 — Caching 307

A 307 has **Cache-Control: private, max-age=60**. Can we say "temporary is never cached"?

**Answer:** **No.** A 307 response can be cached when appropriate freshness is present and HTTP caching conditions are satisfied.

### Exercise 22 — HTTP/2 and method

A client follows 307 from HTTP/1.1 to an origin supporting HTTP/2. Does switching protocols automatically turn POST into GET?

**Answer:** **No.** The HTTP semantics of 307/308 do not depend on framing. In HTTP/2, the new request's method must remain POST on a valid 307 follow.

### Exercise 23 — Host header after redirect

POST to **api.example.com**, 307 Location to **other.example.net**. Should **Host: api.example.com** be kept for the new request?

**Answer:** **No.** The request target/authority must reflect the target origin. Do not copy the old Host into the new request.

### Exercise 24 — Authorization header

The first request has a Bearer token for **api.example.com**, and 307 redirects to an external hostname. Should the token be copied unconditionally?

**Answer:** **No.** Credential policies must be applied per origin. Copying tokens to untrusted hosts can leak access rights.

### Exercise 25 — HTTPS downgrade

A 308 from HTTPS points to HTTP. Can the target automatically be deemed safe because the status is permanent?

**Answer:** **No.** This is a scheme downgrade risking data exposure; the client should enforce rejection or appropriate security handling.

### Exercise 26 — SSRF and 307

A backend auto-follows 307 from a public URL to an internal URL. Why is checking only the initial URL insufficient?

**Answer:** Location can redirect the request (including method and body) to a disallowed internal machine. Every URL/hop and actual connection address must be checked under anti-SSRF policies.

### Exercise 27 — Public URL behind reverse proxy

Client POSTs **https://api.example.com/v1/uploads**, upstream handles at **http://upload-service:8080/uploads**, and returns Location **/uploads-b**. What does the client resolve to?

**Answer:** **https://api.example.com/uploads-b**. This URI may lack the public **/v1** prefix; the client does not use the internal upstream URL as base.

### Exercise 28 — Expect: 100-continue

Why can using **Expect: 100-continue** be helpful with redirected uploads?

**Answer:** The server can return a redirect before the client sends all request content, reducing wasted transmission in some cases. Still, it does not guarantee no bytes were sent or that all clients/proxies behave identically.

### Exercise 29 — Digest and byte count

The target endpoint returns **methodReceived=POST**, **bytesReceived=5**, and a SHA-256 matching the string **hello**. What does this prove and what does it not prove?

**Answer:** It provides evidence that in this test the target received POST and matching body bytes. It does not prove the request was processed only once, that credentials are secure, or that all clients follow identically.

### Exercise 30 — Choosing 307/308/303

Pick the appropriate status:

~~~text
A. Temporarily send a POST upload to another URI; must preserve POST.
B. Move a PUT endpoint permanently; must preserve PUT.
C. Order creation POST finished; need to GET receipt page.
D. Move a mostly-GET documentation URL permanently, with no special POST requirement.
~~~

**Answer:** A → **307**; B → **308**; C → **303**; D → **301** usually works (308 can also be used). In A/B, also design body replay, target endpoint, and security boundaries—not just the status.

## 20. Summary

~~~text
             Original HTTP request
      method + URI + headers + body
                     |
                     v
        307 or 308 Response
              Location: ...
                     |
                     v
      307 = temporary; 308 = permanent
      Both: must not change method
                     |
                     v
       Resolve Location against the
       request URI at the current hop
                     |
                     v
       Check policy, origin, TLS,
       credentials, redirect limit
                     |
                     v
            Body replayable?
              /         \
            No          Yes
             |           |
       Stop / error      v
                    Send new request
                    PRESERVE METHOD
                    MATCHING CONTENT
                         |
                         v
                   New response
                 (2xx/3xx/4xx/5xx)
~~~

**Six principles to remember:**

1. **307 Temporary Redirect:** temporary location, **must not change method** if the client follows.
2. **308 Permanent Redirect:** permanent location, **must not change method** if the client follows; account for caching and migration planning.
3. **Preserving method does not guarantee body replayability.** If a one-shot stream was consumed, the client may decline to follow. Framing/connections may differ, yet request semantics must hold.
4. **Replayable does not mean idempotent or exactly-once.** Write operations require retry/idempotency controls and business-state handling.
5. **The target URI must be resolved accurately from Location**, with the base being the current hop's request target URI; check path, query, origin, credentials, TLS, and reverse proxies.
6. **303 serves viewing a result**, not forwarding the same POST. If wanting POST → GET receipt, consider 303 instead of 307/308.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 307 Temporary Redirect, 308 Permanent Redirect, Location, HTTP methods, and redirect semantics.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): heuristic freshness, cacheability, Cache-Control, Vary, and cache keys.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, relative resolution, query, fragment, and dot-segment removal.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): HTTP/1.1 framing, request target, and message syntax.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers, request content, and HTTP/2 framing.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): mapping HTTP semantics over QUIC.
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239): scheme/host metadata through reverse proxies.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parsing/serialization in the web platform.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): redirect mode, request bodies, and CORS in browsers.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): comparing redirect codes.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): resolving URI references.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect policies.
- [Java SE 21 — HttpRequest.BodyPublishers](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpRequest.BodyPublishers.html): supplying request bodies.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): emitting 307/308 with Location.
- [curl manual](https://curl.se/docs/manpage.html): **--location**, **--data-binary**, **--upload-file**, **--max-redirs**, and **--verbose**.
