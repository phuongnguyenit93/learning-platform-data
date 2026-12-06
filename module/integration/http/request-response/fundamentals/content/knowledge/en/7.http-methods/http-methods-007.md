# OPTIONS and Allow: discovering communication options for a resource

**`OPTIONS` is the HTTP method used to request information about the communication options available for the target resource or the server in general.** The **`Allow`** response header reports the set of HTTP methods currently supported by the resource. Combining both mechanisms allows a client to learn part of the communication capabilities before deciding whether to use GET, POST, PUT, PATCH, or DELETE.

However, **OPTIONS is not a command asking the server to perform a business operation**, and **Allow does not grant permissions to the caller**. If a response states `Allow: GET, HEAD, OPTIONS, PATCH`, that does not prove the current client is authorized to modify the resource with PATCH. Actual permissions still depend on authentication, authorization, resource state, and the API contract. Nor does `Allow` imply that each method will succeed with any arbitrary request body.

This lesson belongs to the **HTTP Methods** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. We situate OPTIONS and Allow within the complete HTTP request-response journey: URI, method, request/response headers, status code, body, HTTP/1.1–HTTP/3, connections, caching, redirects, content negotiation, and transport failures. One special case that must be clearly separated is **CORS preflight**, which uses OPTIONS yet answers a different question.

After this lesson, you will be able to:

- Distinguish **`OPTIONS /resource`** to query a specific resource from **`OPTIONS *`** to query the server in general.
- Explain `Allow`, when it is mandatory alongside **`405 Method Not Allowed`**, and how it differs from `501 Not Implemented`.
- Understand why **an advertised supported method** is not synonymous with **the caller having permission to use it** or the endpoint accepting any data format.
- Read `Accept-Patch` and supplementary metadata regarding communication options.
- Distinguish **regular OPTIONS** from **OPTIONS in CORS preflight**, especially `Access-Control-Allow-Methods` and `Access-Control-Max-Age`.
- Send requests with cURL/Java HttpClient, inspect statuses and headers, and diagnose errors caused by proxies, redirects, auth, or connections.

## 1. What communication options does OPTIONS ask about?

Typical HTTP requests use a method to request an action: GET to read a representation, PUT to establish state at a URI, PATCH to apply changes, DELETE to remove a resource's association with its current functionality. **OPTIONS differs from these methods**: it asks the server about how a client *can* communicate, rather than asking to read or modify the resource itself.

Example resource:

```text
https://api.example.com/profiles/u42
```

A client can ask:

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com

```

The server may respond:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

The response conveys two layers of information:

1. **`Allow`**: the target resource advertises `GET`, `HEAD`, `OPTIONS`, and `PATCH` as the methods currently supported.
2. **`Accept-Patch`**: if using PATCH, the server advertises two **patch document media types** that may be accepted: JSON Patch and JSON Merge Patch.

**`204 No Content`** is an appropriate success outcome when the server only needs to return metadata via response headers. It contains no response body.

Not every server returns `Allow` or `Accept-Patch` on every OPTIONS request. Option information may be provided in other headers or inside a `200 OK` representation. Thus, OPTIONS does not guarantee automatic discovery of the **entire** contract for every API.

### Relationship between URL, method, and headers

| Part of request-response | Role when querying OPTIONS |
|---|---|
| Scheme, host, and port | Identifies the target origin/server |
| Request target path/query | Selects the specific resource to query when using resource-target form |
| `OPTIONS` method | Requests communication options information |
| Request `Accept` | If the server returns response content, client can state desired representation type |
| Response status | Indicates whether OPTIONS was processed or errored |
| Response `Allow` | Lists HTTP methods currently supported by the resource |
| Response `Accept-Patch` | Lists accepted PATCH media types if advertised by server |
| Response body | May be absent, or contain capability descriptions in an application-defined format |

Methods advertised for a URI can change over time, configuration, or resource state. **Never hardcode `Allow` results as permanent permissions.**

## 2. Two request target forms: OPTIONS /path and OPTIONS *

HTTP distinguishes two questions OPTIONS can pose.

### 2.1. OPTIONS with a specific resource URI

```http
OPTIONS /reports/42 HTTP/1.1
Host: api.example.com

```

This request asks about communication options for **the resource identified by `/reports/42`**. The server may advertise:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS

```

This **does not mean the server only supports those three methods across every endpoint**. Another resource like `/reports` might support POST, or `/reports/42` might alter its method set based on policy.

### 2.2. OPTIONS with asterisk (*) request target

HTTP/1.1 also defines the form:

```http
OPTIONS * HTTP/1.1
Host: api.example.com

```

The `*` here is a **special request target** representing a query about the server in general, not the path `/*` and not a "scan all resources" directive. Under RFC 9110, this form is useful for probing server capabilities, sometimes acting as a protocol-level check without business side effects.

A server might respond:

```http
HTTP/1.1 204 No Content

```

Receiving success **does not prove every URI supports DELETE, PUT, or PATCH**. An individual endpoint's method set still depends on the resource. Some proxies/gateways do not forward or support `OPTIONS *` well; verify target system behavior when integrating.

| Question | Request target | Information scope |
|---|---|---|
| "Which methods does the profile endpoint support?" | `OPTIONS /profiles/u42` | Tied to a specific resource |
| "Can the server handle a general OPTIONS inquiry?" | `OPTIONS *` | Tied to the server in general |
| "Which methods does every URI on the server support?" | No standard OPTIONS request lists all URIs | Requires API docs or a custom discovery contract |

In HTTP/2 and HTTP/3, method and request target are expressed via pseudo-headers, e.g., `:method = OPTIONS` and `:path = /reports/42`; the asterisk form uses `:path = *` where supported. **OPTIONS semantics do not change across HTTP versions.**

## 3. The Allow header: list of methods supported by the resource

**`Allow` is a response header listing the set of methods currently supported by the target resource.** Basic syntax is a comma-separated list of method tokens:

```http
Allow: GET, HEAD, OPTIONS, PATCH
```

Read three distinct layers:

- **Method support:** which HTTP methods the API/route knows how to handle for that resource.
- **Usage permission:** whether the caller is allowed to invoke that method on the specific resource, governed by authentication and authorization.
- **Request validity:** even with permission, body, `Content-Type`, validators, and business state can still cause a request to be rejected.

For instance, `Allow: PATCH` only states that PATCH is an option supported by the resource. It **does not** tell you whether to send JSON Patch or Merge Patch, which users may edit, or which fields may change. Those are determined by `Accept-Patch`, the API contract, and authorization logic.

### 3.1. When is the server required to send Allow?

Under RFC 9110, **an origin server must generate an `Allow` header in a `405 Method Not Allowed` response**. For example, a client mistakenly sends POST to a read-only resource:

```http
POST /reports/42 HTTP/1.1
Host: api.example.com
Content-Type: application/json
Content-Length: 2

{}
```

The server responds:

```http
HTTP/1.1 405 Method Not Allowed
Allow: GET, HEAD, OPTIONS
Content-Length: 0

```

The `405` message states that **the server recognizes the POST method**, yet **the target resource does not support that method**. The `Allow` header informs the client of currently advertised options; the client must not automatically convert POST to GET if its original goal was a write operation.

Outside `405`, servers **may** include `Allow` in other responses, such as `OPTIONS 200/204`; this is **permitted, not mandatory on every response**.

### 3.2. Allow can change, including an empty list

The method set for a resource can change dynamically. A response:

```http
Allow: GET, HEAD, OPTIONS
```

today does not guarantee the same order, permissions, or availability tomorrow. Under Allow semantics, an **empty `Allow` field** can indicate that the resource currently permits no methods, e.g., under a temporary configuration.

**Never infer access permissions from a method appearing in Allow.** In REST APIs with access control, an endpoint may advertise PATCH in `Allow` yet return `401`/`403` to an unprivileged caller. Likewise, an OPTIONS response lacking `Allow` is not sufficient grounds to conclude all methods are forbidden.

### 3.3. Does Allow reveal all business functionality?

No. Method tokens only describe **HTTP action types**, not:

- Which URL creates or cancels an order;
- Which JSON schema to submit in POST/PUT;
- Which paths and preconditions PATCH supports;
- What permissions the caller holds on a specific record;
- Rate limits, quotas, domain constraints, transactions, or states allowing execution.

Therefore, `Allow` is useful for **HTTP-level discovery**; full integration still requires an API contract, such as OpenAPI and published business documentation.

## 4. How does 405 Method Not Allowed differ from 501 Not Implemented?

These two statuses are easily confused when testing methods.

| Status | Meaning | Illustrative scenario | Action needed |
|---|---|---|---|
| `405 Method Not Allowed` | Server knows the method yet the target resource does not support it | `POST /reports/42` on a read-only resource | Inspect `Allow`; check URI/contract |
| `501 Not Implemented` | Server does not recognize or support the functionality needed to fulfill the method | Server lacks implementation for a given HTTP method | Check server, proxy, and method support |
| `401 Unauthorized` | Missing/invalid credentials | Caller must log in before using PATCH | Check `WWW-Authenticate` and authenticate |
| `403 Forbidden` | Server understands request yet refuses it | Caller lacks write permission on resource | Check authorization |
| `404 Not Found` | Resource not found or server refuses to disclose it | Sending OPTIONS to wrong or hidden URI | Check URI/permissions; do not guess methods |
| `400 Bad Request` | Malformed syntax or invalid request | Broken headers/request target | Fix request |

Practical distinction:

```text
405: "I recognize this method; this resource just doesn't allow it."
501: "The server lacks the capability required for this method."
403: "I understand the request, but I refuse to let this caller perform it."
404: "At this URI I am not exposing a matching resource."
```

**`405` requires `Allow`; `501` carries no such requirement.** Not every `403`/`404` response includes `Allow`. A gateway returning `405` or `501` on behalf of an origin can also indicate the request never reached the right handler; when diagnosing, inspect every intermediary layer.

## 5. Does OPTIONS have safe, idempotent, and cacheable properties?

| Property | OPTIONS | Explanation |
|---|---|---|
| **Safe** | **Yes** | Client requests reading communication capability info, not changing business state |
| **Idempotent** | **Yes** | Repeating identical OPTIONS does not accumulate business effects requested by the method |
| **Cacheable** | **No** under HTTP Semantics | **OPTIONS responses are not cacheable** per RFC 9110 |

**Safe** does not mean the server never updates logs or metrics: those are operational side effects outside business intent requested by the client. OPTIONS must never trigger sending emails, confirming payments, or deleting data.

**Idempotent** does not mean every `Allow` response must stay identical. The server can change configuration, permissions, or resource state between calls.

**Not cacheable** refers to **standard HTTP response caching** for the OPTIONS method. CORS preflight has its **own browser-specific cache**, controlled by `Access-Control-Max-Age`; these are two distinct mechanisms—do not confuse them.

For instance, a GET returning `Cache-Control: max-age=120` can leverage HTTP caching when conditions hold. Conversely, do not expect OPTIONS to be cached like GET simply because it is a safe method.

## 6. Can OPTIONS return a response body or accept a request body?

### 6.1. OPTIONS responses may lack a body

A `204 No Content` response is appropriate when only headers like `Allow` or `Accept-Patch` are needed. The client must not try to parse a JSON body from `204`.

A server can also return **`200 OK` with a representation describing communication options**. The example below uses a **custom application JSON format**, not a universal standard schema for all OPTIONS responses:

```http
HTTP/1.1 200 OK
Allow: GET, HEAD, OPTIONS, PATCH
Content-Type: application/json
Content-Length: 44

{"methods":["GET","HEAD","OPTIONS","PATCH"]}
```

A body helps describe an API in an application-chosen format, yet **there is no universal discovery JSON schema mandated by HTTP**. Other systems may emit only headers, return HTML, return custom JSON, or disclose no further detail.

### 6.2. Can an OPTIONS request have a body?

HTTP Semantics defines no general purpose for **request content** in OPTIONS. Normally, clients send OPTIONS **without a body**. If an extension genuinely sends content in OPTIONS, RFC 9110 requires the client to send a valid `Content-Type` describing the media type; servers not supporting that extension may ignore or reject the content.

Never invent a JSON body like `{"methods":["GET"]}` expecting every server to understand it as a query. **Method + URI + standard headers** are the universal starting point for OPTIONS; any specialized capability-query format must be agreed upon beforehand.

## 7. Accept-Patch: options for partial update formats

`Allow` only lists **methods**. For PATCH, clients often also need to know which **patch document formats** the server accepts.

Example:

```http
HTTP/1.1 204 No Content
Allow: GET, HEAD, OPTIONS, PATCH
Accept-Patch: application/json-patch+json, application/merge-patch+json

```

Under RFC 5789:

- **`Accept-Patch: application/json-patch+json`** indicates the server advertises support for JSON Patch (RFC 6902), using operation arrays like `add`, `remove`, `replace`.
- **`Accept-Patch: application/merge-patch+json`** indicates the server advertises support for JSON Merge Patch (RFC 7396), using objects under merge rules where `null` deletes properties.
- If the response includes `Accept-Patch`, that signals the server supports PATCH for the resource; a server supporting PATCH **might omit this header**, so absence does not guarantee lack of support.

Headers not to equate:

| Header | Direction | Question answered |
|---|---|---|
| Response `Allow` | Server → client | Which HTTP methods does the resource support? |
| Response `Accept-Patch` | Server → client | Which media types can PATCH documents use? |
| Request `Content-Type` | Client → server | What media type is the body I am actually sending? |
| Request `Accept` | Client → server | Which media type do I prefer for the response representation? |
| Response `Content-Type` | Server → client | What media type is the body the server actually sent? |

For example, a client wanting to use JSON Patch sends `Content-Type: application/json-patch+json` with PATCH. Putting `Accept: application/json` on an OPTIONS request **does not prove** that PATCH accepts JSON Patch; those are two separate negotiation mechanisms.

**Content negotiation** can also use `Accept-Language` and `Accept-Encoding` to choose response representations. If a server returns a capability-description body in multiple formats/languages, these headers can affect representation selection and `Vary` indicates the selection inputs; do not put every header into `Vary` unless the server actually uses them.

## 8. Regular OPTIONS and CORS preflight are two different contexts

In a browser, when JavaScript attempts to send a **cross-origin** request that is not CORS-safelisted, the browser typically sends a **preflight request using OPTIONS** before the actual request.

For example, a web app running at `https://app.example` wants to update a profile on `https://api.example.com` via PATCH with `Authorization` and `Content-Type: application/json-patch+json`. The browser must check whether **the calling origin is permitted to use that method and those headers**.

Diagram:

```mermaid
sequenceDiagram
    participant B as Browser at app.example
    participant S as api.example.com
    B->>S: OPTIONS /profiles/u42 + Origin + Access-Control-Request-Method: PATCH
    S-->>B: 204 + Access-Control-Allow-Origin/Methods/Headers
    Note over B: Does CORS policy permit the actual request?
    B->>S: PATCH /profiles/u42 + Authorization + patch document
    S-->>B: 204 No Content + Access-Control-Allow-Origin
    Note over B: JavaScript can only read response when CORS checks pass
```

This is a **CORS preflight** flow. It leverages OPTIONS to query CORS policy for an intended origin, method, and header set. **It does not ask the same question as regular OPTIONS using `Allow` to discover resource-supported methods.**

### 8.1. Reading a CORS preflight request

```http
OPTIONS /profiles/u42 HTTP/1.1
Host: api.example.com
Origin: https://app.example
Access-Control-Request-Method: PATCH
Access-Control-Request-Headers: authorization,content-type

```

Key headers:

1. **`Origin`**: the origin of the page making the cross-origin request, `https://app.example` here.
2. **`Access-Control-Request-Method: PATCH`**: the method of the actual request JavaScript intends to send after preflight.
3. **`Access-Control-Request-Headers`**: non-safelisted request headers the client plans to send, such as `authorization` and `content-type`.

At this moment, preflight is purely a **policy inquiry**. The server must not treat it as an actual PATCH operation; never modify the profile or require a JSON Patch body during OPTIONS.

### 8.2. Reading a CORS preflight response

Example when the origin is permitted:

```http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://app.example
Access-Control-Allow-Methods: GET, PATCH
Access-Control-Allow-Headers: authorization,content-type
Access-Control-Max-Age: 600
Vary: Origin, Access-Control-Request-Method, Access-Control-Request-Headers

```

Meanings:

| Header | Role |
|---|---|
| `Access-Control-Allow-Origin` | Specifies which origin is permitted to access under CORS policy |
| `Access-Control-Allow-Methods` | Lists methods permitted in cross-origin communication under CORS policy |
| `Access-Control-Allow-Headers` | Permits the request headers queried in preflight |
| `Access-Control-Max-Age` | Duration the browser may cache the preflight result in its **preflight cache** per browser rules |
| `Vary` | Differentiates responses when policy varies by Origin, requested method, or requested headers |

Once preflight passes, the browser can send the actual PATCH. However, **the actual PATCH must still pass authentication, authorization, validation, and version preconditions**; a successful preflight does not prove the caller has permission to edit the profile. The actual request's response also needs appropriate CORS headers so JavaScript can access its content.

If the cross-origin request carries credentials (browser-managed cookies or auth credentials), configure CORS for credentials, such as `Access-Control-Allow-Credentials: true` when policy allows; wildcard `*` cannot be used for `Access-Control-Allow-Origin` on credentialed requests in place of a specific origin.

### 8.3. Allow differs from Access-Control-Allow-Methods

| Comparison | `Allow` | `Access-Control-Allow-Methods` |
|---|---|---|
| Basis | HTTP Semantics (RFC 9110) | Fetch/CORS |
| Question answered | Which HTTP methods does the resource currently support? | Which methods is the page's origin allowed to use in CORS communication? |
| Typically appears | Mandatory on `405`; optional on `OPTIONS` or other responses | CORS preflight responses |
| Grants business permission? | No | No |
| Specifies PATCH format? | No | No |
| Cache nature | Follows HTTP method/response semantics | Browser preflight cache rules apply to preflight |

For example, a server can advertise:

```http
Allow: GET, HEAD, OPTIONS, PATCH, DELETE
Access-Control-Allow-Methods: GET, PATCH
```

This may mean the resource supports DELETE too, yet the CORS policy for the querying origin **only permits GET/PATCH**. A native HTTP client can still send DELETE if the API supports it and the caller is authorized, because **CORS is a browser-enforced mechanism**, not a firewall or substitute for server-side authorization.

**Never use `Allow` in place of `Access-Control-Allow-Methods`** when implementing CORS, and never use a preflight response to deduce the entire business API contract.

### 8.4. Why is OPTIONS "not cacheable" yet preflight gets cached?

HTTP Semantics states that **OPTIONS responses are not cacheable** under standard HTTP response caching. CORS has a **separate browser preflight cache**, governed by `Access-Control-Max-Age` and keys/limits per Fetch and browser implementations. Those are two separate policies.

For instance, a preflight response with `Access-Control-Max-Age: 600` allows the browser to consider reusing the result for the specified window, though each browser enforces its own cap and policy. It **does not make an OPTIONS response a cacheable GET response**.

**CORS can block JavaScript from reading an outcome even though the server processed the request.** When debugging, inspect both preflight and actual requests; especially for writes, never retry merely because the browser reported a CORS error without reconciling server state.

## 9. Status codes and redirects when calling OPTIONS

Responses you may encounter:

| Status | Interpretation in an OPTIONS flow | Handling |
|---|---|---|
| `200 OK` | Server succeeded, may return a capability-description body | Check headers and `Content-Type` before reading body |
| `204 No Content` | Succeeded with no body | Read `Allow`/`Accept-Patch` or CORS headers |
| `301` / `308` | Permanent new address | Inspect `Location`; verify method and new URI |
| `302` / `307` | Temporary redirect | Check client policy and redirect target |
| `400 Bad Request` | Invalid request/headers/request target | Check syntax |
| `401 Unauthorized` | Server requires valid credentials | Check auth; for preflight check gateway policy |
| `403 Forbidden` | Server refuses request | Check policy or permissions |
| `404 Not Found` | URI does not exist or is undisclosed | Verify path and origin |
| `405 Method Not Allowed` | OPTIONS is not supported at the resource | Check `Allow`; mandatory on `405` |
| `406 Not Acceptable` | Server cannot produce a representation matching negotiation | Check `Accept` if OPTIONS returns a body |
| `429 Too Many Requests` | Rate limit exceeded | Slow down; consider `Retry-After` |
| `501 Not Implemented` | Server lacks functionality required for the method | Check server/gateway |
| `500` / `502` / `503` / `504` | Server/gateway/upstream error | Diagnose layer by layer |

**For preflight, merely receiving a success status is insufficient.** The browser also verifies that `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and `Access-Control-Allow-Headers` allow the intended request. An `OPTIONS 204` missing required CORS headers will still stop the browser from sending the actual request.

### Redirects and OPTIONS

Example:

```http
OPTIONS /v1/reports/42 HTTP/1.1
Host: api.example.com

HTTP/1.1 307 Temporary Redirect
Location: /v2/reports/42

```

If a client follows `307` or `308`, the next request's method must remain OPTIONS. However, browsers enforce strict rules against redirects during CORS preflight, and proxies may restrict paths. When a preflight unexpectedly hits a redirect, you usually need to fix the endpoint/gateway configuration or call the canonical target URI directly.

Never automatically convert OPTIONS into a write method just because a redirect points to another URL. If the goal is to discover methods at the new URI, issue OPTIONS against that exact resource and inspect its response.

## 10. HTTP/1.1, HTTP/2, HTTP/3: same semantics, different transport

| Version | Request representation | Notes |
|---|---|---|
| HTTP/1.1 | `OPTIONS /path HTTP/1.1`, `Host`, headers, and blank line ending headers | `OPTIONS * HTTP/1.1` uses asterisk-form request target |
| HTTP/2 | Pseudo-headers like `:method`, `:scheme`, `:authority`, `:path` and HTTP/2 frames over TCP | Method/headers retain identical OPTIONS/Allow semantics |
| HTTP/3 | HTTP streams/frames over QUIC | Transport change does not alter method/status/header meaning |

Example HTTP/2/HTTP/3 metadata meaning:

```text
:method = OPTIONS
:scheme = https
:authority = api.example.com
:path = /profiles/u42
```

In HTTP/1.1, a normal OPTIONS request carries no body; the message ends after the headers. With a `204` response, there is no body; with a `200` response carrying a body, framing must still be handled properly by the HTTP client/server per protocol. One TCP read does not automatically equal a complete message.

When calling over HTTPS, DNS, connection establishment, TLS handshake, and proxy/gateway layers also precede the response reaching the application. If an error occurs **before the client receives an HTTP response**, no HTTP status exists on the client side to read.

Do not call a timeout or TLS error "HTTP 500." Only say `500` if you actually received a `500 Internal Server Error` status in an HTTP response.

## 11. Security and limits of self-discovery

An OPTIONS response can disclose supported methods and API characteristics. Advertising metadata must align with system policy, yet **hiding methods cannot replace authentication**.

Key principles:

1. **Authentication/authorization apply to the actual request**, even if OPTIONS or CORS preflight succeeded.
2. **`Allow` does not prove caller permissions**. Calling PATCH/DELETE can still be rejected with `401`/`403`, or `404` if the server hides existence.
3. **CORS is not overall API security**. cURL and Java HttpClient are not blocked by browser CORS; the server must enforce authorization on all sensitive operations.
4. **CORS preflight may omit credentials present on the actual request**. If auth middleware blocks OPTIONS before CORS policy runs, browsers may report preflight failure even though the actual endpoint supports the method. Handle preflight appropriately while still authenticating the actual request.
5. **Restrict allowed methods and headers** under least privilege; do not return `Access-Control-Allow-Origin: *` indiscriminately for private data or credentialed flows.
6. **Check proxies/API gateways**. A reverse proxy may answer OPTIONS itself, rewrite `Allow`, or block CORS preflight before the request reaches the application.
7. **Keep logs safe**. Log status, request ID, and error causes when needed, without logging tokens or unnecessary sensitive data.

Browsers also face **CSRF** considerations for cookie-based apps: a successful preflight does not by itself neutralize cross-site request forgery; enforce CSRF tokens, origin checks, and cookie policies appropriate to your auth model.

## 12. Practicing OPTIONS with cURL

The `example.com` and `api.example.com` URIs below are **illustrative addresses** and do not imply live endpoints exist.

### 12.1. Querying a specific resource

```bash
curl -i -X OPTIONS \
  'https://api.example.com/profiles/u42'
```

`-X OPTIONS` selects the method; `-i` prints status and response headers/body (if any). Look for `Allow`, `Accept-Patch`, status, and redirect headers. If the server returns `204`, **there is no body to read**.

### 12.2. Querying the server in general with OPTIONS *

```bash
curl --http1.1 -i -X OPTIONS \
  --request-target '*' \
  'https://api.example.com/'
```

Depending on cURL version and intermediaries, `--request-target '*'` requests HTTP/1.1's **asterisk-form request target**. Important distinction: `curl -X OPTIONS https://api.example.com/` normally sends `OPTIONS /`, **not `OPTIONS *`**.

Some proxies or origins do not support this form; furthermore, the result is never an exhaustive catalog of all server endpoints and methods.

### 12.3. Reproducing CORS preflight to inspect headers

```bash
curl -i -X OPTIONS \
  'https://api.example.com/profiles/u42' \
  -H 'Origin: https://app.example' \
  -H 'Access-Control-Request-Method: PATCH' \
  -H 'Access-Control-Request-Headers: authorization,content-type'
```

Inspect `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, `Access-Control-Allow-Headers`, and `Access-Control-Max-Age`. If the response omits a required condition, the browser may reject the CORS flow.

**cURL does not enforce browser CORS policies.** A successful cURL command only proves the server sent a response; it does not guarantee cross-origin JavaScript can read the response or that the browser will approve preflight. To verify, inspect the browser's Network tab and the actual request's response.

### 12.4. Comparing OPTIONS with 405

```bash
# OPTIONS: ask about communication capabilities
curl -i -X OPTIONS 'https://api.example.com/reports/42'

# POST to a hypothetically read-only resource: may return 405 and Allow
curl -i -X POST 'https://api.example.com/reports/42' \
  -H 'Content-Type: application/json' \
  --data-raw '{}'
```

Do not send write requests to real systems just to guess supported methods. These examples assume a controlled test environment; in practice, API contracts and OPTIONS are a better starting point.

In Windows PowerShell 5.1, use `curl.exe` to invoke real cURL instead of the `curl` alias; `\` line continuations suit Unix shells, whereas PowerShell has its own syntax or commands can be written on one line.

## 13. Java HttpClient: sending OPTIONS and reading headers

Java 11+ includes `java.net.http.HttpClient`. There is no dedicated `.OPTIONS()` builder; use `.method("OPTIONS", BodyPublishers.noBody())`.

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public class OptionsExample {
    public static void main(String[] args) throws Exception {
        HttpClient client = HttpClient.newBuilder()
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create("https://api.example.com/profiles/u42"))
                .timeout(Duration.ofSeconds(10))
                .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
                .build();

        HttpResponse<Void> response = client.send(
                request,
                HttpResponse.BodyHandlers.discarding()
        );

        System.out.println("Status: " + response.statusCode());
        System.out.println("Allow: "
                + response.headers().firstValue("Allow").orElse("(absent)"));
        System.out.println("Accept-Patch: "
                + response.headers().firstValue("Accept-Patch").orElse("(absent)"));
        System.out.println("Location: "
                + response.headers().firstValue("Location").orElse("(none)"));
    }
}
```

Key takeaways:

- `method("OPTIONS", noBody())` creates an OPTIONS request with no request body.
- `BodyHandlers.discarding()` fits when you only need status/headers; if the API returns a capability-description body you want to read, choose another handler like `ofString()` and check `Content-Type`.
- `Redirect.NEVER` preserves the initial redirect response so the application can decide whether to follow `Location`.
- `firstValue(...).orElse(...)` handles cases where the server **does not send `Allow`/`Accept-Patch`**.
- If `send(...)` throws `IOException` or `InterruptedException` due to transport error or thread interruption, the program may **have no HTTP status**.

### 13.1. Inspecting a CORS response in Java

A Java client can send **an HTTP OPTIONS request simulating a preflight** to check which headers the server returns:

```java
HttpRequest preflight = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.com/profiles/u42"))
        .header("Origin", "https://app.example")
        .header("Access-Control-Request-Method", "PATCH")
        .header("Access-Control-Request-Headers",
                "authorization,content-type")
        .method("OPTIONS", HttpRequest.BodyPublishers.noBody())
        .build();

HttpResponse<Void> preflightResponse = client.send(
        preflight, HttpResponse.BodyHandlers.discarding());

System.out.println(preflightResponse.statusCode());
System.out.println(preflightResponse.headers()
        .firstValue("Access-Control-Allow-Methods").orElse("(absent)"));
```

This snippet reuses `client` from the previous example; if extracted into a standalone program, initialize `HttpClient`. **Java HttpClient is not a browser**: it does not enforce full CORS checks or preflight caching like a browser. To verify real JavaScript behavior, inspect requests in the browser.

## 14. Diagnostic workflow when OPTIONS or Allow "looks wrong"

Check in order:

1. **Verify target:** Are you querying `OPTIONS /path` or `OPTIONS *`? Are scheme, host, port, path, and query correct?
2. **Verify actual method:** Did the client send OPTIONS, or did middleware/redirect change the method? Is the browser sending an automatic preflight or is the app calling OPTIONS intentionally?
3. **Read status first:** `200`/`204` usually mean success; `405` requires `Allow`; `501` relates to server method support; `401`/`403` relate to permissions/policy.
4. **Interpret Allow accurately:** Is the header present? It reports methods the resource supports, **does not prove caller permissions**, and does not provide PATCH JSON schemas.
5. **If PATCH:** Is `Accept-Patch` present? It lists PATCH media types and does not replace `Content-Type` on the actual PATCH request.
6. **If CORS:** Did the request carry `Origin`, `Access-Control-Request-Method`, and `Access-Control-Request-Headers`? Does the response permit the full origin/method/headers?
7. **Distinguish caches:** OPTIONS responses are not cacheable in standard HTTP caches; browsers may use a preflight cache per `Access-Control-Max-Age`.
8. **Check gateway/proxy:** Did an intermediary block or misroute OPTIONS or asterisk-form before reaching origin? Were `Allow` or CORS headers altered?
9. **Check connectivity:** Was an HTTP response received, or only a timeout, DNS error, or TLS error? Without a response, do not label it `405`/`500`.
10. **Check actual request:** After OPTIONS/preflight, write methods still need auth, validation, content negotiation, and separate error handling. A `204` on preflight does not prove the subsequent PATCH succeeded.

Common scenarios:

| Symptom | Likely valid diagnosis | Handling |
|---|---|---|
| OPTIONS returns `204` with no body | Normal; information may be in headers | Read `Allow`/`Accept-Patch` or CORS headers |
| OPTIONS returns `204` without `Allow` | RFC does not require `Allow` on every OPTIONS response | Check API docs; test suitable method in test environment |
| POST returns `405` with `Allow: GET, HEAD` | Resource does not support POST | Use correct URI/method per contract |
| `Allow: PATCH` yet PATCH returns `403` | Method supported yet caller lacks permission | Check authorization; do not treat `Allow` as permission |
| `Allow: PATCH` yet PATCH returns `415` | Server does not support submitted body media type | Check `Accept-Patch` and `Content-Type` |
| CORS preflight returns `204` yet browser still blocks | Missing/conflicting CORS headers or disallowed method/header | Inspect exact `Access-Control-Allow-*` headers |
| Browser reports preflight error while cURL succeeds | cURL does not enforce browser CORS policies | Inspect Network tab, Origin, credentials, preflight |
| `OPTIONS *` fails while `OPTIONS /` succeeds | Server/proxy does not support asterisk-form | Use specific URI, check intermediary path |
| `OPTIONS 405` lacks `Allow` | Server/gateway violates `405` requirement | Fix handler/gateway; consult API docs for methods |
| After successful preflight, PATCH still gets `401` | Preflight only checks CORS policy | Supply proper credentials and authenticate actual request |
| Only timeout seen, no status code | Transport error or response never arrived | Check DNS, TLS, gateway, connection, and logs |
| Calling OPTIONS multiple times shows changing `Allow` | Resource config or state can change | Do not treat metadata as a permanent promise |

## 15. Self-check scenarios

**Scenario 1.** A client receives `Allow: GET, HEAD, OPTIONS, DELETE` from OPTIONS. Can it conclude every signed-in user has permission to DELETE?

*Answer:* No. `Allow` states the resource **supports the method**, not that it grants permission. Actual DELETE still passes through authorization and business rules.

**Scenario 2.** A client sends POST to `/reports/42` and the server returns `405 Method Not Allowed`. Which header is the origin server required to send under RFC 9110?

*Answer:* **`Allow`**, listing the set of methods currently supported by the target resource.

**Scenario 3.** The server returns `501 Not Implemented` instead of `405`. How do these two codes differ?

*Answer:* `501` indicates the server lacks the capability needed to process the method; `405` means the server recognizes the method yet the target resource disallows it.

**Scenario 4.** Does `OPTIONS * HTTP/1.1` mean querying every URI on the server, returning one response per URI?

*Answer:* No. `*` is a special request target querying **the server in general**. It does not scan endpoints and does not compel the server to list resources.

**Scenario 5.** An OPTIONS response omits `Allow`. Can you conclude the endpoint does not support GET or PATCH?

*Answer:* No. `Allow` is mandatory in `405` yet optional in many other responses. The API contract or requests tested in a test environment reveal actual support.

**Scenario 6.** A server returns `Allow: PATCH` and `Accept-Patch: application/json-patch+json`. A client sends PATCH with `Content-Type: application/merge-patch+json`. Is it guaranteed to work?

*Answer:* No. `Accept-Patch` only advertises JSON Patch, not Merge Patch. The client should send the supported media type and matching payload format, or consult API docs.

**Scenario 7.** A browser wants to send a cross-origin PATCH; preflight `OPTIONS` returns `204` without `Access-Control-Allow-Methods`. Is `Allow: PATCH` enough for the browser to proceed?

*Answer:* No. CORS preflight requires appropriate CORS policies such as `Access-Control-Allow-Origin`, `Access-Control-Allow-Methods`, and related headers. `Allow` does not substitute for CORS.

**Scenario 8.** OPTIONS responses are not cacheable under RFC 9110, yet the browser caches preflight results for several minutes. Is there a contradiction?

*Answer:* No. Browsers have a **separate preflight cache** governed by Fetch and `Access-Control-Max-Age`, distinct from standard HTTP response caching.

**Scenario 9.** CORS preflight returns `204` and the browser sends the actual PATCH. PATCH receives `403`. Was the preflight wrong?

*Answer:* Not necessarily. Preflight verifies cross-origin communication policy, whereas the actual PATCH checks business authorization and can deny access.

**Scenario 10.** cURL sends OPTIONS and receives valid CORS headers. Can you conclude JavaScript from any website is permitted to call the API?

*Answer:* No. You must evaluate the exact allowed `Origin`, credentials, methods, intended headers, and actual response. cURL does not enforce browser checks.

**Scenario 11.** Java HttpClient sends OPTIONS, times out, and receives no response. Should you report "HTTP 405"?

*Answer:* No. A timeout before a response has no HTTP status code. Diagnose connectivity/proxy/TLS and retry under an appropriate policy.

**Scenario 12.** The server returns `Allow: GET, HEAD, OPTIONS, PATCH`; will PATCH always succeed with any arbitrary JSON?

*Answer:* No. The PATCH contract still requires media type, schema, preconditions, validation, and permissions. `Allow` only advertises supported methods.

## 16. Key takeaways

**OPTIONS = query communication options** for a target resource or the server in general; **Allow = list of methods currently supported by the resource**. An origin server **must** send `Allow` in `405 Method Not Allowed` but is not required to send it on every successful OPTIONS. `Accept-Patch` can advertise accepted patch document formats. OPTIONS is **safe**, **idempotent**, and **non-cacheable** in its responses under HTTP Semantics.

In browsers, **CORS preflight uses OPTIONS for a specific purpose**: asking whether an origin/method/headers are allowed for a cross-origin request. `Access-Control-Allow-Methods` is a CORS directive, distinct from HTTP's `Allow`; `Access-Control-Max-Age` governs a separate preflight cache. Never treat an OPTIONS result as proof that the caller is authorized, that a write will succeed, or that the server processed an actual request.

When integrating client and server, always verify **URI + method + request headers**, **status + response headers + body**, proxy/redirect layers, and connection errors. Tools like cURL and Java help inspect metadata, yet final CORS behavior must be verified in a browser.

### Standards for further reference

- [RFC 9110 — HTTP Semantics, Section 9.3.7 OPTIONS](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.3.7): purpose of OPTIONS, asterisk request target, request/response content, and caching.
- [RFC 9110 — Section 10.2.1 Allow](https://www.rfc-editor.org/rfc/rfc9110.html#section-10.2.1): meaning and syntax of the Allow header.
- [RFC 9110 — Section 15.5.6 405 Method Not Allowed](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.6): requirement for `Allow` in `405`.
- [RFC 9110 — Section 15.6.2 501 Not Implemented](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.6.2): distinguishing methods unsupported by the server.
- [RFC 5789 — PATCH Method for HTTP](https://www.rfc-editor.org/rfc/rfc5789.html): `Accept-Patch` header and PATCH formats.
- [Fetch Standard — CORS-preflight request](https://fetch.spec.whatwg.org/#cors-preflight-fetch): browser preflight mechanics, CORS headers, and preflight cache.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html) and [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): carrying HTTP methods, URIs, and headers across protocol versions.
