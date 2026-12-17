# Redirecting HTTP to HTTPS and Avoiding Loops Across Multiple Proxies

Users visit `https://app.example.test/account`, yet the browser repeatedly receives `301` or `308` pointing back to **that exact same URL**, ending in a *too many redirects* error. You check the backend, see incoming requests arriving over HTTP, and assume you just need to add `return 301 https://...`. In reality, adding a redirect at the wrong tier can trigger an infinite loop even when client-facing HTTPS works completely fine.

The root cause typically lies in the chain **client → CDN/load balancer → Nginx → backend**: TLS may already be terminated at an upstream proxy, causing Nginx or the backend application behind it to see `http` on the internal connection. If that inner layer mistakes internal HTTP for public HTTP and keeps demanding an "upgrade to HTTPS," the browser requests the same HTTPS URL again while the internal hop remains unchanged.

This lesson belongs to the **TLS and HTTPS** chapter of the **`NETWORK_PROXY_NGINX`** module. The module covers practical configuration of Nginx as a web server and reverse proxy with virtual hosts, locations, upstreams, load balancing, and TLS/HTTPS; content extends to caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting. Here, the focus is implementing **HTTP-to-HTTPS redirection** properly, preventing loops across multiple proxies, and verifying per-hop behavior from client to backend.

By the end of this lesson, you will be able to:

- Explain the difference between **public HTTP/HTTPS** and the protocol on **each internal hop**.
- Place `return 301` or `return 308` at **the tier that truly knows the client protocol** while preserving path and query.
- Identify redirect loops caused by TLS termination, origin HTTPS redirects, application middleware, and CDN modes.
- Design forwarding for `X-Forwarded-Proto`, `X-Forwarded-Host`, `Host`, and ports across multiple proxies **with trust boundaries**.
- Distinguish Nginx-generated redirects from upstream-generated `Location` headers; handle public host/port/path rewriting when needed.
- Explain 301/302/307/308 semantics, HSTS, certificates, SNI, caching, and ACME HTTP-01 challenges.
- Build an Nginx lab demonstrating the bug and fix; test HTTP/HTTPS using `curl` and per-hop logs.

## 1. Client HTTPS Does Not Mean HTTPS on Every Hop

A system may use this architecture:

```mermaid
flowchart LR
    C["Browser<br/>https://app.example.test"] -->|"HTTPS :443"| E["CDN / Edge<br/>TLS termination"]
    E -->|"HTTP :8080"| N["Nginx origin"]
    N -->|"HTTP :9000"| B["Backend API"]
```

Here **the client is already using HTTPS** because the browser-to-edge link is encrypted and certificate-verified. However, the Nginx origin receives HTTP from the edge, and the backend receives HTTP from the Nginx origin.

| Hop | Directly Observed Protocol | Example Destination Address | Who Knows for Sure Client Used Public HTTPS? |
| --- | --- | --- | --- |
| Browser → edge | HTTPS | `app.example.test:443` | Browser and edge terminating TLS |
| Edge → origin | HTTP | `10.0.0.20:8080` | Edge knows; origin only knows if given trustworthy metadata |
| Origin → backend | HTTP | `10.0.0.30:9000` | Backend does not know automatically; proxy must forward accurately |
| Browser receiving `Location` | New URL returned by server | Possibly `https://app.example.test/login` | Browser resolves public URL, unaware of internal ports |

**Sufficient condition for a loop:** the edge accepts HTTPS yet always forwards to the origin over HTTP, and the origin redirects any HTTP request to the public HTTPS URL. The client reopens HTTPS, the edge resends HTTP, the origin redirects again, endlessly.

### 1.1. The Internal Hop Protocol Is a Separate Fact

On an Nginx origin listening only for HTTP on port 8080:

```text
$scheme          = http
$https           = empty string
$server_port     = 8080
$ssl_server_name = usually empty because there is no direct TLS
```

These values are **not wrong**. They accurately describe the actual connection arriving at the origin. Mistakes happen when we treat them as proof of the protocol/port the external user used.

When designing redirects, separate two questions:

1. **Is the public client currently connecting via HTTP or HTTPS?**
2. **Is this Nginx currently receiving the request via HTTP or HTTPS?**

Both answers match only when Nginx directly accepts the public connection or when the topology is explicitly designed to preserve corresponding metadata.

## 2. The Right Place to Redirect HTTP to HTTPS

Preferred rule: **place the HTTP→HTTPS redirect at the first entry point you control that definitively knows the client's protocol**, usually a CDN rule, edge load balancer, or Nginx directly listening on public ports 80 and 443.

```mermaid
flowchart TD
    A["Client sends request"] --> B{"What does entry point see?"}
    B -->|"Public HTTP :80"| C["Return 301/308 Location: https://canonical-host/..."]
    B -->|"Public HTTPS :443"| D["Continue proxying"]
    D --> E["Origin/backend processes request<br/>does not re-enforce HTTPS due to internal HTTP"]
```

When the edge handles the redirect itself:

- The origin does not need to guess the public protocol from an internal HTTP link.
- No extra round-trip through the backend happens just to emit a redirect.
- HTTPS requests reaching the origin have already passed the upgrade step; the origin need not re-apply the policy.
- You have a single authoritative layer responsible for canonical URLs and HTTPS, simplifying diagnosis.

**Not every proxy needs an HTTP→HTTPS rule.** Multiple tiers enforcing it using different data sources make loops far more likely.

## 3. Simple Config: Nginx Directly Receiving HTTP and HTTPS

When a single Nginx actually acts as the public edge, define two `server` blocks:

```nginx
# Public HTTP: perform redirect only.
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

# Public HTTPS: serve content or forward to application.
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Port 443;
        proxy_set_header X-Real-IP $remote_addr;
    }
}
```

Certificate paths are examples and do not exist out of the box on every host. You need a certificate covering the right hostname, a protected private key, proper TLS/upstream verification settings, and open ports. In real deployments, DNS and firewalls must route `app.example.test` to the edge.

### 3.1. Why Choose `$request_uri`?

`$request_uri` preserves the raw URI Nginx received from the client, normally including **path and query string**.

```text
Client request:  http://app.example.test/docs?page=2
Location:        https://app.example.test/docs?page=2
```

Mechanically substituting `$uri` for `$request_uri` can drop query parameters or lose original URI details. If your policy requires changing paths, sorting queries, or canonicalizing URLs, write explicit rules rather than treating `$request_uri` as a universal URI transformer.

### 3.2. Why Use a Fixed Hostname?

```nginx
# Avoid this approach if arbitrary hostnames can reach the server:
# return 308 https://$http_host$request_uri;
```

`$http_host` reflects the client-sent Host header, which can include ports and unpermitted values. A sender can cause the server to return a `Location` pointing to another hostname, or inadvertently leak an HTTP/internal port into the HTTPS URL. `$host` applies normalization/fallbacks yet still **does not become an authenticated domain name**.

Use a fixed canonical hostname for a single app; when multiple valid domains exist, select the destination domain via an explicit allowlist and designed virtual hosts. Never build redirects from an untrusted client-supplied `X-Forwarded-Host`.

### 3.3. Never Leak Internal Ports into Location

```nginx
# Broken pattern if origin listens HTTP on :8080:
# return 308 https://$host:$server_port$request_uri;
```

This can return `https://app.example.test:8080/...`. For standard public HTTPS on port 443, the right URL usually **omits the port**; if public HTTPS uses a non-standard port, specify **the actual public port**, never the internal listener port.

## 4. Two-Proxy Setup: Edge Terminates TLS, Origin Receives HTTP Only

Topology:

```text
Client HTTPS :443
      |
      v
Edge Nginx (10.0.0.10) --HTTP--> Origin Nginx (10.0.0.20:8080)
                                       |
                                       +--HTTP--> Backend (10.0.0.30:9000)

Public HTTP :80 is redirected immediately by edge, never sent to origin.
Public HTTPS :443 is forwarded by edge; origin does not redirect again.
```

### 4.1. Edge Nginx: Determines Scheme from the Public Listener

Placed on the **edge host/instance**, not mixed into the origin config:

```nginx
server {
    listen 80;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://10.0.0.20:8080;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        # Preserve the public origin confirmed at the edge.
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # ONLY accurate when edge accepts TCP directly from clients.
        proxy_set_header X-Forwarded-For $remote_addr;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

The edge forwards only public HTTPS requests to the origin, so `https` and `443` here are grounded in fact. With another CDN in front of the edge, `$remote_addr` becomes the CDN's IP; client IP restoration requires a dedicated trusted-proxies design rather than reusing this snippet blindly across topologies.

If the edge traverses an untrusted network or edge-to-origin traffic carries sensitive data, evaluate **internal TLS/mTLS**; internal HTTP here illustrates redirect mechanics and must stay within a controlled network zone.

### 4.2. Origin Nginx: Serves Requests Without Enforcing HTTPS via `$scheme`

On the **origin instance**, an internal HTTP listener is completely normal:

```nginx
server {
    listen 8080;
    server_name app.example.test;

    # DO NOT place:
    # if ($scheme = http) {
    #     return 308 https://app.example.test$request_uri;
    # }

    location / {
        proxy_pass http://10.0.0.30:9000;
        proxy_http_version 1.1;
        proxy_set_header Connection "";

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;

        # Valid ONLY when origin is strictly reachable via trusted edge,
        # which overwrote XFP and blocked direct client access.
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

**Important security note:** forward `$http_x_forwarded_proto` only if **the edge normalized the header** and clients cannot call this listener directly. In a topology allowing only public HTTPS, the origin can even hardcode `proxy_set_header X-Forwarded-Proto https;` and `X-Forwarded-Port 443` to reduce reliance on incoming headers.

Restrict access to the origin via firewall/security group/network policy or inter-proxy authentication. `server_name` and the Host header **are not** mechanisms for authenticating that a connection came from the edge.

### 4.3. Outcomes for Both Request Types

| Client URL Sent | Edge Handling | Is Origin Called? | Client Receives |
| --- | --- | --- | --- |
| `http://app.example.test/a` | Port 80 returns 308 | No | `Location: https://app.example.test/a` |
| `http://app.example.test/a?q=1` | Port 80 returns 308 | No | `Location: https://app.example.test/a?q=1` |
| `https://app.example.test/a` | Port 443 terminates TLS and proxies | Yes | Application response; **no self-redirect** |
| `https://app.example.test/login` | Port 443 terminates TLS and proxies | Yes | May be 200 or app-logic 3xx, not auto HTTP→HTTPS |
| `http://unknown.example.test/a` | Depends on default virtual host | Should not blindly redirect arbitrary Host | Should reject or canonicalize via defined policy |

## 5. Why Do Loops Happen Even When Users Are Already Using HTTPS?

### 5.1. Loop Type A: Origin Inspects Internal HTTP

**Broken** config in a TLS-offloaded topology:

```nginx
server {
    listen 8080;

    if ($scheme = http) {
        return 301 https://app.example.test$request_uri;
    }

    location / {
        proxy_pass http://10.0.0.30:9000;
    }
}
```

Actual sequence:

```mermaid
sequenceDiagram
    participant C as Browser
    participant E as Edge TLS
    participant O as Origin HTTP
    C->>E: GET https://app.example.test/a
    E->>O: GET /a over HTTP
    O-->>E: 301 Location: https://app.example.test/a
    E-->>C: 301 Location: https://app.example.test/a
    C->>E: Re-requests the same HTTPS URL
    Note over C,O: Repeats forever because origin always sees $scheme=http
```

**Fix:** place HTTP→HTTPS redirection at the edge that actually observes the client protocol. The origin must not enforce HTTPS merely because it receives HTTP on the internal network. Do not try fixing this by "resetting HTTPS in the browser" or disabling certificate checks; the policy is simply on the wrong layer.

### 5.2. Loop Type B: CDN Calls Origin Over HTTP While Origin Forces HTTPS

Suppose clients use HTTPS to the CDN, yet the **CDN→origin** connection mode is HTTP while the origin redirects all HTTP to HTTPS.

```text
Browser --HTTPS--> CDN --HTTP--> Origin
                              |
                              +--301 Public HTTPS--> Browser
Browser --HTTPS--> CDN --HTTP--> Origin ... repeats
```

Some platforms offer a mode with public HTTPS and HTTP-to-origin (commonly termed *Flexible SSL*). When you control the infrastructure, a far better fix is using **verified HTTPS for CDN→origin**; alternatively, let the **CDN issue HTTP→HTTPS redirects at the edge** while the origin stops enforcing HTTPS on the HTTP hop serving public HTTPS.

Never treat plaintext HTTP across the public Internet as "safe because the browser shows a padlock." TLS protects only the hops where it is actually established; protect every hop crossing untrusted network boundaries.

### 5.3. Loop Type C: Intermediate Proxy Drops the Public Scheme

```text
Browser HTTPS → Edge HTTPS terminator → Middle Nginx HTTP → Backend HTTP
                      XFP=https               |
                                              +-- XFP overwritten to http
```

On the middle Nginx:

```nginx
# Wrong when middle sees only HTTP from edge:
proxy_set_header X-Forwarded-Proto $scheme;
```

Because middle's `$scheme` is `http`, the backend sees `X-Forwarded-Proto: http`, assumes the browser used HTTP, and emits an HTTPS redirect. The browser requests the same URL again, edge still sends internal HTTP, and the backend loops.

If the edge is the sole trusted source, the middle proxy can **preserve and forward** the edge's verified header:

```nginx
# Use only when middle receives requests solely from trusted edge.
proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
```

If all public requests arrive exclusively via an HTTPS edge, setting a static `https` in the middle proxy can also be simpler. Align with the framework's trusted-proxies logic and prevent bypassing the middle proxy.

### 5.4. Loop Type D: Conflicting HTTP→HTTPS and HTTPS→HTTP Rules

Example:

- Edge rule: all HTTP must redirect to HTTPS.
- Backend canonical URL configured as `http://app.example.test`, issuing `302` from HTTPS back to HTTP.

Result:

```text
http://app.example.test/a
  -> https://app.example.test/a   (edge)
  -> http://app.example.test/a    (backend)
  -> https://app.example.test/a   (edge)
  -> ...
```

**Fix:** standardize the application's public base URL on HTTPS alongside framework settings: trusted proxy scheme, canonical origin, redirect URLs, and auth/callback URLs. Do not add a third redirect rule trying to "counterbalance" two conflicting rules.

### 5.5. Loop Type E: Conflicting Canonical Hostnames

```text
https://www.example.test/a   -> https://example.test/a
https://example.test/a       -> https://www.example.test/a
```

Two layers disagree on the **canonical hostname**. Even though both use HTTPS, the client still loops. Pick one canonical hostname and update rules consistently across CDN, edge, Nginx, and backend. For HTTPS, certificates must be valid **for the initial incoming hostname as well** before the browser can even read the `Location` header.

### 5.6. Loop Type F: Wrong Public Port

The origin listens on `:8080` and builds `https://app.example.test:8080/a`. The public edge listens only on HTTPS :443. Clients fail to connect—or if port 8080 happens to be exposed differently, enter an unintended redirect path.

**Fix:** distinguish the current hop's `$server_port` from the **public port**. Never inject internal ports into client-facing URLs. When public HTTPS runs on a custom port, configure that port intentionally and align listeners, certificates, and forwarding.

## 6. `X-Forwarded-Proto`: When Is It Safe to Use?

`X-Forwarded-Proto` is a standard HTTP header used to convey the public protocol across proxies. For example, an edge that terminated TLS sends:

```http
Host: app.example.test
X-Forwarded-Proto: https
X-Forwarded-Host: app.example.test
X-Forwarded-Port: 443
```

Remember: **Nginx does not automatically treat this header as proof of HTTPS**, and clients themselves can forge it.

### 6.1. What Nginx Actually Provides

| Variable/Header | What It Describes | Sufficient to Identify Public HTTPS? |
| --- | --- | --- |
| `$scheme` | `http` or `https` of the request arriving at **this Nginx** | Yes if Nginx is the true edge; no if TLS ended upstream |
| `$https` | `on` when direct SSL/TLS connection to Nginx; empty otherwise | No when origin receives HTTP from edge |
| `$server_port` | Current listener port | No when public and internal ports differ |
| `$ssl_server_name` | SNI in direct TLS handshake to Nginx | Empty at origin; SNI also does not verify Host |
| `$host` | Host determined by Nginx per its rules | Contains no scheme truth; can reflect client input |
| `$http_host` | Raw Host header received by Nginx, possibly with port | Untrusted on its own for constructing `Location` |
| `$http_x_forwarded_proto` | XFP header received by Nginx | Trusted only if prior proxy normalized it and origin is protected |
| `$http_x_forwarded_host` | XFH header received by Nginx | Client-spoofable unless filtered |
| `$request_uri` | Raw URI received by Nginx, usually path and query | Useful for redirect target; may be altered by prior proxy rewrites |

Even when `$http_x_forwarded_proto = https`, `$scheme` **does not** magically switch from `http` to `https`. Nginx strictly separates header values from connection protocol state.

### 6.2. Why Not Trust Headers from Arbitrary Clients?

Any client can send:

```bash
curl -i http://127.0.0.1:8080/ \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: https' \
  -H 'X-Forwarded-Host: attacker.example'
```

That command **creates no TLS connection**—it merely attaches header strings. If the origin trusts client-supplied headers, it can:

- Mistake plain HTTP for HTTPS.
- Bypass redirect policies or secure-transport middleware.
- Generate URLs pointing to an attacker-chosen hostname.
- Produce login/password-reset links or OAuth callbacks targeting the wrong domain.
- Mask the fact that the edge is being bypassed directly.

Only trust XFP/XFH when **traffic is forced through a controlled ingress**, the ingress **strips/overwrites** forged headers, and the backend/framework has matching trusted-proxy/host settings.

### 6.3. Preserving One Source of Truth Across Multiple Hops

Suppose the edge terminates HTTPS and sets `X-Forwarded-Proto: https`. Every subsequent proxy must deliberately do **one of two things**:

- Forward the edge-normalized value **over a trusted channel**, without overwriting it with internal HTTP `$scheme`.
- Or set a constant `https` when the topology guarantees all public traffic reaching it arrived over HTTPS.

Never blindly append `https,http` or grab the first/last token of a forwarded chain without a strict proxy contract. The standard RFC 7239 `Forwarded` header can carry `proto=`/`host=`, yet it is likewise HTTP header data requiring validation; Nginx does not automatically alter `$scheme` based on it.

Specifically, `proxy_set_header` obeys **block-level inheritance**: adding one `proxy_set_header` inside a `location` cancels inheritance of `proxy_set_header` directives from `server`/`http`. If XFP/Host suddenly breaks after a small edit, check **the exact set of headers actually transmitted to the backend**.

## 7. Special Case: Forcing the Origin to Decide Redirects from the Public Scheme

The preferred pattern remains **having the edge redirect HTTP itself**. However, some architectures forward both HTTP and HTTPS from edge to origin, requiring the origin to decide redirects. In that case, **never use the origin's `$scheme`**; rely only on a forwarded scheme **authenticated by a network trust boundary**.

Model:

```text
Public HTTP  :80  ──┐
                    ├─> Edge (overwrites XFP with real scheme) ─HTTP─> Origin
Public HTTPS :443 ──┘
```

### 7.1. Edge Forwards Both Protocols and Overwrites Scheme

**Only for topologies that must let the origin decide.** On the edge listening directly on public HTTP/HTTPS:

```nginx
server {
    listen 80;
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    location / {
        proxy_pass http://10.0.0.20:8080;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;

        # $scheme is trustworthy at the EDGE because edge accepts clients directly.
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-Port $server_port;
    }
}
```

At this edge, `$scheme` genuinely reflects the public protocol. However, if **this edge itself sits behind a TLS-offloading CDN**, `$scheme` will be only HTTP between CDN→edge; you must read the public protocol signal provided by the trusted CDN rather than copying this snippet mechanically.

### 7.2. Origin Accepts Only Valid Forwarded Values

On the Nginx origin (infrastructure allowing direct connections solely from the edge):

```nginx
# Place map inside http {}, never inside server/location.
map $http_x_forwarded_proto $trusted_public_scheme {
    default "";
    http  http;
    https https;
}

server {
    listen 8080;
    server_name app.example.test;

    # Use if solely for return in this server context.
    if ($trusted_public_scheme = "") {
        return 400;
    }

    if ($trusted_public_scheme = http) {
        return 308 https://app.example.test$request_uri;
    }

    location / {
        proxy_pass http://10.0.0.30:9000;
        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto $trusted_public_scheme;
    }
}
```

When a public HTTP request reaches the edge, the origin sees `XFP=http` and redirects. When a public HTTPS request arrives, the origin sees `XFP=https` and proxies normally: **no loop**.

Nevertheless, `map` only restricts **syntactic values** to `http` or `https`—it **does not authenticate who sent the header**. Real security still depends on firewall/network policies or edge→origin authentication; the origin must not accept headers publicly from arbitrary clients. For simpler systems, redirecting at the edge as in Section 4 lowers operational risk.

### 7.3. Never Construct Redirect URLs from Unchecked XFP/XFH

This pattern is both fragile and dangerous:

```nginx
# NEVER use with client-controllable forwarded headers:
# return 308 $http_x_forwarded_proto://$http_x_forwarded_host$request_uri;
```

If XFP holds `javascript` or `ftp`, or XFH holds an attacker hostname, you have turned untrusted input into a redirect target. The fix is not a regex stripping "weird characters," but **a fixed/allowlisted public origin** and edge-normalized headers.

## 8. Application Backends and Frameworks Can Also Cause Loops

Even when both Nginx tiers are properly configured, a backend can still emit HTTP→HTTPS redirects from its own middleware:

```text
Client:          https://app.example.test/dashboard
Edge:            HTTPS, forwards HTTP to origin
Origin:          HTTP, forwards HTTP to backend
Backend sees:    HTTP socket and does not trust forwarded proto
Backend returns: 302/307 Location: https://app.example.test/dashboard
```

Backend configuration usually needs its **public base URL** or **trusted proxy headers**. Framework-specific knobs include trusted proxy lists, forwarded scheme recognition, secure cookies, URL generators, callback redirect URIs, and allowed hosts.

### 8.1. Preferred Remediation Steps

1. Identify what the backend checks: TLS socket, `X-Forwarded-Proto`, `Forwarded`, or a canonical URL env var?
2. Identify which proxy **sets trusted values** and whether any middle proxy overwrites them.
3. Configure the backend to **trust only specific proxies**, never forwarded headers from the open Internet.
4. Where supported, set the application's public base URL to `https://app.example.test` and verify login/permission/cookie redirects.
5. Avoid piling on broad `proxy_redirect` regexes to mask inconsistent scheme configs; fix the redirect source first.

There is no single framework setting across Node.js, Java, PHP, Python, and Go. Read the exact contract/version docs to configure `trust proxy`, Host handling, and secure cookies properly.

### 8.2. Cookies to Check

After switching to HTTPS, session cookies usually require flags like `Secure`, `HttpOnly`, and `SameSite` per app needs. A backend seeing only internal HTTP may misjudge setting `Secure` cookies if not properly informed of the public scheme.

This illustrates why passing trustworthy `X-Forwarded-Proto` matters more than just rewriting `Location` at the proxy. `proxy_redirect` does not fix cookie attributes; Nginx has separate `proxy_cookie_*` directives if truly necessary, though configuring the application itself is usually cleanest.

## 9. Choosing Redirect Status Codes: 301, 302, 307, or 308

`return` can emit redirect URLs with various 3xx status codes:

| Code | Permanence | HTTP Method/Body on Client Follow | When to Consider |
| --- | --- | --- | --- |
| `301 Moved Permanently` | Permanent, cacheable | Historically clients may change POST to GET | Old URL → new URL permanently; cautious with non-GET requests |
| `302 Found` | Temporary | Some clients change POST to GET | Testing redirect rules before making them permanent |
| `303 See Other` | Temporary jump to another resource | Normally uses GET on target, especially after POST | Post/Redirect/Get flows |
| `307 Temporary Redirect` | Temporary | **Preserves method and body** | Testing HTTPS redirects when method preservation matters |
| `308 Permanent Redirect` | Permanent, cacheable | **Preserves method and body** | Stable HTTP→HTTPS policy where method preservation matters |

For primarily GET/HEAD sites, `301` satisfies permanent redirection. `308` explicitly preserves method/body, helpful if upgrading POST/PUT requests without method downgrade. However, **re-sending request bodies across redirects** may be unsuitable for large uploads or sensitive payloads; evaluate endpoint semantics.

### 9.1. Why Test With Temporary Redirects First?

Permanent codes like 301/308 can be cached by browsers and CDNs. After fixing server configs, a browser may still follow its cached redirect without contacting the server, making you think the bug persists.

Practical workflow:

- While testing, use 302 or 307 in a test environment on representative paths/domains.
- Verify certificates, canonical hostnames, queries, POSTs, and upstream rules.
- Switch to 301/308 only once permanent policy is verified right.
- When diagnosing live issues, test with `curl` from a fresh client or non-caching context, and check CDN cache too.

Never use permanent redirects to paper over an undiagnosed bug, because client-side caches cannot be rolled back as fast as an Nginx file.

### 9.2. Older Nginx Versions

Nginx docs note that status `308` was treated as a standard redirect starting in versions that added support (from 1.13.0). On very old installations, check `nginx -v` and version-specific docs before using it. Never assume modern syntax works identically on binaries installed years ago.

## 10. HSTS: Browser-Side Upgrade, Not a Normal Proxy Rule

**HTTP Strict Transport Security (HSTS)** is a policy advertised over HTTPS telling browsers to enforce HTTPS for that domain over a specified duration.

Example on the **public HTTPS edge**:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    ssl_certificate     /etc/nginx/certs/app-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/app-privkey.pem;

    # Start with a short duration during rollout before long-term enforcement.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://10.0.0.20:8080;
    }
}
```

Once a browser receives HSTS **over valid HTTPS**, subsequent navigations to `http://app.example.test` are upgraded by the browser itself to HTTPS **before sending an insecure HTTP request**. This differs from port 80 returning `301`/`308`.

### 10.1. HSTS Does Not Cure Origin Loops

If the browser opens HTTPS, the edge sends HTTP to the origin, and the origin returns 301 back to HTTPS, **HSTS cannot fix that broken topology**. It only changes how the browser picks the initial scheme.

Likewise, sending `Strict-Transport-Security` over plain HTTP does not make browsers trust it; HSTS is honored only over valid HTTPS.

### 10.2. Be Careful With `includeSubDomains` and `preload`

Stronger policy example:

```nginx
# Only after auditing every subdomain and operational process:
add_header Strict-Transport-Security
    "max-age=31536000; includeSubDomains";
```

Enabling `includeSubDomains` forces **every subdomain under scope** to operate over HTTPS. This can break internal tools, staging sites, or legacy subdomains lacking TLS.

HSTS preload is an even deeper operational commitment; do not add `preload` or submit for preloading until confirming all requirements, long-term HTTPS maintainability, and domain migration plans. Undoing HSTS/cached redirects does not take effect immediately for all clients.

### 10.3. `add_header` Inheritance Rules

`add_header` has critical inheritance rules. If a `location` defines its own `add_header`, an HSTS header declared at the `server` level may **not be inherited** as expected in relevant configs/versions.

Check `curl -D -` across 200, 3xx, and 4xx/5xx responses and inspect the effective loaded config. `always` makes the header apply to more status codes; it does not turn HTTP into HTTPS and does not fix TLS boundaries.

## 11. Certificates, SNI, and Canonical Hostnames

Upgrading HTTP to HTTPS succeeds only when browsers can **establish valid TLS at the destination URL**.

For instance, if redirecting:

```text
http://www.example.test/account
→ https://app.example.test/account
```

Ensure:

- Public DNS for `app.example.test` points to the edge HTTPS listener.
- Edge certificate is valid for `app.example.test`.
- URL Host and SNI match the configured virtual host.
- HTTP→HTTPS redirect target never inserts internal ports.
- If users initially visit `https://www.example.test` to be redirected to `https://app.example.test`, **`www.example.test` must also have a valid certificate** so the browser can receive the redirect over TLS.

**HTTPS redirects do not bypass certificate checks on the initial hostname.** A browser cannot securely read a 301 from an HTTPS host with an invalid certificate merely because the final destination has a good certificate.

### 11.1. SNI and HTTP Host Are Separate Inputs

`curl -H 'Host: app.example.test' https://127.0.0.1/` changes only HTTP Host; it **does not necessarily set SNI to `app.example.test`**. To test TLS virtual hosts, put the hostname in the URL and use `--resolve` or proper DNS so SNI stays accurate:

```bash
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/
```

The lab certificate must match the name, or pass the internal CA via `--cacert` rather than disabling verification with `-k`. `-k` skips checks only for deliberate lab isolation; **never** treat `-k` results as proof of secure production HTTPS.

### 11.2. TLS Termination Does Not Mean End-to-End Encryption

If browser→CDN is HTTPS while CDN→origin is HTTP, the latter hop remains unencrypted by TLS. Whenever traffic crosses untrusted networks, deploy verified HTTPS or mTLS across proxies and backends per architecture.

Setting `X-Forwarded-Proto` to `https` **does not encrypt** an internal HTTP link. The header merely reports the public scheme observed at the front proxy.

## 12. ACME HTTP-01 and Port 80 Exception Paths

Many setups use ACME HTTP-01 to prove domain control for certificate issuance/renewal. Depending on CA and infrastructure, challenge tokens must be served at:

```text
http://app.example.test/.well-known/acme-challenge/<token>
```

If all HTTP requests redirect and the ACME client/CA cannot follow them as expected, renewals can fail. You can isolate a challenge location at the edge:

```nginx
server {
    listen 80;
    server_name app.example.test;

    location ^~ /.well-known/acme-challenge/ {
        root /var/www/acme;
        default_type text/plain;
        try_files $uri =404;
    }

    location / {
        return 308 https://app.example.test$request_uri;
    }
}
```

This is one pattern for **webroot HTTP-01** when tokens are written under `/var/www/acme/.well-known/acme-challenge/`. Certificate managers may also configure challenges automatically, or use DNS-01/TLS-ALPN-01 where supported. Verify the exact mechanism of your certificate tooling.

**Common pitfall:** putting `return 308 ...;` directly at the `server` level and expecting an ACME `location` block to override it. Server-level rewrite directives run before location selection; to keep exceptions working, put the redirect inside `location /` as shown and test the challenge path live.

### 12.1. Testing Without Waiting for Certificate Expiry

```bash
curl -sS -D - -o /dev/null \
  http://app.example.test/.well-known/acme-challenge/test-token

curl -sS -D - -o /dev/null \
  http://app.example.test/login
```

In a lab, the challenge URL may return 404 when no test file exists; what matters is that **it hits the challenge location** instead of redirecting unexpectedly. For real testing, place a test token or run your certificate manager's dry-run flow if supported.

## 13. Host, Path, Query, and Prefix Across Multi-Proxy Redirects

A client URL contains several parts:

```text
https://app.example.test:443/portal/orders?id=7
└scheme┘ └──hostname──┘└port┘ └──path───┘└query┘
```

The goal of HTTP→HTTPS redirection is normally **changing only the scheme** while preserving valid host, path, and query. Yet multiple proxies may also canonicalize hostnames or rewrite path prefixes.

### 13.1. Path Prefixes May Be Stripped Before Reaching the Origin

Suppose a client requests `https://app.example.test/portal/dashboard`, and the edge strips `/portal/` when proxying to the origin. Once the origin sees `/dashboard`, the origin's `$request_uri` **no longer holds the public prefix**.

If the origin emits:

```nginx
# Error-prone after the edge already stripped the prefix:
return 308 https://app.example.test$request_uri;
```

the client gets redirected to `https://app.example.test/dashboard`, losing `/portal/`. That is another reason to place scheme redirects at **the edge before path rewriting**, or manage public base paths explicitly.

### 13.2. Preserve Queries Deliberately

`$request_uri` preserves query strings like:

```text
/checkout?cart=123&coupon=SAVE
```

However, not every query belongs in every redirect indefinitely: URLs can carry login tokens, tracking params, redirect targets, or sensitive data. If canonicalization goes beyond scheme upgrade, define query rules explicitly per endpoint.

### 13.3. Never Build `Location` from an Unchecked Host

Example:

```nginx
# Risks open redirect on a default server:
# return 308 https://$http_x_forwarded_host$request_uri;
```

A sender can pass `X-Forwarded-Host: attacker.example` to an unnormalized layer. Even during an HTTP-to-HTTPS upgrade, the target domain becomes attacker-controlled.

Safe approach:

- For a single site: use a **fixed** canonical origin.
- For multiple valid names: use dedicated virtual hosts or an allowlist `map`, with a default server rejecting unknown hostnames.
- At the edge: overwrite/normalize `Host`/`X-Forwarded-Host` and prevent origin bypass.
- In the backend: accept only trusted hosts for URL generators, callbacks, and password resets.

### 13.4. Example Redirecting `www` to Canonical Hostname

```nginx
# On HTTP edge:
server {
    listen 80;
    server_name www.example.test example.test;

    return 308 https://example.test$request_uri;
}

# On HTTPS edge, must have a valid certificate covering
# both www.example.test and example.test when serving both.
server {
    listen 443 ssl;
    server_name www.example.test;

    ssl_certificate     /etc/nginx/certs/combined-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/combined-privkey.pem;

    return 308 https://example.test$request_uri;
}

server {
    listen 443 ssl;
    server_name example.test;

    ssl_certificate     /etc/nginx/certs/combined-fullchain.pem;
    ssl_certificate_key /etc/nginx/certs/combined-privkey.pem;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host example.test;
        proxy_set_header X-Forwarded-Proto https;
    }
}
```

**Align the canonical host at every tier**: CDN rules, edge Nginx, origin, backend app, and absolute links. If the backend redirects `example.test` back to `www.example.test`, you get a hostname loop even when TLS and schemes are right.

## 14. Nginx-Generated vs. Upstream-Generated Redirects

### 14.1. Nginx Directly Emits `Location`

```nginx
location = /old {
    return 308 https://app.example.test/new;
}
```

Here Nginx constructs the 308 response itself without calling the upstream. `proxy_redirect` cannot fix URLs produced by `return`. To fix it, edit the `return` expression and confirm it runs at the right hop.

### 14.2. Backend Returns Wrong `Location` Because It Lacks Public Origin Info

```http
HTTP/1.1 302 Found
Location: http://backend.internal:9000/login
```

Backends can emit wrong scheme/host URLs behind TLS offload. **Prefer fixing public URL / trusted proxy config inside the backend**. While an app cannot be updated immediately, Nginx can use explicit `proxy_redirect` in the `location` containing `proxy_pass`:

```nginx
location / {
    proxy_pass http://backend.internal:9000;

    proxy_set_header Host app.example.test;
    proxy_set_header X-Forwarded-Proto https;

    # Rewrite only the known internal hostname.
    proxy_redirect http://backend.internal:9000/
                   https://app.example.test/;
}
```

This rule transforms:

```text
Upstream Location: http://backend.internal:9000/login
Client Location:   https://app.example.test/login
```

`proxy_redirect` operates on HTTP upstream `Location`/`Refresh` headers; **it does not rewrite URLs inside HTML/JavaScript/JSON** and does not solve header-trust flaws. If the backend keeps redirecting to the **exact same public HTTPS URL**, `proxy_redirect` is not the right loop fix; investigate why the app emits that redirect.

### 14.3. Relative `Location` Does Not Change Scheme

`Location: /login` keeps **the origin the browser is currently viewing**. If the browser is already at `https://app.example.test/account`, it navigates to `https://app.example.test/login`.

Yet if the browser started on `http://app.example.test/account`, a relative `Location` keeps it on **HTTP** at the same origin. Therefore, **relative redirects do not replace HTTP→HTTPS redirects at the edge**. They are useful for path changes **once already on public HTTPS**.

Nginx has `absolute_redirect off;` to emit relative `Location` values in applicable Nginx-generated redirects, yet this directive **never upgrades HTTP to HTTPS**. Never treat it as a patch for a misplaced scheme-upgrade policy.

## 15. Self-Contained Lab: Simulating Loops and Headers Across Three Nginx Tiers

To focus on logic, this lab uses **HTTP on loopback** to simulate an edge after TLS termination. It **does not actually establish TLS**; to verify certificates/SNI, use a real HTTPS edge as in Sections 4 and 16.

Four listeners in one lab Nginx instance:

- `127.0.0.1:18080` — simulates public HTTP, issuing the HTTPS redirect.
- `127.0.0.1:18081` — simulates **the post-TLS-termination side of the edge**, setting `XFP=https` for the origin.
- `127.0.0.1:18082` — Nginx origin receiving only internal HTTP.
- `127.0.0.1:19090` — backend echoing selected headers.

**Use strictly on loopback** inside a lab Nginx instance on free ports; never mix with production configs. Place all `server` blocks inside an `http` context.

### 15.1. Echo Backend to Inspect Headers Received by the App

```nginx
server {
    listen 127.0.0.1:19090;
    server_name backend.lab;

    location / {
        default_type text/plain;

        return 200 "backend_scheme=$scheme\nhost=$host\nforwarded_proto=$http_x_forwarded_proto\nforwarded_host=$http_x_forwarded_host\npath=$request_uri\n";
    }
}
```

The backend sees only internal HTTP, so `backend_scheme=http` is **the right result** in this lab. `forwarded_proto=https` is the signal **passed by the simulated edge per contract** (and trustworthy only because the lab controls the path).

### 15.2. Safe Origin Plus One Intentionally Broken Endpoint

```nginx
server {
    listen 127.0.0.1:18082;
    server_name app.example.test;

    # Lab demo showing what causes a loop. Never use this rule in real configs.
    location = /bad-redirect {
        return 308 https://app.example.test$request_uri;
    }

    location / {
        proxy_pass http://127.0.0.1:19090;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Proto $http_x_forwarded_proto;
        proxy_set_header X-Forwarded-Port $http_x_forwarded_port;
    }
}
```

`/bad-redirect` unconditionally returns an HTTPS redirect **regardless of whether external traffic was already HTTPS**. Calling it through a real HTTPS edge causes the client to return endlessly to the same URL. All other endpoints avoid enforcing HTTPS from internal `$scheme`.

### 15.3. HTTP Redirect Edge and Simulated HTTPS Edge

```nginx
# Simulates public HTTP requests: redirect only.
server {
    listen 127.0.0.1:18080;
    server_name app.example.test;

    return 308 https://app.example.test$request_uri;
}

# SIMULATES ONLY the post-TLS-termination hop via loopback HTTP.
# Not an HTTPS listener and carries no certificate.
server {
    listen 127.0.0.1:18081;
    server_name app.example.test;

    location / {
        proxy_pass http://127.0.0.1:18082;

        proxy_set_header Host app.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Host app.example.test;
        proxy_set_header X-Forwarded-Port 443;
    }
}
```

The config declares `app.example.test` while testing against `127.0.0.1` via `curl -H Host`. Lab Nginx **requires no public DNS** since the client connects directly to loopback.

### 15.4. Check Syntax and Send Requests

```bash
sudo nginx -t
# Reload only the lab instance after testing passes:
sudo nginx -s reload
```

**Verify HTTP redirect:**

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:18080/start?x=1'
```

Expected:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://app.example.test/start?x=1
```

**Verify the hop behind the simulated HTTPS edge:**

```bash
curl -i \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:18081/dashboard'
```

Backend body looks like:

```text
backend_scheme=http
host=app.example.test
forwarded_proto=https
forwarded_host=app.example.test
path=/dashboard
```

This demonstrates that **the backend can receive HTTP while the public request is accurately described as HTTPS** after a trusted proxy terminates TLS.

**Verify the edge overwrites spoofed headers:**

```bash
curl -i \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: http' \
  -H 'X-Forwarded-Host: attacker.example' \
  'http://127.0.0.1:18081/dashboard'
```

Expect `forwarded_proto=https` and `forwarded_host=app.example.test` at the backend because the simulated edge **overwrites** client inputs instead of passing them blindly. If output differs, check the loaded config, another HTTP proxy, or matching location.

**Reproduce the broken rule:**

```bash
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  'http://127.0.0.1:18081/bad-redirect'
```

Expect a 308 pointing to `https://app.example.test/bad-redirect`. Since this lab lacks a TLS listener, **do not pass `-L` to follow the redirect out to the Internet**. Against a real HTTPS edge, the browser loops right back to the HTTPS URL and triggers the same redirect again.

### 15.5. Lab Verification Criteria

| Test | Expected Result | What It Proves |
| --- | --- | --- |
| `:18080/start?x=1` | 308 to public HTTPS, query kept | Public HTTP should upgrade at the edge |
| `:18081/dashboard` | 200, backend body shows XFP=https | Internal HTTP does not mean public HTTP |
| `:18081/dashboard` with spoofed `XFP=http` | Backend still sees XFP=https | Edge overwrote untrusted headers |
| `:18081/bad-redirect` | 308 to the exact public HTTPS path | Unconditional origin redirect creates loops |
| Calling origin `:18082` directly | Bypasses simulated edge if reachable | Production must lock down origin via network/auth |
| Arbitrary Host while edge pins fixed Host | Backend still sees canonical host | Backend receives fixed Host, not arbitrary client input |

This lab does not test certificates, TLS ciphers, SNI, live CDN rules, or application framework trust. Test those separately per your deployment topology.

## 16. Using `curl` to Inspect the `Location` Chain Accurately

### 16.1. Read Headers Without Auto-Following

```bash
curl -sS -D - -o /dev/null \
  'http://app.example.test/account?view=short'
```

Inspect `HTTP/1.1 301`/`308` and `Location`. When clients get redirected, never inspect only the final status; **each step's `Location`** reveals which layer caused the loop.

### 16.2. Follow Redirects With a Limit

```bash
curl -v -L --max-redirs 6 \
  'http://app.example.test/account?view=short'
```

`-L` tells curl to follow `Location`; `--max-redirs` caps hops to halt loops. For requests carrying bodies or credentials, **never blindly run `-L` against transactional endpoints when debugging** since 307/308 can replay the body. Use safe GETs or lab routes.

`curl -I` reads HEAD headers, though some applications handle HEAD differently from GET. To verify real GET behavior, use `curl -D - -o /dev/null` to issue an actual GET.

### 16.3. Test HTTPS/SNI Virtual Hosts Without Global DNS Edits

```bash
# When lab HTTPS edge has a valid certificate for app.example.test:
curl -v --resolve app.example.test:443:127.0.0.1 \
  https://app.example.test/dashboard

# When testing both HTTP port 80 and HTTPS 443 on loopback:
curl -v -L --max-redirs 6 \
  --resolve app.example.test:80:127.0.0.1 \
  --resolve app.example.test:443:127.0.0.1 \
  http://app.example.test/dashboard
```

`--resolve` preserves `app.example.test` in the URL so SNI and HTTP Host/authority follow that hostname while overriding only the connection IP for the test. For internal CAs, pass `--cacert` instead of skipping verification with `-k`.

### 16.4. Isolate Each Hop to Find the Redirect Source

Execute within an authorized lab or admin network:

```bash
# Call Nginx origin directly over internal HTTP.
curl -sS -D - -o /dev/null \
  -H 'Host: app.example.test' \
  -H 'X-Forwarded-Proto: https' \
  http://10.0.0.20:8080/dashboard

# When testing the live edge over HTTPS, preserve SNI and Host:
curl -v https://app.example.test/dashboard
```

The internal command only simulates edge headers; **it does not prove** the origin is locked down or public TLS works. If calling the origin directly with trusted `XFP=https` still returns 308 to the same URL, look for redirects inside the Nginx origin or application.

Never expose internal endpoints to the Internet just to test; use controlled admin paths.

## 17. Logging to Identify Who Emits Redirects

Inside Nginx's `http` context, define a diagnostic log format:

```nginx
log_format redirect_chain
    'time=$time_iso8601 request="$request" '
    'status=$status sent_location="$sent_http_location" '
    'scheme=$scheme https="$https" listen_port=$server_port '
    'host="$host" raw_host="$http_host" '
    'xfp="$http_x_forwarded_proto" '
    'xfh="$http_x_forwarded_host" xfport="$http_x_forwarded_port" '
    'upstream="$upstream_addr" upstream_status="$upstream_status" '
    'upstream_location="$upstream_http_location" '
    'request_id="$request_id"';

access_log /var/log/nginx/redirect-chain.log redirect_chain;
```

| Field | Question It Answers |
| --- | --- |
| `$scheme`, `$https`, `$server_port` | What HTTP/TLS/port did this Nginx instance actually see? |
| `$http_x_forwarded_proto` | What public scheme did the edge pass; was it overwritten mid-hop? |
| `$host`, `$http_host`, `$http_x_forwarded_host` | Are there conflicting Host/canonical hostnames? |
| `$status` | Did Nginx return 200, 301/302/307/308, or an error? |
| `$sent_http_location` | What redirect URL did Nginx send to the client at this hop? |
| `$upstream_addr` | Was a backend actually called, or did Nginx redirect locally? |
| `$upstream_status` | What status did the backend return; were there retries? |
| `$upstream_http_location` | What `Location` did the backend generate before Nginx processed it? |
| `$request_id` | Allows correlating logs for the same request when forwarded consistently |

Illustrative log line of a misconfigured origin:

```text
status=308 sent_location="https://app.example.test/a" scheme=http https="" listen_port=8080 host="app.example.test" xfp="https" upstream="-" upstream_location="-"
```

Here `xfp=https` shows the edge **already reported public HTTPS**, yet the origin still emitted 308 without contacting any upstream. A `return` rule on the origin is the prime suspect over the backend.

Another example:

```text
status=302 sent_location="http://app.example.test/login" scheme=http listen_port=8080 host="app.example.test" xfp="https" upstream="10.0.0.30:9000" upstream_status="302" upstream_location="http://app.example.test/login"
```

Here the backend emitted an HTTP `Location`, and Nginx passed it straight through; inspect public URL/trusted proxy settings in the application. This is an **upstream redirect bug**, not an origin HTTP→HTTPS `return` rule.

### 17.1. Correlate Logs at Both Edge and Origin

A single client request can generate log lines across multiple Nginx hops. Inspecting only origin logs shows `scheme=http` and misleads you into thinking the client used HTTP. Inspecting only edge logs shows the final redirect without showing whether the backend emitted it.

Forward a controlled request ID across hops, log at both origin and edge, and align timestamps. Trusting a client-supplied request ID unconditionally allows collisions/ambiguity in traces; generate or normalize the ID at ingress.

Avoid logging cookies, bearer tokens, or URLs containing sensitive params unnecessarily; restrict log access and retention.

## 18. Common Failure Identification Table

| Symptom | Likely Cause | Fix / Check |
| --- | --- | --- |
| Browser endlessly gets 308 to current HTTPS URL | Origin sees `$scheme=http` behind TLS offload and forces HTTPS | Put redirect at edge; stop origin from re-enforcing |
| CDN client uses HTTPS yet HTTP origin loops | CDN→origin uses HTTP while origin redirects all HTTP | Use verified TLS to origin or redirect at CDN edge; unify policy |
| Backend always sees XFP=http despite browser HTTPS | Intermediate proxy overwrites XFP with HTTP `$scheme` | Forward trusted XFP from edge; lock down hops |
| HTTP→HTTPS works, yet backend sends user back to HTTP | App base URL is HTTP or proxy scheme untrusted | Configure HTTPS public base URL / trusted proxy |
| URL ping-pongs between `www` and non-`www` | Canonical hostname rules conflict across tiers | Standardize one canonical hostname system-wide |
| `Location` contains `:8080` | Internal `$server_port` used | Specify public port cleanly; omit internal port |
| Redirect loses `/portal/` | Upstream proxy stripped prefix; origin uses post-strip URI | Redirect at edge before rewrite or preserve public base path |
| `Location` points to an external domain | Built from unvalidated client Host/XFH | Use canonical URL/allowlist; overwrite headers at ingress |
| Added `proxy_redirect`, yet `return` loop persists | `proxy_redirect` does not alter Nginx-generated responses | Fix `return` directive at the offending hop |
| Backend returns 302 with internal `Location` | App unaware of public URL and lacks rewrite | Fix app or add explicit `proxy_redirect` |
| HTTP-01 certificate renewal fails | Redirect blocks challenge or wrong webroot | Carve out challenge route and test CA/client access |
| HTTPS alias host fails cert check before redirect | Certificate lacks coverage for incoming alias hostname | Issue cert covering both alias and canonical host |
| Browser still redirects after config fix | Cached permanent 301/308 or HSTS/CDN cache | Test with fresh client/curl; inspect caches and HSTS |
| `curl -H Host` sees wrong cert | HTTP Host changed while SNI stayed different | Use URL hostname + `--resolve` |
| HSTS enabled yet loop persists | HSTS does not fix origin/backend redirects | Trace 3xx responses per tier |
| Public HTTPS yet origin hop remains HTTP | TLS offloaded at edge; no internal TLS configured | Evaluate network security/origin TLS separately; XFP does not encrypt |
| API POST turns into GET after redirect | 301/302 used with varying client behaviors | Evaluate 307/308 and body-replay risks |
| Adding `add_header` drops HSTS on a route | `add_header` block inheritance | Inspect effective config and headers per route |
| HTTP upgrades yet HTTPS 443 times out | DNS/firewall/listener/cert or load balancer issue | Check TLS handshake, port, SNI, and network path |
| Direct origin call with `XFP=https` bypasses policy | Origin exposed to bypass and trusts forged headers | Lock down ingress; enforce trusted proxy/host |

## 19. Practice Questions With Answers

**Question 1.** A browser requests `https://app.example.test/home`; edge TLS forwards HTTP to Nginx `:8080`. Nginx `:8080` runs `if ($scheme = http) { return 308 https://app.example.test$request_uri; }`. What happens?

**Answer:** Origin Nginx always sees `$scheme=http` and returns 308 to the exact URL the client opened. The browser loops; move the redirect to the edge or use a trusted public scheme signal if the edge cannot redirect directly.

**Question 2.** An edge accepts HTTP `:80` and HTTPS `:443` and wants to redirect HTTP only. What is the cleanest config?

**Answer:** Inside the `listen 80;` virtual host, use `return 308 https://app.example.test$request_uri;` with a canonical hostname; let the HTTPS virtual host handle requests normally.

**Question 3.** Origin Nginx listens on port 8080 while clients use HTTPS `:443`. Why shouldn't `:$server_port` appear in `Location`?

**Answer:** `$server_port` is Nginx's internal listening port (8080), not the public HTTPS port. The target URL must use the proper public port, normally omitted for HTTPS 443.

**Question 4.** An intermediate proxy receives HTTP from a TLS edge and sets `proxy_set_header X-Forwarded-Proto $scheme;`. What will the backend see?

**Answer:** Usually `http`, even though the client used public HTTPS. This can cause the backend to redirect repeatedly to the same HTTPS URL; forward the edge-normalized public scheme or set a constant value per topology.

**Question 5.** A client sends `X-Forwarded-Proto: https` directly to an origin HTTP listener. Is that enough to prove HTTPS was used?

**Answer:** No. That is just a client-spoofable HTTP header. You need trusted ingress/edge enforcement and protection against bypassing the edge.

**Question 6.** A browser alternates between `http://app.example.test/a` and `https://app.example.test/a`. Where should you check?

**Answer:** CDN/edge HTTP→HTTPS rules and backend canonical URL/HTTPS middleware; the backend may have its public URL set to HTTP, bouncing the browser back to HTTP.

**Question 7.** A browser received 301 and still applies 301 after you changed Nginx to 302. Why?

**Answer:** The browser/CDN cached the permanent redirect. Use curl or a clean client to check live server responses; verify caches and HSTS (if present), not just Nginx reloads.

**Question 8.** A client uses HTTPS and the origin returns `Location: /login`. Does this relative `Location` send the browser back to internal HTTP?

**Answer:** No. The browser resolves `/login` against the current public URL origin, such as `https://app.example.test/login`. However, a relative `Location` cannot upgrade a request that began on HTTP.

**Question 9.** You want to preserve POST and its body during a permanent HTTP-to-HTTPS redirect. Does 301 or 308 express that semantics more clearly?

**Answer:** 308 preserves method/body by specification; still assess data sensitivity and client redirect support. 301 has a history of clients rewriting POST to GET.

**Question 10.** Nginx returns `301 Location: https://attacker.example/login` when a client sends `Host: attacker.example`. What bug is this?

**Answer:** Open redirect / Host header poisoning caused by building `Location` from an unchecked host. Use a canonical hostname/allowlist and reject invalid hostnames.

**Question 11.** Should `HSTS max-age=31536000; includeSubDomains` be enabled immediately if a few subdomains do not yet support HTTPS?

**Answer:** No. The policy covers all subdomains and is cached long-term by browsers. Start with short durations, inventory all subdomains, prepare TLS, and build a rollback plan before expanding scope.

**Question 12.** Can `proxy_redirect` fix a loop caused by `return 308` inside origin Nginx?

**Answer:** No. `proxy_redirect` rewrites selected `Location`/`Refresh` headers coming from HTTP upstreams; a `return` generated by Nginx itself must be fixed in that Nginx configuration.

**Question 13.** HTTPS on `https://www.example.test` has a certificate error, yet the redirect target `https://example.test` has a valid cert. Will browsers follow the 301?

**Answer:** Do not expect them to. TLS/certificate validation on the **incoming** hostname must pass before a browser can receive the HTTP redirect. Issue a valid certificate covering the alias as well.

**Question 14.** Requests to `http://app.example.test/.well-known/acme-challenge/token` are redirected to HTTPS and certificate renewal fails. How do you fix it?

**Answer:** Check how your cert manager/CA performs HTTP-01, isolate the challenge location with the right webroot or use a suitable validation method; avoid placing `return` at the `server` level if location exceptions must run.

**Question 15.** The backend returns `302 Location: http://backend.internal:9000/login` behind an HTTPS edge. Where can this be fixed?

**Answer:** Best fixed by configuring the backend's public base URL/trusted proxy properly. For legacy apps, use explicit `proxy_redirect` inside the corresponding proxy location.

## 20. Checklist Before Enabling HTTP→HTTPS Redirects in Production

1. **Map every hop:** browser → CDN → load balancer → edge Nginx → origin → backend; identify the real protocol on each segment.
2. **Pick one redirect owner:** prefer the entry point directly observing public HTTP/HTTPS; avoid conflicting rules across layers.
3. **Define the canonical origin:** HTTPS scheme, valid hostname, public port, path prefix, and queries to preserve.
4. **Separate ports 80/443:** HTTP port 80 emits 301/308; the HTTPS listener serves normally without redirecting to itself.
5. **Never infer public scheme from origin `$scheme`** when TLS already terminated upstream.
6. **Normalize forwarded headers:** edge overwrites XFP/XFH/Host/Port; downstream hops trust only controlled sources with no bypass routes.
7. **Align the backend:** public base URL, trusted proxies/hosts, login callbacks, secure cookies, and redirect logic.
8. **Choose status intentionally:** test with 302/307 first; switch to 301/308 once verified, weighing POST/body and caching.
9. **Verify certificates/SNI:** both the canonical host and any incoming HTTPS aliases need valid TLS.
10. **Verify HSTS:** test short `max-age`; enable `includeSubDomains`/`preload` only after domain-wide readiness checks.
11. **Verify cert issuance/renewal:** ACME HTTP-01 exception location or DNS-01 per operational tooling.
12. **Test every URL pattern:** HTTP→HTTPS, non-looping HTTPS, `www`/non-`www`, query URIs, path prefixes, login URLs, and upstream redirects.
13. **Use `curl` properly:** `-D -`/`-v` for each `Location`, `-L --max-redirs` on safe GETs, `--resolve` to preserve SNI in labs.
14. **Log per hop:** `$scheme`, XFP, Host, `$sent_http_location`, `$upstream_http_location`, request ID, and port.
15. **Protect origin and internal links:** ingress firewall/network policies or mTLS where appropriate; never allow clients to inject forged headers to the origin.
16. **Verify rollback:** permanent redirects, HSTS, and CDN/browser caches can outlive config edits; plan monitoring and recovery.

**Conclusion:** redirecting HTTP to HTTPS is a decision governed by **the protocol the client actually used at the public boundary**, not simply whether origin Nginx received HTTP or HTTPS. Across multiple proxies, redirect at the edge knowing the public scheme, propagate forwarded headers strictly across trusted hops, never construct URLs from untrusted client hostnames, and inspect the entire `Location` chain. This approach prevents loops, keeps URLs and certificates accurate, and ensures applications function safely behind TLS termination.

## References

- [Nginx — ngx_http_rewrite_module: return](https://nginx.org/en/docs/http/ngx_http_rewrite_module.html#return)
- [Nginx — How nginx processes a request](https://nginx.org/en/docs/http/request_processing.html)
- [Nginx — Configuring HTTPS servers](https://nginx.org/en/docs/http/configuring_https_servers.html)
- [Nginx — ngx_http_core_module: variables, absolute_redirect](https://nginx.org/en/docs/http/ngx_http_core_module.html#absolute_redirect)
- [Nginx — ngx_http_proxy_module: proxy_set_header](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_set_header)
- [Nginx — ngx_http_proxy_module: proxy_redirect](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_redirect)
- [Nginx — ngx_http_headers_module: add_header](https://nginx.org/en/docs/http/ngx_http_headers_module.html#add_header)
- [Nginx — WebSocket proxying](https://nginx.org/en/docs/http/websocket.html)
- [RFC 9110 — HTTP Semantics: redirection and methods](https://www.rfc-editor.org/rfc/rfc9110)
- [RFC 6797 — HTTP Strict Transport Security](https://www.rfc-editor.org/rfc/rfc6797)
- [RFC 7239 — Forwarded HTTP Extension](https://www.rfc-editor.org/rfc/rfc7239)
- [RFC 8555 — Automatic Certificate Management Environment (ACME)](https://www.rfc-editor.org/rfc/rfc8555)
