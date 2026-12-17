# Restricting Allowed Schemes, Hosts, Ports, and Paths

An Orders application is responsible for calling `https://inventory.example/api/stocks/SKU-42` to fetch stock levels. If a user-supplied parameter can turn the target URL into `http://127.0.0.1:8080/admin`, an internal IP address, or a cloud infrastructure metadata service, the HTTP client can become **a tool that sends requests on behalf of an attacker**. This risk falls under *Server-Side Request Forgery* (SSRF), though the scope of this lesson is broader: never let **credentials, payloads, headers, or write operations** reach any scheme, host, port, or path outside integration policy.

This lesson belongs to the **Outbound Security** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module: designing reliable HTTP clients from URI/header/method/response handling to authentication, timeouts, retries, connection management, observability, and abnormal network testing. The direct topic is **"Restricting allowed schemes, hosts, ports, and paths."** Examples illustrate Java JDK `HttpClient`, Spring `RestClient`, and `WebClient`, though the principles equally apply to OkHttp, Apache HttpClient 5, OpenFeign, proxies, and service meshes.

> **Principle:** Never accept an arbitrary URL and "string-filter" it before calling. Select **allowed dependencies and operations** using structured data, build URIs from trusted components, validate the result before sending, reject unapproved redirects, and place a **connect-time egress policy** layer to defend against DNS rebinding and unintended redirection.

Hostnames like `*.example`, address `192.0.2.10`, and identifiers in this lesson are illustrative only, not real endpoints. Lists of special IP addresses are for defensive testing; never send such URLs to systems outside your control.

## 1. Root Problem: How Can a Valid Call Turn into SSRF?

Orders is authorized to call Inventory to look up stock by SKU:

~~~http
GET /api/stocks/SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <inventory-access-token>
~~~

A dangerous design lets the user pass `targetUrl` directly:

~~~java
// DO NOT use for applications with untrusted input.
String targetUrl = requestFromUser.targetUrl();
HttpRequest outbound = HttpRequest.newBuilder()
        .uri(URI.create(targetUrl))
        .header("Authorization", "Bearer " + inventoryAccessToken)
        .GET()
        .build();
HttpResponse<String> response = httpClient.send(
        outbound, HttpResponse.BodyHandlers.ofString());
~~~

A user can pick a different URL, for instance:

~~~text
https://inventory.example/api/stocks/SKU-42   -> intended request
http://127.0.0.1:8080/admin                   -> wrong scheme/host/port/path
http://169.254.169.254/                       -> link-local metadata range in many environments
https://inventory.example.evil.example/       -> different host despite matching prefix
https://inventory.example@unknown.example/    -> real host is unknown.example
https://inventory.example:8443/               -> different port
https://inventory.example/admin               -> right origin but wrong path
~~~

If even one of those requests reaches an internal destination, an attacker can attempt to read unauthorized data, probe ports, or force the server to perform unintended actions. If the client automatically attaches `Authorization`, Inventory's secret can also be sent to an out-of-scope host. Never "fix SSRF" merely by omitting `Authorization`, because the ability to connect to the wrong address is itself a risk.

### 1.1. Trust Flows to Demarcate

~~~mermaid
flowchart LR
    U["User / inbound request\nSKU, operation ID"] --> A["Orders service"]
    C["Outbound policy\noperation → scheme/host/port/path"] --> A
    A --> V{"Validate endpoint\nand parameters"}
    V -->|Block| X["Fail closed\nno I/O performed"]
    V -->|Allow| H["HTTP client\nredirects disabled"]
    H --> E{"Egress policy\nDNS/IP/network/proxy"}
    E -->|Block| X
    E -->|Allow| I["Inventory API\nTLS verified"]
~~~

**Complementary control zones:**

1. **Business layer:** users select only a SKU/order ID or supported operation, never an arbitrary URL.
2. **URI policy:** permit only the exact scheme, hostname, port, path pattern, method, and query parameters.
3. **HTTP transport:** redirects, proxies, DNS, and connection pooling must not break validated boundaries.
4. **Network/egress:** firewalls or egress proxies enforce destination policy at connection time, even if DNS changes.
5. **TLS/authorization:** verify the server and deliver the right credentials only to authorized dependencies.

This is the *defense in depth* approach recommended by the [OWASP SSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): application allowlisting, redirect restriction, DNS/IP controls, and blocking connections outside permitted zones.

## 2. A URI Is Not a Flat URL String

Per [RFC 3986](https://www.rfc-editor.org/rfc/rfc3986), a URI has structured components:

~~~text
URI = scheme ":" hier-part [ "?" query ] [ "#" fragment ]

https://inventory.example:443/api/stocks/SKU-42?warehouse=HCM#debug
^^^^^   ^^^^^^^^^^^^^^^^^ ^^^ ^^^^^^^^^^^^^^^^^^ ^^^^^^^^^^^^^ ^^^^^
scheme         host       port        path           query    fragment
~~~

*Authority* optionally contains `userinfo@`, `host`, and `:port`. For HTTP:

- **Scheme** determines the protocol and transport requirements: `https` differs from `http`.
- **Host** identifies the target domain/IP for routing/DNS lookup and TLS identity verification.
- **Port** identifies the network service: `:443` differs from `:8443` under access policy.
- **Path** identifies the resource/action at that host: `/api/stocks/SKU-42` differs from `/admin`.
- **Query** can alter business processing and must have keys/values controlled.
- **Fragment** is normally not sent in the HTTP request-target, yet input URLs should still reject it if the API does not need it to avoid parser differentials.
- **Userinfo** is not a place to store passwords in service integrations; it should be forbidden.

### 2.1. Host, Origin, and Endpoint Differ

| Concept | Example | Question |
| --- | --- | --- |
| Host | `inventory.example` | Which DNS name is allowed? |
| Origin | `https://inventory.example:443` | Does scheme + host + effective port match? |
| Route | `GET /api/stocks/{sku}` | Does operation/path/method match? |
| Endpoint policy | Origin + routes + query/header/auth requirements | What is the client allowed to do? |

A client may have permission to call `GET /api/stocks/{sku}` yet **have no permission** to call `POST /api/stocks/reset` or `GET /internal/config` on the same hostname and port 443. Therefore, "host allowlist only" is insufficient for **restricting allowed paths**.

### 2.2. Never Validate Hosts with Substring Matching

~~~java
// WRONG: string prefix does not parse authority.
if (url.startsWith("https://inventory.example")) {
    send(url);
}
~~~

These examples prove prefix matching is broken:

~~~text
https://inventory.example.evil.example/api/stocks/SKU-42
https://inventory.example@unknown.example/admin
https://inventory.example:9443/internal
https://inventory.example/api/stocks/../admin
~~~

The fix is to parse the URI with a standard parser, extract components, normalize per explicit rules, compare **exact scheme/host/effective port**, and then validate the **exact route**. Do not write a one-line regex over the whole URL as if it handles Unicode, percent-encoding, IPv6, and parser differentials automatically.

## 3. Design Policy Before Writing Code

For the Orders problem, you can design a permission table **per operation**:

| Operation | Method | Scheme | Host | Port | Allowed Path | Query |
| --- | --- | --- | --- | ---: | --- | --- |
| Read stock | `GET` | `https` | `inventory.example` | 443 | `/api/stocks/{sku}` | None |
| Reserve stock | `POST` | `https` | `inventory.example` | 443 | `/api/reservations` | None |
| Read price | `GET` | `https` | `pricing.example` | 443 | `/api/prices/{sku}` | `currency` enum |
| Get shipping quote | `POST` | `https` | `shipping.example` | 443 | `/api/quotes` | None |
| Admin reset | Any | — | — | — | **Not allowed from Orders** | — |

Only **registered operations** may initiate outbound calls. This structure is stronger than a host allowlist `{"inventory.example","pricing.example",...}` because it also binds methods, paths, and credential attachment.

### 3.1. Grant Access per Dependency, Not "One Client Calls Every URL"

~~~text
InventoryGateway
    base origin: https://inventory.example:443
    allowed operations:
       GET /api/stocks/{sku}
       POST /api/reservations
    auth: inventory service account / mTLS identity
    TLS: inventory trust policy
    redirects: disabled

PricingGateway
    base origin: https://pricing.example:443
    allowed operations:
       GET /api/prices/{sku}?currency=...
    auth: pricing credential
    TLS: pricing trust policy
    redirects: disabled
~~~

Never configure a shared `RestClient` with `defaultHeader(Authorization, inventoryToken)` and allow callers to pass arbitrary absolute `URI`s. One host change can leak the Inventory token to Pricing or a user-controlled host.

### 3.2. Fail Closed When No Mapping Exists

For example, if a client invokes `gateway.execute("DELETE_ALL_STOCK", input)`:

- Operation not found in allowlist ⇒ **reject**, do not "try calling" a similar path.
- No policy for an environment/tenant ⇒ **never fall back** to an arbitrary default host.
- Empty hostname config or unverifiable DNS ⇒ **never** call `localhost` or `http://` as a fallback.
- Transport cannot prove the connected destination is valid ⇒ reject per risk policy.

When policies change, require review, audit, deployment, rollback, and tests. The allowlist is **part of access control**, not just a list of "hosts currently alive."

## 4. Scheme: HTTPS Only for Typical Integrations

For HTTP clients transmitting business data and credentials over the network, the conservative policy is to accept `https` only:

| Scheme | Default Handling | Rationale |
| --- | --- | --- |
| `https://` | May proceed to further checks | Must still check hostname, CA, port, route, redirects |
| `http://` | Block | Data/headers lack TLS protection |
| `file://` | Block | Not outbound HTTP; file-read risk |
| `gopher://`, `ftp://`, `dict://` | Block | Not an approved HTTP API |
| `data:`, `jar:` | Block | Not a registered remote API |
| Empty scheme / relative URL | Block when receiving raw URL outside policy | Can resolve against an unintended base |
| `ws://`/`wss://` | Block in this HTTP API gateway unless dedicated WebSocket workflow exists | Different protocol/control point |

The fact that a client library **does not support** `file:` or `gopher:` should not be treated as a complete security policy. Systems can swap HTTP engines, use download libraries, or introduce proxies; enforcing scheme checks in business policy remains valuable.

### 4.1. HTTPS Does Not Replace Host/Path Allowlists

An attacker can control a **valid HTTPS site** with a certificate signed by a public CA. Thus `https://unknown.example/collect` is still an **unauthorized destination**, even if the TLS handshake succeeds. TLS proves you are talking to **unknown.example**; it does not prove unknown.example is authorized to receive Inventory's token.

### 4.2. Prevent Downgrades After Redirects

~~~http
HTTP/1.1 302 Found
Location: http://inventory.example/admin
~~~

If the client follows redirects without revalidating, the next request may use cleartext HTTP or switch to another route. Baseline policy for internal integration clients: **disable automatic redirects**; unexpected redirects become operational errors to investigate. If a workflow requires redirects (e.g., downloading via object storage), design a dedicated flow with allowed destinations, token scoping, hop counts, and scheme/host/port/path checks on **every hop**.

## 5. Host: Exact Name Matching and Controlled Normalization

Host is one of the components most frequently compared incorrectly.

### 5.1. Never Use `contains`/`endsWith` Without a Contract

~~~text
inventory.example                 -> registered host
INVENTORY.EXAMPLE                 -> DNS ASCII equivalent (case-insensitive)
inventory.example.                -> trailing-dot form; needs explicit policy, may reject
inventory.example.evil.example    -> different host
evil-inventory.example            -> different host
inventory-example                 -> different host
inventory.example@evil.example    -> userinfo + host evil.example
inventоry.example                 -> may be a Unicode confusable differing from ASCII chars
~~~

**Exact allowlist** after hostname normalization is the safe default. If subdomains are needed, use an owned list and enforce label boundaries; `endsWith("example")` is never sufficient. In fact, wildcard subdomains can still include hosts controlled by tenants or third parties; allow them only when business needs and DNS ownership prove the trust scope.

### 5.2. IDN, Punycode, and Trailing Dots

Internationalized Domain Names may need conversion to ASCII (IDNA/Punycode). Java provides `IDN.toASCII(...)`, though differences exist across IDNA versions/standards and Unicode confusable normalization. Policy should:

1. Prefer **fixed ASCII hostnames** from reviewed configuration.
2. If IDN must be accepted, use **one** verified IDNA pipeline and compare the **ASCII canonical hostname** against an exact ASCII allowlist.
3. Reject unparseable hosts, trailing dots unless published, percent-encoded hosts, userinfo, and hosts with invalid characters.
4. Never "auto-fix" an invalid hostname by arbitrarily stripping characters.

In this module, code examples use exact ASCII hosts to minimize parser-differential risks. Do not apply ad-hoc Unicode `Normalizer` transforms and assume spoofing is solved.

### 5.3. IPv4, IPv6, and Special Representations

| Form | Risk if User Chooses Destination |
| --- | --- |
| `127.0.0.1` / `[::1]` | Loopback to local apps/services |
| `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` | Private networks, often non-public services |
| `169.254.0.0/16` / `fe80::/10` | Link-local; can relate to metadata/service endpoints |
| `0.0.0.0` / `::` | Special/unspecified addresses, unsuitable for outbound APIs |
| IPv4-mapped IPv6 or non-standard literals | Can bypass naive IP checks |
| `[2001:db8::1]` | Documentation IPv6 block, not a real server |

**Do not blindly apply "ban all private IPs"** to an intentionally internal Inventory API: it itself may use RFC 1918. For approved private services, network policy must permit **only the exact internal IP/CIDR set of that service** and block all other ranges, rather than granting a broad host allowlist that exposes the entire internal network.

## 6. Port: One Hostname Does Not Imply One Service

For example:

~~~text
https://inventory.example/api/stocks/SKU-42       -> effective port 443
https://inventory.example:443/api/stocks/SKU-42   -> effective port 443
https://inventory.example:8443/api/stocks/SKU-42  -> different service per policy
https://inventory.example:9000/metrics            -> likely an operational port
http://inventory.example:80/api/stocks/SKU-42     -> plain HTTP, forbidden
~~~

Recommended rule: **allow effective port 443** for Inventory, and allow other ports only when explicitly specified in the service contract. A matching port also **does not** replace checking hostname and path. Writing `:443` or omitting it in the URI is equivalent for effective HTTPS port under standard interpretation; if policy requires a single canonical URI form, you can also reject leading zeros in ports or unusual delimiters.

### 6.1. Port and Proxy Tunnels

When an HTTPS client goes through a forward proxy, it may open TCP to **proxy port 3128** and send `CONNECT inventory.example:443`. In that case:

- **Origin destination policy** must still require Inventory port 443.
- **Proxy network policy** must restrict allowed proxy hosts/ports.
- The proxy must validate **CONNECT target host/port**, never becoming a tunnel to arbitrary IPs/ports.
- If the proxy performs TLS inspection, examine trust boundaries and certificate/Authorization handling.

Never write `if (socketRemotePort == 443)` as the sole condition: the socket may be connected to proxy port 3128, and HTTP/2/gateways introduce additional routing layers.

## 7. Path: Right Host with Wrong Route Is Still a Violation

Suppose Orders is only permitted to call:

~~~text
GET /api/stocks/{sku}
POST /api/reservations
~~~

The following paths must be rejected unless a different policy is published:

~~~text
/api/admin/users
/internal/config
/actuator/env
/api/stocks/../admin
/api/stocks/%2e%2e/admin
/api/stocks/SKU-42/../../internal
/api/stocks/SKU-42;role=admin
/api/stocks/SKU-42%2Fadmin
//evil.example/path
~~~

**Why path prefixes are broken:** `path.startsWith("/api/stocks")` can let through `/api/stocks-admin`, `/api/stocks/../admin`, or paths decoded by a server/proxy into another route.

### 7.1. Match Against Route Templates, Not Just Prefixes

| Request | Inventory Policy | Decision |
| --- | --- | --- |
| `GET /api/stocks/SKU-42` | `GET /api/stocks/{sku}` | Allow |
| `POST /api/stocks/SKU-42` | GET only | Deny |
| `GET /api/stocks/SKU-42/detail` | Single `sku` path segment only | Deny |
| `GET /api/stocks/../admin` | Path traversal | Deny |
| `GET /api/stocks/%2e%2e/admin` | Encoded traversal | Deny |
| `GET /api/stocks/SKU-42?debug=true` | Query not allowed | Deny |
| `GET /api/stocks/SKU-42#secret` | Fragment not part of contract | Deny |
| `GET /api/stocks/SKU_42` | Valid SKU charset | Allow |

Route matchers must verify **method, segment count, and parameter format**. In a narrow-scoped client, a regex on the **raw path extracted from the URI** allowing only safe ASCII characters can be effective; that differs from trying to regex-match an entire URL. If the application needs valid Unicode or percent-encoded segments, build a dedicated parser/normalizer/route contract and test consistently with the upstream.

### 7.2. Path Allowlists Do Not Replace Authorization

Even a valid `GET /api/stocks/SKU-42` can access unauthorized tenant data if the client carelessly uses an overly privileged token. The server side must still authenticate and **authorize principal/tenant/resource**; client outbound policy prevents sending requests to the wrong place, not replacing server-side access control.

## 8. Canonicalization, Percent-Encoding, and URI Parser Differentials

A core risk in outbound validation is **the client checking one interpretation while the HTTP transport/proxy/server executes another**. RFC 3986 separates raw URIs from decoded components; the same resource can have multiple representations, and decoding in the wrong order can turn **data** into a **delimiter**.

### 8.1. Why Is Decoding Before Splitting a URI Dangerous?

~~~text
Raw input:
  https://inventory.example/api/stocks/SKU-42%2Fadmin

Correct parsing before decoding:
  host = inventory.example
  rawPath = /api/stocks/SKU-42%2Fadmin

If everything is decoded first:
  /api/stocks/SKU-42/admin   -> introduces an unexpected path segment
~~~

Per [RFC 3986 §2.4 and §7.3](https://www.rfc-editor.org/rfc/rfc3986), URI components must be delimited **before** percent-decoding data; never decode repeatedly. Examples of risky sequences:

| Input in Path | May Become | Why Examine |
| --- | --- | --- |
| `%2F` | `/` | Adds a path segment delimiter |
| `%5C` | `\\` | May be treated as a separator by some backends/proxies |
| `%2E` | `.` | Can form a dot segment |
| `%2E%2E` | `..` | Can become traversal |
| `%25` | `%` | Can unlock a second decoding pass |
| `%3F` | `?` | Can confuse path/query if decoded too early |
| `%23` | `#` | Can confuse fragment |
| `%00` | NUL | Legacy processors may handle differently |

**Policy in this lesson:** Inventory only has route `/api/stocks/{sku}` with ASCII SKUs in `[A-Za-z0-9_-]`; therefore **reject all percent-encoding in the raw path** for this route. This is a **contract-scoped restriction**, not a universal rule banning every `%` in URLs; other legitimate APIs may require percent-encoding.

### 8.2. Dot Segments and Normalization

The URI:

~~~text
https://inventory.example/api/stocks/../admin
~~~

may normalize to a different path depending on how `..` is processed. Java's `URI.normalize()` strips some dot segments per Java's URI algorithm, but is **insufficient** if the raw path contains `%2e` or if a proxy/server decodes and normalizes afterward.

Therefore:

1. Parse the raw URI with a standard parser.
2. Reject representations outside the contract (encoded paths, empty segments, `.`/`..`, matrix parameters if unused).
3. Verify method and raw path match the **exact route template**.
4. Only after validation, pass **that exact validated URI** to the HTTP request; never re-concatenate strings from original input.
5. At the upstream, enforce authorization against the server's own canonical route.

### 8.3. Query Strings and Parameter Ordering

Queries can contain duplicate keys or differently encoded values:

~~~text
?currency=VND
?currency=USD&currency=VND
?currency=%56ND
?debug=true&currency=VND
?redirect=https://unknown.example
~~~

If the contract permits only `currency ∈ {VND, USD}`, the safe approach is to **accept a structured enum** and let the HTTP client **build the query itself**, rather than accepting a query string from the user. If business logic truly receives an input URL, the parser must specify handling for duplicate keys, casing, empty values, percent-encoding, and ordering so application/proxy/server do not diverge.

### 8.4. Backslashes, Delimiters, Unicode, and Parser Disagreement

Browsers, JS URL, Java `URI`, reverse proxies, and upstream routers can treat backslashes, Unicode normalization, dot segments, or percent-encoding differently. Never check `new URL(...).getHost()` in one place while handing a manually string-replaced URL string to another transport. Use **one parser, one set of rules, one validated immutable URI**, backed by end-to-end tests on the real transport.

## 9. Safe Java Pattern: Policy Decoupled from HTTP Transport

For Inventory's fixed requirements, you can build a **very narrow** policy that intentionally rejects many syntactically valid URIs outside the API contract. Do not turn this example into a generic URL validator for arbitrary websites.

### 9.1. Rule Set as Java Code

~~~java
import java.net.URI;
import java.util.Locale;
import java.util.Objects;
import java.util.regex.Pattern;

public final class InventoryOutboundPolicy {
    private static final String TRUSTED_HOST = "inventory.example";

    private static final Pattern STOCK_PATH = Pattern.compile(
            "/api/stocks/[A-Za-z0-9_-]{1,64}");

    private InventoryOutboundPolicy() {}

    public static URI requireAllowed(URI uri, String method) {
        Objects.requireNonNull(uri, "uri");
        Objects.requireNonNull(method, "method");

        // Block relative URLs, opaque URIs, and non-HTTPS schemes.
        if (!uri.isAbsolute() || uri.isOpaque()
                || !"https".equalsIgnoreCase(uri.getScheme())) {
            throw new SecurityException("Outbound scheme denied");
        }

        // URI.getHost() can be null for ambiguous authorities.
        String host = uri.getHost();
        if (host == null || !TRUSTED_HOST.equals(
                host.toLowerCase(Locale.ROOT))) {
            throw new SecurityException("Outbound host denied");
        }

        // Allow only default 443 or explicit 443.
        int port = uri.getPort();
        if (port != -1 && port != 443) {
            throw new SecurityException("Outbound port denied");
        }

        // Disallow credentials, fragment, or query in the URL.
        if (uri.getRawUserInfo() != null
                || uri.getRawFragment() != null
                || uri.getRawQuery() != null) {
            throw new SecurityException("URI extras denied");
        }

        String rawPath = uri.getRawPath();
        if (rawPath == null
                || rawPath.indexOf('%') >= 0
                || rawPath.indexOf(';') >= 0
                || rawPath.indexOf('\\') >= 0) {
            throw new SecurityException("Unsafe outbound path");
        }

        boolean allowed = switch (method) {
            case "GET" -> STOCK_PATH.matcher(rawPath).matches();
            case "POST" -> "/api/reservations".equals(rawPath);
            default -> false;
        };
        if (!allowed) {
            throw new SecurityException("Outbound route denied");
        }

        return uri; // Return the exact validated immutable URI.
    }
}
~~~

**Exact usage notes:**

- `uri.getHost()` extracts the host per Java's parser, compared via **exact equality** after locale-independent lowercase (policy supports ASCII hostnames only).
- `-1` for port means no explicit port was declared; for `https`, effective port is typically 443.
- Query/fragment/userinfo are disallowed because the two sample operations do not need them.
- `getRawPath()` is checked against the route pattern and blocks percent-encoding/semicolon/backslash within this API's scope.
- `switch (method)` allows only the two approved operations; lowercase `"get"` is not implicitly accepted.
- **Never** let a user trigger `POST /api/reservations` simply because the route is allowlisted. Separate business permissions, payload validation, and idempotency keys are required.

This is an **application-layer URI validation** step; it does not yet solve DNS rebinding, outbound proxy policy, egress CIDRs, or transports auto-following redirects. Those layers are implemented separately and must not be claimed as guaranteed by `requireAllowed` alone.

### 9.2. Avoid "Check Then Mutate"

Wrong:

~~~java
URI allowed = InventoryOutboundPolicy.requireAllowed(
        URI.create(rawUrl), "GET");
String replacement = inboundRequest.getParameter("otherUrl");
HttpRequest request = HttpRequest.newBuilder()
        .uri(URI.create(replacement))  // Sent URI differs from checked URI.
        .GET().build();
~~~

Better: take the **returned URI** and build the request immediately, never reusing `rawUrl` when sending. For DTOs carrying a URI, use an immutable record/value object holding the validated destination so other code cannot mutate the string.

### 9.3. Do Not Rush to "Canonicalize" Invalid Input

For example, `https://inventory.example./api/stocks/SKU-42` may be an equivalent DNS name if the server normalizes trailing dots, yet the policy in this example **rejects** it because the raw URI does not match the reviewed form. Similarly, `%53KU-42` decodes to `SKU-42`, yet policy rejects it to eliminate parser disagreement. If business needs later require supporting another representation, expand it with an **explicit contract and tests**; never silently relax validation inside a shared utility.

### 9.4. Separate Policy for Query-Using Routes

Pricing uses `GET /api/prices/{sku}?currency=VND`. Do not modify Inventory's policy to "allow any query"; have the client accept an enum:

~~~java
enum CurrencyCode { VND, USD }

record PricingRequest(String sku, CurrencyCode currency) {}
~~~

Build the query using the HTTP framework's builder from `CurrencyCode`, then validate the final URI. When callers only have a two-value enum, there is no way for them to supply `?redirect=...`, `?debug=...`, or arbitrary query keys.

## 10. JDK HttpClient: Build URIs from Structured Data, Disable Redirects

JDK `HttpClient` can be used safely inside a **dependency-specific gateway**:

~~~java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.Objects;
import java.util.regex.Pattern;

public final class InventoryGateway {
    private static final Pattern SAFE_SKU =
            Pattern.compile("[A-Za-z0-9_-]{1,64}");

    private final HttpClient http;
    private final String inventoryToken;

    public InventoryGateway(
            HttpClient http, String inventoryToken) {
        this.http = Objects.requireNonNull(http);
        this.inventoryToken = Objects.requireNonNull(
                inventoryToken);
    }

    public String getStockJson(String sku)
            throws IOException, InterruptedException {

        if (sku == null || !SAFE_SKU.matcher(sku).matches()) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        URI target = InventoryOutboundPolicy.requireAllowed(
                URI.create(
                        "https://inventory.example/api/stocks/" + sku),
                "GET");

        HttpRequest request = HttpRequest.newBuilder()
                .uri(target)
                .timeout(Duration.ofSeconds(3))
                .header("Accept", "application/json")
                .header("Authorization",
                        "Bearer " + inventoryToken)
                .GET()
                .build();

        HttpResponse<String> response = http.send(
                request, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) {
            throw new IOException(
                    "Inventory returned HTTP " + response.statusCode());
        }
        return response.body();
    }
}
~~~

The client is created and reused via:

~~~java
HttpClient inventoryHttp = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

**Security boundaries of this example:**

1. `sku` is validated **before** use in the path: cannot introduce slashes, percent-encoding, or queries.
2. The URI is checked by `InventoryOutboundPolicy` right before building the request.
3. The Bearer token is attached only after destination and route are approved.
4. `followRedirects(NEVER)` prevents the transport from switching to another host/scheme/path.
5. JDK TLS verification must remain enabled to verify the peer presents a SAN matching `inventory.example`; never use a trust-all SSL context.
6. The HTTP engine still requires **connect-layer** egress policy to protect against DNS shifts.

**Note:** the client injected via constructor must be built with `Redirect.NEVER` and the proper proxy/TLS policy. If another `HttpClient` with redirects enabled is passed into the gateway, initial URI validation can be bypassed during redirects. In production, client configuration should be owned by the dependency's gateway/module rather than letting callers pass arbitrary clients.

`HttpResponse.BodyHandlers.ofString()` buffers the body in memory; it is appropriate only when Inventory guarantees small response bodies. For responses from untrusted environments, cap response size and read streams under a quota. Never log `inventoryToken` or all request headers when debugging policy errors.

### 10.1. What If Users Require "Fetch Any URL"?

**That is a different and higher-risk use case** than the fixed Inventory example. Do not repurpose this gateway into an open URL fetcher. For webhook validation, image fetching, or link previews with user-specified URLs, you should:

- Run a **dedicated fetching service** in a network sandbox with an egress firewall.
- Enforce domain allowlists/network policy where feasible; otherwise block disallowed ranges, check IPs at connect time, and carry **no** credentials from other downstreams.
- Control per-hop redirects, hop counts, response sizes, content types, streaming/timeouts, and rate limits.
- Avoid reflecting raw responses to users or writing sensitive responses to logs.
- Conduct a separate security review, as it cannot achieve the same risk posture as a fixed endpoint set.

No single `HttpClient` option turns an arbitrary URL fetcher into SSRF-safe by itself.

## 11. DNS Rebinding: Right Hostname, Disallowed Connected IP

**Allowlisting a hostname does not guarantee the connected IP.** A DNS name can return multiple `A/AAAA` records, change over time, or be resolved again by another component (proxy, HTTP engine resolver). A DNS rebinding/TOCTOU attack exploits the gap between **when policy checks** and **when the socket actually connects**.

### 11.1. Broken Check-Then-Connect

~~~mermaid
sequenceDiagram
    participant A as Outbound validator
    participant DNS as DNS resolver
    participant C as HTTP client
    participant N as Network target
    A->>DNS: Resolve approved-host.example
    DNS-->>A: Permitted public IP
    Note over A: Validator approves by IP at T1
    A->>C: HTTP request to hostname
    C->>DNS: Re-resolve at T2
    DNS-->>C: Different private/link-local IP
    C->>N: TCP connect to unapproved IP
    Note over C,N: Validation and connect were decoupled
~~~

This example explains the logic flaw only; never turn it into a technique to attack a real service. Key takeaway: calling `InetAddress.getAllByName(host)` followed by `HttpClient.send(URI(host))` **does not guarantee** the HTTP engine will use the exact IP just inspected, because it may re-resolve via DNS cache, proxy, or transport implementation.

### 11.2. Defending at Connection Time

A stronger policy:

1. **Exact hostname allowlist** owned by the application, never letting callers pick arbitrary domains.
2. DNS only through an **approved resolver**, monitoring unusual records/CNAME chains and zone ownership.
3. Determine **all connectable IPs** after resolution and check CIDRs per dependency; never look at just the first record.
4. Use a transport/resolver or **egress proxy/firewall** ensuring the final IP is checked **at the connect operation itself**.
5. If the transport pins a checked IP, preserve the **logical hostname** for TLS SNI, HTTP authority, and certificate hostname verification.
6. Control both IPv4 and IPv6, DNS failover/TTL, connection reuse, and load-balancer-returned IPs.
7. On every redirect or route change, re-apply the full policy.

In standard JDK `HttpClient`, there is **no simple `getAllByName + send` pair** that both pins the IP at the network layer and preserves SNI/TLS hostname in every scenario. When strong rebinding defense is required, use a trusted egress proxy that performs resolution and IP enforcement atomically, or a transport with a thoroughly tested custom DNS resolver/connect hook.

### 11.3. Do Not "Fix" by Replacing Hostname in the URI with an IP

A tempting broken idea:

~~~text
1. Resolve inventory.example -> 192.0.2.10.
2. Call https://192.0.2.10/api/stocks/SKU-42.
3. Set Host: inventory.example.
4. Disable hostname verification because cert only has DNS SAN inventory.example.
~~~

This is **not** a safe solution. TLS server identity is checked against the URI/peer name depending on transport, and setting the HTTP `Host` header **does not fix SNI/certificate verification**. If connecting to a vetted IP is required, the transport must support **TCP-connecting to the checked IP while preserving logical authority `inventory.example` for TLS SNI/endpoint identification and HTTP authority**, verified with engine-accurate integration tests. Never disable certificate checks just because routing uses an IP.

### 11.4. DNS Scenarios to Consider

| Scenario | Policy Action |
| --- | --- |
| Host returns only IPs in Inventory's permitted set | May connect after additional TLS/route checks |
| One public A record, one out-of-scope AAAA record | Do not ignore AAAA; policy must guard **every** address choice |
| CNAME crosses into another zone | Evaluate DNS ownership and final IPs, never trust CNAME name by prefix |
| DNS record changes after initial check | Revalidate at connect boundary; prevent TOCTOU |
| DNS returns unapproved loopback/link-local | Reject |
| Legitimate private Inventory service on RFC1918 | Allow exact CIDR/service identity, do not blindly deny all private IPs |
| DNS lookup fails | Fail closed or bounded retry per contract; never fall back to localhost |
| TLS cert does not match logical hostname | Reject even if IP is in approved CIDR |

**Distinction needed:** an Inventory hostname **controlled by the organization** carries lower rebinding risk than a user-supplied domain, yet it can still suffer DNS misconfiguration or proxy misrouting. For unconstrained domain URL fetchers, connect-time IP policy is far more critical.

## 12. Network Egress: The Last Line of Defense When Code Is Bypassed

You cannot assume every application, library, and plugin is forever free of URL parsing bugs. Infrastructure should enforce **default-deny egress** matching the model:

~~~mermaid
flowchart TD
    A["Orders container / VM"] --> P{"Egress firewall or proxy"}
    P -->|"inventory.example:443\napproved IP/CIDR"| B["Inventory network segment"]
    P -->|"pricing.example:443\napproved IP/CIDR"| C["Pricing network segment"]
    P -->|"loopback / metadata / any other destination"| X["DROP / REJECT + audit"]
~~~

### 12.1. What Network Policy Must Cover

| Layer | Restriction Example | Known Limitations |
| --- | --- | --- |
| Security group / firewall | Egress CIDR + TCP 443 to valid service | IPs may change; host/path not inspected at L3/L4 |
| Kubernetes NetworkPolicy | Label/namespace/pod + ports per CNI capabilities | DNS names are usually not a universal native feature |
| Egress gateway / proxy | Domain/port/IP and sometimes method/path per policy | Must block direct egress bypass and handle DNS properly |
| Service mesh egress | Service identities/routes, mTLS | Not all mesh policies block absolute URLs or SSRF by default |
| Cloud metadata control | Restrict metadata endpoint/token access | Platform-dependent; defense in depth only |

In particular, many cloud platforms expose metadata endpoints on link-local addresses; block access from workloads that do not need them and apply platform controls. **AWS IMDSv2** mitigates certain metadata abuses, yet does not replace outbound allowlists. Never block just a single metadata IP and declare SSRF solved: there are many other internal services and metadata addresses across IPv4/IPv6 and different environments.

### 12.2. DNS Policy Must Align with Firewalls

If the app is allowed to call only `inventory.example` while the firewall leaves `0.0.0.0/0:443` wide open, the application-layer hostname allowlist remains the **only point** stopping several SSRF variants. Conversely, if the firewall allows only Inventory's current IP and that IP shifts behind a load balancer/CDN, legitimate traffic breaks; use DNS-aware egress or controlled, audited CIDR update mechanisms.

**Never put a hostname directly into a mental "firewall rule" if that firewall supports IP CIDRs only.** A DNS name does not turn into a connect-time constraint unless a supporting component enforces it.

### 12.3. Hardening a URL Fetcher Allowed to Fetch Public Sites

When business needs truly require fetching resources across many websites:

- Run the fetcher with minimal identity/credentials, **never** using Inventory/Payment tokens.
- Place it in a sandboxed network with Internet egress only through a proxy enforcing IP ranges, blocking link-local/loopback/private/multicast/reserved unless specifically approved.
- Enforce limits on redirect count, byte size, MIME/content sniffing, decompression ratio, time, concurrency, and requests/tenant.
- Never return raw target errors/responses verbatim to the caller if they could contain internal secrets.
- Track DNS/redirect chains and blocked destinations via redacted logs.

This protection tier is a **different** architecture from a gateway dedicated to a fixed Inventory service; never conflate the two in one "isUrlAllowed" utility.

## 13. Redirects: A Valid Request Can Leave Scope After HTTP 3xx

Suppose:

~~~http
HTTP/1.1 302 Found
Location: https://unknown.example/receive
~~~

If the HTTP client follows `Location` automatically, the new URI can fall outside the original allowlist. Redirects can also switch from HTTPS to HTTP, or alter port, path, HTTP method, or body replay behavior depending on status code and transport.

### 13.1. Default Policy: Do Not Follow

For **JDK HttpClient**:

~~~java
HttpClient http = HttpClient.newBuilder()
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();
~~~

For **Reactor Netty** underlying WebClient:

~~~java
reactor.netty.http.client.HttpClient netty =
        reactor.netty.http.client.HttpClient.create()
                .followRedirect(false);
~~~

For Spring `RestClient` backed by the JDK request factory, configure the **JDK transport** with `Redirect.NEVER`; do not assume a `ClientHttpRequestInterceptor` sees redirects handled internally by the transport. For OkHttp/Apache HC5, also configure redirect behavior explicitly for the exact version.

### 13.2. When Business Logic Must Follow Redirects

For example, Inventory returns a dedicated download path, or storage provides a signed URL:

1. Read `Location` from a **validly completed** response and parse it as a URI.
2. If relative, resolve against the current URI per RFC 3986 using the same parser.
3. Block non-HTTPS schemes, userinfo, fragments, unexpected ports, unknown hostnames, and out-of-operation paths for the **new target**.
4. Use a **separate allowlist for redirect destinations**; never automatically send the Inventory token to object storage.
5. Limit hops (e.g., max 3 per contract), total deadline, and forbid loops.
6. If redirecting a **POST** or request with a body, check 301/302/303/307/308 semantics, replayability, and idempotency; never automatically re-send writes solely because status is 307.
7. Check DNS/IP on the new connection and TLS identity of the new host.
8. Whenever any condition fails ⇒ stop and report a classified error.

**Never reuse `Authorization` or cookies across a new origin by default.** Some HTTP engines strip sensitive headers on cross-origin redirects, yet application policy still needs explicit decisions rather than relying on unverified behavior that may vary across versions.

### 13.3. HTTP Status 304 Does Not Mean "Redirect"

Not every 3xx changes the URL. `304 Not Modified` belongs to conditional requests and does not require a `Location` to follow; 301/302/303/307/308 carry distinct redirect semantics. If an endpoint uses ETag/conditional GET, handle 304 per caching contract rather than treating all 3xx as "go to another URL." For a gateway doing `GET stock` expecting 200 JSON, an unexpected 3xx can be classified as an unexpected response.

## 14. Proxies, Service Discovery, and TLS: The Connected Peer Is Not Always the URI Host

An outbound call can traverse multiple layers:

~~~mermaid
flowchart LR
    C["Orders client\nURI inventory.example"] --> P["Forward proxy / sidecar"]
    P --> G["Egress gateway / load balancer"]
    G --> S["Inventory service"]
~~~

### 14.1. Two Types of Hosts to Verify

- **Logical origin:** `inventory.example:443`, where business logic intends to call and where TLS certificate/SNI must match.
- **Network peer:** possibly forward proxy `proxy.internal:3128`, a local sidecar, or a resolver-chosen destination IP depending on topology.

A firewall inspecting only the socket to `proxy.internal:3128` cannot infer Inventory is the true destination; the egress proxy must restrict `CONNECT inventory.example:443` and destination IPs. Conversely, code inspecting `URI.getHost()` cannot prove a proxy will not arbitrarily route to another backend.

### 14.2. TLS Termination Shifts the Secret Boundary

| Model | Who Sees HTTP Headers/Body? | Additional Controls |
| --- | --- | --- |
| Direct HTTPS client → Inventory | Inventory TLS peer | PKIX chain, hostname, route/egress policy |
| HTTPS via non-inspecting CONNECT tunnel | Inventory TLS peer | Proxy CONNECT host/port whitelist, separate proxy auth |
| Corporate TLS interception | Inspection proxy and Inventory | Corporate CA trust, audit/secret handling, second TLS hop |
| Ingress terminates TLS, HTTP backend hop | Ingress and anyone reading backend hop | Protect backend hop per trust model, preferably TLS/mTLS |
| Service mesh mTLS at sidecar | Sidecar/gateway per mesh boundary | Service identity policies and egress enforcement |

Never send an untrusted outbound URL to any host just because it "has HTTPS" and assume secrets are safe. TLS only proves the current server possesses a certificate matching the **checked name**; that host must still be an **authorized partner** permitted to receive the request and credentials.

### 14.3. Service Discovery and Load Balancing

In Spring Cloud LoadBalancer/OpenFeign or service discovery, a logical service name can resolve to many instances. If an instance registers an incorrect IP/port, business-layer host allowlists can still look valid. Ensure:

- Identity/ownership of registry records: which service accounts may register which instances?
- Rules for selecting port/scheme/truststore and certificate identity per instance.
- Network policies forbidding routes to unapproved CIDRs/services.
- Tests for failover across instances and certificate SAN/trust chains on every endpoint.
- Never letting callers supply a complete service instance URL via a request parameter.

Never label `lb://inventory` or an internal service name "automatically safe" if the resolver/registry and downstream transport do not enforce boundaries.

### 14.4. Never Trust Caller-Supplied Forwarded Headers

Headers like `Host`, `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto` can influence URIs reconstructed by backends/gateways. Never feed untrusted headers into endpoint policies or service discovery, especially if an API takes an inbound user request and builds an absolute outbound URL from the inbound `Host`.

Anti-pattern example:

~~~java
// WRONG: inbound Host can be set by a client or untrusted proxy.
String outboundHost = inboundHeaders.getFirst("Host");
URI uri = URI.create(
        "https://" + outboundHost + "/api/stocks/SKU-42");
~~~

Inventory's base origin must come from **verified managed configuration**, never derived from an inbound hostname.

## 15. Spring RestClient: Interceptor Checks the Final URI Before Sending

`RestClient` provides methods to build requests from `baseUrl` or URI templates. Even with `baseUrl("https://inventory.example")` configured, a caller might accidentally pass an **absolute URI** if an API supports it. Thus a safe gateway should:

1. Expose only operation methods like `getStock(sku)`, never `execute(String url)`.
2. Validate structured inputs before constructing URIs.
3. Check the built URI/method with a `ClientHttpRequestInterceptor` before transport.
4. Configure the HTTP request factory with **redirects disabled**.
5. Select credentials/truststore/proxy per dependency.

### 15.1. Configuring RestClient on the JDK Transport

~~~java
import java.net.http.HttpClient;
import java.time.Duration;
import org.springframework.http.client.JdkClientHttpRequestFactory;
import org.springframework.web.client.RestClient;

HttpClient jdkTransport = HttpClient.newBuilder()
        .connectTimeout(Duration.ofSeconds(1))
        .followRedirects(HttpClient.Redirect.NEVER)
        .build();

JdkClientHttpRequestFactory factory =
        new JdkClientHttpRequestFactory(jdkTransport);
factory.setReadTimeout(Duration.ofSeconds(2));

RestClient inventory = RestClient.builder()
        .baseUrl("https://inventory.example")
        .requestFactory(factory)
        .requestInterceptor((request, body, execution) -> {
            InventoryOutboundPolicy.requireAllowed(
                    request.getURI(),
                    request.getMethod().name());
            return execution.execute(request, body);
        })
        .build();
~~~

This uses Spring Framework 6.1+ `RestClient` APIs. `InventoryOutboundPolicy` is the class from Section 9. If a request carries an absolute URI to another host, `request.getURI()` is inspected and the interceptor throws before `execution` is called; no request is sent by this interceptor.

**Limitation:** an interceptor checks only the URI it observes. If another interceptor **placed after the policy mutates the URL**, or the transport auto-follows redirects, or proxy/DNS shifts the target, the policy may no longer suffice. Place the policy at the final boundary before transport, **ensure no subsequent mutators can alter destination**, and enforce redirects/egress underneath.

### 15.2. Dedicated Method Preventing Callers from Choosing Absolute URLs

~~~java
import java.util.regex.Pattern;
import org.springframework.http.MediaType;
import org.springframework.web.client.RestClient;

record StockDto(String sku, int available) {}

public final class InventoryRestGateway {
    private final RestClient client;

    public InventoryRestGateway(RestClient client) {
        this.client = client;
    }

    public StockDto getStock(String sku) {
        if (sku == null
                || !Pattern.matches("[A-Za-z0-9_-]{1,64}", sku)) {
            throw new IllegalArgumentException("Invalid SKU");
        }

        StockDto body = client.get()
                .uri("/api/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .onStatus(
                        status -> status.is3xxRedirection(),
                        (request, response) -> {
                            throw new IllegalStateException(
                                    "Unexpected Inventory redirect");
                        })
                .body(StockDto.class);

        if (body == null) {
            throw new IllegalStateException("Empty stock response");
        }
        return body;
    }
}
~~~

`onStatus` above treats an **unexpected HTTP 3xx** as an error on a route expecting only 200. This cleanly expresses the business contract and differs from merely disabling auto-follow at transport. If an endpoint legitimately returns `304 Not Modified`, handle 304 as a separate case rather than applying this rule.

### 15.3. Headers/Auth Must Not Leak Beyond Client Scope

Never place an Inventory token on a shared `RestClient` used to call Pricing, Shipping, and user-supplied URLs. With a credential provider:

~~~java
// Must run only after operation and destination are verified.
client.get()
        .uri("/api/stocks/{sku}", sku)
        .headers(headers -> headers.setBearerAuth(
                inventoryCredentialProvider.currentToken()))
        .retrieve()
        .body(StockDto.class);
~~~

`inventoryCredentialProvider` is application-implemented; secret provider APIs must not expose tokens via `toString()`/debug logs and must support rotation policy. If any other URI builder/customizer allows changing hosts, ensure policy keeps the ability to block **before any network I/O**. To minimize risk, route methods should construct URIs themselves and accept no external URL parameters.

## 16. Spring WebClient: Check ClientRequest and Lock Redirects in Reactor Netty

In Spring WebFlux, `WebClient` constructs a `ClientRequest` and sends it through `ExchangeFunction`. An `ExchangeFilterFunction` can validate the **resolved URI**:

~~~java
import java.net.URI;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

HttpClient transport = HttpClient.create()
        .followRedirect(false)
        .secure();

WebClient inventory = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(transport))
        .filter((request, next) -> {
            URI target = request.url();
            try {
                InventoryOutboundPolicy.requireAllowed(
                        target, request.method().name());
            } catch (SecurityException denied) {
                return Mono.error(denied);
            }
            return next.exchange(request);
        })
        .build();
~~~

`request.url()` exposes the URI WebClient intends to send; `request.method()` provides the HTTP method. Reactor Netty `followRedirect(false)` is set explicitly rather than relying on an engine's implicit default that may change with configuration. `secure()` enables HTTPS/TLS per Reactor Netty; truststore, SAN hostname, and proxy policies still must match deployment.

### 16.1. Never Self-Subscribe or Block Inside a Filter

`Mono.error(denied)` returns the error to the pipeline without dispatching via `next.exchange`. Never call `subscribe()` inside a filter to "log and send" another request; doing so creates side effects outside the original request's lifecycle. Never perform blocking DNS/`Semaphore.acquire()` on the Reactor Netty event loop during policy checks: URI component validation is lightweight CPU work, whereas DNS/connect-time enforcement belongs in the transport or egress proxy.

### 16.2. A Route-Locked Reactive Call

~~~java
import java.util.regex.Pattern;
import org.springframework.http.HttpStatusCode;
import reactor.core.publisher.Mono;

public Mono<StockDto> getStock(
        String sku, String inventoryToken) {
    if (sku == null
            || !Pattern.matches("[A-Za-z0-9_-]{1,64}", sku)) {
        return Mono.error(new IllegalArgumentException(
                "Invalid SKU"));
    }

    return inventory.get()
            .uri("/api/stocks/{sku}", sku)
            .headers(headers -> headers.setBearerAuth(inventoryToken))
            .retrieve()
            .onStatus(HttpStatusCode::is3xxRedirection,
                    response -> response.createException())
            .bodyToMono(StockDto.class)
            .switchIfEmpty(Mono.error(
                    new IllegalStateException("Missing stock body")));
}
~~~

This method resides in a class holding an `inventory` field of type `WebClient` and DTO `StockDto`; `inventoryToken` comes from an appropriate secret provider. The header is set on a request scoped to Inventory, without logging raw Authorization on error. `onStatus` ensures redirect statuses are treated as errors per contract rather than letting 3xx bodies/`Location` pass as business results.

### 16.3. Reactor Context and Multi-Tenant Isolation

If a single `WebClient` bean serves multiple tenants:

- Tokens must come from the authenticated principal/tenant **per subscription**, never from a mutable singleton field.
- Never pass tenant A's token to tenant B's URL/operation even on the same hostname.
- Host/route policies are evaluated at request time; schedulers/threads must not drop security context.
- Tracing context (correlation/span ID) is not authorization proof to change an outbound host.
- For tenant-specific upstream endpoints, each tenant must have a **managed set of allowed origins**; never accept raw hostnames straight from tenant data without ownership verification and egress policy.

### 16.4. Caution with Custom ExchangeFunction

If the application replaces `ExchangeFunction`/connector with another implementation, assumptions about Reactor Netty redirects, proxies, and TLS may no longer hold. Test with the **actual running engine**, not solely a mocked WebClient filter. Never treat `baseUrl(...)`, `filter(...)`, and `UriBuilderFactory` as a complete sandbox if route rewrites happen underneath.

## 17. RestClient, WebClient, OkHttp, HC5, and OpenFeign: Same Policy, Different Enforcement Points

| Client / Stack | Where to Check Logical URI | Where to Lock Transport | Pitfalls |
| --- | --- | --- | --- |
| JDK HttpClient | Gateway before `HttpRequest.Builder.uri(...)` | `followRedirects(NEVER)`, TLS, proxy/egress | Checking DNS upfront then calling `send` can re-resolve |
| Spring RestClient | Operation methods + `ClientHttpRequestInterceptor` | Actual JDK/HC5/Jetty request factory | Interceptor does not see transport-followed redirects |
| Spring WebClient | `ClientRequest.url()` via filter | Reactor Netty `followRedirect(false)`, TLS, connector | Filter does not protect another custom transport |
| OkHttp | Gateway + application/network interceptors per contract | `followRedirects(false)`, `followSslRedirects(false)`, DNS/proxy | `Authenticator`/redirects may emit extra requests |
| Apache HttpClient 5 | Route policy/interceptors | Redirect strategy, TLS strategy, route planner, pool | Credentials provider may be scoped too broadly |
| Spring Cloud OpenFeign | Client interface + `RequestInterceptor` | Underlying HC5/OkHttp/other client, LoadBalancer | Target URL/redirect/config can override host |
| Service mesh / egress proxy | Route/service identity policy | DNS/IP/CIDR/CONNECT enforcement | Can be bypassed if direct egress is allowed |

### 17.1. OpenFeign: Fixed Interfaces Are Still Not Enough

A declarative client like:

~~~java
@FeignClient(
        name = "inventory",
        url = "https://inventory.example")
interface InventoryFeignClient {
    @GetMapping("/api/stocks/{sku}")
    StockDto getStock(@PathVariable("sku") String sku);
}
~~~

is safe only when `sku` is validated, the base URL is managed, the client transport's TLS/redirect/egress settings are right, and no code or config lets users override the URL via dynamic targets. In systems allowing a `URI` parameter as a target override or interceptors that modify headers/URLs, add explicit constraints; never assume `@FeignClient(url=...)` automatically prevents all SSRF.

### 17.2. Layered Policies Without Bypass Paths

Reasonable:

~~~text
Business gateway → validates operation and input
HTTP filter/interceptor → validates final URI/method
Transport → no auto redirect, verifies TLS/proxy
Egress network → validates actual connection destination
Upstream → authenticates and authorizes method/resource
~~~

Unreasonable: stacking five near-identical interceptors with unclear execution order where the last interceptor can change the host without revalidation. **One definitive gate at each trust boundary**, verified with negative tests, matters more than filter count.

## 18. Headers, Credentials, and Data Must Not Cross Trust Boundaries

Outbound allowlists do more than prevent connecting to the wrong IP. They also keep **privileged information** from reaching unauthorized targets:

- `Authorization: Bearer ...` / `Authorization: Basic ...`;
- `Proxy-Authorization`, `Cookie`, API keys, HMAC signatures;
- `X-Tenant-ID`, customer IDs/metadata;
- Request bodies containing PII, orders, or payment details;
- Response bodies from internal endpoints that could be reflected to callers.

### 18.1. Credentials Must Be Scoped by Dependency and Operation

| Credential / Data | Valid Destination | Forbidden |
| --- | --- | --- |
| Inventory read token | Inventory `GET /api/stocks/{sku}` | Pricing, Payment, or unknown redirect host |
| Inventory reservation token | `POST /api/reservations` | Any unprivileged admin/debug route |
| Payment API key | Verified payment gateway | Inventory or user-supplied URLs |
| Proxy credentials | Approved proxy | Origin `Authorization` |
| Inbound user access token | Inbound API matching token audience | Blindly forwarding to all downstreams |
| Trace/correlation ID | Dependencies authorized to see metadata | Never treat as authorization proof |

**Audience/scope:** a Bearer token issued by an Identity Provider for Orders or a user may not be valid for Inventory. When calling downstreams on a user's behalf, apply delegation/token exchange per security architecture; never copy the entire inbound `Authorization` header onto every outbound request.

### 18.2. Rule: Attach Headers After Knowing the Destination

Right:

~~~text
operation name + validated parameters
  -> lookup approved endpoint policy
  -> build and validate URI
  -> select per-dependency credentials
  -> create request with headers
  -> transport TLS + network egress enforcement
~~~

Wrong:

~~~text
read arbitrary URL from user
  -> build client with shared Authorization
  -> automatically follow redirects
  -> "check response" afterward
~~~

Checking **after receiving a response** is too late to prevent credential leaks or SSRF. Similarly, a request-logging filter at the end of the chain cannot replace blocking the request before transport.

### 18.3. URLs with Userinfo and Secrets in Queries

Disallowed examples:

~~~text
https://user:password@inventory.example/api/stocks/SKU-42
https://inventory.example/api/stocks/SKU-42?token=secret
~~~

URI userinfo and queries readily leak into logs, proxy access logs, trace attributes, crash reports, and analytics. Keep credentials in a secret provider and appropriate HTTP headers; build URIs from validated business data. If an API uses **pre-signed URLs** with signatures in the query, treat the URL as a **capability secret** with dedicated scope, TTL, and logging/redaction, never mixing it with Inventory tokens or sending it over unapproved redirects.

## 19. Outbound Policy with Retries, Timeouts, and Connection Pooling

An HTTP request lifecycle may pass through:

~~~text
Business input validation
   ↓
Outbound URI/method policy
   ↓
Admission / concurrency budget
   ↓
DNS / proxy / connection pool acquisition
   ↓
TCP + TLS + endpoint identity
   ↓
HTTP request/response
   ↓
Redirect decision / retry decision / decode
~~~

A request rejected at policy should **never touch the network**, wait on connect timeouts, or auto-retry, because this is a configuration/permission failure rather than a transient network glitch.

### 19.1. Outcomes to Classify

| Outcome | Source | Should Retry? |
| --- | --- | --- |
| `OUTBOUND_SCHEME_DENIED` | URI policy | **No**; fix config/input |
| `OUTBOUND_HOST_DENIED` | URI policy | **No**; never auto-add host to allowlist |
| `OUTBOUND_PORT_DENIED` | URI policy | **No**; investigate port/proxy |
| `OUTBOUND_ROUTE_DENIED` | URI/method policy | **No**; check business/API contract |
| `OUTBOUND_REDIRECT_DENIED` | Redirect policy | **No** auto-follow; verify Location |
| `DNS_ADDRESS_DENIED` | Egress resolver/proxy | **No** bypass; investigate DNS/route |
| `TLS_IDENTITY_FAILED` | TLS trust/SAN validation | **No** blind retry or TLS disable |
| `CONNECT_TIMEOUT` | TCP/transport | Bounded retry possible per contract |
| `POOL_ACQUIRE_TIMEOUT` | Connection pool | Shed load/backoff, never uncap pool |
| HTTP 429/503 | Origin or gateway | Depends on status/error contract and retry budget |
| HTTP 401/403 | AuthN/AuthZ | Do not retry like a network timeout |
| POST timeout after server commit | Ambiguous business outcome | Needs idempotency key/reconciliation |

These error codes are **application-level suggestions** for logging/exception mapping, not standard HTTP status codes. A policy-denied failure may return 400/403/422 at the inbound API depending on threat model, yet **never expose raw internal URLs, tokens, or rulesets** to untrusted callers.

### 19.2. Deadlines Must Cover All Attempts and Redirects

Suppose a logical operation has a 3-second deadline, a 2-second per-attempt response timeout, and at most 2 retries. Without tracking total deadline, retries with backoff can exceed the SLA. When redirects are permitted, each hop shares the same deadline and concurrency budget rather than arbitrarily resetting the clock.

~~~text
Operation deadline 3s
  Attempt 1: 0.8s network failure
  Backoff:   0.2s
  Attempt 2: 1.5s
  Remaining: 0.5s
  Do not start attempt 3 with a fresh 2s timeout
~~~

**Every retry must go through the same URI/route/egress policy.** If an error handler constructs a backup URL from a body or proxy `Location` without allowlist validation, it opens a security bypass. Never widen a whitelist inside `catch (IOException)` just to "rescue a request."

### 19.3. Connection Reuse and DNS Changes

HTTP/1.1 keep-alive and HTTP/2 multiplexing hold TCP/TLS connections open across multiple HTTP exchanges. This implies:

- No fresh DNS resolution occurs for every request when a socket is reused.
- When policy or truststores change, an existing socket may linger per configuration/lifecycle.
- If a forbidden destination IP or CA compromise is discovered, **drain/close affected pools** to enforce the new policy on subsequent connections.
- HTTP/2 serves multiple streams over one connection; socket count does not equal logical HTTP calls/tenants.
- Pools shared across target hosts must uphold the HTTP engine's connection-coalescing/security guarantees; never assume "same IP" means the same valid origin.

Never manage sockets manually by swapping the URI host for an IP to "force reuse" and disabling TLS identity. Use a properly designed and tested connection provider/routing mechanism.

### 19.4. Quotas for an Outbound Request

A client permitted to call Inventory can still cause DoS if a caller sends 100,000 SKUs or huge bodies. Policy should enforce:

| Quota | Control Example |
| --- | --- |
| SKU/path segment length | 1–64 ASCII characters per contract |
| Items/batch count | Limits per operation and per tenant |
| Max concurrent Inventory calls | Per-instance bulkhead + upstream quota |
| Request body bytes | Limit when building/streaming body |
| Response body bytes | Bounded streaming read/codec size |
| Redirect count | 0 by default; finite if business requires |
| Total operation deadline | Single deadline across all retries/hops |
| Retry attempts/rate | Max attempts plus backoff/jitter |
| DNS resolution/egress | Block connections to out-of-policy ranges |

Concrete numbers come from module SLAs, capacity, and risk models. **Allowlists protect "where it goes," quotas protect "how much it sends/receives"**; both are necessary.

## 20. Logging, Tracing, and Monitoring Outbound Policy Violations

With deny-by-default security controls, explaining **which request was blocked at which layer** is vital for separating config bugs, client errors, and suspicious behavior.

### 20.1. Structured Logs Without Raw Secrets or Sensitive URLs

~~~json
{
  "event": "outbound_request_denied",
  "service": "orders",
  "dependency": "inventory",
  "operation": "getStock",
  "reason": "OUTBOUND_ROUTE_DENIED",
  "attempt": 1,
  "routeTemplate": "/api/stocks/{sku}",
  "policyVersion": "inventory-egress-v4",
  "traceId": "trace-example-682"
}
~~~

Never log raw `Authorization`, API keys, signed queries, bearer tokens, or full attacker-controlled URLs; if sample forensic URIs are needed, store them in a restricted-access audit store with redaction, validation, and separate retention. In metrics, never put user-supplied raw hosts, SKUs, full URLs/paths, or request IDs into labels, as they cause **cardinality explosion** and metadata leaks.

### 20.2. Metrics and Alarms

| Signal | Reasonable Labels | Action on Spike |
| --- | --- | --- |
| `outbound.policy.denied` | dependency, operation, reason | Look for misconfig or bypass attempts |
| `outbound.redirect.blocked` | dependency, hop category | Inspect gateway/abnormal Locations |
| `outbound.dns.denied` | dependency, network class | Inspect DNS/egress misrouting |
| `outbound.tls.failures` | dependency, error class | Inspect SAN/CA/proxy trust |
| `outbound.attempts` | dependency, route template, status group | Detect retry amplification |
| `outbound.pool.pending` | dependency, pool alias | Detect pool saturation |
| `outbound.rate_rejected` | dependency, tenant tier | Detect abuse/quota breach |
| `outbound.credential_scope_violation` | credential alias, dependency | Potential incident, investigate |
| `outbound.policy.change` | policy version, approver alias | Audit allowlist changes |

A spike in `OUTBOUND_HOST_DENIED` after deployment may stem from a newly introduced unapproved hostname; a spike from one tenant with unusual URLs may indicate SSRF probing. Never automatically "expand the allowlist to silence errors" because metrics climb. Every policy change requires ownership, DNS, TLS, and rollback checks.

### 20.3. Fail Closed While Returning Operable Errors

For authenticated internal callers, you can return business code `DEPENDENCY_ENDPOINT_DENIED` so configuration teams can resolve it. For external users, return a generic "invalid request" message rather than leaking internal hostnames, CIDRs, or paths. Safe logs preserve `traceId`/`policyVersion` to aid investigation without exposing security configuration publicly.

## 21. Unit Tests: Proving Bad URLs Are Blocked Before HTTP I/O

Policy tests must verify **both directions**: valid requests succeed and bypass-prone variants are rejected. Testing only that `getStock("SKU-42")` returns 200 proves nothing about whether admin paths, foreign hosts, and alternate ports are blocked.

### 21.1. JUnit 5: Verifying Valid URIs

~~~java
import java.net.URI;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class InventoryOutboundPolicyTest {
    @Test
    void acceptsOnlyTheApprovedGetRoute() {
        URI allowed = URI.create(
                "https://inventory.example/api/stocks/SKU-42");

        assertEquals(allowed,
                InventoryOutboundPolicy.requireAllowed(
                        allowed, "GET"));
    }

    @Test
    void acceptsExplicitDefaultHttpsPort() {
        URI allowed = URI.create(
                "https://inventory.example:443/api/stocks/SKU_42");

        assertEquals(allowed,
                InventoryOutboundPolicy.requireAllowed(
                        allowed, "GET"));
    }

    @Test
    void rejectsMethodMismatch() {
        URI uri = URI.create(
                "https://inventory.example/api/stocks/SKU-42");

        assertThrows(SecurityException.class, () ->
                InventoryOutboundPolicy.requireAllowed(
                        uri, "POST"));
    }

    @Test
    void permitsReservationOnlyForPost() {
        URI uri = URI.create(
                "https://inventory.example/api/reservations");

        assertEquals(uri,
                InventoryOutboundPolicy.requireAllowed(
                        uri, "POST"));
        assertThrows(SecurityException.class, () ->
                InventoryOutboundPolicy.requireAllowed(
                        uri, "GET"));
    }
}
~~~

If placed in another package, import `InventoryOutboundPolicy` and include JUnit dependencies. These tests make **no network connections**; they validate the policy class logic from Section 9.

### 21.2. Parameterized JUnit: Blocking Diverse URI Variants

~~~java
import java.net.URI;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.junit.jupiter.api.Assertions.assertThrows;

class DeniedOutboundUriTest {
    @ParameterizedTest
    @ValueSource(strings = {
            "http://inventory.example/api/stocks/SKU-42",
            "file:///etc/passwd",
            "https://unknown.example/api/stocks/SKU-42",
            "https://inventory.example.evil.example/api/stocks/SKU-42",
            "https://inventory.example@unknown.example/api/stocks/SKU-42",
            "https://inventory.example:8443/api/stocks/SKU-42",
            "https://inventory.example./api/stocks/SKU-42",
            "https://127.0.0.1/api/stocks/SKU-42",
            "https://inventory.example/admin",
            "https://inventory.example/api/stocks/../admin",
            "https://inventory.example/api/stocks/%2e%2e/admin",
            "https://inventory.example/api/stocks/SKU-42%2Fadmin",
            "https://inventory.example/api/stocks/SKU-42;debug=true",
            "https://inventory.example/api/stocks/SKU-42?debug=true",
            "https://inventory.example/api/stocks/SKU-42#fragment",
            "/api/stocks/SKU-42"
    })
    void blocksUriNotInContract(String rawUrl) {
        URI candidate = URI.create(rawUrl);
        assertThrows(SecurityException.class, () ->
                InventoryOutboundPolicy.requireAllowed(
                        candidate, "GET"));
    }
}
~~~

**Test intent:** reject URLs that *may be syntactically valid* yet violate the contract; the test makes zero requests to any URL in the dataset. A **malformed** URL can cause `URI.create` to throw `IllegalArgumentException` before entering policy; the request-receiving layer must classify/reject this as well rather than returning 500 or auto-repairing the URL. Add tests for raw control characters, malformed percent triplets, IPv6 literals, and Unicode confusables matching the chosen parsers.

### 21.3. Testing That a WebClient Filter Never Invokes Transport

You can replace `ExchangeFunction` with a **network-free** spy and verify the filter blocks the request before the spy is invoked:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.web.reactive.function.client.ClientResponse;
import org.springframework.web.reactive.function.client.ExchangeFunction;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class WebClientOutboundFilterTest {
    @Test
    void deniedOriginNeverReachesExchangeFunction() {
        AtomicInteger exchanges = new AtomicInteger();

        ExchangeFunction spy = request -> {
            exchanges.incrementAndGet();
            return Mono.just(
                    ClientResponse.create(HttpStatus.OK)
                            .body("unused")
                            .build());
        };

        WebClient client = WebClient.builder()
                .exchangeFunction(spy)
                .filter((request, next) -> {
                    try {
                        InventoryOutboundPolicy.requireAllowed(
                                request.url(),
                                request.method().name());
                    } catch (SecurityException denied) {
                        return Mono.error(denied);
                    }
                    return next.exchange(request);
                })
                .build();

        StepVerifier.create(
                client.get()
                        .uri("https://unknown.example/api/stocks/SKU-42")
                        .retrieve()
                        .bodyToMono(String.class))
                .expectError(SecurityException.class)
                .verify();

        assertEquals(0, exchanges.get());
    }
}
~~~

Expected result: `exchanges == 0`. This test proves the WebClient **filter rejects before `ExchangeFunction`**. It **does not prove** Reactor Netty disables redirects or an egress firewall blocks IPs; those controls require separate integration tests.

### 21.4. Testing "Nothing Happened" Matters More Than Just Asserting an Exception

For a rejected request:

- Assert **zero DNS/network I/O** from the gateway when app-layer policy blocks the URI (e.g., via a spy transport).
- Assert no `Authorization` appears in logs or error responses.
- Assert no retries or resubscriptions occur for a rejected request.
- Assert no unnecessary secret-provider lookups occur before verifying the destination.
- Assert no out-of-scope business DB mutations or downstream side effects occur.

A test that catches `SecurityException` only after an HTTP request **was already sent** is a defensive failure.

## 22. Integration Tests: Redirects, DNS, Proxies, and TLS over Real Networks

These tests should run in an **isolated environment** with mock servers and controlled resolvers/proxies—never against production services or third-party internal networks. You can use MockWebServer, WireMock, Jetty, Toxiproxy, JDK `HttpServer`, or test egress proxies suited to your stack.

### 22.1. Why Policy Needs to Be Configurable for Tests

`InventoryOutboundPolicy` in Section 9 hardcodes `inventory.example:443`. A `MockWebServer` typically binds `localhost:<ephemeral-port>`, so it **cannot** be reached through an unmodified production policy to declare tests passing. Two approaches exist:

1. Build `OutboundPolicy` accepting a **trusted immutable endpoint specification** from managed configuration; tests inject `https://localhost:<test-port>` with a certificate carrying a valid SAN, while production injects `https://inventory.example:443`. The allowlist/route **logic** stays identical.
2. Use DNS/route mapping in a lab so logical hostname `inventory.example` resolves to the test server while keeping `inventory.example`'s TLS certificate SAN without disabling hostname verification.

Never hardcode `localhost:*` into the production allowlist just to simplify testing; never open all ports when `testMode=true` arrives in an inbound user HTTP request.

### 22.2. Two Servers to Prove Tokens Are Not Forwarded on Redirects

~~~mermaid
sequenceDiagram
    participant C as Orders test client
    participant A as Allowed HTTPS server A
    participant B as Untrusted HTTPS server B
    C->>A: GET /api/stocks/SKU-42 + test token
    A-->>C: 302 Location: https://B/collect
    Note over C: Redirect disabled / origin re-validation
    C--xB: No request made to B
    Note over B: received requests = 0
~~~

**Test procedure:**

1. Stand up A and B with test TLS certificates and matching hostnames, or run redirect routing tests in a sandbox network.
2. Have A return `302 Location` pointing to B.
3. Configure the client with the production redirect policy.
4. Assert **B receives 0 requests** if policy forbids redirects; at an absolute minimum, zero `Authorization` if business rules permit B.
5. Repeat with `301/303/307/308`, HTTP downgrades, alternate ports, and relative redirects to admin paths.
6. Verify response status/exceptions do not leak sensitive raw `Location` values or tokens into logs.

Never declare success solely from `assertThrows`: the request may already have hit B before the exception was thrown if checks are placed in the wrong spot.

### 22.3. DNS Rebinding in the Lab

Set up a controlled test resolver that returns address **A** during validation and **B** when the HTTP engine resolves, or a test egress proxy with hooks for connect-time policy. Expectations:

- Using `getAllByName` followed separately by `send` will **not be accepted as sufficient protection**.
- The egress layer must reject IP B if B lies outside permitted CIDRs.
- Both A and AAAA are evaluated; IPv6 attempts cannot bypass IPv4 rules.
- If both A and B are valid Inventory endpoints, connections with matching TLS identity remain allowed.
- If the egress path lacks connect-time IP blocking, the test must **flag a gap** rather than report a false PASS.

DNS caching, JVM resolution, and network proxies can make tests nondeterministic. Control resolvers, caches, TTLs, and transports so you know which step actually resolves. Never hit real cloud metadata or link-local addresses to prove policy; use mocks and local network isolation.

### 22.4. TLS/Proxy Integration Tests

| Condition | Expected |
| --- | --- |
| Valid host/route, cert chain, and SAN | Request succeeds, valid 200 response |
| Valid host/route but cert for another host | TLS hostname validation fails |
| CA absent from truststore | TLS PKIX path validation fails |
| Proxy CONNECT target outside allowlist | Egress proxy rejects before tunnel |
| Corporate TLS inspection with approved CA | Governed by published trust-boundary policy |
| Corporate proxy using unapproved CA | TLS validation fails |
| Proxy 407 | Origin credentials not confused with proxy credentials |
| Gateway rewrite to out-of-route backend | Route/service policy catches or upstream auth blocks |
| Service discovery returns instance outside approved network | Egress/identity policy blocks |
| 401/403 from Inventory | Classified as auth, does not "bypass" host/route check |

### 22.5. Comprehensive Test Matrix

| # | Input / Condition | Primary Expectation |
| --- | --- | --- |
| 1 | `GET https://inventory.example:443/api/stocks/SKU-42` | Allow |
| 2 | `GET http://inventory.example/...` | Deny scheme |
| 3 | `GET https://unknown.example/...` | Deny host |
| 4 | `GET https://inventory.example.evil.example/...` | Deny host |
| 5 | Userinfo `inventory.example@unknown.example` | Deny host/userinfo |
| 6 | `:8443` instead of `:443` | Deny port |
| 7 | Path `/admin` / `/actuator/env` | Deny route |
| 8 | `POST /api/stocks/SKU-42` | Deny method |
| 9 | Percent-encoded slash/dot/semicolon | Deny raw path |
| 10 | Query/fragment on GET stock | Deny URI extras |
| 11 | Malformed URI and Unicode confusable host | Reject, do not send |
| 12 | Scheme `file:`/`gopher:`/relative URL | Deny scheme |
| 13 | HTTPS → HTTP redirect | Do not follow |
| 14 | HTTPS → unknown host redirect | Do not forward token |
| 15 | HTTPS → same host but admin path | Do not follow / route violation |
| 16 | DNS returns unapproved loopback/link-local | Block at egress connect |
| 17 | DNS returns public + private IPv6 | No bypass via second address |
| 18 | HTTP client uses alternate proxy | Proxy scope/egress policy still enforced |
| 19 | Wrong TLS SAN | TLS fails closed |
| 20 | HTTP 401/503 from valid Inventory | Handle status; do not expand allowlist |
| 21 | 100 policy-denied requests | Zero network I/O or secret leakage |
| 22 | 100 valid previews with bulkhead | Quotas are not bypassed |
| 23 | Policy version updated while pool holds connections | Strategy to drain/recreate for new policy |
| 24 | User authorized to read Inventory but not write | POST denied by business/auth policy |
| 25 | Retry through an unregistered backup URL | Deny, never auto-add host |

**Critical testing standard:** distinguish *policy layer PASS* from *network layer PASS*. A Spring filter unit test cannot prove a default-deny firewall; a firewall blocking metadata cannot prove `/admin` paths are blocked inside the application.

## 23. Lab Exercise: Build `InventoryGateway` Without Accepting Arbitrary URLs

### 23.1. Objective

Write an `InventoryGateway` that accepts `sku` and a reservation request, yet **exposes no method taking a raw URL**. The HTTP client is permitted only:

~~~text
GET  https://inventory.example:443/api/stocks/{sku}
POST https://inventory.example:443/api/reservations
~~~

Where:

- `sku`: 1–64 characters, `A-Z a-z 0-9 _ -` only.
- POST body conforms to the server-specified reservation schema; reject arbitrarily large payloads.
- Inventory `Authorization` is attached only for the verified hostname/operation and principal.
- HTTPS truststore and SAN/hostname verification are mandatory.
- Redirects = disabled.
- Connect/response/overall deadlines, max concurrency, and max response size are enforced.
- Egress policy allows only approved connection routes; no direct network access to out-of-scope ranges.
- POST carries a server-contract idempotency key when safe retries are needed.

### 23.2. Sample Policy Configuration

A contract description for team review (this is **not** a standard Spring Boot property):

~~~yaml
outboundSecurity:
  inventory:
    scheme: https
    allowedHosts:
      - inventory.example
    allowedPorts:
      - 443
    allowedOperations:
      - method: GET
        route: /api/stocks/{sku}
        queryPolicy: none
      - method: POST
        route: /api/reservations
        queryPolicy: none
    redirectPolicy: deny
    rejectUserInfo: true
    rejectFragment: true
    credentialsAlias: inventory-service-credential
    tlsTrustAlias: inventory-ca-bundle
    egressPolicyAlias: inventory-approved-network
    totalDeadlineMs: 3000
~~~

Never put **actual tokens/passwords** in that config file. `credentialsAlias` and `tlsTrustAlias` reference externally distributed secret/trust material with rotation and permissions. Config takes effect only when the application **binds, validates, and enforces** those fields; writing YAML without code/transport/network enforcement does not stop SSRF.

### 23.3. Stage A — Build the Gateway from Structured Inputs

Steps:

1. Select the dependency by name/operation enum in code; never let users pass a host.
2. Validate `sku` before constructing the URI.
3. Build the URI from the application-managed base origin and route template.
4. Run `InventoryOutboundPolicy.requireAllowed(...)` before attaching credentials.
5. Configure JDK `Redirect.NEVER` or Reactor Netty `followRedirect(false)` per HTTP engine.
6. Decode the DTO on success; handle 4xx/5xx/transport errors distinctly.
7. Never reuse an `HttpClient` configured with Inventory Authorization to send arbitrary URLs.

**Self-check question:** can an absolute URI enter `RestClient.get().uri(...)` or `WebClient.get().uri(...)` via another code path? If so, will the final filter/interceptor and egress policy stop it?

### 23.4. Stage B — Verify URI Parser and Route Policy

Prepare a test corpus:

~~~text
# Approved
https://inventory.example/api/stocks/SKU-42
https://inventory.example:443/api/stocks/SKU_42

# Scheme/host/port
http://inventory.example/api/stocks/SKU-42
https://unknown.example/api/stocks/SKU-42
https://inventory.example.evil.example/api/stocks/SKU-42
https://inventory.example@unknown.example/api/stocks/SKU-42
https://inventory.example:8443/api/stocks/SKU-42

# Path/query/fragment
https://inventory.example/admin
https://inventory.example/api/stocks/../admin
https://inventory.example/api/stocks/%2e%2e/admin
https://inventory.example/api/stocks/SKU-42%2fadmin
https://inventory.example/api/stocks/SKU-42?debug=true
https://inventory.example/api/stocks/SKU-42#fragment
~~~

The URLs inside this code fence are **offline test data only**, not a list of endpoints to probe in real life. Assert that network calls made on denied cases equal **0** in application policy tests.

### 23.5. Stage C — Verify DNS and Egress Controls

Use a purposeful test resolver or test egress proxy:

- Allow `inventory.example` when it resolves to the **approved test network**.
- Deny the request when the resolved IP lies outside the allowed network.
- Flip DNS between validation and connect; verify the **connect-time policy** blocks the new IP.
- Test both IPv4 and IPv6.
- Test an egress proxy requiring `CONNECT` to the exact host/443; `CONNECT` to any other host/port is rejected.
- Test credential scoping on redirect to another host; the new host receives no Inventory token.

If your organization does not grant permission to configure sandbox egress/firewalls, explicitly document the **missing evidence** and describe the control the platform team needs to deploy; never mark "DNS rebinding protected" just because a hostname unit test passed.

### 23.6. Stage D — Simulate Network Faults and Load

Faults to include:

| Fault | Client Expectation |
| --- | --- |
| URI denied by policy | No network call, no retry, no raw secret logged |
| DNS fails to resolve | Classified transport error, total deadline enforced |
| DNS returns out-of-policy IP | Egress deny, no automatic fallback |
| TLS cert has wrong SAN | Handshake fails, verification never disabled |
| HTTP 302 Location to unknown host | Do not follow, do not leak Authorization |
| HTTP 401/403 | Classified as auth/authz, do not switch host |
| HTTP 429/503 | Bounded retry only if contract permits |
| Oversized response body | Blocked/streamed under quota, resources released |
| 100 concurrent requests | Bounded by bulkhead and pool, no unbounded growth |
| POST commits then network resets | Outcome UNKNOWN; retry with same idempotency key or reconcile |

Focus on **correctness preservation**: 401 is not a DNS error; 503 does not entitle another host to receive the token; cancellation does not prove POST rolled back.

### 23.7. Reporting and Sign-Off Template

| Item | Value to Collect |
| --- | --- |
| Java/Spring/HTTP engine versions | *(fill in)* |
| Endpoint policy version and owner | *(fill in)* |
| Allowed schemes/hosts/effective ports | *(fill in)* |
| Allowed methods/route templates | *(fill in)* |
| URI canonicalization decisions | *(fill in)* |
| Redirect policy and max hops | *(fill in)* |
| DNS/egress implementation and IP ownership | *(fill in)* |
| TLS/credentials scope | *(fill in)* |
| Policy-denied test pass count | *(count)* |
| Network requests emitted on deny | **0** |
| Authorization leaked to unauthorized hosts | **0** |
| Connect-time DNS rebinding test | PASS/FAIL/not verified |
| SSL SAN mismatch test | PASS/FAIL |
| 302 cross-origin test | PASS/FAIL |
| p95/p99 latency & max in-flight | *(measure)* |
| Remaining gaps | *(state clearly with owner)* |

A **passing exercise** must provide evidence that policy denies by default, URI/method/route are checked right at dispatch, credentials stay within scope, the HTTP engine never follows unauthorized redirects, and the egress layer blocks unapproved IPs at connection time. A single `GET 200` does not prove security.

## 24. Anti-Patterns and Code Review Checklist

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| Accepting `targetUrl` directly from user | SSRF to internal hosts/IPs | Accept structured business identifiers and use fixed base origins |
| `url.startsWith("https://inventory.example")` | Allows prefix-spoofed hostnames | Parse URI, exact canonical host |
| Using `contains("inventory.example")` | Userinfo/path/query can contain substring | Use `URI.getHost()` after parser/validation |
| Checking only that scheme is HTTPS | Unknown HTTPS host still receives requests/secrets | Validate host/port/path/method and TLS |
| Checking host without checking path | Calls admin/debug endpoints on same service | Route allowlist and server authorization |
| Checking only port 443 | Calls HTTPS on a different server | Exact origin plus network IP policy |
| Allowing `http` as a "fallback" | Leaks Basic/Bearer, loses confidentiality | Fail closed, fix TLS |
| Auto-following all 302s | Switches host/path/port/credentials | Disable or revalidate every hop |
| Replacing URL with resolved IP and disabling hostname check | Breaks TLS server verification | Preserve logical hostname/SNI/PKIX when pinning IP |
| Validating DNS at T1, HTTP engine re-resolving at T2 | TOCTOU/rebinding | Enforce final IP at connect time |
| Checking only IPv4 A records | Bypass via IPv6 AAAA | Check all addresses and full egress stack |
| Blocking only `169.254.169.254` | Misses private/IPv6/other metadata | Environment-appropriate default-deny egress |
| Blocking all RFC1918 even when internal Inventory resides there | Breaks legitimate functionality | Approved service CIDRs, identity, and network policy |
| Trust-all TLS certs to call internal IP | MITM/credential leak | Proper CA/truststore/SAN |
| Using raw URL strings and decoding multiple times | Parser confusion/traversal | Parse components first, consistent encoding policy |
| Using `path.startsWith("/api/stocks")` | Admin routes or traversal slip through | Match exact route template with bounded variables |
| One global bearer token across all WebClients | Cross-service/tenant credential spill | Per-dependency token scope and separate clients |
| Letting caller pass arbitrary HTTP method | Sends unauthorized DELETE/POST | Operation enum + method allowlist |
| Building allowlists from inbound `Host` | Host header injection | Trusted service configuration |
| Assuming `baseUrl` cannot be overridden | Absolute URIs still override target | Gateway methods + filter/interceptor + egress |
| Relying only on app filters while proxy allows bypass | Network policy goes unenforced | Egress firewall/proxy + direct-egress deny |
| Retrying security denies or TLS mismatches | Retry storms, potential bypass | Never retry policy failures |
| Allowing arbitrary query keys/values | Alters business logic or backend routing | Structured query params, exact set |
| Recording raw URL/Authorization in metrics | Secret leaks / cardinality explosion | Route template, dependency alias, reason code |
| Testing only by asserting exceptions | Request may fire before exception is thrown | Assert HTTP transport/target receives **0** requests |
| Running egress tests against production metadata IP | Risk of unintended access | Simulate via sandbox/dummy endpoints |
| Opening network-wide egress because one integration failed | Shatters trust boundary | Investigate, approve service-specific rule |

### 24.1. Pre-Release Review Checklist

- [ ] API accepts only resource identifiers/operation names, never arbitrary URLs when unnecessary.
- [ ] Exact scheme `https`, canonical hostname, and effective port are restricted per dependency.
- [ ] Userinfo, fragments, unexpected path encodings, and out-of-contract queries are rejected.
- [ ] Methods and route templates are checked against application permissions.
- [ ] Redirect auto-follow is disabled, or every hop is validated and credential scope re-evaluated.
- [ ] DNS rebinding/TOCTOU is mitigated **at the actual connection**, not merely via pre-resolution.
- [ ] IPv4/IPv6, private/internal networks, cloud metadata, and proxy CONNECT are governed by policy.
- [ ] TLS certificate SAN/CA trust matches the dependency; no trust-all or disabled hostname validation.
- [ ] Credentials are selected only after confirming destination/operation; inbound tokens are never blindly forwarded.
- [ ] Query/body size, concurrency, response size, and retries/deadlines have quotas.
- [ ] Policy config has an owner, review, version, tests, and rollback.
- [ ] Negative unit tests prove **zero outbound calls** for denied URLs.
- [ ] Integration tests verify redirect/DNS/TLS/proxy/egress paths cannot be bypassed.
- [ ] Log/metric redaction and `OUTBOUND_*_DENIED` alerts are verified.
- [ ] Upstreams still enforce authorization and idempotency rather than trusting client allowlists alone.

### 24.2. Modifying the Allowlist in Production

A request to "open `api.inventory.example:8443`" requires full evidence:

1. Owning team/account for the hostname and proof of DNS ownership.
2. Endpoint scheme/TLS/certificate identity, including any proxy/ingress termination.
3. Confirmation that port 8443 belongs to the approved service rather than an admin/debug port.
4. Exact operations and routes needed; never open `/**`.
5. Whether existing or new auth tokens apply; scope/least privilege.
6. Updates needed for egress IP/CIDR or proxy CONNECT enforcement.
7. Impact on retries/pool/deadlines/metrics, canary tests, and rollback plan.

If any critical detail is missing, keep **deny-by-default** and clarify instead of opening the entire host or network. Expanding a policy is a security-boundary change and requires firewall-grade governance.

## 25. Self-Check Questions

1. What is SSRF, and why can an HTTP client authorized to call Inventory be abused if it accepts a URL from a user?
2. Why is `https://` a necessary but **insufficient** condition for safe outbound calls?
3. Distinguish RFC 3986 `scheme`, `host`, `port`, `path`, `query`, `fragment`, and `userinfo`.
4. Why does `url.startsWith("https://inventory.example")` fail to guarantee the real host is `inventory.example`?
5. What is the hostname of `https://inventory.example@unknown.example/path`?
6. How does `host.contains(...)` differ from exact canonical hostname matching?
7. Which trust boundaries relate to IPv4 literal `127.0.0.1` and IPv6 literal `[::1]`?
8. If Inventory genuinely runs on a private IP, should you block all of `10.0.0.0/8` or `192.168.0.0/16`?
9. How can DNS A and AAAA records bypass an IPv4-only check?
10. Why does a hostname allowlist **not** inherently prevent DNS rebinding?
11. Why does calling `InetAddress.getAllByName(host)` before `HttpClient.send(uri)` not guarantee the connection uses the checked IP?
12. If you TCP-connect to an approved IP by putting the IP in the URL and disabling TLS hostname verification, is the policy still secure?
13. Do `https://inventory.example:443` and `https://inventory.example` share the same effective HTTPS port?
14. Why can `inventory.example:8443` be a completely different service despite sharing the hostname?
15. Beyond the socket port to the proxy itself, what must an egress proxy handling `CONNECT` inspect?
16. Why does an origin allowlist not authorize arbitrary `GET /admin` or `POST /api/stocks/reset` calls?
17. What risks does `path.startsWith("/api/stocks")` pose with dot segments and encoded path separators?
18. Why does RFC 3986 require splitting URI components before percent-decoding?
19. What discrepancies can `%2e%2e`, `%2f`, and `%25` trigger across parser, transport, and upstream?
20. Why did this lesson choose to **reject all percent-encoding** in the stock route's raw path, and why is that not a universal rule for all APIs?
21. Why is a structured SKU enum/regex superior to accepting a raw path or raw query string?
22. For pricing's `currency` parameter, should input use an enum or accept a raw user query string?
23. Should `URI.getHost()` returning `null` ever be treated as a valid hostname?
24. Why must policy check the HTTP method in addition to the URI?
25. When can a route-valid `POST /api/reservations` still be an unauthorized operation?
26. Why must inbound Bearer tokens not be forwarded to arbitrary downstream hosts?
27. Why does `RestClient.baseUrl(...)` not automatically prevent callers from using an absolute URI?
28. When does `ClientHttpRequestInterceptor` inspect the URI, and why must redirects still be locked on the underlying request factory?
29. What can a WebClient `ExchangeFilterFunction` block, and what can it not block if DNS/proxy reroutes at the transport layer?
30. Why should you never call `block()` or blocking DNS lookups inside a WebClient filter running on the event loop?
31. How does Reactor Netty `followRedirect(false)` differ from checking only the initial URI?
32. When a server returns `302 Location` to an unknown host, how do you prove credentials were not sent?
33. What risks do `307/308` redirects carry if the initial request is a side-effecting POST?
34. Is HTTP `304 Not Modified` a redirect whose `Location` should be followed?
35. Can a CIDR/port-only egress firewall restrict HTTP path `/api/stocks/{sku}` by itself?
36. When user-provided URLs truly must be fetched, what sandbox layers are needed beyond host checks?
37. How does proxy TLS inspection alter trust boundaries and the certificate issuer seen by the client?
38. If service discovery registers an instance with the wrong IP/port, is a business-layer hostname allowlist enough protection?
39. Why is reading `X-Forwarded-Host` from an inbound request to build an outbound URL dangerous?
40. Should a policy-denied error be retried like HTTP 503? Why or why not?
41. When egress policy changes while a pool holds HTTP/2 connections, what must be considered?
42. Why can `BodyHandlers.ofString()` or `collectList()` on unbounded responses cause resource issues even for allowed URIs?
43. What does `assertThrows(SecurityException)` prove on its own, and what extra assertions confirm zero network I/O?
44. Why is testing DNS rebinding against production DNS resolvers/firewalls inappropriate?
45. With `MockWebServer` on `localhost:<random port>`, why can a hardcoded `inventory.example:443` policy not be tested under the exact same config?
46. What are the distinct roles of JUnit unit tests, HTTP integration tests, TLS negative tests, and egress proxy tests?
47. Why do logging raw blocked URLs or putting Authorization in metric labels create security/operational risks?
48. What details regarding owner, TLS, path, port, and credentials must be reviewed for a valid allowlist change?
49. When should an exact domain allowlist be used versus an egress architecture for an open URL fetcher?
50. What checks must the **upstream server** still perform even when the HTTP client enforces a complete outbound policy?

## 26. Official References

- [OWASP — Server-Side Request Forgery (SSRF) Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html): defense in depth, allowlisting, redirects, DNS/IP/routing, network controls, and cloud metadata.
- [OWASP Top 10:2021 — A10 Server-Side Request Forgery](https://owasp.org/Top10/A10_2021-Server-Side_Request_Forgery_%28SSRF%29/): SSRF risk, schema/port/destination allowlists, and network isolation.
- [RFC 3986 — Uniform Resource Identifier: Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): scheme, authority/userinfo, path, query, fragment, percent-encoding, normalization, and parser differential warnings.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP methods, effective request URI, responses, redirects, and idempotency.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): server identity verification via SAN, DNS/IP/URI identifiers, and hostname matching.
- [RFC 1918 — Address Allocation for Private Internets](https://www.rfc-editor.org/rfc/rfc1918): private IPv4 ranges needed for building egress policies.
- [RFC 4291 — IP Version 6 Addressing Architecture](https://www.rfc-editor.org/rfc/rfc4291): IPv6 address classes and notation.
- [JDK 21 — java.net.URI](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URI.html): raw authority/host/path/query parsing, normalization, and resolution.
- [JDK 21 — java.net.IDN](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/IDN.html): IDNA conversion to ASCII, to be applied with intentional hostname policy.
- [JDK 21 — java.net.http.HttpClient](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.html): `send`, `sendAsync`, redirects, proxies, TLS, and connection reuse.
- [JDK 21 — HttpClient.Redirect](https://docs.oracle.com/en/java/javase/21/docs/api/java.net.http/java/net/http/HttpClient.Redirect.html): `NEVER`, `NORMAL`, and `ALWAYS`, critical for endpoint allowlists.
- [Spring Framework — REST Clients](https://docs.spring.io/spring-framework/reference/integration/rest-clients.html): `RestClient`, URI builder, request interceptors, and status handling.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive requests, `ExchangeFilterFunction`, HTTP connectors, and status handling.
- [Spring Framework — WebClient Filters](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-filter.html): intercepting/validating `ClientRequest` before exchange.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): redirects, connection pooling, TLS, HTTP proxies, and timeouts.
- [Spring Cloud OpenFeign Reference](https://docs.spring.io/spring-cloud-openfeign/reference/spring-cloud-openfeign.html): declarative HTTP client, URL configuration, request interceptors, and underlying transports.
- [OkHttp — OkHttpClient API](https://square.github.io/okhttp/5.x/okhttp/okhttp3/-ok-http-client/): client configuration, redirects, interceptors, DNS, and proxies.
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html): business-syntax validation, normalization, and untrusted input handling.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): certificate/hostname verification and HTTPS channel protection.

**Conclusion:** A secure HTTP client needs more than timeouts, connection pooling, or HTTPS. It must restrict **scheme, exact host, effective port, and exact method/path/query per outbound operation**, build URIs from structured business data, avoid parser confusion, and **deny by default**. Redirects, DNS rebinding, proxies, and service discovery can shift the actual destination after URI validation, requiring complementary transport settings, TLS server identity, and **connect-time egress enforcement**. Credentials must go only to authorized dependencies, and the entire policy must be proven through **negative tests confirming zero network requests and zero secret leaks**, not merely a single successful GET 200.
