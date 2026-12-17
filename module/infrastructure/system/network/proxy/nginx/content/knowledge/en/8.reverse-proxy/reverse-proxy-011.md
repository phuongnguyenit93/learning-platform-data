# Handling Cookies with `proxy_cookie_domain`, `proxy_cookie_path`, and `proxy_cookie_flags`

In the **Reverse proxy** chapter of the **NETWORK_PROXY_NGINX** module, Nginx commonly stands in front of one or more backends and returns responses under a public domain. A backend may emit a `Set-Cookie` header with `Domain`, `Path`, or security attributes incompatible with the URL the browser visits. Three directives—`proxy_cookie_domain`, `proxy_cookie_path`, and `proxy_cookie_flags`—let Nginx modify these attributes **on `Set-Cookie` headers from an HTTP upstream** before the response reaches the client.

This is a practical skill when deploying virtual hosts, `location`, `upstream`, load balancing, and TLS/HTTPS. It also connects to API login flows, caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting. However, remember the boundary: **modifying cookie attributes does not solve authentication, authorization, CORS, or CSRF on its own**.

For example, the backend returns:

```http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Domain=backend.internal; Path=/internal/; HttpOnly
```

The user is visiting `https://app.example.test/app/login`. The browser should not be told to store a cookie for the internal name `backend.internal`, and path `/internal/` does not match the public `/app/` area. Nginx can rewrite the response to:

```http
Set-Cookie: session=abc123; Domain=app.example.test; Path=/app/; Secure; HttpOnly; SameSite=Lax
```

To achieve that behavior, configure:

```nginx
location /app/ {
    proxy_pass http://backend;

    proxy_cookie_domain backend.internal app.example.test;
    proxy_cookie_path /internal/ /app/;
    proxy_cookie_flags session secure httponly samesite=lax;
}
```

This example assumes the backend actually emits `Domain=backend.internal` and `Path=/internal/`; if an attribute is absent, the rewrite directive for that attribute does not invent it.

After this lesson, learners will be able to:

- Distinguish the request header `Cookie` from the response header `Set-Cookie`.
- Explain the meaning of `Domain`, `Path`, `Secure`, `HttpOnly`, and `SameSite`.
- Configure all three directives for backend cookies, understanding cookie-name matching and rule order.
- Identify limits involving host-only cookies, cookie prefixes, browser policies, and HTTPS.
- Practice using a simulated backend, inspect headers before/after the proxy, and debug cookie storage/sending issues.
- Recognize when to fix the backend rather than trying to handle all cookie behavior at the reverse proxy.

## 1. Where Do Cookies Sit in the Reverse Proxy Flow?

An application can ask the browser to maintain a login session using cookies. Typical flow:

```mermaid
sequenceDiagram
    participant B as Browser
    participant N as Nginx reverse proxy
    participant A as Application backend
    B->>N: GET /app/login
    N->>A: Proxy HTTP request
    A-->>N: Set-Cookie: session=...; Domain=backend.internal; Path=/internal/
    Note over N: Rewrite Domain, Path, and flags if configured
    N-->>B: Set-Cookie: session=...; Domain=app.example.test; Path=/app/; Secure...
    Note over B: Browser evaluates cookie policy
    B->>N: Subsequent request with Cookie: session=... if eligible
    N->>A: Forward request and Cookie to backend when config permits
```

Two distinct headers:

| Header | Direction | Role |
|---|---|---|
| `Set-Cookie` | Backend → Nginx → client | Instructs browser to create/update/delete a cookie with given attributes |
| `Cookie` | Client → Nginx → backend | Sends cookie name/value pairs selected by the browser for the request |

**The three `proxy_cookie_*` directives in this lesson act on `Set-Cookie` responses received from an HTTP upstream via `proxy_pass`.** They do not alter cookie names or values in inbound `Cookie` headers sent from the browser to Nginx, nor do they replace backend session management.

Nginx normally forwards the request header `Cookie` to the upstream unless configured to strip or overwrite it. Modifying inbound request headers is a separate topic requiring great care because applications may rely on multiple cookies.

## 2. Understanding Cookie Attributes Before Configuring

A response can contain:

```http
Set-Cookie: session=abc123; Domain=app.example.test; Path=/app/; Secure; HttpOnly; SameSite=Lax
Set-Cookie: theme=dark; Path=/; SameSite=Lax
```

Each `Set-Cookie` line describes **one individual cookie**; a server can send multiple lines. Never merge them into one comma-separated line: `Expires` attributes can also contain commas.

| Component | Primary Meaning | Risk When Misconfigured |
|---|---|---|
| `session=abc123` | Cookie name and value | Backend cannot identify session or leaks sensitive data in value |
| `Domain` | Host/domain scope allowed to receive cookie | Cookie rejected or sent to more subdomains than intended |
| `Path` | URL path scope for sending cookie | Valid app requests omit cookie, or cookie is sent too broadly |
| `Secure` | Only send cookie over channels the browser considers secure, typically HTTPS | Session cookie may be transmitted over HTTP if omitted without other safeguards |
| `HttpOnly` | Restricts access via JavaScript such as `document.cookie` | Sensitive cookies easily read by scripts when flag is missing |
| `SameSite=Strict` | Strongly restricts sending cookie in cross-site contexts | Some cross-site login/navigation flows break |
| `SameSite=Lax` | Allows certain top-level cross-site navigations while restricting many other cross-site requests | May not suit iframe or cross-site API flows |
| `SameSite=None` | Allows sending in cross-site contexts when other conditions hold | Modern browsers generally require `Secure` alongside it |

### 2.1. `Domain` Is Constrained by the Responding Hostname

Suppose a user receives a response from `https://app.example.test`. A cookie with `Domain=app.example.test` is typically valid; a cookie with `Domain=backend.internal` is rejected by the browser because it does not belong to the host that sent the response.

A cookie with `Domain=example.test` has broader scope, covering eligible subdomains. That may be needed for shared logins, yet widens blast radius if another subdomain is compromised.

Unrelated domains or public suffixes like `com` cannot be used to "share cookies across every site": browsers enforce Domain acceptance rules.

### 2.2. Cookies Without `Domain` Are Host-Only

If the backend returns:

```http
Set-Cookie: session=abc123; Path=/; HttpOnly
```

the browser usually stores a **host-only** cookie bound strictly to the exact hostname that served the response. This is generally more restrictive than setting `Domain` across all subdomains.

Key takeaway: `proxy_cookie_domain` **replaces an existing `Domain` value**; it is not a general-purpose tool to add `Domain` to cookies lacking it or strip `Domain` to make a cookie host-only. If you want host-only cookies, prefer updating the backend not to emit `Domain`.

### 2.3. `Path` Is Cookie Transmission Scope, Not Authorization

A cookie with `Path=/app/` is sent by the browser for URLs matching that path under cookie-path rules, and normally omitted for `/admin/` or `/api/` outside that scope.

`Path` is not a reliable security boundary between applications on the same origin. Sensitive resources still require session validation and authorization on the backend.

Additionally, `Path=/api` and `Path=/api/` can have different scopes. Do not arbitrarily add or omit trailing slashes when the proxy rewrites URIs.

### 2.4. Security Flags Do Not Replace Each Other

`Secure` restricts transport, `HttpOnly` blocks JavaScript reads, and `SameSite` constrains cross-site transmission. None of these flags encrypts the cookie payload, provides complete CSRF protection, or replaces access checks.

In real HTTPS deployments, combine them with valid TLS, authentication/authorization, and proper session policies. With `SameSite=None`, most browsers reject cookies lacking `Secure`. Some localhost environments have special exemptions for `Secure` cookies; never treat those as Internet deployment norms.

## 3. `proxy_cookie_domain`: Rewriting the `Domain` Attribute

Provided by the HTTP proxy module, with syntax:

```nginx
proxy_cookie_domain off;
proxy_cookie_domain domain replacement;
```

Common contexts: `http`, HTTP `server`, and `location`. Default is `off`, meaning `Domain` from upstream is not rewritten by this directive.

Example:

```nginx
location /app/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_cookie_domain backend.internal app.example.test;
}
```

If upstream returns:

```http
Set-Cookie: session=abc; Domain=backend.internal; Path=/
```

the response through Nginx can contain:

```http
Set-Cookie: session=abc; Domain=app.example.test; Path=/
```

Only `Domain` changes at this step; cookie name/value, `Path`, and other flags stay unchanged unless modified by another directive.

### 3.1. What Problem Does Domain Rewriting Solve?

Suppose a backend serves `http://backend.internal:9000` while the public URL is `https://app.example.test`. The backend application is configured to emit `Domain=backend.internal`. Browsers receiving a response from `app.example.test` reject `backend.internal` as invalid for that origin. Nginx rewrites the domain to the public name:

```nginx
proxy_cookie_domain backend.internal app.example.test;
```

The intended result is that the browser accepts the public-host-aligned Domain, **provided** all other cookie policies are satisfied.

### 3.2. Cookie `Domain` Contains Neither Scheme Nor Port

**Valid:**

```nginx
proxy_cookie_domain backend.internal app.example.test;
```

**Invalid for Cookie `Domain`:**

```nginx
# Do not put URL schemes or ports as cookie Domain:
# proxy_cookie_domain http://backend.internal:9000 https://app.example.test;
```

Cookie `Domain` is never written as `https://app.example.test:443`. Scheme and port belong to URLs/connections, not the `Domain` attribute.

### 3.3. Domain Rules Support Variables and Regex

Beyond literal strings, the directive supports variables in replacements and regex matching on domains using `~` or `~*`. These fit multi-hostname setups, yet must be designed never to emit a `Domain` outside the public host.

Example with a variable:

```nginx
proxy_cookie_domain backend.internal $host;
```

Syntactically, `$host` works as a replacement. However, **do not apply it blindly to unconstrained client `Host` values**, especially on multi-domain servers or default virtual hosts: the resulting `Domain` could be unintended. Fixed public names or controlled mappings are easier to test safely.

When multiple `proxy_cookie_domain` rules exist, Nginx applies the **first matching rule** to the response `Domain`. Place specific rules before general ones and test actual backend variations.

### 3.4. When `Domain` Rewriting Cannot Help

- Backend **omits `Domain`**: a host-only cookie is stored for the host the client sees; there is no `Domain` to rewrite.
- Backend sends a `Domain` not matching the rule's `domain` parameter: nothing changes.
- Replacement mismatches the public hostname: the browser still rejects it.
- Backend or Nginx emits a `__Host-...` cookie with a `Domain` attribute: `__Host-` cookies must **have no `Domain`**; changing `Domain` to another value still violates the prefix specification.

## 4. `proxy_cookie_path`: Rewriting the `Path` Attribute

Syntax:

```nginx
proxy_cookie_path off;
proxy_cookie_path path replacement;
```

Common contexts: `http`, HTTP `server`, and `location`. Default is `off`.

For example, the backend application sits at `/internal/` while the public reverse proxy mounts it under `/app/`:

```nginx
location /app/ {
    proxy_pass http://backend;
    proxy_cookie_path /internal/ /app/;
}
```

Backend returns:

```http
Set-Cookie: session=abc; Path=/internal/; HttpOnly
```

Client receives:

```http
Set-Cookie: session=abc; Path=/app/; HttpOnly
```

The browser uses the updated path when deciding whether to send the cookie on follow-up requests.

### 4.1. Path Rewriting Is Independent of Upstream Request URI Mapping

These two directives do **two different jobs**:

```nginx
location /app/ {
    proxy_pass http://backend/internal/;
    proxy_cookie_path /internal/ /app/;
}
```

- `proxy_pass http://backend/internal/;` with a URI part replaces the `/app/` request prefix with `/internal/` in standard prefix proxying.
- `proxy_cookie_path /internal/ /app/;` replaces the **cookie `Path` attribute in responses**.

Nginx does not automatically infer that cookie paths must change merely because request URIs were rewritten. Whenever public and backend paths differ, align both routing and cookie policy explicitly.

Example flow:

```text
Client:  GET /app/profile
Nginx:   proxy_pass .../internal/  → Backend receives /internal/profile
Backend: Set-Cookie: sid=abc; Path=/internal/
Nginx:   proxy_cookie_path ...      → Client receives Path=/app/
```

Special `proxy_pass` configurations using regex, variables, or `rewrite ... break` have distinct URI rules; do not assume prefix replacement applies everywhere.

### 4.2. Do Not Use `Path` to Fix a `Domain` Problem

If the browser rejects a cookie due to `Domain=backend.internal`, rewriting `Path` alone will not make it valid. Conversely, fixing `Domain` while keeping a wrong `Path` lets the browser store the cookie yet omit it when visiting `/app/`.

You may need **both `proxy_cookie_domain` and `proxy_cookie_path`** in the same location.

### 4.3. Like `Domain`, `Path` Requires an Input Attribute

If the backend omits `Path`, `proxy_cookie_path` does not add a default `Path`. Browsers fall back to cookie default-path computation, which may diverge from app expectations.

To emit an explicit `Path=/` on cookies lacking `Path`, fix how the backend sets cookies. For `__Host-` cookies, `Path=/` is strictly mandatory.

### 4.4. Regex and Rule Precedence

`proxy_cookie_path` also supports regular expressions starting with `~` or `~*` and variables/captures in replacements. Complex rules require testing diverse input paths—especially trailing slashes, casing, and escaping.

When multiple rules are declared, **the first matching rule** applies. Cookies with different paths can still coexist; browsers can keep multiple same-named cookies if their `Domain`/`Path` differ.

## 5. `proxy_cookie_flags`: Adding, Modifying, or Removing Cookie Flags

General syntax:

```nginx
proxy_cookie_flags off;
proxy_cookie_flags cookie flags ...;
```

Context: `http`, HTTP `server`, `location`. This directive was introduced in **Nginx 1.19.3** in the corresponding Nginx branch; verify support on older builds before copying configuration.

Example:

```nginx
location /app/ {
    proxy_pass http://backend;

    proxy_cookie_flags session secure httponly samesite=lax;
}
```

When upstream returns a cookie named `session`, Nginx adds or updates attributes to include `Secure`, `HttpOnly`, and `SameSite=Lax`.

### 5.1. Common Flags

| Flag | Effect on `Set-Cookie` | When to Consider |
|---|---|---|
| `secure` | Enables `Secure` | Session/auth cookies served over HTTPS |
| `httponly` | Enables `HttpOnly` | Session cookies not meant for JavaScript reads |
| `samesite=strict` | Sets `SameSite=Strict` | Strong restriction on cross-site sending |
| `samesite=lax` | Sets `SameSite=Lax` | Normal web flows balancing usability and protection |
| `samesite=none` | Sets `SameSite=None` | Cross-site flows needing cookies; must pair with `Secure` |
| `nosecure` | Removes `Secure` | Only when strictly required and after risk review |
| `nohttponly` | Removes `HttpOnly` | When JavaScript must read cookie, after risk review |
| `nosamesite` | Removes `SameSite` | When relying on app/browser default behavior |

Negating flags alter security policy; never use them merely to "make a cookie show up" when the true cause is wrong `Domain`/`Path` or broken HTTPS.

### 5.2. Selecting Cookies by Name

`proxy_cookie_flags` takes a literal cookie name or a regex matching cookie names. Example:

```nginx
proxy_cookie_flags session secure httponly samesite=lax;
proxy_cookie_flags ~^auth_ secure httponly samesite=strict;
```

- A cookie named `session` receives the first flag set.
- Cookies whose names start with `auth_` receive the second set if no earlier rule matched.
- Other cookies remain untouched by these two rules.

When multiple rules match the same cookie, Nginx applies **the first matching rule**. Place specific rules ahead of broad regexes. Test responses carrying multiple `Set-Cookie` headers to verify which cookies change.

### 5.3. `SameSite=None` Must Pair with Proper Protections

A setup for cookies inside iframes or cross-site APIs might require:

```nginx
proxy_cookie_flags cross_site_session secure httponly samesite=none;
```

Yet cross-site cookies still depend on:

- Responses evaluated by the browser as coming from an appropriate secure context, typically HTTPS.
- Browser third-party cookie blocking policies; `SameSite=None` does not guarantee storage/transmission.
- Cross-origin `fetch`/XHR requests requiring credentials enabled on the client and matching CORS on the server. Cookie flags alone cannot bypass CORS.
- Backend CSRF validation or equivalent protections whenever cookies travel in cross-site requests.

CORS distinguishes **origins** (scheme/host/port), whereas SameSite relies on the browser's **site** concept. The two models relate but are not identical.

### 5.4. Not Every Cookie Should Share the Same Flags

For example, a `session` cookie needs `HttpOnly`, while a `theme` cookie intentionally read by frontend JavaScript cannot have `HttpOnly`. A `csrf_token` cookie also depends on the app's CSRF design: sometimes JS must read a token, sometimes not.

Never write a catch-all regex toggling flags on every cookie without inventorying what each cookie does.

## 6. Combining All Three Directives in a Reverse Proxy

Suppose:

- Public site: `https://app.example.test/app/`.
- Internal backend: `http://127.0.0.1:9000/internal/`.
- Backend returns `Set-Cookie: session=abc; Domain=backend.internal; Path=/internal/; HttpOnly`.
- Goal: cookie must be accepted on the public host, sent for `/app/`, and carry baseline protection flags.

Illustrative configuration:

```nginx
http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    server {
        listen 443 ssl;
        server_name app.example.test;

        ssl_certificate /etc/nginx/tls/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/private.key;

        location /app/ {
            proxy_pass http://app_backend/internal/;

            proxy_set_header Host $host;
            proxy_set_header X-Forwarded-Proto $scheme;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;

            proxy_cookie_domain backend.internal app.example.test;
            proxy_cookie_path /internal/ /app/;
            proxy_cookie_flags session secure httponly samesite=lax;
        }
    }
}
```

Here the directives sit in an **HTTP `location`** where `proxy_pass` performs reverse proxying. Real backends, DNS/network connectivity, and valid certificates/keys are required; the snippet does not provision them.

Walkthrough:

1. Client requests `/app/login` on the public host.
2. Nginx maps the URI to backend `/internal/login` under normal prefix replacement.
3. Backend issues a cookie using its internal domain/path.
4. Nginx updates `Domain` to `app.example.test`, `Path` to `/app/`, and enables flags on cookie `session`.
5. Browser evaluates the response against its cookie rules and decides whether to store or reject it.
6. On the next matching request, the browser sends `Cookie: session=abc`; the backend still validates that session.

**Important:** Browsers only send cookies when URL, cookie policy, and session state match; Nginx cannot guarantee a browser sends cookies simply because attributes were added.

## 7. Scope, Inheritance, and Multiple Rules

All three directives can be placed in `http`, `server`, or `location`. Example:

```nginx
http {
    proxy_cookie_flags session secure httponly samesite=lax;

    server {
        listen 8080;

        location /app/ {
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Normally, flag policies at `http` are inherited down into `server`/`location` provided child levels do not declare overriding `proxy_cookie_flags`.

### 7.1. Inheritance Does Not Automatically Merge Rules

For `proxy_cookie_domain`, `proxy_cookie_path`, and `proxy_cookie_flags`, parent-level rules are generally inherited only when **no directive of the same group exists at the current level**. Example:

```nginx
http {
    proxy_cookie_flags session secure httponly samesite=lax;

    server {
        listen 8080;

        location /special/ {
            proxy_cookie_flags theme secure samesite=none;
            proxy_pass http://127.0.0.1:9000;
        }
    }
}
```

Do not assume the `session` policy in `http` merges with the `theme` rule in `location /special/`. Redeclare every needed rule at the child level when consistent behavior is required.

### 7.2. What Does `off` Mean in These Directives?

`off` disables rewriting **for that directive group** at that level and cancels inheritance:

```nginx
location /legacy/ {
    proxy_cookie_domain off;
    proxy_cookie_path off;
    proxy_cookie_flags off;

    proxy_pass http://127.0.0.1:9000;
}
```

This **does not remove** `Domain`, `Path`, `Secure`, `HttpOnly`, or `SameSite` attributes sent by the upstream. It simply stops Nginx from applying its own cookie rewrite rules in this location.

Never confuse `proxy_cookie_flags off;` with `proxy_cookie_flags session nosecure nohttponly nosamesite;`. The former stops modifying flags; the latter actively strips flags from matching cookies, potentially weakening security.

### 7.3. Rule Priority When Multiple Declarations Exist

Example backend with multiple Domains/Paths or cookie names:

```nginx
location / {
    proxy_pass http://backend;

    proxy_cookie_domain special.backend.internal special.example.test;
    proxy_cookie_domain backend.internal app.example.test;

    proxy_cookie_path /internal/admin/ /admin/;
    proxy_cookie_path /internal/ /app/;

    proxy_cookie_flags session secure httponly samesite=lax;
    proxy_cookie_flags ~^auth_ secure httponly samesite=strict;
}
```

Put specific rules ahead of general rules. Nginx applies the first matching rule in each directive group. Real deployments should verify string/regex matching against actual backend paths.

## 8. Cookie Prefixes and Limits That Must Be Fixed at the Backend

Some browsers enforce stricter requirements based on cookie name prefixes.

| Prefix | Common Requirements | Implication When Proxying |
|---|---|---|
| `__Secure-` | Cookie set from an eligible HTTPS origin and has `Secure` | Requires valid TLS and `Secure` flag |
| `__Host-` | Has `Secure`, `Path=/`, **no `Domain`**, and from an eligible HTTPS origin | Cannot be fixed solely by replacing `Domain` if the backend emitted `Domain` |
| `__Http-` / `__Host-Http-` | Additional prefix rules regarding `HttpOnly` in supporting environments | Verify browser support and matching policy |

If the application returns:

```http
Set-Cookie: __Host-session=abc; Domain=backend.internal; Path=/internal/; Secure
```

then the cookie violates `__Host-`. Rewriting `Domain` to `app.example.test` still **does not remove the `Domain` attribute**, and `Path` must equal `/`. The reliable fix is updating the backend to emit:

```http
Set-Cookie: __Host-session=abc; Path=/; Secure; HttpOnly; SameSite=Lax
```

Do not rely on the reverse proxy to patch cookies whose names or semantics conflict with browser prefix validation.

## 9. Security Model When Nginx Sits Behind Another TLS Proxy

Nginx does not always terminate HTTPS directly. Example:

```text
Browser --HTTPS--> Cloud load balancer --HTTP--> Nginx --HTTP--> Backend
```

Here `$scheme` seen by Nginx may be `http` despite the client's public HTTPS URL. If the backend checks `X-Forwarded-Proto` to decide `Secure` or redirect URLs, the system needs a **trust rule for headers from upstream proxies**.

Never treat an `X-Forwarded-Proto` sent by arbitrary clients as truth. Trusted proxies must overwrite or normalize forwarding headers, and backends must trust only controlled hops.

With `proxy_cookie_flags session secure ...;`, Nginx can add `Secure` to `Set-Cookie` even when Nginx → backend or load balancer → Nginx uses HTTP. The browser evaluates cookies based on **the response it receives over the public connection**, while internal-hop transport security must still be managed separately.

## 10. Self-Contained Lab: Comparing `Set-Cookie` Before and After Nginx

This lab uses **two HTTP server blocks inside one Nginx instance**:

- Simulated backend listening on `127.0.0.1:18081` intentionally emitting cookies with internal Domain/Path.
- Reverse proxy listening on `127.0.0.1:18080`, calling the mock backend and rewriting all three cookie attributes.

This lab is solely for **observing response headers** over HTTP loopback. It does not prove a browser stores `Secure` cookies on a plain HTTP public site. To test real browser storage/sending, run over HTTPS with a matching hostname.

### 10.1. Sample Nginx Configuration File

```nginx
worker_processes 1;

events {
    worker_connections 512;
}

http {
    upstream mock_backend {
        server 127.0.0.1:18081;
    }

    # Simulated backend: intentionally emits unsuitable cookie attributes.
    server {
        listen 127.0.0.1:18081;
        server_name backend.internal;
        default_type text/plain;

        location / {
            add_header Set-Cookie
                "session=abc123; Domain=backend.internal; Path=/internal/; HttpOnly"
                always;
            add_header Set-Cookie
                "theme=dark; Path=/; SameSite=Strict"
                always;
            return 200 "mock backend\n";
        }
    }

    # Simulated public reverse proxy.
    server {
        listen 127.0.0.1:18080;
        server_name app.example.test;

        location /app/ {
            proxy_pass http://mock_backend;

            proxy_cookie_domain backend.internal app.example.test;
            proxy_cookie_path /internal/ /app/;
            proxy_cookie_flags session secure httponly samesite=lax;
        }

        location / {
            return 404;
        }
    }
}
```

This is a **complete** config for an isolated test instance (not a snippet to include inside an existing `http` block). Avoid loading it into production or another Nginx instance already using ports 18080/18081.

### 10.2. Validating and Running the Proper Instance

Assuming the file is saved at `/opt/lab/nginx-cookie.conf`:

```bash
nginx -t -c /opt/lab/nginx-cookie.conf
```

`nginx -t` validates config without **starting Nginx**. Launch a dedicated test instance with this file, using separate prefix/PID/log paths if another Nginx runs on the host. Once the test instance has started with valid config, run the HTTP commands below.

Test the backend directly:

```bash
curl -i --noproxy '*' http://127.0.0.1:18081/
```

Expected: two `Set-Cookie` lines, where `session` still shows `Domain=backend.internal` and `Path=/internal/`.

Test through the proxy using the simulated hostname:

```bash
curl -i --noproxy '*' \
  --resolve app.example.test:18080:127.0.0.1 \
  http://app.example.test:18080/app/login
```

Expected output:

```http
HTTP/1.1 200 OK
Set-Cookie: session=abc123; Domain=app.example.test; Path=/app/; HttpOnly; Secure; SameSite=Lax
Set-Cookie: theme=dark; Path=/; SameSite=Strict

mock backend
```

**Attribute ordering and capitalization may vary** across versions. Verify the presence/absence and values of each attribute, and the difference between `session` and `theme`.

When running over real HTTPS with valid certificates/hostnames, you can test further with a browser cookie jar. Never treat `curl -i` as testing browser cookie policy: it only displays headers returned by the server.

### 10.3. Lab Verification Matrix

| Check | Expected | What Is Proven |
|---|---|---|
| Direct backend port 18081 | `session` has internal Domain and Path | Raw upstream output |
| Proxy port 18080 | `session` Domain is `app.example.test` | `proxy_cookie_domain` works |
| Proxy port 18080 | `session` Path is `/app/` | `proxy_cookie_path` works |
| Proxy port 18080 | `session` has Secure/HttpOnly/SameSite=Lax | `proxy_cookie_flags` works |
| Proxy port 18080 | `theme` keeps Path=/ and SameSite=Strict | Name-scoped rule leaves `theme` untouched |
| `/other` on proxy | 404 | Only `/app/` is proxied in this example |

### 10.4. Experimenting by Removing One Directive at a Time

In the lab environment only, remove or disable one directive at a time and re-test:

1. Remove `proxy_cookie_domain`: `session` Domain remains `backend.internal`.
2. Remove `proxy_cookie_path`: Path remains `/internal/`.
3. Remove `proxy_cookie_flags`: Nginx stops adding the specified flags, while flags already sent by the backend such as `HttpOnly` remain.

These tests isolate each directive's exact effect regardless of whether a browser stores cookies over test HTTP.

## 11. Common Cookie Rewriting Errors

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Response has `Set-Cookie` yet browser does not save it | Invalid Domain, `SameSite=None` without `Secure`, third-party policy, HTTP vs. HTTPS, or invalid prefix | Browser DevTools → Network/Cookies rejection reasons |
| Cookie saved yet not sent to `/app/profile` | Path does not cover `/app/`, wrong Domain/Host, or Secure/SameSite mismatch | Inspect outbound `Cookie` header and stored cookie attributes |
| `proxy_cookie_domain` does nothing | Backend omitted `Domain` or value mismatches rule | Compare upstream `Set-Cookie` vs. proxied response |
| `proxy_cookie_path` does nothing | Backend omitted `Path` or rule mismatches | Inspect raw `Set-Cookie` and check trailing `/` |
| `proxy_cookie_flags` gives `unknown directive` | Nginx too old or binary lacks feature | Run `nginx -v`, `nginx -V`, check version docs |
| `__Host-` cookie rejected by browser | Has `Domain`, lacks `Secure`, or `Path` is not `/` | Inspect full `Set-Cookie` and fix backend emission |
| Login cookie fails behind HTTPS offload | Backend misinfers scheme/host, wrong `Secure`/`SameSite`, or wrong redirect | Inspect forwarded headers across trusted hops |
| One cookie rewritten, another unchanged | Rule matches only specific cookie name or earlier rule took precedence | Inspect all `Set-Cookie` headers and rule order |
| Duplicate cookie names, flaky login state | Multiple cookies with same name but different Domain/Path, inconsistent backend handling | DevTools Application/Cookies, check inbound `Cookie` |
| Cookie appears in Network tab yet JS cannot read it | Has `HttpOnly` | Usually intentional security behavior |
| Cross-origin cookie not sent | `fetch` omits credentials, CORS, `SameSite`/`Secure`, or third-party policy | Inspect request, response, and browser console |
| Backend returns 502/504 | Upstream/timeout failure, unrelated to Domain/Path | Check Nginx error log, backend status, and `proxy_pass` |

### 11.1. Distinguishing Headers Sent by Nginx from Cookies Accepted by the Browser

There are three separate steps:

1. Nginx receives and (optionally) rewrites `Set-Cookie`.
2. The browser decides whether to **accept and store** the cookie or reject it.
3. The browser decides which cookies to **send** on each follow-up request.

`curl -i` verifies Step 1; browser DevTools inspect Steps 2 and 3. If the header is already rewritten properly yet the browser rejects it, check rejection reasons in browser DevTools instead of tweaking Nginx rules blindly.

### 11.2. Errors Not Caused by Cookie Rewriting

If `proxy_pass` is wrong and Nginx returns 502, investigate backend connectivity, ports, DNS, and timeouts. If HTTPS fails at the TLS handshake, the client never even receives `Set-Cookie`; fix certificates, SNI, or listeners first.

If the server sends a 301 to another hostname, cookies may apply to the old or new hostname depending on which response set them; trace the full redirect chain rather than only the final URL.

## 12. Validating Configuration and Controlled Logging

### 12.1. Verifying Binary and Modules

```bash
nginx -v 2>&1
nginx -V 2>&1
nginx -t
```

`proxy_cookie_domain`, `proxy_cookie_path`, and `proxy_cookie_flags` belong to the HTTP proxy module; availability and exact syntax depend on version. If `nginx -t` reports `unknown directive "proxy_cookie_flags"`, check the version and exact binary used by the running service.

`nginx -V` shows build options, not runtime config or responses. When the service uses a non-default config file, inspect `-c`/`-p` flags or container entrypoint args.

### 12.2. Checking the Effective `location` Scope

Directives inside `location /app/` do not apply to responses served through `location /api/`. Nginx can jump locations after `rewrite ... last`, `try_files`, `error_page`, or internal redirects. When the final handler differs from the initial route, check which handler/proxy actually applies cookie policies.

Use `nginx -T` to review included files and effective configuration, keeping in mind output may expose sensitive data.

### 12.3. Avoid Logging Live Session Cookie Values Carelessly

Standard access logs record URIs and statuses. Logging full `Cookie` or `Set-Cookie` headers can leak session tokens and user data. When troubleshooting, prefer:

- Using dummy cookies in a test environment.
- Inspecting response headers locally with `curl -i` or DevTools.
- Redacting session values before sharing logs/screenshots.
- Enabling detailed header logging only with clear scope, restricted permissions, and short retention.

`$upstream_http_set_cookie` and `$sent_http_set_cookie` can help in isolated debugging, yet multiple `Set-Cookie` headers and security rules make them unsuitable for default production logs. Inspecting raw headers on both upstream and proxy directly is clearer.

### 12.4. Step-by-Step Cookie Troubleshooting Workflow

1. Record the public URL including **scheme, host, path**, and HTTP method.
2. Capture raw `Set-Cookie` from the backend using a safe internal check.
3. Compare `Set-Cookie` through Nginx after rewrite directives apply.
4. Confirm Domain/Path/flag rules match the exact cookie name and effective location.
5. Check whether the browser **stored** the cookie; if not, read the rejection reason.
6. Request an authenticated route and verify whether the browser sends the `Cookie` request header.
7. If `Cookie` is sent yet the backend treats the user as logged out, check session store, signing keys, load balancing, or backend auth config.
8. Validate every edit with `nginx -t`, reload the right instance, and retest before rolling out broadly.

## 13. Cookies, Caching, and Load Balancing

In multi-backend setups, cookies often carry session identifiers, yet **cookie rewriting does not provide session affinity** or share sessions across servers.

Example:

```nginx
upstream app_backend {
    server 127.0.0.1:9001;
    server 127.0.0.1:9002;
}
```

Nginx balances requests across both backends per its configured policy. If sessions live only in backend A's local memory, the next request routed to backend B can appear logged out even with perfect cookie Domain/Path/flags. Consider a shared session store, stateless tokens, or an appropriate supported session-persistence mechanism.

With HTTP caching, user-scoped data or responses carrying `Set-Cookie` must be handled carefully. Nginx HTTP proxy cache normally skips caching responses containing `Set-Cookie`, yet directives like `proxy_ignore_headers` can alter that behavior. Never force-cache personalized responses simply because `Secure`/`HttpOnly` are set; cookie flags do not make private data safe to share from cache.

## 14. Relation to WebSocket and gRPC

WebSocket starts with an HTTP handshake before upgrading to a bidirectional connection. Cookies can be sent during the handshake if permitted by the browser. The cookie rewrite directives here act on **`Set-Cookie` responses from HTTP upstreams under HTTP proxying**; they are not tools for altering WebSocket frames after the upgrade.

For gRPC, Nginx uses a different protocol and proxy directive (`grpc_pass`). Never assume `proxy_cookie_*` directives apply to gRPC responses the way they apply to `proxy_pass`. Managing gRPC metadata/sessions requires evaluating the protocol, client, and module support specifically.

Cookie policies are enforced by browsers based on the URL/protocol the browser sees, not merely the TCP setup between Nginx and the backend.

## 15. Practice Exercises

### Exercise 1. Choosing the Right Directives

Backend returns:

```http
Set-Cookie: sid=xyz; Domain=api.internal; Path=/v1/; HttpOnly
```

Public URL is `https://gateway.example.test/api/`. To rewrite Domain to `gateway.example.test`, Path to `/api/`, and add `Secure` and `SameSite=Lax`, what configuration is needed?

**Answer:**

```nginx
proxy_cookie_domain api.internal gateway.example.test;
proxy_cookie_path /v1/ /api/;
proxy_cookie_flags sid secure httponly samesite=lax;
```

Place these directives in the appropriate HTTP proxy context and confirm the real backend headers match the expected input values.

### Exercise 2. Host-Only Cookie

Backend returns:

```http
Set-Cookie: sid=xyz; Path=/; Secure; HttpOnly
```

**Question:** Should you add `proxy_cookie_domain internal.example public.example.test;` so the cookie is stored on the public host?

**Answer:** No need. The backend emitted no `Domain`, so the browser applies host-only storage for the response host it sees. A domain-rewriting directive has no input attribute to modify.

### Exercise 3. `SameSite=None`

```nginx
proxy_cookie_flags session httponly samesite=none;
```

**Question:** Why might the browser still reject the cookie despite the header appearing?

**Answer:** Modern browsers require `SameSite=None` to pair with `Secure` over HTTPS; third-party cookie blocking and cross-origin CORS/credentials requirements can also apply.

### Exercise 4. `Path` Scope

The backend emits `Path=/internal/` while users visit `/app/profile` through the reverse proxy. The cookie is saved, yet subsequent requests lack `Cookie`. What should you check?

**Answer:** Compare the request URL with the stored `Path`, inspect `proxy_cookie_path /internal/ /app/;`, and verify Domain, Secure, SameSite, and the effective location.

### Exercise 5. Cookie with `__Host-` Prefix

Backend returns:

```http
Set-Cookie: __Host-sid=abc; Domain=backend.internal; Path=/internal/; Secure; HttpOnly
```

**Question:** Are `proxy_cookie_domain` and `proxy_cookie_path` sufficient to make the cookie valid?

**Answer:** No. A `__Host-` cookie must have no `Domain`, must have `Path=/`, and must have `Secure` over eligible HTTPS. Update the backend to emit a compliant cookie.

### Exercise 6. Does `off` Remove Flags?

**Question:** If upstream returns `Set-Cookie: session=abc; Secure; HttpOnly`, does setting `proxy_cookie_flags off;` strip both flags?

**Answer:** No. `off` stops Nginx flag-rewriting rules without removing flags sent by the upstream. Negating flags actively remove attributes, though security risks must be assessed first.

### Exercise 7. Two Cookies with the Same Name

**Question:** Can a browser hold both `sid` with `Path=/` and `sid` with `Path=/app/`?

**Answer:** Yes. Cookie identity depends on name, Domain/host, and Path. If multiple same-named cookies are sent in one request, backends must handle them carefully; careless path rewriting can produce confusing states.

### Exercise 8. Cookies and Load Balancing

**Question:** Why can login state still fail after fixing Domain, Path, and flags when running two backends?

**Answer:** Backends may store sessions in local memory while requests balance across instances. Check session storage, signing keys, stateless tokens, or proper session persistence. These three directives do not provide session affinity.

## 16. Deployment Checklist

Before completing a cookie change on a reverse proxy, verify:

1. **Source:** which backend emits `Set-Cookie`, on which endpoint, and inside which `location`?
2. **Public host:** does the new `Domain` match the hostname browsers actually visit?
3. **Path:** does the rewritten path match public routes with accurate trailing `/`?
4. **Cookie name:** does `proxy_cookie_flags` target the intended cookie rather than an overly broad regex?
5. **TLS:** does the public connection use valid HTTPS? If `SameSite=None`, are `Secure` and browser conditions met?
6. **Host-only/prefix:** is the cookie `__Host-` or `__Secure-`, requiring backend-side fixes?
7. **Inheritance:** are `http`/`server` rules overridden by a same-group directive in `location`?
8. **Multiple `Set-Cookie` headers:** is each cookie handled properly? Are user cookies prevented from unintended caching?
9. **Testing:** have upstream and proxied headers been compared, and did the browser store and send the cookie on subsequent requests?
10. **Backend:** do session validation, CORS, CSRF, auth, and load balancing all behave properly?
11. **Security:** are tokens/cookies kept out of logs and external dumps?
12. **Rollout:** did `nginx -t` pass, did the right instance reload, and were responses and login flows retested?

## 17. Summary

`proxy_cookie_domain` rewrites the **`Domain` attribute**, `proxy_cookie_path` rewrites the **`Path` attribute**, and `proxy_cookie_flags` sets or removes **cookie flags** sent by an HTTP backend through Nginx. Together, these three directives keep `Set-Cookie` aligned with public URLs behind a reverse proxy without needing immediate changes in every backend.

They operate on **response headers** and follow Nginx context, rule ordering, and inheritance semantics. When cookies still fail, inspect browser policies, TLS, Host/Path, CORS, session storage, and backend logic. Properly rewriting cookie headers is one piece of reliable authentication, never a substitute for authentication or authorization.

## References

- [NGINX — ngx_http_proxy_module: proxy_cookie_domain](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_domain)
- [NGINX — ngx_http_proxy_module: proxy_cookie_path](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_path)
- [NGINX — ngx_http_proxy_module: proxy_cookie_flags](https://nginx.org/en/docs/http/ngx_http_proxy_module.html#proxy_cookie_flags)
- [MDN — Set-Cookie header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Headers/Set-Cookie)
- [MDN — Using HTTP cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Cookies)
