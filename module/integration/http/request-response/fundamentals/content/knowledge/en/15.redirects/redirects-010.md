# Choosing Between Automatic Redirect Following and Application-Controlled Decisions

An HTTP client sends:

~~~http
GET /catalog HTTP/1.1
Host: api.example.com
Accept: application/json
~~~

The server responds:

~~~http
HTTP/1.1 302 Found
Location: /v2/catalog
Content-Length: 0
~~~

If the client is configured for **automatic redirect following**, it can immediately send **GET /v2/catalog** and hand the final response to the application. Business code sees only the JSON, without manually reading status 302 or Location.

Yet when the same client sends:

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Authorization: Bearer <token>
Content-Type: application/json

{"orderId":"42","amount":100000}
~~~

and receives:

~~~http
HTTP/1.1 307 Temporary Redirect
Location: https://payments.partner.example.net/charge
~~~

following the redirect is **no longer purely a matter of convenience**. May the client resend the transaction body to the new host? May the token be reused? Is the body replayable? Did the first endpoint already execute side effects? If the application needs to audit, prompt for approval, or reject unfamiliar hosts, it must have authority to **decide before the next request is sent**.

That is the subject of **"Choosing Between Automatic Redirect Following and Application-Controlled Decisions"**, part of the **Redirects** chapter in the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. Across the HTTP request-response journey, this decision connects **URLs, methods, status codes, headers, bodies, HTTP versions, connections, caching, content negotiation, and transport errors** so client-server exchanges remain semantically accurate.

**Learning objectives**

- Distinguish **automatic follow**, **manual redirect handling**, and **reject/stop on redirect**.
- Understand how HTTP 3xx codes (**301/302/303/307/308**) affect the method, body, and URI of the follow-up request.
- Select policies based on **API type, sensitive data, origin, authentication, idempotency, replayability, and Location trust**.
- Know what is preserved or lost when a library auto-follows: intermediate statuses, Location, auth headers, final responses, cookies, caching, and error visibility.
- Build a **decision matrix**, redirect budget, and per-hop safety checks.
- Practice **Java HttpClient, browser Fetch, curl, and Spring MVC** under both strategies.
- Diagnose common failures such as **POST turning into GET, unreplayable bodies, leaked tokens, CORS blocks, HTTPS downgrades, and redirect loops**.

## 1. Three Ways to React to an HTTP Redirect

A 3xx response with Location provides **information about a target URI**. It does not force every user agent to emit a follow-up request automatically.

~~~text
                    HTTP response 3xx + Location
                                |
              +-----------------+-----------------+
              |                 |                 |
              v                 v                 v
         AUTO FOLLOW       MANUAL DECIDE      REJECT / STOP
              |                 |                 |
      Library checks     Application inspects Do not issue any
      policy and sends   response + target    request to target
      next request       before following     URI per policy
              |                 |                 |
              +-----------------+-----------------+
                                |
                                v
                     Final response or error
~~~

### 1.1. Automatic Follow

An HTTP client configured with auto-follow:

~~~text
Application                     HTTP client                 Server
    |                               |                         |
    | GET /old                      |                         |
    |------------------------------>| GET /old                |
    |                               |------------------------>|
    |                               | 302 Location: /new      |
    |                               |<------------------------|
    |                               | GET /new                |
    |                               |------------------------>|
    |                               | 200 JSON                |
    |                               |<------------------------|
    | HttpResponse(final=200)       |                         |
    |<------------------------------|                         |
~~~

The application typically receives the **final response**, though some libraries provide APIs to inspect redirect history or previous responses. Exact handling of **301/302, 307/308, authentication, and bodies** depends on the library and settings; auto-follow does not mean the client skips all security checks.

### 1.2. Application-Controlled Decision (Manual Handling)

The client disables auto-follow and the application:

1. Reads the **3xx status**, **Location**, and the URI of the request that received the response.
2. Resolves the URI reference into a **target URI**.
3. Validates **scheme, host, effective port, trust policy, credentials, method, and body**.
4. If valid, issues the next request; otherwise, **stops**, raises an error, or passes the response to the caller.

~~~text
GET /old -> HTTP 302 Location: /new
                    |
                    v
            Application decision
             /                \
            /                  \
       Follow /new         Do not follow
            |                  |
         GET /new        Return 302 / error
~~~

**Manual does not mean always following.** Its main value is the **right to refuse before sending a new request**.

### 1.3. Reject Every Redirect (redirect = error / never)

Some workflows require an endpoint to answer directly. For example, a client sends credentials to a **pinned API origin**; if the server unexpectedly returns 302 to a different hostname, the application can treat this as a **contract mismatch** or an incident to investigate.

~~~text
POST https://trusted.example.com/operation
    -> 302 Location: https://unrecognized.example.net/operation
    -> STOP: unexpected redirect target
~~~

The "do not follow" outcome can take the form of:

- Returning the raw 3xx HTTP response with Location for application handling.
- Throwing an exception or returning a client-side error.
- Reporting "redirect not permitted" under business policy.

**There is no mandatory HTTP status the client must synthesize** when it decides to stop. That behavior belongs to the library and application.

### 1.4. Quick Comparison

| Criterion | Automatic follow | Application-controlled | Reject redirects |
|---|---|---|---|
| Application code | Concise | More logic | Clear contract, minimal logic |
| Visibility into 3xx responses | Can be hidden; client-dependent | Full | Received directly or raises error |
| Inspect each Location before sending | Only via client-provided policies | Application controls directly | Unnecessary since not followed |
| Method/body | Library applies rules/status | Application must handle properly | No new request |
| Auth/cookies | Handled by library/cookie jar | Application needs clear policy | Not sent to target |
| Redirect loop/budget | Per library limits | Must bound manually | No follow chain forms |
| Maintenance cost | Usually low | Higher; requires thorough tests | Low |
| Use cases | Public doc GET / trusted APIs | Sensitive APIs, custom policy, SSRF risk | Pinned endpoints, signed operations |

### 1.5. Do Not Equate Auto-Follow With "Guaranteed to Reach 200"

~~~text
GET /old -> 301 /new
GET /new -> 401
~~~

Auto-follow can return **401**, not 200. Likewise, it can stop due to DNS/TLS failure, CORS, redirect loops, timeouts, non-replayable bodies, or policy rejection of the target URI.

## 2. HTTP Rules: Follow Only Appropriate Status Codes

Status codes to distinguish when implementing a redirect handler:

| HTTP status | Meaning in this lesson | Next-request behavior if followed |
|---|---|---|
| **301 Moved Permanently** | URI moved permanently | For POST, user agent **may** switch to GET |
| **302 Found** | URI moved temporarily | For POST, user agent **may** switch to GET |
| **303 See Other** | View another resource for indirect result | Usually issues retrieval **GET/HEAD** |
| **307 Temporary Redirect** | Temporary; preserve request method | **Must not change method** on auto-follow |
| **308 Permanent Redirect** | Permanent; preserve request method | **Must not change method** on auto-follow |
| **304 Not Modified** | Cache validation | **Not** a redirect to a new target |
| **300 Multiple Choices** | Multiple representation choices | Should not assume a single Location to follow |
| **201 Created** | Resource created, may include Location | **Not** a redirect merely because Location exists |
| **305/306** | Historical/deprecated/reserved codes | Do not use for normal redirect routing |

### 2.1. Status Code—Not Location Alone—Defines Semantics

Wrong:

~~~text
if response.headers.has("Location"):
    follow(Location)
~~~

Because:

~~~http
HTTP/1.1 201 Created
Location: /orders/42
~~~

is a resource-creation response, **not an instruction for the client to call GET /orders/42 automatically**.

Better:

~~~text
if status in {301,302,303,307,308}:
    decideWhetherToFollow()
else:
    handleResponseNormally()
~~~

This is the set **commonly encountered and supported in demos**, not a claim that every other HTTP 3xx code is meaningless.

### 2.2. POST Over 301/302 Can Become GET

~~~http
POST /orders HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"sku":"JAVA-42"}
~~~

If it receives:

~~~http
HTTP/1.1 302 Found
Location: /orders/new
~~~

a user agent may send:

~~~http
GET /orders/new HTTP/1.1
Host: api.example.com
~~~

**Never assume every library keeps POST across a 302.** If the target endpoint requires POST, the server should emit **307/308** depending on temporary vs. permanent intent, and the client must still consider body replay and policy.

### 2.3. 303 Is the Right Choice When the Application Wants a GET Result

~~~text
POST /orders
  -> server creates order #42
  -> 303 Location: /orders/42/receipt
GET /orders/42/receipt
  -> 200 OK
~~~

This is **Post/Redirect/Get (PRG)**. For browser navigation, automatically following 303 is typically desired. For backend clients, the application may still choose manual handling if it needs to record **303 and Location** as part of its workflow.

### 2.4. 307/308 Do Not Mean the Body Is Always Automatically Replayed

~~~text
POST /upload (2 GB stream)
  -> 307 Location: /upload-node-b
~~~

If the client follows, it must not change POST to GET. Yet **an already consumed stream may not be readable again**, causing auto-follow to stop or fail. Manual handling lets the application negotiate a fresh upload destination, reopen the appropriate file, or reject.

## 3. Making the Call: Automatic, Manual, or Reject?

There is no single redirect setting right for all applications. Analyze **how trustworthy the Location source is**, **the business impact of the request**, **payload replayability**, and **per-hop verification duties**.

### 3.1. Use-Case Decision Matrix

| Scenario | Suitable starting direction | Rationale / conditions |
|---|---|---|
| Loading a public GET page in a browser | **Auto-follow** | Browser manages URL, cookies, HTTPS, and redirect policies |
| Backend GET of docs from a same-trust-boundary API | **Bounded auto-follow** | Reduces boilerplate, still check origin, TLS, timeout, redirect budget |
| Crawler fetching user-supplied URLs | **Manual / per-hop inspection** | SSRF, DNS rebinding, schemes, ports, and IP ranges |
| GET to an API with a specific Bearer token/audience | **Manual or strict policy auto** | Never send tokens to external hosts |
| POST/PUT/PATCH carrying sensitive data | **Manual or reject unexpected redirect** | Block unintended replays, verify method/body/auth |
| POST ending in 303 to a receipt page | **Browser auto; backend per contract** | PRG usually wants GET, though backend might just capture Location |
| Large streaming upload | **Manual / negotiate target before upload** | One-shot streams may not replay; 307 can re-transmit large payloads |
| Presigned URL / signed HTTP request | **Usually manual check** | Signatures may depend on method, host, path, headers |
| Payment or order creation transaction | **Manual or tightly scoped policy** | Idempotency, audit, retries, business fees |
| Login/SSO/OIDC browser navigation | **Browser handles per protocol** | Redirects are part of the flow, still verify state/redirect_uri |
| Outbound backend webhook | **Usually reject or allowlist/manual** | Never send payload/secrets to out-of-contract hosts |
| API endpoint that "must never redirect" | **NEVER / error** | Any 3xx signals misdeployment or contract violation |
| Public GET HTTP→HTTPS cross-host redirect | **Can be auto** | Assess first-hop HTTP exposure, TLS, HSTS, and target URL |

**These choices are design guidelines, not mandatory HTTP rules.** A library with sufficient pre-redirect hooks/policies may auto-follow more safely than an untested homegrown redirect engine.

### 3.2. Five Questions Before Enabling Auto-Follow

1. **Can the target leave the trust boundary?** Location can alter hostname, scheme, or port.
2. **Does the request mutate state?** POST/PATCH/DELETE can trigger side effects or retry bugs.
3. **Are credentials or sensitive payloads involved?** Includes Authorization, Cookies, X-API-Key, tokens in queries.
4. **Can the body be safely replayed?** Strings/byte arrays differ from live streams or mutating files.
5. **Do you need to observe the 3xx and Location as a business result?** Such as obtaining an upload URL or handing off an approval flow.

If any answer changes **whether permission exists to send the next request**, consider manual handling or a library with an equivalent policy enforced **before** following.

### 3.3. Choosing Auto-Follow Does Not Mean Leaving Infinite Defaults

Auto-follow still requires:

- **Maximum hop count** or equivalent cap.
- **Connect/request timeouts**, total operation deadline, and retry budget.
- **Scheme/hostname/port policies** if the client supports them.
- **HTTPS downgrade prevention**.
- **Properly scoped cookie jar and authentication configuration**.
- **Real testing on the deployed client/version**.

If the library prevents application intervention **before** hitting an out-of-policy target, do not try to inspect at the **final response**: the data may already have been transmitted.

### 3.4. Manual Handling Also Carries Cost and Risk

Writing redirect logic yourself demands:

- Proper **method conversion** and body rules across 301/302/303/307/308.
- Resolving URI references against the **current hop's target URI**.
- Handling **cookies, authentication challenges, request headers, proxy connections**, and HTTP versions.
- Bounding loops, deadlines, and payload sizes.
- Defending against **SSRF, open redirects, credential leakage, and HTTPS downgrades**.
- Distinguishing DNS/TLS/timeout failures from final HTTP responses.

**Manual is not automatically safer** if code blindly copies all headers, skips IP checks, or increments counters endlessly. Its value lies in **providing a checkpoint to enforce the right policy**.

### 3.5. Hybrid Model: Auto for GET, Manual for Sensitive Requests

An application can maintain two clients:

~~~text
publicDocsClient:
  GET-only
  followRedirects = NORMAL / bounded
  allowlisted public docs hosts

sensitiveApiClient:
  no automatic redirects
  HTTPS only
  pin API origins / auth audiences
  manual decision on 3xx
  no transparent POST replay
~~~

Separating clients avoids loosening a single configuration across every endpoint. Do not inspect method alone, however; a **GET carrying Authorization** or a GET to an attacker-controlled URL can also be sensitive.

## 4. Location Must Be Resolved Before Deciding

**Location can be an absolute or relative URI.** Checking raw text as a plain string is not enough to know whether the target is same-origin, safe, or looping.

Suppose the initial request is:

~~~text
https://api.example.com/v1/orders/42?view=full
~~~

| Location received | Resolved URI | Policy significance |
|---|---|---|
| **/v2/orders/42** | https://api.example.com/v2/orders/42 | Same origin |
| **43** | https://api.example.com/v1/orders/43 | Same origin, relative path |
| **../43** | https://api.example.com/v1/43 | Dot segments removed |
| **?view=summary** | https://api.example.com/v1/orders/42?view=summary | Query replaced |
| **//files.example.net/upload** | https://files.example.net/upload | Changes host |
| **http://api.example.com/v2/orders/42** | http://api.example.com/v2/orders/42 | HTTPS→HTTP downgrade |
| **https://api.example.com:8443/v2/orders/42** | HTTPS port 8443 | Different port, different origin |
| **https://login.example.net/authorize** | https://login.example.net/authorize | Cross-origin, possibly an SSO flow |

### 4.1. Network-Path References Starting With //

~~~http
Location: //evil.example.net/receive
~~~

If the base request is HTTPS, the target becomes **https://evil.example.net/receive**. **Never treat a leading "/" as guaranteeing an internal path**; two leading slashes change the authority.

### 4.2. Userinfo and Flawed Host Checks

~~~text
https://trusted.example@untrusted.example/receive
~~~

The actual host is **untrusted.example**, while **trusted.example** is userinfo. A check like:

~~~text
target.startsWith("https://trusted.example")
~~~

is insecure. Use a URI parser and compare normalized **scheme/host/port** per library rules, never string prefix matching.

### 4.3. Each Hop Gets a New Base URI

~~~text
GET https://api.example.com/old
  -> 301 Location: https://docs.example.net/guides/
GET https://docs.example.net/guides/
  -> 302 Location: next
GET https://docs.example.net/guides/next
~~~

The **next** Location resolves against **https://docs.example.net/guides/** on the second hop, not the initial api.example.com URL.

### 4.4. Do Not Over-Normalize Paths and Queries

~~~text
/files/a%2Fb
/files/a/b

/search?a=1&b=2
/search?b=2&a=1

/docs
/docs/
~~~

These pairs **can differ semantically** depending on the router/server. Never automatically decode encoded slashes, sort query parameters, or strip trailing slashes to treat two targets as "identical." Policy checks should use URI parsers/contracts without mutating the URI about to be sent.

### 4.5. Fragments Do Not Enter the HTTP Request Target

~~~text
https://docs.example.com/old#install
 -> 301 Location: /new
https://docs.example.com/new#install
~~~

Under HTTP 3xx semantics, the initial fragment can be inherited when Location lacks a fragment component; fragments are not sent in the HTTP request target.

When redirecting cross-origin, the fragment can appear in the URL readable by scripts on the target page. **Never treat fragments as secret storage when a redirect target may lie outside the trust zone.**

### 4.6. Missing or Invalid Location

If a 307 response has no usable Location, the client cannot infer a new target. A manual policy can **return the 307 directly to the caller** or raise an error; auto-follow can also stop.

**Never guess a URI**, and never change POST to GET to "work around" a bad Location.

## 5. Cross-Origin, TLS, and Credential Scope

For HTTP(S), an origin is generally defined by **(scheme, hostname, effective port)**. When following a redirect changes origin, the HTTP client must build the new request according to the target URI and access boundaries.

| From | To | Same origin? |
|---|---|---|
| https://api.example.com/a | https://api.example.com/b | Yes |
| https://api.example.com/a | https://api.example.com:443/b | Yes |
| https://api.example.com/a | https://api.example.com:8443/b | No |
| https://api.example.com/a | https://auth.example.com/b | No |
| https://api.example.com/a | http://api.example.com/b | No |

### 5.1. Authorization / Bearer Tokens

~~~http
GET /private HTTP/1.1
Host: api.example.com
Authorization: Bearer <api-token>
~~~

After a 302 to **https://files.example.net/private**, you cannot assume the Authorization meant for api.example.com may be sent onward. Tokens may bind to an **audience/scope/tenant**, and forwarding them to a new host leaks credentials.

Some HTTP clients strip Authorization on cross-origin redirects; **exact behavior depends on implementation and how headers are attached**. A custom redirect engine must never copy headers indiscriminately.

### 5.2. Custom Secret Headers

~~~http
X-API-Key: <secret>
~~~

An HTTP library may not recognize X-API-Key as a credential needing removal. If an application copies all headers when following redirects, the key can reach an unauthorized host. Policies must cover **all sensitive headers**, not just Authorization.

### 5.3. Cookie Jars and SameSite

New cookies are normally selected based on the target URL:

- **Domain / host-only**: which hosts may receive the cookie.
- **Path**: which request paths match.
- **Secure**: requires a secure transport context per cookie policy.
- **SameSite**: tied to schemeful site and navigation/request context, not identical to same-origin.
- **HttpOnly**: blocks JavaScript from reading the cookie via protected APIs; does not stop browsers from sending matching cookies.

Never build a manual handler that copies a **Cookie** header from request A onto host B. Use a properly configured cookie jar or omit cookies when no contract exists.

### 5.4. HTTPS→HTTP Downgrade

~~~http
HTTP/1.1 302 Found
Location: http://api.example.com/private
~~~

If the initial request used HTTPS, this Location is a **downgrade** to HTTP, risking exposure or tampering of data/headers in transit. Browsers/HTTP clients may block it under HSTS, mixed-content policies, or client settings.

An application policy for sensitive data should **reject HTTPS→HTTP**; never treat "same hostname" as an excuse to ignore a scheme difference.

### 5.5. HTTP→HTTPS Does Not Retroactively Protect the Initial Request

If a client **POSTs a password over HTTP** and receives a 308 to HTTPS, the first request has already traveled without TLS. The subsequent redirect **cannot encrypt data already transmitted**.

The proper design is to **use an HTTPS URL from the start**, apply HSTS for browsers when appropriate, and verify the target's TLS certificate.

### 5.6. DNS, TLS, and Request Authority at the Target

A host-changing redirect can require a DNS lookup, new connection, TLS handshake, and certificate validation. HTTP/1.1 uses **Host**; HTTP/2/3 use pseudo-headers like **:scheme/:authority**. Do not copy the old Host/authority to another target.

A semantically valid new URI can still fail due to DNS, firewalls, certificates, or timeouts. **Those are transport/connection errors**, not guarantees broken by 3xx itself.

## 6. Replaying Request Bodies and Side Effects: The Deciding Factor for POST/PUT/PATCH

Automatically following a redirect is more than "resending the request line"; for **requests with content**, the client must know **whether the body can be recreated and validly sent again**.

### 6.1. Distinguishing Three Concepts

| Concept | Question it answers |
|---|---|
| **Replayable body** | Can the client supply the exact same content again for the new request? |
| **Idempotent method/operation** | Do multiple executions have the same *intended effect* as a single one? |
| **Exactly-once business effect** | Does the backend guarantee a single business outcome even when receiving multiple requests? |

**307/308 preserve the method if followed**, yet do not guarantee **body replayability, idempotency, or exactly-once semantics**.

### 6.2. String/Byte-Array Bodies

~~~text
POST /upload
Body: "hello" (5 bytes in memory)
  -> 307 Location: /upload-new

POST /upload-new
Body: "hello" (can be rebuilt)
~~~

For simple in-memory bodies, many clients can replay them. You must still check target origin, Content-Type, Authorization, content-dependent headers, and hop count.

### 6.3. File-Backed Bodies

~~~text
PUT /files/report.csv
BodyPublisher: reads file report.csv
  -> 308 Location: /archive/report.csv
~~~

An implementation can reopen the file to resend, yet doing so is valid only if:

- The file still exists, has not changed, and remains readable.
- The client/BodyPublisher supports replay.
- The target endpoint accepts the same method and content contract.
- Resending does not cause unintended side effects.

**Do not assume every file-backed publisher is always replayable across all libraries.**

### 6.4. Live / One-Shot Stream Bodies

~~~text
POST /video-stream
  -> chunks read live from camera
  -> 307 Location: /video-stream-b
~~~

Chunks already read may be **impossible to regenerate**. If a client auto-follows using an exhausted stream, the second request may be empty or fail. A correct client should **stop rather than silently switching POST to GET or sending a truncated payload**.

Thus, for streaming uploads, proactively negotiate the **upload target before sending** or use a suitable resumable protocol rather than forcing clients through a late 307.

### 6.5. Expect: 100-continue Helps, Without Guaranteeing Safety

~~~http
POST /upload HTTP/1.1
Host: files.example.com
Expect: 100-continue
Content-Type: application/octet-stream
Content-Length: 1000000
~~~

The client can wait for feedback before sending the full content. If the server returns 307 early, it **can reduce** bytes sent to the wrong place. Still, proxies/clients vary, or transmission may have begun, so this mechanism **does not guarantee replay is unnecessary**.

### 6.6. 307/308 Do Not Promise the Old Endpoint Performed No Work

~~~text
POST /payments
  -> server A wrote a record, yet the final response never reached the client
  -> client encounters retry/redirect or ambiguous state
~~~

Never treat receiving 307/308 as proof that zero side effects happened at the prior endpoint. Backends should emit redirects **before executing business actions** when designed for such flows; clients and backends still need proper deduplication mechanisms.

### 6.7. Idempotency-Key Is a Separate Contract

~~~http
POST /payments HTTP/1.1
Host: pay.example.com
Content-Type: application/json
Idempotency-Key: payment-42

{"amount":100000}
~~~

Some APIs define **Idempotency-Key** so the server recognizes retries/replays of the same operation. However, **a redirect status does not automatically activate idempotency-key handling**; all participating hosts/regions must share the right contract and storage/coordination.

**Do not recommend auto-following a payment POST merely because an Idempotency-Key exists.** You must examine where the token/key is accepted, whether server A could have committed, and timeout scenarios.

### 6.8. Retry vs. Redirect

| Mechanism | Trigger | New request URI |
|---|---|---|
| **Redirect** | 3xx response + Location | Resolved Location |
| **Retry** | Network error, timeout, or policy for certain responses | Usually the same URI; no Location needed |
| **Body replay** | Need to resend content due to redirect/retry | Content source must be reproducible |

A client may retry after following a redirect. If both retries and redirects have separate budgets without a **total deadline**, actual request volume can multiply quickly.

## 7. Signed Requests, Presigned URLs, and Webhooks: When Not to Follow Blindly

### 7.1. Signatures Can Depend on the Target URI

Suppose an application signs an HTTP request based on:

~~~text
signatureInput =
  method
  path
  query
  selected headers
  content digest
~~~

If Location changes:

~~~text
POST /v1/upload?part=1
  -> 307 Location: /v2/upload?part=1
~~~

the old signature may no longer validate at the new URI, even though method and body stay the same. A redirect handler should not **copy Authorization or signatures** and hope the destination server accepts them.

**Right approach:** Redirect only to targets permitted under the signing contract; if needed, construct a **new request and re-sign** with the appropriate key/algorithm, never applying secrets to an unauthorized origin.

### 7.2. Presigned Upload URLs

An upload service can return a **presigned URL** to the client:

~~~json
{
  "uploadUrl": "https://uploads.example.net/object/42?signature=...",
  "method": "PUT",
  "expiresInSeconds": 300
}
~~~

This is an **API-contract data response**, not an HTTP redirect just because it contains a URL. The client must send PUT directly to **uploadUrl** using the contracted headers and expiration window, after verifying source and target scope.

For large uploads, fetching an upload URL upfront can be safer and more efficient:

~~~text
POST /create-upload-session -> 200 JSON {uploadUrl}
PUT <uploadUrl> with body
~~~

instead of:

~~~text
PUT /upload-large-body -> 307 <new-host>
PUT <new-host> re-uploads the entire body
~~~

### 7.3. Do Not Leak Signed URLs Through Logs

A presigned URL can embed a signature/token in its query string. If Location or the JSON response is logged verbatim, anyone reading the logs could use that URL while valid.

Therefore, **manual redirect logging** requires redaction rather than dumping raw Locations with sensitive queries into general telemetry.

### 7.4. Outbound Webhooks

An application delivers a webhook:

~~~http
POST /events HTTP/1.1
Host: partner.example.net
X-Webhook-Signature: <signature>
Content-Type: application/json

{"event":"payment.completed"}
~~~

The partner responds 307 to another hostname. If the client auto-follows and resends the body/signature to the new host unchecked, it can:

- Expose payloads containing personal data.
- Send signatures and headers to an untrusted origin.
- Trigger duplicate retries/side effects if two endpoints process the event.
- Invalidate the signature if the canonical string changes host/path.

**Common design direction:** Send webhooks only to approved destinations; block unexpected redirects or handle manually against an allowlist contract.

### 7.5. Authentication Callbacks and Approval Flows

In SSO/OIDC or approval flows, a redirect URL may represent a **business result** that must be presented to the user or navigated in a browser. A backend auto-following to an HTML login page **does not equal completing authentication**.

For example:

~~~text
Backend calls protected API
  -> 302 Location: https://identity.example.net/login
Backend auto-follows
  -> 200 HTML login page
Backend expects JSON and fails to parse
~~~

The application should read status/Location, recognize **authentication required**, and execute the standard flow or return an appropriate 401/authorization URL to the caller. Do not copy API tokens onto identity URLs outside policy.

## 8. Protecting the Client: Redirect Budgets, Deadlines, and Response History

### 8.1. Bounding Hop Count

~~~text
GET /a -> 301 /b      [follow #1]
GET /b -> 302 /c      [follow #2]
GET /c -> 307 /d      [about to follow #3]
~~~

With a budget of **2 redirects**, the client does not send GET **/d**. It has sent **3 requests** and followed **2 redirects**; it may retain the unfollowed 307 response.

Some libraries throw an error upon hitting the limit; default counts and final response reporting vary. Never claim HTTP mandates **one fixed max-redirects number** for all clients.

### 8.2. Simple Loops vs. Chains Without Repeated URIs

~~~text
Loop: /a -> /b -> /a -> ...
No repeated URI: /next?n=1 -> /next?n=2 -> /next?n=3 -> ...
~~~

Visited-state detection catches A↔B cycles early. Yet ever-increasing queries require a **hop cap** or deadline. Using both beats relying on only one.

### 8.3. Seeing the Same URL Again Is Not Always a Loop

~~~text
POST /orders
  -> 303 Location: /orders
GET /orders
  -> 200 OK
~~~

The URL is identical, yet the method differs. Similarly, updated Set-Cookie or authorization state can make a second GET to the same URL return a different result.

Hence, a visited set keyed solely on URL can **stop falsely**. Account for method/relevant state, while maintaining a hard cap against overly long chains.

### 8.4. Timeouts, Payload Limits, and Retries

Even two redirects can be slow due to DNS/TLS/response latency. Control:

- **Connect timeout**.
- **Total request/operation deadline**.
- **Redirect hop cap**.
- **Response body size and header limits** per use case.
- **Retry count/backoff and overall budget**.
- **Streaming/replay policy**.

Never reset all budgets on each hop and claim the operation performed only a couple of HTTP requests.

### 8.5. Observing Redirect History

When auto-following, applications should check whether the library exposes:

- Final URI.
- Final status.
- Previous response chain / redirect history.
- Number of hops followed.
- Request method and URI at intermediate hops (if supported).
- Authentication, DNS, TLS, or body replay failures.

**A final 200 response does not prove a request was safe**: a client may have transmitted credentials/payloads to an out-of-policy origin before receiving 200. Safety checks must run **before each hop**, not merely in post-hoc audits.

## 9. Java HttpClient: Three Explicit Redirect Modes

Java's **java.net.http.HttpClient** provides **HttpClient.Redirect.NEVER, NORMAL, ALWAYS**. Applications can enable auto-follow where appropriate or set NEVER to inspect status/Location themselves.

| Java Redirect policy | Meaning |
|---|---|
| **NEVER** | Never auto-follow redirects |
| **NORMAL** | Auto-follow under Java policy, yet **never follow HTTPS→HTTP** |
| **ALWAYS** | Broader auto-follow policy than NORMAL, still bounded by library limits and checks |

Do not infer from the word **ALWAYS** that the library skips certificate validation, copies credentials to all hosts, or always replays one-shot streams. Exact behavior can depend on Java version, body publisher, auth settings, and request details.

### 9.1. Auto-Follow for a Simple GET

Assuming the Spring server shown later runs at **localhost:8080**, returning 302 from **/demo/get-start** to **/demo/get-result**:

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class AutoFollowGetDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NORMAL)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/get-start")
            )
            .timeout(Duration.ofSeconds(10))
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Final status: " + response.statusCode());
        System.out.println("Final URI: " + response.uri());
        System.out.println("Body: " + response.body());
        response.previousResponse().ifPresent(previous -> {
            System.out.println(
                "Previous status: " + previous.statusCode()
            );
            System.out.println("Previous URI: " + previous.uri());
        });
    }
}
~~~

Expected output when the demo server is running:

~~~text
Final status: 200
Final URI: http://localhost:8080/demo/get-result
Body: Catalog v2
Previous status: 302
Previous URI: http://localhost:8080/demo/get-start
~~~

This is **expected output**, not an actually executed command result. With **previousResponse()**, Java lets you inspect earlier responses in a successful auto-follow chain; this is post-send observability.

### 9.2. NEVER: Application Sees 302 Before Deciding

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class InspectRedirectDemo {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder(
                URI.create("http://localhost:8080/demo/get-start")
            )
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        HttpResponse<Void> response = client.send(
            request,
            HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Original URI: " + response.uri());

        response.headers()
            .firstValue("Location")
            .ifPresent(location -> {
                URI next = response.uri().resolve(location);
                System.out.println("Raw Location: " + location);
                System.out.println("Next URI: " + next);
            });
    }
}
~~~

When using **Redirect.NEVER**, the client **receives only 302** and sends no GET to **/demo/get-result**. **URI.resolve() does not follow**; it only computes the target URI for application evaluation.

### 9.3. When the Application Needs Status 303 and Location as a Result

Suppose a backend calls a report-generation API:

~~~http
POST /reports HTTP/1.1
Host: api.example.com
Content-Type: application/json

{"month":"2026-11"}
~~~

Receives:

~~~http
HTTP/1.1 303 See Other
Location: /reports/job-42
~~~

The application may want to **save the report URL**, update job state, or return the location to the frontend instead of issuing an immediate GET. In that case, **manual** preserves the 303 response as a business artifact.

However, never assume **303 always means "the job is finished."** Server contracts may use Location for a different retrieval resource; verify the API documentation.

### 9.4. BodyPublisher Determines Replayability

~~~java
HttpRequest request = HttpRequest.newBuilder(uri)
    .POST(HttpRequest.BodyPublishers.ofString("hello"))
    .build();
~~~

String-backed bodies are straightforward to recreate in examples. For a file:

~~~java
HttpRequest.BodyPublisher body =
    HttpRequest.BodyPublishers.ofFile(
        java.nio.file.Path.of("report.bin")
    );
~~~

Check that the file remains readable and unchanged upon redirection. With a live InputStream or single-use publisher, automatic replay can fail. **Manual handlers must never reuse an exhausted publisher blindly.**

### 9.5. Mind Authenticator, Authorization, and Custom Headers

A Java client may handle credentials via **Authenticator**, CookieHandler, or caller-supplied headers. Across origin changes, each credential source behaves differently; never assume sensitive headers like **X-API-Key** receive the same protection as Authorization.

For applications carrying secrets or untrusted URLs, use **NEVER + explicit policy** or a client library supporting destination validation **before the new request is dispatched**.

## 10. Writing a Bounded Manual Redirect Follower for GET-Only

A safe way to practice is starting with a **GET-only client** restricted to a predefined local origin. There is no need yet to handle POST replay, credentials, CORS, or arbitrary Internet origins.

The snippet below illustrates:

- **Redirect.NEVER** so each request takes **one hop**.
- Following common codes **301/302/303/307/308**.
- Parsing + resolving Location against the current URI.
- Blocking Locations outside **http://localhost:8080**.
- Stopping on **cycles** or exceeding **maxRedirects**.
- Returning the final response once no redirect remains.

~~~java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;

public class ManualBoundedGetDemo {
    private static final int MAX_REDIRECTS = 3;

    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
            .followRedirects(HttpClient.Redirect.NEVER)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        URI current = URI.create(
            "http://localhost:8080/demo/get-start"
        );
        Set<String> visited = new HashSet<>();
        int followed = 0;

        while (true) {
            requireLocalDemoUri(current);
            String key = "GET " + current.toASCIIString();
            if (!visited.add(key)) {
                throw new IllegalStateException(
                    "Repeated GET target: " + current
                );
            }

            HttpRequest req = HttpRequest.newBuilder(current)
                .timeout(Duration.ofSeconds(5))
                .GET()
                .build();

            HttpResponse<String> response = client.send(
                req, HttpResponse.BodyHandlers.ofString()
            );

            int status = response.statusCode();
            System.out.println(
                "GET " + current + " -> HTTP " + status
            );

            if (!isRedirect(status)) {
                System.out.println(
                    "Final body: " + response.body()
                );
                break;
            }

            String rawLocation = response.headers()
                .firstValue("Location").orElse(null);
            if (rawLocation == null) {
                System.out.println("Stop: no Location");
                break;
            }

            URI next = current.resolve(URI.create(rawLocation));
            requireLocalDemoUri(next);

            String nextKey = "GET " + next.toASCIIString();
            if (visited.contains(nextKey)) {
                System.out.println(
                    "Stop: next request repeats " + next
                );
                break;
            }

            if (followed >= MAX_REDIRECTS) {
                System.out.println("Stop: max redirects reached");
                break;
            }

            current = next;
            followed++;
        }

        System.out.println("Redirects followed: " + followed);
    }

    private static boolean isRedirect(int status) {
        return status == 301 || status == 302 ||
               status == 303 || status == 307 ||
               status == 308;
    }

    private static void requireLocalDemoUri(URI uri) {
        String scheme = uri.getScheme();
        String host = uri.getHost();

        if (scheme == null ||
            !"http".equalsIgnoreCase(scheme) ||
            host == null ||
            !"localhost".equals(host.toLowerCase(Locale.ROOT)) ||
            uri.getPort() != 8080 ||
            uri.getRawUserInfo() != null ||
            uri.getRawFragment() != null) {
            throw new IllegalArgumentException(
                "Only http://localhost:8080 without " +
                "userinfo/fragment is allowed: " + uri
            );
        }
    }
}
~~~

### 10.1. Why Validate Location Before Counting a Follow?

If a response points to an **out-of-policy URI**, the client must stop **before sending a new request**. A hop never dispatched should not be counted as "followed a redirect."

In the demo, the code validates the target first and increments **followed** only when preparing to move to the next request.

### 10.2. Why Is This Only a GET-Only Demo?

It is not a complete production redirect engine:

- Does not support POST→GET on 301/302/303 or body preservation on 307/308.
- Permits only the local demo; lacks Internet anti-SSRF DNS/IP validation.
- Has no credential management or custom cookie jar.
- Does not fully handle all URI/URL/browser fragment cases.
- Uses per-request timeouts without enforcing a **total chain deadline**.
- Visited key is only **GET + raw URI string**, risking false positives/negatives when state changes.
- Reads the response body as a String, unsuitable for large binary downloads.

**Never copy this example and merely swap localhost for a user-supplied URL to build an Internet proxy/fetcher.**

### 10.3. What Must Be Added for Manual POST Handling?

At minimum:

1. Status policy for 301/302/303/307/308.
2. Reproducible body source or error-reporting mechanism.
3. Checks for **idempotency, prior request outcome**, and whether user confirmation is required.
4. Content headers tailored to the new request.
5. Per-origin authentication/cookie policy.
6. Scheme, DNS/IP, port, hostname, TLS, and hop/deadline limits.
7. End-to-end tests hitting a **real target server**.

That is why you should use a well-tested HTTP library whenever it satisfies your security policy; **manual should not mean rewriting the entire HTTP stack**.

## 11. Browser Fetch: follow, error, and manual Differ from Java

In browsers, **fetch()** normally follows redirects per **WHATWG Fetch** rules and is additionally governed by **CORS, credentials mode, mixed-content policy, and streaming body rules**.

### 11.1. redirect: "follow"

~~~javascript
const response = await fetch("/demo/get-start", {
  method: "GET",
  redirect: "follow"
});

console.log(response.status);
console.log(response.url);
console.log(response.redirected);
console.log(await response.text());
~~~

If the web page shares an origin with the demo server and the endpoint returns 302 to **/demo/get-result**, the browser can auto-follow and JavaScript receives the final 200 response.

**This is a data fetch, not navigation.** The URL in the browser's address bar does not automatically change just because fetch() followed a redirect.

### 11.2. redirect: "error"

~~~javascript
try {
  await fetch("/demo/get-start", {
    redirect: "error"
  });
} catch (error) {
  console.error("Redirect rejected or fetch failed", error);
}
~~~

In this mode, encountering a redirect fails the fetch instead of following it. Useful when the app refuses to request a new Location.

However, **Fetch errors do not necessarily reveal status/Location details**; CORS, network, or redirect-policy failures can all surface as a rejected promise or network error from JavaScript's perspective.

### 11.3. redirect: "manual" and opaqueredirect

~~~javascript
const response = await fetch("/demo/get-start", {
  redirect: "manual"
});

console.log(response.type);     // May be "opaqueredirect"
console.log(response.status);   // Does not default to 302
console.log(response.headers.get("Location")); // May be null
~~~

In browsers, manual redirects are usually exposed as an **opaque-redirect filtered response**: JavaScript may be unable to read status 302 or the Location header, even though the wire response carried them. **This is a crucial difference from Java HttpClient Redirect.NEVER or curl without -L.**

Therefore, never build a browser flow assuming:

~~~javascript
// Error-prone assumption with browser Fetch:
const response = await fetch(url, { redirect: "manual" });
const nextUrl = response.headers.get("Location");
// nextUrl is not guaranteed to be readable!
~~~

If the frontend **needs to know the destination to display or confirm**, the backend API can return a **contracted JSON response**:

~~~json
{
  "nextAction": "openApprovalPage",
  "approvalUrl": "https://identity.example.net/authorize?..."
}
~~~

That is **returning data containing a URL**, not an automatic HTTP redirect. The frontend must still validate source/target and follow secure authorization flows.

### 11.4. response.redirected Is Post-Facto Information

~~~javascript
if (response.redirected) {
  console.log("Fetch went through a redirect");
}
~~~

This property appears **after** a redirect has already completed. If the goal is to **prevent a POST body from reaching an external host**, checking response.redirected then is **too late**: the subsequent request may already have been sent. Enforce redirect mode and security policies upfront.

### 11.5. Credentials Mode Does Not Clone Cookies Everywhere

~~~javascript
await fetch("https://api.example.com/data", {
  credentials: "include",
  redirect: "follow"
});
~~~

**credentials: "include"** does not mean the browser copies the initial origin's Cookies and Authorization onto any host in Location. The browser picks cookies based on target URL, cookie attributes, credential rules, and CORS/Fetch restrictions.

If the script attaches Authorization manually, a cross-origin redirect is further subject to Fetch's sensitive-header rules. Do not treat browser behavior as a universal contract for Java, curl, or Node clients.

### 11.6. CORS Can Block the Final Response

~~~text
Frontend: https://app.example.com
fetch:    https://api.example.net/data
          -> 302 https://cdn.example.org/data
          -> final response
~~~

A redirect valid at the HTTP level does not guarantee JavaScript can read the final response; **CORS preflight, Access-Control-Allow-Origin, credentials, and Fetch redirect policies** can block the flow.

The fact that a page can open the destination URL via top-level navigation does not prove cross-origin fetch() has read access.

### 11.7. Streaming Request Bodies

A POST body backed by a ReadableStream may not be automatically replayed by browsers upon 307/308. Fetch imposes constraints to avoid following when a body is unreplayable.

**Manual Fetch also does not allow JavaScript to bypass browser security boundaries.** If an app needs fine-grained upload control, design an API that issues upload targets before streaming starts.

### 11.8. Browser Navigation and Form Submissions

An HTML form:

~~~html
<form method="post" action="/orders">
  <button type="submit">Create Order</button>
</form>
~~~

can be navigated by the browser through **303 Location: /orders/42** to display the result page. This is browser navigation, distinct from JavaScript's data-oriented fetch().

If the application needs user confirmation before leaving for an external website, flow controls must be designed **before submission**, not by checking response.redirected after the browser has already navigated.

## 12. curl: Comparing No-Follow vs. Auto-Follow

curl is convenient for practice because it provides **--location/-L**, redirect caps, and verbose per-hop traces. The localhost examples below target the Spring demo in the next section.

### 12.1. Default Reads Only the First Response

~~~bash
curl -i -v 'http://localhost:8080/demo/get-start'
~~~

When the demo server is running, expected response:

~~~http
HTTP/1.1 302 Found
Location: /demo/get-result
~~~

Without **-L**, curl does not automatically issue a new GET to **/demo/get-result**. This is handy for **reading Location first**.

### 12.2. Bounded Auto-Follow

~~~bash
curl -L -v \
  --max-redirs 3 \
  --max-time 10 \
  'http://localhost:8080/demo/get-start'
~~~

Expect curl to traverse **302** and receive **Catalog v2** from the final GET endpoint. This is an **expected trace**, not an executed command result.

**--max-redirs 3** caps follows; **--max-time 10** caps duration per curl rules. Never raise limits to "fix" a server loop.

### 12.3. Inspect Redirect Count and Final URL

~~~bash
curl -L -sS \
  --max-redirs 3 \
  -o /dev/null \
  -w 'redirects=%{num_redirects} status=%{http_code} url=%{url_effective}\n' \
  'http://localhost:8080/demo/get-start'
~~~

Useful write-out variables to measure:

- **num_redirects**: number of redirects curl followed.
- **http_code**: status code available at the stopping point.
- **url_effective**: final effective URL.

If curl reports a DNS/TLS/redirect-limit error, check the **exit code**; do not inspect the final status alone and assume success.

### 12.4. Comparing POST Across 303 and 307

~~~bash
curl -L -v \
  --max-redirs 3 \
  --data-binary 'hello' \
  'http://localhost:8080/demo/post-303'
~~~

The demo returns 303 Location to a GET result. Per 303 rules, the next request is a **GET** retrieval (for a standard curl POST test); the POST body **hello** is not carried into GET.

~~~bash
curl -L -v \
  --max-redirs 3 \
  --data-binary 'hello' \
  'http://localhost:8080/demo/post-307'
~~~

The demo returns 307 to **/demo/echo-post**. With a small replayable body, the final endpoint is expected to receive **POST** with the content intact.

**Do not mechanically add -X POST to every test.** Forcing the method flag can alter how curl interacts with redirects and method selection; observe the actual request sent on each hop.

### 12.5. Restrict Which Schemes Are Followed

For a real HTTPS API:

~~~bash
curl -L -v \
  --max-redirs 4 \
  --proto-redir '=https' \
  'https://api.example.com/docs'
~~~

**--proto-redir '=https'** prevents following to disallowed schemes. It does **not convert an insecure initial HTTP request into HTTPS**, so start with HTTPS whenever credentials are present.

### 12.6. Be Careful Forwarding Credentials

Avoid:

~~~bash
curl -L --location-trusted \
  -H 'Authorization: Bearer REAL_SECRET' \
  'https://api.example.com/private'
~~~

as a quick fix for a 401 after a cross-host redirect. **--location-trusted** expands how curl forwards credentials across redirects and is appropriate only under an **explicit trust contract**.

Curl imposes certain restrictions on forwarding credentials across host changes per policy; however, **custom secret headers, how headers are provided, and curl versions** must still be tested. Never assume every manually added header is shielded.

### 12.7. TLS Certificates and -k

If the post-redirect target throws a certificate error, fix the certificate chain/hostname or trust store. **Never use -k/--insecure as a production fix** just to get past redirects.

### 12.8. PowerShell

~~~powershell
curl.exe -i -v 'http://localhost:8080/demo/get-start'
~~~

On Windows PowerShell, **curl.exe** explicitly invokes the curl CLI. Multi-line examples using **\** follow Bash-style syntax and must be adjusted in PowerShell.

## 13. Spring MVC: Test Server for GET, 303, and 307

The example uses **Java 17+, Spring Boot 3/Spring MVC** inside a web application with matching dependencies. It returns only demo responses and **writes no real data**.

~~~java
import java.net.URI;
import java.util.Map;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class RedirectDecisionDemoController {

    @GetMapping("/demo/get-start")
    public ResponseEntity<Void> getStart() {
        return ResponseEntity
            .status(HttpStatus.FOUND)
            .location(URI.create("/demo/get-result"))
            .build();
    }

    @GetMapping("/demo/get-result")
    public ResponseEntity<String> getResult() {
        return ResponseEntity.ok("Catalog v2");
    }

    @PostMapping("/demo/post-303")
    public ResponseEntity<Void> postThenGet() {
        // Assumes POST has been processed per contract.
        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .location(URI.create("/demo/post-result"))
            .build();
    }

    @GetMapping("/demo/post-result")
    public ResponseEntity<String> postResult() {
        return ResponseEntity.ok("POST result page");
    }

    @PostMapping("/demo/post-307")
    public ResponseEntity<Void> preservePost() {
        // No side effect processed; redirects POST to target.
        return ResponseEntity
            .status(HttpStatus.TEMPORARY_REDIRECT)
            .location(URI.create("/demo/echo-post"))
            .build();
    }

    @PostMapping("/demo/echo-post")
    public ResponseEntity<Map<String, Object>> echoPost(
        @RequestBody(required = false) byte[] body
    ) {
        byte[] received = body == null ? new byte[0] : body;
        return ResponseEntity.ok(
            Map.of(
                "methodReceived", "POST",
                "bytesReceived", received.length,
                "bodyUtf8", new String(
                    received, java.nio.charset.StandardCharsets.UTF_8
                )
            )
        );
    }
}
~~~

### 13.1. What Learners Should Observe

| Request | Initial response | Auto-follow if permitted | Manual/NEVER |
|---|---|---|---|
| GET /demo/get-start | 302 /demo/get-result | Follows GET and gets 200 | Receives 302, inspects Location |
| POST /demo/post-303 | 303 /demo/post-result | Usually GETs result | Receives 303, can store Location |
| POST /demo/post-307 | 307 /demo/echo-post | POST keeps method; body if replayable | Receives 307, evaluates replay first |

### 13.2. Environment Notes

- The demo assumes Spring runs at **http://localhost:8080**.
- It lacks CSRF, authentication, database, idempotency, or production payload limits.
- The echo endpoint converts the body as UTF-8 into a JSON response for illustration; **do not use this pattern for secrets or large binaries**.
- The Java/curl snippets above are **testing guides**, not claims of prior execution.
- For production, add request body limits, authorization, and explicit endpoint contracts.

### 13.3. Why Include Both 303 and 307 in the Lab?

Because when seeing **POST /demo/post-303** conclude with **GET /demo/post-result**, learners recognize the **expected semantics of 303**, not a library bug.

When seeing **POST /demo/post-307** conclude with **POST /demo/echo-post**, learners distinguish method preservation from merely receiving a final response. Both are redirects, yet they cannot replace one another in every workflow.

## 14. Designing a Redirect Decision Policy for Real Applications

You do not necessarily have to write an HTTP client from scratch. An application can introduce a **policy** layer between business code and the client library:

~~~text
Business workflow
       |
       v
HTTP client / redirect policy
       |
       v
Send one request
       |
       v
Response 3xx?
   /         \
  No         Yes
   |          |
   |          v
   |    Parse Location + URI resolution
   |          |
   |          v
   |    Destination policy / SSL / origin
   |          |
   |          v
   |    Method + body + credentials policy
   |          |
   |          v
   |    Redirect budget / deadline
   |          |
   |     +----+----+
   |     |         |
   |    Allow     Deny
   |     |         |
   |  Next req   Error/3xx for caller
   |     |
   +-----+
         |
         v
    Final result
~~~

### 14.1. Classifying Request Sensitivity

An organization might group requests into **three tiers**:

| Tier | Example | Policy suggestion |
|---|---|---|
| **Public read** | GET public documentation | Auto-follow with hop cap, HTTPS policy |
| **Authenticated read** | GET profile with Bearer token | Manual/hook verifying host, auth audience, cookie policy |
| **Sensitive write** | POST payment, secret upload, DELETE | Disable auto-follow by default; follow only per contract |

These tiers are an **application design choice**, not an official HTTP classification. A GET can still leak secrets via Authorization or query parameters, and a POST to a trusted endpoint can be safely auto-followed under a tight contract.

### 14.2. URI Allowlists Must Check Parsed Components

Insufficient:

~~~text
if location.contains("example.com"):
    allow()
~~~

Because:

~~~text
https://example.com.evil.example/receive
https://example.com@evil.example/receive
//evil.example/receive
~~~

can all defeat string matching. Parse the URL, normalize per standard, and validate at least:

- Allowed scheme, usually **https** for Internet APIs.
- Exact hostname or approved domain list.
- Effective port.
- Userinfo disallowed if unsupported by the contract.
- Valid path when URLs are constrained to a namespace.
- Actual connected IP address when fetching untrusted URLs server-side.

### 14.3. SSRF: Inspect Every Hop and Connected Address

~~~text
GET https://public.example.net/start
  -> 302 Location: http://127.0.0.1:8080/admin
~~~

If a backend fetches user-supplied URLs and follows automatically, this can enable **Server-Side Request Forgery (SSRF)**. Validating only the initial URL and enabling auto-follow is insufficient.

You must:

1. Resolve Location at each hop.
2. Validate scheme/hostname/port.
3. Enforce DNS/IP policy at the **actual connection**, covering DNS changes between check and connect.
4. Block loopback, private, link-local, and metadata services unless allowlisted.
5. Limit redirects, time, and response size.
6. Never pass secrets or request bodies to unapproved origins.

**Manual handling at the Java layer does not automatically prevent DNS rebinding/races.** A public fetcher may require network-level egress controls or a transport layer capable of checking the resolved peer address.

### 14.4. Policy for HTTPS Downgrades

~~~text
Current: https://api.example.com/private
Location: http://api.example.com/private-v2
~~~

Even with the same hostname, this is a **different origin** and a downgrade. For sensitive data, the right response is usually **DENY**, surfacing a configuration error or security event. Never auto-follow simply because 301/302 looks "normal."

### 14.5. When Human Approval Is Required

An operation may redirect to a partner site where the user must consent, such as starting a login session or confirming a payment. The application can:

~~~text
API response -> approval required -> present approved URL
User explicitly navigates -> external service
Callback -> validate state -> continue
~~~

Never let the **backend auto-follow an HTML login page** and treat HTTP 200 as confirming a completed payment.

### 14.6. Manual Decision Pseudocode

~~~text
execute(request, maxRedirects, deadline):
    current = request
    followed = 0
    visitedStates = set()

    loop:
        checkDeadline(deadline)
        checkTargetPolicy(current.uri)

        if strongRepeatedState(current, visitedStates):
            stop("suspected redirect cycle")
        rememberState(current, visitedStates)

        response = sendOneRequestWithRedirectsDisabled(current)

        if status is not a followable redirect:
            return response

        rawLocation = response.headers["Location"]
        if missingOrInvalid(rawLocation):
            return response OR stop("invalid Location")

        nextUri = resolveUri(current.uri, rawLocation)
        checkTargetPolicy(nextUri)

        if followed >= maxRedirects:
            stop("redirect limit exceeded")

        nextMethod = chooseMethod(status, current.method)
        nextBody = chooseBody(status, current, nextMethod)
        if nextBody requires replay and cannotReplay:
            stop("body is not replayable")

        nextHeaders = rebuildHeadersFor(
            nextUri, nextMethod, nextBody, authPolicy, cookieJar
        )

        requireBusinessPermissionForReplay(current, nextUri)
        current = newRequest(
            nextUri, nextMethod, nextHeaders, nextBody
        )
        followed += 1
~~~

**This is educational pseudocode.** Functions like **chooseBody**, **checkTargetPolicy**, and **strongRepeatedState** do not automatically exist in Java/JDK. A production-grade handler must cover HTTP Semantics details, redirect history, authentication schemes, connection/framing, proxy policy, cancellation, and body publishers.

### 14.7. Auto-Follow Within a Predefined Boundary

If a library exposes hooks running **before redirect** to inspect URI/scheme/auth and request bodies, the application can use **policy-enforced auto-follow** without reimplementing a state machine. Choose manual handling only if hooks fall short or business logic explicitly needs to process 3xx.

### 14.8. Always Validate the Final Status After Following

Even when following is permitted, never assume the final response is successful:

~~~text
POST /orders -> 307 /v2/orders
POST /v2/orders -> 409 Conflict
~~~

The HTTP redirect chain ended, yet the business operation failed. Code must check **final status, response media type, body, and business outcomes**, not merely **response.redirected**.

## 15. Caching, Canonical URLs, and Gateway Routing

### 15.1. 301/308 Can Be Cached/Remembered

~~~http
HTTP/1.1 308 Permanent Redirect
Location: https://api-v2.example.com/orders
Cache-Control: public, max-age=3600
~~~

An eligible response can be cached for its freshness lifetime, and statuses like **301/308** can receive heuristic freshness under caching rules. This allows a stale Location to keep being used by clients or proxies after the origin updates its configuration.

For POST/authenticated requests, cacheability also depends on method, directives, and other conditions; **never infer that every 308 from a POST is publicly cached like a GET**.

### 15.2. 302/307 Can Still Be Cached With Appropriate Freshness

~~~http
HTTP/1.1 307 Temporary Redirect
Location: /region-b/orders
Cache-Control: private, max-age=60
~~~

Temporary describes the URI relationship, **not an absolute prohibition on caching**. When redirect targets depend on region health or sessions, cache TTL/Vary require accurate policies.

### 15.3. Manual Mode Does Not Automatically Bypass Caches

An HTTP client with auto-follow disabled can still receive a cached 3xx if an intermediary or local cache applies. **NEVER** means only not generating the follow-up request; it does not determine whether the redirect came from origin or cache.

To debug, distinguish **browser cache, CDN, gateway cache, and origin**.

### 15.4. Reverse Proxy Forwarding May Suit Better Than Redirects

~~~text
Client POST /uploads (1 GB)
      |
      v
Gateway selects appropriate upstream, forwards internally
      |
      v
Upload service handles request
~~~

Compare with:

~~~text
Client POST /uploads (1 GB)
      |
      v
Gateway returns 307 Location /uploads-b
      |
      v
Client resends 1 GB POST body
~~~

If the client cannot replay streams or payloads are huge, internal proxy forwarding or issuing upload URLs upfront warrants evaluation. Not every upstream switch should surface as an HTTP 3xx.

### 15.5. TLS Termination Can Cause HTTPS Redirect Loops

~~~text
Browser HTTPS -> Gateway TLS termination -> Backend HTTP
Backend sees upstream HTTP -> 308 HTTPS public URL
Browser repeats HTTPS -> Gateway -> Backend HTTP -> ...
~~~

This is the bug where the backend confuses **upstream scheme** with **public scheme**. Fix with trusted Forwarded/X-Forwarded-Proto headers or assign HTTPS enforcement to a single layer. Switching auto-follow to manual can help spot it, yet **does not fix the server bug**.

### 15.6. SSO and Content Negotiation

A JSON GET API may return 302 to an **HTML login page**. With auto-follow:

~~~text
GET /api/report
  Accept: application/json
  -> 302 Location: /login
GET /login
  -> 200 text/html
~~~

Application code expecting JSON fails to parse, even though the final status is **200**. Manual handling can spot the 302 and translate it into **authentication required** per contract.

Similarly, Locations selected via **Accept-Language**, cookies, or user identity may require **Vary** and proper caching rules; do not assume the same URL always redirects identically for every client.

### 15.7. 201/202 + Location Are Not Redirects

~~~http
HTTP/1.1 201 Created
Location: /reports/42
~~~

~~~http
HTTP/1.1 202 Accepted
Location: /jobs/42
Retry-After: 5
~~~

These responses may provide a URL for the client to **explicitly query status/resources** per API contract. Yet **201/202 do not turn into follow directives** just because Location is present.

For 202, progress-tracking rules are **API-specific conventions**; do not treat Retry-After + Location as one uniform polling workflow across all APIs.

### 15.8. Meta Refresh or JavaScript Navigation Is Not HTTP 3xx

An HTML page might contain:

~~~html
<meta http-equiv="refresh" content="0;url=/new">
~~~

or JavaScript-driven navigation. This is **client-side navigation**, not an HTTP 301/302/303/307/308 redirect response. Java HttpClient does not execute HTML/JavaScript even with HTTP auto-follow enabled.

When debugging, check whether the actual response is **200 HTML** or **3xx + Location**; the two mechanisms need different handling.

## 16. Diagnostics: Bugs From Picking Auto vs. Manual Wrongly

### 16.1. Common Symptoms and Causes

| Symptom | Likely cause | Investigation path |
|---|---|---|
| Code sees only 200, never 302 | Auto-follow consumed redirect | Inspect final URI, history, previousResponse |
| POST becomes GET at target | 301/302 or 303 under client policy | Check per-hop status, actual method at destination |
| 307/308 stalls during upload | Non-replayable body | Inspect publisher/stream/file source |
| Body empty after redirect | Manual client copied poorly or stream exhausted | Compare body bytes/content-type at target |
| Bearer token sent to external host | App copied Authorization improperly | Audit origin/credential policy per hop |
| Custom X-API-Key appears at new host | Custom header copied mechanically | Audit sensitive headers and client behavior |
| Final 200 yet JSON parse fails | Auto-followed to HTML login page | Check Content-Type and intermediate Location |
| Java NEVER never calls target URI | Expected redirect-disabled behavior | Read status/Location and decide whether to follow |
| Browser Fetch manual hides Location | Opaqueredirect filtered response | Use JSON/backend contract to expose targets |
| Fetch fails CORS after redirect | Cross-origin/preflight/credentials | Network trace, policies, CORS headers |
| GET 301 still hits old/bad URI | Cached permanent redirect | Check browser/CDN/proxy cache |
| HTTPS→HTTP gets blocked | Downgrade/HSTS/client policy | Fix target URL, never strip TLS |
| TLS hostname mismatch after Location | Certificate invalid for new host | Inspect TLS handshake/cert SAN |
| Max redirects exceeded | Loop or non-terminating chain | Log raw/resolved Location per hop |
| Login loops only in browser | Cookies/SameSite/session/callback state | Compare Cookie/Set-Cookie and auth flow |
| Initial URL valid, target hits internal IP | Redirect-chain SSRF | Check DNS/IP/host on every hop |
| 405 at target after 302 | POST converted to GET on POST-only route | Use proper status/contract |
| 409 after 307 | Business conflict, not a follow failure | Inspect final response, idempotency |
| HTTP health check returns 308 | HTTPS enforcement on wrong layer | Check gateway/backend/public scheme |
| Curl works while Java fails | Different client redirect/auth/TLS/body policy | Compare URL, headers, builds/versions |

### 16.2. Trace Example: 200 HTML Instead of JSON

~~~text
Hop 1
  GET https://api.example.com/orders
  Accept: application/json
  -> 302 Location: https://auth.example.net/login

Hop 2
  GET https://auth.example.net/login
  -> 200 OK
     Content-Type: text/html
~~~

An auto-follow client can return 200/HTML, breaking the JSON parser. If the application needs to handle login, **manual/redirect disabled** can fit better; never treat final 200 as proof the GET orders API succeeded.

### 16.3. Trace Example: POST Converted to GET

~~~text
Hop 1
  POST /v1/submit, body {"id":42}
  -> 302 Location: /v2/submit

Hop 2
  GET /v2/submit
  -> 405 Method Not Allowed
     Allow: POST
~~~

**Root cause:** 302 allows user agents to replace POST with GET for historical compatibility. If the server intends to preserve POST, emit 307/308 and ensure the new endpoint respects the same contract.

### 16.4. Trace Example: New Origin and Credentials

~~~text
Hop 1
  GET https://api.example.com/private
  Authorization: Bearer <api-token>
  -> 307 Location: https://files.example.net/private

Hop 2
  GET https://files.example.net/private
  Authorization: absent
  -> 401 Unauthorized
~~~

A client may drop Authorization because the origin changed. That can be **correct security behavior**. Issue a dedicated token for the file service if required by the API contract, rather than forcing the old api-token onward just to obtain 200.

### 16.5. Trace Example: 308 Pointing to the Same URL

~~~text
GET https://api.example.com/orders
  -> 308 Location: https://api.example.com/orders
  -> GET same URL
  -> 308 same Location
~~~

This is a self-redirect loop. Disabling auto-follow reveals the raw 308; fix the server/gateway rule rather than merely bumping maxRedirects.

### 16.6. Trace Example: Large Request Resent Repeatedly

~~~text
POST /upload-a (body 500 MB)
  -> 307 Location: /upload-b
POST /upload-b (body 500 MB)
  -> 307 Location: /upload-a
~~~

If the client auto-replays bodies, it can duplicate/re-transmit huge payloads. For upload flows, check **URI issuance**, conditions emitting 307, replay policies, and loops.

### 16.7. Log Informative Traces Without Leaking Secrets

A good diagnostic log:

~~~text
operationId  = op-42
hopIndex     = 1
method       = POST
target       = https://api.example.com/upload
status       = 307
locationRaw  = /upload-node-b
locationUri  = https://api.example.com/upload-node-b
originChange = false
bodyBytes    = 1024
authPolicy   = same-origin
followed     = true

hopIndex     = 2
method       = POST
target       = https://api.example.com/upload-node-b
status       = 201
followed     = false
~~~

Log **byte count, method, status, sanitized Location**, response source (cache/gateway/app), and timing. **Never log raw Authorization, Cookies, passwords, query tokens, or sensitive bodies.** If digests are needed to compare payloads, apply security controls to logs and test data.

### 16.8. Comparing Final Response vs. Response Chain

With auto-follow:

~~~text
finalUri=https://api.example.com/new
finalStatus=200
redirectHistory=[301 old->new]
~~~

With manual:

~~~text
status=301
Location=/new
decision=APPROVE
nextRequest=GET /new
~~~

**Do not treat logs from these two modes as equivalent**, because response history is captured **after** requests have been followed, whereas a manual decision log can show **targets rejected before sending**.

## 17. Testing Across Clients, Statuses, and Body Types

### 17.1. Minimal Test Matrix

| Test case | Initial state | What to observe in auto-follow | What to verify in manual |
|---|---|---|---|
| GET→302 same-origin | Unauthenticated GET | Follows to final GET URI | Reads 302 and resolves Location |
| GET→301 cross-host | Public GET | DNS/TLS, final URI | Hostname/port allowlist |
| GET→302 HTTPS→HTTP | HTTPS GET | Whether policy blocks it | Rejects downgrade |
| POST→303 | Form POST | GETs result without replaying POST | Decides GET or stores Location |
| POST→302 | JSON POST | Whether converted to GET | Status choice/contract |
| POST→307 | String POST | Keeps POST/body if followed | Body replay, auth policy |
| PUT→308 | File PUT | Keeps method, file readable | Contract and file source |
| POST→307 | One-shot stream | Stops/errors cleanly | Does not send empty body |
| GET→302 login HTML | GET Accept JSON | 200 HTML? Parse error? | Handles auth required |
| GET→302 external | GET with Bearer | Token kept or stripped? | Never copies token blindly |
| GET→301→302→200 | Multi-hop | Hop count, final URI | Base URI per hop |
| GET→302→same GET | Self-loop | Redirect limit/error | Cycle detection |
| GET→302 next?n+1 | Distinct URIs | Max hops | Hop cap/deadline |
| GET→302 private IP | Backend fetch | Any SSRF exposure? | IP/policy check per hop |
| GET→201 Location | Created response | Does not auto-GET | 201 handled per contract |
| GET→304 | Cache validation | Not followed like Location redirect | Not treated as target switch |

### 17.2. Verify Method at Target, Not Just Final HTTP Status

If a POST travels through a 307 and returns 200, still confirm the target endpoint received **POST with matching content**. Server echoes of method/byte counts or harness request logs are helpful here.

A final 200 does not prove:

- POST was preserved.
- All body bytes arrived intact.
- No credentials leaked.
- No side effect happened on an earlier hop.
- No extra retries occurred.

### 17.3. Verify Across Network and Application Layers

| Layer | What to verify |
|---|---|
| URI | Raw/resolved Location, path/query, fragment semantics |
| Connection | DNS, port, connection reuse, timeouts |
| TLS | Scheme, certificates, hostname validation |
| HTTP semantics | Status, method, body, headers |
| Authentication | 401 challenges, auth audience, cookies |
| Authorization | 403 or target resource policy |
| Browser | CORS, Fetch modes, cookies, navigation |
| Proxy | Forwarded headers, public host/prefix, cache |
| Business | Idempotency, transaction outcome, approval flow |

### 17.4. Also Test With Redirects Disabled

An integration test suite checking only final 200 under auto-follow can miss bad Locations or unintended 302→GET conversions. Where possible, inspect the **3xx response directly** to confirm:

~~~text
Status expected: 307
Location expected: /v2/upload
Expected next method: POST
Allowed origin: https://uploads.example.com
Body replay contract: yes
~~~

### 17.5. Test Caching and Permanent Redirects

For 301/308, verify whether browser/CDN caches retain Location after origin fixes. Manual clients do not override cache policies; compare responses with cache active and under authorized cache bypass.

### 17.6. Test Idempotency Under Network Failures

A payment may succeed while the response drops. The client retries or follows a redirect and retries at another target. Test **idempotency stores and business state**, not merely 3xx status behavior.

Run these tests in **sandbox/test environments**, never against live payment endpoints or with real personal data.

## 18. Checklist for Selecting a Policy in an HTTP Integration

### 18.1. Before Building the HTTP Client

- Identify the **official target URI** and API trust boundary.
- Classify request type: GET/HEAD retrieval, POST create/action, PUT/PATCH update, DELETE.
- Identify whether **credentials, signed headers, cookies, or sensitive request bodies** exist.
- Check if the API contract documents redirects.
- Determine if the backend/client needs **3xx/Location** as a business result.
- Verify HTTPS, TLS, and candidate hosts that could appear.

### 18.2. When Enabling Auto-Follow

- Pick an explicit redirect policy rather than relying on ambiguous defaults.
- Cap hops/timeouts and retries.
- Do not let the client auto-follow outside the trust boundary without pre-follow validation.
- Verify credentials and custom headers across redirect types.
- Test POST→GET and 307/308 body replay with integration tests.
- Inspect **final URI/status** and history if supported by the client.
- Handle 4xx/5xx, HTML logins, and DNS/TLS errors independently.

### 18.3. When Handling Manually

- Accept only redirect statuses **permitted by contract**.
- Parse/resolve Location using the current hop's request URI as base.
- Validate scheme, host, port, actual IP if needed, and TLS.
- Choose **method/body** accurately across 301/302/303/307/308.
- Rebuild headers, cookies, and authentication for the target.
- Never auto-replay one-shot streams or transactions lacking idempotency.
- Enforce **hop caps, cycle detection, and total deadlines**.
- Emit **secret-free** decision logs.

### 18.4. When Not Following

- Record **3xx status and sanitized Location** for debugging.
- If the contract forbids redirects, treat this as an integration or deployment error.
- Return informative errors to the caller without fabricating nonexistent network HTTP statuses.
- If the caller needs to proceed, pass the URI/next action via a **safe API contract**, without forwarding tokens or cookies indiscriminately.

### 18.5. A Quick Rule of Thumb

~~~text
Reading public data only, trusted URIs/hosts,
simple method/body, and no need to inspect 3xx?
    -> Bounded AUTO FOLLOW usually makes sense.

Does Location affect authorization to issue the next request?
Sensitive tokens/bodies, untrusted hosts,
signatures/idempotency/human approval?
    -> MANUAL or a library with pre-follow policies.

Does the contract demand one pinned endpoint
or treat any redirect as abnormal?
    -> NEVER/ERROR and treat 3xx as an error signal.
~~~

## 19. Practice Exercises With Answers

These exercises require **making decisions**, not just reciting status codes. In questions stating **"the client follows the redirect,"** assume policy allows following, Location is valid, and bodies are replayable where needed; exceptions are noted per prompt.

### Exercise 1 — Auto-Follow for GET

A client fetches public JSON from a trusted API. The API uses 302 to move **/v1/items** to **/v2/items** within the same origin; there are no credentials and no need to inspect intermediate responses. What default makes sense?

**Answer:** **Bounded auto-follow** is usually suitable. Still enforce max redirects, timeouts, TLS/host policies, final status checks, and Content-Type validation.

### Exercise 2 — API Needing Location

A report-creation API returns **303 Location: /reports/42**. The backend caller only wants to save the URI so the user can open it later. Should it auto-follow?

**Answer:** **Not necessarily.** Manual/NEVER lets the caller read 303 and Location and persist the target per contract without performing an immediate GET.

### Exercise 3 — Redirect as a Contract Error

An internal API specifies that **POST /settle** always returns 200/4xx and never redirects. Suddenly it returns 302. What should happen?

**Answer:** Choose **NEVER/error**, record the unexpected redirect, and inspect configuration. Do not auto-follow to another host just because the server emitted Location.

### Exercise 4 — 201 Created + Location

~~~http
HTTP/1.1 201 Created
Location: /orders/123
~~~

Should a generic redirect handler automatically GET **/orders/123**?

**Answer:** **No.** 201 is not a redirect; Location identifies the created resource per creation semantics. Issuing a GET, if any, is driven by the API contract.

### Exercise 5 — 202 Accepted + Location

An API returns 202 with Location **/jobs/42**. Can we conclude the client must auto-follow just like a 302?

**Answer:** **No.** This is an accepted response; polling/job-status checks, if needed, follow the API contract. Never treat every Location as a redirect.

### Exercise 6 — POST 302 Turning into GET

A JSON POST to **/v1/pay** receives 302 Location **/v2/pay**, the client auto-follows with GET, and receives 405. Did the client necessarily violate the standard?

**Answer:** **No.** 302 allows user agents to convert POST to GET for historical compatibility. If the server needs POST preserved, use 307/308 depending on temporary vs. permanent semantics.

### Exercise 7 — 303 and PRG

A server creates an order successfully and wants the browser to GET a receipt page. Use 303 or 307?

**Answer:** **303 See Other** for Post/Redirect/Get. 307 preserves POST, which could send POST to a GET-only receipt endpoint.

### Exercise 8 — 307 and Method

A POST to **/upload** gets **307 Location: /upload-new**. The client decides to follow yet switches to GET to avoid replaying the body. Is that appropriate?

**Answer:** **No.** 307 forbids silently changing the request method when following. If the body cannot be replayed, stop/report an error or redesign the upload flow.

### Exercise 9 — 308 and Permanence

A PUT endpoint moves permanently and must remain PUT. Which status is clearer: 301 or 308?

**Answer:** **308 Permanent Redirect**, because it forbids changing the method on auto-follow. Caching, migration, and body replay still need consideration.

### Exercise 10 — One-Shot Stream

A non-replayable streaming POST receives 307. Is auto-follow guaranteed to succeed?

**Answer:** **No.** An unreplayable stream can cause the client to stop or error. Status 307 only constrains the method if followed; it cannot regenerate lost content.

### Exercise 11 — Idempotency

A payment POST carrying an **Idempotency-Key** header receives 307 to another server. Can you guarantee payment never executes twice?

**Answer:** **No.** The key works only when the architecture has an idempotency contract, storage, and proper coordination. A redirect does not automatically ensure exactly-once execution.

### Exercise 12 — Signed Request

A request signed over method, path, and query receives a Location changing the path. Should the signature be copied verbatim during auto-follow?

**Answer:** **Not by default.** The signature may become invalid. Verify the target is permitted and re-sign per contract if appropriate; never apply secrets to external origins.

### Exercise 13 — Different Host

A GET carrying a Bearer token for **api.example.com** gets 302 to **files.example.net**. What failure can blind auto-follow cause?

**Answer:** It could leak the token if the client forwards credentials recklessly, or get 401 if credentials are stripped at the target. Check origin and auth audience/contract before sending.

### Exercise 14 — Custom X-API-Key

Why is checking only the **Authorization** header insufficient in a manual follower?

**Answer:** **X-API-Key**, **X-Signature**, or custom headers can also carry secrets. Copying all headers still risks leaking them to a new origin.

### Exercise 15 — Cookie Scope

A browser holds a host-only cookie for **shop.example.com**. After a 302 to **auth.example.net**, is that cookie sent automatically to the new host?

**Answer:** **No**, under standard host-only scope. Browsers pick cookies matching the target's Domain/Path/Secure/SameSite and active policies rather than cloning the old Cookie header.

### Exercise 16 — HTTPS Downgrade

A client sends a request to **https://api.example.com/private**, and Location shifts to **http://api.example.com/private-v2**. Is it safe because the hostname matches?

**Answer:** **No.** Different schemes mean different origins, and this is a downgrade. For credentials/sensitive data, reject it and fix the HTTPS target.

### Exercise 17 — Location Starting With //

Base is **https://api.example.com/v1/orders**, Location is **//untrusted.example.net/ingest**. What is the target URI?

**Answer:** **https://untrusted.example.net/ingest**. Leading **//** opens a network-path reference replacing authority; it is not an internal path.

### Exercise 18 — Userinfo Deceiving Prefix Checks

What is the real hostname in URI **https://trusted.example@other.example/path**?

**Answer:** **other.example**. **trusted.example** is userinfo; never use startsWith to verify origin.

### Exercise 19 — URI Resolution Across Multiple Hops

~~~text
GET https://example.com/old
  -> 302 Location: /a/
GET https://example.com/a/
  -> 302 Location: next
~~~

Where does the next request go?

**Answer:** **https://example.com/a/next**. Location on the second hop resolves against the second request's URI, not the initial URI.

### Exercise 20 — Fragments and Target URLs

A user agent navigates to **https://docs.example.com/old#guide**, and the server returns 301 Location **/new**. Which fragment can end up in the final URL?

**Answer:** **#guide** is inherited when Location lacks a fragment component per HTTP redirect semantics. Fragments are not transmitted in the HTTP request target.

### Exercise 21 — Java NEVER

Java HttpClient configured with **Redirect.NEVER** receives a 302 Location. Does it automatically send a new request to the target?

**Answer:** **No.** The application can inspect status and Location and decide itself. URI.resolve() computes the URI without sending any request.

### Exercise 22 — Java NORMAL

Java HttpClient using **Redirect.NORMAL** receives an HTTPS→HTTP redirect. Does it auto-follow the downgrade under NORMAL policy?

**Answer:** **No.** NORMAL does not follow redirects from HTTPS to HTTP. Other aspects like TLS, body replay, and credentials still need verification.

### Exercise 23 — Browser Fetch Manual

JavaScript in a browser calls **fetch(url, {redirect:"manual"})**. Can it reliably read response.headers.get("Location")?

**Answer:** **No.** Browser Fetch can return an **opaqueredirect filtered response**, hiding Location/status unlike Java HttpClient Redirect.NEVER.

### Exercise 24 — response.redirected

A script runs a fetch POST and checks **response.redirected** afterward to see if the body went to an unfamiliar host. Is that a pre-leak prevention measure?

**Answer:** **No.** This property is observed after Fetch has already processed redirects; the body may already have been sent. Enforce policies upfront via redirect mode and API design.

### Exercise 25 — curl Without -L

To view the raw 302 and Location from the demo server without following, which command should you use?

**Answer:**

~~~bash
curl -i -v 'http://localhost:8080/demo/get-start'
~~~

If the demo server is running, curl prints the initial 302 response. Omitting **-L** prevents automatic GET to /demo/get-result.

### Exercise 26 — curl Bounded to 3 Hops

To auto-follow GET in the demo while capping at three redirects with a timeout, what command works?

**Answer:**

~~~bash
curl -L -v \
  --max-redirs 3 \
  --max-time 10 \
  'http://localhost:8080/demo/get-start'
~~~

This caps curl for the transfer; it does not solve underlying server redirect loops.

### Exercise 27 — Redirect Loop A → B → A

A GET receives 301 from A to B, then 302 from B to A, repeating. Is raising maxRedirects enough to fix it?

**Answer:** **No.** Raising limits only sends more requests. Clients should detect cycles/cap hops, while servers/gateways must fix conflicting Location rules.

### Exercise 28 — Single-Hop SSRF

A backend fetches a user-provided URL and receives 302 to **http://127.0.0.1:8080/admin**. Is setting maxRedirects=5 sufficient protection?

**Answer:** **No.** Even a single hop to loopback can breach policy. Validate URLs and actual connected IPs at every hop—scheme/host/port—not merely redirect counts.

### Exercise 29 — 200 HTML After Redirect

A backend calls an API with **Accept: application/json**, auto-follows 302 to a login page, and gets **200 text/html**. Why does JSON parsing fail despite status 200?

**Answer:** The final response is login HTML, not a JSON API resource. Check redirect chains and Content-Type; manual handling can catch the 302 authentication flow earlier.

### Exercise 30 — Designing Policies for Three Applications

Pick the default strategy for:

~~~text
A. GET-only crawler whose initial URL comes from user input.
B. Browser form POST succeeds; server returns 303 to receipt.
C. Backend POSTs signed webhook with a secret header to a partner.
~~~

**Answer:**

- **A:** Manual or a client enforcing destination validation **before each hop**, protecting against SSRF/DNS rebinding with max redirects/timeouts. Never enable unrestricted auto-follow on untrusted URLs.
- **B:** Browser auto-follow of **303** to GET the receipt page is normally appropriate, subject to cookie/auth/navigation policies.
- **C:** Usually reject unexpected redirects or handle manually under an allowlist/signature/idempotency contract. Never copy payloads and secret headers unconditionally to new hostnames.

## 20. Summary

~~~text
                Send initial request
                         |
                         v
                  Receive response
                         |
               +---------+----------+
               |                    |
            Non-3xx        301/302/303/307/308
               |                    |
               v                    v
         Handle status       Redirect policy?
                             /      |       \
                            /       |        \
                          AUTO    MANUAL    ERROR/NEVER
                           |        |           |
                           |        v           |
                           | Resolve Location   |
                           |        |           |
                           | Check origin/TLS   |
                           | credentials/body   |
                           | business policy    |
                           |        |           |
                           +--------+           |
                                    |           |
                             Allow follow?      |
                               /      \         |
                             Yes       No       |
                              |        |        |
                      Send next req  Stop       |
                              |        |        |
                              v        v        v
                        Final response / 3xx / error
~~~

**Eight principles to remember:**

1. **Auto-follow** works when requests/targets are trusted and 3xx is not needed as a business result, yet still requires limits, TLS checks, and final-response validation.
2. **Manual handling** lets the application decide **before dispatching a new request**, crucial for untrusted URLs, credentials, signed requests, side effects, and streaming bodies.
3. **NEVER/error** is valid whenever an API contract forbids redirects or any URI outside a pinned endpoint is abnormal.
4. **Methods must match status:** 301/302 can switch POST→GET; 303 directs retrieval; 307/308 keep the method when followed. Body replay is a separate requirement.
5. **Location must be parsed/resolved against the current hop's URI** and checked for origin, scheme, host, effective port, path, and IP policy at every hop.
6. **Authorization, Cookies, API keys, and signatures must not be copied unconditionally** to new targets; auto-follow never implies all secrets stay safe.
7. **Browser Fetch manual differs from Java/curl manual:** opaqueredirect may hide Location from scripts; response.redirected is post-follow information.
8. **Redirects, retries, and caches are distinct mechanisms**; enforce hop caps, total deadlines, idempotency policies, and test real requests at the target.

Choosing a redirect policy is not just toggling a **followRedirects=true/false** flag. It decides **who holds authority to construct a new request from server-supplied Location data**, and with which **method, body, identity, credentials, and business impact**. A sound client preserves HTTP semantics without trading away security boundaries for the convenience of a final 200 response.

### References

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): 3xx, Location, method semantics, redirection, and authentication.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): cacheability, freshness, Vary, and cache keys for redirect responses.
- [RFC 3986 — URI Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): URI references, resolution, scheme/authority/path/query/fragment.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112): request-target, Host, header/message framing.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): :method/:scheme/:authority/:path and framing.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP semantics over QUIC.
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797): HSTS and HTTPS upgrades in browsers.
- [RFC 6265 — HTTP State Management Mechanism](https://www.rfc-editor.org/rfc/rfc6265): cookie scope and Secure/Path/Domain.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): redirect modes, opaque-redirect, credentials, CORS, and request bodies.
- [WHATWG URL Standard](https://url.spec.whatwg.org/): URL parser, origin, URL resolution.
- [MDN — HTTP redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): status differences and browser behavior.
- [MDN — Request.redirect](https://developer.mozilla.org/en-US/docs/Web/API/Request/redirect): follow, error, manual.
- [MDN — Response.redirected](https://developer.mozilla.org/en-US/docs/Web/API/Response/redirected): detecting redirected responses.
- [Java SE 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): NEVER/NORMAL/ALWAYS redirect policies.
- [Java SE 21 — HttpResponse](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpResponse.html): previousResponse(), uri(), statusCode().
- [Java SE 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): parsing and resolving URIs.
- [Spring Framework — ResponseEntity](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/http/ResponseEntity.html): returning explicit status/Location.
- [curl manual](https://curl.se/docs/manpage.html): --location, --max-redirs, --max-time, --proto-redir, --location-trusted.
