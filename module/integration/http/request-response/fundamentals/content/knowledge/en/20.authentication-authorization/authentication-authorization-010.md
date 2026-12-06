# Proxy authentication, 407, and distinguishing from origin server authentication

A Java application calls `https://api.example.test/v1/orders/812`. Inside a corporate network, traffic must traverse a **forward proxy** at `proxy.example.test:3128`. The client receives:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Cache-Control: no-store
Content-Length: 0

```

This error **does not mean** the Orders API access token expired or the user lacks permissions on the order. The component demanding authentication is likely the **proxy**, before the request ever reaches the origin server.

Once the client properly authenticates with the proxy, the Orders API can still return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

That is a **challenge from the origin server / resource API**. Both errors contain the word “authentication,” yet **the party requesting credentials, headers, and resolution steps differ**. Sending the Orders API Bearer access token in `Proxy-Authorization` or sending the proxy password in `Authorization` can expose secrets without solving the problem.

The lesson **“Proxy authentication, 407, and distinguishing from origin server authentication”** belongs to the **Authentication and Authorization** chapter in the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module. It traces the HTTP request–response journey across **URL, method, status code, headers, body, protocol versions, and connections**, while analyzing caching, redirects, content negotiation, and transport errors in proxied environments.

All `example.test` domains, accounts, tokens, messages, and data below are **hypothetical**, not real services or live credentials. Headers containing `<...>` are illustrative placeholders.

> **Core rule:** **`407 Proxy Authentication Required`** is an authentication request from a **proxy** to the client; the challenge header is **`Proxy-Authenticate`**, and the credential reply is **`Proxy-Authorization`**. **`401 Unauthorized`** belongs to HTTP authentication of the **origin/protected resource**, using **`WWW-Authenticate`** and **`Authorization`**. Authenticating with one party **does not** grant access rights at the other.

## 1. First: who is the client, proxy, and origin?

### 1.1. Four common roles

| Component | Role | Which authentication might it demand? |
|---|---|---|
| **Client** | Browser, Java app, cURL, or service needing a resource | Presents fitting credentials to each party |
| **Forward proxy** | Intermediary configured on client/network for outbound requests | Can require **407**, checking `Proxy-Authorization` |
| **Reverse proxy / API gateway / CDN** | Entry point fronting an origin system, routing to backends | Can enforce **application** authentication with `401`/`403` or custom policies |
| **Origin server** | Owner of the resource/URI semantics, e.g., Orders API | Can require **401**, checking `Authorization`/cookie/API credentials per contract |

**The word “proxy” alone is not enough to guess the status.** When discussing `407`, we refer primarily to an **HTTP proxy requiring authentication for the proxy itself**. A reverse proxy can return 401 on the application's behalf; never assume every product called “reverse proxy” turns 401 into 407.

### 1.2. Two different request chains

Without a forward proxy:

```text
Java Client
    |
    | HTTPS + Authorization: Bearer <ACCESS_TOKEN>
    v
api.example.test (Origin / API Gateway)
    |
    +-- 401 + WWW-Authenticate (missing/invalid token)
    +-- 403 (principal lacks permission)
    +-- 200/204 (valid and permitted request)
```

With a forward proxy:

```text
Java Client
    |
    | Connect to proxy.example.test
    v
Corporate Forward Proxy
    |
    +-- 407 + Proxy-Authenticate (unauthenticated to proxy)
    |
    | After proxy accepts client
    v
api.example.test (Origin / API Gateway)
    |
    +-- 401 + WWW-Authenticate (API authentication)
    +-- 403 (API authorization or policy)
    +-- 200/204 (success)
```

A single request may have to satisfy **both conditions**: the proxy allows outbound transit and the origin permits resource access. They are two independent decisions.

### 1.3. Separating authentication and authorization at each layer

```text
Proxy:
  "Is this client/process allowed to use my network transit path?"
  -> credential, account, network policy, allowlist, destination policy

Origin:
  "Is this principal allowed to view/edit order 812?"
  -> API token/session, scope, role, owner, tenant, state
```

The proxy may accept corporate account `employee-a` unknown to Orders API; the API may accept Bearer token `orders:read` which the proxy does not use to authorize network egress.

### 1.4. Trust boundary rules

Never treat “authenticated by proxy” as proof the user holds permissions on every API object. Conversely, the origin must never treat `Proxy-Authorization` as an application token.

A reverse proxy/gateway passing trusted user context via internal headers must **strip or overwrite self-declared client identity headers**, and protect the link to the origin. Never trust `X-User-ID: admin` just because a request traversed a proxy.

## 2. What does HTTP 407 mean?

Under HTTP Semantics (RFC 9110), **`407 Proxy Authentication Required`** mirrors the challenge concept of 401, indicating the client **must authenticate to use the proxy** for the request. A proxy returning 407 must send **`Proxy-Authenticate`** containing at least one challenge applicable to that proxy.

### 2.1. A simple 407 exchange

```http
GET http://public.example.test/docs HTTP/1.1
Host: public.example.test

HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-network"
Cache-Control: no-store
Content-Length: 0

```

The lines above pair **a request followed by a response** to teach reading HTTP/1.1, not a single message. With an **HTTP forward proxy**, the client can use an **absolute-form** request-target (including scheme and authority), so the first line reads `GET http://public.example.test/docs HTTP/1.1`.

If the proxy accepts Basic and the credential-transmission environment is secure, the next request may include:

```http
GET http://public.example.test/docs HTTP/1.1
Host: public.example.test
Proxy-Authorization: Basic <BASE64_USER_COLON_PASSWORD>

```

The proxy verifies `Proxy-Authorization` before deciding whether to forward the request to the origin. **This example does not advocate sending Basic passwords across a plaintext HTTP proxy hop**; see the TLS and security sections below.

### 2.2. 407 does not mean the origin received the request

If 407 is returned **before the proxy forwards the request**, the origin may have **no access log** for that request. Check client status 407, proxy logs, and request routing before diagnosing application tokens.

Some environments have multiple proxies or gateways; status 407 identifies only that **a proxy requested authentication**, without guaranteeing which exact proxy unless backed by trusted infrastructure telemetry.

### 2.3. Does every 407 carry a body?

No. A proxy may return:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office-network"
Content-Length: 0

```

or HTML/JSON support info per policy. Clients should rely on **status and `Proxy-Authenticate`**, not scanning bodies for “proxy login.” Sending `Accept: application/json` does not force a proxy to return JSON.

### 2.4. When does a proxy use 403 instead of 407?

A proxy may **have already identified the client** yet forbid access to a destination or method—for instance, policy blocking CONNECT to a forbidden port. Depending on policy and implementation, the proxy may deny with **403 Forbidden** instead of 407.

**407** asks the client to supply proxy credentials per challenge; **403** expresses refusal to perform. Never assume every proxy 403 can be fixed by re-entering a password.

## 3. Four critical headers: two pairs for two recipients

| Party demanding auth | HTTP status | Response challenge header | Request credential header |
|---|---|---|---|
| **Origin / protected resource** | **`401 Unauthorized`** | **`WWW-Authenticate`** | **`Authorization`** |
| **HTTP forward proxy** | **`407 Proxy Authentication Required`** | **`Proxy-Authenticate`** | **`Proxy-Authorization`** |

### 3.1. Origin pair: WWW-Authenticate and Authorization

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Cache-Control: no-store
Content-Length: 0

```

Client replies with origin credentials:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ACCESS_TOKEN_FOR_ORDERS_API>

```

Here `Bearer` is the authentication scheme. The origin checks issuer/audience/token purpose, then scope/owner/tenant/permissions per API contract.

### 3.2. Proxy pair: Proxy-Authenticate and Proxy-Authorization

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Cache-Control: no-store
Content-Length: 0

```

Client can reply with proxy credentials:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <PROXY_ACCOUNT_SECRET_AS_BASE64>

```

This is a **CONNECT request to the proxy**, not a GET request on Orders API. The proxy password is not a JWT access token and **must never be copied into `Authorization` sent to the origin**.

### 3.3. Similar-looking header names cannot be swapped

These fields represent **two completely different authentication contexts**:

```http
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
Proxy-Authorization: Basic <PROXY_ACCOUNT_SECRET_AS_BASE64>
```

**Never** handle failures by:

- Copying `Authorization` to `Proxy-Authorization` upon seeing 407.
- Copying `Proxy-Authorization` to `Authorization` upon seeing 401.
- Sending an OAuth refresh token to a proxy to “open the network.”
- Converting a proxy password into a JWT “because the API uses Bearer.”
- Sending both credentials to hosts unauthorized to receive them.

### 3.4. Realm does not mean permission

`realm="corporate-proxy"` is a **realm/protection-space hint** from the challenge, **not a role** `corporate-proxy` or API permission `orders:write`. It helps scope which credentials the proxy accepts, yet the client must still bind credentials to the **right proxy host/port/scheme and trust policy**.

Similarly, `realm="orders"` in a Bearer challenge does not mean the token inherently holds an `orders` role.

### 3.5. How does origin Authorization traverse a proxy?

Over **unencrypted HTTP** through a forward proxy, a client might send both `Proxy-Authorization` and `Authorization` in one request to the proxy. As an intermediary, the proxy sees HTTP headers, creating token-exposure risks.

Over **HTTPS via a CONNECT tunnel**, the client sends `Proxy-Authorization` in the CONNECT request to the proxy, then establishes TLS to the origin **inside the tunnel**; origin `Authorization` rides inside encrypted HTTPS traffic to the origin and is not exposed by default unless TLS interception is deployed.

This is a fundamental difference in **connections and security boundaries**, detailed next.

## 4. HTTPS through a forward proxy: CONNECT, 407, and tunnels

This is the most common source of 407 errors in developer tooling. The client needs `https://api.example.test:443`, yet network policy routes traffic through forward proxy `proxy.example.test:3128`. The client opens an **HTTP CONNECT tunnel** to the target host/port through the proxy, then runs a TLS session with the origin over that tunnel.

### 4.1. Connection model

```mermaid
sequenceDiagram
    participant C as Java/cURL Client
    participant P as Corporate Forward Proxy
    participant O as Orders Origin
    C->>P: CONNECT api.example.test:443 (no proxy credential)
    P-->>C: 407 + Proxy-Authenticate
    Note over C: Pick trusted configured proxy credential
    C->>P: CONNECT api.example.test:443 + Proxy-Authorization
    Note over P: Verify proxy account + destination policy
    P-->>C: 200 Connection Established
    Note over C,O: TLS handshake to origin through tunnel
    C->>O: HTTPS GET /v1/orders/812 + Authorization Bearer
    Note over O: Verify access token, scope, owner, tenant
    O-->>C: HTTPS 200 or 401/403
```

The diagram depicts a standard **tunnel-forwarding proxy** without TLS interception. If an organization deploys controlled TLS interception, trust/certificate models and traffic visibility differ.

### 4.2. First turn: proxy challenges client

Client sends a request **for the proxy**:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

```

Proxy demands authentication:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp-outbound"
Cache-Control: no-store
Content-Length: 0

```

At this point **no tunnel exists**. The client has not issued any HTTP GET inside TLS to Orders API; the origin may have seen zero requests. **Never log `401 invalid_token` in the application to describe this event.**

### 4.3. Second turn: proxy credentials

If the proxy and client policy allow Basic, the client can send a new CONNECT:

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <PROXY_USER_PASSWORD_BASE64>

```

The proxy verifies the account/permissions to reach the destination, then can reply:

```http
HTTP/1.1 200 Connection Established

```

This is a **success response for CONNECT**, not `200 OK` for `GET /v1/orders/812`. Once switched to tunnel mode, subsequent bytes are tunneled protocol traffic, typically starting with a **TLS handshake** to `api.example.test`.

If the client lacks valid proxy credentials or the proxy blocks the destination, the tunnel **never opens**. The client must handle 407 or policy rejection without placing origin Bearer tokens in CONNECT headers.

### 4.4. Third turn: TLS to origin and HTTP request inside the tunnel

After CONNECT succeeds, the client verifies the origin's certificate/hostname during the TLS handshake. Only then does the client send the HTTP request to Orders API:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_API_ACCESS_TOKEN>
Accept: application/json

```

The origin may return:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Cache-Control: no-store
Content-Length: 0

```

Here **proxy authentication succeeded**, yet **origin authentication failed**. Refreshing the Bearer token per an authorized OAuth flow makes sense for GET, yet has **nothing to do** with re-entering the proxy password.

### 4.5. Distinguishing two 200 codes on one connection

During HTTPS via proxy:

1. **`200` for CONNECT:** proxy permitted the tunnel.
2. **`200` for HTTPS GET:** origin processed the request and returned success.

Clients must never parse “200 Connection Established” as business JSON. HTTP libraries typically handle CONNECT internally and surface only the final HTTPS response; when debugging proxies, inspect **both handshake/tunnel phases** with appropriate tools.

### 4.6. What does the proxy know when using CONNECT?

A standard tunnel-forwarding forward proxy typically sees:

- Which client connected to the proxy.
- The CONNECT target (hostname/port in the request).
- Proxy account details presented directly to the proxy.
- Timestamps, byte counts, tunnel status, and connection metadata.

When TLS is properly established to the origin, **HTTP headers inside TLS like `Authorization` and bodies** are not visible in plaintext to the proxy by default. However, TLS interception, endpoint monitoring, policy-configured decrypting proxies, or misconfigurations change that.

Never claim “an HTTPS proxy cannot see anything”; the proxy still sees CONNECT targets and metadata, and organizations may deploy interception trusted by client trust stores.

### 4.7. CONNECT failures differ from TLS failures

| Phase | Example error | What can be concluded? |
|---|---|---|
| Unable to reach proxy | DNS failure, TCP refused, timeout | No HTTP status from proxy yet |
| Proxy receives CONNECT, returns 407 | `Proxy-Authenticate` challenge | Proxy requires credentials |
| Proxy returns 403 for CONNECT | Destination/port blocked by policy | Not implicitly caused by API token |
| Proxy returns 200 for CONNECT | Tunnel accepted | **Does not yet** prove origin TLS succeeded |
| TLS handshake to origin fails | Certificate/hostname verification fail | No trusted origin HTTP response yet |
| TLS succeeds, origin returns 401 | `WWW-Authenticate: Bearer` | Origin authentication failed |
| Origin returns 403 | Missing object/tenant permission or policy | Do not conclude proxy credentials failed |

Distinguishing the exact **phase** is the fastest way to avoid debugging a 407 as a JWT bug.

## 5. HTTP request-target: why do full URLs appear at proxies?

HTTP/1.1 supports different **request-target** forms. Whether a client connects directly to the origin or via a forward proxy changes the request line seen by the proxy.

### 5.1. Origin-form when talking to the origin

```http
GET /v1/orders/812?view=summary HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_TOKEN>

```

Here the request-target is **path and query**. Host/authority identifies the origin per HTTP request.

### 5.2. Absolute-form when sending HTTP requests through a forward proxy

```http
GET http://public.example.test/docs?lang=vi HTTP/1.1
Host: public.example.test
Proxy-Authorization: Basic <PROXY_CREDENTIAL>

```

Here the request-target is the **full URI**. It tells the proxy which origin to forward the request to. Having a full URL does not mean the request is encrypted; with `http://`, HTTP contents cross the client–proxy hop in plaintext unless TLS protects that hop.

### 5.3. Authority-form for CONNECT

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <PROXY_CREDENTIAL>

```

Here the request-target is **`host:port`**, not a URL with an endpoint path. Thus a proxy access log reading `CONNECT api.example.test:443 407` does not itself indicate GET `/v1/orders/812` was denied.

### 5.4. `OPTIONS *` and common confusions

HTTP/1.1 also defines asterisk-form:

```http
OPTIONS * HTTP/1.1
Host: api.example.test

```

This is a server-wide OPTIONS request-target under HTTP semantics, **not a proxy authentication command**. A CORS preflight `OPTIONS /v1/orders/812` normally uses a resource target, unlike `OPTIONS *`.

### 5.5. Redirects do not automatically switch proxies

`Location` in a 3xx response names the next request target per HTTP semantics. It **does not grant proxy credentials to a new host**. When the target changes scheme/host/port, HTTP clients must evaluate:

- Does the same proxy still apply per PAC/`NO_PROXY`/routing?
- Do proxy credentials apply to the new proxy?
- Should origin `Authorization` be sent to the new destination?
- Might method and body change or replay per redirect type?

Never copy an entire header block unchanged across every hop simply because the library received `Location`.

## 6. Proxy authentication in HTTP/2 and HTTP/3

The **authentication semantics** of 407 do not change with HTTP version. What changes is **framing, header representation, and connection/stream management**.

| Aspect | HTTP/1.1 | HTTP/2 | HTTP/3 |
|---|---|---|---|
| Status code | `HTTP/1.1 407 Proxy Authentication Required` | `:status: 407` | `:status: 407` |
| Request method | Request line | `:method` pseudo-header | `:method` pseudo-header |
| CONNECT target | `CONNECT host:port HTTP/1.1` | `:method: CONNECT` + `:authority: host:port` | CONNECT semantics over HTTP/3 |
| Challenge | `Proxy-Authenticate` header | `proxy-authenticate` header field | `proxy-authenticate` header field |
| Credential | `Proxy-Authorization` header | `proxy-authorization` header field | `proxy-authorization` header field |
| Header encoding | Textual HTTP/1.1 fields | HPACK header block | QPACK header block |
| Tunnel data | Bytes after CONNECT 2xx | DATA frames/stream per CONNECT | HTTP/3 streams, if mode supported |

### 6.1. Illustrative HTTP/2 CONNECT

Logical message before header-block encoding:

```text
:method: CONNECT
:authority: api.example.test:443
proxy-authorization: Basic <PROXY_CREDENTIAL>
```

Proxy may return:

```text
:status: 407
proxy-authenticate: Basic realm="corp-outbound"
```

or `:status: 200` when the tunnel succeeds. **HTTP/2 carries no reason phrase** like `Proxy Authentication Required` on the wire.

For classic CONNECT in HTTP/2, the request **is not simply a GET with `:path`/`:scheme` mandatory like normal requests**. Use a protocol-compliant library supporting CONNECT rather than hand-crafting invalid pseudo-headers.

### 6.2. HTTP/3 and proxy tunneling

In HTTP/3, statuses and field semantics remain HTTP, while streams run over QUIC and header compression uses QPACK. CONNECT and tunneling extensions across scenarios require matching client/proxy protocol/profile support; never assume an HTTP/1.1 proxy configuration automatically works over HTTP/3.

**HTTP/3 does not turn a 407 error into a QUIC error**, and a QUIC/TLS connection failure prior to an HTTP response **does not equal 407**.

### 6.3. Proxy hop and origin hop can use different HTTP versions

Example:

```text
Client --HTTP/1.1 CONNECT--> Proxy
Client ==TLS through tunnel==> Origin
Client --HTTP/2 inside TLS--> Origin
```

Here the proxy handshake shows HTTP/1.1 407/200, while business requests inside use HTTP/2. **Never assume both hops must use the same HTTP version.**

### 6.4. Do not retry tunnels infinitely

HTTP/2/3 multiplexing can cause many streams to fail together when proxy connectivity/authentication breaks. Clients need clear retry/circuit-breaker and credential policies rather than turning every request into a fresh 407 loop exhausting connection pools.

When requests carry streaming bodies or side effects, a tunnel/connection failure **does not prove** the origin skipped an earlier operation. Idempotency/reconciliation is required if the request could have traversed an open tunnel before the connection dropped.

## 7. 407, 401, 403, 404, 429, 502, 504, and 511: do not diagnose by the word “auth” alone

HTTP status indicates protocol-level outcome, yet does not alone prove **which network layer generated the response**. Reading status, challenge header, URI/method, proxy config, and logs together separates them.

| Status | Brief meaning | Prominent header/signal | Necessarily tied to origin account? |
|---|---|---|---|
| **`401 Unauthorized`** | Protected resource needs valid credential | `WWW-Authenticate` | Usually HTTP authentication of origin/fronting gateway |
| **`407 Proxy Authentication Required`** | Proxy needs client authentication | `Proxy-Authenticate` | **No** |
| **`403 Forbidden`** | HTTP component understands yet refuses execution | Policy message; auth challenge optional | **No**; could be origin, proxy, or WAF |
| **`404 Not Found`** | Resource absent or concealed | Challenge may be absent | May be origin policy; do not assume wrong proxy password |
| **`408 Request Timeout`** | Full request not received within wait limit per HTTP semantics | Status + source | Does not prove missing credential |
| **`429 Too Many Requests`** | Rate limit | Optional `Retry-After` | May stem from proxy/gateway/origin quota |
| **`502 Bad Gateway`** | Intermediary received upstream error | Gateway logging | Not inherently 407 |
| **`503 Service Unavailable`** | Service temporarily unavailable | Optional `Retry-After` | Not inherently a credential error |
| **`504 Gateway Timeout`** | Intermediary timed out waiting on upstream | Gateway timeout logs | Does not prove request went unprocessed |
| **`511 Network Authentication Required`** | Authentication needed for network access | Common in captive portals / network access | **Not** the same as HTTP proxy 407 |

### 7.1. Origin 401 and proxy 407 can occur sequentially

A valid sequence:

```text
CONNECT (no proxy credential) -> 407
CONNECT (with proxy credential) -> 200, tunnel open
TLS to origin -> succeeded
GET with expired access token -> 401 + WWW-Authenticate Bearer
GET with new access token -> may return 200 or 403 per API policy
```

Never use how many 407s were handled to infer whether the GET inside the tunnel ran. **Each turn is a distinct request/response.**

### 7.2. 403 after proxy authentication succeeds

A proxy may return 403 by policy:

```http
HTTP/1.1 403 Forbidden
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Destination not allowed</body></html>
```

If the proxy account is valid yet the destination falls outside the allowlist, re-entering the password will not help. Inspect **destination policies, firewalls, port rules, and proxy logs**.

Likewise, a WAF fronting Orders API may return 403 even when the origin Bearer token is valid. Status 403 does not prove the application controller ever evaluated order permissions.

### 7.3. 511 from a captive portal is not 407

Hotel Wi‑Fi may intercept HTTP traffic requiring users to sign in or accept network terms. Status **`511 Network Authentication Required`** is defined for access-network authentication (RFC 6585), **distinct from the HTTP proxy-authentication framework**.

Never send `Proxy-Authorization` carrying corporate proxy passwords to a captive portal. Assess network trust before entering accounts, especially if a captive portal redirects to unusual HTTPS pages/hostnames.

### 7.4. 502/504 after CONNECT requires distinguishing phases

- If the proxy returns `502` **before the tunnel opens**, it could not connect upstream/to the destination.
- If CONNECT succeeded yet the client lost the TLS session or received 504 from an internal proxy/gateway en route to the origin, business-request state depends on how far it traveled.
- If a payment `POST` was already sent and the response was lost, **never blindly retry** merely because status was 504.

For idempotent GETs, bounded retries can make sense; for side-effecting POST/PATCH, use **idempotency keys or status lookups** per API contract.

### 7.5. 407 is not a “JWT 407”

A protected API's Bearer token gets rejected with `401 invalid_token` or `403 insufficient_scope`. **OAuth 2.0 Bearer authentication (RFC 6750) does not use 407 by default.**

Only when a proxy is explicitly designed to advertise a Bearer-compatible scheme in **`Proxy-Authenticate`** may it accept its own Bearer credentials per contract. Never repurpose an Orders API access token as a proxy token.

## 8. Basic, Digest, Negotiate: which scheme does the proxy require?

The **challenge** inside `Proxy-Authenticate` carries an **authentication scheme** (e.g., Basic, Digest, Negotiate) and scheme-dependent parameters.

### 8.1. Basic: Base64 is not encryption

A proxy can challenge with:

```http
Proxy-Authenticate: Basic realm="office-network"
```

A typical Basic credential structure:

```text
username:password
       |
       v
Base64 encode of user-pass octets per scheme
       |
       v
Proxy-Authorization: Basic <BASE64_RESULT>
```

**Base64 is only encoding, not password protection.** Anyone seeing a Basic value can decode it. Never treat `Basic ZGVtbzpwYXNzMTIz` as “safely encrypted” just because it looks different from plaintext (that string corresponds to a demo credential; never use it as a real password).

Protect the **client-to-proxy hop** with proper transport trust—preferring TLS-enabled proxies with certificate verification per architecture, or an appropriate enterprise scheme/protocol. Having an **HTTPS** destination does not automatically encrypt a Basic header sent to a **plaintext HTTP proxy** prior to CONNECT.

### 8.2. Digest and challenge-response mechanisms

A proxy can offer Digest:

```http
Proxy-Authenticate: Digest realm="office-network", nonce="<SERVER_NONCE>", algorithm=SHA-256, qop="auth"
```

The response credential depends on algorithm, nonce, method, request-target, and scheme rules. Never send Base64 of `user:password` to “answer Digest”—**Basic and Digest are different protocols**.

Use libraries supporting the needed scheme rather than hand-coding calculations, nonce counts, protection spaces, or replay handling. Some legacy systems use older profiles; verify security requirements and version compatibility.

### 8.3. Negotiate/Kerberos and proxy SSO

Enterprise networks often send:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Content-Length: 0

```

Depending on the system, clients may use **Negotiate/SPNEGO/Kerberos** with appropriate principals and service principal names. This requires OS, domain/identity, trust, and proxy configuration; never infer from `Negotiate` that username/password should be sent as Basic.

Some legacy enterprise schemes rely on **connection-oriented authentication** or multi-round exchanges. Multiplexing/connection reuse, pools, and proxy failover can affect handshakes. Use libraries/platforms supporting that scheme and policy rather than copying one challenge token across requests or origins.

### 8.4. Proxies may offer multiple challenges

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Proxy-Authenticate: Basic realm="fallback"
Content-Length: 0

```

The client must pick a scheme **both supported and permitted by policy**. Never automatically **downgrade to Basic** just because Basic appears when the transport hop is unprotected or policy mandates Negotiate.

### 8.5. Parsing headers per grammar

A challenge can carry multiple auth-params:

```http
Proxy-Authenticate: Digest realm="office-network", nonce="abc,def", qop="auth"
```

**Commas** can appear inside quoted strings as well as separating auth-params/challenges. `value.split(",")` is not a valid parser for authentication headers.

When a response contains multiple `Proxy-Authenticate` fields, libraries must preserve order/values per rules, treat scheme names case-insensitively, and protect token/parameter values against parsing corruption. Use a maintained HTTP authentication library.

### 8.6. `Proxy-Authorization` need not always appear on the first turn

A client can start without proxy credentials, receive 407, and send another request with the chosen credential. Some clients can **preemptively** send proxy credentials to a known, trusted proxy. Both approaches require:

- Never sending credentials to unverified proxies.
- Enforcing host/port/scheme scoping and challenge policies.
- Never logging secrets or putting them in URLs.
- Limiting challenge/retry rounds.

Preemptive proxy auth does not bypass challenge mechanics; it makes sense only when the client already knows the proxy and credential scheme.

## 9. Scope of Proxy-Authorization, proxy chaining, and trust boundaries

### 9.1. Proxy-Authorization normally applies only to the next proxy

Per HTTP semantics, `Proxy-Authorization` **applies to the immediate proxy receiving the request** that challenged with `Proxy-Authenticate`. It is **not forwarded to the origin by default** nor a network-wide pass.

```text
Client -- Proxy-Authorization P1 --> Forward Proxy P1
                                          |
                                          | forwards request after
                                          | processing P1 credentials
                                          v
                                       Origin
```

Clients **must not send** P1's password to the origin just because the origin is the final destination.

### 9.2. Multi-proxy cases

```text
Client --> Proxy A --> Proxy B --> Origin
```

In some systems with multiple proxies in the same administrative domain, credential management may require **policy-governed credential forwarding** to traverse the chain. This is an **explicit special case**, never general advice to forward `Proxy-Authorization` through every intermediary.

A proxy must know:

- Which client it serves and what it is authorized to do.
- Which credentials **belong solely to itself**.
- Whether forwarding credentials to the next proxy within the same trust domain is permitted.
- When headers must be stripped to avoid leaking to the origin.
- How to audit and redact info at each hop.

### 9.3. Proxy A returning 407 and Proxy B returning 407 are two different things

Suppose:

```text
Client -> Proxy A: CONNECT api.example.test:443
Proxy A -> Client: 407 Basic realm="A"

Client -> Proxy A: CONNECT + Proxy-Authorization A
Proxy A -> Proxy B: attempts opening next hop
Proxy B -> Proxy A: 407 Negotiate realm="B"
```

Proxy A may need its own managed credential/protocol config for Proxy B; **the client must not assume A's credential works for B**. Even if Proxy A relays B's 407 verbatim to the client, the client must understand the trust boundary before sending any secret.

### 9.4. Connection reuse does not turn an origin into a proxy

HTTP clients can reuse TCP connections or HTTP/2 streams to a proxy. Proxy authentication—especially connection-oriented schemes—may carry session/connection bindings. Yet reusing **a proxy connection** does not turn origin `Authorization` into `Proxy-Authorization`.

When switching proxies between requests (failover, load balancing, PAC change), clients must re-check **credential scope**; never automatically send P1's Basic password to P2.

### 9.5. Reverse proxies and API gateways are not “forward proxies needing 407”

In an architecture like:

```text
Browser --> Reverse Proxy / WAF --> Orders Service
```

a reverse proxy can check user sessions/access tokens **on the origin's behalf** and return `401`/`403` to the browser. It may use internal authentication between gateway and service, yet **that does not mean** browsers need to send `Proxy-Authorization`.

**`407` is used when a client must authenticate to use an HTTP proxy as an intermediary**, not a default error code for every product with “proxy” in its name.

### 9.6. Do not trust self-declared identity headers behind proxies

A malicious client can send:

```http
X-Authenticated-User: admin
X-Tenant-ID: other-tenant
```

If a gateway forwards headers verbatim and the origin blindly trusts them, authorization can be bypassed. Gateways must **strip/overwrite** identity headers declared by Internet clients, and origins must trust metadata only over authenticated/protected internal channels.

Proxy authentication **never replaces** origin principal/resource/tenant authorization.

## 10. Where is TLS? Protecting proxy credentials vs. origin credentials

This is an easy pitfall: **an HTTPS destination does not ensure the proxy password was encrypted on the client–proxy hop**.

### 10.1. Plain HTTP proxy: HTTPS to origin, yet proxy hop may be plaintext

```text
Client -- HTTP plaintext CONNECT / Proxy-Authorization --> HTTP Proxy
Client ========= TLS through tunnel ====================> HTTPS Origin
```

If the proxy is configured as `http://proxy.example.test:3128`, the client–proxy hop can be **plaintext HTTP**, even when the target URL is `https://api.example.test`. When using **Basic proxy authentication**, `Proxy-Authorization` can be read by network observers on that hop.

TLS **inside the tunnel** protects request/response content with the origin (given proper certificate verification and no TLS interception). However, it starts **after** the CONNECT/407 exchange, so it **does not automatically protect Basic credentials sent in CONNECT**.

### 10.2. HTTPS proxy: client–proxy TLS and origin TLS are two separate layers

An HTTP proxy accessed over TLS may have a config URI like `https://proxy.example.test:8443`:

```text
Client == TLS A == > HTTPS Proxy
        CONNECT + Proxy-Authorization inside TLS A
        Proxy accepts tunnel
Client == TLS B through proxy == > HTTPS Origin
        GET + Authorization Bearer inside TLS B
```

**TLS A** protects the proxy hop and proxy credentials. **TLS B** protects origin requests with the origin. The client must verify **the proxy's certificate** and **the origin's certificate** per the trust model.

Never assume every HTTP client/JDK/cURL build supports HTTPS proxies identically. If a proxy supports only plaintext HTTP and Basic, evaluate security policy (protected network, stronger auth scheme, or TLS proxy) rather than ignoring the risk.

### 10.3. TLS interception / enterprise inspection

Some enterprise proxies perform **TLS interception**: the proxy terminates TLS with the client using a certificate trusted via an enterprise trust store, inspects traffic, and opens another TLS connection to the origin.

In that case, the proxy can observe origin `Authorization`, headers, and bodies at the HTTP layer. This is a specific security/trust architecture, **not** the default assumption of CONNECT tunneling.

When apps protect highly sensitive data, evaluate TLS inspection policies, log retention, certificate trust, allowed traffic types, and compliance needs. **Never disable certificate verification** to “fix” a 407 issue.

### 10.4. HSTS does not protect an HTTP proxy's password

HTTP Strict Transport Security (HSTS) helps browsers enforce HTTPS to origins per policy. It does not convert a plaintext HTTP proxy into an HTTPS proxy. Protecting proxy credentials requires examining the **client–proxy hop**, not just the destination URL scheme.

### 10.5. DNS and destination policies also have scope

With CONNECT, the proxy may resolve the origin hostname; in other setups the client resolves first, or policies evaluate hostnames/IPs from multiple sources. Determine:

- How the client resolves the proxy hostname.
- How proxy/client resolves the origin per protocol and library.
- Whether proxy allowlists match by hostname, IP, port, or other rules.
- Whether DNS rebinding, misrouting, or inconsistent policy risks exist.

A 407 occurs **before order-permission checks**; a DNS failure before reaching the proxy **is not 407**.

### 10.6. Preventing credentials from leaking into logs

Strictly avoid logging verbatim:

```http
Proxy-Authorization: Basic <PROXY_CREDENTIAL>
Authorization: Bearer <ORDERS_ACCESS_TOKEN>
Cookie: __Host-session=<SESSION_ID>
```

into access logs, traces, debug bundles, support tickets, terminal transcripts, or crash dumps. Store **proxy ID, request ID, destination host/port, status, scheme, timestamp**, and controlled metadata; redact credentials per policy.

When enabling verbose HTTP logging in Java/cURL, verify secret masking before sharing output. **Base64-encoded tokens are still secrets.**

## 11. Configuring proxies properly: browsers, OS, environment, SDKs, and containers

A 407 error can appear “unexpectedly” because a proxy is configured at the **OS, environment variables, PAC, JVM, service mesh, CI runner, or build tool**, even if application code never mentions a proxy.

### 11.1. Common configuration layers

| Configuration source | Example | Diagnostic pitfall |
|---|---|---|
| **Browser / OS proxy settings** | Manual proxy or managed policy | Browser uses a proxy that terminals might not |
| **PAC / WPAD** | Script picking proxy by URL/host | One endpoint routes via proxy A, another direct |
| **Environment variables** | `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, or lowercase variants | Tools follow differing precedence/parsing rules |
| **JVM options / ProxySelector** | `http.proxyHost`, `https.proxyHost`, system proxies | Java SDK behavior may differ from cURL |
| **CI / container configuration** | Env vars in jobs/pods | Works on dev laptop, fails with 407 in CI |
| **Application HTTP client** | Explicit proxy selector, proxy authentication provider | Can override OS settings |
| **Egress gateway / service mesh** | Dedicated outbound policy layer | 403/407 may not come from the expected proxy |

Never assume all libraries treat `HTTP_PROXY` and `HTTPS_PROXY` identically. Some handle **uppercase/lowercase variables differently**, and some ignore specific variable names to mitigate injection risks (notably `HTTP_PROXY` in CGI contexts).

### 11.2. `HTTPS_PROXY` semantics are easily misunderstood

Example:

```text
HTTPS_PROXY=http://proxy.example.test:3128
```

In many tools, this means **HTTPS destinations traverse a proxy reached over HTTP**. It **does not mean** the client–proxy hop is TLS-protected. The proxy URI typically specifies the scheme **to reach the proxy endpoint**, not the origin's scheme.

Conversely:

```text
HTTPS_PROXY=https://proxy.example.test:8443
```

usually means the client connects via **TLS to the proxy** if the tool supports HTTPS proxies. Verify actual config and certificates rather than guessing from variable **names**.

### 11.3. `NO_PROXY` and bypasses

Tools may support `NO_PROXY`/`no_proxy` to list hosts/domains bypassing the proxy:

```text
NO_PROXY=localhost,127.0.0.1,.internal.example.test
```

Wildcards, ports, CIDR syntax, and matching rules **vary across clients**, so never copy one value expecting Java, cURL, and browsers to interpret it identically.

**Never intentionally bypass an organization's security proxy** just to make 407 disappear. If internal services should bypass, configure per policy. A 407 vanishing under direct routing simply shows the request **left the proxy path**, not that proxy authentication is fixed.

### 11.4. PAC and single-URL failures

A PAC script may route by host/scheme:

```text
api-a.example.test -> PROXY proxy-a.example.test:3128
api-b.example.test -> PROXY proxy-b.example.test:8080
internal.example.test -> DIRECT
```

This is illustrative output, not PAC code. When only one endpoint hits 407:

1. Identify which proxy **was actually selected** for that URI.
2. Check which proxy and authentication method the client used.
3. Verify the account is allowed to use that proxy/destination.
4. Correlate logs by request ID and timestamp.
5. Never reuse proxy A's credentials for proxy B automatically.

### 11.5. Browsers and server apps can take different paths

Browsers may obey OS-managed proxy policies while a containerized Java app uses its own `ProxySelector`. Thus:

```text
Browser -> proxy.company -> internet  (407)
Java container -> direct egress       (connection timeout)
```

or vice versa. **Never infer from a working browser request that Java HttpClient authenticated with the proxy.**

### 11.6. Proxy trust and origin trust are separate configurations

Proxies have their own certificates and origins have their own certificates. If a library supports HTTPS proxies, configure trust stores/certificates for each party individually rather than importing unfamiliar CAs globally just to silence a certificate error.

When updating trust configuration, follow your organization's trust governance policy. **Never use trust-all `SSLContext` or `curl --insecure`** to get past 407.

## 12. Browsers, JavaScript fetch, and CORS: why not set `Proxy-Authorization` yourself?

In browsers, proxy selection and proxy authentication belong to the **network stack / browser or OS configuration**, not an application header JavaScript can freely emit to arbitrary destinations.

### 12.1. `Proxy-Authorization` is a forbidden header in browsers

The following is **not a valid way for browser JS to solve 407**:

```javascript
// Intentionally wrong example: browsers forbid scripts from setting Proxy-Authorization.
fetch("https://api.example.test/v1/orders/812", {
  headers: {
    "Proxy-Authorization": "Basic <PROXY_PASSWORD>"
  }
});
```

In Fetch and the browser security model, header names prefixed with `Proxy-` are reserved and forbidden; scripts cannot manage proxy authentication like low-level HTTP clients. Proxy credentials must be provided via permitted browser/network configuration mechanisms.

### 12.2. Origin `Authorization` is a different matter

Browser JS can, per app policy and credential model, send a Bearer token to an API:

```javascript
async function readOrder(orderId, accessToken) {
  const response = await fetch(
    "https://api.example.test/v1/orders/"
      + encodeURIComponent(orderId),
    {
      method: "GET",
      headers: {
        "Authorization": "Bearer " + accessToken,
        "Accept": "application/json, application/problem+json"
      },
      redirect: "error"
    }
  );

  if (response.status === 401) {
    throw new Error("Origin authentication invalid");
  }
  if (response.status === 403) {
    throw new Error("No permission on order");
  }
  if (!response.ok) {
    throw new Error("HTTP " + response.status);
  }
  return response.json();
}
```

This snippet assumes the frontend **already received** a valid, audience-matched access token. It **does not** resolve 407, mint tokens, or describe secure token storage.

### 12.3. A 407 may not surface as a `Response` to JavaScript

The browser may handle the proxy challenge in the network stack/browser UI, or fail the request so `fetch` rejects as a network error depending on config and policy. Hence:

- Scripts may **never directly read** `response.status === 407`.
- `TypeError: Failed to fetch` **does not prove** the request hit an origin 401.
- Inspect proxy settings, browser network diagnostics, policy logs, and actual routing.
- Never trigger “refresh Bearer token” when the root error is 407.

### 12.4. CORS preflight does not solve proxy authentication

For cross-origin `Authorization` headers, browsers normally send a CORS preflight:

```http
OPTIONS /v1/orders/812 HTTP/1.1
Host: api.example.test
Origin: https://app.example.test
Access-Control-Request-Method: GET
Access-Control-Request-Headers: authorization

```

This request belongs to the **browser CORS protocol** checking cross-origin policy. If a proxy blocks the path with 407 before reaching the origin, configuring:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Headers: Authorization
```

at the origin **will not make the proxy accept the client**. CORS and proxy authentication operate at **two distinct decision layers**.

### 12.5. Origin 401 masked by CORS

After proxy auth succeeds, the origin may genuinely return 401 yet lack matching CORS headers on the error path. Browser JS sees only a CORS/network error instead of reading `WWW-Authenticate`.

For frontends to handle origin authentication responses, the server must apply CORS policies to error responses as well if required by contract; reading `WWW-Authenticate` cross-origin may need:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Expose-Headers: WWW-Authenticate
Vary: Origin

```

**Exposing a header does not grant permissions**; it only governs script visibility of the response header. Never emit proxy secrets inside CORS headers.

### 12.6. Origin cookie/session login is still not proxy login

A browser app using:

```http
Cookie: __Host-session=<SESSION_ID>
```

authenticates origin sessions. Session cookies are sent per browser Domain/Path/SameSite/Secure/credentials mode; they **are not** forward-proxy login credentials under `Proxy-Authorization`.

If a user is already logged into the website yet the browser receives 407, resolve **proxy login/configuration**, rather than forcing repeated app logins. Conversely, once network transit succeeds and the app session expires, the proxy account cannot substitute for user login.

## 13. Caching, redirects, and content negotiation with proxy authentication

### 13.1. Caches are not storage for proxy passwords

Proxies or gateways may include HTTP caches, yet **proxy authentication credentials are sensitive data**. A 407 response should usually prohibit caching when carrying diagnostic details or risking stale reuse:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Cache-Control: no-store
Content-Length: 0

```

`Cache-Control: no-store` instructs caches **not to store** the response, minimizing risks of caching sensitive error messages. Not every 407 strictly mandates that directive; response cacheability follows HTTP caching rules (RFC 9111) and actual directives.

Avoid:

- Caching a 407 response and serving it to the wrong client/route, prompting endless credential re-entry.
- Storing raw `Proxy-Authorization` in cache keys, access logs, or telemetry.
- Echoing proxy credentials in a “debug” response body returned by the origin.
- Reusing user A's proxy-auth credentials for user B's connection when contexts differ.

### 13.2. Private origin responses must never leak through proxy caches

Suppose Alice passes the proxy and the origin returns:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"orderId":812,"owner":"alice"}
```

A misconfigured shared cache might serve Alice's data to Bob if it fails to isolate by principal/permissions or ignores directives.

Proxy authentication **does not replace origin authorization and data isolation**. For requests carrying `Authorization`, shared caches face special restrictions under RFC 9111; custom API keys/cookies may require dedicated policies. Never assume a proxy permitting network transit makes sharing cached responses safe.

### 13.3. ETag and 304 do not bypass proxies or origins

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <ORDERS_TOKEN>
If-None-Match: "order-812-v3"

```

A `304 Not Modified` response contains no response content and pertains only to **conditional requests/cache validation**, granting no authentication rights. If the origin access token was revoked or the proxy demands a fresh account, **a matching ETag never bypasses either policy**.

A cache handling requests with authorization must obey both cache rules and the current principal's permission to use the representation.

### 13.4. Redirects and credential scope

Suppose the origin returns:

```http
HTTP/1.1 302 Found
Location: https://files.example.test/export/812
Content-Length: 0

```

The client may need to:

1. Decide whether the new origin may receive the Orders API Bearer token (usually **no** if audience/host differ).
2. Decide whether the new URI routes through the **same proxy** or a different one per config.
3. Determine whether a new proxy may receive the previous proxy credentials.
4. Check URL/scheme/port, redirect count, method, and body replay.
5. Never send secrets over plaintext `http://` when starting from HTTPS.

**407 is not a redirect.** It does not mean “go to the origin login page via Location” like web login flows. A proxy might present an authentication prompt, yet clients must recognize it as proxy auth and avoid triggering origin OAuth token refresh.

### 13.5. Content negotiation does not change who is authenticating

Client sends:

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Accept: application/json
Accept-Language: vi
Authorization: Bearer <ORDERS_TOKEN>

```

If the proxy returns:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Type: text/html; charset=utf-8
Cache-Control: no-store

<html><body>Proxy login required</body></html>
```

the client must inspect **actual received status and Content-Type**, rather than parsing HTML as JSON just because the request included `Accept: application/json`.

At an origin API, error bodies may be `application/problem+json` per RFC 9457; proxies/WAFs can use different formats. A code path assuming “every 4xx is Problem Details” triggers parsing exceptions that obscure the 407 root cause.

### 13.6. HEAD, 204, and 304 carry no response content

A HEAD request through a proxy can hit a 407 challenge before the origin ever sees HEAD. Yet the **HEAD method** dictates no response content body under HTTP semantics; clients must rely on status/challenge/headers rather than expecting JSON bodies.

Likewise, `204 No Content` and `304 Not Modified` carry no content per semantics. A proxy returning `200` for CONNECT has no JSON “business result” to parse either; after CONNECT 2xx follows tunneled data.

### 13.7. `Proxy-Authorization` is sensitive to logs and caching

Avoid copying or reusing `Proxy-Authorization` across layers:

```text
Browser / SDK
   -> Forward Proxy A: Proxy-Authorization A
   -> Forward Proxy B: only per policy if a trusted relationship exists
   -> Origin: MUST NOT receive proxy credentials of A/B by default
```

For diagnostics, record non-sensitive account IDs and request IDs instead of raw Basic values. If proxies use SSO tokens, those too behave as bearer-like secrets and must be protected.

## 14. Java 11 HttpClient: `ProxySelector` and `Authenticator`

Java can use `java.net.http.HttpClient` with **`ProxySelector`** to choose proxies and **`Authenticator`** to supply proxy credentials. The example aims to **restrict credentials solely to the configured proxy**, never leaking proxy passwords to Orders API.

### 14.1. Configuration pattern checking the exact proxy

```java
import java.io.IOException;
import java.net.Authenticator;
import java.net.InetSocketAddress;
import java.net.PasswordAuthentication;
import java.net.ProxySelector;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class ProxyAuthenticationHttpClient {
    private static final String PROXY_HOST = "proxy.example.test";
    private static final int PROXY_PORT = 3128;

    public static void main(String[] args) {
        String proxyUser = System.getenv("PROXY_USER");
        String proxyPassword = System.getenv("PROXY_PASSWORD");

        if (proxyUser == null || proxyUser.isBlank()
                || proxyPassword == null || proxyPassword.isBlank()) {
            System.err.println("Test-environment proxy credentials required.");
            return;
        }

        Authenticator proxyAuthenticator = new Authenticator() {
            @Override
            protected PasswordAuthentication getPasswordAuthentication() {
                // Important: supply credentials ONLY for PROXY,
                // never to the HTTP origin when origin returns 401.
                if (getRequestorType() != RequestorType.PROXY) {
                    return null;
                }
                if (!PROXY_HOST.equalsIgnoreCase(getRequestingHost())
                        || getRequestingPort() != PROXY_PORT) {
                    return null;
                }
                // Use Basic scheme only when policy permits and
                // the transport hop to proxy is suitably protected.
                if (!"basic".equalsIgnoreCase(getRequestingScheme())) {
                    return null;
                }
                return new PasswordAuthentication(
                        proxyUser, proxyPassword.toCharArray());
            }
        };

        HttpClient client = HttpClient.newBuilder()
                .proxy(ProxySelector.of(
                        new InetSocketAddress(PROXY_HOST, PROXY_PORT)))
                .authenticator(proxyAuthenticator)
                .connectTimeout(Duration.ofSeconds(5))
                .followRedirects(HttpClient.Redirect.NEVER)
                .build();

        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://api.example.test/v1/orders/812"))
                .timeout(Duration.ofSeconds(10))
                .header("Accept", "application/json")
                .GET()
                .build();

        try {
            HttpResponse<Void> response = client.send(
                    request, HttpResponse.BodyHandlers.discarding());
            System.out.println("HTTP status (API-level if tunnel succeeded): "
                    + response.statusCode());
            System.out.println("Content-Type: "
                    + response.headers()
                              .firstValue("Content-Type").orElse("(none)"));
        } catch (IOException e) {
            // Proxy CONNECT/407 errors may be reported by HttpClient
            // as I/O exceptions depending on JDK/challenge/config.
            System.err.println("Transport/Proxy error: "
                    + e.getClass().getSimpleName());
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            System.err.println("Request interrupted.");
        }
    }
}
```

**Limitations to read carefully:**

1. This is an **illustrative configuration and trust-boundary example**, not a guarantee every JDK/HTTP proxy permits Basic on CONNECT. Some Java versions **disable Basic for HTTPS tunneling** by default via JDK security policies like `jdk.http.auth.tunneling.disabledSchemes`.
2. **Disabling disabled-Basic security policies is not recommended** just to pass 407. Instead, use a TLS-protected proxy / authentication method meeting security policy, or organization-approved configurations.
3. Java's built-in `ProxySelector.of` specifies the proxy endpoint without **making the proxy hop an HTTPS TLS proxy**; verify actual library/deployment capabilities and trust.
4. The callback supplies credentials only when `RequestorType.PROXY` **and** expected host/port/scheme match. On origin `401`, it returns `null`, preventing password leaks to the origin.
5. `proxyPassword` remains a secret in the Java process; reading environment variables is illustrative only. Production should use a secret manager and keep credentials out of logs/heap dumps.
6. `HttpClient.send()` typically returns an `HttpResponse` on origin 401/403, yet **CONNECT/proxy challenge** errors may surface differently depending on implementation, scheme, and phase. Never rely on `response.statusCode() == 407` catching every 407.
7. `BodyHandlers.discarding()` consumes finite bodies when responses arrive, avoiding leaked error streams; streaming handlers must close/cancel cleanly.
8. There is no origin Bearer token in this snippet. If the API requires a token, it must be supplied separately per Orders API contract, never with the proxy password.

### 14.2. Two `Authenticator` roles in Java

`java.net.Authenticator` can receive callbacks for:

- **`RequestorType.PROXY`:** proxy authentication, related to 407.
- **`RequestorType.SERVER`:** HTTP server/origin authentication, related to 401.

Never write a callback returning a `PasswordAuthentication` unconditionally regardless of requestor type; it can leak proxy credentials to origins or unintended hosts.

### 14.3. Why can `407` become an `IOException` in Java?

With HTTPS over a proxy, the CONNECT handshake is the **transport-establishment** step prior to the API request. HTTP libraries may handle proxy challenges inside the network stack; if the tunnel cannot open, they can throw an `IOException` instead of returning a `GET` response object.

Some libraries/configurations expose 407 directly via status, while others throw exceptions containing proxy details. Thus **your Java API contract and client version dictate the diagnostic path**, rather than relying solely on `if (status == 407)`.

### 14.4. Do not manually attach `Proxy-Authorization` on origin requests

Avoid:

```java
// Intentionally wrong: never attach proxy credentials as an application header.
HttpRequest wrong = HttpRequest.newBuilder()
        .uri(URI.create("https://api.example.test/v1/orders/812"))
        .header("Proxy-Authorization", "Basic <PROXY_SECRET>")
        .GET()
        .build();
```

Java `HttpClient` may restrict certain headers and manages proxy auth internally. Even where another framework allows setting this header, credentials must be scoped **exclusively to the proxy hop**, never injected arbitrarily into origin request headers.

### 14.5. Origin 401 still needs separate handling

Suppose the proxy opened the tunnel yet the origin returns:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
Content-Length: 0

```

Then the Java client needs an **Orders API access token** per OAuth/API contract. The proxy `Authenticator` above does not obtain that token. Never repurpose a proxy account as `Authorization: Bearer ...`.

## 15. cURL: observing 407, testing proxy auth, and separating origin 401

Commands use illustrative `example.test` domains and **Unix shell** syntax. Practice only against authorized proxies/sandboxes. **Never put real passwords directly in command lines, source code, terminal history, or support tickets.**

### 15.1. Traversing an HTTP proxy without credentials

```bash
curl --http1.1 \
  --proxy http://proxy.example.test:3128 \
  --noproxy "" \
  --max-time 15 \
  -i \
  https://api.example.test/v1/orders/812
```

For HTTPS origins, cURL normally sets up a **CONNECT tunnel**. If the proxy requires authentication and the client sends none, **407 and Proxy-Authenticate** may appear during the CONNECT phase.

Notes:

- `--proxy` specifies the proxy explicitly. `--noproxy ""` in this example prevents **bypass rules from skewing the test**; use only when network policy allows traversing that proxy.
- `--max-time 15` caps total command duration to prevent hanging indefinitely.
- `-i` requests printing response headers, though cURL may show/hide CONNECT details depending on version and flags.
- There is no origin Bearer token in this sample request. If proxy auth succeeds, the origin may return **401** because the API call is unauthenticated.

### 15.2. TLS-protected HTTPS proxy

When tools, proxies, and policies support **HTTPS proxies**:

```bash
curl --http1.1 \
  --proxy https://proxy.example.test:8443 \
  --proxy-user "$PROXY_USER" \
  --proxy-basic \
  --max-time 20 \
  -i \
  https://api.example.test/v1/orders/812
```

Depending on environment/cURL, providing only username prompts **interactively for the password** instead of exposing it on the command line. Avoid `--proxy-user "user:plaintext-password"` on shared terminals because it leaks via shell history or process diagnostics.

`--proxy-basic` here selects Basic **only if permitted by the organization** and TLS to the proxy is properly verified. If the proxy uses Negotiate/Digest or lacks HTTPS proxy support, **do not force Basic/trust-all**. Use the method approved by your proxy administrator.

### 15.3. If the proxy requires Negotiate or another scheme

A proxy may return:

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Content-Length: 0

```

Configure the client to use Negotiate/SPNEGO/Kerberos accepted by the OS and proxy. cURL supports options depending on build; never switch to Basic username/password simply because Basic is easier to type.

**The scheme is dictated by the proxy challenge and policy**, not the origin endpoint's name.

### 15.4. Proxy credentials and origin Bearer credentials in the same journey

Once proxy auth is safely established, the client can send the **origin access token** inside the HTTPS GET:

```bash
curl --http1.1 \
  --proxy https://proxy.example.test:8443 \
  --proxy-user "$PROXY_USER" \
  --proxy-basic \
  -H "Authorization: Bearer $ACCESS_TOKEN" \
  -H 'Accept: application/json, application/problem+json' \
  --max-time 20 \
  -i \
  https://api.example.test/v1/orders/812
```

The two credentials have **different recipients**:

1. `PROXY_USER` and password authenticate with the proxy.
2. `ACCESS_TOKEN` was issued for Orders API.

Never copy `ACCESS_TOKEN` into `--proxy-user`, and never rewrite `Authorization: Bearer` as `Proxy-Authorization: Bearer` on 407.

**Warning:** because the command includes an Authorization header, never enable trace/verbose flags and share raw output. Environment variables and process arguments can still leak depending on OS/tools; use secret managers or interactive credential providers per your threat model.

### 15.5. Observing CONNECT status and final HTTP response

Some cURL versions support:

```bash
curl --http1.1 \
  --proxy http://proxy.example.test:3128 \
  --max-time 15 \
  -sS \
  -o /dev/null \
  -w 'CONNECT=%{http_connect} FINAL=%{http_code}\n' \
  https://api.example.test/v1/orders/812
```

Reference meanings:

- `%{http_connect}`: status of the **CONNECT response from the HTTP proxy**, when CONNECT occurs.
- `%{http_code}`: final HTTP response status reported by cURL for the transfer per tool behavior.
- `000` in write-out when no HTTP response arrived is not a server-emitted HTTP status.

Write-out variables, CONNECT failure behavior, and output formatting vary by cURL version/build. **Never rely solely on one final number** when diagnosing 407; inspect stderr/exit codes, proxy logs, and connection phases too.

### 15.6. HEAD has no content

```bash
curl --http1.1 \
  --proxy https://proxy.example.test:8443 \
  --proxy-user "$PROXY_USER" \
  --proxy-basic \
  -I \
  https://api.example.test/v1/orders/812
```

`-I` requests HEAD. If the origin returns 401, the HEAD response **has no content body**; if the proxy returns 407 during CONNECT, it may likewise have no body. **Never treat a missing JSON body as a reason to retry infinitely.**

### 15.7. Verifying the HTTPS proxy's certificate

For HTTPS proxies using an organization-approved private CA, some tools support configuring a dedicated proxy CA certificate (e.g., cURL's proxy CA certificate option). Obtain the CA from a **trusted source** and verify certificates/hostnames properly.

Never use:

```bash
# INTENTIONALLY DISCOURAGED:
curl --proxy-insecure --insecure ...
```

to bypass TLS validation to proxies/origins. When certificate errors occur, fix the trust chain/hostname/configuration instead of disabling checks.

### 15.8. Avoid blind auto-redirects and auto-retries

- `-L` follows redirects; evaluate origin and credential forwarding before enabling.
- `--retry N` applies cURL's retry rules to qualifying errors; **it does not fix 407** by fetching the right proxy password.
- `--retry-all-errors` can be dangerous on requests with side effects.
- `-v`/traces can expose `Proxy-Authorization`, `Authorization`, `Cookie`, and sensitive URLs.
- Never turn `POST` into repeated attempts after 407/timeout when business-operation outcomes are uncertain.

### 15.9. PowerShell and other shells

The commands above use `$PROXY_USER`, `$ACCESS_TOKEN`, and `/dev/null` per Unix shells. In PowerShell, environment variables are normally accessed as `$env:PROXY_USER`; line continuations and null devices also differ. Check your cURL build's help and **never copy Unix commands blindly while ignoring quoting errors**.

## 16. Workflow for diagnosing 407 without exposing credentials

Suppose an API call fails. Identify **at which layer an HTTP response was received** before changing tokens or application code.

### 16.1. Overall workflow

```mermaid
flowchart TD
    A["Client reports request failed"] --> B{"HTTP response status present?"}
    B -- "No" --> C["Check DNS/TCP/TLS/timeout and proxy routing"]
    B -- "Yes" --> D{"What are status and headers?"}
    D -- "407 + Proxy-Authenticate" --> E["Identify actual forward proxy; credential/proxy scheme/trust"]
    D -- "401 + WWW-Authenticate" --> F["Origin/gateway auth, audience-matched token/session"]
    D -- "403" --> G["Check proxy/WAF/origin policy and resource authorization"]
    D -- "429/503/502/504" --> H["Check throttling/upstream and retry budget"]
    D -- "3xx" --> I["Check Location, origin, proxy route, credential forwarding"]
    D -- "2xx" --> J["Parse body/content per API contract"]
    E --> K{"Did Proxy CONNECT succeed?"}
    K -- "No" --> L["No HTTPS request reached origin"]
    K -- "Yes" --> M["Check origin TLS and API status inside tunnel"]
```

**Read the actual status of each phase**: 407 can belong to CONNECT, while the application's final status may not exist if the tunnel never opened.

### 16.2. Step 1 — Identify which proxy is used

Verify:

1. Exact target URI: scheme, hostname, port, and method.
2. Proxy settings for the specific process/container/JVM.
3. PAC/`NO_PROXY` rules, not just env vars visible in your shell.
4. Whether the proxy hostname/port resolved and connected.
5. Whether proxy chaining/failover or service mesh egress is active.

Never enable direct connections solely to evade organizational proxy policies. If a request is meant to go direct by architecture, configure bypasses per approved policy and verify.

### 16.3. Step 2 — Separate requests to the proxy vs. origin

Inspect access-controlled logs:

```text
proxy_access:
  client=approved-job
  proxy=proxy.example.test:3128
  target=api.example.test:443
  method=CONNECT
  status=407
  auth_scheme=Basic
  request_id=req-10f2

origin_access:
  [no request req-10f2]
```

If the tunnel never opened, do not hunt for bugs inside **OrdersController.java** or refresh the user's JWT.

### 16.4. Step 3 — Check the challenge and authentication scheme

Questions to ask:

- Does `Proxy-Authenticate` require **Basic, Digest, Negotiate**, or a custom scheme?
- Does the client library support that scheme?
- Is the proxy account still active and permitted to use the proxy?
- Are there host/port/realm constraints or trusted identity providers?
- Is there an auth loop because the client fails to cache/apply credentials properly?
- Does the Java JDK disable schemes on CONNECT by policy?

Never guess dozens of random passwords or disable policies just to “verify.” Follow least privilege and security monitoring using valid configs and logs.

### 16.5. Step 4 — Ensure credentials reach the right party

| Credential | Where it belongs | Where NEVER to put it |
|---|---|---|
| Proxy account/password | Configured proxy, per proxy scheme | Origin `Authorization`, URL query, redirect hosts |
| Orders API access token | `Authorization: Bearer` to audience-matched Orders API | `Proxy-Authorization`, proxy login forms |
| OAuth refresh token | Authorization server/token endpoint | Orders API, forward proxy |
| Origin session cookie | Browser/origin per cookie scope | Proxy auth fields, arbitrary origins |
| Proxy Kerberos ticket | Trusted proxy/service scheme matching SPN | Unintended origins or logs |

Never treat proxy and origin as one security principal or share passwords/tokens across them just because both belong to the same organization.

### 16.6. Step 5 — Verify TLS on both hops

With an HTTPS proxy:

- Did client–proxy TLS finish with a valid certificate?
- Does the proxy require additional client authentication?
- After CONNECT, did origin TLS finish with the right certificate/hostname?
- Is TLS inspection altering the trust chain?

Never map an `SSLHandshakeException` to 407 when no `Proxy-Authenticate` was ever received. Conversely, a complete HTTP 407 response is not an origin certificate error.

### 16.7. Step 6 — Check retry policy

After 407:

1. Are permitted proxy credentials available for the right scheme?
2. Can the challenge be safely answered to the verified proxy?
3. How many auth retries have already run?
4. Did the tunnel open or is it still 407?
5. Is the request safe to replay in its current phase?

**Cap 407 loops.** If Basic credentials fail repeatedly, stop and inspect account/policy rather than triggering account lockouts or overloading infrastructure.

After origin 401, handle origin tokens separately. After origin 403, never retry with the same credentials to bypass permissions. On timeouts after write operations, apply idempotency/status lookups.

### 16.8. Step 7 — Isolate caching, redirect, and browser behaviors

- Is the browser silently handling proxy challenges and hiding statuses from JavaScript?
- Did the proxy block a CORS preflight before the real GET left?
- Did a redirect route the request to a different proxy/host?
- Did a CDN cache private responses improperly?
- Did a client auto-follow a redirect to a `200` HTML login page and mistake it for API JSON?
- Do proxy logs show 407 while origin logs remain empty?

Checking these questions prevents editing authentication code when the fault lies in the **network path**.

## 17. Analyzing complete traces

These traces combine multiple **distinct HTTP messages** to illustrate the flow. Markers like `[PROXY PHASE]` and `[ORIGIN PHASE]` **are not HTTP headers**; they simply label layers.

### 17.1. Trace A — 407 before CONNECT; origin never called

```text
[CLIENT -> PROXY]
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443

[PROXY -> CLIENT]
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corporate-proxy"
Content-Length: 0

[NO TLS TUNNEL]
[NO ORIGIN HTTP REQUEST]
```

**Reading the result:** The proxy requires the client to prove rights to use the proxy. The origin never received GET. Use `Proxy-Authorization` with credentials matching the permitted scheme/trust; do not refresh Orders API access tokens.

### 17.2. Trace B — CONNECT succeeds yet origin returns 401

```text
[CLIENT -> PROXY]
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Basic <CORP_PROXY_CREDENTIAL>

[PROXY -> CLIENT]
HTTP/1.1 200 Connection Established

[TLS HANDSHAKE TO api.example.test THROUGH TUNNEL]

[CLIENT -> ORIGIN INSIDE TLS]
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <EXPIRED_ACCESS_TOKEN>

[ORIGIN -> CLIENT INSIDE TLS]
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token"
Content-Length: 0
```

**Reading the result:** The proxy accepted the credentials and opened the tunnel. The origin received GET, yet rejected the Bearer token. **Do not re-enter the proxy password** because 401 belongs to API authentication.

### 17.3. Trace C — Valid origin token lacking permission

```text
[PROXY AUTH AND CONNECT: SUCCESS]
[TLS TO ORIGIN: SUCCESS]

[CLIENT -> ORIGIN]
PATCH /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Bearer <READ_ONLY_ACCESS_TOKEN>
Content-Type: application/json

{"note":"Deliver in the afternoon"}

[ORIGIN -> CLIENT]
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer realm="orders", error="insufficient_scope",
                  scope="orders:write"
Content-Length: 0
```

**Formatting note:** Wrapping `scope="orders:write"` onto the next line in the trace is solely for readability; on the wire, encode headers per valid syntax rather than creating spurious folded header lines with arbitrary leading whitespace.

**Reading the result:** Both proxy auth and token verification may have succeeded, yet policy forbids PATCH. Resending the same token or changing the proxy password will not create `orders:write`.

### 17.4. Trace D — Proxy rejects destination without re-challenging

```text
[CLIENT -> PROXY]
CONNECT blocked.example.test:25 HTTP/1.1
Host: blocked.example.test:25
Proxy-Authorization: Basic <VALID_PROXY_CREDENTIAL>

[PROXY -> CLIENT]
HTTP/1.1 403 Forbidden
Content-Length: 0
```

**Reading the result:** Proxy credentials may be valid, yet the destination/port violates policy. This is **proxy authorization** (per config), not automatically 407 or Orders API 403.

### 17.5. Trace E — Proxy demands a scheme unsupported by the client

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Content-Length: 0

```

The client only speaks HTTP Basic or lacks Kerberos configuration. It must not send corporate passwords in Basic because **the proxy did not offer Basic**. The fix is properly configuring client/SSO or asking administrators which methods are supported. Never download untrusted plugins/credential handlers.

### 17.6. Trace F — Java 11 fails to establish HTTPS tunnel

```text
Client config:
  ProxySelector = proxy.example.test:3128
  Authenticator = proxy account
  Target URI = https://api.example.test/v1/orders/812

Proxy:
  407 + Proxy-Authenticate: Basic

Java:
  HTTP client reports CONNECT/proxy authentication failure
  No origin HTTP response object
```

**Reading the result:** Check **JDK auth scheme policy** (such as Basic disabled for tunneling), proxy config, trust, and `Authenticator.RequestorType.PROXY`. Do not tweak origin JWT parsing because GET never reached the origin. Disabling JDK security protections to send Basic over an unencrypted proxy hop is not recommended.

### 17.7. Trace G — Browser reports CORS yet proxy returned 407

```text
Browser:
  fetch("https://api.example.test/v1/orders/812",
        { headers: { Authorization: "Bearer ..." } })

Network:
  Browser selects corporate forward proxy
  Proxy returns 407 before CONNECT tunnel opens
  Browser JS sees network/CORS-style failure

Origin:
  no request
```

**Reading the result:** This is not proof the browser token lacks scope or Orders API CORS headers are broken. Fix **proxy settings/authentication** at the network/browser layer first; only after the tunnel opens can you tell whether the origin needs CORS configuration.

### 17.8. Trace H — 200 HTML login page after redirect

```text
Forward Proxy CONNECT -> 200, tunnel established
Origin GET /v1/orders/812 -> 302 Location: /login
Client auto-follows /login -> 200 Content-Type: text/html
SDK tries JSON parse -> error
```

**Reading the result:** The final 200 belongs to the **login page**, not an order JSON payload. Never blame a parser error on 407. Inspect the redirect chain, origin auth contract, and content type; limit auto-follow redirects when carrying API credentials.

### 17.9. Trace I — Proxy opened tunnel yet TCP/TLS dropped mid-POST

```text
Proxy CONNECT -> 200
TLS origin handshake -> success
Client sends POST /v1/payments with an access token
Origin may commit payment
Connection resets before client receives response
```

**Reading the result:** The client **lacks a reliable HTTP response to conclude the operation failed**. It must not assign `407` or `401` to this failure when no status arrived. Use idempotency keys, reconciliation, or status lookups per API contract before replaying POST.

### 17.10. Trace J — Multi-hop proxy chain

```text
Client -> Proxy A:
  407 Basic realm="proxy-a"
Client authenticates to A
A -> Proxy B:
  B requires Negotiate authentication
Origin:
  not reached until all required proxy policies succeed
```

**Reading the result:** Never use Proxy A's Basic password to satisfy Proxy B's scheme. Explicit trust/credential delegation and routing policies are required. The issue likely lies between the two managed network proxies, not Orders API.

## 18. Proxy authentication testing matrix

When testing a proxied HTTP client/gateway, do not check only “final API call returned 200.” Measure **status, layer, challenge, credential leaks, body, redirects, connections, and retries**.

| Test case | Expected result |
|---|---|
| No proxy configured, network blocks direct egress | Diagnose routing/timeout cleanly; never assign 407 without response |
| Proxy present, client sends no credential | Proxy may return **407 + Proxy-Authenticate** |
| Wrong proxy Basic account | Stop after bounded challenge attempts; no brute-force |
| Valid proxy account, permitted destination | CONNECT succeeds or proxy forwards request |
| Valid proxy account, forbidden destination | May get 403 policy; do not auto-refresh token |
| Client tries Basic when proxy only allows Negotiate | Do not downgrade/guess passwords; report scheme mismatch |
| Proxy offers multiple challenges | Client picks policy-compliant scheme; parser handles multiple fields |
| Proxy omits `Proxy-Authenticate` on 407 | Detect incomplete response per HTTP semantics |
| Origin returns 401 Bearer after CONNECT 200 | Handle origin authentication separately from proxy auth |
| Origin returns 403 `insufficient_scope` | Never resend `Proxy-Authorization` to solve API permissions |
| Origin returns 404 masked resource | Do not infer proxy authentication failed |
| Forward proxy returns 407 on HTTPS CONNECT | No origin GET happens until tunnel opens |
| Proxy 200 CONNECT, origin TLS fails | Never map certificate error to 407 |
| Plaintext HTTP proxy + Basic | Security test flags credential exposure on proxy hop |
| HTTPS proxy using trusted CA | Both client–proxy TLS and origin TLS verified |
| Controlled TLS inspection | Verify trust store and what is visible/redacted from logs |
| Java `Authenticator` receives `SERVER` 401 | Never supply proxy password to origin |
| Java `Authenticator` receives `PROXY` 407 from another host | Never supply known proxy's credentials to a different host |
| JVM Basic CONNECT scheme disabled | Clear policy diagnosis; never disable security defaults |
| Browser fetch tries setting `Proxy-Authorization` | Browser blocks script from setting forbidden header |
| Browser runs CORS preflight, proxy returns 407 | Never treat preflight failure as origin 401 |
| Redirect from origin to another host | Never forward origin Bearer credential or proxy secret out of scope |
| Request routed to Proxy A or B via PAC | Picks exact account/trust context per proxy |
| `NO_PROXY` routes directly | Detect real routing; never treat vanished 407 as authenticated |
| Shared cache holds user-private responses | Never mix data/principals; enforce cache policy |
| Proxy/gateway returns HTML 407 | Client reads Content-Type, never parses as Problem Details |
| Bodyless 401 on HEAD or 407 on CONNECT | Client does not force JSON body parsing |
| GET request loops on proxy challenges | Enforce retry budget, connection cleanup, and deadline |
| POST loses response after CONNECT succeeded | Never duplicate side effects blindly |
| Proxy authentication headers in debug logs | Mandatory secret redaction |
| HTTP/2 CONNECT | `:status: 407` and pseudo-headers parsed accurately |
| Unsupported HTTP/3 proxy mode | Report protocol/config mismatch; never assume JWT expiry |

### 18.1. Testing 407 followed by 401 on the same logical GET

Hypothetical test harness:

```text
Attempt 1: CONNECT -> 407
Attempt 2: CONNECT with proxy credential -> 200
TLS origin -> success
GET /orders/812 with expired Bearer -> 401
Origin token renewal -> valid access token
GET /orders/812 with new Bearer -> 200

Assertions:
  proxy auth secret never appears at origin
  origin Bearer token never appears in CONNECT headers
  no infinite 407 or 401 loop
  every retry respects deadline
  response body belongs to correct principal
```

**Never treat** two challenge attempts and two GET attempts as a single HTTP request. Retry budgets must specify which layer/attempt counts and who owns limits.

### 18.2. Testing proxy credential scope

```text
Proxy A = proxy-a.example.test:3128
Proxy B = proxy-b.example.test:3128
Authenticator configured only for Proxy A

Expected:
  challenge from Proxy A -> may supply credential A
  challenge from Proxy B -> must not supply credential A
  origin 401 -> must not supply credential A
```

In Java callbacks, check `RequestorType.PROXY`, hostname, port, and scheme. In multi-tenant/multi-user systems, isolate credential storage per principal and policy.

### 18.3. Testing content and body cleanup

If a proxy returns HTML 407 or an origin returns JSON 401, the client must:

1. Read status first.
2. Check Content-Type before parsing bodies.
3. Never log entire responses containing secrets.
4. Drain, close, or cancel response streams across all error branches.
5. Avoid exhausting the connection pool after repeated 407s.

Specifically, Java `BodyHandlers.ofInputStream()` requires explicit stream lifecycle handling; never drop references expecting immediate cleanup.

### 18.4. Testing HTTP versions and connection phases

Test all of:

- HTTP/1.1 CONNECT 407 before origin TLS.
- HTTP/2 `:method: CONNECT` / `:authority` / `:status: 407` where client/proxy support it.
- HTTP/1.1 proxy connection carrying HTTP/2 inside origin TLS.
- HTTP/3 mode if supported by network/library.
- TLS certificate errors to proxy vs. origin—classified separately.

Never turn all exceptions into `Proxy Authentication Required`; status 407 is strictly an **actually received HTTP response code** or one established by the library from the proxy exchange.

## 19. Scenario exercises: identifying the right authenticating party

### A — CONNECT receives 407

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="office"
Content-Length: 0

```

**Question:** Is Orders API reporting an expired access token? Which request header belongs to the proxy?

### B — CONNECT succeeds, origin receives bad Bearer

```text
Proxy CONNECT -> 200 Connection Established
TLS to origin -> success
GET /v1/orders/812 -> 401
WWW-Authenticate: Bearer error="invalid_token"
```

**Question:** Should the proxy password be re-entered? Which party is requesting credentials?

### C — Two different credentials may be needed

```text
Corporate proxy requests Basic.
Orders API requires OAuth Bearer access token.
```

**Question:** Can two credentials coexist in one journey? Can they be swapped?

### D — Valid proxy account, blocked destination

```http
CONNECT blocked.example.test:25 HTTP/1.1
Host: blocked.example.test:25
Proxy-Authorization: Basic <VALID_CREDENTIAL>

HTTP/1.1 403 Forbidden
Content-Length: 0

```

**Question:** Does this 403 necessarily mean missing `orders:write` at the API or a proxy policy?

### E — Reverse proxy validates session

```text
Browser -> Reverse Proxy -> Orders Service.
Reverse Proxy validates session and returns:
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders"
```

**Question:** Must the status be changed to 407 because the component is a reverse proxy?

### F — Plaintext HTTP proxy, Basic, and HTTPS origin

```text
Client -> http://proxy.example.test:3128
CONNECT api.example.test:443
Proxy-Authorization: Basic <BASE64_CREDENTIAL>
Then client uses TLS to origin.
```

**Question:** Does TLS to the origin encrypt the Basic proxy credentials sent prior to CONNECT?

### G — HTTPS proxy and HTTPS origin

```text
Client == TLS A ==> HTTPS Proxy
Client == TLS B through tunnel ==> HTTPS Origin
```

**Question:** Which hops do the two TLS sessions protect?

### H — Proxy returns 407, origin has no log

```text
Client receives 407.
Proxy log: CONNECT api.example.test:443 407.
Origin log: no request.
```

**Question:** Can you conclude `OrdersController` checked the JWT and returned 407?

### I — Proxy returns 407 missing challenge

```http
HTTP/1.1 407 Proxy Authentication Required
Content-Length: 0

```

**Question:** Which crucial header is missing per HTTP semantics?

### J — Proxy supports multiple schemes

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Negotiate
Proxy-Authenticate: Basic realm="fallback"
Content-Length: 0

```

**Question:** Can the client arbitrarily pick Basic even when the proxy hop is unprotected and policy requires Negotiate?

### K — Proxy header mistakenly sent to origin

```http
GET /v1/orders/812 HTTP/1.1
Host: api.example.test
Authorization: Basic <PROXY_USER_PASSWORD>

```

**Question:** What is dangerous about this request?

### L — Origin access token sent inside CONNECT

```http
CONNECT api.example.test:443 HTTP/1.1
Host: api.example.test:443
Proxy-Authorization: Bearer <ORDERS_ACCESS_TOKEN>

```

**Question:** Why is the proxy not authorized to accept this token by default?

### M — Using a refresh token to fix 407

```text
Proxy returns 407 Basic.
Client calls OAuth /token to get a new refresh/access token.
Proxy keeps returning 407.
```

**Question:** How did the client confuse the two authentication systems?

### N — Origin permits GET yet denies PATCH

```text
Proxy auth succeeded.
GET /orders/812 with valid Bearer -> 200.
PATCH /orders/812 with same token -> 403 insufficient_scope.
```

**Question:** Does the proxy account need changing?

### O — cURL has two username flags

```text
curl --user <USER> ...
curl --proxy-user <PROXY_USER> ...
```

**Question:** Do these two flags target the same credential recipient?

### P — Java Authenticator returns password for every challenge

```java
@Override
protected PasswordAuthentication getPasswordAuthentication() {
    return new PasswordAuthentication(
        "proxy-user", "secret".toCharArray());
}
```

**Question:** Why is this callback dangerous if it does not check `RequestorType`, host/port, and scheme?

### Q — Browser script tries to set `Proxy-Authorization`

```javascript
fetch("https://api.example.test/orders", {
  headers: { "Proxy-Authorization": "Basic <CREDENTIAL>" }
});
```

**Question:** Is this the standard browser JavaScript way to log into a forward proxy?

### R — CORS preflight blocked at proxy

```text
Browser wants cross-origin GET with Authorization.
Proxy returns 407 before CONNECT tunnel opens.
Frontend sees only TypeError: Failed to fetch.
```

**Question:** Can you conclude the origin rejected CORS for missing `Allow-Origin`?

### S — Hotel Wi-Fi returns 511

```http
HTTP/1.1 511 Network Authentication Required
Content-Length: 0

```

**Question:** Is this `407 Proxy Authentication Required`? Should corporate proxy credentials be sent?

### T — POST loses response after tunnel opens

```text
CONNECT -> 200.
TLS origin -> success.
POST /payments was sent.
Client times out before receiving response.
```

**Question:** Can POST be retried automatically because “proxy 200 succeeded”?

### U — Redirect to another origin

```http
HTTP/1.1 302 Found
Location: https://other.example.test/collect
Content-Length: 0

```

**Question:** Should both origin Bearer token and proxy password automatically be sent to the new Location?

### V — Proxy A and B on two different networks

```text
Client holds Basic credential for proxy-a.example.test.
PAC switches route to proxy-b.example.test.
Proxy B returns 407.
```

**Question:** Can the client forward Proxy A's password verbatim to Proxy B?

### W — Request-targets across three cases

```http
GET /orders/812 HTTP/1.1
GET http://public.example.test/docs HTTP/1.1
CONNECT api.example.test:443 HTTP/1.1
```

**Question:** Which of those request-targets are origin-form, absolute-form, or authority-form?

### X — HTTP/2 CONNECT with colons

```text
:method: CONNECT
:authority: api.example.test:443
proxy-authorization: Basic <PROXY_SECRET>

:status: 407
proxy-authenticate: Negotiate
```

**Question:** Is an HTTP/1.1 status line `HTTP/1.1 407 ...` needed in HTTP/2?

### Y — Shared cache stores a 407 response

```text
Proxy/cache is configured to cache 407 by URL.
Alice supplied new proxy credentials yet keeps getting stale 407.
```

**Question:** Will refreshing the origin Bearer token fix the proxy cache bug? What needs checking?

### Z — Origin TLS fails after CONNECT 200

```text
CONNECT succeeds -> 200.
Origin TLS handshake -> certificate name mismatch.
No HTTP GET response from origin.
```

**Question:** Is this 407 or 401? Should certificate verification be skipped?

### AA — 407 with HTML instead of JSON

```http
HTTP/1.1 407 Proxy Authentication Required
Proxy-Authenticate: Basic realm="corp"
Content-Type: text/html

<html><body>Proxy login</body></html>
```

**Question:** Should a client that sent `Accept: application/json` parse this response as Problem Details?

### AB — HEAD through proxy

```text
Client sends HEAD /orders/812.
Proxy demands authentication, returns bodyless 407.
```

**Question:** Does lacking a body mean a broken HTTP response needing infinite retries?

### AC — 407 repeated thousands of times

```text
HTTP client gets 407.
Client resends same wrong-scheme password 1000 times.
Proxy locks account and spikes load.
```

**Question:** What does a safe retry policy need?

### AD — `200 Connection Established` mistaken for API success

```http
HTTP/1.1 200 Connection Established

```

**Question:** Can this be interpreted as “order 812 JSON finished downloading”?

### Answers and explanations

1. **A:** No. 407 is the proxy demanding authentication; supply proxy-specific credentials via `Proxy-Authorization` after verifying proxy and permitted scheme. Do not conclude the origin Bearer token expired.
2. **B:** No. CONNECT already opened the tunnel; `401 + WWW-Authenticate: Bearer` is origin authentication. Check the access token/API contract, not the proxy password.
3. **C:** Yes, one journey can require both proxy credentials and origin credentials. They **cannot be swapped**; each targets a distinct subject/destination.
4. **D:** This is likely a **proxy destination/port authorization policy**. Never infer missing `orders:write` at the origin when the tunnel itself was blocked.
5. **E:** No. A reverse proxy verifying protected-resource authentication on the origin's behalf normally emits **`401`/`403` per app contract**. 407 is for authenticating to an HTTP proxy used by the client.
6. **F:** No. Basic traversed the client–HTTP-proxy hop **before origin TLS started**. Origin HTTPS does not protect a plaintext proxy hop.
7. **G:** TLS A protects client–proxy; TLS B protects client–origin through the tunnel (barring interception/other trust models). Both certificates/trust chains must be verified.
8. **H:** No. 407 on CONNECT occurs before GET; empty origin logs are expected. Inspect proxy account/challenge/routing.
9. **I:** Missing **`Proxy-Authenticate` challenge**; under HTTP semantics, a proxy emitting 407 must supply an applicable challenge.
10. **J:** Never silently downgrade. Pick schemes matching security policy and protected environments; Negotiate may require Kerberos/SSO. Basic on a plaintext proxy hop risks password exposure.
11. **K:** Proxy credentials were placed in **origin `Authorization`**, risking password exposure while failing to authenticate properly with Orders API.
12. **L:** Orders access tokens target the origin API's audience/purpose, not proxy credentials by default. Only schemes defined by the proxy with validly issued credentials work at the proxy.
13. **M:** Refreshing origin OAuth tokens **cannot satisfy** a proxy Basic challenge. Provide proxy credentials matching the proxy's scheme/host/trust.
14. **N:** No. `403 insufficient_scope` states the origin principal/token lacks PATCH permission; proxy auth already succeeded. Follow the origin's permission-granting flow per policy.
15. **O:** No. In cURL, `--user`/`-u` handles **server/origin authentication** per configured scheme; `--proxy-user`/`-U` handles **proxy authentication**.
16. **P:** The callback could leak proxy passwords to **the origin or other hosts** on 401/407. Restrict by `RequestorType.PROXY`, host/port/scheme, and security policy.
17. **Q:** No. Browsers forbid scripts from arbitrarily setting `Proxy-Authorization`; the network/browser proxy stack handles auth per allowed config.
18. **R:** No. Proxy 407 before tunnel open means the origin request may never have left. Check proxy config and network path first, then check origin CORS if errors persist.
19. **S:** No. `511` is **Network Authentication Required** for access networks/captive portals, not HTTP proxy 407. Never send corporate proxy credentials to untrusted networks.
20. **T:** No. After CONNECT/TLS succeed, POST may have been processed by the origin even though the client saw no response. Use idempotency keys or status lookups per contract.
21. **U:** No. Verify new origin, token audience, proxy routing/credential scope, scheme, and redirect semantics. Never forward credentials blindly.
22. **V:** No. Proxy A's credentials do not automatically apply to Proxy B. Verify the new proxy and permitted policy.
23. **W:** Respectively **origin-form** (`/orders/812`), **absolute-form** (full URI for HTTP proxy), and **authority-form** (`CONNECT host:port`).
24. **X:** No. HTTP/2 represents status via **`:status: 407`**, with no HTTP/1.1 status line or reason phrase.
25. **Y:** Refreshing origin tokens will not fix a broken proxy cache. Check `407` caching, cache key, `Cache-Control`, proxy auth state, TTL/invalidation, and logs.
26. **Z:** Neither 407 nor 401 is confirmed. CONNECT opened yet origin TLS failed. **Never disable certificate verification**; fix hostname/trust/certificate configuration.
27. **AA:** No. Actual Content-Type is `text/html`; handle according to received type or status/challenge. `Accept: application/json` does not force proxies to return Problem Details.
28. **AB:** No. HEAD carries no response content under HTTP semantics; 407 may have an empty body. Read status/`Proxy-Authenticate` and stop retrying per policy.
29. **AC:** Cap challenge rounds, enforce overall deadlines, apply fitting backoff, use user prompts/credential providers, and stop on invalid scheme/password rather than brute-forcing or looping infinitely.
30. **AD:** No. `200 Connection Established` **confirms only the CONNECT tunnel**, prior to origin TLS and resource GET/response bodies.

## 20. Checklist for implementing and diagnosing proxy authentication

### Identifying the right HTTP layer

1. **Determine whether a real forward proxy is present:** never infer solely from the name of a reverse proxy/gateway.
2. **Identify actual target URI, method, proxy host/port, and route:** proxy selectors, PAC, and `NO_PROXY` all affect routing.
3. **Separate 407 from 401:** proxy authentication uses `Proxy-Authenticate`; origin uses `WWW-Authenticate`.
4. **Never swap credential headers:** proxy uses `Proxy-Authorization`; origin uses `Authorization`.
5. **Understand 407 can occur before origin receives requests:** inspect the CONNECT/tunnel phase.
6. **Do not mistake CONNECT 200 for API GET 200:** separate TLS and business request follow.
7. **Classify 403 by layer:** proxy destination policies differ from origin object permissions.
8. **Separate 407 and 511:** corporate HTTP proxy auth differs from captive portal/network authentication.
9. **Never map 502/503/504/TLS failures to 407:** status and connection phase govern classification.
10. **Check request-target form:** origin-form, absolute-form, and CONNECT authority-form.

### Scoping credentials properly

11. **Bind proxy credentials to trusted proxies:** host, port, scheme/realm, and account scope.
12. **Never send proxy secrets to origins:** `Authorization: Basic <PROXY_SECRET>` is a security flaw.
13. **Never send origin bearer tokens to proxies:** access tokens have their own audience/purpose.
14. **Never send refresh tokens to proxies:** use only at the authorization server/token endpoint per flow.
15. **Basic is Base64, not encryption:** protect the client–proxy hop.
16. **Evaluate HTTPS proxies when encrypting the proxy hop is needed:** origin TLS does not protect Basic over HTTP proxies.
17. **Verify certificates for both proxy and origin:** never use trust-all or insecure flags.
18. **Use policy-approved schemes:** Basic/Digest/Negotiate/SSO are not freely interchangeable.
19. **Never downgrade from Negotiate to unprotected Basic:** authentication policy is a security constraint.
20. **Proxy chains need explicit delegation:** never forward credentials across all proxies/origins by default.
21. **Redact secrets in logs:** `Proxy-Authorization`, `Authorization`, `Cookie`, tickets, tokens, passwords.
22. **Never put credentials in URLs or source control:** queries and process diagnostics leak secrets.
23. **Gateways must strip/overwrite self-declared identity headers:** never trust unverified client headers.

### Clients, connections, and browser behavior

24. **In Java, separate `RequestorType.PROXY` and `SERVER`:** supply proxy passwords only to the exact proxy.
25. **Understand JDK Basic-on-CONNECT restrictions:** never disable security defaults blindly.
26. **Use `ProxySelector`/`Authenticator` or proper HTTP client facilities:** never inject `Proxy-Authorization` onto origin requests.
27. **Browser scripts do not manage proxy auth via custom headers:** proxy login belongs to network/browser config.
28. **CORS does not replace proxy authentication:** preflight can be blocked before reaching the origin.
29. **Read actual received Content-Type:** proxy HTML 407 is not origin Problem Details JSON.
30. **Never force body parsing on HEAD/204/304:** obey HTTP content semantics.
31. **Inspect HTTP/2/3 status pseudo-headers:** do not expect HTTP/1.1 reason phrases.
32. **Know proxies and origins can use different HTTP versions:** HTTP/1.1 CONNECT with HTTP/2 origin over TLS.
33. **Release response bodies/streams:** repeated 407 errors must not exhaust connection pools.

### Caching, redirects, retries, and operations

34. **Prevent mis-caching 407 responses or private data:** design `Cache-Control`, isolation keys, and expiry properly.
35. **ETag/304 never replaces authentication or authorization:** caches never bypass proxy/origin policies.
36. **Never auto-forward credentials across `Location`:** check host, scheme, port, audience, and proxy routing.
37. **Cap 407 rounds:** never resend bad credentials thousands of times.
38. **On origin 401, handle origin tokens separately:** do not repeat proxy passwords.
39. **On origin 403, check permissions:** never retry same credentials to bypass rights.
40. **On timeout/504 after POST, consider idempotency:** never assume the server skipped processing.
41. **Enforce overall deadlines and retry budgets:** avoid amplifying load across client/proxy/gateway.
42. **Propagate per-layer request IDs/traces:** proxy CONNECT, origin request, and downstream.
43. **Test distinct failure paths:** proxy 407, origin 401, WAF 403, rate-limit 429, and transport failures.
44. **Never disable security checks to “clear 407”:** resolve proxy policy and authentication config properly.

### 20.1. Quick reference rules

```text
HTTP 407 + Proxy-Authenticate:
    Proxy wants client to authenticate for proxy access
    -> Proxy-Authorization matching scheme/trust, bounded retries

HTTP 401 + WWW-Authenticate:
    Protected resource/origin wants valid credential
    -> Authorization or fitting auth per API contract

CONNECT 200:
    Proxy accepted tunnel
    -> continue TLS to origin, then send separate HTTP request

HTTP 403:
    Component denied request per policy
    -> identify proxy/WAF/origin before modifying permissions

TLS/DNS/timeout before HTTP response:
    May have no HTTP status at all
    -> never categorize as 407 or 401
```

**Conclusion:** **`407 Proxy Authentication Required`** is an **HTTP proxy** challenge handled via **`Proxy-Authenticate`/`Proxy-Authorization`**. **`401 Unauthorized`** is an **origin/protected resource** challenge handled via **`WWW-Authenticate`/`Authorization`**. When HTTPS traverses a forward proxy, clients typically clear **CONNECT and proxy authentication** first before establishing TLS and sending Bearer tokens to Orders API. The two layers have **separate credentials, trust boundaries, logs, and failure modes**. Understanding request-targets, statuses, headers, caching, redirects, TLS, and HTTP/1.1–3 cleanly separates 407 from origin 401/403, prevents leaking secrets or mis-retrying, and pinpoints exactly which party needs configuring for secure request–response flows.
