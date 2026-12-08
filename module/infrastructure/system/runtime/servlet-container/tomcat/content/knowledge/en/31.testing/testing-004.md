# Testing HTTP Headers, Encoding, Cookies, and Redirects

A Java application deployed to **Apache Tomcat** can return HTTP 200 and pass unit tests yet fail in real use: Vietnamese text turns into `�`, login sessions vanish after an HTTPS redirect, cookies lack `Secure`, browsers block CORS, caches store private user data, or a POST unexpectedly replays after a redirect. These failures lie in the **HTTP contract across client, proxy, Connector, Servlet, and browser**, not inside business methods alone.

This lesson belongs to the **Testing** chapter of the **RUNTIME_SERVLET_CONTAINER_TOMCAT** module and focuses on end-to-end HTTP verification when Tomcat serves a Java Servlet/Jakarta web application: request and response headers, charset/byte encoding, content compression, cookies and session security, redirect semantics, proxy/TLS effects, and repeatable automated tests. Examples use **Tomcat 11.x / Jakarta Servlet 6.1 / Java 17+**; lab examples assume a `shop.war` artifact at base URL `http://127.0.0.1:8080/shop`, unless noted otherwise.

**Core principle:** Never check only "header exists" or "status is 200." Verify **exact values, conditions of presence, mandatory absence when required, client-received state, full redirect chains, and browser enforcement** at the appropriate HTTP layer.

## 1. At Which Boundaries Should You Test?

### 1.1. Request Path Diagram

~~~mermaid
flowchart LR
    B[Browser / API client] --> E[CDN / Ingress / Reverse Proxy]
    E --> C[Tomcat HTTP Connector]
    C --> F[Valves + Filters]
    F --> S[Servlet / JSP / Application]
    S --> A[(Session / DB / Other services)]
    S --> F
    F --> C
    C --> E
    E --> B
~~~

This path explains why a header set by a Servlet can be rewritten or stripped by a proxy, why external `https` becomes `http` at the backend, or why `Set-Cookie` looks right when hitting Tomcat directly yet breaks through a CDN.

### 1.2. Three Testing Layers

| Layer | Where Called? | What Bugs It Catches |
|---|---|---|
| Unit / Servlet API | Mocked Filter/Servlet processing | Header-setting logic, status selection, URL construction |
| Integration over HTTP sockets | Running Tomcat with real HTTP client | Connector, parser, encoding, cookies, redirects |
| End-to-end via proxy/TLS/browser | Production-like domains and topology | TLS termination, CORS, `SameSite`, cookie store, caching, redirects |

A `MockHttpServletResponse` confirms code called `setHeader`, yet **never proves wire bytes** or that proxies/CDNs preserve the header. Encoding, cookie, and redirect tests require real HTTP verification.

### 1.3. Define the HTTP Contract First

Sample contract for `/shop`:

- `GET /api/products` returns JSON with `Content-Type: application/json` and UTF-8 bytes.
- Valid `POST /api/orders` returns 201 (API) or 303 to a confirmation page (form UI), by design.
- `POST /login` sets the session cookie only over HTTPS, with `Secure`, `HttpOnly`, and configured `SameSite`.
- `GET /account` forbids public caching and returns no private data without a valid session.
- Post-login redirects target only allowlisted internal paths, never arbitrary external domains.
- HTTP→HTTPS redirects happen at the intended edge/Connector layer without infinite loops.
- Browser CORS preflight permits only allowlisted origins; never wildcard `*` with credentials.

**These criteria are contract examples**, not universal rules forcing every Tomcat app to share identical status codes or cookie names.

### 1.4. Every Test Must Know What It Is Observing

~~~text
run_id: http-contract-2026-11
environment: staging
tomcat_version: 11.x
jdk_version: 21
war_build: shop-build-42
base_direct_url: http://127.0.0.1:8080/shop
base_public_url: https://shop.example.test/shop
client: curl / Java HttpClient / browser
protocol: HTTP/1.1 or HTTP/2
proxy_tls_termination: enabled
expected_contract_version: v3
~~~

When bugs appear only in production, these details isolate confounding factors like caching, redirect rewriting, browser differences, and Tomcat version drift.

## 2. Foundational Rules of HTTP Headers

### 2.1. Requests and Responses Play Distinct Roles

Example request:

~~~http
GET /shop/api/products?q=caf%C3%A9 HTTP/1.1
Host: shop.example.test
Accept: application/json
Accept-Language: vi-VN,vi;q=0.9
Accept-Encoding: gzip
Cookie: JSESSIONID=example-session-id

~~~

Example response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
Vary: Accept-Encoding

{"query":"café","items":[]}
~~~

These are illustrative messages; not every response carries `Vary` or `Content-Length`. HTTP/2 uses binary framing and pseudo-headers, so tools may **display** HTTP/2 headers differently from HTTP/1.1 wire syntax.

### 2.2. Header Names Are Case-Insensitive

`Content-Type`, `content-type`, and `CONTENT-TYPE` represent the identical HTTP field name. Tests must not fail just because a proxy lowercases header names.

In Jakarta Servlet:

~~~java
String contentType = request.getHeader("content-type");
~~~

In HTTP client tests, use your client library's case-insensitive lookup API instead of raw case-sensitive string matching like `"Content-Type:"` on text dumps.

### 2.3. Single-Valued vs. Multi-Valued Headers

Responses may emit multiple header lines with the same name:

~~~http
Set-Cookie: JSESSIONID=abc; Path=/shop; HttpOnly; Secure
Set-Cookie: theme=dark; Path=/shop; SameSite=Lax
~~~

**Never join multiple `Set-Cookie` headers with commas and parse them via `split(",")`.** Commas appear inside valid attributes such as `Expires`, and `Set-Cookie` has special folding exceptions. Always retrieve **lists** of header values via the HTTP client API or a dedicated cookie parser.

In Servlets, `response.addHeader(name, value)` appends a value, whereas `response.setHeader(name, value)` replaces existing values per the Servlet API. Tests should catch Filters accidentally overwriting headers set earlier by the application.

### 2.4. Do Not Depend on Header Ordering

HTTP headers have no fixed wire order. Proxies may reorder headers, split or fold certain list-valued fields, or inject `Date` and `Via`. Assert semantic values rather than line-by-line positional text diffs.

Important exception: fields like `Set-Cookie` must retain separate header entries, and certain list-valued fields have distinct semantics; do not write custom naive header-merging code.

### 2.5. Hop-by-Hop vs. End-to-End Headers

`Connection`, `Keep-Alive`, `Transfer-Encoding`, and other hop-by-hop headers may be consumed or stripped by proxies, and carry special restrictions under HTTP/2.

Never assert that `Connection: keep-alive` appears in every response; under HTTP/2 that is protocol-invalid. Test against the real negotiated protocol rather than forcing HTTP/1.1 text templates onto every transport.

### 2.6. Never Expose Sensitive Data in Header Tests

Never use production tokens or real `JSESSIONID` values in test fixtures. Use dedicated staging accounts, redact `Authorization`, `Cookie`, and `Set-Cookie` in reports/logs, and never commit cookie jars holding active sessions to Git.

## 3. Inspecting Response Headers with `curl`

### 3.1. Viewing Status and All Response Headers

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  http://127.0.0.1:8080/shop/api/products
~~~

`--dump-header -` writes headers to stdout while `--output /dev/null` discards the body. This syntax suits Unix shells; on Windows PowerShell, ensure you invoke `curl.exe` explicitly rather than a shell alias. Inspect the final response headers when proxies emit interim statuses like `100 Continue`.

### 3.2. Sending Controlled Request Headers

~~~bash
curl --silent --show-error \
  --header "Accept: application/json" \
  --header "Accept-Language: vi-VN" \
  --dump-header - \
  --output /dev/null \
  http://127.0.0.1:8080/shop/api/products
~~~

Verify that the server returns the contracted `Content-Type` and applies localization if supported. Sending `Accept-Language: vi-VN` **does not force** an app to translate output into Vietnamese if it lacks localization logic.

### 3.3. Inspecting Raw Request/Response Traces When Needed

~~~bash
curl --verbose \
  --output /dev/null \
  http://127.0.0.1:8080/shop/api/products
~~~

`--verbose` helps debug protocol versions, TLS, redirects, and headers, yet can expose credentials or cookies. Run it only with test secrets and never paste raw traces into public channels. Be even more cautious with `--trace`, which dumps bodies as well.

### 3.4. Do Not Confuse `HEAD` with `GET`

~~~bash
curl --head \
  http://127.0.0.1:8080/shop/api/products
~~~

`--head` sends a `HEAD` request. A Servlet or framework may handle `HEAD` differently from `GET` (or Tomcat/Servlet API may synthesize `HEAD` via `doGet`). **Never treat `HEAD` as complete proof of `GET` behavior.** To inspect `GET` headers cleanly, use `--dump-header - --output /dev/null` without changing the method.

### 3.5. Assert Programmatically, Never by Eyeball

Automated checks should verify:

- Status matches the scenario.
- `Content-Type` has the expected MIME type and charset when required.
- No conflicting or sensitive leaked headers.
- `Cache-Control` matches public vs. private endpoint policies.
- `Set-Cookie` has exact entries and security attributes.
- `Location` is accurate on redirects.
- Security headers appear only under right conditions (e.g., HSTS on HTTPS).

Avoid brittle assertions like "output contains `200`" that can match body content or timestamps.

## 4. `Content-Type`, `Accept`, Caching, and Negotiation

### 4.1. MIME Type vs. Charset

~~~http
Content-Type: text/html; charset=UTF-8
Content-Type: application/json
Content-Type: application/octet-stream
~~~

`Content-Type` identifies the **representation media type**. `charset`, when applicable, specifies how characters map to bytes. `Accept` states what media types the client prefers; servers may return `406 Not Acceptable` or fall back per negotiation contract.

Under current HTTP/JSON standards, `application/json` defaults to UTF-8 and the `charset` parameter is neither standard nor meaningful the way it is for `text/*`. **Verify valid UTF-8 JSON bytes and decoded strings** rather than requiring literal `charset=UTF-8` on every JSON header.

### 4.2. `Content-Language`

~~~http
Content-Language: vi
~~~

This header describes the human language of the representation, **not character encoding**. `Content-Language: vi` does not guarantee UTF-8 bytes, and `Accept-Language: vi-VN` does not affect URL decoding.

### 4.3. `Cache-Control` and Private User Data

For account or session-specific pages:

~~~http
Cache-Control: no-store
~~~

`no-store` prevents caches from storing the representation. Public responses may use `public, max-age=...` with `ETag`/`Last-Modified`, provided the content is genuinely public and independent of `Cookie`/`Authorization`.

Tests should prove:

- Private content is never cached and served to another user.
- `304 Not Modified` appears only when conditional validators match.
- `Vary` lists required negotiation dimensions whenever shared caches rely on them.
- Responses bearing `Set-Cookie` are never stored by shared caches in a way that leaks sessions.

Never assume every HTTP 200 is safely cacheable or that every response with cookies is safe behind a CDN.

### 4.4. Testing `ETag` and Conditional `GET`

~~~bash
curl -i \
  -H 'If-None-Match: "example-revision-7"' \
  http://127.0.0.1:8080/shop/api/products
~~~

This ETag is illustrative; the endpoint must emit and validate real ETags. When validators match, the server may return `304` without a body. Check cache headers on both 200 and 304 responses under the same contract.

### 4.5. Range Requests and `Content-Length`

For download endpoints:

- When present, `Content-Length` must match the transmitted representation byte count per HTTP rules, never Java `String.length()`.
- `Content-Range` and `206 Partial Content` must be accurate for supported byte ranges.
- HTTP/1.1 `Transfer-Encoding: chunked` or HTTP/2 framing may omit `Content-Length`.
- Compression or proxy buffering can alter transmitted lengths.

Do not assert a hardcoded `Content-Length` on arbitrary dynamic responses.

## 5. Security Headers: Test Under the Right Conditions

### 5.1. Common Security Headers

| Header | Purpose | Key Test |
|---|---|---|
| `Strict-Transport-Security` | HSTS: tells browsers to enforce HTTPS | Served only over HTTPS; accurate `max-age` and scope |
| `X-Content-Type-Options: nosniff` | Prevents MIME sniffing | Present on endpoints requiring policy |
| `Content-Security-Policy` | Restricts script/style/frame/resource origins | Tight enough without breaking valid UI |
| `X-Frame-Options` | Legacy clickjacking defense | `DENY`/`SAMEORIGIN` or equivalent CSP `frame-ancestors` |
| `Referrer-Policy` | Controls `Referer` leakage | Matches policy and browser behavior |
| `Permissions-Policy` | Restricts browser feature APIs | Valid syntax and scope |
| `Cache-Control` | Prevents storing sensitive responses | `no-store` / `private` behavior |
| `Access-Control-Allow-*` | CORS | Only allowed origins/methods/headers; accurate preflight |

No single header checklist fits every application or API. CSP for HTML differs from JSON APIs, and HSTS must account for subdomains and HTTPS topology.

### 5.2. Tomcat `HttpHeaderSecurityFilter`

Tomcat 11 includes `org.apache.catalina.filters.HttpHeaderSecurityFilter` to add HSTS, anti-clickjacking headers, and `nosniff`. Sample webapp snippet:

~~~xml
<filter>
    <filter-name>securityHeaders</filter-name>
    <filter-class>org.apache.catalina.filters.HttpHeaderSecurityFilter</filter-class>
    <async-supported>true</async-supported>
    <init-param>
        <param-name>hstsMaxAgeSeconds</param-name>
        <param-value>31536000</param-value>
    </init-param>
    <init-param>
        <param-name>antiClickJackingOption</param-name>
        <param-value>SAMEORIGIN</param-value>
    </init-param>
</filter>
<filter-mapping>
    <filter-name>securityHeaders</filter-name>
    <url-pattern>/*</url-pattern>
</filter-mapping>
~~~

This is a **`web.xml` excerpt**, not a complete descriptor. The filter adds HSTS only when the request is recognized as **secure**. If TLS terminates at a reverse proxy while Tomcat is not configured to trust the proxy scheme, `HSTS` may vanish even though the public site is HTTPS; test both proxy and `RemoteIpValve`.

### 5.3. HSTS and Safe Testing

Example:

~~~http
Strict-Transport-Security: max-age=31536000; includeSubDomains
~~~

This is a strong commitment. Before enabling it on a real domain, verify **every affected subdomain** supports stable HTTPS. Never enable `preload` or `includeSubDomains` in production just to satisfy a check, because browsers cache the policy long-term and can cause prolonged outages.

In CI, assert HSTS on HTTPS staging and assert HSTS **is omitted by the filter** on requests not marked secure (unless the edge sets it separately).

### 5.4. CORS and Preflight

Suppose a browser SPA on `https://ui.example.test` calls an API at `https://api.example.test`:

~~~http
OPTIONS /shop/api/orders HTTP/1.1
Origin: https://ui.example.test
Access-Control-Request-Method: POST
Access-Control-Request-Headers: content-type,x-request-id
~~~

A contract-compliant response may include:

~~~http
HTTP/1.1 204 No Content
Access-Control-Allow-Origin: https://ui.example.test
Access-Control-Allow-Methods: GET, POST, OPTIONS
Access-Control-Allow-Headers: content-type,x-request-id
Access-Control-Allow-Credentials: true
Vary: Origin
~~~

This illustrates a **CORS implementation**, not Tomcat defaults. When allowing credentials, **never** return `Access-Control-Allow-Origin: *`; browsers block it by spec. `Vary: Origin` prevents caches from serving one origin's CORS response to another.

### 5.5. Testing CORS with `curl` Alone Is Insufficient

~~~bash
curl -i -X OPTIONS \
  -H 'Origin: https://ui.example.test' \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type' \
  https://api.example.test/shop/api/orders
~~~

`curl` displays responses even when a browser would block CORS. Add real browser tests (Playwright/Selenium or equivalent) to verify **browser enforcement** and credentials mode.

### 5.6. Negative CORS Scenarios to Test

- Unlisted `Origin`.
- Disallowed request method.
- Disallowed request header.
- Preflight with credentials and invalid origin.
- Redirects during preflight or across origins.
- Cache serving Origin A's response to Origin B.

Disallowed requests need not all return 403; CORS implementations often omit allow headers so the browser blocks access. Define expected outcomes per policy.

## 6. Reading and Writing Vietnamese: Response Charset

### 6.1. Java Characters Differ from HTTP Wire Bytes

A Java `String` holds characters, whereas HTTP transmits bytes. If the server encodes UTF-8 while the client decodes ISO-8859-1, `Đặng, cà phê, tiếng Việt` turns into garbled mojibake.

Tests must compare **decoded Unicode strings** and/or exact UTF-8 byte sequences, never just filenames or `Content-Type` header presence.

### 6.2. Configure Response Encoding Before Calling `getWriter`

Servlet example:

~~~java
@Override
protected void doGet(HttpServletRequest req,
                     HttpServletResponse resp)
        throws IOException {
    resp.setContentType("text/plain; charset=UTF-8");
    resp.getWriter().write("Xin chào, cà phê sữa đá!");
}
~~~

Call `setContentType` and `setCharacterEncoding` **before `getWriter()` and before the response commits**. Changing encoding after obtaining the writer has no effect. Under Jakarta Servlet 6.1, if no charset is set, the writer defaults to ISO-8859-1 unless configured otherwise.

### 6.3. Never Mix `Writer` and `OutputStream`

~~~java
resp.getWriter();       // For text with character encoding
resp.getOutputStream(); // For raw bytes
~~~

Do not call both on the same response unless legally reset. For binary downloads, use `getOutputStream()` with `application/octet-stream` or the exact binary MIME type—never convert bytes to `String` and write through a writer.

### 6.4. Setting Default Encoding in `web.xml`

For Servlet webapps:

~~~xml
<request-character-encoding>UTF-8</request-character-encoding>
<response-character-encoding>UTF-8</response-character-encoding>
~~~

This is a **fragment inside `<web-app>`**, not a full `web.xml`. Defaults help, yet still test Servlets/Filters that override charsets as well as non-text binary responses.

### 6.5. Testing with `curl`

~~~bash
curl --silent --show-error \
  --dump-header /tmp/shop-headers.txt \
  --output /tmp/shop-body.txt \
  http://127.0.0.1:8080/shop/api/message
~~~

Inspect headers, UTF-8 decoded body, and exact raw bytes. On Unix, use `xxd` or a hex viewer; never blame server encoding on a terminal font missing Unicode glyphs.

A solid assertion compares the full UTF-8 string `"Xin chào, cà phê sữa đá!"` including tone marks, not merely an ASCII substring like `"Xin chao"`.

## 7. Request Body, Form, and Query String Encoding

### 7.1. Distinguish Three Input Paths

| Component | Example | What Governs Decoding |
|---|---|---|
| URI path | `/shop/products/caf%C3%A9` | Tomcat Connector URI decoding / routing |
| Query string | `?q=caf%C3%A9` | `URIEncoding` / Connector query parameter handling |
| Form body | `q=caf%C3%A9` with `application/x-www-form-urlencoded` | `Content-Type` charset or request character encoding |
| JSON body | `{"q":"café"}` | JSON parser / application reading UTF-8 |
| Multipart | File + form fields | Multipart parser and per-part content types |

**Never assume one setting decodes every path identically.** Tomcat 11's HTTP Connector defaults `URIEncoding` to UTF-8 and `useBodyEncodingForURI` to `false`: body encoding does not automatically govern query string decoding.

### 7.2. Set Request Character Encoding Before Reading Parameters

Example:

~~~java
@Override
protected void doPost(HttpServletRequest req,
                      HttpServletResponse resp)
        throws IOException {
    req.setCharacterEncoding("UTF-8");
    String name = req.getParameter("name");

    resp.setContentType("text/plain; charset=UTF-8");
    resp.getWriter().write(name == null ? "" : name);
}
~~~

For form bodies, `setCharacterEncoding` must run **before** `getParameter` or `getReader` to affect parameter parsing per Servlet rules. If an earlier filter or auth middleware already read parameters, setting encoding afterward cannot undo corrupted decoding.

You can use Tomcat's `SetCharacterEncodingFilter` or webapp defaults, still testing filter ordering on live requests.

### 7.3. Sending UTF-8 Forms with `curl`

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/x-www-form-urlencoded; charset=UTF-8' \
  --data-urlencode 'name=Trần Nhật Minh' \
  http://127.0.0.1:8080/shop/api/form-echo
~~~

`/api/form-echo` is illustrative. `--data-urlencode` encodes form fields cleanly; compare output against the original Unicode string.

Also test strings such as:

- `"Tiếng Việt có dấu: Đỗ Thị Ánh"`.
- `"A+B & C=D"`: literal `+` represents a space in form encoding unless `%2B`-encoded.
- `"100% đúng"`: `%` requires percent-encoding.
- `"日本語/한국어/🙂"`: non-ASCII scripts and surrogate pairs.
- Empty strings, combining marks, and newlines where allowed by contract.

### 7.4. Accented Query Strings

~~~bash
curl --get \
  --data-urlencode 'q=cà phê sữa đá' \
  --dump-header - \
  http://127.0.0.1:8080/shop/api/search
~~~

`curl --get --data-urlencode` appends encoded pairs to the query string. Compare `request.getParameter("q")` against the expected string. On mismatch, inspect `URIEncoding` and upstream double-encoding rather than changing GET `Content-Type`.

### 7.5. `+` and `%20` Differ Across Contexts

In `application/x-www-form-urlencoded`, `+` denotes a space and a literal plus encodes as `%2B`. In URI paths, `+` is not automatically a space.

A common bug is running form URL decoding over **the entire URI path**, corrupting resource keys. Test path, query, and form decoding separately, especially with keys containing `+`, `%2F`, or percent-encoded characters.

### 7.6. JSON Requests Are Not Form Parameters

~~~bash
curl -i \
  -X POST \
  -H 'Content-Type: application/json' \
  --data-binary '{"name":"Hà Nội","note":"cà phê"}' \
  http://127.0.0.1:8080/shop/api/json-echo
~~~

Parse JSON bodies using a JSON library rather than expecting `request.getParameter("name")` to read JSON. Handle wire JSON as UTF-8; reading `InputStream` bytes into `new String(bytes)` without specifying UTF-8 relies dangerously on platform defaults.

### 7.7. Testing Malformed Input Encodings

Go beyond the happy path; test:

- Invalid UTF-8 byte sequences.
- Malformed percent-encoding in URIs.
- Mismatched legacy encodings violating contract.
- Double percent-encoded queries decoded twice.
- Unsupported charsets declared in `Content-Type`.
- Double-encoded JSON or HTML in the view layer.
- Emojis/Unicode hitting app/DB limits (collation or byte length).

Expected statuses are typically 400 or 415 per validation policy. Verify Tomcat and proxies fail **safely and consistently** without stack traces or random 500s on invalid client input.

## 8. URIs, Paths, and Reverse Proxies Alter Decoding

### 8.1. Why Paths Are Special

~~~http
GET /shop/api/items/caf%C3%A9 HTTP/1.1
Host: shop.example.test
~~~

Tomcat parses the URI, picks the Context, picks the Servlet mapping, and frameworks may further decode path variables. Apps frequently introduce bugs by calling `URLDecoder.decode` a second time on already-decoded values.

Test URLs both **directly against Tomcat** and through the proxy, as upstreams can normalize paths differently.

### 8.2. Encoded Slashes, Backslashes, and Path Traversal

Sequences like `%2F` or `%5C` are handled strictly by Connectors and proxies depending on security policies and versions. Some setups expose relaxed solidus options; never relax path-decoding rules solely because an old test expects raw slashes inside path segments.

Verify:

- Standard paths with valid UTF-8 characters.
- Dot segments (`..`) normalize safely without escaping context.
- Encoded separators cannot reach unintended resources.
- Direct Tomcat and proxy do not disagree on decoding/normalization.
- Invalid escapes or control characters are rejected safely.

Run negative tests only in staging/lab and avoid logging sensitive payloads.

### 8.3. `URIEncoding` Is Not Request Body Encoding

A Connector in `server.xml` may specify:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           URIEncoding="UTF-8"
           useBodyEncodingForURI="false" />
~~~

**Connector snippet only**, not a full `server.xml`. `URIEncoding="UTF-8"` is the Tomcat 11 default; declaring it documents the contract. `useBodyEncodingForURI="false"` decouples query decoding from body encoding. Test config changes using your standard restart/rollout workflow.

### 8.4. Host, Scheme, and Port After TLS Termination

For a public URL:

~~~text
https://shop.example.test/shop/login
      |
      | TLS termination
      v
http://tomcat-internal:8080/shop/login
~~~

Applications rely on `request.isSecure()`, `getScheme()`, `getServerName()`, and `getServerPort()` to construct redirects and `Secure` cookies. If Tomcat receives `http` from the proxy without trusted proxy handling, redirects can downgrade to `http://...:8080`.

Test:

- Public HTTPS base URL.
- Direct lab HTTP backend URL.
- Post-login redirect `Location`.
- Cookie `Secure`/`SameSite`.
- HSTS and security filters.
- Client IP in access logs when required by policy.

### 8.5. `RemoteIpValve`: Trust Only Identified Proxies

Tomcat's `RemoteIpValve` reads `X-Forwarded-For` and `X-Forwarded-Proto` within configured trust rules:

~~~xml
<Valve className="org.apache.catalina.valves.RemoteIpValve"
       remoteIpHeader="x-forwarded-for"
       protocolHeader="x-forwarded-proto"
       internalProxies="10.10.0.0/16" />
~~~

`10.10.0.0/16` is an example CIDR; substitute your real proxy subnet and never trust all private IPs blindly. The ingress proxy must strip/overwrite client-supplied forwarded headers before sending trusted values.

**Never test header spoofing against third-party systems.** In staging, simulate a client sending `X-Forwarded-Proto: https` directly to the backend and assert it **is ignored** when the peer is outside the trusted proxy set.

## 9. `Content-Encoding` Is Not Character Encoding

### 9.1. Distinguish the Two Axes

~~~http
Content-Type: text/plain; charset=UTF-8
Content-Encoding: gzip
Vary: Accept-Encoding
~~~

- `charset=UTF-8`: encodes **characters** into text bytes.
- `Content-Encoding: gzip`: compresses **representation bytes** for transfer/storage.
- `Accept-Encoding`: advertises content codings the client can decompress.
- `Transfer-Encoding`: HTTP/1.1 message-framing transfer coding, distinct from `gzip` content coding above.

A response can be both UTF-8 and gzipped. Checking only `Content-Type` misses double-compression bugs or missing `Vary` headers.

### 9.2. Tomcat Connector Compression

Tomcat's HTTP Connector supports `compression`, defaulting to `off` in Tomcat 11. To test compression in staging:

~~~xml
<Connector port="8080"
           protocol="HTTP/1.1"
           compression="on"
           compressionMinSize="2048"
           compressibleMimeType="text/plain,text/html,application/json" />
~~~

Snippet only; full configs require `Server`/`Service`/`Engine` elements. Even with gzip enabled, short responses, unlisted MIME types, clients omitting `Accept-Encoding: gzip`, pre-compressed responses, or `sendfile` paths produce uncompressed output.

### 9.3. Inspecting Compressed Responses with `curl`

~~~bash
curl --silent --show-error \
  --header 'Accept-Encoding: gzip' \
  --raw \
  --dump-header /tmp/gzip-headers.txt \
  --output /tmp/gzip-body.bin \
  http://127.0.0.1:8080/shop/api/large-text
~~~

`--raw` keeps `curl` from auto-decompressing; save binary bytes to a file instead of printing to the terminal. Assert `Content-Encoding: gzip` only when payload, MIME type, and size **meet compression thresholds**.

### 9.4. Verifying Clean Client Decompression

~~~bash
curl --silent --show-error \
  --compressed \
  --output /tmp/decompressed.txt \
  http://127.0.0.1:8080/shop/api/large-text
~~~

`--compressed` advertises supported encodings and decompresses automatically. Compare **decompressed text** against expected text rather than comparing compressed `Content-Length` to UTF-8 string length.

### 9.5. Essential Compression Tests

- `Accept-Encoding: gzip` on large eligible response → gzipped per policy.
- No `Accept-Encoding` → never assume gzip.
- Small payload below threshold → uncompressed.
- `204`/`304` responses carry no representation body like `200`.
- Edge proxies may compress even when Tomcat leaves compression off.
- `Vary: Accept-Encoding` matches caching rules.
- Never double-compress if the app/framework already set `Content-Encoding`.
- Where responses mix secrets with attacker-controlled reflection, evaluate BREACH-style side channels before enabling compression blindly.

## 10. Cookies: `Set-Cookie` Responses vs. `Cookie` Requests

### 10.1. `Set-Cookie` in Response, `Cookie` in Request

The server sets:

~~~http
Set-Cookie: JSESSIONID=example-123; Path=/shop; Secure; HttpOnly; SameSite=Lax
~~~

The client later sends back:

~~~http
Cookie: JSESSIONID=example-123
~~~

**The request `Cookie` header contains only `name=value` pairs**—never `Secure`, `HttpOnly`, `SameSite`, or `Path`. Those attributes instruct the user agent **how to store and send the cookie**, not strings echoed back to the server.

Asserting "request `Cookie` contains `Secure`" is therefore the wrong assertion. Inspect response `Set-Cookie` headers and verify cookie-jar/browser send behavior.

### 10.2. Attributes to Test

| Attribute | Meaning | Test |
|---|---|---|
| `Secure` | Sent only over secure channels per browser policy | Omitted on plaintext HTTP |
| `HttpOnly` | Inaccessible to `document.cookie` | Browser script cannot read it |
| `SameSite=Strict` | Blocks cross-site sending tightly | Cross-site navigation/POST restricted per policy |
| `SameSite=Lax` | Permits certain safe top-level cross-site navigations | Cross-site subresources/unsafe calls differ from top-level GET |
| `SameSite=None` | Permitted in cross-site contexts | Requires `Secure` for browser acceptance |
| `Path` | Restricts URL path scope | Matches context path or root per design |
| `Domain` | Restricts host/domain scope | Does not leak across sibling subdomains contrary to policy |
| `Max-Age` | Lifetime in seconds | Expiry, logout, session lifecycle |
| `Expires` | Wall-clock expiry timestamp | Clock/expiry checks and `Max-Age` precedence |
| `Partitioned` | Partitions cookies by top-level site in supporting browsers | CHIPS compatibility and `Secure` |
| `__Host-` / `__Secure-` prefixes | Browser-enforced naming constraints | `__Host-` enforces `Secure`, `Path=/`, no `Domain` |

`HttpOnly` **does not stop browsers from attaching cookies to HTTP requests** and does not replace CSRF defenses. `SameSite` is defense-in-depth, not a complete CSRF cure if exception flows or sibling-site vulnerabilities exist.

### 10.3. Host and Path Scoping

A cookie:

~~~http
Set-Cookie: theme=dark; Path=/shop; SameSite=Lax
~~~

is sent to `/shop` and subpaths, yet **not** to `/admin`. Omitting `Domain` normally scopes the cookie host-only, avoiding unnecessary subdomain exposure.

Retest session cookies whenever a WAR switches context from `/shop` to `/`. Many "logged out right after login" bugs stem from stale browser cookies holding an old `Path` or duplicate cookies across paths.

### 10.4. Cookie Name Prefixes

Sensitive cookies may consider prefixes:

~~~http
Set-Cookie: __Host-session=opaque; Secure; HttpOnly; Path=/; SameSite=Lax
~~~

`__Host-...` cookies require `Secure`, `Path=/`, and no `Domain` in supporting browsers. That scopes the cookie to the **host root**, not `/shop` alone. If multiple apps share a hostname with separate sessions, design names/scopes carefully instead of adding prefixes blindly.

### 10.5. Never Assume Browsers Accept Every `Set-Cookie`

Browsers drop cookies when:

- `SameSite=None` lacks `Secure`.
- Cookie prefix rules are violated.
- `Domain` mismatches host or targets a public suffix.
- Cookie exceeds size/quota limits or uses illegal characters.
- Third-party cookie blocking applies.
- Redirects or responses traverse another domain.
- Clock skew or `Max-Age=0` expires it immediately.

Tests therefore need **two checks**: valid `Set-Cookie` headers and proof that the browser actually **stores and replays** the cookie.

## 11. Creating Cookies in Jakarta Servlet and Tomcat

### 11.1. Application Cookie Example

Jakarta Servlet 6.1 supports `Cookie.setAttribute(...)` for attributes like `SameSite`:

~~~java
import jakarta.servlet.http.Cookie;

Cookie cookie = new Cookie("theme", "dark");
cookie.setPath("/shop");
cookie.setHttpOnly(true);
cookie.setSecure(true);
cookie.setMaxAge(3600);
cookie.setAttribute("SameSite", "Lax");

response.addCookie(cookie);
~~~

When using lab HTTP `http://127.0.0.1`, browsers apply vendor-specific localhost special cases; **never substitute localhost behavior for real HTTPS testing**. Test `Secure` cookies over a real HTTPS staging domain.

For Unicode or JSON cookie values, encode safely for cookie syntax (e.g., base64url or an app format); never stuff raw JSON with quotes/semicolons into cookies expecting consistent browser parsing.

### 11.2. `JSESSIONID` Differs from Custom Cookies

`JSESSIONID` is managed by the container/session manager. Configure session cookies in `web.xml`:

~~~xml
<session-config>
    <session-timeout>30</session-timeout>
    <cookie-config>
        <http-only>true</http-only>
        <secure>true</secure>
    </cookie-config>
</session-config>
~~~

Excerpt only, not a complete `web.xml`. Setting `secure=true` in a plain HTTP lab stops browsers from sending `JSESSIONID`, so test under HTTPS; never disable `Secure` in production just to make an HTTP lab pass.

### 11.3. `CookieProcessor` in Tomcat 11

In Context config, Tomcat 11 defaults to `org.apache.tomcat.util.http.Rfc6265CookieProcessor`. You can configure default `SameSite`:

~~~xml
<Context>
    <CookieProcessor
        className="org.apache.tomcat.util.http.Rfc6265CookieProcessor"
        sameSiteCookies="lax" />
</Context>
~~~

**Illustrative Context XML** to place in the proper Context config location. `sameSiteCookies` supports `unset` (default), `none`, `lax`, and `strict`. `unset` means Tomcat omits `SameSite` unless set explicitly, while browsers still enforce their own defaults.

`partitioned` can also be configured on `CookieProcessor` per Tomcat docs, but do not enable it broadly without testing browser support and third-party needs.

### 11.4. Never Emit Conflicting Session Cookies Across Layers

If Tomcat `SessionCookieConfig`, an auth framework, a response filter, and a reverse proxy all emit `Set-Cookie: JSESSIONID` with differing `Path` or `Domain`, browsers store multiple cookies with the same name. Which one the Servlet sees then depends on request order and parsing, causing session fixation, random logouts, or incomplete logout.

Inspect **all `Set-Cookie` headers** across login, refresh, logout, and routes, and check the cookie jar for duplicate names across scopes.

### 11.5. Create Sessions Only When Needed

A stateless endpoint calling `request.getSession()` creates a session and emits unwanted `JSESSIONID` cookies. For stateless APIs, use `getSession(false)` and assert no session cookie or server state is created.

On logout, server-side invalidation and client-side cookie expiration must match scope: exact `Path`, `Domain`, and name. Setting `Max-Age=0` on a mismatched `Path` **will not delete** the active cookie.

## 12. Cookie Jars with `curl`: Testing Storage and Replay

### 12.1. Saving Session Cookies

~~~bash
curl --silent --show-error \
  --cookie-jar /tmp/shop-cookies.txt \
  --dump-header /tmp/login-headers.txt \
  --output /dev/null \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  --data-urlencode 'username=demo-user' \
  --data-urlencode 'password=lab-only' \
  https://shop.example.test/shop/login
~~~

This uses a fictional staging domain and account. Cookie jar files hold live session tokens, so restrict permissions and delete them after the lab. Never pass real credentials on CLI flags where shell history, process lists, or logs capture them.

### 12.2. Replaying Cookies and Checking the Session

~~~bash
curl --silent --show-error \
  --cookie /tmp/shop-cookies.txt \
  --cookie-jar /tmp/shop-cookies.txt \
  --dump-header - \
  https://shop.example.test/shop/account
~~~

Passing both `--cookie` and `--cookie-jar` updates any rotated cookies. Confirm the response belongs strictly to the demo user and never returns another user's state or unexpected login redirects.

### 12.3. Test HTTPS and HTTP Separately

- Over HTTPS, `Secure` session cookies are sent for matching host/path/scope.
- Over plain HTTP, browsers **must not** send `Secure` cookies.
- Behind TLS-terminating proxies, Tomcat must know the real scheme to issue valid redirects and security headers.

`curl` does not fully emulate `SameSite`, third-party cookie blocking, or browser cookie prefixes. Never rely on `curl` alone to sign off on browser cookie policies.

### 12.4. Verifying Logout

1. Log in and save the cookie.
2. Confirm access to a protected endpoint.
3. Send logout using the required method and CSRF token.
4. Observe `Set-Cookie` expiration headers if issued.
5. Replay the saved pre-logout cookie jar to confirm server invalidation.
6. Confirm protected endpoints reject access or redirect to login.
7. Verify revocation of separate remember-me or refresh cookies if used.

Never stop at asserting `Set-Cookie: JSESSIONID=; Max-Age=0` while failing to check whether the server still accepts the old session token.

## 13. `SameSite`, CORS, and CSRF: Three Distinct Layers

### 13.1. `SameSite` Controls When Browsers Attach Cookies

`SameSite=Strict` blocks cookies on cross-site navigations; `Lax` permits them on safe top-level navigations; `None` permits cross-site sending when `Secure` is set in supporting browsers.

**Cross-origin is not cross-site.** Two subdomains are cross-origin yet same-site under schemeful site rules. Test with realistic frontend/backend hostnames and schemes rather than just changing localhost ports.

### 13.2. CORS Controls Whether Cross-Origin JS Can Read Responses

CORS restricts browser script access to responses; it does not block direct clients like `curl`. Since simple cross-origin requests can still be transmitted before the browser hides the response, **CORS never replaces CSRF protection**.

### 13.3. Test CSRF on State-Changing Endpoints

With cookie-based authentication:

- `POST`/`PUT`/`PATCH`/`DELETE` require explicit CSRF protection (tokens, `Origin`/`Referer` checks, or framework defenses).
- `SameSite` is defense-in-depth, not a standalone barrier for every threat model.
- CORS with credentials must strictly allowlist origins.
- Never use `GET` for state changes, as `Lax` cookies accompany top-level navigations.

### 13.4. Browser Context Test Matrix

| Case | What to Verify |
|---|---|
| Same-origin HTTPS | Cookies stored and sent as expected |
| Cross-origin, same-site | Cookie and CORS behavior under credentials mode |
| Cross-site top-level GET | `Lax` vs. `Strict` policy |
| Cross-site form POST | Cookie/CSRF rules block unauthorized mutations |
| Cross-site XHR / `fetch` | CORS + `SameSite` + third-party policy |
| Redirect across domains | Session cookie never leaks |
| HTTP downgrade | `Secure` cookie withheld over HTTP |
| Logout then Back/Refresh | Server rejects old session |

Execute browser cases across two real HTTPS test origins rather than extrapolating from `curl -H Origin`.

## 14. Redirects: Status, `Location`, and HTTP Method

### 14.1. A Redirect Is Its Own HTTP Response

~~~http
HTTP/1.1 302 Found
Location: /shop/login
Cache-Control: no-store
~~~

The client receives `3xx` and **issues a new request** to `Location`. If your client auto-follows redirects, tests see only the final `200`, missing unsafe intermediate hops or method switches.

**Start redirect tests with auto-follow disabled** to assert each hop's status, `Location`, cookies, and cache headers.

### 14.2. Redirect Status Codes Table

| Status | Meaning | After POST | When Used |
|---|---|---|---|
| `301 Moved Permanently` | Permanent new target | Many clients convert POST to GET | Canonical URL migration |
| `302 Found` | Temporary target | Browsers/clients usually convert POST to GET | Traditional web redirects |
| `303 See Other` | Fetch different resource | Client uses GET (with HEAD nuance) | Post/Redirect/Get |
| `307 Temporary Redirect` | Temporary, preserve method | Must preserve method and body | Temporary API redirect |
| `308 Permanent Redirect` | Permanent, preserve method | Must preserve method and body | Method-preserving API migration |

`301`/`302` historically convert POST to GET; never use them if you need guaranteed POST replay. `307`/`308` preserve methods, requiring evaluation of body replay, transactions, and idempotency.

### 14.3. Post/Redirect/Get Pattern

~~~mermaid
sequenceDiagram
    participant B as Browser
    participant T as Tomcat Servlet
    B->>T: POST /shop/orders
    T-->>B: 303 See Other, Location /shop/orders/42
    B->>T: GET /shop/orders/42
    T-->>B: 200 confirmation page
~~~

PRG prevents browser page reloads from re-submitting POST forms under normal behavior, yet never replaces idempotency keys, unique constraints, or database transactions for critical actions like payments.

### 14.4. `sendRedirect` in Jakarta Servlet 6.1

~~~java
@Override
protected void doPost(HttpServletRequest req,
                      HttpServletResponse resp)
        throws IOException {
    String orderId = createOrderAndReturnSafeId(req);
    String target = req.getContextPath() + "/orders/" + orderId;

    resp.sendRedirect(target, HttpServletResponse.SC_SEE_OTHER);
}
~~~

`createOrderAndReturnSafeId` is an illustrative helper; `orderId` must be app-generated and safe for a URL path segment. Servlet 6.1 adds `sendRedirect(String, int)` to emit `303`, while `sendRedirect(String)` defaults to `302 Found`.

`sendRedirect` commits the response; never call it after commit. Depending on relative `Location` strings and Connector settings, Tomcat may resolve an absolute URL. Assert **the resolved target URL** rather than brittle raw header text.

### 14.5. Relative URLs, Context Paths, and Absolute URLs

~~~text
Public request:
  https://shop.example.test/shop/cart

Redirect:
  Location: /shop/checkout

Resolved target:
  https://shop.example.test/shop/checkout
~~~

Deploying `ROOT.war` instead of `shop.war` changes the context path; hardcoding `/shop` triggers 404 redirects. If a reverse proxy receives HTTPS while Tomcat sees HTTP and builds an absolute `Location`, URLs can downgrade to `http://` or leak backend port `8080`. Test `request.getScheme()`/`isSecure()` and trusted proxy settings.

### 14.6. `201` + `Location` Is Not a `3xx` Redirect

~~~http
HTTP/1.1 201 Created
Location: /shop/api/orders/42
Content-Type: application/json

{"id":"42"}
~~~

`201 Created` uses `Location` to identify the newly created resource without triggering automatic client redirects. API tests must not confuse `Location` on 201 with a 303 redirect.

## 15. Testing Redirects with `curl`

### 15.1. Inspecting the First Hop Without Following

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  http://127.0.0.1:8080/shop/old-route
~~~

Assert expected `301/302/303/307/308` status and valid `Location`. Redact raw `Set-Cookie` and tokens from public CI logs on auth redirects.

### 15.2. Bounded Redirect Following

~~~bash
curl --location --max-redirs 5 \
  --silent --show-error \
  --output /dev/null \
  --write-out 'status=%{http_code} redirects=%{num_redirects} final=%{url_effective}\n' \
  http://127.0.0.1:8080/shop/old-route
~~~

A final `200` is insufficient: check hop count, final scheme/hostname/path, absence of loops, and that no hop jumped to an unlisted domain.

### 15.3. POST and Avoiding `-X` Overrides

~~~bash
curl --silent --show-error \
  --dump-header - \
  --output /dev/null \
  --data 'order=demo' \
  http://127.0.0.1:8080/shop/forms/order
~~~

`--data` uses POST by default. **Never combine `-X POST -L` and treat the post-redirect method as browser behavior**, because forcing `-X` overrides normal redirect method switching. Test method preservation with a client that observes the **second request**, not solely final status.

### 15.4. Negative Redirect Cases

- Redirect loops A→B→A or exceeding `max-redirs`.
- Missing, malformed, or unparseable `Location`.
- HTTP→HTTPS followed by HTTPS→HTTP loop.
- Redirect exposing an internal hostname or port.
- POST→302 where policy requires 303 or 307.
- Dropped, duplicated, or doubly encoded query/fragments.
- Redirect to an external domain carrying tokens or cookies.
- Cookies placed on the wrong host/path mid-login.
- Redirect to 404 after a context-path change.

## 16. Preventing Open Redirects and Credential Leakage

### 16.1. Open Redirects

A login endpoint accepting:

~~~text
/login?next=/shop/account
~~~

must allow valid internal targets and never trust arbitrary `next` values to emit `Location: https://untrusted.example/...`. Unchecked external redirects turn a trusted domain into a phishing and token-leakage vector.

### 16.2. Designing Target Validation

- Allow only validated local paths after URI normalization.
- Reject protocol-relative references (`//...`) even though they start with `/`.
- Reject unexpected schemes, userinfo, and unlisted external hosts.
- Never place access tokens or PII in redirect query parameters.
- Match hosts via a parsed URI rather than `startsWith("https://example.test")`, which lookalike hostnames bypass.
- When external redirects are legitimately required, check exact `(scheme, host, port)` allowlists and audit them.
- Ensure proxy-supplied base URLs cannot be spoofed via forwarded headers.

### 16.3. Testing Against Downgrade and Credential Leakage

Verify:

- HTTPS logins never redirect to HTTP.
- `Secure` cookies are never sent over HTTP.
- `Authorization` is never forwarded to external hosts contrary to policy.
- `Location` contains no session IDs or tokens.
- `Referrer-Policy` protects sensitive URLs.
- Redirect targets handle percent-encoding and Unicode safely in browsers.

Never pass `curl --location-trusted` on untrusted redirects, as it forwards credentials to redirected hosts.

## 17. Demo Servlet for Testing the HTTP Contract

### 17.1. Routes

A lab webapp using `@WebServlet` serving:

- `GET /probe/text`: UTF-8 text.
- `GET /probe/header`: app-set header + JSON.
- `GET /probe/cookie`: test cookie.
- `GET /probe/redirect`: 303 redirect.
- `POST /probe/form`: UTF-8 form echo.
- `GET /probe/query`: query parameter echo.

Never deploy echo/debug endpoints to production; use test accounts and never echo auth headers or secrets.

### 17.2. Jakarta Servlet 6.1 Sample

~~~java
package com.example.testing;

import jakarta.servlet.annotation.WebServlet;
import jakarta.servlet.http.Cookie;
import jakarta.servlet.http.HttpServlet;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

@WebServlet(urlPatterns = {
    "/probe/text", "/probe/header", "/probe/cookie",
    "/probe/redirect", "/probe/form", "/probe/query"
})
public final class HttpContractProbeServlet extends HttpServlet {

    @Override
    protected void doGet(HttpServletRequest req,
                         HttpServletResponse resp) throws IOException {
        String path = req.getServletPath();

        switch (path) {
            case "/probe/text" -> {
                resp.setContentType("text/plain; charset=UTF-8");
                resp.setHeader("Cache-Control", "no-store");
                resp.getWriter().write("Xin chào, cà phê sữa đá!");
            }
            case "/probe/header" -> {
                resp.setHeader("X-Contract-Version", "v1");
                resp.setContentType("application/json");
                resp.getOutputStream().write(
                    "{\"ok\":true}".getBytes(StandardCharsets.UTF_8));
            }
            case "/probe/cookie" -> {
                Cookie c = new Cookie("test_session", "opaque-lab-only");
                c.setPath(req.getContextPath().isEmpty()
                    ? "/" : req.getContextPath());
                c.setHttpOnly(true);
                c.setSecure(req.isSecure());
                c.setAttribute("SameSite", "Lax");
                resp.addCookie(c);
                resp.setStatus(HttpServletResponse.SC_NO_CONTENT);
            }
            case "/probe/redirect" -> resp.sendRedirect(
                req.getContextPath() + "/probe/text",
                HttpServletResponse.SC_SEE_OTHER);
            case "/probe/query" -> {
                resp.setContentType("text/plain; charset=UTF-8");
                String q = req.getParameter("q");
                resp.getWriter().write(q == null ? "" : q);
            }
            default -> resp.sendError(
                HttpServletResponse.SC_NOT_FOUND);
        }
    }

    @Override
    protected void doPost(HttpServletRequest req,
                          HttpServletResponse resp) throws IOException {
        if (!"/probe/form".equals(req.getServletPath())) {
            resp.sendError(HttpServletResponse.SC_METHOD_NOT_ALLOWED);
            return;
        }

        req.setCharacterEncoding("UTF-8");
        String name = req.getParameter("name");
        resp.setContentType("text/plain; charset=UTF-8");
        resp.getWriter().write(name == null ? "" : name);
    }
}
~~~

Uses Java 17+ switch arrow syntax and Jakarta Servlet 6.1. Deploy under a Context with annotation scanning enabled; when `shop.war` is mounted at `/shop`, URLs carry the `/shop` prefix.

**Safety note:** `c.setSecure(req.isSecure())` is used in this probe solely to observe differences between direct HTTP and HTTPS/proxied requests. In production auth/session cookies, **`Secure` must follow security policy** rather than dropping to false due to a misconfigured proxy scheme.

### 17.3. Smoke Tests

~~~bash
curl -i http://127.0.0.1:8080/shop/probe/text
curl -i http://127.0.0.1:8080/shop/probe/header
curl -i http://127.0.0.1:8080/shop/probe/cookie
curl -i http://127.0.0.1:8080/shop/probe/redirect

curl --get --data-urlencode 'q=cà phê' \
  http://127.0.0.1:8080/shop/probe/query

curl -i --data-urlencode 'name=Nguyễn Minh' \
  http://127.0.0.1:8080/shop/probe/form
~~~

`/probe/text` does not create a session cookie; do not assert `JSESSIONID` on every response. `/probe/cookie` returns `204`, expecting no body. On HTTPS staging, test `Secure` flags and browser acceptance separately.

## 18. Real HTTP Tests with Java `HttpClient` and JUnit

### 18.1. Non-Following Client

~~~java
HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();
~~~

`Redirect.NEVER` lets tests inspect initial status and `Location`. This tests real HTTP sockets rather than in-memory `MockHttpServletResponse` calls.

### 18.2. JUnit 5 Test Class Example

~~~java
package com.example.testing;

import org.junit.jupiter.api.Test;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Locale;

import static org.junit.jupiter.api.Assertions.*;

class TomcatHttpContractIT {

    private static final String BASE =
        System.getProperty("test.baseUrl",
            "http://127.0.0.1:8080/shop");

    private final HttpClient client = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .connectTimeout(Duration.ofSeconds(3))
        .build();

    private HttpResponse<byte[]> get(String path) throws Exception {
        HttpRequest request = HttpRequest.newBuilder(
            URI.create(BASE + path))
            .timeout(Duration.ofSeconds(5))
            .GET().build();
        return client.send(request,
            HttpResponse.BodyHandlers.ofByteArray());
    }

    @Test
    void utf8Response() throws Exception {
        HttpResponse<byte[]> r = get("/probe/text");
        assertEquals(200, r.statusCode());
        String ct = r.headers().firstValue("content-type")
            .orElse("").toLowerCase(Locale.ROOT);
        assertTrue(ct.contains("charset=utf-8"));
        assertEquals("Xin chào, cà phê sữa đá!",
            new String(r.body(), StandardCharsets.UTF_8));
    }

    @Test
    void redirectPointsInsideContext() throws Exception {
        HttpResponse<byte[]> r = get("/probe/redirect");
        assertEquals(303, r.statusCode());
        String location = r.headers()
            .firstValue("Location").orElseThrow();

        URI resolved = URI.create(BASE + "/probe/redirect")
            .resolve(location);
        URI expectedBase = URI.create(BASE + "/");

        assertEquals(expectedBase.getScheme(), resolved.getScheme());
        assertEquals(expectedBase.getHost(), resolved.getHost());
        assertEquals(expectedBase.getPort(), resolved.getPort());
        assertEquals("/shop/probe/text", resolved.getPath());
    }

    @Test
    void cookieHasExpectedAttributes() throws Exception {
        HttpResponse<byte[]> r = get("/probe/cookie");
        assertEquals(204, r.statusCode());
        List<String> headers =
            r.headers().allValues("Set-Cookie");
        assertTrue(headers.stream().anyMatch(h ->
            h.startsWith("test_session=")
            && h.contains("HttpOnly")
            && h.contains("SameSite=Lax")));
    }
}
~~~

**Precondition:** The Tomcat/WAR demo is already started by a test fixture or CI step; this class does not boot the container itself. Its `Set-Cookie` assertions are simplified for teaching; production suites should use a cookie parser handling case-insensitive attributes, quoted values, and multiple `Set-Cookie` lines.

### 18.3. Testing UTF-8 Form POST with Java Client

~~~java
String body = "name=Tr%E1%BA%A7n%20Nh%E1%BA%ADt%20Minh";

HttpRequest req = HttpRequest.newBuilder(
    URI.create(BASE + "/probe/form"))
    .header("Content-Type",
        "application/x-www-form-urlencoded; charset=UTF-8")
    .POST(HttpRequest.BodyPublishers.ofString(body))
    .timeout(Duration.ofSeconds(5))
    .build();

HttpResponse<String> r = client.send(
    req,
    HttpResponse.BodyHandlers.ofString(StandardCharsets.UTF_8));

assertEquals(200, r.statusCode());
assertEquals("Trần Nhật Minh", r.body());
~~~

Form data here is pre-percent-encoded. For dynamic values, encode individual form field values rather than running `URLEncoder` blindly over a full URI path.

### 18.4. How Java `HttpClient` Differs from Browsers

- Java `HttpClient` has no browser DOM to enforce CSP.
- Java `CookieManager` does not replicate Chrome/Firefox `SameSite` or third-party cookie rules.
- Clients may auto-follow redirects if configured; disable auto-follow to inspect each hop.
- Browsers apply caches, HSTS, service workers, and cookie policies that alter test outcomes.
- With self-signed HTTPS in staging, add the test CA to a trust store; **never disable TLS verification** to make tests pass easily.

## 19. Browser E2E Tests for Cookies, CORS, and Security Headers

### 19.1. HTTP Clients Are Not Browsers

`curl` and Java `HttpClient` verify bytes, statuses, and headers well, yet do not enforce Chrome/Firefox/WebKit rules for `SameSite`, cookie prefixes, CORS, CSP, HSTS, or third-party cookies. Run a browser suite against HTTPS staging using two distinct origins when testing cross-site behavior.

### 19.2. Playwright-Style Test Skeleton

~~~javascript
test("session cookie security", async ({ page, context }) => {
  await page.goto("https://shop.example.test/shop/login");
  await loginAsTestUser(page);  // Test project helper.

  const cookies = await context.cookies();
  const session = cookies.find(c => c.name === "JSESSIONID");
  expect(session).toBeDefined();
  expect(session.secure).toBe(true);
  expect(session.httpOnly).toBe(true);
  expect(session.sameSite).toBe("Lax");

  const visible = await page.evaluate(
    () => document.cookie.includes("JSESSIONID="));
  expect(visible).toBe(false);
});
~~~

`Lax` is an illustrative lab contract; adapt assertions if the app enforces `Strict` or another cookie name. Run in a clean browser context without logging session ID values.

### 19.3. Key Browser Scenarios

1. Same-origin HTTPS login and session reuse.
2. Cross-origin, same-site `fetch` with `credentials: include`.
3. Cross-site top-level GET/POST and `SameSite` enforcement.
4. Allowed and rejected cross-site preflights.
5. Switching hostnames/subdomains to verify `Domain`/`Path`.
6. JavaScript cannot read `HttpOnly` cookies.
7. Plain HTTP downgrades never send `Secure` cookies.
8. Post-logout, old cookies cannot regain access.
9. CSP/`X-Frame-Options` block unauthorized sources and framing.
10. No redirect loops or HSTS downgrades.

CORS governs only JavaScript response visibility per browser rules; **it never replaces CSRF defenses** on cookie-authenticated `POST`/`PUT`/`PATCH`/`DELETE` requests.

## 20. Minimal Test Matrix

| ID | Scenario | Assertion |
|---|---|---|
| H01 | GET JSON | MIME, status, and UTF-8 bytes match |
| H02 | Varied header casing | Lookup still succeeds |
| H03 | Multiple `Set-Cookie` headers | Distinct field values preserved |
| H04 | Private account response | `Cache-Control` prevents shared-cache leakage |
| H05 | Conditional `ETag` | 304 and validators match |
| H06 | HTTPS page | HSTS, `nosniff`, CSP per policy |
| H07 | CORS allowed origin | Preflight, methods, headers, credentials valid |
| H08 | CORS denied origin | Does not grant cross-origin read access |
| E01 | Vietnamese UTF-8 text | Exact decoded Unicode matches |
| E02 | UTF-8 form | `getParameter` value matches |
| E03 | UTF-8 query | `URIEncoding` decodes cleanly |
| E04 | Plus and percent | `+`, `%2B`, `%20` handled distinctly |
| E05 | UTF-8 JSON | No double decoding |
| E06 | Malformed encoding | 4xx/error policy, no leaked stack trace |
| E07 | Gzip-eligible response | `Content-Encoding`, `Vary`, decompressed body match |
| E08 | Small payload | Not forced to gzip |
| C01 | HTTPS login | `Secure`, `HttpOnly`, `SameSite` |
| C02 | Cookie scope | `Domain` and `Path` match |
| C03 | HTTP | `Secure` cookie withheld |
| C04 | `document.cookie` | `HttpOnly` hidden |
| C05 | Cross-site request | `SameSite` and CSRF rules enforced |
| C06 | Logout | Server invalidates token/session |
| C07 | Stateless endpoint | No unintended session created |
| R01 | GET redirect | Expected 3xx and `Location` |
| R02 | POST PRG | 303 followed by GET |
| R03 | POST 307/308 | Method and body preserved |
| R04 | HTTP→HTTPS | Accurate scheme, host, and port |
| R05 | Untrusted `next` | Open redirect blocked |
| R06 | Redirect loop | Bounded max hops and timeouts |
| P01 | Direct vs. proxy | Consistent HSTS, cookies, `Location` per contract |
| P02 | Forged forwarded headers | Untrusted clients ignored outside proxy trust set |
| P03 | Browser vs. `curl` | `SameSite`/CORS enforced by browser |
| P04 | Two users via CDN | Private responses never cross-cached |

Tailor positive and negative cases per endpoint; never require a stateless JSON API to emit cookies or assume every HTTP response carries `Content-Length`.

## 21. Running Tests Across Different Topologies

### 21.1. Direct to Tomcat

~~~text
HTTP client -> Tomcat Connector :8080 -> Servlet
~~~

Best for testing HTTP parsing, `URIEncoding`, filter chains, response charsets, statuses, and emitted cookies. Does not prove public HTTPS behavior when TLS terminates at a proxy.

### 21.2. Through Reverse Proxy / TLS

~~~text
Browser HTTPS :443 -> Trusted Ingress/Proxy -> Tomcat HTTP :8080
~~~

Verify `request.isSecure` under the verified scheme, `Location` hides backend host/port, HSTS/`Secure` cookies align, no redirect loops occur, CORS caches properly, and forged forwarded headers from untrusted clients are ignored.

### 21.3. CDNs and Multiple Replicas

When a CDN serves cached bodies, requests never reach Tomcat and Tomcat logs stay silent. Test with two distinct test user cookies to catch cross-user cache leaks. Behind multiple Tomcat instances, test session affinity/external stores, cookie `Path`/`Domain`, and login/logout across rolling deploys.

## 22. CI/CD: Turning Scenarios into Automated Contracts

### 22.1. Reference Pipeline

~~~mermaid
flowchart LR
    A[Unit tests: header/redirect logic] --> B[Tomcat HTTP integration]
    B --> C[Proxy/TLS integration]
    C --> D[Browser E2E: cookies/CORS]
    D --> E{Contract pass?}
    E -->|Yes| F[Allow release candidate]
    E -->|No| G[Block and investigate]
~~~

A real HTTP suite requires a running Tomcat instance via fixture, container, or staging environment; mocking `ServletRequest` alone never proves real wire encoding.

### 22.2. Repeatability and Protecting Test Data

- Pin WAR build, Tomcat/JDK versions, and client/browser versions.
- Isolate test accounts, cookie jars, and browser contexts per run.
- Enforce connect/request timeouts and redirect hop caps.
- Use valid test CAs for HTTPS; never disable TLS verification.
- Cover both direct Connector and proxy paths.
- Never log `Cookie`, `Set-Cookie`, `Authorization`, or query tokens.
- Never retry non-idempotent POSTs without idempotency/retry design.
- Clean up test accounts/sessions per retention policy.

### 22.3. Sample Report

~~~text
run_id=http-contract-testing-004
war_build=shop-abc123
tomcat=11.x jdk=21
topology=staging-https-proxy
clients=curl,JavaHttpClient,Chromium
passed=31 failed=1 skipped=1
failed_case=R04
expected_scheme=https
observed_scheme=http
sensitive_header_values=REDACTED
~~~

Figures are illustrative. Reports should capture test IDs, expected vs. actual results, timestamps, and redacted correlation IDs so teams can reproduce defects without exposing credentials.

## 23. Symptom-Based Troubleshooting

| Symptom | Hypothesis | Verification |
|---|---|---|
| Vietnamese turns into `�` | Wrong charset or writer timing | Raw bytes, `Content-Type` |
| Form accents broken, query OK | Body encoding differs from `URIEncoding` | `setCharacterEncoding` before `getParameter` |
| Query broken, form OK | Proxy/Connector URI decoding | `URIEncoding`, request target |
| `+` turns into space | Form decoding applied to path | `%2B` vs. literal plus |
| JSON mojibake | Parser, DB, or frontend decoding | End-to-end UTF-8 bytes |
| Gzip missing | Threshold, MIME, or `Accept-Encoding` | Connector compression config |
| Gzip fails to decompress | Double compression or corrupt bytes | `--raw` vs. `--compressed` |
| HSTS missing over HTTPS | Proxy scheme untrusted | `RemoteIpValve`, edge headers |
| Browser CORS fails, `curl` 200 | Origin, credentials, or preflight | Browser DevTools |
| Browser drops cookie | `SameSite`/`Domain`/`Path`/`Secure`/prefix | Cookie rejection reason |
| Session lost after login | Cookie scope or sticky routing | Browser storage + backend |
| Still works after logout | Session not invalidated on server | Replay old token |
| Duplicate `JSESSIONID` | Colliding names with different `Path`/`Domain` | Cookie jar and `Set-Cookie` lines |
| Redirect downgrades to HTTP | Wrong proxy scheme/port | Inspect every `Location` |
| POST replays unintentionally | `307`/`308` or retry | Method, body, idempotency |
| Redirect loop | Conflicting proxy/Tomcat rewrites | Hop-by-hop trace |
| External `Location` | Open redirect or `Host` spoofing | Redirect target validation |
| JUnit mock passes, prod fails | Proxy/CDN alters response | Compare direct HTTP vs. edge |
| `304` returns another user's data | Invalid cache key or `Vary` | Two user sessions |
| Java client passes, browser fails | `SameSite`, CORS, or CSP | Browser E2E suite |

### 23.1. Diagnostic Runbook

1. Record URL, method, status, and redacted headers.
2. Separate direct, proxy/CDN, and browser paths.
3. For encoding, compare raw body bytes against effective charset.
4. For cookies, check `Set-Cookie`, browser storage, replay, and server invalidation.
5. For redirects, disable auto-follow and log every status, `Location`, and method.
6. For CORS, inspect `OPTIONS` preflight, `Origin`, and credentials mode.
7. Check Tomcat, JDK, WAR, and proxy versions plus recent config changes.
8. Fix root cause at the responsible layer and add a regression test.
9. Rerun positive, negative, and browser tests.
10. Never treat a final `200` as proof a redirect chain is clean.

## 24. Practical Exercises

### 24.1. Lab A: Headers and UTF-8

Deploy the probe Servlet to Tomcat staging, send Vietnamese GET text, accented queries, form POSTs, JSON, and `+`/`%`/emoji inputs. Compare raw response bytes and headers via `curl` and Java `HttpClient`, then test a gzip-eligible response and verify decompressed output.

**Pass:** Catches both body charset bugs and query/body decoding mix-ups.

### 24.2. Lab B: Cookies and Sessions

Log in over HTTPS with a test account; inspect `Set-Cookie` attributes, browser acceptance, and request `Cookie` headers; test cross-site behavior and `HttpOnly`, then log out and replay the old cookie to verify server-side invalidation.

**Pass:** Distinguishes response cookie attributes from browser replay without leaking tokens.

### 24.3. Lab C: Redirects and Proxy

Create endpoints returning `302`, `303`, and `307` in the lab; verify per-hop behavior, POST method semantics, PRG, loop-free HTTP→HTTPS, blocked open redirects, and forwarded schemes trusted only from configured proxies.

**Pass:** Distinguishes `303` from `307`/`308` and verifies `Location` origins.

### 24.4. Lab D: CI Browser Suite

Run JUnit `HttpClient` tests with `Redirect.NEVER` alongside a browser suite checking `SameSite`, CORS, and HSTS. Use a test CA, timeouts, account/context isolation, and redaction; inject a deliberate regression to verify CI blocks the release.

**Pass:** Reports contain run IDs, reproducible artifacts, and zero session secrets.

## 25. Production Checklist

1. Case-insensitive header lookups; multi-value `Set-Cookie` headers never merged naively.
2. MIME types, charsets, and raw bytes tested per route.
3. Query, form, JSON, and path encodings tested independently.
4. Invalid bytes and malformed percent-escapes rejected cleanly.
5. Compression, `Vary`, and decompression verified on eligible responses.
6. Private `Cache-Control`/`ETag` never leak across users.
7. HSTS, `nosniff`, CSP, and framing headers match HTTPS topology.
8. CORS origin, method, credentials, and preflights tested in real browsers.
9. Session cookies set accurate `Secure`, `HttpOnly`, `SameSite`, `Path`, and `Domain`.
10. Cookie scoping and server-side invalidation verified after logout.
11. CSRF protected independently of CORS and `SameSite`.
12. `301`/`302`/`303`/`307`/`308` align with HTTP method semantics.
13. `Location` never leaks backend URLs or downgrades HTTPS.
14. Redirect targets block open redirects and forged forwarded headers.
15. Max redirects, timeouts, and per-hop assertions configured.
16. Both direct Tomcat and public proxy paths tested.
17. Java `HttpClient`/JUnit tests verify over real TCP sockets.
18. Browser E2E verifies `SameSite`, CORS, and CSP.
19. CI includes positive/negative tests and account/session cleanup.
20. Logs and test reports redact credentials, cookies, and session IDs.
21. Build, Tomcat, JDK, and browser versions recorded explicitly.
22. Rollout-blocking gates and rollback plans cover HTTP contract regressions.

## 26. Summary

HTTP testing on Apache Tomcat means verifying **status codes, headers, body bytes, and client behavior** from the Connector through Servlets, proxies, and browsers. For Vietnamese and international text, separate response body charset, query `URIEncoding`, form decoding, and `gzip` content coding rather than trusting `Content-Type` alone.

For sessions, inspect both `Set-Cookie` and actual browser storage/replay, `Secure`/`HttpOnly`/`SameSite`, scope, and logout invalidation. For redirects, inspect every hop and HTTP method: **use `303` for PRG, `307`/`308` to preserve methods and bodies**, and validate every `Location` for trusted origin and HTTPS scheme.

A durable test suite combines **`curl`, Java `HttpClient`/JUnit, browser E2E, and proxy/TLS staging** with negative cases, bounded timeouts, and redacted reports—catching mojibake, lost sessions, CORS blocks, redirect loops, and cache leaks before production.

## References

- [Apache Tomcat 11 — HTTP Connector](https://tomcat.apache.org/tomcat-11.0-doc/config/http.html): `URIEncoding`, compression, and header parsing.
- [Apache Tomcat 11 — Cookie Processor](https://tomcat.apache.org/tomcat-11.0-doc/config/cookie-processor.html): `Rfc6265CookieProcessor` and `SameSite`.
- [Apache Tomcat 11 — Container Provided Filters](https://tomcat.apache.org/tomcat-11.0-doc/config/filter.html): security and CORS filters.
- [Apache Tomcat 11 — Valve Configuration](https://tomcat.apache.org/tomcat-11.0-doc/config/valve.html): `RemoteIpValve` and `AccessLogValve`.
- [Jakarta Servlet Specification 6.1](https://jakarta.ee/specifications/servlet/6.1/jakarta-servlet-spec-6.1.html): HTTP headers, encoding, and redirects.
- [Jakarta ServletResponse API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/ServletResponse.html): character encoding and response writer.
- [Jakarta HttpServletResponse API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/HttpServletResponse.html): `sendRedirect`.
- [Jakarta Cookie API](https://jakarta.ee/specifications/servlet/6.1/apidocs/jakarta.servlet/jakarta/servlet/http/Cookie.html): cookie attributes.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): status codes, methods, redirects.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111): caching and validators.
- [RFC 6265 — Cookies](https://www.rfc-editor.org/rfc/rfc6265): `Set-Cookie`/`Cookie` rules.
- [WHATWG Fetch Standard](https://fetch.spec.whatwg.org/): browser CORS and redirect semantics.
- [MDN — HTTP Redirections](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Redirections): redirect method differences.
- [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie): browser cookie policies.
- [curl — HTTP Cookies](https://everything.curl.dev/http/cookies/): cookie jars and testing.
- [Java 21 HttpClient API](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client and redirect policies.
