# Location, Retry-After, and Next-Step Guidance Information

After a client sends an HTTP request, the server does not always return final content immediately. It may indicate that a resource was created at a new URI, suggest the client access another location, ask the client to wait before retrying, or provide a link to check processing progress. This information is conveyed via **status codes and HTTP fields**; among them, `Location` and `Retry-After` are two fields very easily confused if you read headers while ignoring context.

This lesson belongs to the **HTTP Headers** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Along the request–response journey from URL, method, status code, headers, and body to protocol versions, caching, redirects, and transport errors, our goal is to answer: **What should the recipient do next? Where should it go? How long should it wait? Can the same request safely be resent?**

After this lesson, you will be able to:

- Explain `Location` as a URI reference interpreted by **status semantics**: redirects on many `3xx` codes and identifying a newly created resource on `201 Created`.
- Analyze `301`, `302`, `303`, `307`, and `308` redirects by their effect on HTTP method and request body.
- Explain that `Retry-After` can be **delay-seconds** or an **HTTP-date**, commonly paired with `503`, `429`, and certain redirects.
- Distinguish **retry**, **redirect**, and **polling asynchronous task progress**.
- Recognize additional guidance fields such as `Link`, `Allow`, `WWW-Authenticate`, and `Accept-Patch`.
- Safely handle URI resolution, credential forwarding, redirect caching, resending non-idempotent requests, and wait durations.
- Practice reading `Location` and `Retry-After` in Java 11+ without connecting to a live server.

## 1. Overview: “Where to Go” Differs from “How Long to Wait”

Consider two responses:

~~~http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

~~~

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Content-Length: 0

~~~

The first response says: **There is another URI worth accessing**; the client must read `303` semantics to decide how to construct the next request. The second response says: **The service is currently unavailable and suggests waiting 120 seconds**; it provides no replacement URI.

| Component | Question Answered | What It Does Not Automatically Prove |
|---|---|---|
| `Location` | “Where is the URI reference for the next target / new resource?” | Does not guarantee the target is safe, authorized, or always a redirect |
| `Retry-After` | “How long or until what time should I wait before the next action?” | Does not guarantee a retry will succeed or that the method is safe to resend |
| Status `3xx` | “Which redirect semantics apply?” | Does not dictate method switching without checking the exact code |
| Status `201` | “How was the resource created?” | Presence of `Location` does not mean a redirect |
| Status `429`/`503` | “Why wasn't the request served right now?” | Does not force the client to retry immediately or indefinitely |
| `Link` and other guidance fields | “What resource relations or capabilities can be discovered?” | Not automatically an HTTP redirect |

**Key rule:** Read **method + request URI + status code + headers** together. Never write logic like “whenever `Location` is present, GET immediately” or “whenever `Retry-After` is present, resend POST” without further checks.

## 2. `Location`: A URI Reference, Not Always an Absolute URL

Under HTTP Semantics, `Location` is a response field containing a **URI reference**. A URI reference can be an **absolute URI** or a **relative reference**, and how it is interpreted depends on the effective request URI and URI resolution rules.

### 2.1. Absolute URIs, Relative References, Absolute Paths, and Queries

Suppose the initial request targeted:

~~~text
https://api.example/v1/orders/17?view=detail
~~~

| `Location` Value | Resolved Target URI | Notes |
|---|---|---|
| `https://shop.example/orders/18` | `https://shop.example/orders/18` | Absolute URI; may cross origins |
| `/login` | `https://api.example/login` | Path starting with `/`, keeps base scheme and authority |
| `../orders/18` | `https://api.example/v1/orders/18` | Relative path, resolved against request URI position |
| `?view=summary` | `https://api.example/v1/orders/17?view=summary` | New query on the current path |
| `//accounts.example/login` | `https://accounts.example/login` | Network-path reference, keeps scheme while replacing authority |
| `#receipt` | `https://api.example/v1/orders/17?view=detail#receipt` | Fragment reference; fragments are not sent to servers in request targets |

In practice, clients should use a **standard URI parser/resolver** rather than string concatenation:

~~~text
newUrl = requestUrl + locationHeader
~~~

Naive concatenation can produce malformed URLs and mishandle `..`, queries, `#`, ports, or `//...` network-path references. Resolve first, then **validate the target URI** against client policy.

### 2.2. Status Determines the Meaning of Location

Two responses with the identical `Location` differ sharply:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

~~~

~~~http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

~~~

In `201 Created`, `Location` typically identifies the **primary newly created resource**. In `303 See Other`, `Location` directs the client to retrieve another resource's representation, usually via `GET`. You cannot treat the first response as a redirect merely because it also carries `Location`.

### 2.3. `Location` Is Not `Host`, `Content-Location`, or `Link`

| Field/Component | Role |
|---|---|
| Request target and `Host` / `:authority` | Identifies the target aimed at by the **current request** |
| `Location` | URI reference supplied by the response; semantics depend on status |
| `Content-Location` | URI associated with the transmitted **representation**, per representation metadata rules |
| `Link` | Links with explicit relation types, e.g., “next” or “prev”; not necessarily redirects |

Example:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html
Content-Location: /guides/7?lang=vi
~~~

`Content-Location` on a `200` does not instruct the client to redirect to that URI. By contrast:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/guides/7
Content-Length: 0

~~~

`Location` paired with `308` issues a permanent redirect with semantics that **do not automatically change the method**.

### 2.4. Fragments in Redirects

Fragments such as `#chapter-2` are handled on the user-agent side and are never sent as part of the request-target to an HTTP server. Under HTTP redirect rules, when `Location` in a `3xx` response **has no fragment**, the user agent handles it by inheriting the fragment from the original URI reference used to make the request, if any. Therefore, navigating to an anchored document does not necessarily lose the anchor just because the server returned `Location: /new-page`.

This is an implementation detail custom clients easily miss when rolling their own redirects. Let a standards-compliant URI/redirect handler manage fragments rather than stripping everything after `#`.

## 3. Redirect Matrix: `301`, `302`, `303`, `307`, and `308`

There is no single method-conversion rule across all redirects. In particular, `POST` can carry a body and cause state changes, so resending the same request versus switching to `GET` is a major distinction.

| Status | Meaning | Effect on Method When User Agent Auto-Follows |
|---|---|---|
| **`301 Moved Permanently`** | Resource URI has moved permanently | Due to historical compatibility, user agents **may** change `POST` to `GET` on auto-redirect |
| **`302 Found`** | Resource temporarily resides at another URI | Due to historical compatibility, user agents **may** change `POST` to `GET` |
| **`303 See Other`** | Retrieve a different representation at `Location` | User agent may issue a retrieval request (`GET` or `HEAD`) to the new URI instead of repeating the original POST action |
| **`307 Temporary Redirect`** | Temporary redirect | When auto-following, user agent **must not change the method** |
| **`308 Permanent Redirect`** | Permanent redirect | When auto-following, user agent **must not change the method** |

`301`/`302` does not mean “POST always turns into GET”; it is **permitted** compatibility behavior that varies by client. `307`/`308` preserves the method, yet **does not make resending POST automatically safe**. The body may need to be replayed verbatim, and the earlier action might already have caused side effects.

### 3.1. `303` in the POST/Redirect/GET Pattern

Client sends:

~~~http
POST /orders HTTP/1.1
Host: shop.example
Content-Type: application/json
Content-Length: 8

{"id":7}
~~~

Server processes and returns:

~~~http
HTTP/1.1 303 See Other
Location: /orders/7
Content-Length: 0

~~~

The client may switch to:

~~~http
GET /orders/7 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

Using `303` separates the **resource-creation command** from the **result-reading command**. This is commonly called *POST/Redirect/GET* in web applications. The client should not resend the JSON POST body on the target GET request.

`Content-Length: 8` in the request illustrates the exact eight ASCII bytes of `{"id":7}`. Although the example uses the same host, `Location` can switch hosts; in that case, trust boundaries must still be verified.

### 3.2. `307`: Changing Processing Location While Preserving Method

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://uploads.example/v2/objects
Content-Length: 0

~~~

If the original request was `POST /uploads`, a client automatically following `307` must preserve `POST` when constructing the new request. This differs from `303`, where the client switches to retrieval.

**Important:** This does not mean the client can always replay the body. A single-use streaming upload may not be rewindable. Use an HTTP client with explicit policies for body repeatability, redirect limits, new origins, and credentials; or handle redirects at the application layer rather than letting the library decide automatically.

### 3.3. `301` and `308`: Can Affect Caches and Long-Term Links

Permanent redirects indicate that the new URI should be used going forward per status semantics. `301` and `308` are cacheable by default under caching conditions, so a misconfigured redirect can **persist longer** than expected even after the server is fixed.

When migrating APIs:

- Use `308` if you want clients auto-redirecting to preserve the method, rather than relying on legacy `301` behavior.
- Define target URI, cache policies, and cutover windows explicitly.
- Verify whether clients support these statuses/redirects.
- Avoid `301`/`308` for endpoints whose target changes frequently.

### 3.4. Not Every `3xx` Means Follow Location as Above

- `300 Multiple Choices` can describe multiple candidate representations/targets; a `Location` may suggest a preferred option, yet selection rests with the client.
- `304 Not Modified` serves **conditional requests and caching**; it contains no response content and **is not a redirect to a new URI**.
- `305 Use Proxy` is deprecated; `306` is reserved. Do not design auto-redirect logic by guessing solely from `3xx` digits.

Therefore, naive code like `if (status / 100 == 3) follow(location)` is overly simplistic for a reliable HTTP client.

## 4. `201 Created` and `202 Accepted`: Resource Created or Work Pending?

### 4.1. `201 Created`: Resource Has Been Created

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Type: application/json
Content-Length: 9

{"id":42}
~~~

`201` indicates the request succeeded and led to resource creation. `Location` identifies the primary newly created resource when provided by the server. In the example, the JSON body is a representation of the result.

**No automatic redirect is required here.** An API client may record the new URI, store the order ID, or explicitly invoke `GET /orders/42` when needed. If an application wants a browser to navigate to an order-detail page, it can use an appropriate redirect response such as `303` rather than relying solely on `201`.

### 4.2. `202 Accepted`: Request Accepted, Not Yet Completed

For long-running tasks, an API might accept a request:

~~~http
POST /exports HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 2

{}
~~~

And return metadata for a job:

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
Content-Type: application/json

{"jobId":42,"state":"queued","statusUrl":"/jobs/42"}
~~~

This is an **API contract example**: the JSON body and `Location` describe an application-defined progress-checking endpoint; complete HTTP/1.1 response framing is omitted since neither `Content-Length` nor connection termination is shown. **`202` does not by default require clients to auto-follow `Location` or guarantee the task will complete.** Applications must document the polling URI, retention lifetime, job states, error conditions, and polling cadence.

A reasonable processing sequence per API contract:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    C->>A: POST /exports
    A-->>C: 202 + statusUrl: /jobs/42
    C->>A: GET /jobs/42
    A-->>C: 200 + state=running
    Note over C: Wait per policy/backoff
    C->>A: GET /jobs/42
    A-->>C: 200 + state=done + resultUrl
    C->>A: GET resultUrl
    A-->>C: 200 + file
~~~

**Distinguish clearly:** Polling a status URL is an **application API mechanism**; automatic HTTP redirection is behavior defined for `3xx` statuses. Never conflate the two workflows.

### 4.3. When Should Retry-After Be Paired with Asynchronous Status?

An API may suggest a wait interval in its own contract while a task is incomplete. However, `Retry-After` has explicitly specified semantics for responses such as `503` and redirects, extended by `429`; **do not treat `Retry-After` inside `202` as a universal automatic HTTP polling command**. If an API uses it to hint the next poll time, document that behavior and specify whether the client should call the status endpoint or resend the job-creation request.

Specifically, **never automatically re-POST `/exports` just upon receiving `202`**: the server may already have queued the job, and re-POSTing could create a duplicate export.

## 5. `Retry-After`: Delay Seconds or Absolute Timestamp

`Retry-After` is a response field stating how long the client should wait before issuing a follow-up request in context. It has **two value formats**:

~~~http
Retry-After: 120
~~~

~~~http
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
~~~

| Format | Syntax | Interpretation |
|---|---|---|
| **delay-seconds** | Non-negative decimal integer, e.g., `120` or `0` | Wait roughly that many **seconds after receiving the response** |
| **HTTP-date** | Standard HTTP date-time syntax, e.g., `Sun, 29 Nov 2026 09:05:00 GMT` | Wait until the stated timestamp, accounting for clocks and client policy |

`Retry-After: 120` means **120 seconds**, not 120 milliseconds; nor does it mean 120 retry attempts. Do not use `q=...` values or negative numbers like `-20` here.

**This is not a list of time options.** The comma in `Sun, 29 Nov ...` belongs to **HTTP-date** syntax. A parser using `split(",")` will break the date. Multiple conflicting `Retry-After` lines are not an excuse to “arbitrarily pick first/last”; handle ambiguous input with a safe policy.

### 5.1. The delay-seconds Format

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 60
Content-Length: 0

~~~

The client can infer that the server expects overload/maintenance to ease after about one minute. Meanwhile, the application may display a notice, schedule a re-check, or halt a workflow. **The server makes no guarantee** that a request after 60 seconds will succeed.

### 5.2. The HTTP-date Format

~~~http
HTTP/1.1 503 Service Unavailable
Date: Sun, 29 Nov 2026 09:00:00 GMT
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
Content-Length: 0

~~~

The server expects the client to wait until **09:05 GMT**. `Date` states when the response was originated; `Retry-After` states when to retry. The two fields are **not synonymous**.

If the client's clock differs significantly from the server's clock, computing wait time from HTTP-date requires care. A reliable client can combine receipt timestamp, `Date`, and capped time-limit policies rather than trusting an unverified date blindly.

If the `Retry-After` timestamp has already passed, the application may treat the wait interval as elapsed yet **need not retry immediately**: it must still account for rate limits, backoff, request method, load, attempt count, and system state.

### 5.3. Unusual Values

| Received Value | Assessment |
|---|---|
| `Retry-After: 0` | Valid delay value; does not mean immediate retry is advisable |
| `Retry-After: 15` | 15-second wait interval |
| `Retry-After: Sun, 29 Nov 2026 09:05:00 GMT` | HTTP-date format |
| `Retry-After: -1` | **Invalid**: delay-seconds must be non-negative |
| `Retry-After: 1.5` | **Invalid** under integer delay-seconds syntax |
| `Retry-After: tomorrow` | Not valid HTTP-date syntax |
| `Retry-After: 999999999999999999999` | Must handle integer overflow / policy caps; never schedule infinite timers |

Clients must validate syntax and enforce **internal caps** on delay, total attempts, deadlines, and input length. Never let an arbitrary header cause numeric overflow or put a process to sleep indefinitely.

## 6. Which Statuses Commonly Pair with `Retry-After`?

### 6.1. `503 Service Unavailable`: Temporarily Unable to Serve

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
Cache-Control: no-store
Content-Length: 0

~~~

`503` usually means the server cannot currently handle the request due to temporary overload or maintenance. `Retry-After` offers a hint on when the client **might** try again. A server can also return `503` without `Retry-After`; in that case, the client should back off per its own policy.

Do not equate `503` with a dropped TCP connection: this is an **HTTP response that was received**. A timeout or connection failure before receiving a response is a different situation where the client may not know whether the server processed the request.

### 6.2. `429 Too Many Requests`: Rate-Limited

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
~~~

`429` is defined by RFC 6585 to report that the client has sent too many requests in a given time window. The response **may** include `Retry-After` suggesting when to try again. Not every `429` includes this field.

Upon encountering `429`:

- Pause the calling rate causing overload or quota exhaustion.
- Honor valid `Retry-After` guidance alongside client rate-limit policies.
- Coalesce/back off similar requests instead of spawning parallel retry bursts.
- Check the API's quota/rate-limit contract; never assume waiting once grants unlimited quota.

### 6.3. `3xx`: Wait Before Following Redirect

HTTP also defines `Retry-After` in redirect responses to state the **minimum time the user agent is asked to wait before issuing the redirected request** per field semantics.

~~~http
HTTP/1.1 302 Found
Location: /maintenance-status
Retry-After: 45
Content-Length: 0

~~~

`Location` answers **where to go**; `Retry-After` answers **how long to wait before going**. The client must process redirect status, target URI, follow policy, and wait duration together; do not ignore `Location` and re-POST to the old URI simply because `Retry-After` was seen.

In practice, not every HTTP client automatically enforces every detail of `Retry-After` when following redirects. If waiting is an important business requirement, the application must explicitly control client-library behavior.

### 6.4. Other Statuses

Receiving a `408 Request Timeout`, a severed connection, or a `500` response **does not create an automatic Retry-After rule**. An application may have its own retry policy, yet must evaluate whether the request already caused side effects, whether the body can be replayed, and whether deadline remains.

`Retry-After` also **does not turn `202 Accepted` into 503/429**. If an API uses this field as a polling hint on `202`, document it explicitly in the application contract; avoid heuristics that resend the initial request.

## 7. Safe Retries: Method, Idempotency, Limits, and Backoff

A dangerous mistake is “whenever `503` or `429` arrives, resend the exact same request”. Resending is **not necessarily safe**, especially for state-changing requests.

### 7.1. Safe and Idempotent Are Not the Same Concept

| Method | Property Under HTTP Semantics | Impact on Retries |
|---|---|---|
| `GET` | Safe and idempotent | Usually safe to retry for reads, though limits and overload protection still apply |
| `HEAD` | Safe and idempotent | Usually safe to retry; expect no response content |
| `PUT` | Idempotent in **intended effect** | May be retried under certain conditions, yet check preconditions, payload, and implementation side effects |
| `DELETE` | Idempotent under HTTP semantics | Retries may change status `204`/`404`; does not mean identical responses |
| `POST` | Not idempotent by default | Risk of duplicate orders/payments/tasks |
| `PATCH` | Not idempotent by default | Depends on patch format and app contract; may cause repeated application |

**Idempotent** means multiple identical requests share the same *intended effect* as a single request, not “creates no logs, consumes no resources, or always returns the same status”. Never infer retryability solely from a method name if the application fails to uphold its semantics.

### 7.2. POST and Application Idempotency Keys

A payment or order-creation endpoint should support duplicate-prevention per contract, such as a client-generated idempotency key:

~~~http
POST /payments HTTP/1.1
Host: api.example
Idempotency-Key: order-2026-00042
Content-Type: application/json
~~~

This is an **API contract example**, not a guarantee that every server supports `Idempotency-Key` or shares identical rules. The server must validate the key, bind it to principal and payload, enforce expiration, persist processing state, and return consistent results on replay. Never let clients attach an arbitrary string and assume the request magically became idempotent.

If a client times out after POST, it may **not know whether the server created the resource**. The safe path is querying the outcome by transaction ID/idempotency key or reconciliation before deciding to resend.

### 7.3. Backoff, Jitter, and Deadlines

A mature client may combine:

1. Valid **`Retry-After`** from the server, if present.
2. **Exponential backoff**: increasing wait intervals on consecutive failures.
3. **Jitter**: adding controlled randomness so all clients do not retry simultaneously.
4. **Maximum attempts** and **overall deadline**: never retry forever.
5. **Concurrency limits**: prevent retries from multiplying traffic onto an overloaded server.
6. **Circuit breakers or load shedding**, if needed by the system.

Illustrative policy example:

~~~text
attempt = 1..4
clientBackoff = min(2^(attempt-1) seconds, 8 seconds)
serverHint = wait duration from valid Retry-After, if present
plannedWait = max(clientBackoff + jitter, serverHint)
if plannedWait exceeds deadline or application cap:
    stop retrying and return a controlled error
~~~

This is not a mandatory HTTP formula. Its aim is **not retrying earlier than the server hints** when the app chooses to honor hints, while enforcing client time budgets. If the server supplies a timestamp far in the future, the app can stop and surface an error rather than keeping a task stalled indefinitely.

## 8. Other Fields Guiding Next Actions

`Location` and `Retry-After` are not the only fields helping clients decide next actions. Several response fields describe **capabilities** or **relationships** for the client to act upon.

| Field | Common Context | Information Provided |
|---|---|---|
| `Link` | Pagination, docs, hypermedia APIs | URIs and link relations such as `next`, `prev`, `describedby` |
| `Allow` | `405 Method Not Allowed`, `OPTIONS` | Methods supported by the resource in context |
| `WWW-Authenticate` | `401 Unauthorized` | Authentication challenge; client needs matching credentials |
| `Proxy-Authenticate` | `407 Proxy Authentication Required` | Challenge from proxy rather than origin |
| `Accept-Patch` | PATCH capabilities | Patch document media types accepted by the resource |
| `Accept-Ranges` | Partial representation downloads | Range units supported by the server, e.g., `bytes` |
| `Content-Location` | Representation metadata | URI related to transmitted representation, **not automatically a redirect** |

### 8.1. `Link`: “There Is a Link”, Not “Redirect Immediately”

~~~http
HTTP/1.1 200 OK
Link: </products?page=3>; rel="next"
Link: </products?page=1>; rel="prev"
Content-Type: application/json
~~~

This response describes pagination links. The client may render “Next page” and “Previous page” controls; there is no redirect status, so **there is no default HTTP command to auto-follow `Link`**.

`Link` follows Web Linking (RFC 8288) syntax and relation types. Custom relation types carry meaning only within the API's contract/spec; never confuse `rel="next"` with `Location` on a `302`.

### 8.2. `Allow`: Which Methods Does the Endpoint Accept?

~~~http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
Content-Length: 0

~~~

`Allow` states which methods the resource supports at response time. The client can adjust how it interacts, yet **must never automatically turn a state-changing POST into GET** merely upon seeing `Allow: GET`. Business semantics and contracts still apply.

### 8.3. `WWW-Authenticate`: Authenticate Before Retrying

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="reports"
Content-Length: 0

~~~

Unlike `Retry-After`, `WWW-Authenticate` does not say “wait x seconds”; it issues a **challenge** for the client to provide credentials matching the scheme. Blindly repeating the exact unauthenticated request will only yield more `401`s. Obtain valid tokens and permissions rather than increasing retry counts.

### 8.4. Body Information Can Also Guide Next Steps

A `409 Conflict` response can return JSON error details linking to the conflicting resource. A `202 Accepted` can return `statusUrl`. A `429` response can include quota documentation in its body.

These instructions depend on **media type and application contract**. Parse `Content-Type`, inspect status/body, and never treat every URL inside JSON as an HTTP navigation command.

## 9. How Redirects and Retry-After Interact with Caching

### 9.1. Redirects Can Be Cached

`301 Moved Permanently` and `308 Permanent Redirect` have caching rules under HTTP semantics; in many cases they may even be heuristically cached if not otherwise constrained. A proxy or browser may continue using the remembered old target after server configuration changes.

Example:

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /api/v2/items
Cache-Control: max-age=600
Content-Length: 0

~~~

`Cache-Control: max-age=600` governs **response freshness while stored**; it **does not** tell the client to wait 600 seconds before following the redirect. To specify wait time before a redirect action in a valid context, the server uses `Retry-After`.

### 9.2. Retry-After Is Not Cache-Control

| Field | Question | Example |
|---|---|---|
| `Retry-After` | When should the client retry / follow the redirect? | `Retry-After: 60` |
| `Cache-Control: max-age=...` | How long is the response considered fresh under cache rules? | `Cache-Control: max-age=60` |
| `Expires` | Freshness expiration timestamp per cache rules | `Expires: ... GMT` |
| `Date` | Message origination timestamp | `Date: ... GMT` |
| `Age` | Estimated response age when served from cache | `Age: 30` |

A `503` response carrying `Retry-After: 60` **does not mean** caches should store that response for 60 seconds; storage must obey HTTP caching semantics and response directives.

### 9.3. Redirects and Vary

A service might pick a redirect target based on request fields such as `Accept-Language`, `Accept`, or other variant signals. If a redirect response **is cacheable** and target selection truly depended on a field, evaluate `Vary` accordingly.

Example:

~~~http
HTTP/1.1 302 Found
Location: /vi/help
Vary: Accept-Language
Cache-Control: private, max-age=60
Content-Length: 0

~~~

`Vary: Accept-Language` helps caches inspect the required request field when evaluating redirect reuse. Never use `Vary` in place of authentication/authorization, and never redirect one client to another client's private URL.

## 10. Safety When Handling Location: Open Redirects, SSRF, and Credentials

### 10.1. Server-Side Open Redirects

Suppose an endpoint constructs a response like:

~~~text
Location: <value from user-supplied next parameter>
~~~

If the application accepts any URI, an attacker can craft a login link that sends users to a phishing domain right after bouncing through a trusted domain. This risk is called an **open redirect**.

Mitigations:

1. Prefer validated **internal relative targets** or an explicit allowlist of permitted hosts/schemes.
2. Resolve and **canonicalize the URI** before enforcing policy. Catch `//attacker.example`, encoded paths, ports, fragments, and syntax tricks.
3. Never build absolute `Location` values from untrusted `Host` or `X-Forwarded-Host`; use a validated public base URI/canonical host.
4. Avoid putting credentials or tokens in redirect URIs; URLs leak into browser history, logs, and referrers.

### 10.2. SSRF When Backend HTTP Clients Auto-Follow Location

A backend service fetching an untrusted URL while automatically following redirects can be steered toward internal endpoints, loopback addresses, admin interfaces, or cloud metadata services, even when the initial URL looks like an external domain.

If an application truly needs to fetch external URLs:

- Validate **every target URI at every redirect hop** and restrict permitted schemes, ports, hostnames, and IP addresses.
- Block private networks, loopback, link-local, and admin targets per policy; account for DNS rebinding and actual resolved IPs at connect time.
- Cap redirect count, timeouts, response size, and total bandwidth.
- Never forward cookies, Bearer tokens, or proxy credentials to unauthorized new targets.
- Never allow HTTP redirects to switch to out-of-scope protocols.

Validating **only the initial URL** and assuming all subsequent `Location` values are safe is insufficient.

### 10.3. Cross-Origin Redirects and Authorization

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/payments
Content-Length: 0

~~~

If a client is sending `POST` with `Authorization: Bearer ...`, `307` requires preserving the method when auto-following yet **grants no permission to send the Bearer token to a different origin**. The client must enforce credential-protection policies; many HTTP libraries handle this safely by default on certain redirects, yet you must verify behavior for your specific library and version.

Redirecting from `https://` to `http://` degrades channel security; many clients block scheme downgrades during auto-redirects or require explicit policies. Never enable “follow every Location” for requests carrying sensitive data.

### 10.4. Redirect Loops and Missing Limits

Two routes can redirect in a cycle:

~~~text
/login  -> /signin
/signin -> /login
~~~

Clients need **maximum redirects**, loop detection where appropriate, and overall deadlines. Otherwise, one small request can turn into endless requests, exhausting sockets and flooding logs.

## 11. Java 11+: Parsing Location and Retry-After Without Network Calls

Java's HTTP client supports redirect policies, yet first let's examine how to parse headers and decide one step safely **in memory**. The example below performs no `send()` or server call:

~~~java
import java.net.URI;
import java.net.http.HttpHeaders;
import java.time.Duration;
import java.time.Instant;
import java.time.ZonedDateTime;
import java.time.format.DateTimeFormatter;
import java.util.List;
import java.util.Map;

public class NextStepHeadersDemo {
    private static final long MAX_WAIT_SECONDS = 3600;

    // Demonstrates Retry-After syntax, capped by application policy.
    static long retryWaitSeconds(String raw, Instant receivedAt) {
        String value = raw.trim();

        if (value.matches("[0-9]+")) {
            try {
                return Math.min(Long.parseLong(value), MAX_WAIT_SECONDS);
            } catch (NumberFormatException ex) {
                throw new IllegalArgumentException(
                    "Retry-After exceeds integer limits", ex);
            }
        }

        try {
            Instant deadline = ZonedDateTime.parse(
                value, DateTimeFormatter.RFC_1123_DATE_TIME
            ).toInstant();
            long seconds = Math.max(
                0, Duration.between(receivedAt, deadline).getSeconds());
            return Math.min(seconds, MAX_WAIT_SECONDS);
        } catch (RuntimeException ex) {
            throw new IllegalArgumentException(
                "Invalid Retry-After value", ex);
        }
    }

    public static void main(String[] args) {
        // Simulated 303 response containing a relative Location.
        URI requestUri = URI.create(
            "https://api.example/v1/orders/17");
        HttpHeaders redirectHeaders = HttpHeaders.of(
            Map.of("Location", List.of("../orders/18")),
            (name, value) -> true
        );

        String location = redirectHeaders
            .firstValue("location").orElseThrow();
        URI resolved = requestUri.resolve(location);
        System.out.println(resolved);
        // https://api.example/v1/orders/18

        // Simulated 503 response with both Retry-After forms.
        HttpHeaders busyHeaders = HttpHeaders.of(
            Map.of("Retry-After", List.of("120")),
            (name, value) -> true
        );
        Instant receivedAt = Instant.parse("2026-11-29T09:00:00Z");
        long delay = retryWaitSeconds(
            busyHeaders.firstValue("retry-after").orElseThrow(),
            receivedAt
        );
        System.out.println(delay); // 120 (seconds)

        long fromDate = retryWaitSeconds(
            "Sun, 29 Nov 2026 09:02:00 GMT", receivedAt);
        System.out.println(fromDate); // 120 (seconds)
    }
}
~~~

Explanation:

1. `requestUri.resolve(location)` **resolves syntax**, not target URI safety. You must validate scheme, host, port, origin, authorization, and redirect policy before issuing a new request.
2. `HttpHeaders.firstValue` matches field names case-insensitively; the `Location` value must still be parsed as a URI reference and never lowercased blindly.
3. `Retry-After` has **two distinct forms**; the code illustrates parsing a single valid value, not a full parser for duplicate/malformed headers.
4. `MAX_WAIT_SECONDS` is a **demo policy cap**. In real systems, if the server suggests waiting longer than your allowed deadline, **stop or notify the user** instead of retrying early just because you clamped the value to one hour.
5. For HTTP-dates, handle clock skew, cached/proxied responses, and legacy date formats if full RFC `HTTP-date` support is needed. `RFC_1123_DATE_TIME` fits IMF-fixdate examples.
6. The example makes no network calls, follows no redirects, and performs no sleeps. Retry decisions must combine **method, status, idempotency, and time budgets** alongside headers.

### 11.1. Java HttpClient Allows Configuring Redirect Policy

~~~java
import java.net.http.HttpClient;

HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
~~~

`NEVER` is useful when an application wants to validate `Location` and credentials itself before navigating to a new URI. Java also provides `NORMAL` and `ALWAYS` with differing redirect policies; pick appropriately and consult the docs for your JDK version. Never assume a library automatically enforces `Retry-After` for every status or can replay every request body.

## 12. Observability Tools and Debugging Workflow

### 12.1. Inspecting Raw Responses Before Following Redirects

Example commands for learning how to inspect, using an illustrative domain:

~~~bash
# Show status, headers, and body without auto-following Location.
curl -i https://api.example/old-path

# Fetch headers only via HEAD (note: HEAD differs from GET).
curl -I https://api.example/old-path

# Explicitly follow redirects while capping hop count.
curl --location --max-redirs 5 -i https://api.example/old-path
~~~

When debugging tokens, cookies, or sensitive bodies, **avoid uncontrolled verbose logs**. For `POST` or `PATCH` requests with side effects, never enable auto-follow/retry without understanding how the library changes methods or replays bodies.

### 12.2. When a Response “Lacks Expected Data”

Read in order:

1. **Original method and URL**: GET/POST/PUT? Which query, fragment, host, and scheme?
2. **Status code**: `201`, `202`, `301`, `302`, `303`, `307`, `308`, `429`, or `503`?
3. **`Location`**: what URI reference is given? What URI does it resolve to? Does it change origin or downgrade scheme?
4. **`Retry-After`**: delay-seconds or HTTP-date? Valid, within deadline, or clock-skewed?
5. **Expected client action**: follow redirect, GET new resource, poll status endpoint, retry original request, or stop?
6. **Credentials and body**: are `Authorization`/`Cookie` present? Is the body replayable? Has POST already caused side effects?
7. **Cache/proxy**: `Cache-Control`, `Vary`, cached redirects, or did a gateway rewrite `Location`?
8. **Limits**: max redirects, max attempts, rate limits, overall deadline, jitter, and abort conditions.

### 12.3. Symptom Table

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Client does not reach new URI despite `302` | Redirect following disabled or relative URI unhandled | Check status, `Location`, redirect policy, and URI resolution |
| POST turns into GET after redirect | `301`/`302` legacy compatibility or `303` | If method preservation is needed, check `307`/`308` and replayability |
| Upload fails after `307` | Non-rewindable streaming request body | Support repeatable bodies or handle redirects prior to upload |
| Infinite redirect loop | Two routes pointing to each other or proxy rewriting Location wrongly | Cap hops; inspect chain at every hop |
| API returns `201` yet client navigates unexpectedly | Treated `Location` as a redirect | `201` reports resource created; client decides separate GET step |
| `202` creates duplicate jobs | Client re-POSTed instead of polling status endpoint | Use status URL per contract, idempotency keys where suitable |
| `429` keeps hammering API | Ignored `Retry-After` or retried all requests immediately | Backoff/jitter, quota tracking, cap attempts and time |
| `503` has Retry-After timestamp in the past | Clock skew or stale cached response | Check `Date`, cache, receipt time, and policy |
| JSON/error parsing `Retry-After` | Split HTTP-date on commas | Parser must distinguish delta-seconds from HTTP-date |
| Token sent to unfamiliar domain | Unchecked cross-origin redirect | Validate each target URI; never forward credentials blindly |
| Backend hits unintended internal address | SSRF via redirect chain | Block forbidden targets after each redirect and at connect time |
| Cache keeps using stale redirect URI | `301`/`308` or freshness policy | Check cache, headers, and redirect invalidation |

## 13. Practical Exercises with Answers

### Exercise A — `Location` with `201`

~~~http
HTTP/1.1 201 Created
Location: /orders/42
Content-Length: 0

~~~

**Question:** Is the client forced to auto-redirect like on `302`?

**Solution:** No. `201` reports resource creation; `Location` identifies the primary created resource. The client may use that URI for a new request per application needs/contract, yet `201` is not a redirect status.

### Exercise B — POST Receiving `303`

~~~http
HTTP/1.1 303 See Other
Location: /orders/42
Content-Length: 0

~~~

**Question:** After a POST creates an order, which method should the client use to retrieve the result when following `303`?

**Solution:** Under the standard pattern, use **GET** to `/orders/42` to retrieve a representation of the outcome. Never resend the POST body to the new URI as a second order creation.

### Exercise C — POST Receiving `307`

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /v2/orders
Content-Length: 0

~~~

**Question:** May the client change POST to GET? Should it auto-follow when the body is a one-shot stream?

**Solution:** When auto-following `307`, **do not change the method**. Still, the client needs body-replay capability and policies to avoid duplicate side effects; with a one-shot stream, it may need to abort or redesign the flow.

### Exercise D — Relative URI

The request URI is `https://api.example/v1/orders/17`; the response contains:

~~~http
Location: ../orders/18
~~~

**Question:** What is the target URI after resolution?

**Solution:** `https://api.example/v1/orders/18`. Use standards-compliant URI resolution rather than naive string concatenation.

### Exercise E — Network-Path Reference

The original request used HTTPS and the response has:

~~~http
Location: //auth.example/login
~~~

**Question:** Can this be treated as same-origin because `https:` is omitted?

**Solution:** No. This URI reference inherits the `https` scheme yet changes the authority to `auth.example`. The new target is `https://auth.example/login`, which can be **cross-origin**; verify credentials and redirect policy.

### Exercise F — Numeric Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 90
Content-Length: 0

~~~

**Question:** What unit is 90? Does it guarantee the next call will succeed?

**Solution:** It is **90 seconds** after receiving the response, not milliseconds. It is a wait hint, not a guarantee that quota has been replenished or that the request will succeed.

### Exercise G — Date Retry-After Containing a Comma

~~~http
Retry-After: Sun, 29 Nov 2026 09:05:00 GMT
~~~

**Question:** Does `split(",")` produce two valid deadlines?

**Solution:** No. This is **one HTTP-date**; the comma sits inside date syntax. Parse the entire date, evaluating clock skew and deadlines.

### Exercise H — Location and Retry-After Present Together

~~~http
HTTP/1.1 302 Found
Location: /maintenance-status
Retry-After: 60
Content-Length: 0

~~~

**Question:** What is the client being instructed to do?

**Solution:** `Location` gives the redirect URI; `Retry-After` suggests waiting at least roughly one minute before issuing the redirected request per field semantics. Never repeat the original request while ignoring the redirect status.

### Exercise I — `202 Accepted` with statusUrl

API returns:

~~~http
HTTP/1.1 202 Accepted
Content-Type: application/json

{"statusUrl":"/jobs/42","state":"queued"}
~~~

**Question:** Should the client immediately re-POST `/exports` to check the job?

**Solution:** No. If the API contract supplies `statusUrl`, the client should **GET the status endpoint** per polling policy rather than creating a new job. `202` does not guarantee completion.

### Exercise J — `Link` vs. `Location`

~~~http
HTTP/1.1 200 OK
Link: </catalog?page=2>; rel="next"
Content-Type: application/json
~~~

**Question:** Is this an automatic HTTP redirect to page 2?

**Solution:** No. `Link` describes a “next” relation for client discovery or navigation UI; status `200` is not a redirect. Navigating to page 2 is an application-level decision.

### Exercise K — `Retry-After` with Payment POST

A client POSTs a payment command and times out; earlier in another session it saw `503 Retry-After: 10`.

**Question:** Should it automatically re-POST after 10 seconds?

**Solution:** No. A timeout leaves the client uncertain whether the operation occurred; `Retry-After` from another response does not authorize replaying POST. Use transaction IDs, an idempotency contract, or status queries before retrying.

### Exercise L — `Cache-Control` or `Retry-After`?

~~~http
HTTP/1.1 308 Permanent Redirect
Location: /v2/catalog
Cache-Control: max-age=600
Content-Length: 0

~~~

**Question:** Must the client wait 600 seconds before following the redirect?

**Solution:** No. `max-age=600` relates to **cache freshness**, not redirect delay. `Retry-After` carries wait-before-redirect semantics when used.

### Exercise M — Cross-Origin Redirect

A client holding a Bearer token for `https://api.example` receives:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://other.example/upload
Content-Length: 0

~~~

**Question:** Should it automatically copy `Authorization` and the POST body to the new origin?

**Solution:** Not automatically. `307` preserves the method when following, yet grants no authorization to expose tokens or bodies to another origin. Verify target URI, audience/token scope, body repeatability, and trust policy; aborting instead of following may be required.

### Exercise N — Is `304` a Redirect?

~~~http
HTTP/1.1 304 Not Modified
ETag: "guide-v3"
Cache-Control: max-age=60

~~~

**Question:** Since `304` is in the `3xx` group, should the client look for `Location` and navigate elsewhere?

**Solution:** No. `304` confirms cache conditions; it carries no content and **is not a redirect** like `302`/`307`. Client/cache updates or reuses the stored representation per HTTP rules.

## 14. Implementation Checklists for Client, Server, and Proxy

### 14.1. Client

1. Read status before interpreting `Location` or `Retry-After`.
2. Resolve `Location` via a standard URI parser; validate targets **at each hop** to prevent loops and cross-origin credential leaks.
3. Apply the method matrix for `301`/`302`/`303`/`307`/`308`; verify body replayability.
4. Distinguish delta-seconds from HTTP-date in `Retry-After`; validate syntax, clocks, and policy caps.
5. Retry only requests with proper safety/idempotency design.
6. Apply backoff, jitter, max attempts, and deadlines.
7. Never auto-poll a `202` `statusUrl` without knowing the API contract and job identification rules.

### 14.2. Server

1. Choose the right status: `201` to report resource creation, `202` for accepted yet incomplete work, `303` to direct to another representation, `307`/`308` when method preservation during redirects is required.
2. Emit syntactically valid `Location` URIs targeting verified destinations, preventing open redirects.
3. Use `Retry-After` only when timing is meaningful; values must be **non-negative integer seconds** or **valid HTTP-dates**.
4. Avoid misleading clients into thinking “retrying POST is harmless”; supply job status endpoints and idempotency contracts when needed.
5. Document rate limits, backoff, polling, and access rules for follow-up URIs clearly.
6. Configure appropriate `Cache-Control`/`Vary` for redirects and personalized responses.

### 14.3. Proxy/Gateway

1. Never rewrite `Location` into invalid syntax; if rewriting host/scheme, enforce trust boundaries and canonical public origin configs.
2. Never forward Bearer tokens/cookies to cross-origin redirect targets without authorization.
3. Keep method, status, and body handling consistent when translating HTTP/1.1 ↔ HTTP/2/3.
4. Never treat `Retry-After` as a response-caching instruction, and never ignore `Cache-Control` when caching redirects.
5. Monitor redirect chains, 429/503 bursts, and retry storms.

## 15. Summary and Reference Materials

Remember the three patterns:

~~~text
REDIRECT
Request A -> 303/307/308 + Location -> Request B (following method rules)

RETRY
Request A -> 429/503 + Retry-After -> wait per policy -> possibly retry A

ASYNC WORK
POST /jobs -> 202 + status URL per contract -> GET /jobs/{id} -> result
~~~

**`Location` answers “where to go?”, `Retry-After` answers “how long to wait?”, and status/method plus the application contract decide “whether to go or retry?”.** A safe client never acts automatically merely upon seeing a header; it must protect credentials, bound network activity, avoid duplicating side effects, and obey cache/redirect semantics.

Standards sources:

- [RFC 9110 — HTTP Semantics, Section 10.2.2: Location](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.2): URI-reference syntax and Location meaning.
- [RFC 9110 — Section 10.2.3: Retry-After](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.3): delay-seconds/HTTP-date formats and usage contexts.
- [RFC 9110 — Section 15.3: Successful 2xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3): `201 Created` and `202 Accepted`.
- [RFC 9110 — Section 15.4: Redirection 3xx](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4): `301`, `302`, `303`, `304`, `307`, and `308`.
- [RFC 9110 — Section 15.6.4: 503 Service Unavailable](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.4): retry hints during temporary unavailability.
- [RFC 6585 — Section 4: 429 Too Many Requests](https://www.rfc-editor.org/rfc/rfc6585.html#section-4): rate-limiting responses and Retry-After.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986.html): URI-reference syntax and relative reference resolution.
- [RFC 8288 — Web Linking](https://www.rfc-editor.org/rfc/rfc8288.html): `Link` and link relation types.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): caching redirects, `Cache-Control`, `Vary`, and freshness.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html), [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html), [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): framing, HTTP fields, and protocol versions.
