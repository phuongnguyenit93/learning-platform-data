# Related Open Redirects: Controlling Destination URLs in CSS, HTML, and Navigation Flows

> **Chapter:** CSS and URLs  
> **Lesson:** Related open redirects  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — studying injection vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax. Scope includes SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, alongside parameterization, output encoding, testing, and context-aware defense.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what an **open redirect** is, and how it relates to **URL injection**, **XSS/HTML injection**, and browser trust boundaries without equating them.
2. Distinguish **HTTP redirects** via the `Location` header from **client-side navigation** via JavaScript, meta refresh, or links.
3. Recognize tricky URL inputs: `//host`, backslashes, `@` userinfo, lookalike domains, percent encoding, Unicode, ports, schemes, and multi-step navigation chains.
4. Design policies preferring **route IDs/fixed destinations**, or allowing only explicit origins/paths after proper URL parsing.
5. Apply Node.js/Express, Python/Flask, and Java/Spring examples to handle login return paths and partner links without trusting raw request redirect URLs.
6. Evaluate OAuth/OIDC, SSO, password resets, tracking links, short links, proxies, and APIs that follow redirects automatically.
7. Distinguish **CSS `url()` resource loading** from **page navigation**; evaluate CSS/URL injection alongside XSS risks at other sinks.
8. Design unit, integration, browser, and property-based tests plus review checklists verifying **final destination, permissions, and transmitted data**.

## 1. What Is an Open Redirect?

An **open redirect** (CWE-601) is a flaw where an application lets **untrusted input pick a navigation destination** outside the policy the application intended to allow. A common example is a login page with a `next` parameter:

```text
https://app.example.test/login?next=https://outside.example.test
```

After processing, the server responds:

```http
HTTP/1.1 302 Found
Location: https://outside.example.test
```

If the application always lets `next` dictate the entire `Location` header, anyone who can craft a request URL can make a legitimate website redirect visitors to an address of their choosing.

The risk is not merely "the user gets sent to another page": a link beginning on a **trusted domain** can be abused to **deceive recipients**, break authentication flow assumptions, confuse URL filters, or steer automated clients to unexpected targets.

**Not every external redirect is a vulnerability.** A commerce app may intentionally route users to a payment gateway or partner documentation. The distinction lies in whether the **destination is within policy, authorized, and derived from trusted configuration**.

## 2. How Do Open Redirects Relate to the CSS and URLs Chapter?

The **CSS and URLs** chapter covers many points where user data enters **URL-valued sinks**:

- `<a href>` and navigation buttons: URLs opened when users interact.
- `window.location.assign(...)`, `location.href = ...`, or `location.replace(...)`: JavaScript page transitions.
- HTTP `Location`: server-issued redirect responses.
- `<meta http-equiv="refresh">`: page-configured navigation.
- `<form action>`: URL receiving form data; not necessarily a redirect, yet can transmit data to another origin.
- CSS `url(...)` and `@import`: resource references (images, fonts, stylesheets); **typically not top-level navigation**.
- URLs inside SVG, iframes, media elements, and other attributes: each sink carries distinct capabilities.

The common thread is that **URL data is not just display text**. It can determine connection endpoints, navigation destinations, or where data is sent.

**Open redirect** centers on **controlling navigation targets**. **URL injection** has broader scope, encompassing resource-loading URLs, form submissions, and URL-consuming APIs. **CSS injection** concerns controlling CSS grammar; a `url()` loading an external image does not automatically become an HTTP redirect.

## 3. Data Flow: From Request to Browser Navigation

```text
User / external request
         |
         |  ?next=..., form returnUrl, HTTP header
         v
   Server/controller
         |
     +---+-------------------+
     |                       |
     v                       v
Raw next as Location    Validated Route ID
     |                       |
     v                       v
HTTP 30x Location       Internal fixed path
     |                       |
     +-----------+-----------+
                 |
                 v
          Browser receives URL
                 |
          Parse scheme / host /
          path / query / fragment
                 |
                 v
       Navigate to actual target
                 |
          +------+-------+
          |              |
          v              v
     Expected        External origin
    same-origin      outside policy
```

Three layers require protection:

1. **Input → redirect target:** never let raw user input select an out-of-scope URL.
2. **URL parsing → actual target:** use a proper URL parser rather than substring matching or naive concatenation.
3. **Navigation → business security:** never send tokens, auth codes, form data, or user data to unintended destinations.

A redirect without script injection can still be dangerous. Conversely, a safely parsed URL does not prove the navigation is valid for **permissions and business logic**.

## 4. HTTP Redirects: `Location` and 3xx Status Codes

A redirecting HTTP response:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
```

Browsers/clients can follow the URL in `Location`. Common status codes:

| Code | Key design meaning |
|---|---|
| `301 Moved Permanently` | Permanent redirect; browsers/caches may remember it; do not use casually for dynamic targets |
| `302 Found` | Temporary redirect; historical clients may switch POST to GET in some contexts |
| `303 See Other` | Suitable after POST forms when redirecting to a GET result page |
| `307 Temporary Redirect` | Preserves method/body per HTTP semantics; exercise caution with external targets |
| `308 Permanent Redirect` | Preserves method/body and is permanent; needs explicit cache policy |

Avoid using these codes out of habit when forwarding a **request body** could leak sensitive data. For instance, a POST carrying user data that receives `307`/`308` to an external origin may cause the client to resend the method and body according to its rules.

**An HTTP 3xx status alone does not prove safety.** What decides safety is `Location`, real client behavior, and the target-selection policy.

When redirecting after login or a form POST, a common pattern is **POST/Redirect/GET** using `303` to an approved internal path.

## 5. Client-Side Redirects Differ from Server Redirects

Beyond HTTP `Location`, JavaScript can change pages:

```javascript
// Unsafe if nextUrl is arbitrarily controlled by the client.
const nextUrl = new URLSearchParams(location.search).get("next");
window.location.assign(nextUrl);
```

Common APIs:

- `location.href = url`: changes URL, typically triggers navigation.
- `location.assign(url)`: navigates and usually retains history for Back.
- `location.replace(url)`: navigates, replacing the current history entry.
- `window.open(url, ...)`: opens a new browsing context; also governed by popup policy and target/rel.
- `<a href=url>`: user clicks a link; does not navigate immediately on render.
- `<meta http-equiv="refresh" content="0; url=...">`: browser may navigate per meta tag content.

If `url` comes from a query parameter and passes straight into a navigation API, that is a **client-side open redirect** when the target lies outside policy. It can exist even when the backend never returns HTTP 30x.

A link to an external site can be a valid feature. Yet if an app renders a link labeled "Return to app" while `href` is controlled by someone else, that is **loss of destination control**.

## 6. Anti-Pattern: Directly Reflecting `returnUrl`

Unsafe Express example:

```javascript
app.post("/login", (req, res) => {
  // Assume authentication succeeded.
  const next = req.body.next || "/dashboard";
  res.redirect(302, next);
});
```

Weaknesses:

1. `next` is raw request data, not a verified destination.
2. Altering `next` can send the user to another website.
3. Values looking like internal paths may be treated by URL parsers as **network-path references** or absolute URLs.
4. No separation between allowed origins and paths.
5. In a login flow, the app wraps the redirect link in the **cover of a trusted domain**.

Similarly, patterns needing review:

```python
return redirect(request.args["next"])
```

```javascript
window.location.href = queryParams.get("returnUrl");
```

```java
return "redirect:" + userProvidedTarget;
```

These are **anti-patterns whenever external parties can choose values freely**. `redirect`, `Location`, or `location.href` themselves are not inherently unsafe.

## 7. Consequences and Exploitation Conditions

Impacts can include:

- **Phishing/brand abuse:** URLs begin on a familiar domain before redirecting to a deceptive website.
- **Bypassing naive URL checks:** tools inspecting only the initial URL without checking post-redirect targets can be tricked.
- **Breaking login/SSO flows:** altered navigation steps can expose auth data if the architecture or configuration transmits tokens/codes unsafely.
- **Leakage via URL/referrer:** queries/fragments or data attached to out-of-policy redirect targets may contain sensitive info depending on mechanisms and browser policies.
- **Chaining with SSRF:** an HTTP client that auto-follows redirects can connect to addresses bypassed after the initial-hop check.
- **Spoofed UI/misplaced trust:** users may assume the final page still belongs to the app because the link began on the real domain.

Do not claim open redirects **automatically** steal cookies, take over accounts, or execute code. Browsers enforce origin/site cookie policies; credentials are not automatically sent to unrelated domains merely because of a redirect. Real impact must be assessed against data flows and privileges.

In particular, never place passwords, access tokens, session tokens, or secrets inside `next` URLs or query parameters that could be forwarded externally.

## 8. URL Edge Cases That Trip Up Reviewers

The strings below are **test fixtures** for exercising parsers/validators, not invitations to redirect real users to disallowed websites.

| Example input | What to check |
|---|---|
| `/dashboard` | Whether the internal path is permitted |
| `//outside.example.test/path` | Network-path reference can select an external host |
| `///outside.example.test` | Slash normalization and parser differences |
| `\\outside.example.test\path` | Backslashes may receive special handling under some schemes |
| `https://outside.example.test` | Absolute URL picking an external origin |
| `https://app.example.test.outside.example.test` | Spoofed subdomain/suffix resembling a trusted host |
| `https://app.example.test@outside.example.test` | `app.example.test` is in userinfo; actual host follows `@` |
| `https://app.example.test:444/path` | Non-standard port differing from expected origin |
| `http://app.example.test/path` | Non-HTTPS scheme |
| `https://APP.EXAMPLE.TEST/path` | Hostname case normalization |
| `/dashboard/../admin` | Dot-segment normalization may alter path |
| `/%2F%2Foutside.example.test` | Encoded slashes; decoding layers may diverge |
| `%2F%2Foutside.example.test` | Decoded before validation/navigation? |
| `/dashboard?next=...` | Does query on internal target trigger another redirect? |
| `/dashboard#fragment` | Does fragment carry sensitive data or influence client JS? |
| Input with CR/LF/control chars | Do header handling and URL parsing differ? |
| Unicode/IDN hostname | Canonicalization/punycode and domain policy |

Not **every string** is interpreted by browsers or backends as an external redirect. Outcomes depend on parser, scheme, framework, and current document URL. Tests must inspect the **parsed URL and actual target** on the production stack rather than assigning one universal semantics to all runtimes.

## 9. Double Slashes: `//host`

A URL starting with `//` is usually a **network-path reference**. When resolved relative to an HTTP(S) URL, it can inherit the base scheme while swapping the **host**.

Illustrative example under the WHATWG URL parser:

```javascript
const base = "https://app.example.test/login";
const candidate = "//outside.example.test/welcome";

const parsed = new URL(candidate, base);

console.log(parsed.href);
// https://outside.example.test/welcome
```

Thus a validator like:

```javascript
// Wrong: checks only for leading '/'.
if (next.startsWith("/")) {
  res.redirect(next);
}
```

is not enough to guarantee redirects remain inside the application.

Defenses:

- Best: **do not accept raw paths**; accept server-mapped route IDs.
- If paths must be accepted, parse against a fixed base and compare **origin**.
- Check paths against an allowlist and prevent parser mismatches/double decoding.
- Reject inputs where callers arbitrarily inject schemes, hosts, or ports.

## 10. Userinfo `@`: A Trusted Domain Name Might Not Be the Real Host

An absolute URL can have the form:

```text
https://user-info@host.example.test/path
```

The portion before `@` is **userinfo**, not necessarily the hostname. Example:

```text
https://app.example.test@outside.example.test/
```

In this URL structure, the real host is `outside.example.test`. A substring check like:

```javascript
if (next.includes("app.example.test")) {
  // NOT yet safe.
}
```

can accept the wrong destination.

Likewise, raw `endsWith("example.test")` can be fooled by paths/queries or another hostname depending on spelling. **Always parse into a URL object before comparing structured fields**, and check host/origin per explicit policy.

If the application does not need usernames/passwords in URLs, reject URLs with non-empty `url.username` or `url.password`, even when the origin is allowlisted.

## 11. Canonicalization: Parse Once, Check the Right Fields

URLs have many representation layers:

- Schemes and hosts follow case-insensitivity rules where applicable.
- Unicode hostnames can map to ASCII (IDNA/punycode), depending on parser.
- Default ports can be normalized away.
- Dot segments can be collapsed.
- Percent-encoded characters may stay encoded or be decoded at different layers.
- Backslashes carry different meanings depending on URL type/scheme.
- Forwarded headers/reverse proxies can cause servers to reconstruct wrong base URLs.

**Common mistake:**

```text
raw string -> decodeURIComponent multiple times -> check with regex
           -> pass raw or another version to Location
```

This creates a **validate-one-value, navigate-another** flaw.

Good approach:

1. Define the input contract: route ID, relative path, or absolute URL?
2. Parse with the URL library matching **the runtime that will consume the URL**.
3. Check scheme, origin/host/port, path, query, and fragment per policy.
4. **Use the exact validated result** or a URL reconstructed from safe components for `Location`.
5. Avoid repeated manual decoding/encoding; test transformations across proxies, routers, frameworks, and browsers.
6. If downstream backends/proxies re-resolve URLs, verify cross-layer canonicalization.

**No single regex** guarantees compatibility across all URL parsers. When high assurance is needed for navigation, route IDs/constant targets are simpler than accepting arbitrary URIs.

## 12. Preferred Design: Route IDs Instead of URLs

Instead of accepting:

```json
{
  "next": "https://somewhere.example.test/path"
}
```

accept a schema-constrained business selection:

```json
{
  "continueTo": "orders"
}
```

The server maps it itself:

```text
home    -> /home
orders  -> /orders
profile -> /account/profile
```

This route table:

- Prevents users from choosing schemes, hostnames, or ports.
- Prevents URL parsers from resolving external destinations from raw input.
- Makes checking permissions for specific business routes straightforward.
- Keeps policy stable across domain/hosting refactors.
- Can be reused for login, logout, profile updates, or checkout flows.

**Route IDs are the best default** when destinations are finite. When complex deep links are needed, use typed route + parameters instead of falling back to raw URLs merely to write less code.

## 13. Node.js/Express: Safe Redirects with a Route Allowlist

Illustrative example:

```javascript
const express = require("express");
const app = express();

app.use(express.urlencoded({ extended: false }));

const ROUTES = new Map([
  ["home", "/home"],
  ["orders", "/orders"],
  ["profile", "/account/profile"]
]);

app.post("/login/finish", (req, res) => {
  // Assume auth middleware has populated trusted req.user.
  if (!req.user) {
    return res.sendStatus(401);
  }

  const choice = req.body.continueTo ?? "home";

  if (typeof choice !== "string") {
    return res.status(400).json({
      error: { code: "INVALID_CONTINUATION" }
    });
  }

  const destination = ROUTES.get(choice);

  if (destination === undefined) {
    return res.status(400).json({
      error: { code: "INVALID_CONTINUATION" }
    });
  }

  // Destination comes from server constants, never raw request URLs.
  return res.redirect(303, destination);
});
```

Safeguards:

1. No `res.redirect(choice)` call.
2. `Map` holds only app-defined constants.
3. Invalid choices are rejected rather than silently going external.
4. `303` matches the illustrated POST/Redirect/GET flow.
5. `req.user` must come from proper authentication middleware and session management; the snippet does not depict a full login implementation.
6. Even a valid route still requires **authorization** before serving sensitive data on the target page.

For parameterized routes like `/orders/:id`, the server must validate the ID against a schema, check permissions, and build the URL from a route builder—never passing raw `req.body.next` as the destination.

## 14. Python/Flask: `url_for` with Approved Endpoints

Flask provides `url_for` to generate URLs from endpoints and arguments:

```python
from flask import Flask, abort, redirect, request, url_for

app = Flask(__name__)

ALLOWED_DESTINATIONS = {
    "home": "home",
    "orders": "orders",
    "profile": "profile"
}

@app.post("/login/finish")
def finish_login():
    # Assume current_user is authenticated by middleware.
    if not current_user.is_authenticated:
        abort(401)

    # getlist detects duplicate parameters, avoiding ambiguity.
    values = request.form.getlist("continueTo")
    if len(values) > 1:
        abort(400)

    choice = values[0] if values else "home"
    if choice not in ALLOWED_DESTINATIONS:
        abort(400)

    endpoint = ALLOWED_DESTINATIONS[choice]
    return redirect(url_for(endpoint), code=303)
```

Endpoints `home`, `orders`, `profile` and `current_user` are assumed application components that must be defined in a real project.

Design benefits:

- Input selects only **a key from an approved table**.
- `url_for` generates application paths by default rather than pulling external targets from requests.
- Path generation is handled by the framework/router rather than URI string concatenation.
- Does not depend on client-sent HTTP `Host` to construct absolute redirects when unneeded.
- Checks duplicate parameters and wrong types before redirecting.

For parameterized routes, validate inputs first, then call `url_for("order_detail", order_id=validated_id)` and enforce authorization independently at the target endpoint.

## 15. Java/Spring: Avoid Raw Redirect Prefixes

Unsafe example:

```java
// Unsafe if next is controlled by an HTTP request.
return "redirect:" + next;
```

Use an enum/allowlist to avoid reading raw URLs from requests:

```java
private static final Map<String, String> ROUTES = Map.of(
    "home", "/home",
    "orders", "/orders",
    "profile", "/account/profile"
);

@PostMapping("/login/finish")
public String finishLogin(
        @RequestParam(defaultValue = "home") String continueTo,
        Principal principal) {

    if (principal == null) {
        throw new ResponseStatusException(
            HttpStatus.UNAUTHORIZED
        );
    }

    String destination = ROUTES.get(continueTo);
    if (destination == null) {
        throw new ResponseStatusException(
            HttpStatus.BAD_REQUEST
        );
    }

    return "redirect:" + destination;
}
```

Although the final line still concatenates `"redirect:"` with a string, **that string comes from a server constant map**, never arbitrary input. That is the crucial security distinction.

This snippet is controller-level and requires appropriate imports and Spring Security/CSRF configuration in a real app. When POST involves login, verify the framework's actual redirect status/method behavior in browsers rather than assuming `303` from the return syntax.

## 16. When User-Suggested Internal Paths Must Be Supported

A product may require post-login deep links. If route IDs do not suffice, enforce a stricter contract:

- Accept only **root-relative paths**.
- Must start with `/`, yet **never** `//`.
- Reject backslashes and control characters before parsing.
- Parse against a **server-owned** base origin, never unverified `Host` headers.
- Compare **origin** against the base.
- Permit only **enumerated paths** or route templates with validated parameters.
- Query strings may contain only schema-valid keys and values.
- Disallow raw fragments unless required by the feature.
- Use the reconstructed result, never echoing raw input verbatim.

The broader the policy, the more canonicalization/routing cases must be tested. **Same-origin does not equal business safety** if a path hits another redirect endpoint or an unauthorized action.

## 17. Node.js: Helper Permitting a Finite Set of Internal Paths

Strict policy example for three paths with no query/fragment:

```javascript
const APP_ORIGIN = "https://app.example.test";
const SAFE_PATHS = new Set([
  "/home",
  "/orders",
  "/account/profile"
]);

function safeInternalPath(input) {
  if (typeof input !== "string" ||
      input.length < 1 || input.length > 300) {
    return null;
  }

  // Disallow control chars, backslashes, or double slashes.
  if (/[\u0000-\u001F\u007F\\]/u.test(input) ||
      !input.startsWith("/") ||
      input.startsWith("//")) {
    return null;
  }

  let parsed;
  try {
    parsed = new URL(input, APP_ORIGIN);
  } catch {
    return null;
  }

  if (parsed.origin !== APP_ORIGIN) return null;
  if (parsed.username || parsed.password) return null;
  if (parsed.search || parsed.hash) return null;
  if (!SAFE_PATHS.has(parsed.pathname)) return null;

  // Avoid returning a string that underwent unexpected normalization.
  if (input !== parsed.pathname) return null;

  return parsed.pathname;
}
```

This snippet is **deliberately strict**, accepting only three exact literal paths. It does not try to "sanitize" arbitrary deep links.

Cases:

- `/orders` → `/orders`.
- `//outside.example.test` → rejected.
- `/orders?next=...` → rejected because query is outside the contract.
- `/orders/../admin` → rejected due to path mismatch.
- `https://outside.example.test` → rejected.
- Unicode or percent-encoded inputs on an allowlisted path are rejected for failing the route contract.

If schema-validated queries are required, parse `searchParams`, validate each key/value, and rebuild queries with `URLSearchParams`; never open `parsed.search` arbitrarily. **Do not loosen the helper to accept any same-origin URL** merely because a new feature adds a target—update the tested route policy instead.

## 18. Partner Redirects: Use Identifiers and Trusted Configuration

Not every redirect stays same-origin. Payments, for example, may require redirecting to an approved gateway.

Avoid:

```javascript
// Unsafe: client chooses partner's absolute URL.
res.redirect(req.query.paymentUrl);
```

Replace with identifiers:

```javascript
const PARTNERS = new Map([
  ["billing", "https://billing.partner.example.test/checkout"],
  ["support", "https://support.partner.example.test/visit"]
]);

function buildPartnerLink(partnerId, publicReference) {
  const configuredTarget = PARTNERS.get(partnerId);
  if (!configuredTarget) {
    throw new Error("Unsupported partner");
  }

  if (typeof publicReference !== "string" ||
      !/^[A-Za-z0-9_-]{1,32}$/.test(publicReference)) {
    throw new Error("Invalid reference");
  }

  const url = new URL(configuredTarget);

  if (url.protocol !== "https:" ||
      url.username || url.password) {
    throw new Error("Invalid configured partner URL");
  }

  url.searchParams.set("ref", publicReference);
  return url.toString();
}
```

Notes:

- Partner URLs must come from **reviewed trusted configuration**, never caller input.
- `publicReference` is a **non-secret** ID; never put access tokens/session secrets in external URLs.
- Permission to invoke the partner workflow must be checked independently on the server.
- If partner URLs are configurable in an admin panel, editing permissions must also be protected.
- When partner callbacks return, verify responses/state/signatures per protocol rather than treating returning to the app domain as proof of payment success.

For sensitive flows, prefer **server-to-server confirmation** to verify payment state instead of trusting query parameters on return pages.

## 19. When Absolute URL Allowlists Are Needed, Compare True Origin

If absolute URLs must be accepted for certain permitted origins, inspect the **parsed URL**, never raw substrings.

Node.js example:

```javascript
const ALLOWED_ORIGINS = new Set([
  "https://docs.example.test",
  "https://help.example.test"
]);

function approvedExternalUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048) {
    return null;
  }

  if (/[\u0000-\u001F\u007F\\]/u.test(raw)) {
    return null;
  }

  let url;
  try {
    url = new URL(raw);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (url.username || url.password) return null;
  if (!ALLOWED_ORIGINS.has(url.origin)) return null;

  // Example contract: article viewing only, no query/fragment.
  if (url.search || url.hash) return null;
  if (!url.pathname.startsWith("/articles/")) return null;

  return url.toString();
}
```

**Limitations to understand:**

- This constrains targets to an **origin and path prefix**, not page-level authorization.
- `startsWith("/articles/")` is a coarse limit; if document routes carry IDs/ACLs, validate **each path segment** or build from IDs.
- URLs can carry percent-encoding, Unicode, and dot-segments; run integration tests against the **target origin's real router** if policies depend on paths.
- If an allowed origin **itself has an open redirect**, reaching an allowed origin does not guarantee the **final destination** stays in policy.
- HTTPS and an allowlisted domain do not replace evaluating data-sharing risks via queries/paths.

For specific partner URLs, **constant URL + schema parameters** remains simpler and stronger than accepting arbitrary URLs on that origin.

## 20. `Host` Headers and Reverse Proxies: Do Not Derive Base URLs from Untrusted Sources

Another design flaw is building redirects directly from `Host` or `X-Forwarded-Host`:

```text
Client-controlled Host/X-Forwarded-Host
                |
                v
      App builds absolute URL
                |
                v
         Location: https://...
```

Pattern worth reviewing:

```javascript
const origin = "https://" + req.headers.host;
res.redirect(origin + "/dashboard");
```

If deployment does not constrain `Host` headers and proxy forwarded headers, external requests can influence this value.

Defenses:

- Use a **fixed public base URL from configuration** when absolute URLs are required.
- If relying on forwarded headers, trust them only from **explicitly identified reverse proxies** with proper trusted-proxy settings.
- Reject unrecognized `Host` values at infrastructure/framework layers.
- Never let arbitrary input select protocol, hostname, or port.
- For same-app redirects, prefer root-relative paths like `/dashboard` rather than constructing absolute URLs.
- Test the app both behind the proxy and via direct access if deployment exposes it.

This falls more under **Host header injection / redirect poisoning** than open redirects via `next`, yet shares the root cause of **taking URL authority from an insufficiently trusted source**.

## 21. Query Strings, Fragments, and Sensitive Data

URLs involve more than host/path. Queries and fragments can carry data the app reads or forwards.

Example:

```text
https://app.example.test/continue?next=/dashboard&state=...
```

Notes:

- Never put tokens/passwords/session IDs inside `next`, even when intending an internal redirect only.
- Never blindly copy all of `request.query` onto partner URLs; copy only **explicitly approved fields**.
- Do not assume fragments `#...` reach the server: fragments are normally handled in the browser and **not sent in the HTTP request-target**.
- Client-side JavaScript can read `location.hash` and navigate or pass it to DOM sinks; validate on the client/policy at the point of use.
- Redirect chains can preserve or transform queries/fragments per varying rules; test specific browser/protocol behavior when sensitive data is present.
- Some systems use signed state or short-lived authorization codes; never invent an "auth token" by encoding raw URLs.

**Never leak OAuth codes, password reset tokens, or private data in public URLs and logs** merely to "return to the previous screen."

## 22. OAuth/OIDC: `redirect_uri` Requires Dedicated Policy

OAuth/OIDC uses redirects to send the browser from the application to the authorization server and back to the client's **redirect URI**. This is a privileged flow where casual `res.redirect(req.query.next)` patterns do not belong.

Key principles:

1. Clients must register/use **valid redirect URIs per provider rules**; never let attackers choose arbitrary URIs.
2. Authorization servers must validate redirect URIs per policy; for web clients, registering specific URIs with **exact matching** is vital, and any exceptions must follow standards/provider guidance.
3. OAuth clients must not forward received codes/tokens to raw `next` after callbacks.
4. Use `state` properly for CSRF protection/session binding; when returning to an in-app screen, tie state to a server-side **approved route ID**.
5. PKCE protects authorization code flows where applicable; it **does not replace** redirect URI validation and authorization state.
6. Never trust user-supplied `redirect_uri` or `returnUrl` queries as the client's official callback URL.
7. Never pass secrets across partner redirects simply because a domain looks trusted.

An open redirect on an OAuth-related origin can elevate risk under **certain flow configurations, URI matching rules, or credential-passing modes**. Yet not every open redirect automatically steals authorization codes: evaluate the **actual steps and policies**.

## 23. Safer OAuth Login Flow with State and Route IDs

System-level design:

```text
User selects "continueTo=orders"
          |
          v
App validates route ID
          |
          v
App creates OAuth transaction:
  state = opaque random value
  allowedReturnRoute = "orders"
  session binding + expiry
          |
          v
Authorization request uses fixed redirect_uri
          |
          v
Provider authenticates/redirects to registered callback
          |
          v
App checks state, PKCE, and exchanges code
          |
          v
App establishes session for right principal
          |
          v
App redirects to constant route "/orders"
```

Notes:

- `state` must be unpredictable and validated once per session/transaction.
- If `state` is a signed payload rather than a server-side reference, verify integrity, expiry, and audience/session binding, and **do not embed unnecessary secrets**.
- Target routes should not be re-read from raw `next` at the callback.
- Callbacks must not permit choosing arbitrary domains/ports from queries.
- Auth error pages must not print raw request/redirect URIs containing secrets into public HTML/logs.

**Separate two authorities:** the authorization server determines **which callback** to return to, while the application determines **which in-app route** the logged-in user visits afterward.

## 24. SSO, SAML, Magic Links, and Password Resets

Open redirects can also appear in non-OAuth flows:

- SAML `RelayState` / return targets.
- Email magic links with a `continue` parameter.
- Email verification links returning to the app.
- Password reset pages with a "Back" button.
- Mobile-to-web deep links.
- Workspace invites and document share links.

Distinguish:

1. **Auth/action tokens:** must constrain TTL, audience, usage, and prevent leakage.
2. **Navigation targets:** must comply with route/origin policies, never freely chosen merely because a token is valid.
3. **Final resources:** still require checking user permissions on the tenant/file/order after redirecting.

A syntactically valid `returnUrl` does not grant the user permission to view that resource. Likewise, blocking external redirects does not prevent unauthorized account access if authentication/authorization has other flaws.

## 25. Open Redirect Chains: A Safe Initial Target Can Still Lead Externally

Suppose only this origin is permitted:

```text
https://docs.example.test
```

yet a page on that origin hosts:

```text
/leave?target=...
```

If it forwards arbitrarily, the initial URL passes the allowlist yet leads to another origin **on the second hop**.

When evaluating redirect chains:

- Browsers normally follow multiple HTTP 3xx responses automatically.
- HTTP clients/server-to-server fetchers may also follow automatically if configured.
- Link scanners, preview generators, and security checks might inspect only the **first hop**.
- The final URL can differ in host/protocol/port even when the first request was approved.
- An intermediate hop can alter method/body (see `303`, `307`, `308`).
- A chain can create a redirect loop or amplify requests.

**If the final destination must remain within an origin set**, allowlisting only the first hop is not enough; enforce per-step redirect policies or disable automatic redirect following in sensitive operations.

For browser users, the solid approach is **never accepting arbitrary targets**, even when routed through a "trusted forwarder page."

## 26. Open Redirects and SSRF: Similar in URLs, Different in Executing Actor

**Server-Side Request Forgery (SSRF)** happens when a server is steered into sending requests to addresses the user is not allowed to select. Open redirects happen when another party—typically a browser/client—is sent to an unpermitted target.

The two layers can combine:

```text
Server fetcher receives allowed URL
                  |
                  v
             Initial URL
                  |
             HTTP 302/307
                  |
                  v
       Out-of-policy destination
                  |
                  v
    Fetcher auto-follows redirect
```

A server fetcher must:

- Validate URLs at **every hop**, not only the initial URL.
- Enforce scheme, hostname, port, resolved IP, and DNS/redirect policies appropriately.
- Block loopback, link-local, metadata, and private IP ranges outside policy.
- Disable automatic redirect following when the app needs per-hop checks.
- Enforce timeouts, max redirects, size limits, and network egress policies.
- Never send credentials/`Authorization` headers to new origins unless authorized.

That is **SSRF defense** on the fetcher side, complementing open redirect defense on servers emitting `Location`. Never call CSS `url()` SSRF merely because the browser fetches an image: **the requesting actor** and network privileges differ.

## 27. CSS `url()`: Loading Resources Does Not Equal Page Navigation

CSS example:

```css
.hero {
  background-image: url("https://assets.example.test/banner.png");
}

@font-face {
  font-family: "AppFont";
  src: url("/fonts/app.woff2") format("woff2");
}
```

CSS `url()` generally specifies **resources** like images, fonts, cursors, or imported stylesheets in supporting properties; it **does not navigate the top-level page** like HTTP `Location` or `window.location.assign`.

Yet if users control URLs inside CSS, risks remain:

- Browser sends unexpected requests, potentially leaking metadata/referrer per policy.
- Loading unwanted resources or impacting performance.
- Swapping images/styling to create UI deception.
- URL parser/CSS escape sequences and context injections are poorly handled by HTML encoding.
- If style text is concatenated raw, data can alter **CSS grammar**, extending impact beyond a single URL value.

Therefore:

- Never accept raw CSS source if the feature only needs theme selection.
- Use enums/allowlists for themes, colors, asset names, and resource IDs.
- When resource URLs are needed, have the server build them from **validated asset IDs**.
- Consider `Content-Security-Policy` directives such as `img-src`, `font-src`, and `style-src` as needed.
- Distinguish **CSS injection / resource loading** from **open redirects** and **XSS**.

## 28. CSS Style Injection: Do Not Concatenate Raw `cssText`

Poor JavaScript example:

```javascript
const userValue = new URLSearchParams(location.search).get("bg");
document.querySelector(".card").style.cssText =
  "background-image: url(" + userValue + ")";
```

External data goes straight into a **CSS declaration string**. Beyond destination URL, values can alter CSS grammar or neighboring declarations if source is constructed unsafely.

A better choice when picking an approved image:

```javascript
const THEMES = new Map([
  ["blue", "/assets/themes/blue.png"],
  ["green", "/assets/themes/green.png"],
  ["neutral", "/assets/themes/neutral.png"]
]);

function applyTheme(card, requestedTheme) {
  const assetPath = THEMES.get(requestedTheme);

  if (!assetPath) {
    throw new Error("Unsupported theme");
  }

  // Use only constant paths from a server-controlled allowlist.
  card.style.backgroundImage = "url(" + JSON.stringify(assetPath) + ")";
}
```

Here, input is solely the `requestedTheme` key. Asset paths are already reviewed, eliminating the need to parse/sanitize raw user CSS.

Assigning `element.style.backgroundImage` is still processed by the CSS parser; it is **not a general URL sanitizer**. Safety comes from the **allowlist of `assetPath`**, not merely switching from `cssText` to a property.

## 29. HTML Links, Base URLs, and Redirect UI

A URL in `<a href>` is a **navigation destination on click**, not an HTTP 30x. Yet if the label says "Continue to account" while `href` from a raw query points externally, it creates a misleading flow.

Uncontrolled example:

```javascript
link.textContent = "Return home";
link.href = new URLSearchParams(location.search).get("next");
```

Measures:

- For internal links, select destinations from route IDs or server-built paths.
- For external links, show users the **actual destination hostname** where appropriate.
- Never trust titles/labels as proof a URL is valid.
- For `target="_blank"`, apply suitable `rel` attributes like `noopener`/`noreferrer` as needed; they do not replace URL allowlists.
- Check HTML `<base href>`: an altered `base` can make relative links resolve unexpectedly.
- Use CSP `base-uri` to restrict base URL origins where required.

**HTML attribute escaping** keeps data inside `href` quotes in HTML source; it **does not** verify the protocol or destination of the URL placed in that attribute.

## 30. `javascript:`, `data:`, and Other URL Schemes

Some URL schemes differ from HTTP(S). If an app puts raw input into navigation/link sinks, understand their semantics:

- `https:` and `http:`: network URLs; check origin and HTTPS policy.
- `javascript:`: carries special semantics in certain navigation contexts and can relate to **DOM XSS**, despite browser/CSP restrictions.
- `data:`: can carry inline content; risk depends on element and browser policy.
- `file:` and custom schemes: must not be accepted when only web links are needed.
- `mailto:`, `tel:`: may be valid UI actions, yet cannot rely on a simple HTTP allowlist without considering the use case.

Example:

```javascript
const url = new URL(rawExternalUrl);
if (url.protocol !== "https:") {
  throw new Error("Unsupported URL scheme");
}
```

This is **a necessary condition** for external web links; also constrain host/origin/path/query and disallow userinfo.

Do not claim every `Location: javascript:...` executes in browsers: HTTP redirects to special schemes face browser-specific handling and restrictions. Even so, good policy still **blocks unexpected schemes** from entering redirect APIs.

## 31. Response Splitting and Open Redirects Are Distinct Bugs

If a `Location` header is constructed from data containing newlines/control characters, **header injection/HTTP response splitting** can arise on weak stacks or manual HTTP response builders.

Pattern needing review:

```text
HTTP/1.1 302 Found
Location: <raw user value>
```

Modern frameworks normally reject or normalize dangerous header values, yet **never assume the framework fixes every redirect policy**.

Distinguish:

- **Open redirect:** client chooses an out-of-policy destination.
- **Response splitting:** data alters header/response boundaries.
- **URL parser mismatch:** validator and navigation target interpret inputs differently.
- **XSS:** browser interprets data as script/markup.

Combined defense: never reflect raw URLs, reject control characters, use framework response APIs, build `Location` from verified routes/URL objects, and test through proxies and supported HTTP versions.

## 32. Redirects Must Never Act as Security Filters or Access Controls

A system might assume sending unauthenticated users to login first and then returning them to the target URL makes everything safe.

Mistake:

```text
GET /admin/export
       |
       v
If unauthenticated: /login?next=/admin/export
       |
       v
After login: redirect to /admin/export
       |
       v
No authorization check on export endpoint
```

**Redirects have no authorization role.** `/admin/export` must verify actor, role, tenant, and resource **when handling the request**, whether the user came from login, a bookmark, or another redirect.

The same applies to:

- Payment return URLs.
- File download links.
- Another tenant's dashboards.
- Admin-only screens.
- Password reset completion.
- Account invite/registration links.

Never turn **state-changing operations** into GET URLs and treat redirecting a user there as intent confirmation. CSRF, idempotency, and HTTP method semantics are separate layers.

## 33. `Referrer-Policy`, Link Previews, and Leakage Risks

When browsers navigate, information about the source page can travel via the `Referer` header depending on **`Referrer-Policy`**, context, and browser.

Measures:

- Keep secrets out of queries/fragments on displayed URLs.
- Configure an appropriate `Referrer-Policy`, such as `strict-origin-when-cross-origin` or stricter when business logic demands.
- Evaluate `rel="noreferrer"` per case when opening external links.
- Never copy raw request queries onto external `Location` headers.
- For previews/link scanners and analytics systems, control redirect following and storing final URLs.
- Avoid logging full query strings containing state, reset tokens, or sensitive codes.

**`Referrer-Policy` is defense in depth**, not permission to redirect to arbitrary origins. Browsers and non-browser HTTP libraries can handle referrers and redirects differently.

## 34. Safe Failure Handling: Fail Closed Without Breaking UX

When receiving an invalid `next`, an application has a few options:

1. **Reject** the request with a documented error code when the API requires a valid target.
2. **Fall back** to a **constant route** like `/home` if UX specifies returning home on invalid targets.
3. Show an external-navigation confirmation page **only when external navigation is an intended feature**, using a parsed URL and clear policy.

Avoid:

- Trying to "fix" bad URLs with string replacements and redirecting to an unverified result.
- Accepting arbitrary targets with only a warning easily clicked through.
- Printing raw `next` into HTML error pages unescaped, creating **reflected XSS** on the error path.
- Relying on CSP to fix `Location` bugs.
- Sending users off-site simply because a value failed contract parsing.
- Logging raw token-bearing URLs to "debug."

An error response can return a generic `INVALID_CONTINUATION` code and server-controlled request ID. Parsing details belong in access-controlled logs without exposing credentials or sensitive queries.

## 35. Minimal URL Classification Test Suite

Before running tests, state the contract. Example for `safeInternalPath` from section 17:

| Candidate | Expectation |
|---|---|
| `/home` | Allow: `/home` |
| `/orders` | Allow: `/orders` |
| `/account/profile` | Allow: `/account/profile` |
| `/admin` | Reject: path not in allowlist |
| `//outside.example.test` | Reject: network-path |
| `https://outside.example.test` | Reject: external absolute origin |
| `https://app.example.test/home` | Reject: contract accepts root-relative paths only |
| `/orders?sort=recent` | Reject: helper disallows queries |
| `/orders#details` | Reject: helper disallows fragments |
| `/orders/../admin` | Reject: dot segment/out-of-allowlist path |
| `/orders/..` | Reject: normalized differs from input |
| `/orders%2F..` | Reject: path does not match literal allowlist |
| `/orders` with CR/LF | Reject: control character |
| `/orders` with backslash | Reject: disallowed input |
| `""`, `null`, object | Reject: invalid input |
| Oversized string | Reject: quota |
| `%2F%2Foutside.example.test` | Reject: does not start with a real root slash |

This table **intentionally uses a three-path allowlist**, so it cannot be copied verbatim to apps needing dynamic paths. When functionality expands, update policy and tests together.

## 36. Node.js Unit Tests: Internal Redirect Paths

Example using Node's test runner, assuming `safeInternalPath` is exported from `redirect-policy.js`:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");
const { safeInternalPath } = require("./redirect-policy");

test("accepts only designated internal paths", () => {
  assert.equal(safeInternalPath("/home"), "/home");
  assert.equal(safeInternalPath("/orders"), "/orders");
  assert.equal(
    safeInternalPath("/account/profile"),
    "/account/profile"
  );
});

test("rejects external and ambiguous URL forms", () => {
  const badCases = [
    "//outside.example.test",
    "///outside.example.test",
    "https://outside.example.test",
    "https://app.example.test/home",
    "\\\\outside.example.test\\path",
    "/orders/../admin",
    "/orders?next=https://outside.example.test",
    "/orders#details",
    "/orders%2F..",
    "%2F%2Foutside.example.test",
    "/orders\r\nX-Test: bad",
    "",
    null,
    { toString: () => "/home" }
  ];

  for (const value of badCases) {
    assert.equal(safeInternalPath(value), null);
  }
});
```

Key points:

- Tests never need to contact external domains.
- Tests verify **policy output** rather than just catching a framework exception.
- When testing with another URL parser, test against the **real runtime**; do not assume browsers and Node always agree across versions.
- When changing the route list, add updated tests for new routes without dropping origin/structure checks.

These unit tests do not prove the Express controller **actually calls the helper**, so integration tests are also required.

## 37. Express Integration Tests: `Location` Always Follows Policy

Conceptual example with a test client like Supertest; the test app has middleware attaching a mock `req.user` and route `/login/finish` from section 13:

```javascript
const request = require("supertest");
const assert = require("node:assert/strict");

async function expectLocation(choice, expected) {
  const response = await request(app)
    .post("/login/finish")
    .type("form")
    .send({ continueTo: choice })
    .redirects(0);

  assert.equal(response.status, 303);
  assert.equal(response.headers.location, expected);
}

await expectLocation("home", "/home");
await expectLocation("orders", "/orders");
```

For out-of-policy input:

```javascript
const bad = await request(app)
  .post("/login/finish")
  .type("form")
  .send({ continueTo: "https://outside.example.test" })
  .redirects(0);

assert.equal(bad.status, 400);
assert.equal(bad.headers.location, undefined);
```

**This is an illustrative snippet, not a complete test file:** `app` must be configured with auth fixtures first, and `await` calls belong inside async tests/functions per the module mode.

Integration tests should assert the **exact `Location` header** rather than auto-following redirects to external websites; verify cache headers, cookie behavior, auth, and post-POST methods in appropriate tests as well.

## 38. Flask/Python Unit Tests for Redirect Policy

With a route-ID helper, isolate the policy into a simple function:

```python
ALLOWED_TARGETS = {
    "home": "/home",
    "orders": "/orders",
    "profile": "/account/profile",
}

def target_for(choice):
    if type(choice) is not str:
        raise ValueError("Invalid continuation")
    try:
        return ALLOWED_TARGETS[choice]
    except KeyError:
        raise ValueError("Unsupported continuation") from None
```

And test it:

```python
import pytest

@pytest.mark.parametrize("choice,target", [
    ("home", "/home"),
    ("orders", "/orders"),
    ("profile", "/account/profile"),
])
def test_allowed_targets(choice, target):
    assert target_for(choice) == target

@pytest.mark.parametrize("choice", [
    "https://outside.example.test",
    "//outside.example.test",
    "../admin",
    "",
    None,
    [],
    {"url": "/home"},
])
def test_unapproved_targets_are_rejected(choice):
    with pytest.raises(ValueError):
        target_for(choice)
```

Then use Flask `test_client` integration tests to confirm responses emit the right `Location` path and no other branch consumes raw `next`. Never test only the helper and assume entire login/OAuth/callback flows are safe.

## 39. Browser Tests: Verifying Final URLs and Navigation Behavior

For client-side navigation, browser tests catch paths calling `location.assign` directly.

Playwright TypeScript example on an **authorized local/staging origin**:

```typescript
import { test, expect } from "@playwright/test";

test("continue route stays on the app", async ({ page }) => {
  await page.goto("http://127.0.0.1:3000/continue?to=orders");

  // Assumes /continue uses route IDs and /orders exists.
  await expect(page).toHaveURL(
    "http://127.0.0.1:3000/orders"
  );
});

test("unknown continuation does not leave origin", async ({ page }) => {
  // This route must reject or fall back per application contract.
  await page.goto(
    "http://127.0.0.1:3000/continue?to=" +
    encodeURIComponent("https://outside.example.test")
  );

  const finalUrl = new URL(page.url());
  expect(finalUrl.origin).toBe("http://127.0.0.1:3000");
});
```

In real tests, **block out-of-allowlist network destinations** via harness routing/network policies so failing tests do not issue live Internet requests. Browser tests must inspect the **final destination** and noteworthy hops, not merely the initial response status.

If an out-of-contract route renders a 400 error page on the same origin, that can be a PASS. Yet verify **no external request fired before showing the error**, especially with client-side redirects and third-party scripts.

## 40. Bounded Property-Based/Fuzz Testing

Manual tests struggle to cover every URL encoding variant. Property-based testing can generate:

- `/`, `//`, `\` prefixes and slash/backslash combinations.
- Mixed-case schemes/hosts, ports, and userinfo.
- Percent-encoded delimiters.
- Unicode hostnames/paths and combining characters.
- Whitespace/control characters.
- Queries/fragments embedding other URLs.
- Empty strings, null, wrong types, and boundary lengths.
- Paths with `.`/`..` or repeated slashes.

Key property for an internal redirect policy:

```text
For every accepted input:
    output is one of the server-approved destinations
    output has no attacker-selected scheme/host/port
    output does not contain arbitrary query/fragment
    server authorization still applies at destination
```

For an absolute URL allowlist:

```text
For every accepted URL:
    parsed protocol is HTTPS
    parsed origin belongs to exact allowlist
    no userinfo is present
    path/query satisfy destination-specific schema
```

**Never fuzz a live production redirect endpoint by auto-following thousands of arbitrary URLs.** Test policies via pure functions; run integration tests against local servers and browsers with network allowlists.

Whenever parser discrepancies emerge among browsers, frontend, and backend, save the **minimal input + OS/runtime/browser versions** as a regression fixture.

## 41. Testing Redirect Chains and First-Hop Trust

An important integration scenario:

```text
/continue?to=docs
       |
       v
https://docs.example.test/start
       |
       v
HTTP 302 Location: another origin
```

If the product requires the final destination to stay on the docs origin, an open redirect on docs can make a **first-hop allowlist** policy insufficient. Depending on use case:

- Disallow users from supplying arbitrary paths on the docs origin.
- Use constant URLs and verify downstream logic.
- If a server HTTP client follows redirects, verify every hop against an explicit policy.
- If external browser redirects are allowed, display the target hostname and consider site-exit confirmation per UX and privileges.
- Test redirect loops, max redirects, method preservation, and cookie/credential forwarding.
- Never trust a partner return URL as proof a transaction succeeded.

**An allowlisted external origin remains a separate system with different ownership/capabilities.** Define linking contracts and bound what data is sent there.

### 41.1. Second-Order Open Redirect via Stored Data

A redirect target may originate from an old request and be consumed **hours or days later**:

```text
User saves "returnUrl" in profile / database
                 |
                 v
API saves via prepared statement (no SQL injection)
                 |
                 v
Email worker / notification reads value back
                 |
                 v
System builds "Continue" button or HTTP Location
                 |
                 v
Browser navigates using stored URL
```

Storing a URL string in a DB, object store, or queue **does not make it trusted for a navigation sink**. Never assume parameterized SQL or a check at write time lasts forever: origin policies may change, users may edit configs, or workers may follow different code paths.

Defense: store **schema-validated route IDs/partner IDs** instead of raw URLs whenever possible; revalidate at **time of use**, construct `Location`/links from the current destination policy, check tenant/authorization, and context-encode all HTML output. Add integration tests for legacy records or migrated configs rather than testing only query parameters on fresh requests.

## 42. Error Responses and Logs Must Not Introduce New Bugs

Anti-pattern:

```javascript
// Wrong: raw next placed into HTML, creating an XSS risk.
res.status(400).send(
  "<p>Cannot redirect to " + req.query.next + "</p>"
);
```

Even when the redirect policy blocked the external target, the **error response** can become reflected XSS if raw input enters the HTML parser.

Solution:

- Return generic JSON error codes or HTML templates with contextual output encoding.
- Omit raw redirect URLs from error messages unless truly necessary.
- Log structured events with `requestId`, route policy ID, classification, and timestamp.
- Redact query parameters holding `token`, `code`, `state`, or private data per policy.
- Cap input length and stop CR/LF from forging log lines.
- If dashboards render logs, use `textContent`/context-appropriate HTML encoding.

The exact same input can be a **URL navigation hazard** in `Location` and an **HTML injection hazard** on an error page. Each sink needs its own defense.

## 43. Common Misconceptions

### "Starting with `/` guarantees an internal relative path"

False. `//outside.example.test` can be a network-path reference. Parse against a base and check origin, or use route IDs.

### "Just checking it contains our company domain"

False. A trusted host can appear inside userinfo, path, or lookalike hostnames. Compare parsed `origin`/`hostname` per policy.

### "Just checking `endsWith` on the domain is enough"

Not always. Raw URLs differ from parsed hostnames; subdomain policies, dots, IDN, userinfo, and separators must all be considered. Exact origin allowlists are clearest when destinations are few.

### "HTTPS makes external redirects safe"

HTTPS protects transport to the **connected origin**; it does not prove that origin belongs to policy or is trustworthy for business logic.

### "Open redirect is XSS"

No. Open redirects change navigation targets; XSS makes browsers interpret data as script/markup. They can chain together yet have different root causes and fixes.

### "CSS `url()` is an open redirect"

No. CSS `url()` normally fetches resources rather than performing top-level navigation. Out-of-policy resource URLs still create distinct network, privacy, or UI risks.

### "Checking the first target is enough"

Not for HTTP clients that auto-follow redirects or chained flows. When the final destination is constrained, check every hop involved.

### "CSP can patch open redirects"

CSP governs certain resource loads/executions and limited navigation behaviors depending on browser/directive, yet **does not replace server-side destination allowlists**. Directives like `form-action` and `base-uri` have their own scopes.

### "Post-login redirect implies user authorization"

False. Target pages/resources still must enforce authorization when handling requests.

### "Valid redirect URI means state/PKCE aren't needed"

False. OAuth/OIDC requires multiple independent controls; redirect URIs, `state`, PKCE, and server-side session handling solve different problems.

### "Just `encodeURIComponent` the whole URL"

False. `encodeURIComponent` encodes a **single URL component**; it does not verify schemes/hosts or replace a URL parser.

### "Checking IP/hostname once stops SSRF through redirects"

No. If a server fetcher follows redirects, later hops can change target; enforce policy per network request and against resolved destinations.

## 44. Case Study: Continuing to Orders Page After Login

### 44.1. Context

A commerce platform lets users visit `/orders`. If unauthenticated, the system sends them to `/login` and wants to return them to `/orders` after authentication.

The legacy design passed the whole URL:

```text
GET /login?next=<raw destination>
        |
        v
Hidden form field holds next
        |
        v
POST /login
        |
        v
res.redirect(next)
```

### 44.2. Root Causes

- Input `next` is not constrained by an allowlist.
- Server reflects it into `Location`.
- The URL can carry external schemes/hosts or network-paths.
- Error messages may print raw `next` into HTML.
- Some OAuth/SSO flows also reuse `next` without binding it to transaction state.
- Users may trust the initial domain even when the final target was swapped.

### 44.3. Improved Design

```text
GET /orders
    |
    v
Middleware stores continuation = "orders" in session
    |
    v
GET /login
    |
    v
POST /login (authentication + CSRF protections)
    |
    v
Resolve continuation via server route table
    |
    v
303 Location: /orders
    |
    v
GET /orders (authorization checked here)
```

If users explicitly pick a navigation target, the client sends only an enum `home/orders/profile`, never a raw URL.

### 44.4. Regression Tests

| Case | Expectation |
|---|---|
| `continueTo` = `orders` | Redirects to `/orders` |
| `continueTo` = `home` | Redirects to `/home` |
| `continueTo` = external absolute URL | Reject or fall back to constant |
| `continueTo` = `//outside.example.test` | Does not leave origin |
| `continueTo` = path not in allowlist | Rejected |
| `continueTo` = wrong type/missing | Per contract; no raw redirect |
| Form with duplicate `continueTo` | No parser ambiguity |
| User lacks permission for orders | `/orders` endpoint returns authz error |
| Login POST with sensitive body | Never uses 307/308 to external URL |
| Error page receives raw `next` | Produces no HTML injection |
| OAuth callback receives raw `next` | Ignored; uses stored state and route ID |
| Staging browser test | No out-of-policy external network requests |

### 44.5. Expected Outcome

After login, users land on the intended in-app page; destination URLs are never defined by raw requests; authentication and authorization stay at their proper layers; no secrets appear in redirects; all error paths use proper encoding.

**Lesson:** a "continue where you left off" feature should be modeled as **business state**, not as giving callers arbitrary control over URLs.

## 45. Codebase Review Process

When reviewing a system with URL navigation:

1. **Inventory sources:** query/path/body `next`, `returnUrl`, `continue`, `redirect`, `url`, databases, queues, OAuth state, and headers.
2. **Inventory server sinks:** `res.redirect`, `Location`, Spring redirect views, Flask/Django redirect APIs, gateway rules.
3. **Inventory client sinks:** `location.href`, `assign`/`replace`, `window.open`, anchor/form URLs, meta refresh, router navigation.
4. **Classify purpose:** internal path, partner link, OAuth callback, general redirect, or resource URL.
5. **Narrow input contracts:** route IDs, typed parameters, exact configured external targets.
6. **Parse/canonicalize:** check origin, scheme, userinfo, port, path, query, and fragment if URLs are still accepted.
7. **Check proxy/host headers:** trusted base URL, route builders, and forwarded header policies.
8. **Handle redirect chains:** first hop vs. final target; browsers and HTTP clients behave differently.
9. **Control data:** never forward tokens/secrets/sensitive queries to external origins.
10. **Check auth:** is the user authorized to perform the action and access the target resource?
11. **Test error routes:** rejected inputs must not echo raw into HTML/CSS/JS or logs.
12. **Test CSS/HTML URL sinks:** `url()`, `href`, `src`, `action`; never apply one policy across all sinks.
13. **Add regression fixtures:** network-paths, userinfo, Unicode, percent encoding, backslashes, dot segments, and control chars.
14. **Monitor:** counts of blocked out-of-policy redirects and suspicious flows without logging secrets.

Searching only for the string `"redirect"` is insufficient: helpers, routers, or proxies may trigger navigation without that function name. Conversely, redirecting to a constant is legitimate behavior and not an open redirect.

## 46. Testing and Deployment Checklist

- [ ] Identified all server and client navigation sinks.
- [ ] Distinguished open redirects, URL injection, CSS resource loading, XSS, and SSRF.
- [ ] Where destinations are finite, used route IDs/enums and server-owned constant URLs.
- [ ] Never reflect raw `next/returnUrl/redirect` into `Location` or `location.assign`.
- [ ] Never accept network-path `//host` merely because it starts with `/`.
- [ ] Never use raw substrings/regexes for hostname/origin checks.
- [ ] When accepting URLs, parse with proper library and verify protocol, origin, userinfo, port, path, query, fragment.
- [ ] Defined policies for `\`, dot segments, Unicode/IDN, percent encoding, control chars, and duplicate parameters.
- [ ] Redirect using the exact validated URL or a URL rebuilt from trusted components.
- [ ] Prevented client-controlled `Host`/forwarded headers from deciding public base origin.
- [ ] Absolute external URLs come strictly from trusted config/exact allowlists.
- [ ] External navigation checks workflow, partner, permissions, and forwarded data.
- [ ] OAuth/OIDC `redirect_uri` is registered/verified per protocol and client implementation.
- [ ] OAuth `state`/PKCE/session and app continuation routes are handled independently.
- [ ] Avoided placing secrets/auth codes/reset tokens into external URLs or query logs unnecessarily.
- [ ] Avoided unintentional 307/308 forwarding of sensitive POST bodies to external targets.
- [ ] Login/SSO/password reset/deep links never treat redirects as authorization.
- [ ] If HTTP fetchers auto-follow redirects, every hop is checked per SSRF/egress policy.
- [ ] CSS `url()` is not treated as top-level navigation; CSS resource URLs have dedicated origin policies.
- [ ] When CSS is generated from input, never concatenate raw `cssText`; use enums/typed style values.
- [ ] HTML `href/src/action` and CSS `url()` have per-sink policies, not merely HTML escaping.
- [ ] Error pages never print raw URLs into HTML; use contextual encoding and request IDs.
- [ ] Unit tests cover route policy; integration tests check exact `Location`; browser tests verify final URLs and external network requests.
- [ ] Regression tests include `//`, `@`, ports, schemes, backslashes, Unicode, encoded slashes, queries, fragments, CR/LF.
- [ ] Tested multi-step redirect chains, redirect loops, and cache/method semantics.
- [ ] Monitoring and safe log handling avoid storing secrets inside full URLs.
- [ ] Re-tested against real runtimes/browsers whenever upgrading proxies, routers, frameworks, or URL libraries.

## 47. Relationship to Other Injection Classes

Open redirects are typically a **URL/navigation control** issue rather than making an interpreter execute code, yet they can serve as a link in an injection chain.

| Class | Primary boundary | Defense techniques |
|---|---|---|
| **Open redirect** | User data → navigation target | Route IDs, exact origin/path policy, URL parsing |
| **HTML/XSS** | User data → browser HTML/JS parser | Output encoding, safe DOM APIs, HTML sanitizer when needed |
| **CSS injection** | User data → CSS grammar/resource URLs | Typed style APIs, theme/asset allowlists, resource CSP |
| **DOM XSS** | Client data → `innerHTML`/JS sink | `textContent`, DOM construction, Trusted Types |
| **SQL injection** | Data → SQL syntax | Prepared statements, structural allowlists |
| **NoSQL injection** | Data → filter/update operator tree | Schema/DSL allowlists |
| **OS command injection** | Data → shell syntax | No raw shell, fixed executable/argv |
| **Argument injection** | Data → CLI options/subcommands | Controlled option/operand grammar |
| **LDAP injection** | Data → LDAP filter/DN grammar | Filter binding/escaping, DN builders |
| **XPath/XQuery injection** | Data → XML query expression | Variable binding, query templates |
| **Template injection** | Data → template source | Fixed templates, context binding |
| **Prompt injection** | Untrusted content → agent/tool commands | Tool authorization, schemas, action checks |

For instance, an API using SQL parameterization to read a stored `returnUrl` **does not mean** the redirect is safe; the flaw lies at the **navigation sink**. Likewise, a URL from a tool/LLM may sound persuasive, yet the server must independently verify destinations before passing them to browsers or HTTP clients.

## 48. Summary

**Related open redirects** sit at the intersection of URL management, navigation, HTML, and CSS resource references. An uncontrolled `next` or `returnUrl` parameter can cause a trusted website to send users to unexpected origins even when the application has no SQL injection or direct XSS.

Prioritize solutions in order:

1. **Avoid accepting raw URLs when unnecessary:** use route IDs or configured destinations.
2. **If URLs must be accepted:** parse properly, check origin/scheme/path per policy, control canonicalization, and do not trust arbitrary queries/fragments.
3. **Keep permissions and secrets in separate layers:** authorization at target resources, proper OAuth redirect/state/PKCE, no token leakage.
4. **Evaluate every sink:** HTTP `Location`, JavaScript navigation, HTML links, and CSS `url()` have distinct semantics.
5. **Test final destinations and redirect chains** with unit, integration, and browser tests against real proxy/runtime behavior.

A syntactically valid URL is not necessarily a **permitted destination**. A link starting on a trusted domain may not end there. And a resource-loading CSS `url()` is not an open redirect. Durable defense means **binding destinations to product policy, checking data at the point of use, and preventing external sources from picking unauthorized navigation capabilities**.
