# 303 See Other and the Submit-Form-Then-Read-Result Pattern

You fill out an order form, click **Place Order**, and receive a receipt page. Then you hit **Refresh**. Why can the receipt page reload without the browser needing to resubmit the order-creation form?

A common design pattern is **Post/Redirect/Get (PRG)**, in which the server uses a **303 See Other** response to transition the client from a write operation to a read-result request:

~~~text
1. POST https://shop.example.com/checkout
   Body: item=BOOK-42&qty=1
                  |
                  v
2. HTTP/1.1 303 See Other
   Location: /orders/123/receipt
                  |
        (Client decides to follow redirect)
                  |
                  v
3. GET https://shop.example.com/orders/123/receipt
                  |
                  v
4. HTTP/1.1 200 OK
   Receipt page or data
~~~

**Key point:** 303 does not ask the client to resend the POST to another path. It points to **another resource to retrieve a representation of the result**. When a client follows the redirect over HTTP, the new retrieval request can use **GET or HEAD** depending on the situation, instead of replaying the previous write operation's body.

This lesson belongs to the **Redirects** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The content connects to the HTTP request-response journey through **URLs, methods, status codes, headers, bodies, protocol versions, and connections**, while practicing analysis of redirects, caching, and transport errors for semantically sound client-server communication.

**After this lesson, you will be able to:**

- Read status **303 See Other** accurately, understand the role of the **Location** field, and determine the next request.
- Describe the complete flow **GET form → POST processing → 303 → GET result**.
- Understand why PRG mitigates the **"Refresh resends POST"** situation, yet **does not by itself prevent all duplicate form submissions**.
- Choose 303 instead of **200, 201, 202, 301, 302, 307, or 308** when semantic requirements differ.
- Distinguish **business success**, **redirect response**, **GET result**, **persistence**, and **idempotency**.
- Properly design URLs, Location, sessions, cookies, one-time notices, authentication, and caching.
- Test using **HTTP messages, curl, Java HttpClient, Spring MVC, and browser fetch()**.
- Diagnose redirect loops, 404 after PRG, wrong methods, lost sessions, CORS errors, and security risks.

## 1. What 303 Actually Tells the Client

**303 See Other** is an HTTP status code in the **3xx Redirection** class. It indicates the server is directing the user agent to **another resource** so it can obtain an **indirect response** to the original request.

Example order-creation request:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=1
~~~

After processing the operation, the server returns:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Cache-Control: no-store
Content-Length: 0
~~~

When following the redirect, a typical browser will request:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: text/html
~~~

And the server can return:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Cache-Control: private, no-store

<h1>Order #123</h1>
<p>Order request received.</p>
~~~

**These are two separate HTTP exchanges**, not a single 303 response whose main body is the final receipt page. 303 may contain a short body explaining/linking, yet the client reads the result via a new request to the target URI.

### Separating responsibilities

| Step | Responsible component | Role |
|---|---|---|
| Submit form | Browser or HTTP client | Sends **POST** with data to process |
| Process POST | Backend | Validates, authorizes, and executes or records the operation |
| Return 303 | Backend | Specifies the retrievable URI via **Location** |
| Resolve Location | Client | Computes target URI for the next request |
| Follow redirect | Client, if policy permits | Makes a new retrieval request, usually **GET** |
| Return result | Server at target URI | Provides the representation of the receipt/status |
| Refresh result page | Browser | Usually repeats **GET**, not the initial POST |

**Not every client is required to follow redirects automatically.** A backend client set not to follow redirects may stop and hand the 303 response and Location to application code for handling.

## 2. The Post/Redirect/Get (PRG) Pattern

The primary purpose of PRG is to **separate the state-changing operation** (usually POST) from the **result page the user reads or reloads** (GET).

~~~text
Browser                  Application              Storage
   |                           |                     |
   | GET /checkout             |                     |
   |-------------------------->|                     |
   | 200 OK (HTML form)        |                     |
   |<--------------------------|                     |
   |                           |                     |
   | POST /checkout            |                     |
   | Form body                 |                     |
   |-------------------------->| Validate/authorize  |
   |                           |---- record order -->|
   |                           |<--- ID=123 ---------|
   | 303 Location:             |                     |
   | /orders/123/receipt       |                     |
   |<--------------------------|                     |
   |                           |                     |
   | GET /orders/123/receipt   |                     |
   |-------------------------->|---- read order ---->|
   |                           |<--- data -----------|
   | 200 OK (receipt)          |                     |
   |<--------------------------|                     |
   |                           |                     |
   | Refresh: GET receipt      |                     |
   |-------------------------->|                     |
~~~

### 2.1. Step A — GET the form

~~~http
GET /checkout HTTP/1.1
Host: shop.example.com
~~~

Server sends HTML:

~~~html
<form method="post" action="/checkout">
  <label for="item">Product Code</label>
  <input id="item" name="item" value="BOOK-42" required>

  <label for="qty">Quantity</label>
  <input id="qty" name="qty" type="number" min="1" value="1" required>

  <button type="submit">Place Order</button>
</form>
~~~

When the browser submits this HTML form, the body is normally encoded as **application/x-www-form-urlencoded** (unless another enctype is specified).

### 2.2. Step B — POST and business processing

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=1
~~~

The backend needs to validate the data and check authorization. If the operation succeeds, it must create/record **a result identifier** or a URI allowing the result to be retrieved via GET.

Do not rely on an assumption that receiving the POST guarantees the transaction already committed. Processing order, transactions, persistence, and error handling must be explicitly designed.

### 2.3. Step C — Return 303 instead of returning the page directly from POST

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Content-Length: 0
~~~

**Location** says "see this resource", not "resend the same POST again". For normal browser page navigation, this response typically leads to a new GET request.

### 2.4. Step D — GET the representation of the result

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
~~~

The server reads the order with ID 123 and returns **200 OK**, or another appropriate status if the request is invalid, unauthorized, the resource is not ready yet, or an error occurred.

**303 does not guarantee the target returns 200**. It specifies another URI and does not replace implementing the target route and access control.

### 2.5. Step E — Refreshing the result page

When the user is on the URL **/orders/123/receipt**, hitting Refresh usually repeats **GET /orders/123/receipt**.

GET is designed as a **safe method**: reading a resource must not carry the meaning of requesting a client-initiated state-changing action. Therefore, reloading the receipt page should not create a new order.

**Important:** If the GET handler creates orders, charges payments, or triggers significant business side effects, PRG no longer achieves its goal. The bug is in the GET endpoint design, not in status 303 itself.

## 3. What PRG Solves and What It Does Not Solve

### 3.1. Mitigating "Confirm Form Resubmission"

If the server processes POST and returns **200 OK** with the result page directly in the POST response:

~~~text
POST /checkout
  |
  | 200 OK (receipt HTML)
  v
Displayed page bound to POST response
  |
  | User clicks Refresh
  v
Browser may warn about needing to resubmit the form
~~~

Many browsers warn before replaying a POST, because POST can cause side effects. PRG replaces that with:

~~~text
POST /checkout
  |
  | 303 Location: /orders/123/receipt
  v
GET /orders/123/receipt
  |
  | 200 OK
  v
Refresh -> GET receipt
~~~

This is a clear improvement for user experience and navigation flow.

### 3.2. PRG does not automatically prevent double-click POSTs

A user can click the **Place Order** button twice very quickly, firing two POST requests before the browser receives the first 303.

~~~text
POST /checkout (request A) -> creates order #123
POST /checkout (request B) -> may create order #124
~~~

**303 does not eliminate request B**. The server needs an appropriate duplicate-prevention solution such as idempotency keys, unique constraints, transaction states, deduplication, or business-key design.

### 3.3. PRG does not automatically prevent retries after timeouts

A client might fail to receive the POST response even though the server processed and committed it. A POST retry after timeout can create an extra order if the backend lacks idempotency.

Therefore, **PRG and idempotency complement each other**, rather than replacing each other:

| Issue | Does PRG help? | Complementary measure |
|---|---|---|
| Refreshing result page resends POST | Yes, in normal navigation flows | Design GET as a safe read |
| User double-clicks before response | Not guaranteed | Client-side interaction lock and server-side deduplication |
| Client retries POST after timeout | Not guaranteed | Idempotency key / transaction control |
| User navigates back to form and submits again | Not guaranteed | Business rules, duplicate-submission prevention tokens |
| POST created data but GET cannot read it yet | No | Sync persistence/read model or pending status state |
| CSRF attack on POST | No | CSRF protection and authentication controls |

### 3.4. Browser history and the Back button

PRG makes the current URL after submission the URL of the GET request. However, it does not guarantee that every **Back** action, browser history entry, form cache, or tab restoration behaves identically across all browsers. If the user goes back to the form and submits again, it can still be a new POST.

### 3.5. Do not promise "exactly once" from an HTTP status alone

HTTP redirects are a navigation mechanism, **not a distributed transaction protocol**. To guarantee an action is processed only once in business terms, the backend must enforce data invariants and handle concurrency/retries explicitly.

## 4. HTTP Semantics of 303 Across Methods

303 is defined so the client can obtain an indirect response by retrieving another resource. For an HTTP request, a user agent following the redirect may perform **GET or HEAD** to the target URI depending on context.

### 4.1. POST → 303 → GET

This is the most common use case:

~~~text
POST /payments
  -> 303 Location: /payments/abc/status
GET /payments/abc/status
  -> 200 OK / 202 Accepted / other status per design
~~~

The second example may be a status resource, not necessarily a completed receipt. **303 only guarantees redirect semantics**, not that the payment succeeded.

### 4.2. HEAD → 303 → HEAD

For a client using HEAD to request metadata, the retrieval request used after 303 can be **HEAD**. Do not describe 303 with an absolute rule "every case is always GET".

~~~http
HEAD /documents/latest HTTP/1.1
Host: docs.example.com
~~~

Response:

~~~http
HTTP/1.1 303 See Other
Location: /documents/v5
~~~

The client can retrieve metadata for the resource pointed to by Location without downloading the body like a regular GET.

### 4.3. PUT, PATCH, and DELETE can also receive 303

It is not only POST that can receive 303. For instance, a client DELETEs a resource and is directed to a list page or operation status:

~~~http
DELETE /tasks/42 HTTP/1.1
Host: api.example.com
~~~

The server can return:

~~~http
HTTP/1.1 303 See Other
Location: /tasks
~~~

The client can perform a retrieval request to view the updated list. However, if the server wants to **preserve DELETE** and send it to another target URI, **303 is unsuitable**.

### 4.4. Original body is not replayed like POST once 303 is followed with GET

~~~text
Request 1: POST /checkout
           Content-Type: application/x-www-form-urlencoded
           Body: item=BOOK-42&qty=1

Response 1: 303 Location: /orders/123/receipt

Request 2: GET /orders/123/receipt
           Does not replay form body of Request 1
~~~

When the client handles the redirect under the retrieval model, fields like **Content-Length**, **Content-Type**, or other headers describing the original body cannot be copied verbatim onto a bodyless GET. Request headers such as Authorization/Cookie must also be re-evaluated by origin and policy.

## 5. Comparing 303 with 200, 201, 202, 301, 302, 307, and 308

Choose **303** when the server wants to direct the client to **another resource to read the result**. Do not use 303 simply out of habit with how browsers navigate after POST.

| Status | Primary message | When used after POST | Default PRG? |
|---|---|---|---|
| **200 OK** | Direct response to request | Returns result data directly in POST response | No |
| **201 Created** | Resource created successfully | May send Location pointing to primary created resource | No; 201 is not a redirect |
| **202 Accepted** | Accepted for processing, not necessarily complete | Returns status/monitoring address per contract | No |
| **301 Moved Permanently** | Source URI moved permanently | User agent may convert POST → GET | Should not rely on this for PRG |
| **302 Found** | Temporary location | User agent may convert POST → GET | Can create similar flow in some clients, less clear intent |
| **303 See Other** | See another resource for indirect response | Retrieval at Location, usually GET | **Best fit to express PRG** |
| **307 Temporary Redirect** | Temporary redirect, preserves method | Keeps POST when followed | Not PRG |
| **308 Permanent Redirect** | Permanent redirect, preserves method | Keeps POST when followed | Not PRG |

### 5.1. 200 OK directly after POST

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=1
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8

<h1>Order 123</h1>
~~~

This is a valid response if the business contract permits it. However, the browser sits on the POST response, so Refresh can trigger a form resubmission warning. If you need a receipt URL that can be bookmarked/refreshed via GET, consider PRG.

### 5.2. 201 Created: creates a resource, does not auto-navigate

~~~http
HTTP/1.1 201 Created
Location: /orders/123
Content-Type: application/json

{"id":123,"status":"created"}
~~~

201 reports that the resource-creation request succeeded and Location can identify the **primary newly created resource**. HTTP clients **do not automatically GET** Location merely because the header is present.

In a REST API, returning **201 + Location + representation** is often very reasonable: the client can read the result immediately without making a second request.

**303 + Location**, by contrast, is a directive to view another resource to obtain an indirect response. These two response types cannot be swapped merely by changing the status without considering the contract.

### 5.3. 202 Accepted: asynchronous tasks

A long-running report-generation operation:

~~~http
POST /reports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"period":"2026-10"}
~~~

The server can return:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"jobId":"job-42","statusUrl":"/jobs/job-42"}
~~~

**202** states that the request was accepted for processing, not yet completed at response time. Do not interpret final task completion from 202 alone.

A server could also design a status-display flow with 303 pointing to **/jobs/job-42**, yet 303 **does not automatically mean the task has finished running**. The API contract must specify the representation/status of the target URI.

### 5.4. 301/302: historical POST → GET exception

~~~http
HTTP/1.1 302 Found
Location: /orders/123/receipt
~~~

Many browsers will GET the target URI after a POST, resembling PRG on the surface. However, HTTP lets user agents **choose** to switch POST to GET with 301/302 for historical compatibility—**it is not a guarantee across all clients**.

When the server genuinely wants the client to **view the result** after POST, **303 expresses intent more clearly than 302**. If the server wants to move the POST endpoint to a new URI and continue POSTing, look at **307/308**.

### 5.5. 307/308: preserving method rather than reading a result

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /uploads/next-node
~~~

If the previous request was POST, a client following 307 must keep POST. With **308 Permanent Redirect**, it also keeps POST while announcing a permanent URI relationship.

If the target is a receipt page supporting only GET, using 307/308 after POST can cause a **POST to the receipt page**, leading to 404/405 or unintended handling.

Conversely, if you need to move a POST upload endpoint to another URI, using 303 will **not** forward the upload body.

### 5.6. 304 Not Modified is not a redirect

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
If-None-Match: "receipt-v1"
~~~

~~~http
HTTP/1.1 304 Not Modified
ETag: "receipt-v1"
~~~

304 serves **conditional requests/cache validation**. It does not ask the client to go to Location like 303. Do not handle every 3xx status with the same "GET Location" function.

### 5.7. Is 303 permanent or temporary?

**303 does not carry the meaning that the source URI is replaced permanently or temporarily** in the way 301/308 and 302/307 describe. It says **an indirect answer can be obtained at another resource**. Do not call 303 a "canonical URL replacement code".

## 6. Location in 303: A URI Reference, Not Necessarily an Absolute URL

When handling a 303 response, the client reads the **Location** field. This value is a **URI reference**, which can be absolute or relative. It is resolved against the **target URI of the request that generated the response**.

Suppose POST is sent to:

~~~text
https://shop.example.com/orders/new?channel=web
~~~

| Location | Target URI after resolution | Notes |
|---|---|---|
| **/orders/123/receipt** | https://shop.example.com/orders/123/receipt | Path from origin root |
| **123/receipt** | https://shop.example.com/orders/123/receipt | Path relative to base directory |
| **../123** | https://shop.example.com/123 | Up one logical path level |
| **?view=receipt** | https://shop.example.com/orders/new?view=receipt | Keeps path, replaces query |
| **//receipts.example.net/123** | https://receipts.example.net/123 | Inherits scheme, changes authority |
| **https://example.net/result/123** | https://example.net/result/123 | Absolute URI |

**Important trap:** With base **/orders/new**, relative **../123** goes to **/123**, not **/orders/123**. Never concatenate URI strings by hand; use a URI/URL library and compute per URI resolution rules.

### 6.1. Trailing slash on the base changes the result

~~~text
Base A: https://example.com/checkout
Location: result
Resolved: https://example.com/result

Base B: https://example.com/checkout/
Location: result
Resolved: https://example.com/checkout/result
~~~

Therefore, a relative Location like **result** is only right if the base URI and trailing-slash convention are fixed. If you want to route the result independently of the current directory, a reference like **/orders/123/receipt** is usually more predictable.

### 6.2. Query-only Location replaces old query

~~~text
Base:     https://example.com/checkout?coupon=ABC
Location: ?step=receipt
Resolved: https://example.com/checkout?step=receipt
~~~

Query **coupon=ABC** is not preserved automatically. URI resolution operates on the query component, rather than merging form or key/value parameters by business logic.

### 6.3. Fragment inheritance in 3xx redirects

The user opens a URL with a fragment:

~~~text
https://example.com/checkout#payment
~~~

The server receives the HTTP request **without the fragment**. If the redirect response is:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
~~~

then under HTTP Semantics, when Location **contains no fragment**, the user agent handles the redirect as if it **inherited the fragment from the initial URI reference**, if any:

~~~text
https://example.com/orders/123/receipt#payment
~~~

If you want to specify a target fragment explicitly:

~~~http
Location: /orders/123/receipt#summary
~~~

then **#summary** replaces the old fragment. **Location: /orders/123/receipt#** has an explicit empty fragment and thus does not inherit the previous fragment.

Fragments are not automatically sent in the HTTP request target, yet scripts on the result page can read the fragment. Avoid putting secrets into a fragment assuming it cannot be exposed across a redirect.

### 6.4. Do not resolve Location against a reverse proxy's upstream address

~~~text
Client POST:   https://shop.example.com/v1/checkout
Gateway POST:  http://checkout-service:8080/checkout
Backend 303:   Location: /orders/123/receipt
Client GET:    https://shop.example.com/orders/123/receipt
~~~

The client resolves Location against the **public URL of the POST request**, not against **http://checkout-service:8080/checkout**.

If the gateway only exposes the API under **/v1/**, this Location may be wrong because it lacks the prefix. The backend or proxy must generate a URI valid under the public contract, such as **/v1/orders/123/receipt** or a full public URL.

### 6.5. Status 303 does not fix a broken URL

When Location points to a nonexistent resource, the subsequent GET can return **404 Not Found**. When Location points to a different origin, the client may hit DNS/TLS/CORS or auth errors. Always test the **entire request-response chain**, not merely confirm the server returned 303.

## 7. Handling Validation and Errors in a PRG Workflow

Not every POST needs a redirect. **303 is suitable when the server actually has another resource worth having the client read after the operation**.

### 7.1. Invalid data

Form submits a negative quantity:

~~~http
POST /checkout HTTP/1.1
Host: shop.example.com
Content-Type: application/x-www-form-urlencoded

item=BOOK-42&qty=-3
~~~

The server can return an error response directly such as **400 Bad Request** or **422 Unprocessable Content** per contract, along with the message and form to correct:

~~~http
HTTP/1.1 422 Unprocessable Content
Content-Type: text/html; charset=utf-8

<p>Quantity must be greater than 0.</p>
~~~

Or the server can use a redirect-back-to-form pattern under a separate contract, storing errors/input values in the session and rendering them on GET. However, **do not use 303 to mask errors**: users and API clients need to know whether the operation actually succeeded.

### 7.2. Point to the receipt only when data state warrants it

A generally sound flow:

~~~text
POST /checkout
   |
   +-- Input error -> 400/422 with helpful message
   |
   +-- Unauthenticated -> 401/403 or appropriate login flow
   |
   +-- System error -> 5xx with corresponding semantics
   |
   +-- Recorded successfully -> 303 to result URI
~~~

Exact error status codes depend on the web/API contract. **Do not return 303 blindly for every POST**.

### 7.3. Transactions and data consistency

Suppose the backend creates order **#123** but the write has not committed yet when the client receives 303 and immediately GETs:

~~~text
POST /checkout
  -> 303 /orders/123/receipt
GET /orders/123/receipt
  -> 404 (read model does not have data yet)
~~~

This is an issue of **when the result is published**, not a syntax error in 303. You can mitigate it by:

- Emitting 303 only after the write operation is confirmed at the contract level.
- Ensuring GET can read committed data, if the system requires immediate consistency.
- For asynchronous jobs, returning a **status resource** with a pending state instead of assuming the final result is ready.
- Defining clearly when to return 200/202/404/503 or polling instructions for incomplete states.

### 7.4. Need a stable result URI

If the backend returns 303 to a one-time URI that is immediately deleted, user Refresh/Bookmark can fail. Design the result URI with an appropriate lifecycle: allowing authorized access for the needed duration, or returning a clear status/response when expired.

**The receipt does not have to be public**: a stable URI can still require authentication/authorization for the right account.

## 8. Sessions, Cookies, and One-Time Notices After PRG

In traditional web applications, after a successful POST we often want to display a notice like **"Order created"** on the GET page. That notice does not necessarily need to be stored long-term in the order data.

### 8.1. Flash attributes and one-time lifecycle

A common technique is **flash messages / flash attributes**:

~~~text
POST /checkout
   |
   | Save notice "Order placed successfully" in temporary state
   | (typically tied to session or flash mechanism)
   |
   | 303 Location: /orders/123/receipt
   v
GET /orders/123/receipt
   |
   | Read flash notice and display once
   v
Receipt page
~~~

A flash attribute is usually meant for only **the very next navigation**, unlike source-of-truth data such as the order record. If the user clicks Refresh again and the flash message has been consumed, the notice can vanish while the receipt continues displaying normally.

### 8.2. Do not rely solely on flash to store business results

Wrong mindset:

~~~text
POST /checkout
  -> do not persist order
  -> put the whole order into flash
  -> 303 /receipt
~~~

If flash expires, the session is lost, the GET request is retried, or the user opens the URL in another tab, the receipt may lose all its data.

**Business data needs proper persistence**; flash should only hold a notification or temporary UI state. For sensitive data, apply session policies and do not place sensitive objects/tokens in unprotected storage.

### 8.3. Cookies via a 303 response

A 303 response can also send **Set-Cookie**:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
Cache-Control: no-store
Content-Length: 0
~~~

Browsers process cookies according to Domain, Path, Secure, HttpOnly, SameSite, and their own policies. If accepted, the subsequent GET request can send the cookie back when the target URI matches the cookie scope.

**There is no guarantee every cookie will be sent**: redirects changing host, path, site, or scheme can alter cookie scope.

### 8.4. 303 after login and authentication

A form-based login flow might look like:

~~~text
POST /login
  -> validate credentials
  -> create secure session
  -> 303 Location: /dashboard
GET /dashboard
  -> load page requiring authentication
~~~

This is also a form of PRG. Yet status 303 **does not perform authentication**: the backend must still validate credentials, create the session securely, prevent session fixation, and protect the GET endpoint.

### 8.5. Authorization and permission checks at the target GET

Do not assume a URL like **/orders/123/receipt** is secure just because it only appeared in Location after POST. Users can type the URL directly or guess another ID.

GET must authenticate and verify that the caller is authorized to read order **#123**. Never treat the existence of Location as proof the user is allowed to read all order IDs.

## 9. Caching and PRG: 303, 200 GET, and Personal Data

In PRG, there are at least two responses:

~~~text
Response A: 303 See Other for POST /checkout
Response B: 200 OK for GET /orders/123/receipt
~~~

**Each response has its own caching semantics**. Do not confuse **303** with the receipt-bearing response or assume the client caches only a single combined result.

### 9.1. 303 can be cached if explicit freshness is present

Per HTTP Semantics, a **303** response can be cached when it carries **explicit freshness information** and meets other caching conditions.

Illustrative example of a redirect not tied to private data:

~~~http
HTTP/1.1 303 See Other
Location: /public/info
Cache-Control: public, max-age=60
~~~

It is incorrect to say **"303 is definitely uncacheable"**. However, for a personal order-creation POST, it is usually right to apply a restrictive storage policy or avoid actively caching the 303 response.

### 9.2. Why use no-store for the POST response?

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Cache-Control: no-store
Content-Length: 0
~~~

The **no-store** directive tells caches not to store the response per HTTP semantics. In situations involving or linking to personal data, this can be an appropriate policy.

Still, **no-store is not a double-submit prevention measure**, and does not replace authorization/transaction handling.

### 9.3. The GET receipt response needs its own policy

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":123,"status":"created"}
~~~

The GET response may contain sensitive info (shipping address, order total, personal details). Choose **Cache-Control** per contract and privacy level while checking authorization. Do not set **public, max-age** on every GET just because GET is a retrieval method.

### 9.4. Vary and content negotiation

The receipt page may return HTML or JSON depending on **Accept**:

~~~http
GET /orders/123/receipt HTTP/1.1
Host: shop.example.com
Accept: application/json
~~~

The server can return:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Vary: Accept
Cache-Control: private, no-store

{"orderId":123}
~~~

If the representation depends on request headers and the response is cached, variant selection must be designed properly, including **Vary** where appropriate. PRG does not remove HTTP's content negotiation principles.

### 9.5. Do not move POST data into the query just so GET can display it

Wrong approach:

~~~http
HTTP/1.1 303 See Other
Location: /receipt?cardNumber=...&address=...
~~~

URLs can appear in history, logs, telemetry, Referer per policy, or be copied/shared. **Percent-encoding does not encrypt or protect data**.

Store needed data in a controlled system and use a **resource identifier** or a token designed properly with expiration and authorization, instead of stuffing sensitive information into Location.

### 9.6. Queries and caching of status URLs

A status GET with queries:

~~~text
/jobs/job-42?view=summary
/jobs/job-42?view=details
~~~

can have different representations. Cache keys/proxy configs should not collapse non-equivalent target URIs and must never leak another account's data.

## 10. Security of POST → 303 → GET

### 10.1. CSRF must be protected at the POST endpoint

A form using session cookies can suffer **Cross-Site Request Forgery** if the POST endpoint assumes the cookie proves the user intentionally performed the action.

Platform-appropriate mitigations:

- CSRF tokens on forms with server-side validation.
- Appropriate SameSite cookies, though do not treat SameSite as the sole solution.
- Checking permissions and request origin per policy.
- Protecting critical transactions with confirmation/idempotency per contract.

**303 after POST does not stop CSRF**: by the time the server returns 303, the POST request has already reached the server.

### 10.2. Open redirect via the next parameter

An endpoint:

~~~text
POST /login?next=//untrusted.example.net/welcome
~~~

may receive an untrusted **next** value. If after login the server returns:

~~~http
HTTP/1.1 303 See Other
Location: //untrusted.example.net/welcome
~~~

then with an HTTPS base, the client resolves to host **untrusted.example.net**. This is a **network-path reference** with a different authority, not an internal path.

Prevent open redirects by parsing/resolving the URI, validating scheme/host/effective port, using an allowlist, or allowing only verified internal relative paths. Do not use substring checks like **contains("shop.example.com")**.

### 10.3. 303 to a different origin can change credential scope

~~~text
POST https://shop.example.com/checkout
303 Location: https://receipts.example.net/orders/123
~~~

The target has a different origin; the client may have to open a new DNS/TLS connection. Cookies from the old host are not automatically sent to the new host, and Authorization tokens should not be copied unconditionally. The new GET must obey the target's authentication policy.

In browser apps, **CORS** and Fetch redirect policies also affect whether JavaScript can read the response; that is separate from status 303 itself.

### 10.4. Do not downgrade from HTTPS to HTTP

~~~http
HTTP/1.1 303 See Other
Location: http://shop.example.com/orders/123/receipt
~~~

If the user started on HTTPS, this Location can cause a **downgrade** redirect to HTTP. Browsers/clients may reject it, upgrade it per policy, or fall back to a less secure connection.

When implementing PRG on an HTTPS site, **Location should use an appropriate secure public URI**; a path-correct relative Location normally preserves the public request's scheme/authority.

### 10.5. SSRF if a backend HTTP client follows redirects automatically

A server-to-server HTTP client accessing a user-supplied URL may encounter:

~~~text
POST/GET https://public.example.net/action
  -> 303 Location: http://internal.example.local/admin
~~~

If auto-following without validating every hop, the client can send **GET into internal networks** outside its intended access scope (**SSRF**). Validate the target URI and actual connection IP per policy, cap redirects/timeouts, and do not forward credentials automatically.

### 10.6. Never perform side-effecting work in the result GET

A GET handler like:

~~~text
GET /orders/123/receipt
  -> charge card
  -> create invoice
  -> send a second order
~~~

violates expectations of safe retrieval and causes Refresh, bots, or link previews to trigger unintended side effects. GET may log or cache, but should not be used to request business-state modifications like payments.

### 10.7. Check ownership; do not rely on hard-to-guess IDs

A receipt URL with a long UUID does not replace authorization. The system must verify the user has permission to read the resource before returning a representation, even when the URL was only handed out in a 303 response after a valid action.

## 11. Browser Form Navigation Differs from JavaScript fetch()

An easy point of confusion: **a browser navigating HTML documents via forms** and **JavaScript calling fetch()** can both follow 303, yet they do not necessarily produce the same user experience.

### 11.1. Traditional HTML form

~~~html
<form action="/checkout" method="post">
  <input name="item" value="BOOK-42">
  <input name="qty" type="number" min="1" value="1">
  <button type="submit">Place Order</button>
</form>
~~~

If POST receives a 303 Location to **/orders/123/receipt**, the browser in a normal form-navigation flow switches to a GET page at the target URL. The address bar displays the result URI, and a subsequent Refresh applies to that GET.

### 11.2. Fetch follows 303 automatically, yet does not navigate the address bar

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  headers: { "Content-Type": "application/x-www-form-urlencoded" },
  body: new URLSearchParams({
    item: "BOOK-42",
    qty: "1"
  }),
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
~~~

With **redirect: "follow"**, Fetch can automatically send GET to Location after 303 and return the final response to code (if policy/CORS permits).

**However, fetch does not automatically change the displayed page or the browser address bar** just because the network request followed 303. In an SPA, code must explicitly update the UI or navigate. This is why **an API returning 303** does not automatically give the complete PRG experience for every JavaScript frontend.

### 11.3. Navigating manually after fetch: needs an appropriate contract

If the frontend genuinely wants to change pages, you can design:

- Submitting the form via traditional navigation so the browser handles PRG automatically.
- Or having the API return **201 Created + Location** or JSON containing a trusted URI; the frontend checks the result and navigates intentionally.
- Or using **fetch + redirect: "follow"**, then choosing to navigate to **response.url** when consistent with contract and security policy.

Illustrative snippet after fetch completes:

~~~javascript
if (response.ok) {
  // Navigate only if the URL has been verified as a trusted target.
  const target = new URL(response.url);
  if (target.origin === window.location.origin) {
    window.location.assign(target.href);
  }
}
~~~

This snippet illustrates **SPA-driven navigation**, not a mandatory PRG rule. A real frontend must account for CORS, URL allowlists, response status, avoiding unnecessary reloads, and authentication policies.

### 11.4. Fetch manual does not guarantee reading Location

~~~javascript
const response = await fetch("/checkout", {
  method: "POST",
  body: new URLSearchParams({ item: "BOOK-42", qty: "1" }),
  redirect: "manual"
});
~~~

In browsers, a manual redirect is typically returned to JavaScript as an **opaque redirect response** (**opaqueredirect**); code **must not assume it can read the Location header**.

This differs from many backend HTTP clients, which let you disable auto-follow and read raw 303/Location directly.

### 11.5. Redirect mode "error" when automatic following is unwanted

~~~javascript
await fetch("/checkout", {
  method: "POST",
  body: new URLSearchParams({ item: "BOOK-42", qty: "1" }),
  redirect: "error"
});
~~~

If a redirect occurs, Fetch can reject the request per policy instead of returning a followed response. This is useful when the application disallows sending requests to unexpected targets.

### 11.6. CORS and preflight are separate requests

In an SPA, a JSON POST to a cross-origin API can trigger an **OPTIONS preflight**. If 303 subsequently leads to GET, logs might show:

~~~text
OPTIONS /checkout   (preflight, if needed)
POST    /checkout   (business request)
303     Location: /receipt
GET     /receipt    (following redirect, if policy permits)
~~~

**Do not mistake OPTIONS for a method converted from POST by 303**. The preflight checks cross-origin browser permissions, not the result-reading GET step of PRG.

## 12. Spring Boot / Spring MVC: Building a Complete PRG Example

The following example uses **Spring Boot 3 / Spring MVC** with Java 17 or later to build a demo:

1. **POST /checkout** receives form data and stores the order in memory.
2. When data is valid, returns **303 See Other** with Location pointing to the receipt URI.
3. **GET /orders/{id}/receipt** reads the record and returns a JSON representation.

This is a learning example about HTTP, **not a production ordering system**: data is lost on restart, and there are no database transactions, CSRF, login, permission checks, payment processing, or idempotency.

### 12.1. Self-contained Java controller

~~~java
import java.net.URI;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.atomic.AtomicLong;

import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CheckoutPrgDemoController {

    private final AtomicLong nextId = new AtomicLong(122);
    private final ConcurrentMap<Long, Order> orders =
        new ConcurrentHashMap<>();

    @PostMapping(
        path = "/checkout",
        consumes = MediaType.APPLICATION_FORM_URLENCODED_VALUE
    )
    public ResponseEntity<Void> checkout(
        @RequestParam String item,
        @RequestParam int qty
    ) {
        if (item.isBlank() || qty < 1) {
            return ResponseEntity.badRequest().build();
        }

        long id = nextId.incrementAndGet();
        orders.put(id, new Order(id, item, qty));

        URI receipt = URI.create("/orders/" + id + "/receipt");
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(receipt)
            .cacheControl(CacheControl.noStore())
            .build();
    }

    @GetMapping(
        path = "/orders/{id}/receipt",
        produces = MediaType.APPLICATION_JSON_VALUE
    )
    public ResponseEntity<Order> receipt(@PathVariable long id) {
        Order order = orders.get(id);
        if (order == null) {
            return ResponseEntity.notFound().build();
        }
        return ResponseEntity.ok()
            .cacheControl(CacheControl.noStore())
            .body(order);
    }

    public record Order(long id, String item, int qty) {}
}
~~~

In the example:

- **@RequestParam** binds form fields **item** and **qty**.
- **AtomicLong** generates simulated IDs.
- **ConcurrentHashMap** stores temporary records for GET reads.
- **HttpStatus.SEE_OTHER** produces status **303**.
- **ResponseEntity.location(...)** sets the Location field.
- **GET** only reads the record and does not create new orders.
- **CacheControl.noStore()** illustrates a policy against caching responses.

If the application has a public gateway prefix, **/orders/{id}/receipt** must be adjusted per the public contract. If storing sensitive orders, GET must enforce real authorization and server-side data protection.

### 12.2. Choose 303 explicitly; do not assume every "redirect:" in MVC is 303

Spring MVC supports returning a view name like:

~~~java
return "redirect:/orders/123/receipt";
~~~

However, **do not assume returning this view name emits HTTP 303** across all versions/configurations. Many default redirect view configurations emit **302 Found** by default.

If the contract explicitly requires **303 See Other**, set the status explicitly with **ResponseEntity.status(HttpStatus.SEE_OTHER)** or a redirect view whose status is configured appropriately.

### 12.3. HTML template instead of JSON

In a human-facing website, the receipt GET typically returns HTML instead of JSON. A controller using a template engine might look like:

~~~java
@GetMapping("/orders/{id}/receipt")
public String receiptPage(
    @PathVariable long id,
    org.springframework.ui.Model model
) {
    // Assume the service read the order and checked permissions.
    model.addAttribute("orderId", id);
    return "receipt";
}
~~~

This snippet only illustrates the difference between **GET returning an HTML view** and **GET returning JSON**. Do not declare both HTML and JSON handlers on the same path/method without proper representation disambiguation; a real app needs explicit routes or content negotiation.

### 12.4. Flash attributes in Spring MVC

Spring MVC provides **RedirectAttributes.addFlashAttribute(...)** for redirect-view flows to pass temporary notices to the next request. Conceptual example:

~~~java
redirectAttributes.addFlashAttribute(
    "notice", "Order placed successfully"
);
~~~

If you want to use both **flash attributes** and an **explicit 303 status**, configure the redirect view/status per Spring MVC's mechanism and verify in practice that flash is stored and consumed at the right time.

**Do not assume** merely adding a RedirectAttributes parameter to a method returning ResponseEntity 303 behaves automatically like a method returning a **redirect:** view name; details depend on flash-map management in the controller/view pipeline.

### 12.5. PRG when validation fails

In the demo, invalid input returns 400. On a website serving HTML forms, you can re-render the view with validation messages right in the POST response, or save temporary display state to redirect back to the GET form.

Things to ensure:

- Do not create an order when input is invalid.
- Do not turn a failed POST into a success notice just to standardize on 303.
- Users receive the details needed to fix the form and resubmit intentionally.
- HTTP status and HTML form behavior fit the client and framework.

### 12.6. Check transactions before returning 303

In database-backed apps, generating an order ID does not necessarily mean the data is committed and readable by the subsequent GET. Check transaction boundaries, read-replica consistency, or use an appropriate status/pending URI in asynchronous systems.

## 13. Using curl to Observe POST → 303 → GET

Suppose the Spring controller above is running on **http://localhost:8080**.

### 13.1. Send POST and inspect only the first response

~~~bash
curl -i \
  --data-urlencode 'item=BOOK-42' \
  --data-urlencode 'qty=1' \
  'http://localhost:8080/checkout'
~~~

**--data-urlencode** sends form data and encodes needed characters. You do not need **-X POST** just to issue a POST; the data flag already implies POST behavior.

If input is valid and the demo is running, the response looks like:

~~~http
HTTP/1.1 303 See Other
Location: /orders/123/receipt
Cache-Control: no-store
~~~

ID **123** is the expected ID for the first valid request on a fresh demo instance; actual results depend on prior requests.

**Note:** By default curl does not automatically follow every redirect; this command is suited for inspecting the **first 303 response**.

### 13.2. Enable automatic Location following and watch the method at each hop

~~~bash
curl -L -i -v --max-redirs 5 \
  --data-urlencode 'item=BOOK-42' \
  --data-urlencode 'qty=1' \
  'http://localhost:8080/checkout'
~~~

Illustrative trace:

~~~text
> POST /checkout HTTP/1.1
> Content-Type: application/x-www-form-urlencoded
>
> item=BOOK-42&qty=1

< HTTP/1.1 303 See Other
< Location: /orders/123/receipt

> GET /orders/123/receipt HTTP/1.1

< HTTP/1.1 200 OK
< Content-Type: application/json

{"id":123,"item":"BOOK-42","qty":1}
~~~

This trace is an **expected instructional outcome**, not a log of an executed command. Notice **POST on the first hop** and **GET on the next hop**, along with the properly resolved relative Location.

### 13.3. Test GET receipt separately

~~~bash
curl -i 'http://localhost:8080/orders/123/receipt'
~~~

This GET only reads the record in the demo and does not create a new order. In authenticated systems, supply proper credentials; never expose a demo that returns orders for any ID as a production API.

### 13.4. Test submitting an invalid form

~~~bash
curl -i \
  --data-urlencode 'item=BOOK-42' \
  --data-urlencode 'qty=-3' \
  'http://localhost:8080/checkout'
~~~

The demo returns **400 Bad Request**, creates no order, and returns no 303. This illustrates that **PRG usually applies only when there is a valid result resource to read**, rather than always redirecting regardless of validation outcome.

### 13.5. Why is -I not an equivalent test?

~~~bash
curl -I 'http://localhost:8080/checkout'
~~~

**-I** usually sends **HEAD**, while the demo endpoint only accepts POST. It may return 405 or another result and **does not test POST/303/GET**.

### 13.6. Do not overuse -X POST when using -L

~~~bash
curl -L -v -X POST \
  --data-urlencode 'item=BOOK-42' \
  'http://localhost:8080/checkout'
~~~

**-X** forces a custom method in curl and can produce misleading traces when combined with redirects. When testing 303, use appropriate form-data flags **without -X**, and inspect the actual request line at each hop.

### 13.7. Limit redirect count

~~~bash
curl -L -v --max-redirs 3 \
  'http://localhost:8080/checkout'
~~~

With GET to a POST-only endpoint, the result may not be a redirect; the command primarily illustrates the hop-limit syntax. Real redirect chains can loop, so clients need hop/timeout limits rather than following infinitely.

### 13.8. PowerShell

In Windows PowerShell, call **curl.exe** to ensure you invoke the real curl CLI:

~~~powershell
curl.exe -L -v --data-urlencode 'item=BOOK-42' --data-urlencode 'qty=1' 'http://localhost:8080/checkout'
~~~

The snippets above using **\** for line continuation are for Bash-style shells. Do not paste that syntax verbatim into every terminal without adjustment.

## 14. Java HttpClient: Reading 303 Responses and Follow Policies

**java.net.http.HttpClient** can be configured either not to follow redirects or to follow them. The two modes clarify the difference between **the server returning 303** and **the client sending a GET request to Location**.

### 14.1. Disable automatic redirect following

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class Inspect303Demo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(5))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/checkout")
            )
            .timeout(Duration.ofSeconds(10))
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(
                "item=BOOK-42&qty=1"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Response URI: " + response.uri());
        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI target = response.uri().resolve(location);
                System.out.println("Raw Location: " + location);
                System.out.println("Target URI: " + target);
            });
    }
}
~~~

If the demo server returns 303, the code prints **status 303** and the resolved URI, **without automatically sending a new GET**. Running requires an actually running localhost server; this lesson does not assume the Java code has been executed.

### 14.2. Let HttpClient follow redirects

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;

public class Follow303Demo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/checkout")
            )
            .header("Content-Type",
                "application/x-www-form-urlencoded")
            .POST(HttpRequest.BodyPublishers.ofString(
                "item=BOOK-42&qty=1"
            ))
            .build();

        HttpResponse<String> response = client.send(
            request, HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());
        System.out.println("Body: " + response.body());

        response.previousResponse().ifPresent(previous -> {
            System.out.println(
                "Previous status: " + previous.statusCode()
            );
            System.out.println(
                "Previous URI: " + previous.uri()
            );
        });
    }
}
~~~

In Java HttpClient:

| Redirect policy | Purpose |
|---|---|
| **NEVER** | Do not follow Location automatically |
| **NORMAL** | Follow redirects per Java policy; do not follow **HTTPS → HTTP** automatically |
| **ALWAYS** | Broader policy; does not mean skipping all security checks |

In a successfully followed 303 demo, **response.uri()** can be the result GET URI and **previousResponse()** reports the prior 303 response. Which method the target server received should be verified via logs or handler tests rather than inferred from a final status alone.

### 14.3. Why doesn't URI.resolve() decide GET?

~~~java
URI original = URI.create(
    "https://shop.example.com/checkout"
);

URI receipt = original.resolve(
    "/orders/123/receipt"
);
~~~

The result is **https://shop.example.com/orders/123/receipt**, yet **resolve() only computes the URI**. **Status 303 and the redirect policy** determine whether the client makes a subsequent retrieval request.

### 14.4. Manual redirects in a backend must inspect every hop

If the application itself sends requests to Location after 303, it must:

1. Verify the response is **303** and Location is present/valid.
2. Resolve against the URI of the request that just received the response.
3. Choose an appropriate retrieval method; do not replay the previous request's POST body.
4. Check scheme, hostname, port, origin, and credentials per policy.
5. Limit redirect count, timeouts, and potential redirect loops.
6. If fetching untrusted URLs, guard against SSRF on **every connection target**, not just the initial URL.

### 14.5. Difference when a backend HTTP client sees 201

If an API returns **201 Created**, even with Location, a proper redirect engine does not treat it as a 303 response and auto-GET it. The client can read the 201 representation or intentionally issue GET via a separate decision per API contract.

## 15. Hop-by-Hop Error Analysis in PRG

A real-world PRG flow can fail even when the backend sent a syntactically valid **303** status.

### 15.1. Case study: POST succeeds, but GET receipt returns 404

~~~text
POST /checkout
  -> 303 Location: /orders/123/receipt
GET /orders/123/receipt
  -> 404 Not Found
~~~

Causes worth checking:

- Order **#123** was not actually saved/committed, or data is not yet available on a read replica.
- The path in Location is wrong, or a public prefix was stripped by the gateway.
- The ID in Location does not match the recorded order.
- The server intentionally returns 404 when the resource does not exist or is not allowed to be disclosed.
- The GET request hit an instance/host with out-of-sync state.

**303 does not guarantee the target GET returns 200**, yet if the system promised the receipt URI would be immediately readable, this is a contract bug to fix.

### 15.2. Case study: Refresh still creates duplicate orders

Trace:

~~~text
POST /checkout -> creates order #123 -> 303
GET /orders/123/receipt -> 200
Refresh -> GET /orders/123/receipt -> creates order #124 (!)
~~~

The bug is a **GET endpoint with side effects**. The result GET must be a retrieval operation, not create a new order. If there is a separate "confirm transaction" action, use an appropriate method and protocol instead of attaching it to GET.

### 15.3. Case study: user double-clicks and gets two orders

~~~text
POST /checkout (A) -> creates #123 -> 303 /orders/123/receipt
POST /checkout (B) -> creates #124 -> 303 /orders/124/receipt
~~~

PRG does not help because both A and B reached the server before the user read the result page. The fix must live in **server-side deduplication** and the business contract. Disabling the submit button in the browser only improves UX and does not guarantee protection against concurrency or retries.

### 15.4. Case study: user loses login state after 303

~~~text
POST https://shop.example.com/login
  -> 303 Location: https://account.example.net/dashboard
GET https://account.example.net/dashboard
  -> 401 Unauthorized
~~~

Inspect cookie Domain/Path/Secure/SameSite, authentication state, and sessions on the target origin. A host-only cookie from **shop.example.com** is not automatically sent to **account.example.net**.

### 15.5. Case study: fetch follows 303 successfully but page does not change

JavaScript using **fetch()** receives a final 200 response after the redirect, yet the URL in the address bar remains **/checkout**.

**This is not necessarily an HTTP bug.** Fetch is a network API: it does not navigate the document merely because of a 303 response. If the app wants to open the receipt page, it must perform controlled navigation or use form navigation.

### 15.6. Case study: 303 Location from an internal backend

~~~text
Browser: POST https://shop.example.com/v1/checkout
Proxy:   POST http://checkout-service:8080/checkout
Backend: 303 Location: http://checkout-service:8080/receipt/123
~~~

An Internet browser may not be able to resolve **checkout-service**. Construct Location per the **public URL contract**; if using forwarded metadata, trust only managed proxies and check path rewrites/prefixes.

### 15.7. Case study: loop between login and receipt

~~~text
POST /checkout
  -> 303 /orders/123/receipt
GET /orders/123/receipt
  -> 302 /login
GET /login
  -> 302 /orders/123/receipt
GET /orders/123/receipt
  -> ...
~~~

The bug is not only in the initial 303. The session may have expired, login middleware may be out of sync, cookies may be scoped out, or target page state may be wrong. Record **every status + Location + method + URL** until you isolate the cycle.

### 15.8. Case study: 200 from POST mistaken for 303

The backend returns **200 OK** with a body containing a receipt URL, yet the frontend treats it as an automatic redirect and waits for the browser to navigate. There is no HTTP mechanism that automatically navigates to a URL inside JSON just because it appears there. If you want PRG, return **303 + Location**, or design the frontend to navigate explicitly per API contract.

### 15.9. Symptom and evidence table

| Symptom | Possible cause | Evidence to gather |
|---|---|---|
| Refresh warns about form resubmission | POST returned HTML 200, never switched to GET | Network/history after submission |
| POST sent twice | Double-click, retry, network timeout | Request IDs, idempotency keys, transaction log |
| GET receipt returns 404 | Wrong URI, uncommitted data, missing prefix | Location, route, persistence logs |
| GET receipt returns 403 | User lacks permission to read | Authenticated principal and resource permissions |
| Login succeeds yet dashboard is 401 | Cookie/session wrong origin/Path | Set-Cookie, Cookie on GET, host/scheme |
| SPA URL does not update | fetch followed redirect in background | response.url, navigation code |
| Browser reports CORS | Cross-origin preflight/redirect blocked by policy | Origin, OPTIONS, CORS headers |
| Continuous loop | Login middleware, slash, HTTPS/proxy scheme | All hops and Locations |
| Receipt cached for wrong account | Misconfigured Cache-Control/cache key/auth | CDN/browser cache, Vary, auth |
| HTTP client stops at 303 | Auto-follow disabled or redirects disallowed | Client Redirect.NEVER/manual policy |
| Redirects to HTTP | Location built with wrong scheme | Public URL, forwarded proto, TLS termination |
| 405 after redirect | Client/route used incompatible method | Actual method at target |
| 303 response has no Location | No target URI reference | Raw response headers |
| 202 treated as finished | Asynchronous job still running | Job status contract |

### 15.10. Recommended investigation order

1. Record **method, target URI, Content-Type, and body shape** of the initial POST request (without logging sensitive data).
2. Verify whether the server **succeeded or failed** before returning 303.
3. Read **status 303 and raw Location** from the first response.
4. Resolve Location against the **public target URI of the POST request**.
5. Determine whether the client follows redirects; if so, check the **actual GET/HEAD method and headers** of the next request.
6. Check **status, representation, auth, and cache** of the target response.
7. If there are multiple 3xx responses, repeat with **each hop's base URI**, rather than reusing the first URL.
8. Verify whether Refresh or going back to the form spawns a new POST, and check idempotency if business logic requires it.

## 16. Design Checklist for 303/PRG in Real Applications

| Question | Answer needed |
|---|---|
| What change does POST perform? | Clearly defined create/update/order placement |
| When should 303 be returned? | After the appropriate processing/recording point per contract |
| Is there a resource to GET? | Receipt URI, status resource, or result |
| Is GET safe? | Does not re-execute write operations |
| Who may GET the result? | Proper resource-level authentication + authorization |
| Is Location a valid public URL? | Correct scheme/host/port/path/prefix/query |
| Can the result GET be stale? | Consistency/pending-state strategy |
| How are invalid forms handled? | 400/422 or appropriate view/form flow |
| How are duplicate POSTs prevented? | Proper idempotency, transactions, uniqueness |
| Are sessions/flash needed? | Only for temporary UI notices, not primary data storage |
| How are 303 and GET cached? | Cache-Control matched to data and privacy level |
| Browser form or SPA? | Distinguish document navigation vs. fetch response |
| Are there cross-origin redirects? | CORS, cookies, TLS, credentials verified |
| Are redirects bounded? | Hop cap, timeouts, loop avoidance |
| Which clients must be supported? | Browser, Java HttpClient, curl, mobile SDK, integrators |

**A generally suitable choice:** For web forms using browser navigation, a successful POST returns **303** to an authorized receipt GET; for pure APIs, returning **201 Created + Location + body** saves a round trip if the contract desires it. There is no requirement to apply PRG to every API.

## 17. Practice Exercises with Answers

Exercises are based on HTTP semantics and PRG flows. URLs under **example.com/example.net** are illustrative; unless stated otherwise, assume the client can follow redirects and is not blocked by policy.

### Exercise 1 — Recognizing 303

A server receives POST **/checkout** and returns **303 Location: /orders/123/receipt**. Does the 303 response already contain the final receipt page?

**Answer:** **Not necessarily.** 303 directs the client to another resource to obtain an indirect response. The client can issue GET or HEAD to Location; the subsequent response provides the target resource's representation.

### Exercise 2 — Why is it called Post/Redirect/Get?

State the three main steps of PRG.

**Answer:** **POST** processes the form → server returns **303 redirect** to another URI → client sends **GET** to read the result. An initial GET step to load the form may occur before these three steps.

### Exercise 3 — Refresh after PRG

The user arrived at **/orders/123/receipt** via 303 and GET. On Refresh, which method does the browser usually repeat?

**Answer:** **GET**, because the current page corresponds to the receipt GET's response. That is the advantage of PRG over returning HTML directly in the POST response.

### Exercise 4 — Does PRG prevent double-clicks?

A user clicks Submit twice before receiving 303, and the backend receives two POSTs. Does PRG guarantee only one order is created?

**Answer:** **No.** Backend idempotency/deduplication, transaction controls, and optionally UX protections like disabling the Submit button are needed.

### Exercise 5 — Comparing 303 and 201

An order-creation API succeeds. How does a **201 Created + Location** response differ from **303 See Other + Location**?

**Answer:** **201** announces a resource was created, can carry the representation directly, and **does not automatically ask to follow**. **303** directs the client to another resource to retrieve an indirect response.

### Exercise 6 — When to use 202?

A POST requests generating a background report taking several minutes. Can we say **303** always replaces **202 Accepted**?

**Answer:** **No.** 202 states the request was accepted but is not yet finished; 303 points to another resource to view. An API might use 202 with job status in the body or design a 303 flow to a status page, but must publish the contract clearly.

### Exercise 7 — 302 after POST

A browser receives **302 Location: /receipt** after POST and sends GET. Does 302 force every HTTP client to perform GET?

**Answer:** **No.** 301/302 allow user agents to convert POST to GET for historical compatibility, not as a universal guarantee. **303** explicitly states the intent to view another resource.

### Exercise 8 — 307 after POST

POST **/checkout** gets **307 Location: /receipt**; endpoint **/receipt** only supports GET. What is the problem?

**Answer:** If following 307, the client **keeps POST**, which can cause **405 Method Not Allowed** or wrong handling at the target. For viewing a receipt with GET, **303** is more appropriate.

### Exercise 9 — 308 is not PRG

The server wants to move a POST's URI to another endpoint and continue sending POST. Should 303 or 308 be used if the new URI is a permanent replacement?

**Answer:** **308 Permanent Redirect** expresses a permanent URI move and preserves the method when followed. **303** is for retrieving a result, not forwarding a POST body.

### Exercise 10 — Is 303 always GET?

A HEAD client receives **303 Location: /meta**. Is it accurate to say every 303 forces a follow-up GET?

**Answer:** **No.** In HTTP, the retrieval request after 303 can be **GET or HEAD** depending on context; clients may also choose not to follow redirects automatically.

### Exercise 11 — Body when POST → GET

A POST has body **item=BOOK-42&qty=1** and the client follows 303 with GET. Should the form body be reattached to GET?

**Answer:** **No.** The new GET request does not replay the prior POST's body in the PRG pattern. Content-specific headers must also be built for the new request.

### Exercise 12 — May the result GET create an order?

GET **/orders/123/receipt** reads the receipt and simultaneously creates another new order. Does that design fit PRG?

**Answer:** **No.** GET must be a safe retrieval method under HTTP semantics. If refreshing GET triggers a new business write operation, PRG fails to prevent duplicate side effects.

### Exercise 13 — Validation failure

The user enters **qty=-2**. Should an order be created and 303 returned to a success receipt just so every POST redirects?

**Answer:** **No.** The server must validate and return an error or form-correction info per contract, e.g., 400/422 or a form-redirect flow with proper error state. Never report false success.

### Exercise 14 — URI from root

Client POSTs **https://shop.example.com/checkout**, receiving **Location: /orders/123/receipt**. What is the target URL?

**Answer:** **https://shop.example.com/orders/123/receipt**. A reference starting with **/** uses the public request's scheme and authority and replaces the path from root.

### Exercise 15 — Relative URI

Client POSTs **https://shop.example.com/orders/new**, receiving **Location: 123/receipt**. Target URL?

**Answer:** **https://shop.example.com/orders/123/receipt**. The relative path replaces the final segment **new** relative to base directory **/orders/**.

### Exercise 16 — Trailing slash

With **Location: result**, compute the URI if the base is **https://shop.example.com/checkout** and if the base is **https://shop.example.com/checkout/**.

**Answer:** **https://shop.example.com/result** and **https://shop.example.com/checkout/result**, respectively. The trailing slash changes the base directory.

### Exercise 17 — Query-only Location

Base is **https://shop.example.com/checkout?coupon=ABC**, Location is **?step=receipt**. Resolved URI?

**Answer:** **https://shop.example.com/checkout?step=receipt**. The new query replaces the old query without automatically keeping **coupon=ABC**.

### Exercise 18 — Fragment inheritance

The user opens **https://shop.example.com/checkout#pay**, and the server returns 303 **Location: /receipt/123**. What can the post-redirect URL be on the client?

**Answer:** **https://shop.example.com/receipt/123#pay**, per fragment inheritance rules when a 3xx Location contains no fragment. Fragments are not automatically sent in the HTTP request target.

### Exercise 19 — Empty fragment

303 returns **Location: /receipt/123#**. Does the client inherit fragment **#pay** from the prior URL?

**Answer:** **No.** Location has an explicit empty fragment; the inheritance rule applies when no fragment is present.

### Exercise 20 — Switching origin with //

303 returns **Location: //receipts.example.net/123** for an HTTPS request. What is the target URI and what boundary changes?

**Answer:** Target is **https://receipts.example.net/123**. Host/origin can change, so TLS, cookies, credentials, and redirect policy must be evaluated.

### Exercise 21 — Upstream URI is not the base

Client POSTs **https://shop.example.com/v1/checkout**, gateway POSTs to **http://checkout-service:8080/checkout**, backend returns **Location: /receipt/123**. What URI does the client resolve to?

**Answer:** **https://shop.example.com/receipt/123**, not the internal hostname. The URI may lack the public prefix **/v1** if the gateway only exposes routes under that prefix.

### Exercise 22 — Flash attributes

After POST, the app wants to show "Order placed successfully" on the next GET. Can flash attributes serve as the sole storage for the entire order?

**Answer:** **Should not.** Flash is suitable only for temporary UI notices; the order must have proper data storage so GET/Refresh/Bookmark can still read it when needed.

### Exercise 23 — Cookies and origin

Login POST on **shop.example.com** returns 303 to **account.example.net**, and then GET reports not logged in. What could be the cause?

**Answer:** The cookie/session may be bound to the old host, or Path/Secure/SameSite may not match. Inspect **Set-Cookie** on the response and **Cookie** on the GET, plus how login state is shared across origins.

### Exercise 24 — Caching 303

Is it true that a 303 response can **never** be cached?

**Answer:** **No.** 303 can be cached when explicit freshness information is present and cache conditions are met. For PRG involving private data, choose an appropriate, typically more cautious cache policy.

### Exercise 25 — Result GET with personal data

GET **/orders/123/receipt** returns shipping details. Should **Cache-Control: public, max-age=86400** be set by default?

**Answer:** **No.** Authorization and a cache policy matching the privacy level—such as **private/no-store** when required by contract—are needed. Safe GET does not mean data may be publicly cached.

### Exercise 26 — CSRF

A website uses session cookies and POST **/checkout**. Is returning 303 after POST enough to prevent CSRF?

**Answer:** **Not yet.** CSRF can occur right at the POST before the 303 response. CSRF protection and proper authentication/authorization controls are required.

### Exercise 27 — Fetch follows redirect yet page URL does not change

An SPA uses **fetch("/checkout", {method:"POST"})**, the server returns 303, and fetch receives the receipt GET's JSON. Why does the address bar stay **/checkout**?

**Answer:** **fetch is a network request**, not automatic document navigation. The frontend must actively update the UI or navigate, or use traditional form navigation.

### Exercise 28 — Fetch manual and Location

In a browser, using **redirect: "manual"** and calling **response.headers.get("Location")**—is it guaranteed to read Location?

**Answer:** **No.** Manual redirects in browsers can yield **opaqueredirect**, not exposing Location to JavaScript like a backend HTTP client reading a raw response.

### Exercise 29 — Java HttpClient Redirect.NEVER

Java HttpClient configured with **Redirect.NEVER** receives 303 Location. Does it automatically issue GET?

**Answer:** **No.** It returns the 303 response to the application; code can read Location, check policy, and decide whether to issue another request.

### Exercise 30 — Designing a complete flow

You need an order form; refreshing the receipt page must not create an extra order, while also guarding against double-clicks and POST retries. Propose a minimal architecture.

**Answer:** Backend validates/authorizes POST, uses **idempotency or suitable deduplication**, records the order, and returns **303 Location** to the receipt GET URI once data state is consistent. GET only reads, checks permissions, and returns the representation with an appropriate cache policy. The browser follows 303 with GET, so refreshing GET creates no orders; duplicate POSTs are still detected/handled by the backend per contract.

## 18. Summary

~~~text
               GET /checkout
                    |
                    v
             200 HTML form
                    |
             User submits
                    |
                    v
              POST /checkout
             (form/body data)
                    |
           Validate + authorize
                    |
      +-------------+---------------+
      |                             |
   Invalid input               Valid processing
      |                             |
 400/422 or suitable        Save/record result
   form view                        |
                                    v
                        303 See Other
                        Location: /orders/123/receipt
                                  |
                         Does client follow?
                            /          \
                          Yes           No
                          |              |
                 GET/HEAD result    App handles 303
                          |
                          v
                    200/4xx/5xx...
                    per state
                          |
                    Refresh usually
                     repeats GET
~~~

**Five takeaways:**

1. **303 See Other is a directive to retrieve another resource**, normally via GET after POST; it is not an instruction to resend the POST body.
2. **PRG separates the write request from the result GET page**, so refreshing during normal browser navigation does not repeat the initial POST.
3. **PRG does not by itself prevent double-clicks, retries, or side effects in GET**. Explicit validation, transactions, idempotency, safe GET, and authorization are required.
4. **Location must match the public URL and resolve against the request target URI**, while accounting for cookies, sessions, caching, HTTPS, origins, CORS, and forwarded headers.
5. **Browser form navigation differs from fetch in SPAs.** Fetch can follow 303 at the network layer without updating the browser address bar or displayed page.

Choose statuses by target semantics: **201** when an API announces a resource was created, **202** when processing is not yet complete, **303** when the client should view another resource for an indirect response, and **307/308** when preserving the method while forwarding a request to another URI. When debugging, view **POST → 303 → GET** as a sequence of HTTP messages and inspect every hop.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): semantics of **303 See Other** (Section 15.4.4), **Location** field, GET/HEAD/POST, and related statuses.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): Cache-Control, freshness, Vary, and response reuse conditions.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, relative resolution, and fragments.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request line, status line, and HTTP message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): pseudo-headers and consistent HTTP semantics across versions.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser fetch, redirect policies, method/body, and CORS.
- [MDN — Redirections in HTTP](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect codes and use cases.
- [MDN — Fetch API](https://developer.mozilla.org/en-US/docs/Web/API/Fetch_API): differences between network fetch and browser navigation.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): redirect configuration.
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): URI.resolve and URI components.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): returning status and Location in Spring MVC.
- [Spring Framework — RedirectAttributes](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/web/servlet/mvc/support/RedirectAttributes.html): flash attributes in redirect view flows.
- [curl manual](https://curl.se/docs/manpage.html): **-L**, **-v**, **--max-redirs**, **--data-urlencode**.
