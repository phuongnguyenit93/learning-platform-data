# Request-target in HTTP/1.1 and Situational Representations

When an application calls `https://api.example.test/products/42?lang=vi`, developers often think **the entire URL** is sent verbatim in the HTTP request. However, in HTTP/1.1, the part following the method on the first line is called the **request-target**. Depending on whether the request goes directly to an origin server, passes through a forward proxy, establishes a tunnel, or queries the capabilities of the entire server, the request-target is written in **four different forms**.

This lesson belongs to the **HTTP Requests** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. In the request–response journey, understanding request-target helps you accurately analyze URLs, methods, the `Host` header, proxy forwarding, caching, redirects, and routing errors between client and server. The content focuses on **the syntax and semantics of the request target in HTTP/1.1**; the end of the lesson shows how those concepts map to HTTP/2 and HTTP/3.

> All hostnames `*.example.test` and addresses in this lesson are illustrative. The sample requests are human-readable HTTP/1.1 messages; on the wire, every line must end with CRLF (`\r\n`).

## 1. What is a request-target?

An HTTP/1.1 request typically begins with a **request-line**:

```http
GET /products/42?lang=vi HTTP/1.1
Host: api.example.test
Accept: application/json

```

General syntax:

```text
request-line = method SP request-target SP HTTP-version CRLF
                 GET       /products/42?lang=vi      HTTP/1.1
```

Where:

| Part | Answers the question | Example |
|---|---|---|
| `method` | What does the client want to **do** with the target? | `GET` — retrieve a resource representation |
| `request-target` | Which **resource/target** is the client aiming at? | `/products/42?lang=vi` |
| `HTTP-version` | Which version represents the message? | `HTTP/1.1` |
| `Host` | Which **host** does the target belong to? | `api.example.test` |

The request-target is a **syntactic component of an HTTP/1.1 message**. It is closely related to, but not identical to, the **target URI** — the URI that identifies the final target resource. In the example above, the request-target contains only the path and query; information about the `https` scheme and the `api.example.test` authority comes from the connection context and `Host`.

By distinguishing these two concepts, we avoid two false assumptions: “the request-target is always a full URL” and “reading only the path is enough to know which server the request goes to.” A single server can serve multiple virtual hosts on the same IP address; the same `/products/42` with a different `Host` can point to a different resource.

## 2. From URL to target URI and request-target

Consider the URL a user opens in a browser:

```text
https://docs.example.test:8443/guides/http?edition=2026#request-line
|https| |docs.example.test:8443| |/guides/http| |edition=2026| |request-line|
 scheme           authority            path             query           fragment
```

| URI Component | Meaning | Present in a typical HTTP/1.1 request-target? |
|---|---|---|
| **Scheme**: `https` | Access protocol; usually combined with TLS | Does not appear directly in **origin-form** |
| **Authority**: `docs.example.test:8443` | Host and port, if any | Not in origin-form; usually expressed via `Host` |
| **Path**: `/guides/http` | Path to the resource | Yes |
| **Query**: `edition=2026` | Query data attached to the target | Yes, following `?` |
| **Fragment**: `request-line` | Client-side navigation anchor | **Never sent** as a fragment in an HTTP request-target |

If connecting directly to the origin server using HTTPS on port `8443`, the HTTP/1.1 request looks like:

```http
GET /guides/http?edition=2026 HTTP/1.1
Host: docs.example.test:8443

```

There is no `#request-line` on the request-line: fragments are handled by the user agent when navigating the document. If the `#` character is actually **data** inside the path or query, it must be percent-encoded as `%23`; that is different from sending a fragment.

**Note on terminology:** A complete URI/URL contains the components needed to identify a resource; the **request-target** is the string in the syntactic slot of the request-line. Only when using `absolute-form` does the request-target string include both scheme and authority. For a URL with an empty path, the client uses `/` as the path in origin-form, e.g. `GET / HTTP/1.1`, rather than leaving the request-target empty.

## 3. The four forms of request-target in HTTP/1.1

In HTTP/1.1, request-target has four primary forms:

```text
request-target = origin-form
               / absolute-form
               / authority-form
               / asterisk-form
```

| Form | Syntax | Typical scenario | Example |
|---|---|---|---|
| **Origin-form** | `absolute-path [ ? query ]` | Standard request to an origin server | `GET /books/42?lang=vi HTTP/1.1` |
| **Absolute-form** | `absolute-URI` | HTTP request sent to a **forward proxy** | `GET http://books.example.test/books/42 HTTP/1.1` |
| **Authority-form** | `host:port` | **`CONNECT`** method asking a proxy to open a tunnel | `CONNECT api.example.test:443 HTTP/1.1` |
| **Asterisk-form** | The `*` character | **`OPTIONS`** method querying server-wide capabilities | `OPTIONS * HTTP/1.1` |

The forms above are not four interchangeable ways to write the same thing. **The method, whether the client passes through a proxy, and the scope of the request** determine the appropriate form.

### 3.1. Origin-form: path and query for standard requests

This is the most common form when a client sends a request directly to an origin server or on the final hop to an origin via a reverse proxy:

```http
GET /catalog/items?category=books&page=2 HTTP/1.1
Host: shop.example.test
Accept: application/json

```

The request-target is **`/catalog/items?category=books&page=2`**. It starts with `/`, followed by the path; the query part is optional. `Host` contains the authority needed to identify which host the resource belongs to.

Valid examples of origin-form structure:

```http
GET / HTTP/1.1
Host: shop.example.test

GET /books/42 HTTP/1.1
Host: shop.example.test

GET /search?q=java%20http&sort=new HTTP/1.1
Host: shop.example.test

```

*The three blocks above illustrate three separate requests; when actually transmitting a message, each request has its own headers and a body if needed.*

**Common pitfalls:**

- `/search?q=java%20http` has path `/search` and query `q=java%20http`. The `?` separates the two parts; `&` and `=` are commonly used by applications to separate parameters, but **do not automatically define HTTP semantics**.
- `GET products/42 HTTP/1.1` is **not** valid origin-form because it lacks the leading `/`. `GET ?q=java HTTP/1.1` is also invalid origin-form; `GET /?q=java HTTP/1.1` must be used if the URL has no path.
- `/Books` and `/books` are not equivalent by default. Case sensitivity in routing depends on the resource and the application.
- The query can change the returned data, so when checking caches and URL signatures, you cannot arbitrarily drop, reorder, or decode the query without knowing the system's rules.

Origin-form is used with multiple methods: `GET /products/42`, `PATCH /products/42`, and `DELETE /products/42` have **the same request-target** yet ask the server to perform **different operations**. The request-target identifies the object; the method expresses the operation's semantics.

### 3.2. Absolute-form: full URI when going through a forward proxy

When a client sends a standard HTTP request to a **forward proxy** under the HTTP/1.1 model, the proxy needs to know exactly which origin should receive the request. The client sends **absolute-form**:

```http
GET http://catalog.example.test:8080/books?sort=popular HTTP/1.1
Host: catalog.example.test:8080
Accept: application/json

```

Here the request-target is the entire URI **`http://catalog.example.test:8080/books?sort=popular`**, containing scheme, authority, path, and query. The proxy can determine the origin `catalog.example.test:8080` directly from the request-line.

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Forward proxy
    participant O as Origin server
    C->>P: GET http://catalog.example.test:8080/books HTTP/1.1
    Note over P: Reads full URI to select origin
    P->>O: GET /books HTTP/1.1 + Host: catalog.example.test:8080
    O-->>P: HTTP/1.1 200 OK
    P-->>C: HTTP/1.1 200 OK
```

The diagram shows the **common case**: a forward proxy receives absolute-form and converts it into origin-form on the next hop to the origin. If forwarding to another proxy, the request on that hop may still use absolute-form. An HTTP/1.1 origin server **must also accept** absolute-form when received, even though clients normally send origin-form to origins.

**Important proxy rule:** If absolute-form contains an authority that differs from the `Host` value sent alongside it, the proxy processes according to the authority in the **request-target**, must ignore the received `Host` for target identification, and generates an appropriate `Host` when forwarding. For example:

```http
GET http://catalog.example.test/books HTTP/1.1
Host: wrong.example.test

```

A compliant proxy must not pick `wrong.example.test` as the origin solely because of this header. In practice, a mismatch between URI, `Host`, and proxy routing is also a signal to check configuration and potential host-confusion attacks.

**HTTP vs. HTTPS through a proxy:** The absolute-form in the example applies to forwarding a plain HTTP request. For HTTPS through a traditional HTTP forward proxy, the client **typically sends `CONNECT host:port` first** to open a tunnel, then performs the TLS handshake and sends HTTP inside the tunnel. Do not equate every HTTPS request through a proxy with a `GET https://...` request-line sent directly to the proxy.

### 3.3. Authority-form: specifying host and port for `CONNECT`

A client asks a proxy to establish a TCP tunnel (or a corresponding supported tunnel mechanism) using the `CONNECT` method:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

The request-target here consists only of **host and port**. It has no `https://` scheme, no `/path`, and no query. The port must be explicitly specified; for literal IPv6 addresses, square brackets are required:

```http
CONNECT [2001:db8::10]:443 HTTP/1.1
Host: [2001:db8::10]:443

```

The HTTPS flow through an HTTP forward proxy typically proceeds as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant P as HTTP proxy
    participant O as api.example.test:443
    C->>P: CONNECT api.example.test:443 HTTP/1.1
    P-->>C: HTTP/1.1 200 Connection Established
    Note over C,O: Tunnel is established after 2xx response
    C->>O: TLS handshake through tunnel
    Note over C,O: After TLS: normal HTTP request to origin
    C->>O: GET /orders/42 (inside protected channel)
    O-->>C: HTTP response (inside protected channel)
```

Here `200 Connection Established` is an example of the proxy's 2xx response to `CONNECT`, **not** the status of the `GET /orders/42` request sent afterward. Once the tunnel is open, the proxy relays bytes between both ends; with client-to-origin TLS, the proxy normally cannot see the encrypted HTTP content inside the tunnel. `CONNECT` does not automatically provide TLS: that is a separate step between the client and the origin.

A proxy may reject CONNECT due to policy, access permissions, or disallowed ports; you cannot assume CONNECT always succeeds. Do not confuse authority-form with the `Host` header: in a typical `CONNECT` request, both may have the same `host:port` string, but they occupy two different syntactic positions.

### 3.4. Asterisk-form: `OPTIONS *` targeting the server in general

Sometimes a client wants to query communication options at the **server level** rather than for a specific path. In that case, HTTP/1.1 uses `*` as the entire request-target:

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

Compare with:

```http
OPTIONS /orders HTTP/1.1
Host: api.example.test

```

`OPTIONS *` queries options for **the server as a whole**; `OPTIONS /orders` targets **the `/orders` resource**. The `*` **is not a wildcard glob** to match all paths, nor does it stand in for `/*`. Support for `OPTIONS *` and the headers in the response depend on the server; do not assume the response must return a complete list of endpoints.

In HTTP/1.1, asterisk-form is reserved for `OPTIONS` in this special situation; do not write `GET * HTTP/1.1` to request “fetch all data.”

## 4. Choosing the right form by scenario

```mermaid
flowchart TD
    A[Prepare an HTTP/1.1 request] --> B{Is the method CONNECT?}
    B -- Yes --> C[Authority-form: host:port]
    B -- No --> D{OPTIONS for the whole server?}
    D -- Yes --> E[Asterisk-form: *]
    D -- No --> F{Sending HTTP request to a forward proxy?}
    F -- Yes --> G[Absolute-form: scheme://authority/path?query]
    F -- No --> H[Origin-form: /path?query]
```

These are selection rules **for standard scenarios** and do not replace all HTTP exceptions and specifications. In particular, a **reverse proxy** on the server side typically receives origin-form from clients, while a client-side **forward proxy** uses absolute-form for non-tunneled HTTP.

| Context | Request-line sent by client | Notable additional component |
|---|---|---|
| Opening a page at origin | `GET /news/today HTTP/1.1` | `Host: news.example.test` |
| Searching at origin | `GET /search?q=http%20cache HTTP/1.1` | Query is inside the request-target |
| Sending HTTP via forward proxy | `GET http://news.example.test/news HTTP/1.1` | Proxy determines target from absolute URI |
| Establishing tunnel to HTTPS server | `CONNECT news.example.test:443 HTTP/1.1` | Proxy responds 2xx before relaying bytes over tunnel |
| Querying general server capabilities | `OPTIONS * HTTP/1.1` | Scope is not a single resource path |

### 4.1. `Host` and how the final target is identified

HTTP/1.1 requires the client to send the **`Host`** header. In an origin-form request, host information is absent from the request-target, making `Host` especially critical for the server to identify the virtual host. How the port is represented must match the authority of the target URI: non-default ports usually appear like `Host: api.example.test:8443`.

An HTTP/1.1 server must respond with **`400 Bad Request`** if a request lacks `Host`, has multiple `Host` header lines, or has an invalid `Host` value. For example:

```http
GET /account HTTP/1.1
Host: api.example.test
Host: attacker.example.test

```

These are not two valid choices for the server to pick between. With absolute-form through a forward proxy, the URI in the request-target provides the authoritative authority as explained; when forwarding, the proxy must generate a consistent `Host`.

Do not confuse the **network connection address** with the **target URI's authority**. A client may connect to the IP of a CDN or load balancer; `Host` still identifies the target website. A reverse proxy may forward to an internal upstream with a different hostname, but that does not automatically change the URI the client requested. If a system uses `Forwarded` or `X-Forwarded-Host`, those values must only be trusted when managed by a trusted proxy per system configuration.

### 4.2. Reconstructing the target URI from the message

In origin-form, the request-line contains only `/path?query`. The server needs the **scheme** and **authority** from the access context and verified metadata to determine the target URI. For example:

```text
Connection info: HTTPS to virtual host api.example.test, port 443
Request-line:    GET /orders/42?view=compact HTTP/1.1
Host:            api.example.test

Target URI:      https://api.example.test/orders/42?view=compact
```

With absolute-form, the URI is already in the request-target; with authority-form, the target is the tunnel endpoint; with asterisk-form, the request targets the server as a whole. How scheme/authority are reconstructed is also affected by gateway, proxy, and actual connection configuration. Do not infer `https` solely because the port is `443`, or `http` solely because the request-target string contains no scheme.

## 5. Syntax, percent-encoding, and error-prone parsing cases

The request-target is a string with explicit syntax. Reserved URI characters must be placed in their proper roles, especially when passing through routers, WAFs, reverse proxies, or caches.

| Illustrative string | Interpretation to preserve |
|---|---|
| `/search?q=hello%20world` | `%20` represents a space in the query value; do not insert raw spaces into the request-line |
| `/search?q=a%26b` | `%26` is an encoded `&` inside data, not a parameter separator |
| `/docs/v1%2Fbeta` | `%2F` is a percent-encoded slash; the effect of decoding on routing depends on the system |
| `/search?q=one+two` | Some `application/x-www-form-urlencoded` conventions use `+` for space; HTTP/URI does not apply that rule to every path/query |
| `/item?tag=a&tag=b` | Query has repeated keys; do not drop a value without knowing the application's contract |
| `/item?ref=%23section` | `%23` is a `#` character as query data; distinct from a browser URL `#section` fragment |

Several principles when constructing and handling request-targets:

1. **Use URI library APIs** to encode *each* path/query component properly rather than concatenating strings and encoding the entire URL. Encoding the whole string can break the delimiter roles of `/`, `?`, and `&`.
2. **Do not send raw spaces** in the request-line; encode whitespace inside data, e.g., `hello%20world`.
3. **Do not double-decode** or normalize paths using different rules in the proxy and the application. Differences can cause misrouting, access-control bypasses, or path traversal.
4. **Do not assume different URIs refer to the same resource**: query order, casing, trailing `/`, `%2F`, and Unicode representations can have distinct server-defined semantics.
5. **Keep fragments client-side**: `#tab=details` can drive browser UI, but does not belong in the request-target sent over HTTP.

### Encoding comparison example

Suppose a user searches for a product named `C++ & Java`. If the API defines parameter `q` using percent-encoding rules, a proper request might be:

```http
GET /search?q=C%2B%2B%20%26%20Java HTTP/1.1
Host: shop.example.test

```

Do not send `GET /search?q=C++ & Java HTTP/1.1`: raw spaces break the request-line, an unencoded `&` can be parsed as a parameter delimiter, and `+` signs may be interpreted as spaces by form parsers. **How data is encoded** directly affects the target parsed by the server.

## 6. How does request-target relate to responses, caching, and redirects?

The target resource is identified before the server decides what to return. Therefore, the same request-target can yield different responses depending on method, permissions, conditional headers, and data state.

**Conditional GET example:**

```http
GET /articles/42?lang=vi HTTP/1.1
Host: docs.example.test
If-None-Match: "article42-v3-vi"
Accept: text/html

```

- The request-target `/articles/42?lang=vi` identifies the requested resource; `If-None-Match` does not change the target.
- If the ETag condition matches and applicable HTTP conditions are met, the server may return `304 Not Modified` so the client reuses its stored copy; if the content differs, it typically returns `200 OK` with the new representation.
- With `Accept-Language`, `Accept-Encoding`, or `Accept`, the server can select representation variants for the same resource; `Vary` in the response tells caches which request headers affect variant selection. Content negotiation headers **do not modify the request-target string itself**.
- A standard cache distinguishes different target URIs (including queries per cache-key rules). Do not merge `/articles/42?lang=vi` and `/articles/42?lang=en` without basis in system policy.

**Redirect example:**

```http
GET /old-guide HTTP/1.1
Host: docs.example.test

HTTP/1.1 308 Permanent Redirect
Location: /guides/http

```

*The two blocks in the example represent the request and response respectively; they are placed close together for easy comparison.* `Location: /guides/http` is a relative URI reference in the response. If the client decides to follow the redirect, it creates **a new request** to `/guides/http`, preserving or adjusting the method according to the redirect status semantics. The old request-target `/old-guide` does not mutate mid-flight inside the current request. For cross-host redirects, the client must also determine the appropriate authority and headers for the subsequent request.

## 7. Comparison with HTTP/2 and HTTP/3

HTTP/2 and HTTP/3 preserve the concepts of **method**, **target URI**, and **target resource**, but do not transmit the text line `GET /path HTTP/1.1` on the wire. Request components are placed into **pseudo-header fields** in the header block. Standard request example:

```text
:method: GET
:scheme: https
:authority: docs.example.test
:path: /guides/http?edition=2026
accept: text/html
```

This is a **logical representation** for learning how to read requests, not a wire dump. HTTP/2 compresses headers with HPACK; HTTP/3 uses QPACK. Compared to HTTP/1.1:

| Meaning | Typical HTTP/1.1 | Typical HTTP/2 / HTTP/3 |
|---|---|---|
| Method | In the request-line | `:method` |
| Scheme | From connection context / target URI | `:scheme` |
| Authority | `Host` header | `:authority` |
| Path and query | Origin-form request-target | `:path` |
| Version | `HTTP/1.1` in the request-line | Determined by the connection protocol; no request-line |

**Special cases:** For `OPTIONS *`, `:path` can hold the value `*`. For traditional `CONNECT`, HTTP/2/3 use `:method: CONNECT` with `:authority: host:port` and do not send `:scheme`/`:path` like a regular request. **Extended CONNECT** mechanisms are advanced exceptions with their own rules; do not use the example above to conclude every CONNECT uses the same set of pseudo-headers.

Because different versions have different representations, when translating between HTTP/1.1 and HTTP/2/3, a gateway must preserve **the target URI and authority semantics**, avoiding constructing URLs from conflicting fields or forwarding invalid connection-specific headers.

## 8. Hands-on request inspection with `curl`

The commands below demonstrate how to create requests **in an environment you control**. Assume there is a web server at `http://localhost:8080`. Depending on the server, the specific result may be `200`, `404`, `405`, or another code; the goal is to observe **the request-line and headers**, not to verify a fixed status code.

### 8.1. Observing origin-form

```bash
curl --http1.1 -v 'http://localhost:8080/catalog/items?category=books&page=2'
```

In the verbose output, you may see a representation similar to:

```http
GET /catalog/items?category=books&page=2 HTTP/1.1
Host: localhost:8080

```

`curl -v` also displays several headers automatically added by the tool. The `Host` line includes the port because `8080` differs from the default HTTP port.

### 8.2. Observing absolute-form through an HTTP forward proxy

Suppose you have a test proxy listening at `127.0.0.1:3128`:

```bash
curl --http1.1 -v --proxy http://127.0.0.1:3128 \
  'http://catalog.example.test:8080/books?sort=popular'
```

The message sent **to the proxy** typically has the request-line:

```http
GET http://catalog.example.test:8080/books?sort=popular HTTP/1.1
Host: catalog.example.test:8080

```

The hostname and proxy here represent a hypothetical environment. Do not run the command unless an authorized proxy is configured. Environment settings such as `NO_PROXY` or `curl` configuration can alter the connection path; when debugging, always check where the request was actually sent.

### 8.3. Observing authority-form in an HTTPS tunnel

With the same test proxy, if requesting `https://api.example.test/`:

```bash
curl --http1.1 -v --proxy http://127.0.0.1:3128 \
  'https://api.example.test/orders/42'
```

`curl` typically sends `CONNECT api.example.test:443 HTTP/1.1` to the HTTP proxy first. Once the tunnel and TLS succeed, it sends the HTTP request inside the tunnel. If the proxy requires authentication, rejects CONNECT, or the test domain cannot be resolved, the command will fail; this does not indicate invalid authority-form syntax.

### 8.4. Sending OPTIONS to the server in general

```bash
curl --http1.1 -i -X OPTIONS --request-target '*' http://localhost:8080/
```

Depending on the `curl` version and server, this command lets you observe `OPTIONS * HTTP/1.1`; some servers do not support this operation. Writing `curl -X OPTIONS http://localhost:8080/orders` instead sends `OPTIONS /orders` in origin-form.

## 9. Diagnosing request-target and routing errors

| Symptom | Request-target/authority analysis to perform |
|---|---|
| `400 Bad Request` | Check request-line format, whitespace characters, missing/duplicate/invalid `Host`, invalid URI syntax |
| `404 Not Found` | Check target host, path, query, trailing slash, and proxy rewrites; may also be due to application policy |
| `405 Method Not Allowed` | Target may be valid, but method is unsupported for the resource; check `Allow` in response |
| `421 Misdirected Request` | Current connection/server does not match the authority targeted by the request |
| `502 Bad Gateway` | Proxy/gateway failed to get a valid response from upstream; check target URI, forwarding config, and connection |
| `403 Forbidden` on `CONNECT` | Proxy may reject the tunnel by policy; check host, port, and access rights |
| Wrong virtual host | Compare `Host`, authority in absolute-form, TLS SNI, and ingress/reverse proxy configuration |
| Cache returns wrong data | Compare scheme, authority, path, query, `Vary`, and cache key generation rules |

Routing failures do not necessarily produce an HTTP response: DNS failure, TLS handshake errors, or timeouts can happen **before a status code exists**. Log structured fields for method, validated target URI, status, request ID, and actual upstream, while redacting sensitive data in paths, queries, and tokens.

### Discrepancies between proxy and application are a security issue

Two request-processing components may decode or normalize URIs differently. For example, a proxy enforces a policy on `/private/`, while the application decodes `%2F` or `..` segments into a different path, creating an access-control bypass risk. Similarly, a system that treats an untrusted `Host` as safe and uses it directly to generate redirects or absolute links can suffer wrong-host redirection vulnerabilities.

The prevention principle is to **normalize and validate URIs/authorities consistently**, trust metadata only from trusted proxies, strictly enforce an allowlist of valid hosts, and never feed an unvalidated `Host` or request-target into security decisions.

## 10. Exercises on identifying request-target

### Exercise 1 — Classify the form of each message

Identify the request-target form, the target resource/endpoint, and the appropriate context:

```http
# A
GET /images/logo.svg?v=4 HTTP/1.1
Host: cdn.example.test

# B
GET http://archive.example.test:8080/files HTTP/1.1
Host: archive.example.test:8080

# C
CONNECT archive.example.test:443 HTTP/1.1
Host: archive.example.test:443

# D
OPTIONS * HTTP/1.1
Host: archive.example.test
```

**Answer:** A is **origin-form**, a request to `/images/logo.svg` with query `v=4` on `cdn.example.test`. B is **absolute-form**, appropriate when a client sends HTTP to a forward proxy; the full URI points to `archive.example.test:8080/files`. C is **authority-form** used for `CONNECT`, requesting the proxy to open a tunnel to `archive.example.test:443`. D is **asterisk-form** in `OPTIONS *`, querying capabilities of the `archive.example.test` server in general. Lines starting with `# A`, `# B`... are only **exercise labels**, not part of actual HTTP messages.

### Exercise 2 — Spot the mistakes

Suppose a client makes a direct HTTP/1.1 call to an origin server. What is wrong with the following lines?

```http
GET products?tag=java HTTP/1.1
Host: shop.example.test
```

**Answer:** Origin-form is missing the leading `/` of the path. If the intended path is `/products`, the request-line must be `GET /products?tag=java HTTP/1.1`.

```http
GET /articles#summary HTTP/1.1
Host: docs.example.test
```

**Answer:** The fragment `#summary` does not belong in the request-target sent over HTTP. If the browser URL is `https://docs.example.test/articles#summary`, the request-line must be `GET /articles HTTP/1.1`. If `#` is genuine path data, it must be encoded according to URI rules.

```http
GET /account HTTP/1.1
Host: shop.example.test
Host: admin.example.test
```

**Answer:** Two `Host` lines are invalid in HTTP/1.1; the server must respond `400 Bad Request`. The client must send exactly one valid authority value.

### Exercise 3 — Inferring across transport hops

A client wants to call `https://payments.example.test/checkout?order=42` through an HTTP forward proxy. State the request-target the proxy receives **before TLS**, and the request-target going to the origin **inside the tunnel** after the TLS connection succeeds, assuming both hops use HTTP/1.1.

**Answer:** First, the client sends `CONNECT payments.example.test:443 HTTP/1.1` to the proxy — **authority-form**. After a 2xx response to CONNECT and a successful TLS handshake, the client sends `GET /checkout?order=42 HTTP/1.1` with `Host: payments.example.test` inside the tunnel — **origin-form**. The proxy relays tunnel data without needing to know the encrypted path. The two request-lines correspond to **two distinct purposes**: creating a tunnel and retrieving a resource.

## Key Takeaways

- **Origin-form**: `/path?query` — standard request to an origin server.
- **Absolute-form**: `scheme://authority/path?query` — client sending HTTP via a forward proxy.
- **Authority-form**: `host:port` — `CONNECT` establishing a tunnel.
- **Asterisk-form**: `*` — `OPTIONS *` querying the server in general.

The request-target is **the target expressed in the HTTP/1.1 request-line**, while the **target URI** is the identity of the requested resource/target after considering scheme, authority, and context. When diagnosing HTTP errors, always inspect **method + request-target + Host + proxy path** before drawing conclusions about routing, caching, or responses.

**Authoritative references:** RFC 9112 (*HTTP/1.1*, especially sections on `request-target` and `Host`), RFC 9110 (*HTTP Semantics*, target URI, methods, and conditional requests), RFC 3986 (*URI Generic Syntax*), RFC 9113 (*HTTP/2*), and RFC 9114 (*HTTP/3*).
