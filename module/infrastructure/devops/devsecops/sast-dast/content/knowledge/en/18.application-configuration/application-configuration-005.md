# Inspecting Redirect Policies and Trusted Host Headers

An application can authenticate users properly, parameterize all SQL queries, and still suffer serious security issues if it **misplaces trust in redirect destinations or hostnames supplied by HTTP clients**. For example, an application accepts `?next=...` and echoes it straight into the `Location` header; or it uses `Host`/`X-Forwarded-Host` to build password-reset links sent via email. Without trust-boundary controls, an address chosen by the request sender can appear in responses or links that users trust as originating from the official service.

Two questions must be kept separate: **Which destinations is the application allowed to redirect to?** and **Which component is the application allowed to trust for hostname/scheme/port?** Validating `Host` does not fix an open redirect through `next`; conversely, restricting `next` does not prevent an app from building absolute URLs from an unverified `Host`. In architectures with CDNs, reverse proxies, API gateways, and Spring Boot, you must also know which layer processes `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto`.

This lesson belongs to the **Application Configuration** chapter of the **DEVSECOPS_SAST_DAST** module. We combine **SAST** via Semgrep/CodeQL to trace data flows from requests to redirect headers or URL builders; **DAST** via OWASP ZAP, cURL, and browser tests to verify runtime behavior; and then evaluate false alerts, scan limitations, and **CI/CD** enforcement.

> **Safety boundary:** test strictly in authorized labs/staging environments using synthetic domains and accounts—never generate real password-reset links or send emails to real users. Unfamiliar hostname examples use `example.test` solely to observe whether the app rejects or preserves canonical targets; they are not instructions to route traffic to unapproved systems.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Describe the roles of HTTP `Host`, HTTP/2 `:authority`, `Forwarded`/`X-Forwarded-*`, HTTP `Location`, and application origin policy.
2. Distinguish **open redirect**, **Host header injection/poisoning**, **password-reset link poisoning**, **cache-related risks**, and **legitimate configured redirects**.
3. Design hostname/origin allowlists, configure a **canonical public origin**, and define **trusted reverse proxy** boundaries.
4. Distinguish **relative**, **same-origin**, **approved cross-domain**, and user-controlled redirects; understand `301/302/303/307/308` semantics.
5. Recognize the risks of constructing absolute URLs via `request.getServerName()` or unverified headers.
6. Design controlled tests for `next/returnUrl` parameters, unusual Host requests, proxy forwarding, password-reset links, and OAuth/OIDC callbacks in a lab.
7. Interpret Semgrep/CodeQL/ZAP findings along **source → validation → sink**, classifying false positives/false negatives and untested coverage.
8. Integrate traceable tests into CI/CD quality gates without leaking tokens, cookies, or sensitive reset links into logs.

## 2. HTTP Components Involved in Trust Boundaries

### 2.1. `Host` and `:authority`: What the Client Requests

In HTTP/1.1, the `Host` header specifies the target hostname and port of the request; for example:

```http
GET /account/profile HTTP/1.1
Host: app.staging.example.test
Cookie: SESSION=<test-session-managed-by-browser>
```

In HTTP/2, authority information is typically carried by the `:authority` pseudo-header. When requests traverse gateways, the backend server may observe a `Host` value transformed per proxy configuration. **The hostname inside a request is not an authenticated application secret**: it may be client-chosen input and must be validated against allowed hosts/routes.

Do not equate the domain in `Host` with **DNS, TLS certificates, SNI, the Origin header, or user permissions**. They relate yet serve distinct functions; checking one does not automatically validate all the others.

### 2.2. `Forwarded`/`X-Forwarded-Host` Can Introduce "Another Host"

When HTTPS terminates at a reverse proxy that forwards traffic internally to the app, the app may need the **public scheme/host/port** to build redirects, absolute URLs, or callbacks. Some systems use:

```http
GET /account/profile HTTP/1.1
Host: orders-service.internal
Forwarded: proto=https;host=app.staging.example.test
X-Forwarded-Host: app.staging.example.test
X-Forwarded-Proto: https
X-Forwarded-Port: 443
```

This is an **illustrative proxy flow**, not a requirement to send every header simultaneously. `Forwarded` is a standardized syntax; `X-Forwarded-*` is a widespread convention with variants. If internet clients can arbitrarily supply these headers and the backend trusts them immediately, untrusted values can override the gateway-verified host.

**Rule:** trust forwarded headers only when requests arrive from a **trusted proxy**, and that proxy **strips/overwrites** client-supplied values per policy. Letting the internet freely set `X-Forwarded-Host` while the app reads it as trusted input is a common misconfiguration.

### 2.3. `Location`: Outcome of a Redirect Decision

The server signals a redirect via a 3xx status code and `Location` header:

```http
HTTP/1.1 302 Found
Location: /dashboard
Cache-Control: no-store
```

A **relative** `Location` like `/dashboard` usually avoids guessing the hostname server-side. Conversely, `Location: https://app.staging.example.test/dashboard` is an absolute URL and must derive from a **verified origin source**. When redirects depend on client parameters, you must enforce **which destinations are allowed**, not blindly concatenate strings.

### 2.4. Data Flow Diagram

```mermaid
flowchart TD
    A[HTTP client / browser] --> B[Host, URL, query, Forwarded headers]
    B --> C[CDN / ingress / reverse proxy]
    C --> D{Host + forwarding policy valid?}
    D -->|No| X[Reject or handle per policy]
    D -->|Yes| E[Spring/API application]
    E --> F{Redirect destination permitted?}
    F -->|Yes| G[Location: relative path or allowlisted origin]
    F -->|No| H[Safe fallback / input error]
    E --> I[Email, callback, absolute URL builders]
    I --> J[Configured canonical public origin]
```

In this flow, both **gateway** and **application** need appropriate controls. Enforcing validation at only one layer while other access paths bypass that layer leaves a gap; hence you must know the **actual deployment routing**.

## 3. Redirect Policy: Valid vs. Invalid by Context

### 3.1. Internal Redirects and the `next` Parameter

Applications often return users to their previous page after login, e.g., `/login?next=/orders`. This is legitimate when `next` is treated as **a target from an allowed set**. Risk emerges when the server uses the raw input directly:

```java
// Uncontrolled pattern: do not use in applications.
@GetMapping("/continue")
public String continueTo(@RequestParam String next) {
    return "redirect:" + next;
}
```

If the framework accepts absolute targets or network-path references, direct concatenation can allow redirects outside policy. Neither XSS nor SQL injection is required to create an **open redirect**.

### 3.2. Cross-Domain Redirects Are Sometimes Legitimate

Not every cross-origin redirect is a vulnerability. OAuth/OIDC, SSO, sandbox payment gateways, or support providers may legitimately send users to another origin. Policy must specify:

- **exactly which origins or redirect URIs are allowed**;
- who maintains the registry and how changes happen;
- which paths may append query parameters and parameter sources;
- whether `state`, PKCE, and session-bound callback validation are required;
- whether credentials, tokens, or sensitive data may be sent to that target.

Never adopt "allow any HTTPS URL" as a security policy: HTTPS describes transport security only, not whether the destination is trusted or owned by your organization.

### 3.3. Redirect Status Codes Are Not Identical

| Status | General Meaning | What to Inspect |
| --- | --- | --- |
| `301 Moved Permanently` | Permanent redirect, potentially cached | Does target match canonical host and scheme? |
| `302 Found` | Standard redirect; clients may change method for compatibility | Do not confuse original POST with post-redirect GET |
| `303 See Other` | Directs client to fetch another resource, usually GET after POST | Fits Post/Redirect/Get when intended |
| `307 Temporary Redirect` | Temporary redirect, **preserves method/body** | Prevent leaking bodies to out-of-policy hosts |
| `308 Permanent Redirect` | Permanent redirect, **preserves method/body** | Extra caution with POST containing sensitive data |

An application must not use 307/308 to forward requests carrying sensitive bodies to an unapproved origin. HTTP-to-HTTPS redirects may be valid, yet verify live behavior rather than assuming HSTS automatically fixes bad `Location` policies.

### 3.4. Do Not Equate Open Redirects with User-Chosen External Navigation

If a user intentionally clicks an external link, that is not inherently a vulnerability. The test for an open redirect finding is: **can an endpoint users identify as belonging to the service be manipulated to emit a redirect to a policy-forbidden destination**, and how can it be abused in a real attack chain?

Severity must reflect trust source, context, redirect path, carried data, and abuse potential—**never simply returning HTTP 302**.

## 4. Host Header Injection and Potential Consequences

### 4.1. Password-Reset Link Poisoning

An application builds a password-reset email by reading the hostname from the request:

```java
// Risky example: unverified request host becomes the URL's origin.
String origin = request.getScheme() + "://" + request.getHeader("Host");
String resetUrl = origin + "/account/reset?token=" + resetToken;
emailService.sendResetLink(testEmail, resetUrl);
```

If the `Host` or forwarded host header can be influenced by the caller and the app uses it to build URLs, links can point to an **unauthorized origin**. This is especially severe when links carrying sensitive tokens are delivered inside emails with official branding; recipients may trust the email sender while the link destination has changed.

**The proper approach** is configuring a controlled public origin at deployment time and using only that origin for absolute URLs. Recovery tokens must be short-lived, single-use, and omitted from logs. This lesson uses fake emails/addresses only; never trigger reset emails for real accounts during testing.

### 4.2. Redirects Based on Uncontrolled Hostnames

A middleware "redirecting all requests to HTTPS" might construct:

```text
Location: https://<Host from request>/<current path>
```

If arbitrary `Host` headers are accepted, the middleware may emit redirects to out-of-policy hosts rather than the canonical origin. This is a **trust boundary** issue, distinct from an open redirect via `next`, even though both surface in the `Location` header.

### 4.3. Absolute URLs in Emails, Webhooks, and Notifications

Other places commonly reading host from requests:

- account confirmation, password-reset, or magic-login emails;
- document download links, share/invite paths, and notification URLs;
- callback URLs sent to third-party systems;
- canonical URLs in HTML, Open Graph metadata, or sitemaps;
- server-generated asset links or subdomain redirects.

Not every absolute URL carries secrets. Yet whenever users can choose the generated host and recipients **trust it as an official link**, evaluate content and phishing policies. An external URL **does not prove token theft on its own**; consider email delivery capability, whether users receive/click links, and actual mitigating controls.

### 4.4. Cache-Related Poisoning: Requires Separate Evidence

A reverse proxy/CDN may cache responses keyed by path and certain headers. If the application uses untrusted `Host`/`X-Forwarded-Host` to render links or `Location`, and a cache serves that response to other requests due to a **cache key omitting relevant inputs**, cache poisoning can occur.

**Never conclude cache poisoning merely because one request returned an odd link.** You must confirm an active cache exists, inspect key/vary rules, verify the response was stored, prove another user's request receives it, and assess sensitivity. If testing live cache interaction is unauthorized, log **needs review** rather than attempting to alter public caches.

### 4.5. Tenant Routing and Host-Based Authorization

Multi-tenant apps sometimes map hostnames to tenants, e.g., `tenant-a.staging.example.test`. Here, host not only builds URLs but also **participates in selecting data and permissions**. Verify:

- is tenant identity mapped from an **allowlisted/gateway-authenticated host** or an arbitrary client header?
- is the tenant bound to the server-side authenticated principal?
- do customer custom domains enforce ownership/DNS verification and lifecycle revocation?
- can the backend be called directly with another host bypassing edge policy?
- do caching and cookie domains isolate tenants properly?

**Hostname never replaces object authorization.** Even on tenant A's valid host, services must verify the user is authorized for the specific resource within A.

## 5. Trust Boundaries for Host and Forwarded Headers

### 5.1. The "Client → Proxy → Backend" Model

```mermaid
flowchart LR
    C[Client / Internet] --> E[Edge Host allowlist & TLS policy]
    E --> P[Trusted reverse proxy]
    P -->|Overwrites host/proto headers per policy| A[Backend application]
    A --> U[Canonical public origin in configuration]
    A --> R[Validated redirect & URL builders]
```

If clients can reach the backend directly, bypass the proxy, or pass through another proxy that fails to sanitize forwarded headers, this model **no longer holds across all paths**. Apply network restrictions and consistent policies across ingress and backend matching the live topology.

### 5.2. Selecting Valid Hosts

A single-domain app typically maintains a specific allowlist, e.g., `app.staging.example.test`. When validating, consider:

1. **Scheme** requires HTTPS, with exceptions strictly in approved test environments.
2. **Hostname** must match the approved set using normalized exact comparison, never `contains("example.test")` or ambiguous substring/suffix checks.
3. **Port** must belong to permitted public ports; default 443/80 must be handled explicitly per scheme to prevent unexpected URLs.
4. **Subdomains** allowed only with clear wildcard policies and reliable ownership/tenant mappings.
5. **IDN/Unicode** handled with consistent host normalization (e.g., IDNA via trusted libraries), never custom regexes replacing DNS parsers.
6. **IPv6 literals**, trailing dots, and letter casing handled deliberately by policy.
7. **Duplicate or malformed headers** rejected or normalized consistently by HTTP parsers/proxies; never permit gateway and backend to interpret authority differently.

Simple string comparison may work for **one fixed ASCII hostname at the edge**, yet supporting multiple hostnames/ports/IDNs demands explicit **parsers and policies** tested against your actual reverse proxy and framework. Avoid ad-hoc "normalization" that accidentally turns untrusted names into accepted ones.

### 5.3. Never Trust Unsourced `X-Forwarded-Host`

Browser requests can include `X-Forwarded-Host` as an arbitrary header. If the reverse proxy fails to strip/overwrite it and the backend prioritizes it, clients can alter backend-generated URLs. Controls include:

- accept backend requests strictly from authenticated/network-restricted proxies;
- at the edge, **strip forwarded headers clients are not allowed to supply**;
- set or overwrite public host/proto headers from ingress-verified metadata;
- restrict trusted proxy lists inside frameworks/gateways;
- confirm no bypass route ignores the policy;
- for security-sensitive URLs, prefer a **configured fixed public origin** instead of inferring from requests.

**You do not always have to preserve the client's original Host.** Some architectures set `proxy_set_header Host` to an internal backend host for routing; others preserve the original Host for multi-tenancy. Either way, **validation rules and trust sources** must stay consistent.

### 5.4. HTTP/2 `:authority` and Cross-Layer Mismatches

With HTTP/2, `:authority` may be translated into `Host` by a gateway before hitting an HTTP/1.1 backend. When conflicting authority/host values appear, ensure the gateway **picks one valid source or rejects the request**, rather than routing on one hostname while the app builds URLs from another.

Issues here are not necessarily application-level "Host header injection"; they may stem from **request routing ambiguity** or protocol translation configs. Never fire malformed requests at out-of-scope infrastructure; test gateway policies and inspect logs inside controlled labs.

## 6. Edge Configuration: Minimizing Dependence on Client Headers

### 6.1. Illustrative NGINX Example

Below is a **conceptual lab configuration**, omitting TLS certificates, upstreams, timeouts, logging policies, and complete server blocks. Never copy straight into production without operator review:

```nginx
# Default virtual host: do not serve the application for arbitrary hostnames.
server {
    listen 443 ssl default_server;
    server_name _;
    # ssl_certificate / ssl_certificate_key configured by lab.
    return 421;
}

server {
    listen 443 ssl;
    server_name app.staging.example.test;
    # TLS and access-control settings configured by lab.

    location / {
        proxy_pass http://app_backend;

        # Write only public values verified by the virtual host.
        proxy_set_header Host app.staging.example.test;
        proxy_set_header X-Forwarded-Host app.staging.example.test;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header X-Forwarded-Port 443;

        # Prevent raw client Forwarded headers from passing through automatically.
        proxy_set_header Forwarded "";
    }
}
```

In production, NGINX or gateways may inject verified dynamic values instead of pinning one hostname; handle multiple domains/tenants and SNI accurately. Equivalent mechanisms exist in Apache, Envoy, Traefik, Kubernetes Ingress, or CDNs with differing syntax. What matters is **restricting virtual hosts and rebuilding forwarded headers per trust policy**.

### 6.2. Do Not Treat Reverse Proxies as Sole Proof

If a service is reachable directly on an internal network, edge host filtering alone may not suffice. Enforce network policies, service-to-service authentication, and app-level validation. However, avoid slapping on a manual filter reading headers already transformed improperly by Spring; understand **filter ordering** and value provenance first.

### 6.3. HSTS, TLS, and HTTPS Redirects

HSTS instructs browsers to use HTTPS on subsequent connections per policy, and TLS secures the transport channel. Neither **verifies** client-supplied hostnames nor **replaces redirect allowlists**. A `Location: https://untrusted.example.test/...` redirect still warrants review even though the destination uses HTTPS.

An app generating HTTPS redirects should rely on a **trusted canonical origin** or ingress configuration, never raw `Host` concatenated into `https://...`. With 307/308, remember methods/bodies can be preserved across redirects.

## 7. Handling `next`/`returnUrl` Parameters Safely in Spring

### 7.1. Uncontrolled Pattern

```java
@Controller
class ContinueController {
    @GetMapping("/continue")
    String next(@RequestParam String next) {
        // Never pass user input directly into redirect targets.
        return "redirect:" + next;
    }
}
```

Even if the frontend "only passes internal paths", direct API callers can send any value. **Client-side validation never replaces server-side policy.**

### 7.2. Simplest Approach: Map Allowed Keys to Fixed Routes

For a small set of internal paths, accept **selection identifiers** rather than arbitrary URLs:

```java
@Controller
class SafeContinueController {
    private static final Map<String, String> DESTINATIONS = Map.of(
        "dashboard", "/dashboard",
        "orders", "/orders",
        "profile", "/account/profile"
    );

    @GetMapping("/continue")
    String next(@RequestParam(defaultValue = "dashboard") String next) {
        String path = DESTINATIONS.getOrDefault(next, "/dashboard");
        return "redirect:" + path;
    }
}
```

Here, client input **never enters `Location` directly**; it merely picks a key from an in-code lookup map. All destinations are **root-relative paths**, avoiding hostname inference from requests. Imports, real routing, and auth checks are omitted for clarity, yet the mapping principle is complete.

This does not grant permissions: if a user selects `profile`, the destination endpoint must still **enforce authentication/authorization**. Redirect keys are never authorization tokens.

### 7.3. When Dynamic URLs or Paths Are Unavoidable

If the product supports dynamic destinations unsuitable for a static map, implement a **policy parser** built on standard framework URI/URL parsers:

1. Parse the value as a URI reference rather than relying on fragile string checks.
2. Explicitly specify whether only **root-relative paths** or specific absolute origins are permitted.
3. Reject **disallowed schemes** like `javascript:`, `data:`, or non-navigational URIs.
4. Handle **network-path references** starting with `//`: browsers can interpret them as changing hosts.
5. Handle backslashes, control characters, percent-encoding, Unicode, dots, path normalization, and parser quirks per policy.
6. When allowing absolute URLs, compare **scheme + normalized host + effective port** against a canonical allowlist—never `contains`/`endsWith`.
7. Never forward query/fragment parameters holding tokens or personal data to external hosts automatically.
8. Perform **final validation where `Location` is emitted**, not only in JS prior to the request.

Never deploy a hand-rolled regex to production claiming it defeats all URL edge cases. For complex/OAuth redirects, favor well-tested framework/library controls tested against valid and invalid cases matching the live parser.

### 7.4. Post-Login Redirects and `next` Data

Auth flows often use `next=/orders` or framework-saved requests. Distinguish values saved by the **session/framework** from modifiable client-supplied URLs; prevent users from authenticating successfully only to get redirected to unapproved hosts or leak token-bearing query parameters.

Invalid `next` values can fall back to a default page or return 400 per policy. Not all systems must use one status code; what matters is **preventing out-of-policy redirects** while preserving valid UX.

## 8. Absolute URLs: Prefer a Managed Canonical Public Origin

### 8.1. Why Avoid Building URLs from Request `Host`?

Patterns like these require auditing:

```java
String host = request.getHeader("Host");
String forwarded = request.getHeader("X-Forwarded-Host");
String requestHost = request.getServerName();

String url = "https://" + host + "/account/verify?token=" + token;
```

Not every `getServerName()` call is dangerous: it can serve metrics or controlled virtual hosting. Risk arises when a request value **lacking verified provenance/trust** becomes the **authority of an absolute URL, email, redirect, tenant mapping, or security decision**.

### 8.2. Example Using Deployment-Configured Origin in Spring

One approach for single-host applications is configuring:

```yaml
# Illustrative application.yml strictly for staging/lab.
app:
  public-origin: https://app.staging.example.test
```

And building links from that origin:

```java
@Component
class PublicUrlFactory {
    private final URI publicOrigin;

    PublicUrlFactory(@Value("${app.public-origin}") URI publicOrigin) {
        this.publicOrigin = publicOrigin;
    }

    String emailConfirmationUrl(String opaqueOneTimeToken) {
        return UriComponentsBuilder.fromUri(publicOrigin)
            .path("/account/confirm")
            .queryParam("token", opaqueOneTimeToken)
            .build()
            .encode()
            .toUriString();
    }
}
```

**Deployment prerequisites:** the public origin configuration must be supplied/verified by the owner at deploy time per environment domain/scheme allowlists, never read back from request `Host`. Imports, beans, and email/token wiring are omitted. Confirmation tokens need proper lifecycles, must not be logged verbatim, and real tokens must never appear in documentation.

For **multi-tenant/custom domain** systems, a single fixed origin is insufficient. Use a **verified, tenant-bound domain registry**, selecting origins solely from that registry for the authenticated tenant rather than inferring directly from arbitrary `Host` headers.

### 8.3. Confirmation Links, Reset Links, and External Auth Systems

URLs containing codes/tokens (activation, password reset, magic links, OAuth callbacks) also require:

- sufficiently random, narrowly scoped, expiring, single-use tokens where appropriate;
- server-managed origins/paths, rejecting unverified client hosts;
- excluding tokens from logs, analytics, HAR files, or public tickets;
- `Referrer-Policy` headers and pages free of unnecessary third-party resource loads to curb URL/token leaks;
- exact `redirect_uri` registries for OAuth/OIDC, plus `state`/PKCE validation per flow role;
- verifying cookie/HTTPS policies and compatibility across SSO.

**An open redirect on a callback does not prove OAuth token theft by itself**: impact still depends on registered redirect URIs, `state`, PKCE, origin checks, and authorization server behavior. Nonetheless, non-compliant redirects must be fixed and tested independently.

### 8.4. Do Not Trust a Setting Simply Because It Says "Trusted"

In Spring Boot, forwarded header handling may be governed by settings like `server.forward-headers-strategy` with framework/native/none options depending on version. **Enable forwarded header processing only after ingress guarantees trustworthy header provenance**; the flag itself does not make raw internet headers safe.

During review, inspect filter order, proxy policies, effective host/port at URL builders, and bypass paths. Moving from localhost to staging behind a new ingress requires retesting redirects and callbacks because scheme/host values can shift.

## 9. Designing Controlled Host and Redirect Test Matrices

### 9.1. Setting Up a Verifiable Lab System

Suppose the app is deployed at `https://app.staging.example.test` behind an approved ingress. Two origins **exist within the lab environment**: `app.staging.example.test` is the canonical origin; `untrusted.example.test` is strictly a test string **disallowed by policy for redirects or official links**.

Prepare:

- staging build/commit and host policy;
- read endpoint `GET /continue?next=...` to verify redirects;
- test endpoint generating **synthetic confirmation links** without sending external emails;
- canary `GET /api/me` if routes require sessions, plus synthetic accounts;
- authorized tracing/logs to see whether requests reached the backend or were blocked at the edge;
- owner-confirmed expectations for unknown Host, `X-Forwarded-Host`, scheme, and paths.

**Do not expect every system to return the same status** for unknown Hosts. Edges may return 400, 404, 421, or another contract denial. What is mandatory is **never routing to the wrong tenant/handler or generating links/redirects to untrusted targets**.

### 9.2. Proposed Test Matrix

| ID | Input / Condition | Expected Result per Policy | Evidence |
| --- | --- | --- | --- |
| `H01` | Canonical Host, valid read request | App returns schema-compliant response | Host, method, status, build |
| `H02` | Unknown Host, same path, in lab | Rejected or app not served | Status, gateway decision, response type |
| `H03` | Canonical Host + unknown client `X-Forwarded-Host` | Client header ignored/sanitized; official URLs unaffected | Location/link stays canonical; proxy logs |
| `H04` | Canonical Host + unknown client `Forwarded: host=...` | Cannot override public authority | Canonical response, trust-chain evidence |
| `H05` | Out-of-policy scheme/port in authorized test | Rejected or properly canonicalized | Scheme, port, Location |
| `R01` | `next=dashboard` | Redirects to mapped internal path | 3xx + expected Location |
| `R02` | `next` is an absolute URL outside allowlist | Does not redirect externally; fallback/400 | 3xx/400 and Location/absence |
| `R03` | `next` starts with `//` or abnormal URI syntax | Rejected as external target | Location and URI parser outcome |
| `R04` | Invalid key name / empty `next` | Fallback or invalid input error | Functionality remains stable |
| `E01` | Lab email link with canonical Host | Link origin accurate | URL with token replaced by marker |
| `E02` | Lab email link with unknown forwarded header | Link **does not** adopt client-supplied host | Origin unchanged; no real email sent |
| `S01` | Registered SSO callback | Redirects to exact permitted URI with state check | Registry, test logs omitting codes |
| `S02` | Unregistered redirect URI | Rejected per policy | No redirect emitted carrying sensitive codes |
| `M01` | Verified multi-tenant host | Maps to matching test tenant | Identity/tenant canary and fixtures |
| `M02` | Host outside tenant registry | No cross-tenant A/B leakage | No unauthorized data returned |

IDs in this table are **illustrative test names**. Depending on architecture, an organization may lack SSO or multi-tenancy; mark **not applicable with rationale** rather than sending requests to out-of-scope services.

### 9.3. Positive/Negative Controls and Reliability

A redirect **positive control** verifies `next=orders` leads accurately to `/orders`. A **negative control** keeps all conditions identical while changing `next` to a disallowed target; observing the fallback proves policy enforcement on that endpoint.

For Host, the positive control uses the canonical host to obtain a normal response; the negative control uses an unknown host/header **within the same lab**, verifying the request is rejected or leaves link origins unchanged. If both return 200 login pages, **you do not yet know** whether the app enforces Host rules or merely stopped at authentication.

Separate:

1. Did the request **reach the edge** or get stopped by TLS/DNS/SNI?
2. Did the request **reach the backend** and generate a link/`Location`?
3. Did the backend use **request Host or canonical origin**?
4. Could links **reach real recipients**? Test strictly with approved fake mailboxes/sinks in the lab.
5. Is there a session/authorization canary so login rejections are not misread?

## 10. Probing with cURL: Checking Host, Forwarded Headers, and Location

Commands below illustrate **low-impact GET** checks strictly on authorized staging endpoints. Never run them against production, never use real emails/tokens, and never expose raw sessions/cookies in command lines or logs.

### 10.1. Inspecting Raw Redirects Without Auto-Following

```bash
curl --silent --show-error \
  --output /dev/null \
  --dump-header - \
  --max-redirs 0 \
  'https://app.staging.example.test/continue?next=orders'
```

Hypothetical output:

```http
HTTP/1.1 302 Found
Location: /orders
Cache-Control: no-store
```

By default, `curl` does not follow redirects without `--location`. `--max-redirs 0` explicitly documents the cap; it does not enable following. Real output may include extra headers; strip `Set-Cookie` and sensitive values before publishing in reports.

### 10.2. Testing Disallowed Absolute Targets

```bash
curl --silent --show-error \
  --output /dev/null \
  --dump-header - \
  --max-redirs 0 \
  --get \
  --data-urlencode 'next=https://untrusted.example.test/check' \
  'https://app.staging.example.test/continue'
```

With the key-mapping controller from Section 7, the app picks the **`/dashboard` fallback** for invalid keys. Other implementations may return HTTP 400; what matters is never returning `Location: https://untrusted.example.test/...` as an arbitrary target.

This example uses a **non-allowlisted hostname string** purely to verify output; never follow redirects to that host, build attack chains, or send tokens.

### 10.3. Sending Non-Canonical Host in the Lab

```bash
curl --silent --show-error --http1.1 \
  --output /dev/null \
  --write-out 'http_status=%{http_code}\n' \
  --header 'Host: untrusted.example.test' \
  'https://app.staging.example.test/health/ready'
```

For the HTTPS URL above, **TLS SNI and connection setup** still use the URL's hostname, while HTTP/1.1 `Host` carries the test value. Some CDNs/ingresses reject mismatched SNI/Host; others route differently. Edge rejection **does not prove** the backend enforces a Host allowlist if alternate backend access paths exist.

If the test environment blocks custom Host headers, **do not attempt to bypass TLS/gateway controls**; rely on config reviews and integration tests in an owner-controlled lab.

### 10.4. Testing Whether Client `X-Forwarded-Host` Is Mistakenly Trusted

```bash
curl --silent --show-error --http1.1 \
  --output /dev/null \
  --dump-header - \
  --header 'X-Forwarded-Host: untrusted.example.test' \
  'https://app.staging.example.test/continue?next=orders'
```

A properly configured single-host app will not alter `Location` just because the client supplied a forwarded host. With a **relative** response, seeing `Location: /orders` only proves this route ignores host when building Location; you must still **test absolute URLs** where actually generated (fake emails/callbacks/canonical links).

Beyond `X-Forwarded-Host`, systems may use standardized `Forwarded` headers; test the exact headers and trust policies used by live infrastructure. Never conclude "all forwarded headers are safe" after testing one variant.

### 10.5. Look Beyond HTTP Status Alone

| HTTP Result | Distinct Possibilities | Control Step |
| --- | --- | --- |
| 200 HTML | Login/fallback page or real content | Final URL, Content-Type, route marker |
| 301/302/303 | Canonical redirect, login, or open redirect | Inspect Location, origin, and policy |
| 307/308 | Preserves method/body when followed | Inspect target; never auto-follow sensitive requests |
| 400/404/421 | Edge rejection, parser rejection, or missing route | Compare with canonical positive control, gateway/backend logs |
| 401/403 | Auth or authorization/WAF/Host policy | Verify identity and rejecting layer |
| 5xx | App/gateway error, not automatically a vulnerability | Baseline, health, traces, and scan limits |

**"Unknown Host returned 404"** could reflect safe config or simply a nonexistent resource. Test the exact same existing endpoint with the canonical Host and inspect routing evidence before concluding.

## 11. Regression Testing Examples with MockMvc and Playwright

### 11.1. Spring MockMvc: Key-Allowlist Controller

Assuming the app uses `SafeContinueController` from Section 7, tests should assert `Location`. Example with Spring Boot test context:

```java
@SpringBootTest
@AutoConfigureMockMvc
class SafeContinueContractTest {
    @Autowired
    MockMvc mvc;

    @Test
    void knownKeyRedirectsToInternalRoute() throws Exception {
        mvc.perform(get("/continue").param("next", "orders"))
           .andExpect(status().is3xxRedirection())
           .andExpect(header().string("Location", "/orders"));
    }

    @Test
    void externalTargetIsNotUsedAsLocation() throws Exception {
        mvc.perform(get("/continue")
                .param("next", "https://untrusted.example.test/check"))
           .andExpect(status().is3xxRedirection())
           .andExpect(header().string("Location", "/dashboard"));
    }

    @Test
    void unknownKeyUsesSafeFallback() throws Exception {
        mvc.perform(get("/continue").param("next", "unexpected"))
           .andExpect(header().string("Location", "/dashboard"));
    }
}
```

**Limitations:** imports omitted; tests assume `/continue` needs no auth or auth is configured. If Spring Security redirects unauthenticated guests to `/login` before the controller runs, tests do not verify `next` policy. Seed user/session fixtures and use `spring-security-test` matching live config so requests reach the handler.

MockMvc tests **do not replace** ingress tests: out-of-scope Host headers may be blocked by NGINX before reaching Spring; test both edge and app depending on architecture.

### 11.2. Playwright API Test: Checking `Location` Without Following

Example frontend/browser test targeting staging:

```typescript
import { test, expect } from '@playwright/test';

test('approved redirect stays internal', async ({ request }) => {
  const r = await request.get('/continue?next=orders', {
    maxRedirects: 0,
  });
  expect([301, 302, 303, 307, 308]).toContain(r.status());
  expect(r.headers()['location']).toBe('/orders');
});

test('unapproved external redirect is rejected or falls back', async ({ request }) => {
  const r = await request.get('/continue', {
    params: { next: 'https://untrusted.example.test/check' },
    maxRedirects: 0,
  });
  const location = r.headers()['location'] ?? '';
  expect(location).not.toContain('untrusted.example.test');
  // For the lesson's allowlist controller, the specific policy is fallback:
  expect(r.status()).toBe(302);
  expect(location).toBe('/dashboard');
});
```

**Preconditions:** valid `baseURL`, build, and contract; if routes require security, configure auth context. `maxRedirects: 0` inspects the **initial** 3xx response without accidentally accessing external targets. For stronger guarantees, assert the full `Location` value and parse/verify scheme/authority per policy rather than relying solely on `not.toContain`.

### 11.3. Ingress Host Tests Are Not Pure MockMvc

A genuine edge test sends requests **through the authorized ingress**, verifying:

1. canonical Host receives normal responses;
2. non-allowlisted Host is blocked or does not serve the app per policy;
3. client-supplied `X-Forwarded-Host`/`Forwarded` cannot alter absolute URLs;
4. backend logs show trusted host/proto after proxy processing;
5. no in-scope host/backend bypass path skips the policy.

Never simulate an ingress with a MockMvc test and report that all TLS/SNI/gateway layers were verified. MockMvc validates **application logic**, while external HTTP tests validate the **live chain**.

### 11.4. Preventing Token Leaks When Testing Email Links

Instead of triggering real reset flows, wire a **fake mail sink** in the lab that replaces tokens with markers or allows asserting link origins prior to writing emails. Send requests with unknown Host/forwarded headers and assert:

```text
Link origin == https://app.staging.example.test
Link path   == /account/confirm
Destination host != untrusted.example.test
No real email sent
No token included in public logs/reports
```

A test inspecting only the "send email" endpoint's HTTP response **cannot see the generated URL**, so place canaries inside the **URL builder/mailer sandbox**. Never copy real reset tokens into tickets or public screenshots.

## 12. ZAP: Detecting and Verifying Redirect/Host Behavior in Approved Environments

### 12.1. Stay Focused on DAST's Role

OWASP ZAP observes proxied requests/responses, tracks 3xx statuses, inspects `Location`, transmitted headers, and browser/API journeys. Version-dependent rules/add-ons may alert on **unvalidated redirects or untrusted hostnames**.

**Never assume a ZAP alert equals successful exploitation**, nor treat "0 alerts" as proof all Host/redirect paths are safe. Coverage depends on sent requests, right contexts/sessions, traversing the proper gateway, and exercising relevant **URL builders**.

### 12.2. Practical ZAP Workflow

1. **Confirm scope** of allowed hosts, ports, origins, and paths; exclude external SSO/IdPs, real email services, and out-of-lab hosts.
2. **Prepare accounts/fixtures** for authenticated routes; run an identity verification canary.
3. **Route browser or API runners through ZAP proxy**, confirming requests hit the right ingress in ZAP History.
4. **Record positive controls** for canonical Host, valid redirect keys, and sandbox mail tests.
5. **Record negative controls** with non-allowlisted hostnames/redirect targets strictly in the authorized lab.
6. **Inspect initial responses**, especially `Location`, Content-Type, cache headers, and redirects to login.
7. **Correlate edge/app logs** to confirm which layer rejected requests or built absolute URLs.
8. Run **active scanners** strictly with approved profiles, targets, and rate/concurrency/time caps; avoid unplanned state changes.
9. **Postflight** health checks, test data, mail sandbox, session, and cleanup checks; secure HAR/ZAP session artifacts containing cookies.

Seeing `GET /continue` in the Sites tree only shows the URL was observed; it **does not validate all `next` values**. An unknown Host blocked by a CDN **does not verify** the app's URL builder if bypass paths exist.

### 12.3. Reading ZAP History and Evidence

| Field | Why Needed? |
| --- | --- |
| Build/commit and approved host | Confirms exact artifact/environment under test |
| Raw request URI + method | Identifies route/parameters and potential side effects |
| Ingress `Host` and scheme | Captures authority requested by client |
| `Forwarded`/`X-Forwarded-*` | Documents test values and proxy handling |
| TLS/SNI/gateway decision if authorized | Separates edge rejection from app rejection |
| Status and `Location` | Exact redirect destination, not merely 302/200 |
| Content-Type and final URL | Prevents mistaking login pages for internal pages |
| Auth canary/role | Proves route executed under the right session |
| URL builder/mail sandbox evidence | Proves whether host affected absolute URLs |
| Cache behavior/evidence | Required before claiming cache poisoning |
| Confidence and scope | Separates verified behavior from untested paths |

Never store raw `Cookie`/`Authorization`/CSRF tokens in public reports. HAR/session files require access controls, redaction, and retention limits.

### 12.4. When Does a Scan Lack Preconditions?

Examples:

- scanner probes `?next=...` yet every request redirects to login;
- only `GET /` was hit without traversing email/link builders;
- unknown Host headers reached ingress without confirming edge blocking;
- `X-Forwarded-Host` is stripped by the CDN before the backend, yet an internal service accepts raw client headers;
- missing sessions with the required role to reach post-login redirect endpoints;
- 429s or WAF blocks make all responses identical;
- ZAP auto-follows redirects and logs only final HTTP 200s, losing the initial `Location`.

Record these cases as **COVERAGE_INCOMPLETE** or **PRECHECK_FAILED**, never "proven safe".

### 12.5. Separating Open Redirects from Browser Security Testing

An HTTP scanner can inject arbitrary syntax in `Host`, whereas real browsers enforce **DNS, TLS SNI, HTTP/2 authority, cookie domains, CSP, CORS, and browser policies**. Conclusions about user-click/phishing or session risk must rest on **realistic browser paths** and app mechanisms—never call a cURL response "session hijacked".

## 13. Semgrep and CodeQL: Tracing Source to Sink

### 13.1. Sources and Sinks Worth Scanning

**Client sources** may include:

- `@RequestParam("next")`, `returnUrl`, `redirect_uri`, `callback`;
- `HttpServletRequest.getHeader("Host")`, `getHeader("X-Forwarded-Host")`, or `getServerName()` when provenance is unverified;
- `Forwarded` and proxy headers where apps let clients set them directly;
- body/query fields selecting custom domains.

**Sinks to review**:

- `response.sendRedirect(...)`;
- `return "redirect:" + target` in Spring MVC;
- building `Location` headers manually;
- calls constructing absolute URLs for reset/confirm emails, share links, callbacks;
- tenant/security-policy selection driven by hostname;
- cache keys/responses incorporating authority data.

**Barriers/validation** may be key-to-path maps, scheme/host/port allowlists, configured canonical origins, verified custom-domain registries, trusted-proxy policies, or URI builders keeping untrusted data out of authority fields.

### 13.2. Illustrative Semgrep Rule: Locating Host Reads

Example **review-prioritization rule** (does not prove a vulnerability alone):

```yaml
rules:
  - id: review.java-request-host-usage
    languages: [java]
    severity: WARNING
    message: >
      Review Host/Forwarded data from request:
      is it used to build absolute URLs, redirects, caches, or select tenants?
    pattern-either:
      - pattern: $REQ.getHeader("Host")
      - pattern: $REQ.getHeader("X-Forwarded-Host")
      - pattern: $REQ.getServerName()
```

This rule can fire on valid code, e.g., logging redacted values or comparing against an allowlist. It can also **miss** wrappers, other methods, header casing differences, gateway configs, or JavaScript/Go frameworks.

Rule authors should test against their Semgrep version/parser and adapt patterns to the codebase rather than rating every Host read "critical".

### 13.3. Illustrative Semgrep Rule: Flagging Variable-Dependent Redirects

```yaml
rules:
  - id: review.java-dynamic-redirect
    languages: [java]
    severity: WARNING
    message: >
      Verify whether the redirect value comes from a request
      uncontrolled by destination policy.
    pattern-either:
      - pattern: return "redirect:" + $TARGET;
      - pattern: $RESP.sendRedirect($TARGET);
```

This rule spots **patterns worth reviewing**, without seeing whether `$TARGET` was previously validated by a helper or fixed map. During triage, trace **input flow → policy check → sink** rather than judging a single isolated line.

### 13.4. CodeQL: Contextual Taint/Dataflow Analysis

With matching languages and query packs, CodeQL can trace paths from HTTP request inputs to redirect/URL-builder sinks depending on framework models and enabled queries. When reviewing a finding:

1. Inspect query/rule ID, source, sink, call chain, and helper transitions.
2. Check whether the source is **user-controllable** or comes from trusted config.
3. Verify barriers: exact-origin allowlists, key-to-path mappers, trusted-proxy sanitization.
4. Confirm whether the sink actually emits `Location` or URLs containing hostnames.
5. Correlate with runtime: deployed build, permitted hosts, response/URL-builder evidence.
6. Document what the tool cannot inspect: proxy configs, dynamic routing, library wrappers, URL parser quirks.

Do not assume CodeQL analyzes NGINX configs or reverse proxy chains from Java builds. If host sources are sanitized **outside the repository**, obtain operational config/contract evidence and tests—never rely on a comment saying "trusted".

### 13.5. The Same Code Can Carry Two Distinct Risk Levels

For instance, `request.getServerName()` written to logs **is not Host header poisoning by itself**, though it may need sanitization against log injection. The exact same value inserted into a reset email as the **origin of a token-bearing link** demands far closer scrutiny.

Therefore triage by **sink and impact**, not solely by source. High-volume Host read alerts should be grouped by **where absolute URLs or security decisions occur** and prioritized by exposure.

## 14. Edge Cases Easily Misunderstood in URI/Host Validation

### 14.1. Network-Path References Are Not Normal Root-Relative Paths

`/orders` typically refers to a path on the same origin. However, `//untrusted.example.test/path` is a **network-path reference** that browsers can resolve under the current scheme to a **different host**. Hence "string starts with `/`" is insufficient to prove an internal redirect.

Similarly, parsers/proxies may differ on **backslashes, multiple slashes, percent-encoding, dots, and fragments**. Test against the exact URL parsers used where **`Location` is generated and where browsers navigate**, never assuming one regex secures every layer.

### 14.2. URLs with Userinfo and `contains` Hostname Checks

A URL containing userinfo before `@` can mislead reviewers or naive string checks into treating the prefix as the hostname. Illustrative string **never to allow into `Location`**:

```text
https://app.staging.example.test@untrusted.example.test/path
```

For compliant URL parsers, the real host here differs from the segment before `@`. Therefore, never use `url.startsWith("https://app.staging.example.test")` to prove the **final origin is allowed**. Parse the URI, extract scheme/host/port, and match against a normalized allowlist.

This is an **example explaining string-comparison flaws**, not a recommendation to pass such URLs into real emails/reset links.

### 14.3. Lookalike Hostnames and Unowned Subdomains

Checking `host.endsWith("example.test")` can match unintended domains if dot boundaries are ignored, and allowing all `*.example.test` can cover subdomains **unmanaged or untrusted by the app**. Wildcard rules are suitable only when the organization enforces **subdomain lifecycle, ownership, certificates, and tenant mapping** governance.

Never maintain domain allowlists by guessing from URL names. For custom domains, registries need verified ownership proof and expiration tracking; stale customer domains can linger in config caches without a revocation workflow.

**Note on cookies and browsers:** the `Origin` header represents scheme/host/port; `SameSite` cookies use the concept of a site, which differs from origin and is not a server `Host` allowlist. Two subdomains can be distinct origins yet share the same site under cookie rules. Thus `SameSite=Lax` or `SameSite=Strict` may curb certain cross-site cookie transmissions, yet **never validates** client-supplied `Host`, prevents malformed absolute URLs, or replaces tenant authorization. Verify every trust boundary independently.

### 14.4. Case Sensitivity, Trailing Dots, IDN, and Ports

Depending on context, DNS hostnames are case-insensitive, may carry trailing dots, and support internationalized names via IDNA. Default ports vary by scheme, and IPv6 literals use brackets in authorities. Allowlists should compare **canonical forms**, without arbitrarily stripping/adding characters in ways that alter accepted hostnames.

Prefer **trusted framework/library parsers** and unit-tested config policies. Even when deployments use a single ASCII hostname and standard port, test that **unexpected representations are rejected** rather than auto-allowing lookalike encodings.

### 14.5. Duplicate Headers and HTTP/1.1–HTTP/2 Differences

Certain security bugs arise when gateways and backends parse authority **inconsistently**, especially on duplicate headers or malformed requests. Modern servers/proxies typically reject non-compliant requests; tests must verify your exact version and settings.

Avoid blasting malformed requests at live production systems. In labs, integration tests can verify the **gateway HTTP parser rejects anomalies rather than forwarding a different value to the backend**. Never claim "HTTP request smuggling" from an unusual Host response without structural evidence, parse boundary proof, and demonstrated impact.

### 14.6. Redirects Carrying Tokens in Query Parameters

When post-auth redirects carry tokens, codes, or sensitive query parameters, redirecting to a wrong origin has heightened impact. Yet even redirects to **valid origins** require controls:

- use `state`/PKCE for OAuth/OIDC with exact `redirect_uri` registries;
- prevent leaking token-bearing URLs via logs, analytics, referers, or unnecessary external iframes;
- never allow redirects accepting any hostname containing a given substring;
- separate **server-appended query params** from user-supplied query params needing validation;
- monitor token validity, expiry, and single-use guarantees in labs using synthetic tokens.

Never infer an OAuth exploit solely from a generic open redirect. Verify whether an **actual bridge** connects the endpoint, callback, token, and authorization server checks.

### 14.7. Caches, Canonical URLs, and Cache Keys

A response may carry valid hostnames yet be mis-cached across tenants/users, or hold links poisoned by request `Host` headers and served to others. Inspect caching policy directly: status codes, `Cache-Control`, key/vary rules, CDN behavior, shareability, and purge workflows.

For private or token-bearing responses, **never test cache leakage in production**. Test in staging with two synthetic accounts/tenants and a sandbox cache; confirm post-test that no poisoned responses linger.

## 15. Triage: False Positive, False Negative, or Missing Coverage?

### 15.1. Evidence-Based Classification Table

| Observation | Appropriate Classification | Rationale |
| --- | --- | --- |
| Semgrep flags `getHeader("Host")` used strictly for exact allowlist check before rejecting | **Likely false positive** for Host-derived redirect hypothesis | Value never reaches an unvalidated URL sink |
| CodeQL traces `next` straight into `redirect:` and runtime returns out-of-policy Location | **Confirmed open redirect** within tested scope | Verified input→sink path and runtime evidence |
| App builds reset emails from config's trusted `public-origin`, ignoring request Host | **Refutes Host poisoning at this URL builder** | Origin uninfluenced by client, assuming deploy config verified |
| ZAP sends unknown `X-Forwarded-Host`, ingress returns 421 before backend | **Edge policy observed** | Does not verify backend if bypass paths exist |
| Scanner probes redirects yet all requests land on login page | **AUTH_FAILURE / COVERAGE_INCOMPLETE** | Redirect logic behind auth never reached |
| Unknown Host rejected; canonical retest hits wrong path and also returns 404 | **INVALID_BASELINE** | Insufficient controls to draw conclusions |
| App emits external `Location` to registered SSO origin with proper state/callback | **Likely legitimate** | Verify against registry/policy; never auto-label open redirect |
| One GET returns odd link with no cache evidence | **Potential Host-derived link issue, cache impact not established** | Must not claim cache poisoning |
| ZAP 0 alerts while scan only hit `/health` | **NOT_TESTED** for reset/redirect | Protected routes never executed |
| Different host maps to tenant B outside registry and leaks A's data | **Security finding needing impact analysis** | Lab evidence of tenant boundary violation |

### 15.2. False Positives Often Ignore Trusted Sources

A static rule may flag `sendRedirect(next)`, while `next` accepts only keys from a server-side enum/map, or the framework retrieves a trusted `SavedRequest` post-login. If those constraints hold across the **entire path** with no way to emit out-of-policy URLs, marking the specific rule finding as a false positive is justified.

Conversely, a helper named `sanitizeRedirect()` or a comment reading "safe" proves nothing. Inspect how the helper parses URLs, normalizes paths, blocks scheme-relative/alternate authorities, and ensure no path bypasses it.

### 15.3. False Negatives Often Happen When Scanners Never Reach URL Builders

Causes:

- missing auth/session causing 302s to login before the handler;
- scanning only `/continue` while missing email/reset URL builders;
- Location generated by CDN/gateway middleware while DAST tested only Spring MockMvc;
- forwarded headers sanitized at one ingress while an authorized internal service path accepts raw headers;
- tests omitting legacy mobile/API versions with older redirect policies;
- sending only GET while POST/callbacks construct URLs;
- scanner auto-following 3xx responses and losing the initial Location;
- tool host/port/URL parsers differing from real browsers;
- missing schemas/fixtures causing 400/404 across all requests.

These represent **false negative risks or coverage gaps**; you cannot assert a flaw exists solely because a scanner skipped a route.

### 15.4. Severity, Confidence, Exploitability, and Coverage Are Orthogonal Axes

For example, you may have **high confidence that an unknown Host changed a sandbox mail link**, yet not know whether live reset links hold real tokens, reach real users, or occur in production deployments. Record:

```text
Confirmed: request-supplied host influenced lab email link origin
Evidence: sanitized mail sink assertion + build + request ID
Not established: production reachability, real-account impact, cache poisoning
Confidence: high for observed lab behavior
Severity: evaluate separately with owner and threat model
Coverage: tested one ingress and one URL builder
Action: use trusted public-origin and add regression tests
```

Never rate a finding "critical token theft" merely because a lab link changed hostnames; nor downplay a confirmed finding on sensitive tokens simply because an endpoint looks obscure. **Impact and hypothesis certainty demand separate evidence.**

### 15.5. Finding Report Template

```text
Run ID / finding ID:
Approved target host/ingress/method/path:
Commit/build and framework/proxy versions:
Relevant input: next | Host | Forwarded | X-Forwarded-Host | other
Trust boundary: client -> edge -> backend -> Location / URL builder
Authentication role / test fixture:
Canonical origin and allowed redirect policy:

Positive control:
  Baseline request and response (redacted)
  Expected Location/link origin:

Negative control:
  Modified field (no secret values)
  Actual status, Location/URL origin:
  Edge/backend trace evidence:

Observed impact and policy mismatch:
SAST source -> barrier -> sink evidence:
DAST/ZAP History reference:
Unverified assumptions and untested paths:
Confidence, severity, owner, and remediation:
Follow-up regression test and release gate:
Artifact sanitization, ACL, and retention:
```

Every report must separate **what was directly observed** from **what remains a hypothesis**, never copying raw email tokens or user JWTs/cookies.

## 16. Integrating Redirect and Trusted Host Checks into CI/CD

### 16.1. Separating Code, Config, and Runtime Verification

```mermaid
flowchart TD
    A[Pull request / commit] --> B[Semgrep / CodeQL in source]
    A --> C[Review deployment config + redirect policy]
    B --> D[Inspect source→barrier→sink]
    C --> E[Verify Host allowlist, proxy forwarding, canonical origin]
    E --> F[Deploy isolated staging]
    F --> G[Preflight auth, health, host/routes]
    G --> H{Baseline healthy?}
    H -->|No| FAIL[NO-GO / analysis incomplete]
    H -->|Yes| I[Integration tests: edge Host and URL builders]
    I --> J[Browser/API tests: redirect positive/negative]
    J --> K[ZAP scoped evidence / approved dynamic checks]
    K --> L[Postflight health + mail sandbox + cleanup]
    L --> M[Coverage, finding triage, report]
    D --> M
```

Checks fulfill distinct roles:

- **Semgrep/CodeQL:** locate input sources, redirect/URL sinks, and suspect validation.
- **Config review:** verify virtual hosts, trusted proxy chains, forwarded header sanitization, canonical public origin.
- **MockMvc/unit tests:** test key-to-path maps or application parsing logic.
- **Ingress integration:** verify live Host/`:authority` and forwarded headers through the edge.
- **Browser/API/ZAP:** verify 3xx/`Location`, sessions, mail sandboxes, and observed paths.
- **Postflight:** confirm zero lingering side effects, leaked secrets, or poisoned cache artifacts.

Never wait for ZAP to find bugs before enforcing host allowlists: that is a **foundational configuration control** testable before active DAST begins.

### 16.2. Workflow Pseudocode

These `./ci/...` scripts are **architectural illustrations**, not existing files or copy-paste runnable pipelines:

```yaml
steps:
  - name: SAST rules and code review inputs
    run: ./ci/scan-host-redirect-sources.sh
  - name: Verify approved hosts, origins and reverse-proxy policy
    run: ./ci/validate-public-origin-and-ingress.sh
  - name: Deploy isolated authorized staging
    run: ./ci/deploy-security-lab.sh
  - name: Seed test accounts and mail sink
    run: ./ci/seed-host-redirect-fixtures.sh
  - name: Run canonical host/auth/readiness preflight
    run: ./ci/test-host-preflight.sh
  - name: Test redirect and canonical URL builder positive/negative
    run: ./ci/test-redirect-policy.sh
  - name: Verify ingress ignores untrusted forwarded headers
    run: ./ci/test-ingress-host-policy.sh
  - name: Capture approved traffic and ZAP evidence
    run: ./ci/run-scoped-zap.sh
  - name: Check mail sandbox, health and sanitized report
    run: ./ci/test-host-postflight.sh
  - name: Cleanup test sessions and fixtures regardless of failure
    run: ./ci/cleanup-host-redirect-lab.sh
```

In real CI, cleanup must execute in a **finally/always-run** step; placing it last fails if earlier steps abort. Never allow untrusted PR code to point public origins to arbitrary domains or cause DAST to send traffic outside the allowlist.

### 16.3. Multi-State Quality Gates

| Scenario | CI / Report Classification |
| --- | --- |
| Canonical Host broken, positive route control fails | **PRECHECK_FAILED**; policy untested |
| Unknown Host still served by backend against policy | **HOST_POLICY_VIOLATION**, triage by impact |
| Client `X-Forwarded-Host` alters synthetic confirmation link | **UNTRUSTED_HOST_IN_URL**, needs review/fix |
| `next` redirects to destination outside allowlist | **OPEN_REDIRECT_FINDING** in tested scope |
| Redirect to registered IdP with valid state/callback | **AUTHORIZED_REDIRECT**, do not auto-flag |
| Final 302 goes to login due to missing session | **AUTH_FAILURE/COVERAGE_INCOMPLETE** |
| Edge returns 400/421 yet backend bypass paths untested | **PARTIAL_VERIFICATION**, document limitation |
| SAST rule matches `getServerName()` in logging | **NEEDS_REVIEW** or false positive with evidence |
| ZAP 0 alerts after scanning only public health/login | **NOT_TESTED** for link builders/reset |
| All tests pass within scope | **NO MATCHING FINDINGS IN TESTED SCOPE**, does not guarantee other deployments |

A finding in **reset email URLs** may block release per policy even if public APIs show zero alerts. Conversely, an intentional cross-domain SSO redirect may be **valid behavior**, avoiding a blanket rule banning all absolute redirects.

### 16.4. Never Use Production Secrets for Testing

CI should rely on:

- allowlisted staging hosts with restricted outbound networking;
- low-privilege test accounts and short-lived tokens;
- fake mailboxes/sinks that never send real emails;
- confirmation URLs with marker tokens or lab-only tokens;
- post-run cleanup verifying no test cache/mail artifacts persist;
- redacted reports with restricted access and proper retention;
- explicit scan rate/concurrency/stop policies;
- policy reviews whenever new custom domains or SSO origins are added.

When scanning from outside the gateway, dangerous forwarded headers must be neutralized **at the ingress**; never let privileged runners bypass ingress unless running an owner-approved test.

## 17. Practice Exercises with Answers

### Exercise 1. Redirect Target Controlled by `next`

A lab app defines:

```java
@GetMapping("/continue")
String go(@RequestParam String next) {
    return "redirect:" + next;
}
```

The frontend only calls `/continue?next=/dashboard`, yet lab testing shows an absolute URL in `next` appears verbatim in `Location`.

**Question:** Is this a frontend or backend bug? Propose a fix and tests.

**Answer:** This is a **backend redirect target validation issue**; having the frontend pass "nice" values does not stop direct HTTP callers from supplying arbitrary parameters. Use a key→path map or tested URI parser + allowlist; add positive controls with valid paths, negative controls with out-of-policy URLs, `//` paths, and unknown inputs; assert `Location` never reflects arbitrary targets.

### Exercise 2. Both Canonical Host and Unknown Host Return 404

You send GET `/api/not-found` with canonical Host and unknown Host; both return 404. A tester marks "Host validation PASS".

**Question:** Is the evidence sufficient?

**Answer:** No. The path may simply not exist in either case. You need a **positive control** on a real endpoint returning valid content for the canonical Host; then send unknown Host to that exact path and verify the edge/backend rejects it or refuses to serve the app. Inspect routing evidence rather than relying on 404 alone.

### Exercise 3. Post-Login Redirect Lands on an External Site

After logging in with a synthetic account, a route reads `returnUrl` from the query and emits `Location` to an origin absent from the allowlist.

**Question:** Does successful user authentication prove the redirect is permitted?

**Answer:** No. Authentication verifies identity; it **does not approve redirect targets**. Inspect saved-request/`returnUrl` flows, enforce destination allowlists or key maps, ensure tokens/PII never pass to foreign origins, and add session-authenticated tests.

### Exercise 4. `X-Forwarded-Host` Alters Sandbox Mail Links

You test canonical Host yet add `X-Forwarded-Host: untrusted.example.test`. The app returns 202 for triggering a confirmation link. In the fake mailbox, the link origin reads `https://untrusted.example.test`.

**Question:** What can you confirm, and which layers must be investigated?

**Answer:** You have evidence that **client-supplied forwarded headers altered the link origin in the test environment**. Check whether ingress sanitizes headers, whether the backend blindly trusts `X-Forwarded-Host`, whether `public-origin` is configured, and how the mailer constructs URLs. Never claim real token theft or cache poisoning without separate evidence for those impacts.

### Exercise 5. HSTS Is Enabled—Could Issues Remain?

An app sends HSTS and always redirects HTTP to HTTPS. However, an endpoint can emit `Location` using an un-allowlisted hostname from the request.

**Answer:** HSTS/TLS only enforce HTTPS for origins covered by browser policy. They **do not validate redirect destinations**, guarantee a host belongs to the organization, or fix URL builders reading untrusted `Host` headers. Enforce allowlists/canonical origins and test both edge and backend.

### Exercise 6. OAuth Callback Redirects Cross-Origin to an IdP

A scanner flags open redirect because the app sends users to `https://idp.staging.example.test`. The owner states this is the OIDC test flow, with an exact registered redirect URI and state validation.

**Answer:** Cross-origin alone **is insufficient** to prove open redirect. Verify the target is on the allowlist, the callback/`redirect_uri` flow enforces policy, `state`/PKCE are verified where applicable, and no arbitrary input controls the target. If all hold, dismiss the alert with evidence while still testing that unlisted targets are rejected.

### Exercise 7. CodeQL Finds Source→Sink, ZAP Reports Nothing

CodeQL traces `request.getHeader("Host")` → account confirmation URL builder. ZAP scanned only `/health` and `/login` and reported 0 alerts.

**Answer:** ZAP 0 alerts cannot refute CodeQL. Review code, deployed URL builders, and proxy trust; generate a confirmation link in the **mail sandbox** with canonical and unexpected hosts per authorization. Mark ZAP **COVERAGE_INCOMPLETE** for untested routes and side effects.

### Exercise 8. Gateway Rejects Unknown Host, Yet Backend Has Another Entry Path

Primary ingress returns 421 on unknown Host. An internal backend service still accepts direct requests from another authorized internal system and builds absolute URLs via `getServerName()`. Edge tests all PASS.

**Question:** Can Host trust checks be closed completely?

**Answer:** Not yet. Edge PASS applies strictly to the **tested ingress path**. Identify which clients/services may call the backend directly, their forwarding policies, and URL builders along that path. Mitigate via network policies, trusted service auth, and canonical origins; if direct paths are out of scope to test, document the gap for the owner.

### Exercise 9. Shared Route Across Multiple Tenants

An app serves `tenant-a.staging.example.test` and `tenant-b.staging.example.test`. A test with Host B and Alice's tenant-A session returns A's data; the team says "Host B had no effect, so zero risk".

**Answer:** Inconclusive without policy context. If tenant comes strictly from identity and Host controls branding only, it may match policy; if Host is intended to isolate tenants, that is an **inconsistency needing investigation**. Verify the source of truth for tenancy and test service owner/role checks using synthetic A/B data rather than inferring from domain names or single-account responses.

### Exercise 10. Building a Test Plan for a Lab App

Complete this template for a team-owned lab application:

```text
Approved environment / commit / ingress:
Canonical public origin and host allowlist:
Trusted proxy list / forwarded-header policy:
Redirect endpoints + allowed destinations:
Absolute URL builders (email, SSO, callback, share):
Authentication and role prerequisites:
Positive Host control / negative Host control:
Positive redirect control / negative redirect control:
Expected Location, status and Content-Type:
Browser/HTTP2/SNI behavior in scope:
Evidence at edge, backend and mail sandbox:
SAST source/barrier/sink observations:
State/data integrity, stop condition and cleanup:
Confidence / severity / coverage / owner / retest:
```

The exercise is complete when you can explain **which layers requests traverse, which values are trusted, who decides final targets, and what remains unverified**—not merely when you capture an arbitrary 302 response.

## 18. Pre-Closure Checklist for Redirect or Host Findings

### Scope and Trust Boundaries

- [ ] Maintained an **authorized** list of hosts/origins/paths/ports and environments?
- [ ] Identified the **owner of the canonical public origin** in deployment configs?
- [ ] Mapped CDN/ingress/proxy/backend topology and any in-scope bypass paths?
- [ ] Know which proxies are trusted and how they **strip/overwrite** client `Forwarded`/`X-Forwarded-*` headers?
- [ ] Checked HTTP/1.1 Host and HTTP/2 `:authority`/SNI rules where relevant?
- [ ] Defined multi-tenant/custom domain policies plus verification/revocation workflows?

### Redirect Policy

- [ ] Inventoried all routes setting `Location`, `next/returnUrl`, and absolute URL builders?
- [ ] Distinguished root-relative paths from `//` network-path references?
- [ ] Enforced route lookup maps or properly parsed/normalized URI allowlists?
- [ ] Avoided weak string checks like `contains`/`startsWith` instead of canonical origin comparisons?
- [ ] Tested valid destinations, out-of-allowlist destinations, and fallbacks/errors?
- [ ] Evaluated `301/302/303` separately from `307/308` where methods/bodies may persist?
- [ ] Audited HTTP→HTTPS redirects, callbacks/SSO, OAuth `redirect_uri`, and state/PKCE where applicable?
- [ ] Prevented passing tokens/session data/PII to unauthorized origins?

### Host Validation and URL Builders

- [ ] Unknown Hosts handled per policy and **never served by the backend as canonical** unintentionally?
- [ ] Ran **positive controls** on valid hosts/routes before drawing conclusions from 400/404/421?
- [ ] Client-supplied `X-Forwarded-Host`/`Forwarded` cannot alter links, tenants, or security decisions?
- [ ] Audited `getHeader("Host")`, `getServerName()`, and URL builder wrappers in source?
- [ ] Password-reset/activation/mail links read from trusted configs/registries rather than raw request Host?
- [ ] Used a **fake mail sink** for email tests and sent zero real tokens?
- [ ] Checked cache keys/vary and claimed poisoning only with controlled cache evidence?
- [ ] Tested tenant A/B and user A/B when Host participates in tenant selection?

### Interpreting SAST and DAST

- [ ] Semgrep/CodeQL rules capture **source → policy barrier → sink** alongside tool versions/configs?
- [ ] ZAP History confirms requests hit the right routes, auth sessions, and gateways?
- [ ] Inspected raw `Location` and Content-Type rather than solely HTTP status or final 200s?
- [ ] Separated edge rejections from backend URL builder verification?
- [ ] Never treated `0 alerts` from scans lacking scope/auth/URL-builder coverage as proof of safety?
- [ ] False positives backed by **specific disproving evidence**, not generic explanations?
- [ ] Documented observed behavior, suspected root cause, confidence, severity, and coverage separately?
- [ ] Redacted cookies/JWTs/reset tokens in artifacts and protected HAR/ZAP sessions with ACLs/TTLs?

### CI/CD and Post-Checks

- [ ] PR/build checks run SAST plus routing/redirect-key policy tests?
- [ ] Staging runs ingress integration tests for canonical/unknown Hosts and forwarded headers?
- [ ] Mail sandbox/absolute URL tests and 3xx redirect tests use `maxRedirects: 0`?
- [ ] Verified build public-origin configs and blocked untrusted PRs from altering target hosts?
- [ ] DAST scans only approved scope under explicit rate/concurrency/time/stop policies?
- [ ] Tests use synthetic data, auth canaries, and `always-run` cleanup on failures?
- [ ] Report statuses distinguish **FINDING, NEEDS_REVIEW, FALSE_POSITIVE, NOT_TESTED, COVERAGE_INCOMPLETE**?
- [ ] Recorded owners, remediation plans, retest windows, and post-deploy verification evidence?

## 19. Conclusion

**Inspecting redirect policies and trusted Host headers** comes down to determining **who is allowed to pick navigation targets and which sources are permitted to define the application's authority**. An unvalidated `next` parameter becomes an open redirect; an untrusted `Host` or `X-Forwarded-Host` can corrupt `Location`, email confirmation links, or tenant routing. Both flaws can look similar on the surface yet demand **distinct controls and evidence**.

A durable design pairs **ingress host allowlists, forwarded headers accepted strictly from trusted proxies, deployment-configured canonical public origins, explicit redirect maps or URI allowlists, destination authorization checks, and URL builders free of unverified authorities**. Combine Semgrep/CodeQL for source–sink tracing, ZAP/cURL/Playwright for live HTTP checks, MockMvc for Spring logic, and mail sandboxes for token-bearing URLs. By documenting **scope, direct observations, and testing gaps**, and turning control tests into CI/CD quality gates, DevSecOps teams prevent redirect and Host trust failures without confusing an HTTP 302 with a vulnerability or an HTTP 404 with proof of security.
