# Routing by Hostname, Path, and Header in Reverse Proxies and Load Balancing

Suppose an enterprise has a single public IP address yet must serve multiple applications: `app.example.test`, `api.example.test`, and different API versions. A reverse proxy decides **which backend** receives an HTTP request based on **hostname**, **URL path**, or **HTTP headers**. However, if rules are overly broad, skip path normalization, or trust client-supplied headers, requests can leak into administrative APIs, cross into another tenant, or hit insufficiently protected canary deployments.

**Routing by hostname, path, and header** classifies requests at the application layer (L7) and forwards them to the right upstream/backend under tested rules. This topic belongs to the **Proxies, Reverse Proxies, and Load Balancing** chapter of **SECURITY_NETWORK_SECURITY**; routing choices intersect tightly with network segmentation, firewalls, TLS/PKI, DNS, WAFs, IAM/NAC, VPNs, IDS/IPS, cloud ingress, and security monitoring.

**Core principle:** **routing decides where a request goes; authentication and authorization decide whether it is allowed to succeed.** Hostnames, paths, and ordinary headers **never prove identity or access privileges**. Reverse proxies must protect trust boundaries both before and after the routing decision.

## 1. Learning Objectives

After this lesson, you should be able to:

1. Distinguish **forward proxies, reverse proxies, L4 load balancers, and L7 routers**, pinpointing where hostname/path/headers are readable.
2. Explain the differences between **DNS names, TLS SNI, HTTP/1.1 `Host`, and HTTP/2/3 `:authority`**.
3. Design rules using **exact host, exact/prefix path, and header matching**, defining unambiguous precedence and safe fallbacks.
4. Explain risks from **path normalization/rewriting**, trailing slashes, encoded paths, and forged headers.
5. Use NGINX, Gateway API, and vendor-neutral policy examples to trace routing flows.
6. Separate **backend selection, load balancing, health checks, and authorization**, never misusing routing as access control.
7. Establish positive/negative tests, logging, and change/rollback procedures for multi-tenancy, API versioning, and canary rollouts.

## 2. Where Does a Reverse Proxy Sit in Architecture?

A typical flow:

~~~mermaid
flowchart LR
    U["Browser / API client"] -->|"DNS + TLS + HTTP"| E["Edge CDN / WAF / reverse proxy"]
    E -->|"Host: app.example.test, path: /"| WEB["Web upstream pool"]
    E -->|"Host: api.example.test, path: /v1/"| API["API v1 upstream pool"]
    E -->|"Authorized internal route"| ADMIN["Dedicated admin ingress"]
    WEB --> DATA[("Services / data")]
    API --> DATA
    ADMIN --> DATA
~~~

This diagram shows **logical routing choices**: in production, the edge may forward to an admin ingress only across approved network paths and policies. Never expose a public `/admin/` route and treat path rules as access control.

### 2.1. Forward Proxy vs. Reverse Proxy

| Type | Primary user | Typical routing decisions | Key security focus |
|---|---|---|---|
| **Forward proxy** | Client explicitly uses proxy to reach external targets | Egress, destination, HTTP CONNECT, DNS, organizational policy | Preventing open proxies, egress control, client auth |
| **Reverse proxy** | Client connects to service domain, usually unaware of backends | Virtual host, path, headers, upstream, WAF, TLS termination | Trust boundaries across client → edge → origin |
| **L4 load balancer** | Balances TCP/UDP connections or packet flows | IP, port, protocol, connection state | Typically blind to HTTP paths/headers |
| **L7 load balancer / ingress** | Processes HTTP, gRPC, or supported app protocols | Host, method, path, headers, cookies, weighted backends | Canonicalization, TLS, header trust, auth policies |

A single product can play **multiple roles**. NGINX, Envoy, HAProxy, cloud ALBs, and API gateways vary by version and mode. Calling something a "load balancer" never guarantees HTTP inspection; verify the **actual protocol layer and packet path**.

### 2.2. Routing Is Not Load Balancing

- **Routing / traffic classification:** chooses the **backend pool** from request attributes (e.g., `api.example.test/v2/` → API v2 pool).
- **Load balancing:** selects **one instance within that pool** via round-robin, least-connections, consistent hashing, or weights.
- **Health checks:** determine whether an instance qualifies to receive traffic, spanning liveness, readiness, and active/passive probes.
- **Authorization:** verifies user, service identity, tenant, object, and permitted action at the right gateway/app boundary—**never inferred from pool names**.

For example: the proxy picks `api-v2` from path `/v2/`, then picks instance `api-v2-b` by load. The application must still return `403` if the caller lacks permissions. A healthy backend never proves an endpoint enforces authorization properly.

## 3. Foundations: Where Does Hostname Actually Come From?

A request to `https://api.example.test/v1/orders` involves **multiple name fields**:

1. **DNS:** client resolves `api.example.test` to the edge's IP; DNS carries no HTTP path.
2. **TLS SNI:** client may send its target name during handshake so the server selects the right certificate/TLS context. Normal SNI does not prove authorization and may be affected by ECH or deployment mode.
3. **HTTP/1.1 `Host`:** HTTP header naming the target authority/host. Clients can craft or alter it.
4. **HTTP/2 and HTTP/3 `:authority`:** pseudo-header representing request authority; never assume `Host` always appears identically to HTTP/1.1.
5. **Absolute-form URI:** in certain HTTP proxy contexts, the request target itself contains an authority; follow HTTP semantics strictly and never pick arbitrarily when sources conflict.

### 3.1. DNS, SNI, and Host Are Not a Single Value

~~~text
Requested URL:    https://api.example.test/v1/orders
DNS:              api.example.test -> 203.0.113.40
TCP/TLS endpoint: 203.0.113.40:443
TLS SNI:          api.example.test       (if sent per mode)
HTTP Host:        api.example.test       (typical HTTP/1.1)
HTTP path:        /v1/orders

Backend behind proxy: 10.80.20.11:8080 (internal example only)
~~~

`203.0.113.0/24` is a documentation IPv4 block; private IPs are likewise illustrative. **DNS picks the IP to connect to, SNI helps pick the TLS context, and HTTP authority/path drives L7 routing.** A TLS passthrough proxy may route by SNI where supported, yet **cannot read encrypted HTTP paths or headers** without terminating/decrypting TLS.

### 3.2. Host-Header Injection and Authority Confusion

Suppose a client connects to an enterprise IP and sends `Host: attacker.example.test`. Some apps read `Host` to build password-reset URLs, callbacks, redirects, or absolute links. Without validation:

- Emailed links may embed an attacker-controlled domain.
- Caches or tenant routers may pick the wrong namespace.
- Logs/audits misattribute requests to another virtual host.
- Backends receive raw untrusted headers and act on them in security logic.

**Defense:** enforce an allowlist of valid hostnames at the edge, reject unrecognized hosts via a safe default virtual host, validate `:authority`/`Host` per HTTP semantics, and build security-sensitive redirects/links from a **configured canonical base URL**. Never trust `Host` merely because traffic arrived over HTTPS.

### 3.3. Handling SNI Mismatches with HTTP Authority

A connection presenting SNI `app.example.test` carrying an HTTP request for `api.example.test` must be governed by protocol/product rules and security policy. In HTTP/2, connection coalescing validly reuses one connection across multiple origins under specific certificate/DNS conditions—so **not every SNI mismatch is an attack**, yet requests must never cross into unauthorized tenants outside valid coalescing policy.

When a server lacks authority to serve the target origin, **HTTP 421 Misdirected Request** can be an appropriate response. Test exact behavior across HTTP/1.1, HTTP/2, HTTP/3, SNI, certificate SANs, and your reverse proxy implementation.

## 4. Routing by Hostname: Virtual Hosting

**Host-based routing** maps accepted hostnames/authorities to distinct backends or rule sets, allowing multiple applications to share port 443 and one VIP.

| Accepted host | Intended destination | Notes |
|---|---|---|
| `app.example.test` | Web UI upstream | Verify certificates, session cookies, API paths |
| `api.example.test` | API gateway/upstream | Rate limits, version routing, AuthN/AuthZ |
| `static.example.test` | Static asset/cache origin | CORS, caching, ensure no user data leaks |
| `admin.example.test` | Admin ingress **via authorized paths only** | mTLS/ZTNA, firewalls, separate admin auth |
| Unlisted host | Controlled rejection | Never route to an overly privileged "default upstream" |

### 4.1. Exact, Wildcard, and Regular-Expression Hosts

- **Exact hostname:** `api.example.test` — safest when domains are explicitly known.
- **Wildcard:** e.g., `*.example.test` — convenient for tenant subdomains, yet requires guarding against subdomain takeovers, wildcard cert blast radius, and namespace ownership conflicts.
- **Regex host:** supported by some proxies — expressive for many tenants, yet requires guarding against ambiguity, overly permissive patterns, and regex backtracking per engine.

Never treat `tenant-a.example.test` as proof a caller belongs to Tenant A. Any caller able to send an HTTP request can pick that hostname; **application-layer tenant authorization** must still validate tokens, roles, and object ownership.

### 4.2. Host Normalization and Non-Canonical Forms

Depending on protocol and proxy, hostnames can carry **mixed case**, ports, trailing dots, IDN/punycode, or IPv6 literals. Policies must specify:

1. Which component parses and normalizes authority?
2. How are allowed hostnames stored? Are explicit ports like `:8443` permitted?
3. How are unknown, multiple, or conflicting `Host`/`:authority` values handled?
4. Is `Host` forwarded verbatim or rewritten to a canonical value by the edge?
5. What happens when SNI, certificate SAN, and HTTP authority disagree?

Never roll custom string matching that ignores HTTP authority semantics. Use tested platform parsers/routers and **fail closed** on unexpected inputs.

## 5. Routing by Path: URI as an Easily Misunderstood Boundary

On a single host `app.example.test`, routing may map:

~~~text
GET /                       -> web-frontend
GET /assets/logo.svg        -> static-assets
GET /api/v1/orders          -> api-v1
GET /api/v2/orders          -> api-v2
GET /admin/users            -> deny at public edge;
                               dedicated private admin channel
~~~

Three common match types:

| Type | Example condition | Meaning |
|---|---|---|
| **Exact path** | `/healthz` | Matches strictly the exact path per parser/product |
| **Path prefix** | `/api/v1/` | Matches paths under the prefix per router semantics |
| **Regular expression** | `^/assets/.*\.css$` | Pattern match; verify escaping, case, and normalized URL handling |

**Prefix `/api` differs from `/api/`** in many routers. Plain string prefixing can accidentally match `/apix`, whereas segment-aware routers match full path segments. **Never assume NGINX, Envoy, Gateway API, and cloud LBs share identical prefix-matching rules.**

### 5.1. URL/Path Normalization Is a Security Decision

Before matching, paths may undergo:

- **Percent-decoding** (`%2F`, `%2e`, etc.) depending on component.
- **Dot-segment resolution** (`/a/../b`).
- **Repeated slashes** (`//`) and trailing-slash normalization.
- **Unicode/encoding/case** handling in paths.
- **Query strings**, usually excluded from path matching unless custom rules read them.
- **URL rewriting** where the proxy strips or prepends prefixes before forwarding.

The major danger is **proxy and backend seeing different paths for the same request**—for example, the edge sees `/public/` while the backend decodes/normalizes to `/admin/`. Controls:

1. Document the exact **parse → normalize → match → rewrite → authorize** order at every hop.
2. Use standard parsers and reject unexpected/ambiguous path forms.
3. Never treat **proxy path blocking** as sole authorization; enforce authorization inside backends.
4. Test encoded slashes/dots, double encoding, mixed case, `//`, and trailing slashes in authorized labs.

### 5.2. Path Rewriting Can Shift Semantics

Proxies often strip a prefix before forwarding:

~~~text
Client:        GET /service-a/api/orders?id=7
Rule:          /service-a/ -> backend A; strip prefix /service-a
Backend sees:  GET /api/orders?id=7
~~~

If Backend A expects `/service-a/api/orders`, stripping breaks routes with 404s, generates wrong redirects, or misaligns auth middleware. In NGINX, **trailing-slash differences between `proxy_pass http://upstream;` and `proxy_pass http://upstream/;` inside prefix locations** alter the forwarded URI—verify against exact NGINX versions and configs rather than blindly toggling trailing slashes.

### 5.3. Blocking `/admin/` at the Proxy Is Insufficient

Even if the edge returns 403 for `/admin/`, backends might expose equivalent paths via alternate routes, alternate hostnames, or path rewrites. Safe pattern:

- Never expose admin endpoints on public ingresses unless strictly required.
- Isolate admin ingresses with dedicated auth/MFA, network ACLs, and auditing.
- Enforce **identity/role authorization on every admin API** inside the backend, regardless of path rewrites.
- Test bypass paths from public and internal networks; never cite a 404 as proof of authorization.

## 6. Header-Based Routing: Flexible Yet Untrusted by Default

**HTTP header routing** selects backends from defined header values. Common cases:

| Header / metadata | Valid uses | Risks to check |
|---|---|---|
| `Accept` | Route to response-format-specific endpoints | Content negotiation is not authorization |
| `Content-Type` | Route to specific parsers/upstreams if supported | Parser mismatches, file upload validation |
| `X-Release-Channel: canary` | Steer controlled test callers to canary backend | Clients can self-send headers unless source-authenticated |
| `X-API-Version` | Route to specific API version | Does not prove caller is authorized for that version |
| `X-Tenant-ID` | Route by tenant **after provenance verification** | Tenant crossover if client-supplied header trusted blindly |
| `X-Forwarded-For` | Pass client IP chain across proxies | Spoofable; trust strictly from allowlisted proxies |
| `Forwarded` (RFC 7239) | Standardized client/proto/host metadata | Requires compliant parser and trust boundary |
| `Authorization` | Auth tokens/credentials | Never leak routing tokens into logs; always verify claims |

**Client-sent headers are untrusted input** until verified for source, format, or signature per policy. Routing to high-privilege backends simply because a request carries `X-Internal-User: admin` lets callers forge that header directly.

### 6.1. What Should Header Routing Pair With?

A safer rule structure:

~~~text
Pre-routing conditions:
  - Host in allowlist: api.example.test
  - Path under /v1/
  - Client authenticated or on a managed channel

Rollout rule (non-privileged example):
  - If verified cohort = canary -> api-canary
  - Otherwise -> api-stable

Every request to api-canary or api-stable:
  - API still validates token, tenant, scopes, and object authorization
~~~

If a demo lets callers send `X-Release-Channel: canary`, ensure canary represents **non-privileged feature routing** with zero extra data/role access over stable. In production, derive cohorts from verified identity, a feature-flag service, or proxy-**generated/overwritten metadata** post-authentication.

### 6.2. Multi-Value, Duplicate, and Hop-by-Hop Headers

HTTP headers can repeat; merging/precedence varies by header type and HTTP version. Never rely on ad-hoc `first value wins` or `last value wins` on security-relevant headers when proxies and backends might disagree.

Pay special attention to:

- `Host`/`:authority`: handle conflicts strictly per HTTP semantics and policy.
- `Content-Length`, `Transfer-Encoding`, `Connection`: normalize/parse consistently to prevent framing desync.
- `X-Forwarded-For`, `X-Forwarded-Proto`, `X-Forwarded-Host`: enforce **trusted upstreams** and reject/strip untrusted client values.
- `Cookie` or credentials: keep out of routing logs and cache keys unless strictly designed.
- gRPC/HTTP/2: metadata and pseudo-headers carry strict semantics; test HTTP/2↔HTTP/1.1 translation.

**Request smuggling/desynchronization** occurs when two hops interpret message boundaries differently. Focus on defensive controls: patch HTTP parsers, reject ambiguous/malformed requests, align protocol translation, and test safely in authorized labs.

## 7. Rule Precedence and Default Behavior

Whenever a request could match multiple rules, verify **which rule wins and why** before deploying.

Illustrative policy flow:

~~~mermaid
flowchart TD
    Q["HTTP request reaches proxy"] --> T["TLS handshake & ingress source validation"]
    T --> H{"Valid hostname/authority?"}
    H -->|"No"| REJ["421/4xx and audit per policy"]
    H -->|"Yes"| N["Parse, normalize path and headers"]
    N --> A{"Admin/restricted endpoint?"}
    A -->|"Yes"| P["Route to dedicated security control or deny"]
    A -->|"No"| E{"Exact/prefix path match?"}
    E -->|"No"| DEF["Safe default route or 404"]
    E -->|"Yes"| M{"Valid header/cohort rule?"}
    M -->|"Yes"| CAN["Canary backend"]
    M -->|"No"| ST["Stable backend"]
    CAN --> AUTH["Backend AuthN/AuthZ + logging"]
    ST --> AUTH
~~~

This flowchart depicts **logical design intent**, not the exact `location` matching algorithm of every proxy. To maintain predictable routing:

1. **Pin host allowlists** or policy attachments per namespace/site.
2. **Place specific routes before broad ones** per product rules—never rely on YAML order if the spec uses different precedence.
3. Enforce a **safe unmatched fallback**; never route unknown traffic to privileged internal backends.
4. Define explicit rejection behavior for **malformed paths/headers** instead of passing them along to see what another parser does.
5. Test overlapping rules across every supported protocol/transport.

### 7.1. NGINX `location` Precedence (Key Idea)

Inside an NGINX `server` block, location matching follows specific rules: exact matches `=`, prefix matches, `^~` prefix overrides, then regex locations in declaration order as documented by NGINX. Regex and nested locations introduce subtleties—never assume **regex always beats all prefixes** or **earlier lines always win**.

Consult product documentation and test real routes. A broad `/api/` rule can swallow `/api/admin/` if modifiers and precedence aren't verified.

## 8. NGINX Example: Hostname and Path Routing

This example defines **two approved hostnames** on lab port `8443` with assumed lab TLS certs and private backends. **Never deploy to production** without adding authentication, WAF, rate limits, log privacy, health checks, timeouts, TLS-to-origin, HA, and network policies.

~~~nginx
# Illustrative NGINX config: lab certs and upstreams must exist.
upstream web_pool {
    server 10.80.10.11:8080;
    server 10.80.10.12:8080;
}

upstream api_v1_pool {
    server 10.80.20.11:8080;
    server 10.80.20.12:8080;
}

upstream api_v2_pool {
    server 10.80.21.11:8080;
    server 10.80.21.12:8080;
}

# Catch-all: never route unknown hosts to privileged upstreams.
server {
    listen 8443 ssl default_server;
    server_name _;
    ssl_certificate     /etc/nginx/tls/lab-default.crt;
    ssl_certificate_key /etc/nginx/tls/lab-default.key;
    return 421;
}

server {
    listen 8443 ssl;
    server_name app.example.test;
    ssl_certificate     /etc/nginx/tls/lab-app.crt;
    ssl_certificate_key /etc/nginx/tls/lab-app.key;

    location = /healthz {
        return 200 "ok\n";
    }

    # Public ingress must never expose admin paths.
    location = /admin {
        return 403;
    }
    location ^~ /admin/ {
        return 403;
    }

    # Prevent slashless API paths from falling through to web_pool unintentionally.
    location = /api/v1 {
        return 404;
    }
    location = /api/v2 {
        return 404;
    }

    location ^~ /api/v1/ {
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_v1_pool;
    }

    location ^~ /api/v2/ {
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_v2_pool;
    }

    location / {
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://web_pool;
    }
}

server {
    listen 8443 ssl;
    server_name api.example.test;
    ssl_certificate     /etc/nginx/tls/lab-api.crt;
    ssl_certificate_key /etc/nginx/tls/lab-api.key;

    location ^~ /v1/ {
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_v1_pool;
    }

    location ^~ /v2/ {
        proxy_set_header Host api.example.test;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Request-ID $request_id;
        proxy_pass http://api_v2_pool;
    }

    location / {
        return 404;
    }
}
~~~

### 8.1. Tracing Sample Requests

| Lab request | Expected rule | Backend / outcome |
|---|---|---|
| `Host: app.example.test`, `GET /` | `location /` in app | `web_pool` |
| `Host: app.example.test`, `GET /api/v1/orders` | prefix `/api/v1/` | `api_v1_pool` |
| `Host: app.example.test`, `GET /api/v2/orders` | prefix `/api/v2/` | `api_v2_pool` |
| `Host: api.example.test`, `GET /v1/orders` | prefix `/v1/` | `api_v1_pool` |
| `Host: app.example.test`, `GET /admin/users` | prefix `/admin/` | `403` at proxy |
| `Host: unknown.example.test` | default virtual server (if HTTP reached) | `421` (may fail TLS verification earlier) |
| `Host: api.example.test`, `GET /unknown` | `location /` in api | `404` |

**HTTPS note:** before HTTP `421` can occur, TLS clients hitting the default certificate may **abort during TLS handshake** due to hostname mismatch. Never treat `421` alone as sole proof unknown SNI/Hosts are handled safely.

### 8.2. Intentional Limitations of This Example

- `proxy_pass http://...` uses plaintext HTTP to backends **purely for lab brevity**. Production must assess upstream TLS/mTLS or network/identity segmentation—never assume "private backend" automatically means safe.
- `X-Forwarded-For $remote_addr` **overwrites untrusted caller input** when NGINX is the outer edge; behind a CDN/trusted proxy, `$remote_addr` is the CDN's IP, requiring `real_ip` with an **explicit proxy IP allowlist** rather than trusting arbitrary XFF.
- Forwarded `Host` is pinned to the **approved canonical virtual host**, never raw client Host values.
- Omitted here: WebSocket/gRPC upgrades, cookies, timeouts, retries, rate limits, TLS cipher/curve hardening, cert rotation, and restricted health endpoints.
- Prefix blocking `/admin/` at HTTP **does not replace backend AuthZ** or a private admin ingress.
- `return 200 "ok\n"` is a toy liveness stub, not proof of healthy database/dependencies.

### 8.3. Valid Syntax Is Not Enough

In real systems, run `nginx -t` on **reviewed configs with valid certs/paths**, then verify live routing from clients against backend logs. Treat ingress routing edits as **security-sensitive changes**, since one `location` tweak can cross tenant boundaries or expose admin paths.

## 9. Header Routing Example with Kubernetes Gateway API

Gateway API's `HTTPRoute` expresses matches across hostnames, paths, headers, and backends. This snippet shows **header-based canary routing where canary holds no extra privilege over stable**. It is not a full production manifest: Gateway, listeners, Services, namespaces, `ReferenceGrant` (if needed), authorization policies, and a conforming controller must exist.

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: api-release-routing
  namespace: app
spec:
  parentRefs:
    - name: public-gateway
      namespace: networking
  hostnames:
    - api.example.test
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /v1
          headers:
            - name: X-Release-Channel
              value: canary
      backendRefs:
        - name: api-canary
          port: 8080
    - matches:
        - path:
            type: PathPrefix
            value: /v1
      backendRefs:
        - name: api-stable
          port: 8080
~~~

**How to read it:** `api.example.test` with prefix `/v1` and header `X-Release-Channel=canary` routes to `api-canary` when accepted; other `/v1` requests route to `api-stable`. **Never assume YAML ordering alone dictates precedence**: Gateway API specifies explicit match-precedence and conflict-resolution rules depending on spec version and controller. Always inspect **`HTTPRoute` status** and run live tests.

### 9.1. Caller Headers Are Not Authorization

Any external caller can send **`X-Release-Channel: canary`**. Use header-selected canary routing only if:

- Canary holds **equal or fewer privileges** than stable, with full per-request token and permission checks.
- It exposes zero admin APIs, sensitive test data, or other tenants.
- The header never implies employee or internal status.
- When restricting canary to internal testers, derive cohort from **verified identity** and have the gateway inject an internal header after stripping caller-supplied copies.

### 9.2. Gateway API: Cross-Namespace Constraints

`HTTPRoute` attachment depends on **listener `allowedRoutes`**, namespace policies, and backend reference rules. Cross-namespace `backendRefs` require explicit authorization, typically a **`ReferenceGrant`** in the target namespace. Never let one tenant create routes pointing to another tenant's Service or hijack shared hostnames.

Never treat YAML accepted by the Kubernetes API server as proof traffic routes properly: check **`Accepted`/`ResolvedRefs`** on `HTTPRoute`, **`Programmed`** and listener conditions on `Gateway`, controller conflict statuses, and end-to-end ingress behavior.

## 10. Proxy Chains and `X-Forwarded-*` Boundaries

A multi-hop path may look like:

~~~mermaid
flowchart LR
    C["Untrusted client"] --> W["CDN / WAF"]
    W --> N["Internal reverse proxy"]
    N --> A["Application"]
    W -.->|"Creates or normalizes forwarding metadata"| N
    N -.->|"Trusts WAF only when source/channel is verified"| A
~~~

Common headers:

| Header | Purpose | Common mistake |
|---|---|---|
| `X-Forwarded-For` | Hop/proxy IP chain for request source | Trusting client-injected prefix; misidentifying user IP |
| `X-Real-IP` | Single proxy-supplied client IP | Trusting from any source instead of trusted proxy |
| `X-Forwarded-Proto` | Client-facing scheme at outer hop | Trusting forged `https` to spoof secure cookies/redirects |
| `X-Forwarded-Host` | Original or proxy-forwarded host | Host injection, poisoned links/password resets |
| `Forwarded` | Standardized `for`, `proto`, `host` header | Mis-parsing quotes, chains, IPv6, or trust rules |
| `X-Request-ID` / trace context | Multi-hop log correlation | Duplicate client IDs, invalid chars, or leaked sensitive data |

**Sound trust model:** the edge validates incoming headers, strips/overwrites sensitive fields, and emits fresh metadata; downstream hops trust metadata only over **authenticated upstream networks/mTLS identities** per policy.

### 10.1. Never Use `X-Forwarded-For` Directly as an ACL

Suppose a backend grants admin access whenever `X-Forwarded-For` begins with `10.80.0.8`. If an external caller sends that header through a non-overwriting proxy, the ACL is bypassed.

Instead:

- Enforce network ACLs at a hop whose **source IP is verified at the network boundary**.
- Behind a CDN, configure explicit trusted proxies and extract client IP per product chain semantics.
- For admin access, require **verified identity/tokens/mTLS**, roles, and independent auditing rather than IP alone.
- Log **actual socket peer, forwarded chain, trusted proxy identity, request ID, and decision reason** under proper retention.

### 10.2. Routing to Client-Supplied Backend URLs Is Dangerous

Never interpolate raw `Host`, `X-Backend`, or query parameters into `proxy_pass`/upstream destinations. Letting callers steer proxy target addresses opens **SSRF, internal service discovery, and metadata endpoint exposure**.

Select upstreams strictly from **static/governed allowlists**, constrain proxy egress, and guard DNS resolution/redirects if dynamic upstreams exist. With service discovery, validate owner, namespace, and service identity rather than trusting any resolvable hostname.

## 11. Load Balancing Within a Route

After routing `/v1/` → `api-v1`, the proxy selects an instance:

| Strategy | Goal | Risks / preconditions |
|---|---|---|
| **Round-robin** | Even distribution across instances | Unequal request costs, long-lived connections |
| **Least connections** | Prefer instances with fewer active connections | One connection need not equal one unit of load |
| **Weighted balancing** | Steer proportional traffic by weights | Actual ratios depend on sessions, connections, health |
| **Hash/consistent hash** | Stable mapping by key | Client-controlled keys risk hot spots; mind privacy & multi-tenancy |
| **Sticky sessions** | Pin user/session to one backend | State loss, HA/failover, cookie flags |
| **Locality/zone aware** | Prefer local or same-zone backends | Requires healthy failover when a zone drops |

**Neither routing nor load balancing secures a backend.** Pair with health/readiness checks, concurrency limits, timeouts, circuit breaking, and application AuthN/AuthZ.

### 11.1. Health Checks Must Reflect Serving Readiness

- **Liveness:** process running; does not prove readiness for business requests.
- **Readiness:** backend qualifies to accept requests right now.
- **Dependencies:** DB/cache/IdP/mesh may be degraded even while `/healthz` returns `200`.
- **Security:** never leak secrets, internal details, or unintended access through health endpoints.

An endpoint returning 200 does not guarantee p99 latency, low app errors, or tenant isolation. Measure live user behavior, not just pings.

### 11.2. Retries and Side-Effecting Requests

On backend failure, proxies may retry another instance per policy. **Never blindly retry side-effecting `POST` requests**, since the first backend may have committed while the response dropped—duplicating transactions.

Controls:

- Restrict retries by **idempotency**, request transmission state, and failure class.
- Enforce idempotency keys/deduplication in apps for critical mutations.
- Bound timeouts and retry budgets to avoid retry storms on overloaded backends.
- Track retry and duplicate-attempt rates per route and backend.

## 12. Canary, Blue-Green, and Multi-Version Routing

### 12.1. Header-Based vs. Weighted Canary

Two distinct mechanisms:

1. **Cohort-based canary:** only verified test users/devices route to the canary.
2. **Traffic-ratio canary:** a percentage of requests/connections routes randomly or by hash to test a new release.

Logical policy example:

~~~text
Host: api.example.test
Path: /v2/

First:
  - AuthN/identity/cohort verified by a trusted system
  - Route to canary only when verified cohort = test-group
  - All requests still pass API authorization

Remaining traffic:
  - Stable: illustrative weight 95
  - Canary: illustrative weight 5

No route match:
  - 404/deny per policy; never fall back to privileged APIs
~~~

Weights **95/5 do not guarantee exactly 5% of users** or 5% of requests in every window: selection depends on connections, sessions, hashing, health, and sample size. Monitor actual split ratios and cap blast radius.

### 12.2. Blue-Green and Rollback

Blue-green runs two deployments (Blue/Green) and shifts traffic intentionally. Routing is only part of the transition—check:

- Schema migrations and backward compatibility across versions.
- Sessions, tokens, cookies, and sticky state.
- Data access paths and tenant boundaries.
- Health/readiness, synthetic checks, and error budgets.
- Rollback strategy if database state already mutated.

**Never assume flipping a reverse-proxy route back rolls back the entire application** once data schemas or persistent state changed.

### 12.3. Header Routing and Cohort Stability

If canary routing reads a header a client can flip on every request, sessions bounce unpredictably between stable and canary, breaking state. Prefer:

- Deriving cohort from verified identity protected at the edge.
- Deterministic hashing on normalized user/tenant IDs, not raw caller headers.
- Scoped sticky sessions with properly secured cookies where required.
- Backward-compatible canary databases and feature flags.

## 13. Trust Boundaries: TLS, WAF, Origin, Tenant, and Cache

### 13.1. TLS Termination and Routing

~~~mermaid
flowchart LR
    C["HTTPS client"] -->|"TLS A"| EDGE["WAF / CDN: TLS termination"]
    EDGE -->|"TLS B if designed"| RP["Reverse proxy / ingress"]
    RP -->|"TLS C / mTLS if used"| UP["Backend"]
    EDGE -.->|"HTTP Host/path/headers readable post-TLS"| RP
~~~

L7 HTTP routing requires **reading decrypted requests at an authorized hop** (or receiving verified L7 metadata from a trusted terminator). Once CDN terminates TLS, HTTPS/mTLS from CDN to origin is a **new session** with its own certificates and trust boundary.

Never assume client→CDN HTTPS implies CDN→origin→mesh is encrypted too. Verify certificate validation, origin access controls, mTLS where required, and plaintext log risks.

### 13.2. Cache Keys and Tenant Separation

Reverse-proxy/CDN caches key entries by **scheme, hostname, path, query, selected headers, cookies, encodings, or `Vary`** per config. Divergent key definitions can leak data across users or tenants.

Risks:

- Cache key omits tenant/identity for user-specific responses.
- `Authorization` ignored by overly aggressive caching rules.
- Query normalization or path decoding differs between cache and backend.
- Misconfigured `Vary` or unintentional caching of cookies/headers.
- Host-header mismatch serving Domain/Tenant A content to Domain/Tenant B.

**Safe default for personal/tenant data is disabling shared caching** unless verified partitioning is proven. Set proper `Cache-Control` headers while still testing actual CDN/reverse-proxy behavior.

### 13.3. Routing Does Not Authorize Tenants

A request carrying `Host: tenant-b.example.test` or `X-Tenant-ID: tenant-b` is a **caller claim**. The backend must verify:

- Does the caller's verified identity/token belong to Tenant B?
- Does the requested resource/order ID belong to that permitted tenant?
- Who owns and administers that route/host?
- Is upstream service-to-service identity authenticated?
- Can direct backend calls bypass proxy/tenant filters?

Never infer API permissions from RADIUS/NAC, VLANs, or VPN IPs alone. Network controls restrict reachability; application authorization protects objects.

## 14. Threat Modeling Host-, Path-, and Header-Based Routing

| ID | Risk | Scenario | Control |
|---|---|---|---|
| R01 | **Host header injection** | Client-supplied Host used in password-reset links | Host allowlist, canonical URL, reject invalid authorities |
| R02 | **SNI/authority mismatch** | Request lands on unintended virtual host | Explicit origin/coalescing policy, cert checks, 421 where appropriate |
| R03 | **Wildcard tenant takeover** | Wildcard route claims unowned hostname | Domain/namespace ownership, route admission, audits |
| R04 | **Path normalization drift** | Edge and backend decode encoded paths differently | Unified canonicalization, fail closed, backend AuthZ |
| R05 | **Prefix/regex precedence flaw** | Broad rule shadows restricted route | Test overlapping rules, exact/specific rules, safe fallback |
| R06 | **Base-path rewrite error** | Proxy strips prefix; auth middleware misapplies rules | Spec path semantics, integration tests |
| R07 | **Spoofed forwarded headers** | Client forges X-Forwarded-For/Proto/Host | Trusted proxy allowlists, strip/overwrite, secure metadata |
| R08 | **Headers treated as credentials** | Self-sent `X-Internal-Role` picks admin upstream | Verified identity, mTLS/JWT/AuthZ, deny header-only privileges |
| R09 | **Client selects arbitrary backend** | Dynamic upstream from raw Host/`X-Backend` | Backend allowlist, egress ACLs, service identity |
| R10 | **Request framing desync** | Parsers disagree on Content-Length/Transfer-Encoding | Reject malformed input, patch proxies, align HTTP semantics |
| R11 | **Cross-tenant cache leak** | Cache key omits tenant/auth context | Disable unsafe shared cache, isolate keys, test across tenants |
| R12 | **Over-privileged canary** | Caller header routes to unprotected canary API | Identical auth policies on canary, controlled cohorts, gradual rollout |
| R13 | **Gateway route hijack** | Tenant binds route to another team's hostname/Service | Listener/namespace `allowedRoutes`, RBAC, `ReferenceGrant` |
| R14 | **Direct origin bypass** | Caller bypasses CDN/WAF via backend public IP | Private ingress, origin ACLs, mTLS/identity, firewalls |
| R15 | **Unencrypted internal leg** | Edge → origin plaintext HTTP over untrusted network | TLS re-encryption, peer validation, segmentation |
| R16 | **False-positive health checks** | Proxy sends traffic to broken app returning 200 | Readiness, synthetic SLOs, backend metrics |
| R17 | **Duplicate mutations on retry** | Proxy retries POST after lost response | Retry budgets, idempotency keys, app deduplication |
| R18 | **IPv6/HTTP3 policy drift** | Admin blocked on TCP/IPv4 yet open on QUIC/IPv6 | Multi-transport and dual-stack tests |
| R19 | **Logs expose tokens/headers** | Proxy logs raw Authorization/Cookie/PII | Redact, least privilege, retention, audit |
| R20 | **PoP drift** | One edge PoP serves stale route/admin policy | Versioning, canaries, multi-region/PoP tests |

### 14.1. Selecting Controls by Boundary

No single proxy rule solves R01–R20. Secure at least five distinct boundaries:

1. **Client/Internet → edge:** strict HTTP parsing, TLS identity, WAF, Host allowlists, input validation, rate limits.
2. **Edge → proxy:** trusted proxy authentication, protected channels, header/metadata normalization.
3. **Proxy → backend:** static/approved upstream lists, routing/firewalls/mTLS, health-gated selection.
4. **Backend → data:** user/tenant/object authorization protecting DBs/APIs regardless of route.
5. **Operator/CI → routing control plane:** RBAC, peer review, approved configs, versioning, rollback.

### 14.2. Never Treat Route Denial as Absolute Proof

Seeing `/admin/users` return 404/403 on one public hostname **does not prove** the admin backend is unreachable via another hostname, IPv6, origin IP, or alternate ingress. Inventory all entry points and run layered negative tests, never just one URL.

## 15. Monitoring: Proving Which Route Was Actually Selected

### 15.1. Useful Log Fields

| Category | Fields to record | Purpose |
|---|---|---|
| **Ingress** | Timestamp/timezone, protocol, TLS/SNI, normalized authority | Reconstruct exact entry point |
| **Routing** | Route ID, rule version, match type, selected backend pool | Diagnose route drift and precedence |
| **Upstream** | Instance ID, upstream latency, status, retry count | Spot load-balancing/health faults |
| **Identity** | Anonymous/verified role or privacy-safe pseudonymous ID | Never confuse caller headers with identity |
| **Network** | Trusted peer IP, chain-verified client IP | Separate NAT/proxies from callers |
| **Security** | WAF decision, auth decision, rate-limit action | Pinpoint allow/deny decisions |
| **Correlation** | Edge-generated request/trace ID, app and DB trace if present | Stitch flows end-to-end |
| **Deploy** | Config hash/version, canary cohort, change ticket | Correlate post-rollout drift/incidents |

Never log raw `Authorization`, `Cookie`, user tokens, PII-bearing bodies, or passwords. If raw requests are needed for forensics, scope access, require approval, encrypt storage, and bound retention.

### 15.2. Dashboards and Alerts

- **Request distribution by host/path/route/backend:** spot misrouted pools.
- **4xx/5xx and p50/p95/p99 latency:** separate security blocks from backend faults, including canary traffic.
- **Unmatched/malformed hosts and paths:** catch misconfigs, bots, broken clients, or newly added domains.
- **Canary error/latency rates and live traffic split:** enforce objective rollback triggers.
- **Upstream health, queues, connection reuse, retries/circuit breaks:** prevent cascading failures.
- **TLS/certificate errors by SNI/hostname:** spot PoP drift, HTTPS upgrade failures, and mTLS breaks.
- **Gateway route admission errors:** catch namespace/backend conflicts or missing permissions.
- **Unexpected client-sent forwarded headers:** validate edge sanitization before trusting analytics.

**Do not label every 404 or odd header an attack.** Legacy URLs, crawlers, release bugs, external proxies, and legitimate retries all create spikes. Correlate against change history, inventory, user-agents, and WAF/firewall/app logs before concluding malice.

## 16. Safe Lab Observation and Testing Commands

Run only against owned or authorized endpoints; never probe path bypasses or host confusion on out-of-scope systems. Examples below assume a lab reverse proxy at `127.0.0.1:8443` with valid certs for both hostnames and a lab CA bundle.

### 16.1. Testing Host + Path Routing with `curl`

~~~bash
# --resolve steers hostname to loopback while keeping hostname for TLS/SNI.
# --cacert pins the lab CA; NEVER use -k to skip validation.
curl -v \
  --cacert /path/to/lab-root-ca.pem \
  --resolve app.example.test:8443:127.0.0.1 \
  https://app.example.test:8443/api/v1/orders

# Same IP/port, different hostname -> different route.
curl -v \
  --cacert /path/to/lab-root-ca.pem \
  --resolve api.example.test:8443:127.0.0.1 \
  https://api.example.test:8443/v2/orders
~~~

`--resolve` applies solely within that `curl` command for the specified host:port; it **does not change OS DNS globally**. Requests fail without a running lab server and matching CA, which does not imply a broken config.

### 16.2. Testing Header Routing (Authorized Lab)

~~~bash
# On a lab with matching HTTPRoute or canary header routing:
curl -v \
  --cacert /path/to/lab-root-ca.pem \
  --resolve api.example.test:8443:127.0.0.1 \
  -H 'X-Release-Channel: canary' \
  https://api.example.test:8443/v1/orders
~~~

**Do not assume a request hit canary simply because you sent the header.** The earlier NGINX snippet had **no** header routing; the Gateway API YAML represented a **separate deployment**. Confirm routing via approved response markers, backend/trace logs, or rule metrics.

### 16.3. Verifying TLS Identity

~~~bash
openssl s_client \
  -connect 127.0.0.1:8443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -CAfile /path/to/lab-root-ca.pem \
  -brief
~~~

If validation fails, fix the SAN/chain/clock/CA rather than removing **`-verify_return_error`** to force a passing output. HTTP/3/QUIC requires dedicated tooling; `openssl s_client` tests **TCP/TLS**.

### 16.4. Checking NGINX Configs in Matching Environments

~~~bash
# Run only on lab hosts with NGINX and proper file/cert permissions.
# Validates syntax only; does not reload the service.
nginx -t
~~~

`nginx -t` may require elevated read permissions for certs. **Passing syntax checks never guarantees safe routing, AuthZ, or path normalization**; run end-to-end tests against live backends and policies.

### 16.5. Controlled Path Normalization Checks

In an authorized lab, send raw un-normalized paths to compare edge vs. backend parsing:

~~~bash
# Tests dot-segment policy in a lab; never run against unauthorized targets.
curl -v --path-as-is \
  --cacert /path/to/lab-root-ca.pem \
  --resolve app.example.test:8443:127.0.0.1 \
  https://app.example.test:8443/api/v1/../admin/
~~~

Expected outcomes depend on your **normalization policy**—proxies may normalize pre-match or reject outright. Backends must still enforce AuthZ on admin resources. Never use this technique against external systems without authorization.

## 17. Positive and Negative Test Matrix

| ID | Case | Expected outcome | Evidence |
|---|---|---|---|
| P01 | `app.example.test/` | Routes to web pool | Route ID, backend trace |
| P02 | `app.example.test/api/v1/orders` | Routes to API v1 | Access/backend logs |
| P03 | `app.example.test/api/v2/orders` | Routes to API v2 | Selected upstream and response |
| P04 | `api.example.test/v1/orders` | Routes to v1 on api host | Virtual host + route log |
| N01 | Unlisted Host | Never forwarded to privileged upstream | Default vhost logs / TLS result |
| N02 | Host vs. SNI/authority mismatch | Handled per policy; zero cross-tenant leaks | SNI, HTTP version, route/421 evidence |
| N03 | `/admin/` from public web | Admin features unreachable | Proxy deny + backend AuthZ |
| N04 | `/api/v1/../admin/` or encoded variants in lab | Cannot bypass policy to admin backend | Normalization, route logs, app AuthZ |
| N05 | `/api`, `/api/`, `/apix` | Matches strictly per defined semantics | Route ID for each variant |
| N06 | Duplicate/conflicting authority/forwarded metadata | Rejected/normalized safely; never grants privileges | Parser/security logs |
| P05 | Policy-permitted canary header | Routes to canary when conditions met | Gateway/route/backend logs |
| N07 | Client sends `X-Internal-Role` | Grants no privileges or admin access | Identity/authorization logs |
| N08 | Client sends forged `X-Forwarded-For` | Cannot bypass ACLs or trusted-IP rate limits | Source/trusted-proxy logs |
| P06 | Valid account hits canary API | Identical AuthN/AuthZ rules as stable | Identity, API logs |
| N09 | Tenant A user targets Tenant B via Host/header | 403/deny at app boundary | Tenant/object AuthZ |
| N10 | One backend marked unhealthy | Receives no unauthorized traffic; clean failover | Health state, selected backend |
| P07 | Multi-instance load balancing | Distribution aligns with weights/policy | Upstream/connection metrics |
| N11 | Non-idempotent POST hits retryable fault | No duplicate transactions created | App idempotency/event logs |
| P08 | HTTPS over IPv4 and IPv6 via configured edge | Identical host/route/security outcome | Dual-stack route/test logs |
| N12 | HTTP/3/QUIC vs. HTTP/2 policy parity | No unauthorized alternate routes open | Transport-specific ingress tests |
| N13 | Direct origin IP/port access | Cannot bypass WAF/identity rules | Firewall/private ingress logs |
| P09 | CDN/region failover | Routes/certs/auth stay intact across PoPs | Regional SLOs, TLS/route IDs |
| N14 | Shared cache across two tenants | Never leaks Tenant A data to Tenant B | Cache headers/keys and negative app tests |
| P10 | Route change / canary rollback | Expected routes and SLIs restore cleanly | Config version, ticket, SLOs |
| N15 | Unauthorized namespace attaches HTTPRoute | Rejected per route admission policy | Resource status / RBAC / `allowedRoutes` |

All `deny` tests require a positive control: verify the **target server is actually running** and authorized callers succeed. A timeout against a dead server **proves nothing about firewall or proxy enforcement**.

## 18. Layered Troubleshooting

| Symptom | Hypotheses to check | How to isolate |
|---|---|---|
| Domain fails to resolve | DNS, TTL, split-horizon, internal resolvers | Inspect DNS answers/authority before TLS |
| TLS handshake / cert error | SNI/SAN/chain, default server, cert rotation | TLS alerts, cert chains, SNI |
| Request lands on wrong upstream | Host/path match, precedence, headers, fallback | Route ID, config version, backend access logs |
| One path returns 404, another works | Prefix/rewrite/trailing slash, backend router | Proxy `$uri` vs. `$request_uri`, app logs |
| `/admin` blocked, `/admin/` open | Exact vs. prefix mismatch | Normalized path, rule precedence, app AuthZ |
| Canary header has no effect | Route not attached, header case/value, wrong gateway | `HTTPRoute` conditions / controller logs |
| Only one PoP behaves differently | Config drift, differing certs/keys, CDN cache | Region, route version, edge logs |
| Wrong users rate-limited | Proxy IP treated as client IP, shared NAT | Trusted chain, peer vs. user attribution |
| CDN cache leaks across users | Cache key, `Vary`, cookies, private responses | Cache rules, cross-tenant tests, app logs |
| 502/503/504 | Unavailable upstream, DNS route, timeouts, origin TLS | Proxy error / upstream health / latency |
| Fails only on HTTP/2 or HTTP/3 | Protocol translation, authority, routing config | H1/H2/H3 regression tests |
| Backend OK, user gets 403 | WAF/identity/authorization—not always routing | Enforcement point and request trace |
| Blue-green rollback fails to recover | Incompatible DB schema or session state | App version and migration logs |

**Work outside-in:** DNS → TLS identity → HTTP authority → path/header parser → route selection → upstream health → firewall/mTLS → app authorization/data. Passing request IDs across every hop lets you pinpoint the **actual decision point** instead of guessing from the final HTTP code.

## 19. Safe Routing Design and Deployment Runbook

### Step 1 — Inventory Entry Points

List DNS names, TLS termination points, SNI/SANs, IPv4/IPv6, HTTP/1.1/2/3, CDN/WAF, ingress controllers, Gateway listeners, private origins, and direct bypass paths. Assign app/tenant owners.

### Step 2 — Draft a Security-Zone Route Table

Create `host + path + header/condition → route/backend → auth policy`. Specify exact/prefix semantics, fallbacks, redirects/rewrites, and case/encoding rules. Never let wildcards route into admin or management zones.

### Step 3 — Define Metadata Trust Models

Classify **client-controlled vs. trusted-generated** for every header: raw `Host`, SNI, `:authority`, `Forwarded`/`X-Forwarded-*`, identity assertions, canary cohorts. Permit only authorized hops to emit identity headers; backends must ignore self-declared inputs.

### Step 4 — Lock Down Upstreams and Application Auth

Restrict edge-to-backend network paths, enforce TLS/mTLS cert validation, service accounts/IAM, firewalls/segmentation, app AuthN/AuthZ, and tenant isolation. Prohibit direct origin bypass unless explicitly designed.

### Step 5 — Author Controlled Configurations

Specify tight rules, safe defaults, health/timeouts, secret-free logs, cache policies, and rate limits. In Kubernetes Gateway API, verify listener permissions, namespace access, cross-namespace `ReferenceGrant`s, resource status, and route conflicts.

### Step 6 — Canary Test with Negative Cases

Test expected + unknown hosts, `:authority`/SNI mismatches, path normalization, header spoofing, direct origin access, cross-tenant AuthZ, caching, HTTP/2/3, dual-stack, and upstream faults. Correlate route IDs with endpoints and app decisions.

### Step 7 — Roll Out and Roll Back

Version configs/manifests, record owners/tickets, define error/latency thresholds, canary traffic, watch SLOs, and roll back immediately if traffic routes into the wrong security zone. Coordinate DB/app state when schema changes occurred.

### Step 8 — Maintain Continuously

Whenever adding hostnames, API paths, tenants, cloud regions, or CDN PoPs, re-audit route conflicts, certificates, DNS, controller policies, caching, H2/H3, and security controls. Delete orphaned routes to shrink the attack surface.

## 20. Case Exercise: Canary Header Crosses Tenant Boundaries

**Hypothetical scenario:** An enterprise runs one TLS edge and three upstreams: `web`, `api-stable`, `api-canary`. `app.example.test` serves `/api/`, while `api.example.test` serves mobile SDKs. Staff testers may access canary. Developers wrote:

~~~text
If X-Release-Channel = canary:
    route to api-canary
Else if path starts with /api:
    route to api-stable
Else:
    route to web
~~~

However, the rule checked headers/paths while **ignoring hostname and identity**. Meanwhile, `api-canary` enabled a `/debug/` endpoint capable of reading multi-tenant data, and the CDN cached solely by `path`, ignoring hostname.

### 20.1. Problem Analysis

1. Why isn't client-sent `X-Release-Channel` proof the caller belongs to the canary cohort?
2. Why might `path starts with /api` accidentally capture `/apix` or behave differently across proxies?
3. When omitting hostname from the cache key, what happens when two hosts share identical paths?
4. Why is exposing `/debug/` on canary an **authorization/exposure** flaw rather than purely a routing mistake?
5. How can `X-Forwarded-For`/`X-Forwarded-Host` distort auditing, redirects, or rate limits here?
6. If a CDN PoP switches to HTTP/3, can HTTP/1.1 tests alone remain sufficient?
7. Propose an improved route table, canary strategy, cache policy, and regression matrix.

### 20.2. Suggested Remediation

| Issue | Remediation |
|---|---|
| Untrusted canary header | Derive cohort from verified identity; edge **overwrites** metadata; identical AuthZ across all backends |
| Missing host allowlist | Exact hostname + route scoping; unknown hosts safely denied |
| Broad prefix | Use tested segment-aware/exact/prefix matching; normalize paths pre-policy |
| Exposed canary debug API | Never expose on public ingress; lock down at network, identity, and app layers |
| Cache key missing authority/tenant | Disable shared cache on private responses; include host/Vary properly and test cross-tenant |
| Proxy header chain | Explicit trusted proxy list, strip client input, log provenance/identity cleanly |
| Canary & protocol drift | Canary with bounded traffic, H1/H2/H3 + IPv4/IPv6, multi-region tests |
| Rollback | Config versioning + backward-compatible backends + SLO/authz verification |

**Takeaway:** routing a request to the right pool still leaves security broken if tenant/user identity goes unverified. An "internal-looking" header remains untrusted client data without authenticated provenance. And **whenever caches, CDNs, reverse proxies, and APIs parse URLs/headers differently**, trust boundaries break at unobserved hops.

## 21. Hostname, Path, and Header Routing Checklist

- [ ] Clearly distinguish forward proxies, reverse proxies, L4 LBs, and L7 LBs.
- [ ] Understand distinct roles of DNS, SNI, HTTP `Host`, and `:authority`; never conflate them.
- [ ] Enforce hostname allowlists, wildcard ownership, unknown-host denial, and SNI/authority policies.
- [ ] Maintain an explicit `host + path + header → backend` table with safe defaults and owners.
- [ ] Document exact/prefix/regex path rules, segment matching, trailing slashes, and case sensitivity.
- [ ] Test normalization edge cases: percent-encoding, dot segments, `//`, rewrites, and queries.
- [ ] Never rely solely on proxy path blocking to protect admin/tenant endpoints.
- [ ] Never route to arbitrary upstreams via raw `Host`, `X-Backend`, or client headers.
- [ ] Classify and secure `Forwarded`, `X-Forwarded-For`, `X-Forwarded-Proto`, and `X-Forwarded-Host`.
- [ ] Trust identity/role/tenant headers only after verified provenance or cryptographic signatures.
- [ ] Header-based canaries hold zero elevated privileges over stable; cohorts come from trusted sources.
- [ ] Gateway/Ingress routes enforce least-privilege namespace/listener/backend permissions.
- [ ] Identify TLS termination at every hop; verify origin ingress locks and mTLS/TLS where applicable.
- [ ] Test health/readiness, timeouts, retries, idempotency, and backend failover.
- [ ] Verify cache keys and private-data policies prevent cross-tenant leakage.
- [ ] Align behavior across H1/H2/H3, dual-stack, CDN PoPs, and service meshes.
- [ ] Maintain positive/negative tests for unknown hosts, restricted paths, header spoofing, cross-tenant access, and origin bypass.
- [ ] Logs capture route ID, backend, config version, request ID, and WAF/auth decisions without tokens/PII.
- [ ] Enforce canary rollouts, blast-radius caps, rollback criteria, and app/schema runbooks.
- [ ] Re-review rules on DNS, TLS cert, API host/version, tenant, CDN, or region changes.

**Remember:** **L7 routing answers "where does the request go?"—never "what is the caller allowed to do?"** Sound design requires **trusted authority validation, consistent path normalization, zero blind trust in caller headers, explicit rule precedence and safe fallbacks**, protected upstream paths, backend authentication/authorization, and **negative testing plus live route telemetry** on every change.
