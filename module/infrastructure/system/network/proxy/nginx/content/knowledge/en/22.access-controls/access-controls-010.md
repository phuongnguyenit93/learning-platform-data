# Security Headers, CSP, and Application Owner Responsibilities

Nginx frequently sits at the boundary between browsers and applications, enabling it to add or forward security-related HTTP response headers. These headers help browsers handle content more safely, restrict certain forms of page embedding, govern which resource origins may be loaded, and remember HTTPS policies. However, header configuration is effective only when it aligns with how the application actually works.

**Content Security Policy (CSP)** is a prime example. Nginx can emit a static policy, yet only the application owner fully understands where pages must load scripts, styles, images, APIs, and embedded content from; they must also manage nonces or hashes if the application uses inline scripts/styles. Thus, platform teams and application owners must agree on who owns each header, how testing is done, and the change process.

## 1. What Do Security Headers Protect?

HTTP response headers convey instructions from the server to the user agent, usually a browser. Browsers can use those instructions to restrict risky behaviors or choose how to process content.

| Header | Purpose | Deployment Notes |
|---|---|---|
| **Strict-Transport-Security** (HSTS) | Instructs browsers to prefer HTTPS for the domain over the policy duration | Emit only over HTTPS; evaluate carefully before applying across all subdomains |
| **Content-Security-Policy** (CSP) | Restricts origins for scripts, styles, images, fonts, connections, frames, and other resource types | Must be based on the application's actual resources |
| **X-Content-Type-Options: nosniff** | Prevents browsers from MIME-sniffing in specified contexts | The application must still return accurate `Content-Type` |
| **Referrer-Policy** | Controls URL details sent in `Referer` during navigation/resource loads | Choose a level balancing analytics and privacy |
| **Permissions-Policy** | Restricts page usage of browser features such as camera, microphone, or geolocation | Does not grant permission instead of users; configure per features actually used |
| **X-Frame-Options** | Restricts framing of the page by other websites | CSP `frame-ancestors` is more flexible; this header mainly supports legacy browsers |

A baseline configuration typically includes `nosniff`, `Referrer-Policy`, and `Permissions-Policy` tailored to the application. CSP must be built and tested separately. HSTS should be enabled only once HTTPS is operating stably on the relevant hostnames.

Headers do not replace authentication, authorization, input validation, output encoding, CSRF protection, or software patching. They form a browser-side defense layer and must be combined with application, API, backend, and infrastructure security.

## 2. Commonly Used Headers

### 2.1. X-Content-Type-Options

Example:

~~~http
X-Content-Type-Options: nosniff
~~~

This header instructs browsers not to guess content types in contexts where MIME sniffing is blocked. That reduces the risk of a file served with an unsuitable MIME type being interpreted in an unintended manner.

The application owner must still return exact `Content-Type` headers, such as `text/html; charset=utf-8` for HTML, `application/javascript` for JavaScript, and proper MIME types for images, fonts, or JSON. `nosniff` cannot fix responses with wrong MIME types; in some cases, the browser will refuse to load that resource.

### 2.2. Referrer-Policy

Example:

~~~http
Referrer-Policy: strict-origin-when-cross-origin
~~~

This policy typically sends the full source URL on same-origin navigations, sends only the origin on cross-origin HTTPS navigations, and sends no referrer when downgrading from HTTPS to HTTP. Policy selection must balance privacy and telemetry requirements.

If URLs carry tokens, sensitive identifiers, or personal data in query strings, the application should avoid placing those values in URLs. Referrer policy reduces how much information may be shared, yet is not a secret-hiding mechanism for URLs.

### 2.3. Permissions-Policy

Example restricting certain features across the document:

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=()
~~~

The value `()` means no origins are allowed to use those features within policy scope. If the application needs camera, microphone, or geolocation, the application owner must identify exact permitted origins and scopes. Do not copy an all-denying policy onto websites that need those features to function.

### 2.4. X-Frame-Options and frame-ancestors

Two common options for `X-Frame-Options` are:

~~~http
X-Frame-Options: DENY
~~~

or:

~~~http
X-Frame-Options: SAMEORIGIN
~~~

`DENY` forbids framing the page; `SAMEORIGIN` permits only the same origin. For modern applications, CSP `frame-ancestors` provides finer control:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

Or disallow all websites from embedding the page:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

`frame-ancestors` must be delivered via an HTTP response header; declaring it in a `<meta>` tag has no effect. If legacy browser support is needed, you can also emit `X-Frame-Options` with a compatible policy. Avoid setting conflicting values across both headers.

### 2.5. Strict-Transport-Security (HSTS)

Example one-year policy for the current hostname:

~~~http
Strict-Transport-Security: max-age=31536000
~~~

Browsers remember the policy and automatically upgrade subsequent HTTP visits to HTTPS for `max-age`. HSTS is accepted by browsers only over valid HTTPS responses; adding this header to an HTTP virtual host does not produce the same effect.

Add `includeSubDomains` only after confirming **every subdomain in scope** supports HTTPS. A legacy HTTP-only subdomain can become inaccessible to users once browsers cache the policy. `preload` is a broader operational commitment and should not be enabled by habit; it requires meeting preload list criteria and maintaining HTTPS long-term.

HSTS does not replace HTTP-to-HTTPS redirects. Port-80 virtual hosts typically redirect:

~~~nginx
server {
    listen 80;
    server_name app.example.com;

    return 301 https://$host$request_uri;
}
~~~

Place HSTS in the HTTPS virtual host once certificates, renewals, and all traffic flows are stable.

## 3. Building a Content Security Policy

CSP lets site owners declare which sources may load or execute inside a document. If the policy is stricter than what the application needs, browsers block legitimate resources; if overly broad, CSP provides little risk reduction.

### 3.1. Key Directives

| Directive | Controls |
|---|---|
| `default-src` | Fallback source for many resource types when specific directives are omitted |
| `script-src` | JavaScript permitted to load or execute |
| `style-src` | CSS permitted to load or apply |
| `img-src` | Image sources |
| `font-src` | Font sources |
| `connect-src` | Destinations scripts may connect to, such as fetch, XHR, WebSocket, and EventSource |
| `media-src` | Audio/video sources |
| `frame-src` | Sources embedded inside frames |
| `frame-ancestors` | Websites permitted to embed the current page |
| `object-src` | Plugin/object sources; usually set to `'none'` |
| `base-uri` | Valid base URLs for the `<base>` tag |
| `form-action` | Destinations to which forms may submit data |
| `upgrade-insecure-requests` | Instructs browsers to upgrade insecure resource URLs to HTTPS where supported |

A starting policy for an application loading resources solely from the same origin might look like:

~~~http
Content-Security-Policy: default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'
~~~

This is an **example to begin inventorying**, not a policy to apply verbatim to every application. If the application loads images from a CDN, calls cross-origin APIs, uses WebSockets, embeds maps, or integrates payment providers, the application owner must add exact sources to the respective directives. Add only necessary origins and avoid broad wildcards like `*`.

Special source values have specific meanings:

- **`'self'`**: same origin as the document.
- **`'none'`**: allows no sources for that directive.
- **`'unsafe-inline'`**: allows inline scripts or styles accordingly; weakens CSP benefits and should be avoided if possible.
- **`'unsafe-eval'`**: allows string-to-code execution mechanisms like `eval`; do not enable without an evaluated application requirement.
- **`data:`**: allows `data:` URLs in the declared directive; add only when genuinely required.

Never treat `default-src 'self'` as proof every resource is safe. Review every directive individually, since defaults apply to some resource types while not replacing every specialized directive.

### 3.2. Nonces and Hashes Must Match Application-Generated Content

Some applications contain inline scripts or inline styles. Safer practice is moving code into same-origin files or using appropriate nonces/hashes.

- **Nonce:** an unpredictable random value generated freshly per HTML response. The application inserts the same nonce into trusted script/style tags and into that response's CSP header.
- **Hash:** CSP contains the cryptographic hash of the exact allowed inline content. Whenever content changes, the hash must be recomputed and updated.

Example nonce directive form:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-<RANDOM_PER_RESPONSE>'
~~~

`<RANDOM_PER_RESPONSE>` is an illustrative placeholder only. Each response needs a strong random nonce matching identically between header and HTML. Never hardcode a static nonce in Nginx configuration files, and never use predictable timestamps or request IDs as nonces. An ordinary Nginx reverse proxy lacks sufficient context to know which scripts in HTML are trustworthy; the application is responsible for generating nonces, embedding them in markup, and emitting the matching CSP.

Hashes must likewise stay synchronized between HTML content and headers. Platform teams can help forward or observe headers, yet application owners must manage permitted content.

### 3.3. Distinguishing CSP from CORS and Access Control

These mechanisms answer different questions:

- **CSP:** Which origins may a document load resources from or connect to?
- **CORS:** Will the browser allow JavaScript on one origin to read responses from another origin?
- **Authentication/authorization:** Who is the caller and are they permitted to perform an action or read data?
- **Nginx allow/deny or authentication:** Which requests may pass through the proxy layer based on IP or configured auth mechanisms?

For example, adding an API origin to `connect-src` only allows the page to attempt connecting to that origin under CSP; it grants no permission to read API data. The API must still enforce authentication, authorization, and CORS properly.

CSP also does not replace output encoding, input validation/sanitization, dependency management, or XSS prevention in code. If an application has an injection flaw, CSP can reduce exploitability somewhat, yet does not fix the root cause.

## 4. Dividing Responsibilities Between Nginx and Application Owners

Header settings often pass through multiple layers: application, framework, reverse proxy, ingress, or CDN. Without clear ownership, the same header may be added twice, overwritten, or conflict.

| Task | Platform/Nginx Team | Application Owner |
|---|---|---|
| Shared baseline headers such as `nosniff` | Propose, deploy, and maintain at proxy layer if agreed | Confirm compatibility with application responses |
| HSTS and HTTPS redirects | Manage virtual hosts, TLS, redirects, and domain scope | Confirm domains, subdomains, and integration flows |
| CSP | May forward, emit app-approved static policies, or provide test environments | Inventory resource origins, define directives, nonces/hashes, reporting endpoints, and triage violations |
| Referrer/Permissions Policy | Provide baseline standard defaults | Specify business requirements and required browser features |
| Post-change testing | Verify proxied responses, status codes, and operational logs | Test UI flows, third-party integrations, and browser errors |
| Exception approvals | Assess infrastructure-layer impact | Justify need and take ownership of content exceptions |

The practical rule is **one clearly defined source of truth per header**. For example, if the application generates dynamic nonce-based CSP, Nginx must forward that header without emitting a conflicting static CSP. If the organization chooses Nginx to manage certain static headers, the application must know that policy so it does not emit duplicates.

Before making changes, agree on:

1. Which headers the application emits versus which the proxy emits.
2. Whether CSP is in enforce or report-only mode.
3. Which third-party sources are permitted and who approves new sources.
4. Who receives and triages CSP violation reports.
5. Testing procedures, rollout timing, and rollback plans if UI resources are blocked.

## 5. Configuring Headers in Nginx

### 5.1. Static Policy Example on an HTTPS Virtual Host

Suppose the application at `app.example.com` loads scripts, styles, images, and APIs only from the same origin, with no inline scripts or third-party embeds. Create a snippet file:

**/etc/nginx/snippets/security-headers.conf**

~~~nginx
add_header X-Content-Type-Options "nosniff" always;
add_header Referrer-Policy "strict-origin-when-cross-origin" always;
add_header Permissions-Policy "camera=(), microphone=(), geolocation=()" always;
add_header X-Frame-Options "DENY" always;

add_header Content-Security-Policy "default-src 'self'; base-uri 'self'; object-src 'none'; frame-ancestors 'none'; form-action 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; connect-src 'self'" always;

add_header Strict-Transport-Security "max-age=31536000" always;
~~~

Then include the snippet in the HTTPS virtual host:

~~~nginx
upstream app_backend {
    server 127.0.0.1:3000;
}

server {
    listen 443 ssl;
    server_name app.example.com;

    ssl_certificate     /etc/letsencrypt/live/app.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/app.example.com/privkey.pem;

    include /etc/nginx/snippets/security-headers.conf;

    location / {
        proxy_pass http://app_backend;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
}
~~~

Certificate paths and backend addresses in the example are illustrative; substitute your environment's configuration. Use this static CSP policy only once the application owner confirms resource origins match. If the application has dynamic CSP, remove the static CSP line from the snippet and let Nginx forward the application-emitted policy.

HSTS in the example applies to the current hostname. Add `includeSubDomains` only after inventorying and ensuring every subdomain operates over HTTPS. If not ready to commit to one year, start with a shorter `max-age` during rollout and increase gradually after validation.

### 5.2. Caution with add_header and Inheritance in Locations

Nginx inherits `add_header` directives from parent levels only when the current level **declares no add_header directives at all**. Thus, if a virtual host sets multiple headers yet a child location adds `add_header Cache-Control ...`, the server-level headers may stop being inherited inside that location.

Example easily causing missing headers:

~~~nginx
server {
    add_header X-Content-Type-Options "nosniff" always;
    add_header Referrer-Policy "strict-origin-when-cross-origin" always;

    location /assets/ {
        add_header Cache-Control "public, max-age=3600";
    }
}
~~~

Inside `location /assets/`, declaring `Cache-Control` prevents server-level `add_header` directives from being inherited. If the location needs that header set, re-include the snippet in the location:

~~~nginx
location /assets/ {
    include /etc/nginx/snippets/security-headers.conf;
    add_header Cache-Control "public, max-age=3600";
}
~~~

Note: `add_header` directives declared directly within the same level still apply per Nginx rules. Audit every location with custom headers, especially static file locations, error pages, or special endpoints.

The `always` parameter instructs Nginx to add headers across response status codes regardless of `add_header`'s default status set. It helps ensure headers still appear on Nginx-generated error responses. Test both upstream-returned errors and proxy-generated errors.

### 5.3. Avoiding Duplicate Headers from Upstreams

If the backend already emits `X-Content-Type-Options`, `Referrer-Policy`, or CSP, adding a header with the same name at Nginx can result in duplicate values or unintended combined policies. First choose one owner for that header.

If Nginx is designated to emit a static header, explicitly hide the matching upstream header in the proxy location:

~~~nginx
location / {
    proxy_hide_header X-Content-Type-Options;
    proxy_hide_header Referrer-Policy;

    proxy_pass http://app_backend;
}
~~~

Hide only the exact headers Nginx replaces. Never hide application-generated CSP carrying nonces/hashes or page-specific policies. Never use `proxy_hide_header` as a quick fix without knowing what policies the backend emits.

If the application owns CSP, let Nginx forward CSP from upstream and do not declare another CSP at the proxy. This is critical for nonces: the header and HTML must match in the same response.

### 5.4. Testing CSP in Report-Only Mode

Before enforcing CSP, you can emit `Content-Security-Policy-Report-Only` so browsers log violations without blocking resources. Example test policy:

~~~nginx
add_header Content-Security-Policy-Report-Only "default-src 'self'; object-src 'none'; base-uri 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self'" always;
~~~

In practice, configure a reporting mechanism compatible with your browsers and systems, such as `report-to` with `Reporting-Endpoints`, or `report-uri` for browsers still supporting legacy mechanisms. The reporting endpoint must be operated by the application owner, accept the right format, enforce rate limits, and avoid storing unnecessary sensitive data.

Report-Only does not block resources. The application team must review violations in the browser Console and reports, classifying legitimate sources, unwanted sources, and overly strict rules. Only after addressing dependencies and thorough testing should you switch to `Content-Security-Policy` for enforcement.

Avoid running an old enforced CSP alongside a new report-only CSP without understanding the impact: the active enforced policy still blocks resources while report-only only adds telemetry.

## 6. Verifying Headers After Deployment

### 6.1. Syntax Check and Reload

After editing configuration:

~~~bash
sudo nginx -t
sudo systemctl reload nginx
~~~

`nginx -t` validates syntax and file accessibility. Reload only after validation succeeds. Then inspect responses via the actual hostname to confirm requests flow through the right virtual host and proxy.

### 6.2. Inspecting Response Headers

Use GET discarding the body to inspect headers:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/
~~~

Also test a non-existent URL to inspect headers on 404 responses:

~~~bash
curl -sS -D - -o /dev/null https://app.example.com/this-path-should-not-exist
~~~

Check the HTTP redirect:

~~~bash
curl -sS -D - -o /dev/null http://app.example.com/
~~~

HTTP responses should redirect to HTTPS as designed. HSTS must be verified on HTTPS responses; browsers do not remember HSTS from plain HTTP responses.

Do not test only the homepage. Check HTML, static assets, APIs, error pages, redirects, and locations declaring custom `add_header` directives. Confirm each header appears exactly once with no conflicting values.

### 6.3. Checking in the Browser

Open Developer Tools:

- **Network:** select the HTML document and inspect Response Headers; check status code, CSP, HSTS, and other headers.
- **Console:** look for CSP violation messages, blocked resources, mixed content, or integration errors.
- **Application/Security:** inspect HTTPS connection status and security policies recorded by the browser, depending on browser.

A 200 status does not guarantee CSP works properly. The page may load while specific scripts, fonts, APIs, or iframes are blocked; test real business flows.

## 7. Common Errors and Remedies

| Symptom | Possible Cause | Inspection / Remedy |
|---|---|---|
| Header appears twice | Both application and Nginx emit it | Pick one owner; use `proxy_hide_header` only when proxy truly replaces upstream header |
| Header present on homepage yet missing in one location | Location defines custom `add_header`, stopping parent inheritance | Re-include snippet or organize header config consistently in that location |
| Header missing on 404/500 | Missing `always`, or response handled by another location | Check status and location; add `always` where appropriate |
| Scripts/fonts/APIs blocked | CSP omits required origin or directive | Read CSP violation, verify legitimate origin, update exact directive |
| CSP nonce mismatch | Header nonce differs from HTML nonce, or wrongly cached/reused | Let application generate unique nonce per response; audit cache and rendering |
| HSTS breaks subdomains | `includeSubDomains` enabled while some subdomains lack HTTPS | Inventory domains before enabling; prepare recovery plan and wait for browser cache expiry |
| Page cannot be framed | `frame-ancestors 'none'` or `X-Frame-Options: DENY` conflicts with needs | Verify allowed embedding origins and update policy per approved requirements |
| CSP Report-Only yields no reports | Missing reporting endpoint, wrong endpoint, or unsupported browser config | Check `report-to`/`Reporting-Endpoints` or compatible mechanism, confirm endpoint receives requests |

Some errors surface only in specific browsers or integration flows. Never relax CSP with wildcards, `'unsafe-inline'`, or `'unsafe-eval'` as soon as an error appears. First identify the resource, its origin, and why the application requires it.

## 8. Practice Exercise: Staged CSP Rollout

**Scenario:** A web application runs behind Nginx. Pages use same-origin JavaScript, load images from a CDN, call an API at `api.example.com`, and may contain inline scripts from a legacy library.

**Execution:**

1. The application owner inventories required resources: scripts, styles, images, fonts, APIs, WebSockets, iframes, and third-party services.
2. Identify exact origins per group. For example, CDN images from `img.example-cdn.com`; API at `https://api.example.com`. Never allow an entire domain when only one host is needed.
3. Draft the candidate CSP starting with `default-src 'self'`, `object-src 'none'`, `base-uri 'self'`, then declare specialized directives—for example, `img-src 'self' https://img.example-cdn.com` and `connect-src 'self' https://api.example.com`.
4. Emit `Content-Security-Policy-Report-Only` and configure a reporting endpoint. Test all critical business workflows in browsers, not just the login page.
5. Triage each violation. If an inline script is required, prefer moving it to a file or implementing application-managed nonces/hashes. If an unfamiliar source is unnecessary, investigate and remove it instead of allowlisting.
6. The application owner approves the final policy. The platform team confirms Nginx forwards headers properly, emits no duplicate CSP, and preserves headers across required statuses/locations.
7. Switch to `Content-Security-Policy` to enforce during a monitored rollout. If business functionality breaks, roll back policy per the agreed procedure and analyze violations before the next attempt.

**Completion criteria:**

- Security headers appear accurately on expected HTTPS responses.
- No duplicate headers or conflicting CSPs exist.
- Legitimate resources across critical flows load successfully.
- CSP violations are triaged with clear ownership for remediation.
- HSTS applies only across domain scopes confirmed ready for HTTPS.
- The application continues enforcing authentication, authorization, and input validation independently of headers.

## 9. Self-Check Questions

1. Why can `X-Content-Type-Options: nosniff` not replace the application returning an accurate `Content-Type`?
2. When can `includeSubDomains` be enabled in HSTS, and what is the risk of enabling it too early?
3. How does `frame-ancestors` differ from `frame-src`?
4. Why should Nginx not configure a static fixed nonce for CSP?
5. If a location declares `add_header Cache-Control`, what can happen to headers declared at the server level?
6. What distinct problems do CSP, CORS, and authentication/authorization solve?
7. Why test CSP in Report-Only mode before enforcing it?

Security headers are effective only when policies reflect the real application and are verified on actual responses. Nginx can manage shared baseline headers, HTTPS, and response forwarding; application owners must identify valid resources, author CSP, manage nonces/hashes, and triage violations. Clear division of responsibility prevents duplicate policies, reduces UI breakage risk, and keeps the proxy layer aligned with application security.
