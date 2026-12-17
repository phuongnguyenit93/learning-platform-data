# HSTS and Prerequisites to Check Before Enabling `includeSubDomains` or `preload`

## 1. The Problem: Working HTTPS Does Not Guarantee Browsers Always Use HTTPS

In the **TLS and HTTPS** chapter of the **NETWORK_PROXY_NGINX** module, Nginx serves as a web server and reverse proxy: routing virtual hosts/`location` blocks, distributing across `upstream`, load balancing, terminating TLS, forwarding to backends, while supporting caching, WebSocket, gRPC, access control, rate limiting, logging, and diagnostics. To protect connections from browsers to public services, configuring valid certificates and redirecting HTTP to HTTPS are essential, yet they do not completely secure the very first HTTP visit.

For example, a user types:

```text
http://shop.example.com/account
```

If the browser does not yet know the domain's security policy, it may send an **unencrypted HTTP request** to port 80 before receiving a `301` or `308` redirect to HTTPS. On an untrusted network, an on-path attacker could intercept or alter that redirect response. HSTS (*HTTP Strict Transport Security*) lets a website instruct **supporting user agents** to remember a policy: future visits must use HTTPS for that domain over a specified duration.

Danger arises when enabling two powerful flags:

- `includeSubDomains`: extends the HSTS scope to **all subdomains** of the hostname emitting the policy.
- `preload`: signals intent to include the domain in **browsers' preloaded HSTS lists**; simply adding the token to a header **does not automatically** enroll the domain. Once distributed inside browser releases, the domain is forced onto HTTPS **even before the very first HTTPS visit**.

Enabling these flags prematurely can make HTTP-only subdomains, partner-dependent services, or legacy hostnames **completely unreachable in browsers**. In particular, removal from the preload list is not an instant rollback operation.

After this lesson, learners will be able to:

1. Explain which risks HSTS mitigates and which risks it does not solve.
2. Accurately interpret `Strict-Transport-Security`, `max-age`, `includeSubDomains`, and `preload`.
3. Determine scope across hostnames, subdomains, ports, and HTTPS certificate requirements.
4. Audit the **mandatory prerequisites** before enabling `includeSubDomains` or submitting a domain for preloading.
5. Write Nginx configurations emitting HSTS properly over HTTPS, including error responses and redirects, avoiding `add_header` inheritance traps.
6. Roll out incrementally in phases and verify with `curl`, browsers, and per-domain checks.
7. Plan safe remediation/rollback accounting for real-world limits of HSTS caches and preload lists.

> **Scope and examples:** `example.com`, `shop.example.com`, and `api.example.com` are illustrative names; substitute domains **owned and controlled by your organization**. Never submit example domains or lab environments to a preload list.

## 2. HSTS Is a Browser Policy, Not a New Encryption Mechanism

HTTPS uses TLS to authenticate servers and protect data in transit. HSTS is a **policy instructing user agents** on **how to initiate future connections**. It does not replace TLS, issue certificates, or automatically encrypt Nginx-to-backend links.

### 2.1. Flow Without HSTS

```mermaid
sequenceDiagram
    participant C as Browser
    participant N as Nginx website
    C->>N: GET http://example.com/ (HTTP)
    N-->>C: 308 Location: https://example.com/
    C->>N: GET https://example.com/ (TLS)
    N-->>C: 200 HTTPS page
```

If a network attacker can tamper with the initial HTTP response, the browser may never reach HTTPS as intended. This is the **SSL stripping / HTTPS downgrade** attack model HSTS mitigates for hostnames with an active policy.

### 2.2. Flow After the Browser Learns HSTS

The server returns the header on a **valid HTTPS response**:

```http
HTTP/1.1 200 OK
Strict-Transport-Security: max-age=31536000
Content-Type: text/html
```

The browser stores the policy for that hostname. Next time a user or script requests `http://example.com/`, a supporting browser upgrades the request to HTTPS **before issuing an insecure HTTP request**.

```mermaid
sequenceDiagram
    participant C as Browser with stored HSTS
    participant N as Nginx website
    Note over C: Remembers HSTS for example.com
    C->>C: Upgrades http://example.com URL to HTTPS
    C->>N: TLS connection to example.com
    N-->>C: 200 + Strict-Transport-Security
```

This is not a new server-sent HTTP `301/308`. The URL upgrade occurs inside the user agent; network tools or browsers may display internal upgrades differently.

### 2.3. Conditions for Browsers to Accept HSTS

- The `Strict-Transport-Security` header must be received over a **validly authenticated HTTPS connection**. Headers over plain HTTP **are ignored by browsers** for establishing HSTS.
- The browser must pass TLS checks under its trust model. Expired, hostname-mismatched, or untrusted certificates cannot validly establish the policy.
- HSTS normally applies per **DNS hostname**; do not treat literal IP addresses like `https://192.0.2.10/` as normal HSTS domains.
- The user agent must support HSTS and store policies per browser profile/state. CLI tools, bots, or non-browser API clients may **not honor** HSTS.
- The policy has an expiration; each valid HTTPS response carrying a new HSTS header refreshes the duration per `max-age`.

**Security limits:** HSTS governs HTTPS usage by supporting clients; it does not fix XSS vulnerabilities, replace authentication, guarantee TLS on Nginx → upstream links, or protect non-HTTP protocols like SMTP or clients ignoring HSTS.

## 3. `Strict-Transport-Security` Syntax and Component Meanings

Typical header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

And the form signaling preload intent:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

| Component | Meaning | Caveats |
| --- | --- | --- |
| `Strict-Transport-Security` | Response header name browsers read over HTTPS | Do not confuse with request headers sent upstream |
| `max-age=N` | Number of **seconds** the browser remembers HSTS | `N=0` tells the browser to clear the learned policy for that hostname upon receiving a valid HTTPS response |
| `includeSubDomains` | Extends policy from current hostname down to all child hostnames | Does not apply upward to parent or sideways to sibling domains |
| `preload` | Signal per browser preload registration rules | **Does not auto-enroll domain into preload lists**; must satisfy criteria and be submitted/shipped in browsers |

Time conversion examples:

| `max-age` | Duration |
| --- | --- |
| `300` | 5 minutes |
| `3600` | 1 hour |
| `86400` | 1 day |
| `604800` | 7 days |
| `31536000` | Roughly 1 year (365 days) |
| `63072000` | Roughly 2 years (730 days) |

Units are **seconds**, not minutes or days. Setting `max-age=31536000` before infrastructure is ready means any browser that caches the header will enforce HTTPS for a very long time.

### 3.1. Trade-Offs of Too-Short vs. Too-Long `max-age`

- Short `max-age` fits **testing phases**, making adjustments relatively easy. Once expired without a fresh response, dynamically learned HSTS protection lapses.
- Long `max-age` extends protection across visits yet makes TLS/routing mishaps harder to recover for browsers that cached the policy.
- With `includeSubDomains`, long lifetimes also impact **previously unvisited child domains** once a user learns the policy from the parent.

`max-age=0` does not "turn off TLS"; it instructs the user agent to clear its learned HSTS entry for the responding hostname. Nor can it **immediately erase a preloaded entry compiled into shipped browser releases**.

### 3.2. An HSTS Header Is Not an HTTP → HTTPS Redirect

Two configurations serve distinct purposes:

```nginx
# Redirects HTTP requests (client still sends initial HTTP to server).
return 308 https://example.com$request_uri;

# HTTPS HSTS response header so browsers remember policy.
add_header Strict-Transport-Security "max-age=300" always;
```

Never place HSTS solely on port 80 thinking browsers are protected. You need a **valid HTTPS listener** emitting the header; HTTP redirects remain vital for first-time clients, older browsers, and non-HSTS tools.

## 4. Policy Scope: Hostnames, Subdomains, and Ports

Suppose `https://example.com` returns:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

A browser that learned this policy will enforce HTTPS when accessing:

```text
example.com
www.example.com
api.example.com
login.example.com
team.dev.example.com
legacy.http.example.com
```

Even for child hostnames that **never emitted HSTS themselves**, the parent `example.com` policy still applies. If `legacy.http.example.com` serves HTTP only, browsers can no longer reach that service.

### 4.1. Subdomains Do Not Protect Parents

If only `app.example.com` returns:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

the policy protects `app.example.com` and names like `v2.app.example.com`; it **does not** protect `example.com`, `mail.example.com`, or `api.example.com`.

```text
example.com                      (not protected by app's HSTS)
├── app.example.com             (has HSTS at app)
│   ├── v2.app.example.com      (protected by app's includeSubDomains)
│   └── dev.app.example.com     (protected by app's includeSubDomains)
├── api.example.com             (not under app)
└── mail.example.com            (not under app)
```

Preloading an entire organizational domain normally requires checking **the root domain and all subdomains**, rather than setting `includeSubDomains` on one arbitrary subdomain and assuming sibling branches are covered.

### 4.2. Separate Domains Are Unaffected

`includeSubDomains` on `example.com` does not cover:

- `example.net` or `example.org`.
- Third-party SaaS domains outside `example.com`.
- A subdomain under another domain owned by the same company.
- Lookalike domains not falling under the DNS suffix hierarchy of the policy-emitting host.

Assess scope by **actual DNS hierarchy**, not project names or team ownership.

### 4.3. HSTS and Ports

HSTS governs the URL's **HTTPS scheme**, rather than magically "forwarding any port to 443." When upgrading an HTTP URL on **standard port 80**, user agents switch to standard HTTPS port 443. For URLs with **non-standard ports**, browsers typically keep the port while swapping `http` for `https`.

Example legacy service:

```text
http://admin.example.com:8080/
```

If `example.com` served `includeSubDomains`, that URL gets upgraded to HTTPS **on port 8080**. If port 8080 speaks only HTTP, requests fail.

Therefore, subdomain inventories must include **non-standard ports**, not just port 443.

## 5. What HSTS Does Not Do

HSTS is valuable, yet its responsibilities must be kept clear:

| Desired Outcome | Does HSTS Handle It? | Complementary Mechanism |
| --- | --- | --- |
| Encrypting HTTPS connection data | Not directly | TLS, valid certificates, safe ciphers/protocols |
| Preventing learned browsers from sending HTTP to host | Yes, during `max-age` | Proper HSTS header over HTTPS |
| Protecting very first visit without prior state | **No** unless domain is preloaded | Preloading once all criteria are met |
| Issuing/renewing subdomain certificates | No | CA, ACME, automation, monitoring |
| Saving HTTP-only apps when `includeSubDomains` activates | No; breaks them instead | Migrate apps to HTTPS first |
| Converting Nginx → HTTP backend hop to HTTPS | No | `proxy_pass https://...`, upstream TLS config |
| Replacing CSP or `Secure`/`HttpOnly`/`SameSite` cookies | No | Corresponding headers/policies |
| Authenticating/authorizing users | No | Authentication and authorization |
| Protecting every HTTP client, curl, bot, SDK | Not by default | Dedicated client and gateway policies |
| Preventing takeover of unmanaged subdomains | No | DNS inventory, CNAME hygiene, ownership, TLS |

**Never treat HSTS as an overall website security seal.** In practice, HSTS is one piece of an HTTPS policy and cannot substitute for backend and infrastructure controls.

## 6. Mandatory Prerequisites Before Enabling `includeSubDomains`

This is the most critical step before expanding scope. Answer each item **with evidence** instead of merely running `nginx -t`.

### 6.1. Inventory the Entire DNS Namespace

Catalog every branch beneath the target hostname:

- Main sites: `www.example.com`, `app.example.com`, `login.example.com`.
- APIs & auxiliary services: `api.example.com`, `files.example.com`, `status.example.com`.
- Legacy environments: `legacy.example.com`, `old-admin.example.com`.
- Dev/test environments: `dev.example.com`, `staging.example.com`, `qa.example.com`.
- Third-party CNAME targets: `help.example.com`, `blog.example.com`, `support.example.com`.
- Deeper branches: `a.dev.example.com`, `tenant.region.example.com`.
- Wildcard DNS `*.example.com`, wildcard routes, and dynamically generated names.

No single `dig example.com` lists every subdomain. Combine **zone inventories**, Infrastructure as Code, DNS provider configs, issued certificate logs, CNAME records, service discovery, and interviews with service owners.

**Crucial requirement:** for every hostname accessible by browsers under HSTS scope, HTTPS must genuinely work—or the service must be relocated/retired beforehand—before applying the policy from the parent.

### 6.2. Every Subdomain Must Be Truly HTTPS-Ready

For each hostname and active port:

1. HTTPS listener and network routing work (both IPv4 and IPv6 if advertised).
2. Certificate is valid, unexpired, matches SANs, and chains to client-trusted CAs.
3. TLS handshake passes with **matching SNI**.
4. Application/vhost serves intended content rather than an unrelated proxy returning 200.
5. HTTP → HTTPS redirects target the right destination without loops or downgrades.
6. Backends and dependencies do not emit absolute HTTP URLs inside scripts, HTML, redirects, or API payloads.
7. WebSockets use WSS or have compatible migration if used by browsers.
8. Certificates have automated renewal and pre-expiry alerts.

**Specifically:** a wildcard certificate `*.example.com` usually covers **one label** like `api.example.com`, not `example.com` or `v1.api.example.com`. Never cite the existence of a wildcard cert as proof that all subdomain depths are ready.

### 6.3. Audit Overlooked HTTP-Only Subdomains

An organization might host an internal `printer.example.com` or `legacy.example.com:8080` speaking only HTTP, reachable only over VPN. Once a browser learns HSTS from `example.com` with `includeSubDomains`, being on a VPN **creates no exception**: the browser will still force HTTPS to those hostnames.

Likewise, check SSO names, captive portals, network appliances, admin UIs, webmail, partner callbacks, and endpoints on non-standard ports.

If full HTTPS migration is impossible, options include:

- Hold off on `includeSubDomains` at the parent.
- Move HTTP-only services onto a separate domain **outside the parent's HSTS scope**.
- Complete HTTPS migration first, including certificates and redirects.
- Protect ready hostnames individually instead of applying a blanket policy.

There is no per-host exclusion syntax in the header such as "`includeSubDomains` except `legacy.example.com`."

### 6.4. Verify Third-Party Certificates, DNS, and Control

Never overlook subdomains CNAMEd to SaaS/CDNs or partner-run sites. Confirm:

- The provider supports HTTPS on custom domains and has issued valid certs.
- CNAMEs do not point to decommissioned resources (preventing subdomain takeover).
- Certificate rotation or vendor transitions will not interrupt HTTPS.
- Both DNS A and AAAA records reach endpoints with valid TLS, not just IPv4.
- Third-party service owners approve changes whose blast radius can last months/years.

### 6.5. Check Non-HTTP Services

HSTS does not govern non-HTTP TLS protocols; MX/SMTP/IMAP/SSH records do not magically turn into HTTPS. However, **web interfaces** on hostnames like `mail.example.com`, `autodiscover.example.com`, or `webmail.example.com` are impacted if opened in browsers. Audit by **actual protocol and URL**, rather than assuming a "mail" name never touches the web.

## 7. Preloading Is a Long-Term Commitment, Not a Config Toggle

### 7.1. Why Preloading Exists

HSTS is learned from a valid HTTPS response. A first-time visitor with no locally cached HSTS policy still starts with plain HTTP when clicking `http://...`.

The **preload list** is a domain list embedded directly into browser releases implementing the mechanism. Once a domain ships in the browser's preload list, the browser enforces HTTPS **before contacting the server for the very first time**.

Comparison:

| State | First HTTP Visit | After Browser Receives HSTS Over HTTPS |
| --- | --- | --- |
| No HSTS | Sends HTTP and relies on redirects | Can still send HTTP later |
| Standard HSTS, not yet cached in browser | May send HTTP on first visit | Browser learns policy and upgrades subsequent visits |
| HSTS + `preload` token, **not yet in list** | Behaves like standard HSTS | Browser enforces learned policy |
| Included in browser preload list | Browser upgrades to HTTPS before first request | Continues enforcing preloaded/learned policy |

Putting `preload` in the header **does not put your domain in browsers**. You must apply through the preload project's submission workflow, meet all requirements, and wait for browser release cycles to ship the updated list.

### 7.2. Typical Prerequisites Before Submitting a Domain for Preloading

Requirements of each preload program and browser **can change**. Before submitting, check the program's current requirements directly (such as the submission portal at `https://hstspreload.org/`). Common requirements include:

1. **Valid HTTPS:** valid certificate on the root domain, valid trust chain, stable TLS serving.
2. **HTTP redirects to HTTPS:** public site redirects HTTP to HTTPS per rules, specifically preserving **the same hostname** during the initial scheme upgrade if required by the program.
3. **HSTS served on the root domain:** the base domain's HTTPS response must include the proper header, **even on responses redirecting to `www`**.
4. **Sufficiently long `max-age`:** typically at least `31536000` seconds (one year) for many preload programs; verify current rules.
5. **`includeSubDomains` present:** every branch beneath the base domain must have working HTTPS, including non-primary-web names.
6. **`preload` present** in the HSTS header evaluated for registration.
7. **All subdomains must support HTTPS** within the committed scope, with no browser-needed HTTP-only pages remaining.
8. **Domain ownership authority** and organizational sign-off on long-term browser-enforced HTTPS.

Example header **strictly for environments already meeting all preload prerequisites**:

```http
Strict-Transport-Security: max-age=63072000; includeSubDomains; preload
```

Never serve this on the parent merely because `www` has a certificate; that does not prove APIs, portals, or auxiliary ports are ready.

### 7.3. Base Domain Must Support HTTPS Even If the Site Lives on `www`

A common setup:

```text
http://example.com/   → https://www.example.com/
https://example.com/  → https://www.example.com/
```

To preload `example.com`, `https://example.com/` itself must have a valid certificate, respond, and return the proper HSTS header; caring only for `https://www.example.com/` is insufficient.

When designing HTTP → HTTPS redirects for preload eligibility, inspect the path:

```text
http://example.com/
    -> https://example.com/
    -> https://www.example.com/
```

instead of jumping HTTP on the base domain straight to HTTPS on another hostname in violation of preload checks. Furthermore, the `301/308` redirect response from `https://example.com/` must still carry HSTS for **`example.com`**.

### 7.4. Why Rolling Back Preload Is Hard

Once a domain is in the preload list, user agents enforce HTTPS **even if the server stops sending `Strict-Transport-Security`**. Returning `max-age=0` over HTTPS clears **dynamically learned policies** for that hostname, yet **does not immediately remove preloaded entries** embedded in shipped browsers.

Removal (if approved) depends on list governance, browser release pipelines, and user update speeds. **No minutes-level rollback SLA exists** via Nginx config edits alone.

Therefore: if you cannot sustain HTTPS across the entire domain scope long term, **do not submit for preloading**.

## 8. Phased HSTS Configuration in Nginx

### 8.1. Phase 1: Tested Hostname Only, Short `max-age`

Example public service running `https://shop.example.com` on Nginx without committing all of `example.com`.

```nginx
# HTTP server block: redirects to the controlled target hostname.
server {
    listen 80;
    server_name shop.example.com;

    return 308 https://shop.example.com$request_uri;
}

# HTTPS server block: has trusted certificate for shop.example.com.
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

    # HSTS over HTTPS, 5-minute duration during initial test.
    add_header Strict-Transport-Security "max-age=300" always;

    location / {
        proxy_pass http://127.0.0.1:9000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Request-ID $request_id;
    }
}
```

Certificate paths are illustrative; substitute valid files issued for your actual hostname. These are **`server` blocks** placed inside `http` of an existing config, not a runnable standalone file missing outer contexts.

Key points:

- Listener `80` returns the redirect and **need not** emit HSTS on HTTP because browsers distrust HSTS over insecure links.
- Listener `443 ssl` holds a valid certificate and emits HSTS over HTTPS.
- `always` tells Nginx to include the header on status codes outside `add_header`'s default list, including many error/redirect responses when the directive **remains active in the handling context**.
- Neither `includeSubDomains` nor `preload` is enabled yet; this is a **single-hostname** test policy.
- `proxy_pass http://127.0.0.1:9000;` is **internal HTTP to the backend**; browser-side HSTS does not encrypt this hop.

### 8.2. Phase 2: Increasing `max-age`

After confirming HTTPS stability:

```nginx
# Example stepping from 5 minutes up to one day.
add_header Strict-Transport-Security "max-age=86400" always;
```

Following monitoring and certificate-renewal drills, increase to one week and then one year. An illustrative rollout schedule:

| Phase | Header | Gate to Advance |
| --- | --- | --- |
| Trial | `max-age=300` | HTTPS/cert/redirect behave stably |
| Small window | `max-age=3600` | Zero SSL/redirect/mixed-HTTP asset issues |
| Expanded | `max-age=86400` | Critical routes, login, and error paths tested |
| Long-term single host | `max-age=604800` then `31536000` | Cert monitoring and rollback verified |
| Branch coverage | Add `includeSubDomains` | All related subdomains inventoried & migrated to HTTPS |
| Preload candidacy | Sufficient `max-age`, `includeSubDomains; preload` | All submission rules satisfied & long-term commitment approved |

This is an **illustrative roadmap**, not a mandatory timetable. Always verify readiness before widening scope instead of blindly advancing on a calendar if any subdomain is unready.

### 8.3. Phase 3: Enabling `includeSubDomains` on the Root Domain

Only after every browser-reachable subdomain is verified:

```nginx
server {
    listen 443 ssl;
    server_name example.com;

    ssl_certificate     /etc/nginx/tls/apex/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/apex/privkey.pem;

    add_header Strict-Transport-Security
        "max-age=31536000; includeSubDomains" always;

    location / {
        # Even if main site is on www, apex HTTPS response
        # still emits HSTS before redirecting.
        return 308 https://www.example.com$request_uri;
    }
}
```

**Implicit prerequisite not to overlook:** a valid certificate already exists for `example.com`, and subdomains like `api`, `www`, `login`, `dev`, and `legacy` all comply. Subdomains do not all have to emit identical headers for parent policy to propagate, yet **direct endpoints must maintain stable HTTPS** for browsers that have not yet visited the parent.

### 8.4. Add `preload` Only When Commitment Is Approved

```nginx
# Apply only after meeting prerequisites and ready to submit for preload.
add_header Strict-Transport-Security
    "max-age=63072000; includeSubDomains; preload" always;
```

The `preload` token in the header **is not registration**. Only after checking official criteria and securing domain/release-owner approval should an administrator submit the domain. Verify enrollment via official list sources and browser releases, not merely seeing the token in `curl`.

## 9. Important Nginx Pitfalls When Emitting HSTS

### 9.1. `add_header` Context Inheritance Rules

Nginx uses `http`, `server`, and `location` contexts. Under traditional **default** `add_header` inheritance, if a child context defines **any** `add_header`, parent `add_header` directives **are not inherited** as operators often expect.

Error-prone example:

```nginx
server {
    listen 443 ssl;
    server_name shop.example.com;

    ssl_certificate     /etc/nginx/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

    add_header Strict-Transport-Security "max-age=31536000" always;

    location /assets/ {
        root /srv/www;

        # WARNING: add_header in location drops server-level HSTS
        # under default inheritance behavior.
        add_header Cache-Control "public, max-age=3600";
    }
}
```

The result is `/` carries HSTS while `/assets/app.js` **lacks** HSTS. This will not immediately erase already-learned browser state, yet it creates inconsistent policy delivery and hard-to-verify first-visit coverage.

The clear fix is repeating required headers inside the location:

```nginx
location /assets/ {
    root /srv/www;

    add_header Cache-Control "public, max-age=3600";
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

Or manage a shared snippet and include it in every context defining custom headers. Some newer Nginx releases offer directives adjusting `add_header` inheritance; verify your version and effective loaded config rather than assuming old and new defaults match.

### 9.2. `always` Does Not Fix Broken Context Inheritance

`always` widens the HTTP status codes to which `add_header` applies; it **does not rescue** a directive overridden by a child location declaring its own headers. Test HSTS across actual 200, 301/308, 401/403, 404, 500, and 502/504 responses Nginx generates or proxies.

Example specialized location:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    add_header X-Request-ID $request_id always;

    # Redeclare so HSTS is not dropped under default
    # add_header inheritance.
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

### 9.3. Duplicate HSTS Headers From Backend and Edge

A backend might emit:

```http
Strict-Transport-Security: max-age=300
```

If edge Nginx also adds:

```nginx
add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;
```

clients receive **duplicate headers with conflicting values** or unpredictable handling. Establish **one clear owner of HSTS per public hostname**.

If edge Nginx owns the policy, strip upstream-emitted HSTS headers along the proxy route:

```nginx
location /api/ {
    proxy_pass http://127.0.0.1:9000;

    proxy_hide_header Strict-Transport-Security;
    add_header Strict-Transport-Security "max-age=31536000" always;
}
```

Do not strip headers mechanically if the backend is also accessed directly under another name needing its own HSTS; evaluate **the browser-facing hop** and policy owner.

### 9.4. TLS Termination at a CDN/Load Balancer

Common layout:

```text
Browser --HTTPS--> CDN/LB --HTTP or HTTPS--> Nginx --HTTP/HTTPS--> backend
```

Browsers honor HSTS whenever the header arrives on the **valid HTTPS response they receive**, whether generated by CDN, Nginx, or backend. Still:

- A CDN/LB may strip, overwrite, or inject a different HSTS header than Nginx.
- Nginx redirects driven by `$scheme` can loop if TLS ends at the LB and the LB sends internal HTTP.
- `X-Forwarded-Proto` from arbitrary peers **is untrusted**; accept it only from authenticated/controlled LB/CDN layers under explicit proxy policy.
- Client-side HSTS **does not encrypt** the LB-to-Nginx or Nginx-to-backend hops.

Never `curl` the backend directly and assume HSTS is deployed. Test **the public hostname along the exact network path browsers take**.

### 9.5. Restrict Redirects Using Arbitrary `Host`

Example:

```nginx
# Dangerous if request Host has not passed an allowlist:
return 308 https://$host$request_uri;
```

`$host` depends on client-supplied Host input (after Nginx normalization). When redirecting a controlled hostname, prefer **a fixed name** or an explicit virtual-host/allowlist policy:

```nginx
server {
    listen 80;
    server_name shop.example.com;

    return 308 https://shop.example.com$request_uri;
}
```

Default virtual hosts must handle unknown Hosts safely; HSTS does not mitigate Host-header injection or open redirects.

## 10. Technical Checklist Before `includeSubDomains` and `preload`

Organize a pre-rollout sign-off matrix like this:

| Audit Area | Mandatory Question | Acceptable Evidence |
| --- | --- | --- |
| Ownership | Who owns the base domain and every branch beneath it? | DNS inventory / responsible team roster |
| DNS | Which A, AAAA, CNAME, wildcard, and dynamic records exist? | Reviewed DNS zone/IaC export & inventory |
| HTTPS | Do all browser-used hostnames have TLS on active ports? | End-to-end connection + URL tests |
| Certificates | Are SAN/chain/expiry/SNI right per host/peer? | TLS handshake output, renewal monitoring |
| HTTP legacy | Are there HTTP-only hosts/ports, appliances, or internal portals? | List migrated, retired, or moved off-domain |
| Redirects | Does HTTP → HTTPS hit the right host without loops/downgrades? | Hop-by-hop status and `Location` trace |
| Subdomains | Will `includeSubDomains` lock out any HTTP-dependent service? | Sign-off from each service owner |
| Preload rules | Checked official criteria as of submission date? | Pre-check output & criteria review |
| Headers | Is STS present over HTTPS on apex, redirects, errors, and all routes? | `curl -D -` and browser DevTools |
| Policy owner | Are CDN/LB/Nginx/backend duplicating or overriding STS? | Header trace across every hop |
| Release | Staged rollout and TLS/cert alerting in place? | Runbook, canary, metrics, rollback |
| Rollback | Does ops know `max-age=0` cannot instantly undo preload? | Risk sign-off and sustained TLS plan |
| Users | Are key browsers/clients compatible? | Login, API, WSS, mobile/web test runs |
| Domain lifecycle | Any plans to transfer ownership, sunset domain, or spin up subdomains? | Long-term DNS governance process |

**Release blocker rule:** if even **one critical child hostname remains HTTP-only** or an external vendor cannot guarantee stable HTTPS, **do not enable `includeSubDomains` on the parent**, and certainly do not submit the parent for preloading. Protect ready hostnames individually instead.

## 11. Testing Policy With `curl`, OpenSSL, and Browsers

### 11.1. Validate Nginx Syntax Before Reload

```bash
sudo nginx -t

# Inspect configuration after expanding includes.
sudo nginx -T
```

`nginx -t` validates syntax and file readability only; it **does not verify DNS, public certificates, CDN headers, or subdomain readiness**. `nginx -T` can expose sensitive details; never post it publicly.

Once `nginx -t` passes, reload per system management and inspect the error log:

```bash
sudo nginx -s reload
sudo tail -n 100 /var/log/nginx/error.log
```

Never reload production just to test an unconfigured snippet lacking real certificates and vhosts.

### 11.2. Verify Headers Over HTTPS Without Skipping TLS Verification

```bash
# Substitute an actual hostname owned by your organization.
curl -sS -D - -o /dev/null https://shop.example.com/

# Check an error endpoint while connection remains HTTPS.
curl -sS -D - -o /dev/null https://shop.example.com/not-found

# Trace the entire redirect chain, not just the final response.
curl -sS -L -D - -o /dev/null https://shop.example.com/
```

In valid HTTPS responses, look for:

```http
Strict-Transport-Security: max-age=300
```

For expanded-scope domains, expect the corresponding header:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Never use `curl -k`/`--insecure` to "prove HSTS works."** That flag skips certificate checks; browsers use strict trust validation and honor HSTS only on valid HTTPS. Tests must fail if certs have wrong hosts, expired dates, or untrusted roots.

`curl` reveals response headers yet **does not prove browsers cached or preloaded the policy**. Test in a supporting browser and confirm HTTP requests upgrade before hitting the network once learned.

### 11.3. Test HTTP Redirects Separately

```bash
curl -sS -D - -o /dev/null http://shop.example.com/
```

Expect a clean redirect such as:

```http
HTTP/1.1 308 Permanent Redirect
Location: https://shop.example.com/
```

When domains are not preloaded or clients lack HSTS, redirects remain essential. For base-domain preloading, verify **HTTP → HTTPS directly on the base hostname**, not just `www`. Also test paths with queries and application methods.

### 11.4. Test TLS and SNI Across Multiple IPs

When a hostname has multiple A/AAAA records or CDN PoPs, probe each IP while preserving hostname/SNI:

```bash
# Substitute only reachable IPs of services you are authorized to test.
curl -sS -D - -o /dev/null \
  --resolve shop.example.com:443:192.0.2.10 \
  https://shop.example.com/

# IPv6 example using documentation prefix:
curl -sS -D - -o /dev/null \
  --resolve 'shop.example.com:443:[2001:db8::10]' \
  https://shop.example.com/
```

`192.0.2.10`/`2001:db8::10` **are not real backends**; these illustrate syntax only. Substitute authorized, reachable infrastructure IPs. `--resolve` preserves URL hostnames for SNI and certificate checks.

Verify chain and SNI via OpenSSL:

```bash
openssl s_client \
  -connect shop.example.com:443 \
  -servername shop.example.com \
  -verify_return_error
```

Inspect full output for SANs and trusted CA chain. A successful TCP connection **does not** confirm valid HTTPS for the hostname.

### 11.5. Response Code Test Matrix

| Request or Scenario | What to Verify |
| --- | --- |
| `GET /` returns 200 | Valid HTTPS, accurate HSTS header value |
| `GET /not-found` returns 404 | HSTS still present in active context |
| Backend down, Nginx returns 502/504 | Edge emits HSTS on HTTPS error responses |
| `GET /login` returns 302/308 | `Location` stays HTTPS; host HTTPS response carries HSTS |
| API returns 401/403 | HSTS not accidentally dropped by location `add_header` |
| Asset `/assets/app.js` | HSTS present when route sets custom headers |
| WebSocket handshake over WSS | Valid TLS on host/route; not an HTTP-only endpoint |
| Pages on other subdomains | Independent HTTPS/redirects/certificates all pass |
| IPv4 and IPv6 | All advertised IPs serve proper TLS |
| Base domain redirecting to `www` | Base HTTPS returns HSTS before redirect when preloading base |

### 11.6. How to Verify a Browser Learned HSTS

Using a clean test profile in a supporting browser:

1. Visit **valid HTTPS** on a hostname with short-duration HSTS.
2. Inspect DevTools Network/Security tabs to confirm valid cert and response header.
3. Enter `http://hostname/...` and observe the browser upgrading to HTTPS **before emitting an HTTP network request** (DevTools may show an internal redirect; no network HTTP 301 should occur).
4. Test a child hostname if evaluating `includeSubDomains`, strictly against a subdomain already supporting HTTPS.
5. If the browser previously cached HSTS or preloaded it, use an isolated test environment to separate dynamic cache from built-in preload entries. Incognito/private mode does not bypass built-in preload lists.

Never test access loss by deleting certificates on a production domain. Use an isolated lab domain with short durations and a clear recovery plan.

## 12. Safe Rollout and Remediation Planning

### 12.1. Expand Scope First, Lifetime Second

A generally safer sequence than turning everything on domain-wide at once:

```mermaid
flowchart TD
    A["Inventory DNS / hostnames / certs"] --> B{"All needed subdomains HTTPS-ready?"}
    B -->|No| C["Keep per-host HSTS; migrate subdomains"]
    B -->|Yes| D["Short max-age HSTS on test host"]
    D --> E["Monitor TLS, redirects, error paths"]
    E --> F["Increase max-age for proven scope"]
    F --> G["Enable includeSubDomains on parent"]
    G --> H["Re-audit and sustain long-term stability"]
    H --> I{"Truly need preload & meet all rules?"}
    I -->|No| J["Maintain HSTS without preload"]
    I -->|Yes| K["Approve risk and submit preload"]
```

Specifically, never turn on `includeSubDomains` at the parent as a club to "force teams to upgrade" without a fallback path; real users will lose access to essential tools.

### 12.2. If Long-Lived HSTS Was Enabled Prematurely

If **not yet preloaded**, to clear/reduce dynamically learned policy for a hostname:

```nginx
# Strictly for planned incident remediation:
add_header Strict-Transport-Security "max-age=0" always;
```

Once a browser completes a valid HTTPS request to that hostname and receives this header, it clears its learned HSTS entry for that hostname. However:

- Browsers that **do not revisit over HTTPS** retain the old cached policy.
- If the hostname's certificate/HTTPS is broken, browsers **cannot reach it** to receive the clear directive.
- A **parent with `includeSubDomains`** continues forcing HTTPS on the child even if the child emits `max-age=0`.
- A subdomain with its own learned HSTS must clear its own policy independently of the parent.
- Preloaded domains continue enforcing HTTPS until preload status changes in browsers.

Consequently, the primary recovery action during an outage is **fixing HTTPS/certificates/routing as fast as possible**, rather than assuming dropping the server header restores HTTP access.

### 12.3. If Already Preloaded Yet Infrastructure Changes

- Keep serving valid HTTPS on all committed domains/subdomains.
- Pinpoint which branch is failing—TLS handshake or redirect/host routing.
- If delisting is necessary, review **preload removal requirements** and submit a removal request; never promise fast rollback timelines.
- Provide application-level migrations (e.g., moving users to a new HTTPS-capable hostname) instead of hoping browsers revert to HTTP quickly.
- Coordinate with domain owners, PKI/cert teams, CDN/LB ops, security, and dependent app owners.

**Important:** never place a long-lived HSTS policy on a base domain if you plan to reuse that DNS namespace later for HTTP-only devices. Plan domain lifecycles over years, not single deployments.

## 13. Common Errors and Diagnostics

| Symptom | Causes to Check | Resolution |
| --- | --- | --- |
| `curl -I http://...` shows HSTS yet browsers hit HTTP first | Header arrived over HTTP, untrusted; no HSTS learned | Emit header over valid HTTPS; verify in browser |
| `https://www.example.com` has HSTS yet apex lacks it | HSTS set on `www`; does not propagate upward to parent | Configure HTTPS/HSTS explicitly on apex to cover root |
| Legacy HTTP-only subdomain suddenly unreachable | Parent emitted `includeSubDomains` | Enable HTTPS on subdomain or adjust parent HSTS over HTTPS |
| Site has wildcard cert yet deep subdomain fails | Single-label wildcard misses multi-level names | Issue certs with SANs matching each hostname |
| HSTS present at `/` yet missing at `/api` | `add_header` in location altered inheritance | Review context/includes; declare HSTS explicitly |
| 200 has HSTS yet 404/502 lacks it | Missing `always` or inactive context | Add `always` in right context; test all error paths |
| Preloaded browser forces HTTPS despite `max-age=0` | Preloaded list embedded in browser | Fix HTTPS; follow official delisting workflow |
| Infinite HTTP redirect loop behind CDN | TLS termination makes Nginx misread scheme | Check edge TLS, trusted forwarded proto, and redirect rules |
| Duplicate headers with differing values | Backend, Nginx, and CDN all emit STS | Choose one policy owner; strip/override cleanly |
| HSTS active yet legacy API client calls HTTP | Client does not implement HSTS | Enforce API/client policy; reject HTTP or use separate endpoints |
| HSTS enabled on `app.example.com` leaves `api.example.com` unaffected | Hostnames are siblings, not parent/child | Recompute domain policy hierarchy |
| TLS fails on IPv6 only | AAAA hits node missing cert/routes | Check TLS per IP/SNI; keep DNS consistent |
| Preload submission rejected | Base lacks header/redirect/cert or short `max-age`/missing `includeSubDomains`/`preload` | Run official pre-check and fix per current rules |
| Rolling back header doesn't restore access | Browsers keep learned policy or HTTPS is broken | Maintain/repair HTTPS; expiry/delist takes time |
| Login breaks after switching to HTTPS | `Secure` cookies, mixed content, SSO redirects, or CORS | Test full login/session/callback flows on HTTPS |

When debugging, follow **hostname → DNS → TLS/certificate → redirects → response headers → browser HSTS state → backend/application**. Checking only Nginx config or one `curl` call is insufficient.

## 14. Practice Exercises

### Exercise A — `includeSubDomains` Scope

`https://portal.example.com` returns:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

**Question:** Which hostnames from this list are affected by that policy: `portal.example.com`, `admin.portal.example.com`, `api.example.com`, `example.com`, `v2.admin.portal.example.com`?

**Answer:** `portal.example.com`, `admin.portal.example.com`, and `v2.admin.portal.example.com`. `api.example.com` is a sibling and `example.com` is the parent, both outside `portal`'s HSTS scope.

### Exercise B — Identifying a `includeSubDomains` Blocker

An organization runs valid HTTPS on `example.com`, `www.example.com`, and `api.example.com`, while `legacy.example.com:8080` speaks only HTTP. Security proposes:

```nginx
add_header Strict-Transport-Security
    "max-age=63072000; includeSubDomains; preload" always;
```

**Question:** Can this be enabled on `example.com` HTTPS right now?

**Answer:** **Not yet.** `includeSubDomains` encompasses `legacy.example.com`, causing browsers to try HTTPS on port 8080 where the service only speaks HTTP. Migrate, re-domain, or retire the legacy service cleanly and audit the entire namespace before adopting wide-scope HSTS or preload.

### Exercise C — Why HTTPS on `www` Is Insufficient

A team deploys `https://www.example.com` and redirects `http://example.com` straight to `https://www.example.com`, without valid HTTPS on `example.com`.

**Task:** explain the issue when preparing to preload `example.com`.

**Suggested Answer:** the base domain needs valid HTTPS and HSTS on `example.com`'s own HTTPS response, plus an HTTP → HTTPS redirect flow satisfying current preload rules. Having certs/headers only on `www` does not protect the parent.

### Exercise D — `add_header` Inheritance

Inspect the configuration:

```nginx
server {
    listen 443 ssl;
    server_name shop.example.com;
    ssl_certificate /etc/nginx/tls/shop/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/shop/privkey.pem;

    add_header Strict-Transport-Security "max-age=604800" always;

    location /api/ {
        proxy_pass http://127.0.0.1:9000;
        add_header X-Request-ID $request_id always;
    }
}
```

**Question:** Why might `/api` lack HSTS even though `/` has it? Propose a fix.

**Answer:** Under default `add_header` inheritance, declaring any `add_header` inside a location drops server-level `add_header` directives. Redeclare `add_header Strict-Transport-Security "max-age=604800" always;` inside the location or include a shared policy snippet; verify with `curl` after reload.

### Exercise E — HTTPS and Misplaced Redirects Behind a Load Balancer

Browsers connect via HTTPS to a CDN. The CDN sends internal HTTP to Nginx. Nginx runs "if `$scheme = http` redirect to HTTPS," sending redirects back through the CDN and causing a loop.

**Task:** outline a fix without lowering security.

**Suggested Answer:** pinpoint where TLS terminates and who owns redirects/HSTS; enforce HTTPS at the public edge, normalize forwarded scheme only from trusted proxies, and never trust arbitrary client `X-Forwarded-Proto`. Trace hops to verify no loop occurs and confirm browsers receive STS over valid HTTPS.

### Exercise F — Preload Rollback

A domain is already on the preload list. An operator removes the HSTS line from Nginx assuming browsers will revert to HTTP within minutes.

**Question:** where is that reasoning flawed?

**Answer:** Browsers keep forcing HTTPS from the compiled preload list shipped in releases. Removing the header does not remove the list entry. Even `max-age=0` over HTTPS will not immediately clear preloaded state. Keep HTTPS healthy, fix TLS issues, and use the official preload removal process if truly needed.

### Exercise G — Planning an HSTS Rollout

An organization has 120 subdomains, multiple ops teams, and a CDN. Draft a plan with at least six checks before enabling `includeSubDomains` at the apex.

**Suggested Answer:** inventory DNS/owners; test HTTPS and certs per host/IPv4/IPv6/port; audit legacy HTTP-only and third-party CNAMEs; verify redirects and URLs/callbacks; assign single HSTS owner between CDN and Nginx; test 2xx/3xx/4xx/5xx, WSS, and login flows; monitor certs/expiry; stage canary rollout; prepare rollback and domain-owner sign-off.

## 15. Final Checklist Before Enabling `includeSubDomains` / `preload`

- [ ] Understand HSTS is a browser policy received over **valid HTTPS**, not a header added on port 80.
- [ ] Tested with short `max-age` and stepped up based on evidence; never blindly enabled one year on day one.
- [ ] Inventoried **all subdomains** under the target `includeSubDomains` hostname, including deep branches, wildcard DNS, and third-party-operated names.
- [ ] All subdomains/browser-facing services and active ports support valid HTTPS; no affected HTTP-only web ports remain.
- [ ] Certificate SAN/chain/SNI, IPv4/IPv6, DNS, and automated renewal verified.
- [ ] Redirect routes, login/callbacks, cookies, mixed content, WSS, and APIs work cleanly over HTTPS.
- [ ] Base domain serves HTTPS and emits STS on redirect responses when submitting base for preloading.
- [ ] Single HSTS owner established (CDN/LB/Nginx/backend) with no duplicate/conflicting headers.
- [ ] `add_header ... always` active across every location, including errors/redirects; real header inheritance verified.
- [ ] `curl` confirms headers over HTTPS **without skipping TLS verification**; browser tests confirm client-side upgrades.
- [ ] `includeSubDomains` signed off by all service owners across actual DNS scope.
- [ ] For `preload`, reviewed official current criteria, verified `max-age`, `includeSubDomains`, `preload` token, and submission process.
- [ ] Understand the `preload` token **does not mean** browsers have preloaded the domain; status must be verified post-distribution.
- [ ] Rollback plan accounts for cached browser policies, parent policies, and lengthy preload removal timelines.
- [ ] Monitoring in place for TLS/certs/redirects/5xx plus a runbook to keep HTTPS healthy once policy is learned.
- [ ] Deploying only on domains with clear ownership, DNS control, and long-term HTTPS commitment.

---

### Remember

**HSTS prevents browsers that learned the policy from falling back to HTTP for a protected hostname.** `max-age` sets the duration, `includeSubDomains` extends scope to every child domain, and `preload` is part of **the preload registration process**—not an instant switch inside Nginx.

Before enabling `includeSubDomains`, confirm **the entire corresponding DNS subtree** operates safely over HTTPS, including legacy tools, internal endpoints, third-party names, IPv6, non-standard ports, and login/streaming flows. Before submitting `preload`, also satisfy all preload program rules and accept that **you cannot roll back immediately by deleting a header**.

Roll out gradually, emit HSTS over **valid HTTPS** with properly scoped `add_header ... always`, test every route and error path, and maintain reliable cert issuance/renewal. Enforcing HTTPS broadly is safe only when infrastructure is ready and the organization can sustain that commitment long term.
