# Location and Addresses Related to Resources or Next Steps

When a server answers an HTTP request, sometimes the client should not stop at the status code and body. The response may supply **the address of a newly created resource**, **a target URI for a follow-up request**, or **a link to check job processing status**. The most important header in this group is `Location`, yet its meaning **depends on the status code** and cannot be conflated with every field containing a URL.

Two similar-looking examples carry distinct meanings:

- `POST /v1/orders` returns `201 Created` with `Location: /v1/orders/812`: this address identifies **the newly created order resource**. The client can save the URI for querying, yet it is **not a mandatory redirect command**.
- `GET /old-page` returns `308 Permanent Redirect` with `Location: /new-page`: this is the **target address for a redirected request**. The client can issue a new request there per redirect rules and security policies.

This lesson sits in the **HTTP Responses** chapter of module `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS`. We connect URLs, HTTP methods, statuses, headers, bodies, caching, redirects, and connection management to determine *which resource `Location` refers to, who should navigate there, and what must be checked before the next step*.

## 1. What Is Location? Read the Status Code Before Acting

`Location` is a **response header field** whose value is a **URI reference**: either an absolute URI or a relative reference. Its meaning is defined by the **semantics of the status code and request**.

```http
HTTP/1.1 201 Created
Location: /v1/orders/812
Content-Type: application/json
Connection: close

{"id":812,"state":"NEW"}
```

In this example, the server created a resource and pointed to its address. Distinguish each element:

| Information | Question answered |
|---|---|
| Request method + target URI | What action did the client request, and where? |
| `201 Created` | Action succeeded in creating a resource at the HTTP level |
| `Location: /v1/orders/812` | At which URI does the primary created resource reside? |
| `Content-Type: application/json` | Under which media type should the current body be interpreted? |
| `{"id":812,"state":"NEW"}` | What business values does the resource contain? |

The client does not have to immediately GET `/v1/orders/812` just because `Location` is present. If the body already contains all needed data, the client can use it; if it needs the latest state, it can GET per the API contract.

### 1.1. One Location Header, Different Meanings by Status

| Response status | Common meaning of `Location` | Appropriate action |
|---|---|---|
| `201 Created` | Identifies the **primary newly created resource** | Save the URI, query the resource when needed |
| `301 Moved Permanently` / `308 Permanent Redirect` | Permanent replacement URI | Consider updating links and executing redirect per method rules |
| `302 Found` / `307 Temporary Redirect` | Temporary target URI | May follow, but do not permanently replace the original URI |
| `303 See Other` | URI of **another resource to retrieve the outcome** | Perform a retrieval request like GET/HEAD; useful after POST |
| `300 Multiple Choices` | May indicate a preferred choice if server supplies `Location` | Handle based on client capability and user selection |
| `304 Not Modified` | **Not** a redirect despite being in `3xx` | Reuse/update cached copy; do not expect `Location` |
| `202 Accepted` | Some APIs use `Location` by **custom convention** for a job-monitoring URI | Treat as a status URL only when **specified by the API contract**; do not auto-redirect |

**A `Location` value alone is not enough to decide what to do.** For example, `204 No Content` is a bodyless success response; even if some header contains a URI, the client must not assume the server wants a redirect unless the status carries redirect semantics.

## 2. Location Syntax and Resolving Relative URIs

The `Location` header has the general form:

```http
Location: URI-reference
```

A response may use an **absolute URI**:

```http
HTTP/1.1 302 Found
Location: https://docs.example.test/manual/latest
Content-Length: 0

```

Or a **relative reference**:

```http
HTTP/1.1 302 Found
Location: ../latest
Content-Length: 0

```

The client must resolve relative references against the **request's target URI** to construct the target URI. Avoid ad-hoc string concatenation like `base + location`.

### 2.1. Common Reference Forms

Suppose the request's absolute target URI is `https://api.example.test/v1/orders/812`:

| `Location` value | Resolved URI |
|---|---|
| `https://api.example.test/v2/orders/812` | `https://api.example.test/v2/orders/812` |
| `/v2/orders/812` | `https://api.example.test/v2/orders/812` |
| `../orders/900` | `https://api.example.test/v1/orders/900` |
| `details` | `https://api.example.test/v1/orders/details` |
| `?view=summary` | `https://api.example.test/v1/orders/812?view=summary` |
| `//cdn.example.test/orders/812` | `https://cdn.example.test/orders/812` |

Note: the reference `details` resolves relative to the **directory of the current path**, not always appended onto the end of the path. If the server intends a child under `/v1/orders/812`, it usually must emit `/v1/orders/812/details` or another exact URI structure. **A trailing slash on the path** can change the resolution result.

Comparison:

```text
Base:     https://api.example.test/v1/jobs
Location: 123
Resolved: https://api.example.test/v1/123

Base:     https://api.example.test/v1/jobs/
Location: 123
Resolved: https://api.example.test/v1/jobs/123
```

Hence APIs should emit explicit paths such as `Location: /v1/jobs/123` to avoid ambiguity. Standard URI libraries should handle `..`, query strings, `/` segments, and percent-encoding.

### 2.2. Fragments in Redirects

A fragment is the part after `#`, such as `#examples` in a browser URI. Fragments are normally **not sent in the HTTP request target**; they are processed client-side by the user agent.

For `3xx` redirects, if `Location` **lacks a fragment**, the user agent handles the redirect by **inheriting the fragment of the original request's reference URI**, if any.

Example:

```text
User opens:     https://docs.example.test/old#examples
Server returns: 301 Moved Permanently
                Location: /new
Navigates to:   https://docs.example.test/new#examples
```

If `Location` carries a new fragment such as `/new#overview`, that specified fragment replaces the old one. When using standard URI libraries to implement custom redirect following, remember this HTTP rule: a plain `resolve()` call does not necessarily perform redirect fragment inheritance automatically.

Fragments are **not** a mechanism for a server to send secret parameters or server-side operations when issuing the next request.

## 3. 201 Created: Location Points to the Newly Created Resource

### 3.1. POST Order Creation Example

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 23

{"sku":"KB-42","qty":1}
```

Here, the JSON request body is 23 ASCII bytes. The server creates the order and returns:

```http
HTTP/1.1 201 Created
Location: /v1/orders/812
Content-Type: application/json
Content-Location: /v1/orders/812
Cache-Control: no-store
Connection: close

{"id":812,"sku":"KB-42","qty":1,"state":"PENDING_PAYMENT"}
```

Part-by-part meaning:

1. `201 Created`: the server fulfilled the resource-creation request under HTTP semantics.
2. `Location`: points to the URI of the **primary newly created resource**, here order 812.
3. `Content-Location` matches `Location`: in this case, the body carries the representation of the newly created resource.
4. `state: "PENDING_PAYMENT"`: the new order awaits payment; do not conclude it is paid.
5. `Cache-Control: no-store`: illustrative policy to avoid storing a sensitive response; not every 201 response requires this field.

Here, `Location` is a **resource-identifying reference**, not a command for the user agent to fire another GET, and **not** a 3xx redirect.

### 3.2. What If 201 Has No Location?

Under HTTP semantics, the primary created resource is identified by **`Location` if present**; if no `Location` is received, **the request's target URI** identifies that primary created resource.

This fits when the client creates or replaces a resource at the target URI itself:

```http
PUT /v1/profiles/42 HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 16

{"theme":"dark"}
```

If the resource did not previously exist and the server creates it, it may return:

```http
HTTP/1.1 201 Created
Content-Length: 0

```

When `Location` is absent, the request URI `/v1/profiles/42` is the URI identifying the primary created resource. By contrast, with `POST /v1/orders` creating a new collection member, returning `Location: /v1/orders/812` is much clearer for the client.

**Do not guess** a new identifier by arbitrarily scraping the body or fabricating a URI if the API contract requires `Location` and the server omitted it. When a response lacks required details, handle it as a contract error or use the lookup mechanism published by the API.

### 3.3. 201, 200, and 202 Are Not Equivalent

| Status | Typical state expressed | Role of a related URI |
|---|---|---|
| `201 Created` | Resource was created | `Location` identifies the primary newly created resource |
| `200 OK` | Request succeeded per method semantics | Body may supply a representation or links per contract |
| `202 Accepted` | Server accepted processing, **not committed to completion** | Progress-monitoring URI may live in the body or by API convention |

Do not use `201` just because the server **queued a job** if the promised target resource does not exist yet. Conversely, if the server immediately creates a **job resource**, a contract may use `201` to express creating that job resource itself while the background work continues running. Be explicit about which resource was created.

## 4. 3xx: Location Is the Redirection Target

When a status carries redirect semantics, `Location` typically identifies the **target URI** for the client to consider sending the next request to. The redirect response is still the **final response of the current request**. The request to the new URI is **a separate request**.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Server at old URI
    participant B as Server at new URI
    C->>A: GET /old-page
    A-->>C: 308 Permanent Redirect + Location: /new-page
    Note over C: Resolve URI reference and check policy
    C->>B: GET /new-page
    B-->>C: 200 OK + representation
```

The two servers in the diagram represent logical handlers; in reality both URIs may reside on **the same host** and reuse **the same connection** when protocol and conditions permit. What matters is distinguishing **two requests** with separate response statuses.

### 4.1. Redirects and HTTP Methods Table

| Code | Property | Method of next request |
|---|---|---|
| `301 Moved Permanently` | Target is permanent | Some user agents **may** change `POST` to `GET` for historical compatibility; avoid 301 if method must be preserved |
| `302 Found` | Target is temporary | Some user agents **may** change `POST` to `GET`; behavior depends on client |
| `303 See Other` | Retrieve **another resource** to view result | Issue a retrieval request `GET` (or `HEAD` when appropriate) instead of replaying a write |
| `307 Temporary Redirect` | Temporary redirect | When following automatically, **must not change method** |
| `308 Permanent Redirect` | Permanent redirect | When following automatically, **must not change method** |

If you must ensure a `POST` request is never silently downgraded to `GET`, understand how `307`/`308` differ from `301`/`302`. For method-preserving redirects, the body and preconditions of the follow-up request must be handled safely; not every client can replay a streamed request body.

### 4.2. 303 See Other and the POST/Redirect/GET Pattern

When a client submits a form POST creating an action or writing data, the server can return `303 See Other` to direct the client to **a result-retrieval URI**:

```http
POST /checkout HTTP/1.1
Host: shop.example.test
Content-Type: application/x-www-form-urlencoded
Content-Length: 11

orderId=812
```

```http
HTTP/1.1 303 See Other
Location: /orders/812/receipt
Content-Length: 0

```

The client then retrieves the result:

```http
GET /orders/812/receipt HTTP/1.1
Host: shop.example.test

HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Connection: close

<html><body>Order 812 details</body></html>
```

Meaning:

- The initial POST received its **final response `303`**.
- `Location` points to a **resource for viewing the outcome**; it is not necessarily the newly created primary resource in the `201` sense.
- The client performs a **new retrieval request**, typically GET, to display the result page.
- This pattern is commonly called **POST/Redirect/GET (PRG)**; it prevents browsers from accidentally re-submitting POST merely because the user refreshes the result page.

PRG does **not** replace duplicate-prevention mechanisms when the network times out or a client intentionally submits POST multiple times. Sensitive write operations still need proper idempotency/deduplication logic.

### 4.3. 300 Multiple Choices and 304 Not Modified

`300 Multiple Choices` indicates multiple representation or resource options exist; the server can provide a list of choices and optionally name a preferred URI via `Location`. Do not assume every client will automatically pick one option.

`304 Not Modified` belongs to `3xx` yet is **not a Location-based redirect**. It is used in conditional GET/HEAD: caches can reuse the stored copy and update metadata. Upon seeing `304`, inspect `ETag`, `Cache-Control`, `Vary`, and cache context—**do not expect `Location`**.

When a server omits `Location` in an ordinary redirect response, the client may not know where to go. Do not fabricate a URI from the reason phrase, body text, or guessed folder names; handle per status and contract.

## 5. 202 Accepted: A Tracking Address Is an API Convention, Not an Auto-Redirect

In asynchronous processing, the server often cannot immediately return the final result of a job. A client requests a report export:

```http
POST /v1/exports HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 16

{"format":"csv"}
```

Illustrative response:

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Cache-Control: no-store
Location: /v1/export-jobs/job-91
Connection: close

{
  "jobId": "job-91",
  "state": "QUEUED",
  "statusUrl": "/v1/export-jobs/job-91"
}
```

This is **a specific convention of the illustrative API**: the API docs define `Location` and `statusUrl` as the address for polling job status. **HTTP does not specify globally that every `202` with `Location` is a redirect or a tracking URI.** Clients should not auto-redirect simply upon seeing `Location` on `202`.

Per this contract, the client can:

1. Record the normalized status URI resolved from the relative value.
2. Wait a reasonable interval or follow the API's polling/webhook guidance.
3. Send `GET /v1/export-jobs/job-91` to read the status.
4. Download the result only when the job state and actual response show the data is ready.

Example poll check:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{"jobId":"job-91","state":"RUNNING"}
```

Later:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store
Connection: close

{
  "jobId": "job-91",
  "state": "SUCCEEDED",
  "resultUrl": "/v1/exports/result-91.csv"
}
```

`200 OK` on the status GET only proves **the job status was read**. The `SUCCEEDED` state and `resultUrl` tell the client the next step per the API contract. If `state: "FAILED"`, reading the status can still return `200`; the job itself failed.

### 5.1. 202 Does Not Require Location

An API may instead use:

- A JSON field like `statusUrl` or `links.status.href`.
- A `Link` header with an API-defined link relation.
- Webhooks or event streams instead of client polling.
- A job URI already known from a prior request.

These mechanisms carry different **application contracts**. Use the URI strictly as the contract specifies; do not impose `201`'s "newly created resource" or `3xx`'s "redirect target" onto them.

### 5.2. Polling, Retry-After, and True State

If the server needs to throttle polling frequency, the API can publish polling rules or send appropriate retry guidance. `Retry-After`, when used, represents a **wait duration or timestamp**; it is not an address. A `429 Too Many Requests` or `503 Service Unavailable` response can also supply `Retry-After`.

Clients should avoid overly aggressive polling, enforce an overall timeout and retry cap, and stop once the job reaches a terminal state like `SUCCEEDED`/`FAILED`/`CANCELLED` per contract.

## 6. Location vs. Content-Location, Link, and Body URLs

Although all carry URIs, each field has a distinct role:

| Where it appears | Typical role | Triggers automatic redirect? |
|---|---|---|
| `Location` on `201` | Identifies primary newly created resource | **No** |
| `Location` on appropriate `3xx` redirects | Target URI for redirected request | **Potentially**, depending on status and client |
| `Content-Location` | URI associated with the **current response's representation** | **No** |
| `Link` | Describes relation between current resource and another URI | **No**, unless application handles that relation explicitly |
| `statusUrl`, `nextUrl`, `links.next.href` in JSON | Meaning defined by API contract | **Never automatically** |
| `type` / `instance` in Problem Details | Problem type URI / specific error occurrence | **No** |

### 6.1. Content-Location Describes the Representation, Not a Next-Step Command

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Language: vi
Content-Location: /docs/guide?lang=vi
Vary: Accept-Language
Connection: close

<html><body>User guide</body></html>
```

`Content-Location` here identifies the URI associated with the transmitted representation. Even though another URI appears in the header, the status is `200 OK`: **the client is not asked to redirect**. Do not use `Content-Location` in place of `Location` in a `303` response, and do not use `Location` in place of `Content-Location` to describe a content variant.

If in a `201` response `Content-Location` equals `Location`, the body may be understood as the representation of the newly created resource under HTTP semantics. If the two URIs differ, read the representation semantics per contract instead of assuming the body is the full newly created resource.

### 6.2. Link Expresses a "Next Step" Relation

Example paginated result linking to the next page:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Link: </v1/products?page=3>; rel="next"
Cache-Control: private, max-age=30
Connection: close

{"items":[{"id":42}],"page":2}
```

`Link` carries the **relation** `rel="next"`, expressing the next resource in pagination. It does not mean the current GET request was redirected. An API may also place this link in JSON, e.g., `{"links":{"next":"/v1/products?page=3"}}`; field/relation names must be documented.

Other link relations can indicate alternate, canonical, or related documents. The purpose of `Link` is to describe relationships; there is no universal rule that user agents automatically navigate to every path seen in a response.

### 6.3. Addresses Inside Error Messages

An `application/problem+json` body may use `type` for a problem category and `instance` for a specific occurrence:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store
Connection: close

{
  "type": "https://api.example.test/problems/order-conflict",
  "title": "Order conflict",
  "status": 409,
  "instance": "/problems/occurrences/e-281"
}
```

Those URIs are **not redirect targets**. Similarly, `WWW-Authenticate` in `401` describes an authentication challenge; `Retry-After` in `429` gives a wait time. Never assume "the next step is to GET the URL" for arbitrary URIs or headers.

## 7. Redirects and Methods: Do Not Carelessly Replay Writes

Consider a request with side effects:

```http
POST /v1/payments HTTP/1.1
Host: api.example.test
Content-Type: application/json
Content-Length: 17

{"amount":100000}
```

If the response is `307 Temporary Redirect` to `/v1/payments/new-endpoint`, a user agent that follows automatically **must not change POST to GET**. That can require resending the body and executing the operation at the target URI. Never automatically re-transmit bodies containing tokens, payment info, or sensitive data to a different host without verification.

By contrast, `303 See Other` typically directs to **GET a result resource**, avoiding replaying POST during navigation. Yet even with 303, the initial POST may have already made changes; do not assume the operation is safe to resend on timeout.

Decision flow:

```mermaid
flowchart TD
    A["Receive HTTP response"] --> B{"Appropriate redirect status?"}
    B -- "No" --> X["Handle per status and API contract"]
    B -- "Yes" --> C{"Valid Location present?"}
    C -- "No" --> Y["Cannot infer target automatically"]
    C -- "Yes" --> D["Resolve relative URI against request URI"]
    D --> E["Check scheme, origin, and security policy"]
    E --> F{"Allowed to follow?"}
    F -- "No" --> Z["Stop and report reason"]
    F -- "Yes" --> G["Apply 3xx method rules"]
    G --> H["Send new request; track hop count"]
```

Do not mistake `Location` for a guarantee that the target is safe, available, or returns the right `Content-Type`. The new request must be evaluated from scratch based on its own status and headers.

## 8. Security When Using Addresses from Location

A URI in a response is **data from the other side of the connection**. When an application accesses `Location` automatically, validate at least:

1. **Scheme:** allow only schemes the client legitimately supports, typically `https` for external APIs; never switch automatically to `file:`, `javascript:`, or other schemes.
2. **Origin/host:** for APIs restricted to internal/trusted destinations, validate scheme, hostname, port, and final target—do not rely on naive URL prefix checks.
3. **Credentials:** never automatically forward `Authorization`, cookies, or secret tokens to an untrusted origin. Browser cookie rules and app-attached headers follow different rules.
4. **HTTPS downgrade:** block or control redirects from `https` to `http` to prevent transmitting sensitive data unencrypted.
5. **Redirect loops and hop count:** enforce limits to avoid `/a → /b → /a`, timeouts, or resource exhaustion.
6. **User-supplied targets:** avoid open redirects by echoing arbitrary `next=...` parameters; validate targets and properly encode/sanitize inputs.
7. **Server-side URL fetching:** if a backend follows a `Location` from an untrusted source, defend against **SSRF**, including internal network destinations and DNS rebinding/multi-hop redirects.

Open redirect example to avoid:

```text
GET /login?next=https://attacker.example.test/collect
302 Found
Location: https://attacker.example.test/collect
```

If a server lets a user fully control the redirect target, other users can be lured to untrusted sites under the guise of a legitimate domain. Fix this by allowlisting valid targets or accepting only validated, normalized internal relative paths.

**Note:** a `201` response with `Location` also requires validation if the client intends to dereference that URI. It is not an automatic redirect command, yet it is still an address that could trick an application into hitting an unintended target if used unchecked.

## 9. Caching, Content Negotiation, and Location

### 9.1. Permanent vs. Temporary Redirects

A `301` or `308` signals a permanent redirection intent; user agents/caches **may store and reuse** the redirect information per HTTP caching rules. A `302` or `307` is only temporary and should not automatically become a permanent mapping; cacheability still depends on specific cache directives.

When changing API paths, weigh the impact on legacy clients, `POST` methods, search engines, and caches. Instead of tweaking reason phrases, pick the right 3xx code and set `Location` accurately.

### 9.2. Redirects Do Not Replace Content Negotiation

Suppose a client sends `Accept: application/json` and the server returns:

```http
HTTP/1.1 302 Found
Location: /v2/products/42
Content-Length: 0

```

The client may follow to the new URI, yet the new request's response **still must be inspected**: it could return `200 application/json`, `406 Not Acceptable`, or `401 Unauthorized`. Never assume `Location` guarantees format, language, or authorization.

For resources with multiple variants, `Vary` headers and validators like `ETag` affect caching and representation selection. `304 Not Modified` validates a stored representation; it is not a "forward address" even though it belongs to `3xx`.

### 9.3. Created Paths and API Versioning

An API may return `Location: /v2/orders/812` even when the creation endpoint lives at `/v1/orders`. Clients should use **the URI advertised by the server** rather than concatenating `/v1/orders/` + `id`. Still, verify the URI against security policies and the contract. This is especially important with reverse proxies, gateways, differing hostnames, or version migrations.

## 10. Observing in Practice with curl

The following commands use the illustrative endpoint `api.example.test`; substitute a test service you control. Do not assume these URLs are live.

```bash
# Observe 201 and Location when creating a resource.
curl --http1.1 -i \
  -H 'Content-Type: application/json' \
  --data '{"sku":"KB-42","qty":1}' \
  https://api.example.test/v1/orders

# Do not follow: inspect actual redirect status and Location.
curl --http1.1 -i https://api.example.test/old-page

# Follow redirects and inspect requests/responses at each hop.
curl --http1.1 -v -L https://api.example.test/old-page

# Observe HEAD without downloading representation body.
curl --http1.1 -I https://api.example.test/old-page

# Send test POST to an endpoint that may use POST/Redirect/GET.
curl --http1.1 -i \
  --data 'orderId=812' \
  https://api.example.test/checkout
```

**How to read the output:**

- `-i` prints response headers, letting you inspect status and `Location`. It **does not automatically follow redirects**.
- `-L` tells curl to follow redirects; `-v` logs may show **multiple requests and responses**. The final `200` may belong to the new URL, not the initial request.
- `-I` actually sends the `HEAD` method, so it is not equivalent to a GET with its body stripped.
- With `POST` and redirects, curl has specific rules for changing or preserving the method depending on the 3xx code and flags; never blindly combine `-X POST -L` without understanding its effect.
- Never share raw `-v` logs containing `Authorization`, `Cookie`, or sensitive tokens.

## 11. Java 11+: Reading Location and Resolving References Properly

This `java.net.http.HttpClient` example **disables auto-redirects** so the application can distinguish `201` from `3xx` responses and inspect the initial response's `Location`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.util.Optional;

public class InspectLocation {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        URI requestUri = URI.create("https://api.example.test/v1/orders");
        HttpRequest request = HttpRequest.newBuilder(requestUri)
                .header("Content-Type", "application/json")
                .POST(HttpRequest.BodyPublishers.ofString(
                        "{\"sku\":\"KB-42\",\"qty\":1}"))
                .build();

        HttpResponse<String> response =
                client.send(request, HttpResponse.BodyHandlers.ofString());

        int status = response.statusCode();
        Optional<String> location = response.headers()
                .firstValue("Location");

        System.out.println("HTTP status: " + status);
        if (location.isEmpty()) {
            if (status == 201) {
                System.out.println("No Location; use request target URI "
                        + "to identify the primary resource per 201 semantics.");
            }
            return;
        }

        URI locationRef = URI.create(location.get());
        URI resolvedUri = response.request().uri().resolve(locationRef);
        System.out.println("Location resolved: " + resolvedUri);

        if (status == 201) {
            System.out.println("URI of newly created resource; do not auto-redirect.");
        } else if (status == 301 || status == 302 || status == 303
                || status == 307 || status == 308) {
            System.out.println("Redirect target; verify origin, scheme, "
                    + "method, and hop limit before following.");
        } else if (status == 202) {
            System.out.println("Check API contract to see if Location is "
                    + "a job status URI.");
        } else {
            System.out.println("Interpret Location per status/contract.");
        }
    }
}
```

This snippet only **observes and resolves the reference**; it does not send requests to the returned URI. If implementing custom auto-redirect logic, you must also handle redirect fragment inheritance, other 3xx codes, valid URI parsing, origin/auth checks, hop limits, method rules, and request-body replayability. `URI.create()` can also throw if the header is not a valid URI reference.

Java's `HttpClient` provides `Redirect.NORMAL` and `Redirect.ALWAYS`, yet you should not enable them mechanically for API clients executing sensitive writes. When auto-following is enabled, the response returned to your application may be from the **end of the redirect chain**, hiding earlier hops' `Location` headers from the final status.

## 12. Exercises: Identifying "Addresses" in Responses

Determine what the client should do in each case.

**A — Resource created successfully**

```http
HTTP/1.1 201 Created
Location: /v1/orders/55
Content-Length: 0

```

**B — POST directed to result resource**

```http
HTTP/1.1 303 See Other
Location: /orders/55/receipt
Content-Length: 0

```

**C — Monitoring asynchronous processing**

```http
HTTP/1.1 202 Accepted
Content-Type: application/json
Connection: close

{"jobId":"j-55","statusUrl":"/jobs/j-55"}
```

**D — Current representation includes related URIs**

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Location: /catalog?lang=vi
Link: </catalog?page=2>; rel="next"
Connection: close

{"items":[],"page":1}
```

**E — Cache validation**

```http
HTTP/1.1 304 Not Modified
ETag: "catalog-v5"

```

**F — Temporary redirect preserving method**

```http
HTTP/1.1 307 Temporary Redirect
Location: https://api2.example.test/v1/payments
Content-Length: 0

```

**Answers:**

1. **A:** `Location` identifies the newly created primary resource `/v1/orders/55`. No auto-redirect is needed; save the URI or GET it if required by the contract or UI.
2. **B:** `303` directs to another resource to retrieve the result; the client normally issues GET to the resolved URI rather than replaying POST.
3. **C:** `202` does not mean the job is complete. `statusUrl` is meaningful per the API contract; the client can poll appropriately or use webhooks.
4. **D:** `Content-Location` describes the representation; `Link` points to the next page. There is no HTTP redirect in this `200` response.
5. **E:** `304` has no new body and expects no `Location`; reuse the matching cached representation and update metadata.
6. **F:** `307` preserves the method when following automatically; because the target URI changes host, verify origin and credentials before resending a side-effecting request.

## 13. Checklist for Using Location in Real Systems

1. **Record the original request:** method, target URI, request headers, body, and endpoint intent.
2. **Read status before Location:** `201` identifies the new resource; appropriate `3xx` redirects indicate the next step; `202` requires the contract; `304` is caching.
3. **Resolve URI references properly:** use a standard URI API against the target URI, watching trailing slashes, queries, and fragments.
4. **Do not confuse `Location` with `Content-Location`, `Link`, or JSON URL fields.** Each has distinct semantics.
5. **Choose the right method for the next step:** `303` normally leads to GET; `307`/`308` preserve method; `301`/`302` have historical quirks with POST.
6. **Verify security:** scheme, origin, auth, cookies/tokens, HTTPS downgrades, open redirects/SSRF, and redirect hop limits.
7. **Evaluate the new response independently:** status, `Content-Type`, body, caching, and transport errors of the follow-up request can differ completely.
8. **Distinguish job state:** `201` does not mean paid; `202` does not mean job done; `200` on a job query may contain `state=FAILED`.
9. **Do not treat a URI as a guarantee:** the target might return `404`, `401`, `503`, redirect further, or change after the initial response.
10. **Log with context without leaking secrets:** record status/hops/validated target URIs; redact tokens and sensitive data.

**Remember:** `Location` answers **"Which URI relates to this response?"**, while **the status code defines the relationship and action**: `201` refers to the created resource; appropriate `3xx` codes indicate a redirect target; `202` relies on the contract to interpret a tracking address. `Content-Location`, `Link`, and body URLs have separate roles. Whenever a next step creates a new request, resolve the URI cleanly, verify method and security, and handle the new response as an independent HTTP exchange.
