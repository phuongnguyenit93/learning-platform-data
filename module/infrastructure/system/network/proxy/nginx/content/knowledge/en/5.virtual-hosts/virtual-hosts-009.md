# Redirecting Primary Domain, www, and Alternate Domains

## 1. Problem and objectives

A web application often has multiple addresses leading to the same service:

- `example.com` — the apex (root) domain, chosen as the **primary domain**.
- `www.example.com` — variant with the `www` prefix.
- `example.net`, `www.example.net` — **alternate domains**, possibly legacy domains or other brand domains.
- Both `http://` and `https://` variants of these addresses.

If all addresses serve identical content without a unified rule, users can encounter inconsistent cookies or login sessions across hosts, fragmented links, uneven security policies, and harder traffic tracking. With Nginx, a standard practice is choosing a **canonical host** and redirecting all non-target hosts and HTTP traffic to one standard URL using the appropriate redirect status code.

This lesson belongs to the **Virtual host** chapter of the **NETWORK_PROXY_NGINX** module. The module practices deploying Nginx as a web server and reverse proxy with `server`, `location`, `upstream`, load balancing, and TLS/HTTPS; these principles also apply when apps use caching, WebSocket, gRPC, access control, rate limiting, logging, and backend troubleshooting.

After this lesson, readers will be able to:

1. Choose a primary domain with or without `www` and diagram a single-hop redirect flow.
2. Distinguish the roles of DNS, TLS certificates, virtual host selection, and HTTP 3xx responses.
3. Write Nginx configs redirecting HTTP to HTTPS, and `www` plus alternate domains to the primary host, while preserving paths/query strings when needed.
4. Understand when to use 301/302/307/308; avoid redirect loops or unintentionally mutating request methods.
5. Verify results with `nginx -t`, `curl`, and logs; pinpoint issues at proxy, CDN, or application layers.

## 2. Set clear redirect targets before configuring

In this lesson, the **canonical URL** convention is `https://example.com`, without `www`. This is a choice for the example; **there is no technical rule forcing every website to drop `www`**. You may choose `https://www.example.com` if that is the established URL, dictated by DNS/CDN/cookie constraints, or decided by the product team.

Target matrix:

| User-entered URL | Desired outcome | Reason |
|---|---|---|
| `http://example.com/about?lang=vi` | `https://example.com/about?lang=vi` | Upgrade to HTTPS, keep path/query |
| `http://www.example.com/about?lang=vi` | `https://example.com/about?lang=vi` | Upgrade to HTTPS and strip `www` simultaneously |
| `https://www.example.com/about?lang=vi` | `https://example.com/about?lang=vi` | Strip `www` |
| `http://example.net/about?lang=vi` | `https://example.com/about?lang=vi` | Move alternate domain to primary host |
| `https://example.net/about?lang=vi` | `https://example.com/about?lang=vi` | Redirect alternate domain over HTTPS |
| `https://example.com/about?lang=vi` | **200 / handled by app**, no host redirect | Already on canonical domain and protocol |

Visualizing the flow:

~~~text
 http://example.com:80  ───────────────────────┐
 http://www.example.com:80 ────────────────────┤
 http://example.net:80 ────────────────────────┤
 http://www.example.net:80 ────────────────────┤
 https://www.example.com:443 ──────────────────┤ 301 + Location
 https://example.net:443 ──────────────────────┤ https://example.com$request_uri
 https://www.example.net:443 ──────────────────┘
                                                  │
                                                  ▼
                                     https://example.com:443
                                                  │
                                     Nginx reverse proxy / web
                                                  │
                                         app_backend upstream
~~~

A good goal is for a request to a secondary host or HTTP to receive **a single redirect** directly to the canonical URL. For instance, redirecting `http://www.example.com` to `https://www.example.com` and then to `https://example.com` creates two round trips, adding RTT and complicating troubleshooting.

### 2.1. Setting path rules

Preserving the entire path/query is suitable when old and new domains share route structures. If `example.net/blog/post-1` needs to move to `example.com/articles/post-1`, declare the corresponding mapping instead of mechanically redirecting everything to `/blog/post-1`.

Distinguish **preserving URLs** from **preserving behavior**: the system may need policies for handling query parameters, language, cookies, login callbacks, and form submissions on the new domain. In particular, avoid accidentally forwarding sensitive tokens in query strings across systems if the two domains do not share the same trust boundary.

## 3. DNS, TLS, and HTTP redirect are three distinct steps

### 3.1. DNS must route requests to an endpoint capable of redirecting

Users cannot receive a 301 response from Nginx if the secondary domain fails to resolve or points to the wrong address. Configure DNS for every hostname to be redirected:

| Host | Example DNS record | Role |
|---|---|---|
| `example.com` | `A`/`AAAA` to reverse proxy IP or DNS-provider apex mechanism | Canonical host |
| `www.example.com` | `CNAME` to `example.com`, or equivalent record | Secondary host |
| `example.net` | `A`/`AAAA` to redirect handler | Alternate domain |
| `www.example.net` | `CNAME` to `example.net`, or equivalent record | Variant of alternate domain |

This table is **one option**. When using a CDN, load balancer, or specialized DNS service, records may point to the edge rather than directly to the Nginx host. `CNAME`/`A`/`AAAA` **do not create HTTP redirects themselves**: they decide where connections go, whereas the HTTP `Location` response instructs the client to move to another URL.

With IPv6 (`AAAA`), verify the IPv6 path too. A stale record can send some clients to the wrong machine even when IPv4 tests succeed.

### 3.2. HTTPS must complete TLS before returning HTTP 301

This is a frequent failure point:

~~~text
https://www.example.com
        │
        ▼
DNS → TCP 443 → TLS handshake (SNI, certificate validation)
        │             └─ If certificate invalid: browser may block
        ▼
HTTP request GET /
        │
        ▼
Nginx returns 301 Location: https://example.com/
~~~

Nginx **cannot fix a certificate error on the source host using an HTTP redirect** because the browser validates the certificate during the TLS handshake, before reading any HTTP status.

Thus, if supporting redirects from `https://www.example.com`, `https://example.net`, and `https://www.example.net`, the HTTPS endpoint receiving those hostnames must present a matching certificate and a client-trusted chain.

You can use a single SAN certificate covering all hosts or separate certificates across different virtual hosts. The configuration example below assumes the sample certificate covers:

~~~text
example.com
www.example.com
example.net
www.example.net
~~~

This is an **example** prerequisite; real certificates must be issued and validated by a CA trusted by expected clients. Never serve a certificate containing only `example.com` for an HTTPS request to `www.example.net` expecting 301 to handle the rest.

## 4. Complete Nginx config with non-www primary domain

### 4.1. A standalone sample configuration

Example where Nginx has an HTTP backend at `127.0.0.1:9000`. Certificate files are assumed to exist with proper permissions. This is a **complete learning configuration**, presented as a standalone Nginx file; when integrating into a host that already has `http`, `events`, and `include`, extract only the relevant blocks into the right context to avoid duplicate declarations.

~~~nginx
worker_processes auto;

events {
    worker_connections 1024;
}

http {
    upstream app_backend {
        server 127.0.0.1:9000;
    }

    # 1. Managed domains accessed over HTTP.
    # Redirect straight to HTTPS + primary host in one hop.
    server {
        listen 80;
        server_name example.com www.example.com
                    example.net www.example.net;

        return 301 https://example.com$request_uri;
    }

    # 2. Secondary/alternate domains accessed over HTTPS.
    # Certificate must be valid for every hostname in server_name.
    server {
        listen 443 ssl;
        server_name www.example.com example.net www.example.net;

        ssl_certificate     /etc/nginx/tls/all-hosts/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/all-hosts/privkey.pem;

        return 301 https://example.com$request_uri;
    }

    # 3. Canonical virtual host receiving and serving HTTPS traffic.
    server {
        listen 443 ssl;
        server_name example.com;

        ssl_certificate     /etc/nginx/tls/all-hosts/fullchain.pem;
        ssl_certificate_key /etc/nginx/tls/all-hosts/privkey.pem;

        location / {
            proxy_pass http://app_backend;
            proxy_set_header Host $host;
            proxy_set_header X-Real-IP $remote_addr;
            proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
            proxy_set_header X-Forwarded-Proto $scheme;
        }
    }
}
~~~

**Reading the three `server` blocks in order:**

- The first block listens on port 80, accepts the four declared hostnames, and redirects **directly** to `https://example.com`.
- The second block listens on 443 with valid TLS for secondary hosts, then redirects any listed secondary host to the primary host.
- The third block listens on 443 and serves the primary host; requests to the canonical host are not redirected elsewhere. The backend receives `Host: example.com` in normal traffic.

Because the canonical and secondary hosts share a SAN certificate in this example, both HTTPS blocks can reference the same certificate path. If using separate certificates, specify the corresponding files per `server`. Control private key permissions; `nginx -t` catches certain cert/key loading errors before reload.

**Note on `default_server`:** if these are the first virtual hosts on ports 80/443, Nginx may use one of them as the default for unmatched hostnames. Never treat `server_name` as a firewall blocking unknown hosts. In production, design a dedicated default virtual host returning an error/response per policy and TLS/SNI rules, and audit all declared listeners.

### 4.2. Why use `$request_uri`?

In the `return` directives:

~~~nginx
return 301 https://example.com$request_uri;
~~~

`$request_uri` preserves **the original request URI**, including path and query string from the client in typical scenarios. Example:

~~~text
GET /products?id=42&lang=vi HTTP/1.1
Host: www.example.com
~~~

Nginx returns a response such as:

~~~http
HTTP/1.1 301 Moved Permanently
Location: https://example.com/products?id=42&lang=vi
~~~

Comparing several variables:

| Variable | Meaning in redirect handling |
|---|---|
| `$request_uri` | Original URI sent by client, usually path + query; suitable when keeping the full address |
| `$uri` | Path normalized by Nginx and mutable during internal processing; excludes query |
| `$args` | Current query string without the `?` |
| `$host` | Host value determined by Nginx from request/server; avoid inserting into target URL when enforcing a fixed canonical host |
| `$scheme` | Protocol Nginx **sees** at its ingress, which may differ from client HTTPS if behind a TLS-terminating proxy |

Writing `return 301 https://example.com$uri;` drops the query string. If you want to **intentionally strip** queries, choose `$uri` or a specific target path, while verifying impact on search parameters, pagination, and callbacks.

For services needing exact URL encoding/conversion, also test Unicode, percent-encoded characters, `?`, fragments, and special routes. Fragments like `#section` are kept client-side by browsers and **are not sent to the server in HTTP requests**, so Nginx cannot read fragments to process them separately.

### 4.3. Why not build URLs with `$host`?

The following configuration usually **fails the goal of unifying hosts**:

~~~nginx
return 301 https://$host$request_uri;
~~~

With `Host: www.example.com`, the directive keeps `www.example.com`. On virtual hosts accepting unrecognized hosts, using the request's host to build `Location` can also cause redirects to unintended hosts. To enforce a canonical domain, use a **fixed destination**:

~~~nginx
return 301 https://example.com$request_uri;
~~~

If needing to pick different targets per tenant or domain, build a controlled mapping table, validate permitted hostnames, and test every case rather than copying `$http_host` arbitrarily.

## 5. Choosing HTTP status: 301, 302, 307, and 308

All redirect codes instruct the client to consult `Location`, but differ in permanence and how they preserve the request method.

| Code | Meaning | Method/body on redirect | Common use |
|---|---|---|---|
| **301 Moved Permanently** | Permanent redirect | In practice, some clients convert `POST` to `GET` | Canonical host redirects for GET/HEAD URLs |
| **302 Found** | Temporary redirect | Some clients convert `POST` to `GET` | Testing or non-permanent changes |
| **307 Temporary Redirect** | Temporary redirect | Preserves method and request body per standard semantics | Temporarily moving endpoints with POST/PUT |
| **308 Permanent Redirect** | Permanent redirect | Preserves method and request body per standard semantics | Permanently moving endpoints needing method preservation with compatible clients |

Changing `301` to `308` in configuration:

~~~nginx
return 308 https://example.com$request_uri;
~~~

This helps when URLs include APIs accepting `POST`/`PUT` that must preserve method/body. However, test with real clients, check body replay capability, and review HTTP library redirect policies: **clients may not follow redirects automatically**, especially for sensitive, streaming, or authenticated requests.

Nginx supports issuing 308 responses across modern common versions. On very old Nginx versions, check how that version handles redirect codes in `return`.

In practice:

- General websites changing canonical host permanently: **301** is a common choice.
- APIs requiring method preservation on permanent moves: consider **308**, while verifying clients and API contracts.
- During testing or undecided migrations: use **302/307**, switching to permanent once verified.

301/308 redirects can be cached long-term by browsers and caches, making post-change testing hard to observe. Use `curl`, fresh test profiles/windows, and inspect cache headers when needed. Never push permanent redirects to all traffic before confirming target host, TLS, and rollback steps.

## 6. Case where an organization chooses www as the primary domain

If the requirement is `https://www.example.com`, invert the configuration: the apex domain and aliases must redirect to `www.example.com`, while the primary virtual host serves `www.example.com`.

Concise example for only `example.com` and `www.example.com`, placed inside an existing `http` block:

~~~nginx
server {
    listen 80;
    server_name example.com www.example.com;
    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name example.com;
    ssl_certificate     /etc/nginx/tls/example/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/example/privkey.pem;

    return 301 https://www.example.com$request_uri;
}

server {
    listen 443 ssl;
    server_name www.example.com;
    ssl_certificate     /etc/nginx/tls/example/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/example/privkey.pem;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
~~~

Here `app_backend` must be declared elsewhere inside `http`. The HTTPS certificate must cover **both** `example.com` and `www.example.com`. Never place a reverse `return` redirect inside the primary virtual host: if `example.com` redirects to `www.example.com` and `www.example.com` redirects back to `example.com`, browsers loop infinitely.

**Is apex or www better?** There is no universal answer for every system. Consider link history, SEO/migration, cookie policies, CDN, apex DNS, CDN caching, and multi-service design. Most important is having **one clear canonical host** with all secondary domains owned, maintained, and tested.

## 7. Alternate domains may require special rules

Redirecting every path verbatim is not always correct. Three scenarios:

### 7.1. Old domain with equivalent path structure

If `old-example.net/docs/intro` should move to `example.com/docs/intro`, redirecting while preserving `$request_uri` fits:

~~~nginx
server {
    listen 80;
    server_name old-example.net;
    return 301 https://example.com$request_uri;
}
~~~

If the source is HTTPS, add a 443 virtual host with a **valid certificate for `old-example.net`**. DNS must be updated so requests reach the redirect handler.

### 7.2. Old domain with changed routes

For example, `old-example.net/v1/help` is now `example.com/support`:

~~~nginx
server {
    listen 80;
    server_name old-example.net;

    location = /v1/help {
        return 301 https://example.com/support;
    }

    location / {
        return 301 https://example.com$request_uri;
    }
}
~~~

The exact `location = /v1/help` handles the exact `/v1/help` path; remaining routes keep path/query. If wanting to preserve query parameters on changed routes, add specific logic matching application policy. Do not assume old and new paths match after a site restructure.

### 7.3. Alternate domain dedicated to a campaign

If `campaign.example.net` served a dedicated landing page, redirecting everything to the primary host's homepage can defeat the visit's purpose. Base domain decisions on product needs: consider pointing to a fixed landing URL, using 302/307 while temporary, or running a dedicated `server` with a proper certificate. Do not redirect an entire domain to the homepage merely because it has the same owner.

**Note:** the blocks in Section 7 illustrate **alternative approaches**—do not use them simultaneously with the full Section 4 example when `listen`/`server_name` overlap. Select and integrate only what your real system needs.

## 8. Coordinating with reverse proxy, TLS termination, and CDN

### 8.1. When Nginx terminates TLS directly

Diagram:

~~~text
Browser ── HTTPS ──> Nginx (:443) ── HTTP or HTTPS ──> Backend
                         │
                         └─ Redirect alias -> canonical before proxying
~~~

Nginx knows client requests arrived over HTTPS via `$scheme` on the 443 listener and can pass `X-Forwarded-Proto: https` to the backend. The backend should know its canonical public origin so it does not issue conflicting redirects.

When the app also enforces HTTPS or `www`, agree on one authoritative source. Usually define canonical redirects at the edge/proxy layer and configure the app to generate links using the public origin. If both layers redirect to different hostnames, loops occur.

### 8.2. When a CDN/load balancer terminates TLS in front of Nginx

Different diagram:

~~~text
Browser --HTTPS--> CDN / Load Balancer --HTTP--> Nginx --HTTP--> Backend
                         │                      │
                  TLS terminated           $scheme = http
~~~

If Nginx receives only internal HTTP behind an edge, an **unconditional** `return 301 https://example.com$request_uri;` **on every request** creates a loop: browser sends HTTPS to CDN → CDN forwards HTTP to Nginx → Nginx always demands HTTPS → browser repeats.

Reasonable designs:

- Perform host/HTTPS redirects directly at the **edge/CDN** and let internal Nginx handle only normalized requests.
- Or configure internal Nginx to read original protocol info **from a genuinely trusted proxy**, building policy around the exact architecture. Never trust arbitrary client-sent `X-Forwarded-Proto` headers.
- If the edge supports HTTPS origins, configure edge-to-origin TLS to reduce confusion; conflicting redirect policies across layers must still be avoided.

Notably, using `return 301 https://$host$request_uri;` at internal Nginx to "fix HTTPS" neither resolves loops nor enforces canonical hosts. Diagram the actual request path before choosing where redirects live.

### 8.3. HSTS has a different role from 301

`Strict-Transport-Security` (HSTS) is a header instructing eligible browsers to prefer HTTPS for that hostname and optionally subdomains per policy. HSTS **does not replace host-changing redirects** from `www.example.com` to `example.com`, nor does it grant valid certificates for source hosts.

HSTS can be considered once HTTPS is stable, yet avoid enabling `includeSubDomains` or `preload` before auditing every subdomain, since policies have long-lasting effects on services lacking HTTPS. In these examples, HSTS is intentionally omitted to focus on canonical redirect mechanics.

## 9. Verifying configuration and redirect responses

### 9.1. Check configuration before reload

On the Nginx host:

~~~bash
sudo nginx -t
sudo nginx -T
~~~

- `nginx -t` validates syntax and certain startup/file references, including ability to read configured certificates.
- `nginx -T` validates and prints the full parsed config tree, helping spot duplicate `server_name`, `listen`, missing `include`s, and overlapping redirect rules.

Neither proves DNS, backends, TLS hostname validation, or redirect chains work end-to-end. Only reload after configuration checks pass and changes are reviewed:

~~~bash
sudo systemctl reload nginx
~~~

The reload command above applies when Nginx is managed by systemd as service `nginx`. Containers or other supervisors use their own mechanisms; check status and error logs after reloading.

### 9.2. Using curl to inspect status and Location header

Omit `-L` initially to see **the first redirect hop**:

~~~bash
curl -I http://www.example.com/about?lang=vi
curl -I https://www.example.com/about?lang=vi
curl -I https://example.net/about?lang=vi
curl -I https://example.com/about?lang=vi
~~~

With the rules described, the first three commands should return status 301 and `Location: https://example.com/about?lang=vi`. The fourth should hit the primary virtual host and return the status from the app or web server without unexpected canonical redirects.

`curl -I` sends HEAD; if an app treats HEAD differently from GET, use this command to send GET while printing only response headers:

~~~bash
curl -sS -D - -o /dev/null 'https://www.example.com/about?lang=vi'
~~~

To observe the entire redirect chain, use `-L` and cap hops:

~~~bash
curl -IL --max-redirs 5 'http://www.example.com/about?lang=vi'
~~~

If consecutive `Location` headers appear, investigate unnecessary hops; if exceeding the limit, check for loops between proxy and app/edge.

### 9.3. Testing hostnames before DNS points to the new machine

Use `--resolve` to connect to a test IP while keeping the hostname in the URL and proper SNI:

~~~bash
curl -I --resolve www.example.com:443:203.0.113.10 \
  'https://www.example.com/about?lang=vi'
~~~

`203.0.113.10` is an illustrative address and **must be replaced** with the real test machine IP. This command does not disable certificate verification; the test Nginx host must present a certificate valid for `www.example.com` to the client. For HTTP:

~~~bash
curl -I --resolve example.net:80:203.0.113.10 \
  'http://example.net/about?lang=vi'
~~~

If lacking valid certificates in a test environment, validate config with `nginx -t` and set up a private trusted CA. Avoid using `-k` as proof production HTTPS is right, since it bypasses certificate validation.

### 9.4. Testing IPv4, IPv6, and browsers

If a domain has both `A` and `AAAA`, test both paths:

~~~bash
curl -4 -I 'https://www.example.com/about'
curl -6 -I 'https://www.example.com/about'
~~~

`curl -6` can fail if the client environment lacks IPv6; distinguish that from DNS or listener bugs. Browsers also cache 301s, HSTS, cookies, and service workers, so observed browser behavior can differ from curl. Test with a fresh browser profile and inspect the network waterfall when needed.

### 9.5. Logging to trace source hosts

You can define a log format showing which host requests hit and what status/Location were returned:

~~~nginx
http {
    log_format redirect_audit
        '$remote_addr host="$host" request="$request" '
        'status=$status location="$sent_http_location"';

    access_log /var/log/nginx/redirect-audit.log redirect_audit;

    # Servers configured here or included from other files.
}
~~~

This is a **structural example** to integrate into your existing `http` block—do not nest `http` inside `http`. 301 requests appear with `status=301`, source host, and `Location` URL. Avoid logging sensitive query data unnecessarily; maintain appropriate log protection and retention policies.

With many aliases, combine host-level stats, 3xx rates, 4xx/5xx counts, certificate errors, cache status, and upstream connection metrics to catch misconfigurations.

## 10. Common errors

| Symptom | Possible cause | How to diagnose |
|---|---|---|
| `www` does not redirect while apex does | Wrong DNS/AAAA for www, missing `server_name`, config not reloaded | `dig`/`nslookup`, `nginx -T`, `curl --resolve` |
| HTTPS secondary host reports certificate error | Cert lacks SAN for source host, broken chain, wrong SNI server selected | `curl -v`, inspect cert per SNI, check `ssl_certificate` paths |
| Page reports "too many redirects" | Edge and origin force HTTPS conflictingly, or app flips www ↔ apex | Trace each `Location` with `curl -IL`, review proxy diagram |
| URL path or query lost | Redirect goes to `/` or uses `$uri` without query | Check `return` rules; test specific path/query |
| Alias host proxied straight to backend | Unmatched `server_name`, different default listener | Check `listen`, `server_name`, and default block |
| Login lost after redirect | Cookie domain/path, SameSite/Secure, public origin, or OAuth callback mismatch | Check DevTools, app config, and callback URLs |
| 301 redirect persists after editing rules | Browser/proxy/CDN cache or HSTS | Test with curl, fresh cache, inspect edge headers/config |
| API POST turns into GET | Client converts method on 301/302 | Consider 307/308 and test client library |
| Works only over IPv4 | `AAAA` points to old server or listener lacks IPv6 | Check IPv6 DNS and `curl -6` |
| Redirects to unexpected host | Uses `$host`/`$http_host` from request or broad default host | Pin target URL and restrict accepted hostnames |

### 10.1. A concrete redirect loop

Nginx Config A:

~~~nginx
server {
    listen 443 ssl;
    server_name example.com;
    # Corresponding ssl_certificate directives must be declared.
    return 301 https://www.example.com$request_uri;
}
~~~

Nginx Config B:

~~~nginx
server {
    listen 443 ssl;
    server_name www.example.com;
    # Corresponding ssl_certificate directives must be declared.
    return 301 https://example.com$request_uri;
}
~~~

These two blocks show a logical bug (certificate directives omitted to focus on redirects). When both run with valid certs, browsers bounce back and forth forever. `nginx -t` reports valid configuration if TLS directives are present; the bug must be caught by **testing the redirect chain**.

### 10.2. Errors that 301 alone cannot fix

301 takes effect only after the client connects to an HTTP endpoint. These failures must be solved at other layers:

- DNS does not resolve or the domain expired.
- TLS handshake/certificate validation failed on the source HTTPS host.
- CDN/router does not forward requests to the Nginx carrying the rule.
- Firewall blocks port 80/443 or server does not listen on the needed address/port.
- CNAME/AAAA points to a different endpoint even though the A record is right.

Check along the path **DNS → network → TLS → virtual host selection → HTTP redirect → target site**.

## 11. Impact on applications and reverse proxy features

### 11.1. Cookies, sessions, and OAuth/OIDC

Cookies scoped to `www.example.com` may not be sent to `example.com` due to Domain, Path, or browser policies. When consolidating onto the primary host, redesign cookies/sessions consistently; do not assume redirects transfer sessions automatically.

With OAuth/OIDC, callback URIs usually must be registered exactly. If an app sends `https://www.example.com/callback` while canonical redirects move users to `https://example.com/callback`, session/cookie state or redirect URI matching may fail. Test both login and logout flows on the final host.

### 11.2. Caching, SEO, and absolute URLs

Permanent redirects help long-term canonical domain migrations, yet 301 redirects alone **do not solve all SEO concerns**. Synchronize sitemaps, internal links, HTML canonical tags where used, backend-generated absolute URLs, and external integrations. Consider keeping old domains and certificates active during an appropriate migration window.

For caching/CDN, confirm cache keys, caching policy for 301/308 responses, TTLs, and purge mechanisms for rollback. If caches hold old redirects, fixing the origin won't reach users immediately.

### 11.3. WebSocket, gRPC, and APIs

For typical HTTP apps, `GET`/`HEAD` redirects are common. However, many WebSocket, gRPC, or API clients **do not follow redirects like browsers**. WebSocket starts with an upgrade handshake, while gRPC requires specific protocols and status handling; do not treat a 301 response as a standard way to reroute streams.

Prefer configuring WebSocket/gRPC clients to point **directly** to the canonical hostname and proper protocol, using matching TLS/SNI. For APIs with POST/PUT, verify method, request body, and redirect-following policies; consider 307/308 or updating client endpoints at the source.

### 11.4. Logging, rate limiting, and access control

Redirects are usually processed quickly in the `server` block. If rate limits or access policies are needed on alias hosts, identify which directives actually take effect given configuration, context, and processing order. Never assume `location /` config on the primary host applies to alias hosts, because they are **two separate virtual hosts**.

Analyze access logs of redirecting hosts to see which hostnames still receive traffic. This helps decide how long to maintain DNS and certificates for alternate domains.

## 12. Step-by-step practice

### Exercise 1 — Choosing the canonical URL

A website decided to use `https://www.example.com`. List destinations for three URLs: `http://example.com/a?x=1`, `https://example.com/a?x=1`, and `https://www.example.com/a?x=1`.

**Suggested answer:** the first two redirect once to `https://www.example.com/a?x=1`; the third is served directly by the primary site. The 443 certificate must cover both apex and www.

### Exercise 2 — Finding the Location bug

Configuration:

~~~nginx
server {
    listen 80;
    server_name www.example.com;
    return 301 https://$host$uri;
}
~~~

Request to `http://www.example.com/search?q=nginx`.

**Question:** where does the config miss the canonical goal? Is the query kept?

**Hint:** `$host` keeps `www.example.com` so it doesn't move to apex; `$uri` excludes `?q=nginx`. For canonical apex preserving queries, use `return 301 https://example.com$request_uri;`.

### Exercise 3 — Explaining an HTTPS error on an alias

The team pointed `example.net` DNS to Nginx and configured:

~~~nginx
server {
    listen 80;
    server_name example.net;
    return 301 https://example.com$request_uri;
}
~~~

HTTP works, yet visiting `https://example.net` reports an invalid certificate.

**Hint:** a 443 listener serving the source hostname with a matching certificate for `example.net` is required (or redirects performed at an edge holding that certificate); an HTTP 301 on port 80 has no effect on a TLS handshake on 443.

### Exercise 4 — Spotting a CDN redirect loop

The browser requests `https://example.com`; the CDN terminates TLS and forwards HTTP to Nginx. Nginx returns 301 `https://example.com$request_uri` for every request arriving on the internal port.

**Question:** why does a redirect loop occur? Which layer's responsibility should change?

**Hint:** Nginx always sees HTTP behind the CDN, repeating 301 even when the browser used HTTPS. Perform canonical redirects at the edge or configure internal Nginx to accept normalized requests without always forcing redirects; any logic relying on forwarded headers must have clear trust boundaries.

### Exercise 5 — Writing a test checklist

After switching `www.example.com` to `example.com`, design a minimal test suite covering: HTTP apex, HTTP www, HTTPS www, HTTPS apex, HTTPS alias, path/query, POST API, source certificates, IPv6, and 301 caching.

**Hint:** combine `nginx -t`, `nginx -T`, `curl -I`, `curl -IL`, `curl --resolve`, `curl -4/-6`, real GET/POST requests, and logs. Never use `-k` as proof of valid certificates.

## 13. Key takeaways

- **Canonical host** is a consistent system-wide decision; choose apex or www. All sources must transition to **one clear target**, without bouncing across multiple hosts.
- **DNS is not a redirect**, and **HTTPS requires a valid certificate on the source hostname before HTTP 301 can take effect**.
- Use `return 301 https://example.com$request_uri;` for permanent website host moves preserving path/query; consider 308 for APIs needing method preservation.
- A fixed target is safer and easier to control than building URLs from request `$host`.
- When TLS terminates at a CDN/load balancer, clarify which layer owns redirects and avoid unconditional HTTPS enforcement on HTTP origins.
- `nginx -t` checks syntax/config only, whereas `curl`/browsers verify redirect chains, TLS, service status, and app behavior. Test both IPv4/IPv6 and cached environments.
- For WebSocket, gRPC, APIs, sessions, and login flows, prioritize updating client and backend public URLs to the canonical host; do not assume every protocol follows 301 automatically.

A solid virtual host configuration guides users to one stable primary address while preserving access from legacy domains during transition. Redirect rules are part of DNS, TLS, reverse proxy design, and application operations, so test the full chain from initial connection to backend.
