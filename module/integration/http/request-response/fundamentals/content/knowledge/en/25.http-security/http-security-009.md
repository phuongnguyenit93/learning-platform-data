# Uncontrolled Redirects and Credential Forwarding

## 1. Where Does the Security Problem Sit in the HTTP Journey?

In an HTTP request-response system, after receiving a request, a server may:

- Return an HTTP response instructing the browser/client to **go to another URL** (redirect).
- **Forward** the request to another internal route, service, or upstream (forward/rewrite/proxy).
- Create a new HTTP request via a server-side HTTP client to fetch content from another URL.

All of these involve **destination** and **access context**: host, path, login session, tokens, headers, body, and active permissions. If external data dictates the destination without proper controls, users may be sent to unwanted websites, or auth credentials/sensitive paths may be sent to unauthorized targets.

Two core questions of this lesson:

1. **Who is authorized to pick the destination URL, route, or upstream?**
2. **Which access information is permitted to travel along when the destination changes?**

Within the `INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS` module, we connect this security concept to URLs, HTTP methods, status codes, headers, bodies, protocol versions, and connections; while practicing reading HTTP messages, redirects, caching, and transport errors.

Learning outcomes:

- Read the exact meanings of redirect statuses `301`, `302`, `303`, `307`, `308`, and the `Location` field.
- Identify **open redirects** and redirection to unapproved targets.
- Distinguish browser redirects, internal forwards, and reverse-proxy forwarding.
- Explain scenarios where tokens, `Authorization`, `Cookie`, `Referer`, bodies, and other headers risk leaking or improper forwarding.
- Design URL/destination validation, safe redirect handling, post-route authorization, and regression tests.

## 2. How Does an HTTP Redirect Happen?

A client calls:

```http
GET /login?next=%2Fdashboard HTTP/1.1
Host: app.example.test
Accept: text/html
```

After login, the server may return:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Content-Length: 0
```

The browser receives `303`, reads `Location`, and creates **a new request** to the target path:

```http
GET /dashboard HTTP/1.1
Host: app.example.test
```

Flow diagram:

```text
Browser                       app.example.test
    |  GET /login?next=...          |
    |------------------------------>|
    |  303 See Other                |
    |  Location: /dashboard         |
    |<------------------------------|
    |  GET /dashboard               |
    |------------------------------>|
    |  200 OK                       |
    |<------------------------------|
```

**A redirect is a response advising another address**, not the server "pushing" the client there inside the same HTTP request. The client decides whether to issue the new request; HTTP clients can be configured to auto-follow redirects or not.

### Status Codes Affect Method and Body

| Status | Basic Meaning | Method/Body When Client Follows Redirect | Risks to Evaluate |
| --- | --- | --- | --- |
| `301 Moved Permanently` | Resource moved permanently | Per compatibility rules, some clients rewrite `POST` to `GET`; verify exact behavior | Unwanted redirect caching/persistence, steering to another host |
| `302 Found` | Resource temporarily at another URI | Some clients rewrite `POST` to `GET` | Wrong destination, method confusion |
| `303 See Other` | Directs client to retrieve another resource | Typically uses `GET` (or `HEAD` if appropriate) for next request | `Location` must be controlled |
| `307 Temporary Redirect` | Temporary redirect preserving method | Must not alter method; body may be resent | Request with body or credentials risks going somewhere unauthorized |
| `308 Permanent Redirect` | Permanent redirect preserving method | Must not alter method; body may be resent | Side effects, body leakage, long-lived redirect caching |

Never assume a redirect always uses `GET` or always preserves the body. If a client cannot replay the body, it may decline to follow automatically. Read your HTTP client's policy and test real behavior.

### Meaning of `Location`

`Location` holds a **URI-reference**, which may be an absolute URL or a relative path:

```http
HTTP/1.1 302 Found
Location: https://accounts.example.test/sign-in
```

```http
HTTP/1.1 303 See Other
Location: ../summary
```

Relative URLs resolve against the request URL being redirected. A value starting with `//other.example.test/path` is a **network-path** reference, which can switch to another host even without an `https:` prefix. Never assume every value "not starting with http" is a safe in-app path.

> **Distinguishing Status:** HTTP `302` merely signals navigation; it is not proof the user is authenticated, not proof the destination is trusted, and does not grant authorization on the subsequent request.

## 3. Open Redirect: When Input Data Chooses the Destination Unchecked

Suppose an app accepts a `next` parameter:

```http
GET /login?next=https%3A%2F%2Fdestination.example.test%2Fwelcome HTTP/1.1
Host: app.example.test
```

If after login the app places that parameter verbatim into `Location`:

```http
HTTP/1.1 302 Found
Location: https://destination.example.test/welcome
```

then the caller chose the redirect target. Without business-logic constraints on destinations, this is an **open redirect / unvalidated redirect**.

An open redirect can facilitate:

- **Phishing:** the initial link sits under a familiar domain before bouncing to an external site.
- **Bypassing checks that inspect only the initial URL:** another service trusts a URL on an approved domain yet auto-follows the redirect.
- **Leaking data from the URL or auth flow:** if the app attaches secrets to the redirect URL or overly broad callbacks.
- **Confusing login, payment, or logout flows:** wrong-context navigation can deceive users or break state logic.

**Having an open redirect does not automatically leak cookies or access tokens.** Cookies and `Authorization` obey their own rules; actual impact must be traced through the generated URL, target origin, client configuration, and login mechanism.

### Distinguishing Three Input Shapes

| Input for `next` | Example | Evaluation |
| --- | --- | --- |
| App-defined destination key | `next=dashboard` | Maps server-side to a fixed route; easy to control |
| In-app path | `next=/account` | Acceptable if strictly validating path syntax, rejecting authority and ambiguity |
| Arbitrary URL | `next=https://somewhere.example.test` | Permit only if genuinely required and target matches approved policy |

A value like `//other.example.test` **is not a safe local path** despite starting with `/`. Likewise, checking `contains("example.test")` on the URL string does not verify hostname or origin. Confusing host syntax can involve `@` userinfo, lookalike hostnames, encoding, trailing dots, IDNs, or URL parser differentials.

## 4. Thinking in Trust Boundaries: Destination and Carried Data

Separate two factors, because an app might validate the destination yet still forward too much data:

```text
Untrusted data source
        |
        v
  [Select destination] -----> host / scheme / port / path
        |
        |      [Forwarding decision]
        |                |
        v                v
  [Build HTTP request] -> Cookie / Authorization / body / Referer / headers
        |
        v
Actual target receives request and data
```

At this boundary, define:

1. **Destination policy:** which hosts, origins, or routes are permitted? Who manages the list?
2. **Credential policy:** which credentials belong to that destination? May they be reused across origins?
3. **Method policy:** may the next request keep the method, body, or mutate state?
4. **Transport policy:** is HTTPS → HTTP downgrade possible? Do proxies or DNS alter the connection address?
5. **Response policy:** must returned results be filtered, privately cached, or isolated from other users?

Emitting `Location` and issuing the next request can happen in separate places: in browser redirects, the browser issues the new request; in server-side HTTP clients, the server may auto-follow `Location`. Enforce policy at **the exact component issuing the next request**.

## 5. Where Can Access Data Travel After a Redirect?

Common sensitive data items:

| Data | Where It Appears | What to Control |
| --- | --- | --- |
| Session cookie | `Cookie` request header | `Domain`, `Path`, `Secure`, `SameSite`, and site/origin scope; never manually copy cookies to unfamiliar targets |
| Bearer token / API key | `Authorization` or app header | Bind token strictly to authorized origin/service; strip on unapproved target shifts |
| Query data | `?token=...`, `?code=...`, `?returnUrl=...` | Appears in history, logs, shared links; never put secrets in redirect URLs |
| Path data | `/users/.../secret` | Leaks to logs, analytics, or generated absolute URLs |
| `Referer` | Header on navigation request | Value depends on browser/client referrer policy, target origin, and context |
| Request body | POST/PUT/PATCH payload | `307`/`308` preserve method/body; restrict targets and replayable data |
| Proxy identity headers | `X-Forwarded-*`, `Forwarded` | Never trust external sources; accept only from proxies inside trust boundary |
| Backend HTTP client creds | Cookie jar, interceptors, default headers | Scope by destination; test when client auto-follows redirects |

### Avoid Misunderstandings About Cookies and Authorization

- **Cookies:** Browsers send cookies per domain/path/secure and related attributes. Redirecting to an unrelated hostname **does not send the old domain's cookies by default**. Yet overly broad cookie scopes, same-site routing, or code explicitly copying headers can still send data astray.
- **`Authorization`:** Browsers/HTTP clients apply specific rules when redirecting cross-origin; many libraries strip `Authorization` on cross-origin redirects. **Never assume every library does so**; verify your exact version, configuration, and interceptors.
- **App headers:** `X-Api-Key` or custom headers may not be recognized as credentials by the client. If code attaches a shared header set across redirects, secrets still risk leaking.
- **`Referer`:** Policies like `no-referrer` or `strict-origin-when-cross-origin` govern what reaches another target. Browser behavior can vary by configuration; never assume `Referer` is always full or always empty.

### Example: Header Forwarding Risk on Origin Change

Suppose the backend calls an authenticated partner service:

```http
GET /v1/report HTTP/1.1
Host: reports.partner.example.test
Authorization: Bearer <partner-service-token>
Accept: application/json
```

The origin returns:

```http
HTTP/1.1 307 Temporary Redirect
Location: https://archive.partner.example.test/v1/report
Content-Length: 0
```

If the HTTP client auto-follows the redirect and reuses `Authorization` for the new origin, `reports.partner.example.test`'s token may reach a host **never authorized for it**. Even though both hosts look part of the same organization, never assume they share a trust boundary. Re-evaluate the redirect target and attach tokens only if the new target is explicitly configured for that token.

## 6. How Different Redirect Patterns Leak Data

### 6.1. Secret Embedded Directly in the Redirect URL

```http
HTTP/1.1 302 Found
Location: https://external.example.test/continue?session_token=<sensitive-value>
```

Here the leak occurs **the moment the server generates `Location`**; the browser doesn't even need to send `Authorization` or old cookies. Once the user follows the redirect, the destination receives the query token. URLs may also linger in history or logs.

Solution: never put bearer tokens, session IDs, or long-lived secrets in URLs. When an auth protocol requires passing a one-time code, enforce proper verification, narrow scope, and short expiry; never treat short-lived codes as non-sensitive.

### 6.2. Data Resent Due to `307`/`308`

```http
POST /upload HTTP/1.1
Host: api.example.test
Content-Type: application/json

{"document":"example"}
```

A `307` or `308` response instructs clients to issue the next request with the same method and body. If `Location` points out of scope, the body crosses data boundaries. That is why `307`/`308` should not be used casually on `POST` flows carrying sensitive data.

For **POST → GET result page** flows, `303 See Other` typically fits Post/Redirect/Get. Even so, `303` **does not inherently protect** against open redirects or URL leakage.

### 6.3. Referer and Fragments

`Referer` can inform the new target about the previous page depending on `Referrer-Policy`, navigation type, and client environment. Never store tokens in paths/queries hoping browsers always strip them from `Referer`. On sensitive responses, consider `Referrer-Policy: no-referrer` and `Cache-Control: no-store`, while keeping secrets out of URLs.

The **fragment** after `#` is omitted from the HTTP request-target, yet exists in the browser URL and is readable by client-side scripts. When a redirect `Location` omits a fragment, URI-reference rules may carry the old URL's fragment over to the new URL. Never treat fragments as general-purpose secret protection.

### 6.4. HTTPS Down to HTTP

If a redirect moves from `https://...` to `http://...`, the subsequent connection may be unencrypted. Some browsers/clients mitigate or block downgrades in specific cases, yet applications need an explicit policy: **no downgrades** for authentication, payments, or sensitive data flows.

## 7. Distinguishing Redirect, Forward, Rewrite, and Proxy

All four alter where a request is handled, yet differ in where they happen and what trust boundaries apply:

| Mechanism | Who Sends the Next Request? | 3xx Response Sent to Client? | Typical Risks |
| --- | --- | --- | --- |
| HTTP redirect | Browser or HTTP client after reading response | Yes | Open redirect, cross-origin shift, body replay, token leaks |
| Server-side internal forward | Server component passes handling to another handler | Usually no | Bypassing route middleware or authorization checks |
| URL rewrite | Proxy/framework changes path/route during processing | Not necessarily | Authz rules checked on pre-rewrite path while handler executes another |
| Reverse proxy forwarding | Proxy forwards request upstream | Usually no | Copying unsuitable headers/creds, trusting spoofed `Host`/`X-Forwarded-*` |
| Server-side URL fetch | Backend uses HTTP client to call a URL | Not necessarily | SSRF; auto-following redirects to disallowed networks |

### Internal Forwards and Access Control

Suppose middleware enforces access on `/public/view`, and then a rewrite rule routes the request to an admin-only handler. If permissions are checked only on **the initial path** and the target handler skips policy enforcement, an **authorization bypass** occurs.

```text
Request arrives at /public/view
        |
        v
Middleware checks /public/view
        |
        v
Rewrite -> /admin/export
        |
        v
Handler /admin/export: MUST enforce its own proper authorization
```

Internal forward behavior varies across frameworks. Always trace **the actual request path** and ensure sensitive handlers enforce authorization regardless of whether invoked directly, rewritten, or forwarded.

### Reverse Proxies and Header Forwarding

Proxies often pass client headers upstream and add `Forwarded`, `X-Forwarded-Proto`, or `X-Forwarded-Host` describing the original request. These values are trustworthy only when **set/normalized by a trusted proxy**; if external clients can inject them and the framework trusts them, the system can build wrong-host absolute URLs or make flawed security decisions.

Specifically avoid:

- Using unchecked `Host`/`X-Forwarded-Host` to construct absolute `Location` URLs for verification or login emails.
- Forwarding all inbound headers—especially `Authorization`, `Cookie`, and internal credentials—to arbitrary upstreams.
- Assuming a path permitted by the proxy exempts the target handler from authorization.
- Relying on unverified `X-Forwarded-For` alone to decide "request is from internal network."

## 8. Parsing URLs Properly to Prevent Open Redirects

Systems intending only to send users back to **in-app paths** should prefer one of two strategies:

1. **Key-based mapping:** parameter `destination=dashboard` maps server-side to `/dashboard`.
2. **Strictly validated relative path:** accept only a defined path syntax; reject absolute URLs, network-path references, control characters, backslashes, and ambiguous syntax.

Never rely on naive checks like:

```text
if next.startsWith("/") then allow
```

Because `//other.example.test/page` also starts with `/` and can be treated by clients as navigating to another host. Nor rely on:

```text
if next.contains("example.test") then allow
```

Because substrings prove neither hostname nor origin.

### Key-Based Allowlist Pattern in Java

A login API with a few valid destinations can avoid parsing user-supplied URLs altogether:

```java
import java.util.Map;

final class LoginDestination {
    private static final Map<String, String> PATHS = Map.of(
        "dashboard", "/dashboard",
        "profile", "/account/profile",
        "orders", "/orders"
    );

    static String resolve(String key) {
        return PATHS.getOrDefault(key, "/dashboard");
    }
}
```

For example, upon successful login, the server returns:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
```

In real applications, check the user's authorization for **the target route** independently of how the route was chosen. Destination mapping does not replace authorization.

### When Business Needs Require External Redirects

Maintain a server-managed list of allowed **origins** (scheme, host, port) and validate after parsing the URL with a reliable parser. Match exact hostnames or DNS labels along strict boundaries—never use sloppy `endsWith("example.test")` (lacking dot-boundary checks).

Example policy:

```text
Allowed:
  https://portal.partner.example.test:443
  https://billing.partner.example.test:443

Denied:
  http://portal.partner.example.test
  https://unlisted.partner.example.test
  https://portal.partner.example.test.evil.invalid
```

Both scheme and port belong to the policy. Handle IDNs, trailing dots, and alternate host forms using the same parser and canonicalization rules. Avoid validating with one parser and emitting redirects through a serializer that parses URLs differently.

## 9. Server-Side HTTP Clients: Auto-Following Redirects Can Cross Boundaries

In Java, `HttpClient` exposes `followRedirects`. When integrating third parties and needing per-hop target control, start with **never auto-following redirects**:

```java
import java.net.http.HttpClient;

HttpClient client = HttpClient.newBuilder()
    .followRedirects(HttpClient.Redirect.NEVER)
    .build();
```

Upon receiving a `3xx` response, the app can:

1. Read `Location` and resolve relative URIs against the current URL.
2. Validate the new URL's origin/scheme/port against server-side policy.
3. Evaluate DNS, actual peer IP, and network egress for external URLs (the SSRF boundary).
4. Decide whether to resend method, body, and headers; attach `Authorization` only if valid for **the newly verified destination**.
5. Enforce hop caps, body limits, timeouts, and loop detection.
6. Issue the next request only after all checks pass.

This is a design sequence, not production code; DNS/peer IP and proxy enforcement cannot be achieved solely by calling `URI.getHost()`.

### Why "Only Check the First Request" Is Wrong

Suppose a client executes:

```text
First request:
  https://media.partner.example.test/image/42  (allowed)

Response:
  302 Location: https://other.example.test/download

Next request:
  https://other.example.test/download           (unapproved)
```

If the client auto-follows redirects, code checking only the initial URL **never sees policy violations on later hops**. When fetching user-supplied URLs, redirects can also chain into SSRF if the new target points internally. Proper defenses run at every hop **and at connection time**.

## 10. Redirects in OAuth/OIDC and Auth Callbacks

In OAuth 2.0 / OpenID Connect, `redirect_uri` plays a specialized role: the authorization server redirects the browser back to a client's registered callback URI after authentication/consent. Never confuse it with a generic app `next` parameter.

If a system allows overly broad `redirect_uri` choices, authorization codes or auth data can be directed to unintended callbacks.

### Required Constraints

- Register **explicit redirect URIs** and enforce exact matching per protocol/client-type rules; avoid arbitrary origin wildcards or chaining open redirects through valid callbacks.
- Use `state` to bind responses to initial auth requests, mitigating CSRF/mix-ups in applicable OAuth flows; use **PKCE** for authorization-code flows.
- Avoid putting access tokens, ID tokens, or session secrets in the query of generic redirects.
- Callbacks must validate state and token/issuer/audience per design and establish sessions safely.
- Never construct `redirect_uri` from unvalidated request `Host` or `X-Forwarded-Host` headers.
- Any post-callback `next` parameter must use key mapping or an approved destination list—never turn an auth callback into an open redirect.

**Note:** Some OAuth client types, like native apps using loopback callbacks, have explicit URI/port matching exceptions in the standard. Do not turn "exact match" advice into a naive string comparison that breaks official client rules.

## 11. Common Misconceptions

| Statement | Assessment |
| --- | --- |
| "302 redirects are always safe because no body is sent." | False. Target URLs can still carry secrets, and HTTP clients can send headers/cookies per their own policies. |
| "Any HTTPS target is safe." | False. HTTPS protects transport and authenticates servers when used properly, not whether the target is business-approved. |
| "Open redirects automatically leak all root domain cookies." | False. Cookies are scoped; inspect domain/path/Secure/SameSite and code. |
| "If a URL starts with `/`, it is local." | False. `//host/path` is a network-path reference and must be blocked when only local paths are permitted. |
| "Middleware checked permissions on the initial URL so internal forwards are safe." | False. Final handlers still need authorization checks after rewrites/forwards. |
| "Using 303 means Location doesn't need checking." | False. `303` defines the next request's method, not destination safety. |
| "HttpClient automatically strips all sensitive headers on host changes." | Cannot assume. Varies by library, version, config, and custom headers. |
| "If the initial URL is allowlisted, all subsequent redirects are valid." | False. Every hop can change scheme, host, port, or real IP. |

## 12. Observability via Logs and Incident Analysis

Security teams need to correlate **the initial request**, **redirect/forward decisions**, and **subsequent generated requests**. With reverse proxies, logging only the outer edge misses actual target URLs or upstreams called.

Useful log fields:

- Trace/request ID and business flow ID, e.g., `login-redirect`, `webhook-delivery`, `proxy-forward`.
- HTTP method, status, redirect hop count; normalized source and target routes.
- Destination scheme, hostname, port (avoid logging queries); allow/deny decision and reason.
- For server-side fetches: validated origin and peer IP, redirect count, upstream or proxy name.
- Whether credentials were attached by **category** (never values), and whether body replay was allowed.
- For internal forwards: final handler and authorization outcome at target handler.

Combined log examples:

```text
trace=login-101 inbound=/login status=303
destination_kind=LOCAL_KEY destination=dashboard
resolved_path=/dashboard decision=ALLOW

trace=login-102 inbound=/login status=400
destination_kind=EXTERNAL_URL
decision=DENY_UNREGISTERED_DESTINATION

trace=fetch-201 origin=reports.partner.example.test
upstream_status=307 next_origin=archive.partner.example.test
decision=DENY_REDIRECT_ORIGIN authorization_forwarded=false

trace=route-302 inbound_route=/public/view
effective_handler=/admin/export authorization=DENY
```

**Never log token values, session cookies, authorization codes, passwords, personal payloads, or raw URLs with sensitive queries.** Client error messages must not reveal internal configuration or secrets either. Metrics worth tracking: rejected redirect rate, redirect loops, cross-origin redirects, blocked credential forwards, and unauthorized route forwards.

### Distinguishing Policy Errors from Transport Errors

- `400 Bad Request` or `422 Unprocessable Content` fit when `next`/URL inputs fail API formatting/rules.
- `403 Forbidden` fits when policy denies a valid destination/route.
- `502 Bad Gateway` or `504 Gateway Timeout` relate to upstream errors in proxies/fetches, per service behavior.
- `3xx` is not a security error code; `Location` and client handling determine safety.

A status code alone neither proves an open redirect nor credential exposure. Correlate the response, next request, and policy decision.

## 13. Regression Test Matrix

Test in isolated environments using `.test`/`.invalid` domains, mock servers, and test accounts; ensure request logs are accessible at both client and target. Never send real credentials to unauthorized servers.

| Scenario | Input or Behavior | Expected Result |
| --- | --- | --- |
| Redirect to valid page | `next=dashboard` | `303 Location: /dashboard` via server-side mapping |
| Absolute URL outside allowlist | `next=https://untrusted.example.test` | Rejected or falls back to default page; no arbitrary `Location` |
| Network-path reference | `next=//untrusted.example.test` | Not treated as local path |
| Lookalike host near allowlist | Host embeds valid domain string in invalid position | Rejected by hostname/origin check |
| Inconsistent URL parsing | Input with userinfo, escapes, backslashes, control chars, or ambiguous encoding | Rejected or normalized via single unified rule |
| Cross-origin redirect from backend | Upstream returns `302 Location` outside list | Blocks new hop; strips credentials |
| Request carrying body | Upstream returns `307` or `308` to another target | Never replays body to unapproved origin |
| Redirect loop | Circular `301/302` chain | Stops at hop limit; frees connections |
| HTTPS downgrade | `https` → `http` in sensitive flow | Blocked per policy |
| OAuth callback | Unregistered `redirect_uri` or callback open redirect | Rejects invalid redirect and checks state/PKCE per flow |
| Internal rewrite | Public route rewritten to privileged handler | Target handler denies under-privileged user |
| Forward headers | Reverse proxy receives external `X-Forwarded-Host` | Never uses untrusted value to build absolute `Location` |
| Client cookie jar | Redirect to another origin in test harness | No cookies/headers leak past approved scope |
| Info in URL/referrer | Visit route with sensitive test data | Never echoes secrets in `Location` or logs; enforces appropriate referrer policy |
| Relative redirect URL | `Location: ../next` | Resolves properly against current URL and enforces policy afterward |
| Cache tests | `301` and sensitive login/logout responses | Never mis-cached across contexts or persistently mis-redirected |

With real HTTP clients, inspect **the exact request sent to the final target**: method, authority, cookies, headers, body, and scheme. A unit test covering only a `next` validation helper misses an HTTP client auto-following `Location`.

### Properties to Automate in Tests

1. Every redirect derived from an external parameter points to a destination allowed by server-side policy.
2. Every new request after a redirect re-validates its target before sending.
3. Credentials are bound to specific destinations and never propagate elsewhere without explicit authorization.
4. Every privileged handler enforces authorization at execution time regardless of how it was invoked.
5. Redirect hops and consumed resources are bounded; errors never trigger infinite loops or secret leaks.

## 14. Real-World System Audit Workflow

When tasked with auditing a login, payment, proxy, or URL-fetch flow:

1. **Diagram the request chain:** inbound URL → app → `Location` response or forward → outbound request → final handler.
2. **Mark external inputs:** `next`, `returnUrl`, `Host`, `X-Forwarded-Host`, callback URLs, third-party `Location` responses.
3. **Identify who issues the next request:** browser, frontend app, reverse proxy, Java HTTP client, or background worker.
4. **Read target policy:** allowed local routes/origins, URL parsing logic, schemes/ports, redirect rules, and route permissions.
5. **Inspect carried data:** cookies, `Authorization`, custom headers, bodies, `Referer`, URL tokens; verify allowed contexts for each.
6. **Verify live behavior:** inbound/outbound/final-handler logs; test unexpected branches in authorized environments.
7. **Fix at the root:** server-side destination mapping, origin validation, per-hop checks, final-handler authorization, least privilege on proxies/fetchers.
8. **Run regression tests:** focus on `301`/`302`/`303`/`307`/`308`, redirect loops, cross-origin transitions, HTTPS downgrades, relative URLs, and credential forwarding.

Never ban redirects mechanically: legitimate redirects are normal HTTP, especially for logins, URL changes, and Post/Redirect/Get. Security lies in **authorized targets, permission context, and carried data**.

## 15. Case Study Exercises

### Scenario A — Login with `next` Parameter

After login, an app emits:

```http
HTTP/1.1 302 Found
Location: //outside.example.test/welcome
```

The developer checked that `next` started with `/` before assigning it to `Location`.

**Question:** Why is that check insufficient? What would you replace it with?

**Suggested Answer:** `//` causes browsers to treat it as a URL to another host. Use server-side key-to-path mapping or parser/validation rejecting network-paths, absolute URLs, and ambiguous syntax; the final route must still check authorization.

### Scenario B — Fetching Partner Documents

The backend uses `Authorization: Bearer ...` to call an approved endpoint. The endpoint returns `307` to another host. The client is configured to auto-follow redirects.

**Question:** Which component must decide whether to forward the token and body?

**Suggested Answer:** The backend HTTP client or request policy layer executing the new hop. It must validate origin, scheme/port, credential rules, and body replayability before sending. Never rely on the first URL's approval for subsequent hops.

### Scenario C — Internal Forward After Middleware

A request to `/report/public` passed public-report permission checks. A rewrite routes it to `/report/admin/export`.

**Question:** Should you trust the authorization check from the initial route?

**Suggested Answer:** No. The handler executing the sensitive operation must verify permissions at execution time; rewrites/forwards must never turn a public route into admin access.

### Scenario D — "External Redirect Leaks Cookies?"

A tester sees `302 Location: https://outside.example.test` and concludes `app.example.test`'s `Cookie: session=...` will definitely be sent to the external target.

**Question:** Is that conclusion accurate?

**Suggested Answer:** Not yet. Browsers enforce cookie scoping and attributes. Inspect actual requests, cookie domain/path, and whether custom code/HTTP clients copy cookies manually. Uncontrolled external redirects remain their own risk nonetheless.

### Scenario E — `303` Response

Backend processes a POST and returns `303 Location: /success`. Someone comments that `303` is completely safe since the next request is GET.

**Question:** What else must be checked?

**Suggested Answer:** Validate `Location`, permissions on `/success`, secrets in URLs and `Referer`, and caching of sensitive data. `303` clarifies method flow, without replacing target controls or authorization.

## 16. Takeaways and Reference Materials

Redirects and forwards are normal HTTP mechanisms that can cross **trust boundaries** when external input chooses targets or access data travels out of scope. Always distinguish: **which destinations are allowed? who issues the next request? which credentials/bodies may accompany it? where does the final handler check permissions?**

Quick design checklist:

- Prefer **destination keys** mapped server-side to explicit routes.
- Validate `Location`/URLs with a parser, catching relative references and network-paths.
- Control origin, scheme, port, and every redirect hop in server-side HTTP clients.
- Forward cookies, `Authorization`, tokens, and bodies only to explicitly authorized destinations.
- Enforce authorization at the final handler regardless of forwards/rewrites/proxies.
- Bound redirects, timeouts, and responses; log policy decisions without secrets.
- Include cross-origin, method/body redirect, and ambiguous URL cases in regression suites.

Foundational references:

- **RFC 9110 — HTTP Semantics:** `Location`, `Referer`, statuses `301`, `302`, `303`, `307`, `308`, and redirect behavior.
- **RFC 3986 — URI Generic Syntax:** URI-references, relative references, authority, and URL resolution.
- **RFC 9112, RFC 9113, RFC 9114:** HTTP/1.1, HTTP/2, and HTTP/3 message representations.
- **OWASP Unvalidated Redirects and Forwards Cheat Sheet:** guidance on preventing open redirects and forwards.
- **OWASP OAuth 2.0 Cheat Sheet / OAuth 2.0 Security Best Current Practice:** controlling `redirect_uri`, `state`, PKCE, and auth flow boundaries.
