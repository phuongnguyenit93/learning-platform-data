# Location Header: Preventing CRLF Injection and Open Redirect in HTTP Redirects

## Learning Objectives

After this lesson, learners can:

1. Explain `Location` as an HTTP response header used in **3xx redirect** and **201 Created** responses, and distinguish these two semantics.
2. Identify two independent flaw classes when building `Location` from untrusted data: **CRLF/HTTP response splitting** and **open redirect**.
3. Understand why framework APIs rejecting newlines **do not automatically** prevent open redirects, and why syntactically parsed URLs **do not automatically** prevent header injection or broken authorization.
4. Design safe redirects using **route ID/enum → fixed path**, or a URL builder with a parser/allowlist enforcing scheme, origin, host, port, and path.
5. Analyze tricky cases: `//evil.example`, backslashes, `@` userinfo, domain suffixes, percent-encoding, double decoding, fragments, control characters, and `Host`/`X-Forwarded-Host` sources.
6. Choose proper semantics among `302`, `303`, `307`, and `308` when redirecting after forms/login/APIs, and identify unintended POST body forwarding risks.
7. Write defensive examples in Node.js/Express, Python/Flask, and Java/Spring, verifying authentication/authorization, OAuth callbacks, partner redirect URLs, and related response headers.
8. Build a test matrix for CRLF, open redirects, cache/proxy behavior, cross-tenant redirects, and redirect loops; know how to test **actual headers**, not just status codes.

## 1. What Is `Location` and When Do Browsers Use It?

`Location` is a **response header** whose value is a **URI reference**. It generally indicates the target an HTTP client should navigate to, or the address of a newly created resource.

Example of a valid redirect:

```http
HTTP/1.1 303 See Other
Location: /orders/ord_1001
Cache-Control: no-store

```

A redirect-supporting client may receive `303` and then issue a new request to `/orders/ord_1001`. When accessing websites, exact behavior also depends on browser, fetch settings, initial method, cookie policies, and proxies.

Example of successful resource creation:

```http
HTTP/1.1 201 Created
Location: /api/orders/ord_1001
Content-Type: application/json

{"id":"ord_1001"}
```

`201 Created` uses `Location` to **identify the newly created resource**; it **does not mean the browser automatically redirects like a 3xx**. Therefore, do not lump every case containing `Location` into a "page redirect" flow.

| Status | Common Meaning | Note |
| --- | --- | --- |
| `201 Created` | Address of created resource | Not a redirect status |
| `301 Moved Permanently` | Permanent address change | Can be cached; method conversion needs care |
| `302 Found` | Temporary redirect | Some clients historically convert POST to GET |
| `303 See Other` | Target to retrieve via GET/HEAD | Suitable for POST → redirect → GET pattern |
| `307 Temporary Redirect` | Temporary redirect preserving method/body | Watch out for forwarding sensitive bodies |
| `308 Permanent Redirect` | Permanent redirect preserving method/body | Do not use arbitrarily for dynamic targets |
| `300 Multiple Choices` | Multiple options | `Location` may indicate preferred choice |
| `304 Not Modified` | Cache condition, returns no new content | Not treated as a normal redirect |

Under HTTP semantics, a `Location` value can be an **absolute URI** or a **relative reference**, resolved by the client against the current request URI. Generating absolute URLs like `https://example.test/...` is not always necessary.

**In this lesson**, we focus on where applications **construct the `Location` response header** using inputs from requests, sessions, databases, emails, OAuth, or proxies, and the resulting security boundaries.

## 2. Two Different Vulnerabilities Can Coexist in `Location`

Consider hypothetical code:

```javascript
// UNSAFE: next is taken verbatim from the URL.
const next = req.query.next;
res.redirect(302, next);
```

Two classes of risk must be evaluated separately:

**A. Open redirect:** If `next` is a URL outside the application domain, the browser may be sent to another site. This can be used in phishing chains, abusing a trusted domain as a bounce point, or leaking data along redirect flows.

**B. CRLF/response splitting:** If a server or middleware builds raw HTTP headers using strings and lets newline characters slip into the value, input can be interpreted as a **new header boundary**, rather than just a URL. Results and exploitability depend on the actual HTTP stack.

The two flaws differ in **which language/parser interprets them**:

| Issue | Parser Receiving Input | What Does Data Turn Into? |
| --- | --- | --- |
| **CRLF injection** | HTTP header parser/serializer | Header line boundary, new header, or response structure |
| **Open redirect** | URL parser + client redirect-following logic | Destination URL outside trusted scope |
| **Host header injection** | Application's absolute URL builder | Authority/host of `Location` pulled from untrusted request header |
| **Path/query injection** | Router/URL decoder at redirect destination | Path structure or parameters on the subsequent request |
| **Authorization failure** | Service/router at destination | Access to resources of wrong principal/tenant |

A modern framework may **reject CR/LF** in headers yet still allow `res.redirect("https://external.example.test")` completely validly. Thus, **having no response splitting** does not mean **having no open redirect**.

## 3. CR and LF: Why Are Newlines Dangerous in HTTP Headers?

In HTTP/1.x, header lines are delimited by a pair of control characters:

- **CR** (*Carriage Return*): byte `0x0D`, represented in many languages as `\r`.
- **LF** (*Line Feed*): byte `0x0A`, represented as `\n`.
- **CRLF:** the `\r\n` pair, used to terminate a header line in HTTP/1.x syntax.

A response illustrated structurally:

```text
HTTP/1.1 302 Found\r\n
Location: /dashboard\r\n
Cache-Control: no-store\r\n
\r\n
```

Here, `\r\n` sequences are written **in display escape notation** to distinguish them from line breaks in this document. In raw wire representation, they are the corresponding control bytes.

If an application manually concatenates unchecked input into a header line:

```python
# UNSAFE: illustrative raw HTTP assembly example.
raw_response = (
    "HTTP/1.1 302 Found\r\n"
    "Location: " + untrusted_next + "\r\n"
    "Cache-Control: no-store\r\n\r\n"
)
```

then `untrusted_next` is no longer guaranteed to be **a single header value**. If control characters are interpreted as line delimiters, an unintended extra header can appear in the response.

Example solely to understand **boundary structure**, never to run against real systems:

```text
Location: /dashboard\r\nX-Example: injected
```

On an insecure processing stack, the part after `\r\n` can be interpreted as a **second header**. On modern frameworks/HTTP servers, header-writing APIs usually **reject** values containing CR/LF or encode/normalize per their own rules.

**Never assume** every server is vulnerable just because source code accepts a string from the user. Verify **behavior at the specific API/HTTP version/proxy**, while still designing data so it cannot become header syntax.

## 4. Do HTTP/2 and HTTP/3 Make CRLF Injection Disappear?

HTTP/2 and HTTP/3 do not transmit header fields as CRLF-delimited lines like HTTP/1.1 on the wire. However:

- Applications and frameworks still expose name/value header APIs.
- Reverse proxies may translate between HTTP/2/3 and HTTP/1.1.
- Systems may have gateways, legacy adapters, HTTP client libraries, or custom serializers.
- A header value containing a control character is still not a valid URL to accept arbitrarily.
- **Open redirect** occurs at URL semantics, independent of whether headers are encoded via HTTP/1.1 or HTTP/2.

Pragmatic conclusion: **never write raw HTTP responses**, use updated framework header APIs, **reject control characters in data before building redirects**, and validate redirect targets against policy.

## 5. How Does Data Flow to `Location`?

```mermaid
flowchart TD
    A["Request: next / returnTo / callback / target"] --> B["Parse type + length limit"]
    H["Session / DB / Host / Forwarded headers"] --> B
    B --> C["Authentication + resource authorization"]
    C --> D{"What kind of redirect is needed?"}
    D -- "Internal route" --> E["Route ID → fixed path"]
    D -- "External partner" --> F["Origin/URL allowlist + contract"]
    E --> G["Build safe URI reference"]
    F --> G
    G --> I["Framework response API"]
    I --> J["3xx Location header"]
    J --> K["Client resolves and follows Location"]
    K --> L["Destination enforces its own authorization"]
```

Common **untrusted sources**:

1. `next`, `returnTo`, `redirect`, or `continue` in the query string.
2. Parameters in the POST body of a login or authentication page.
3. Client-sent `Referer`; should not be treated as trustworthy navigation proof.
4. `Host`, `Forwarded`, `X-Forwarded-Host`, `X-Forwarded-Proto`.
5. URLs returned by partners or webhooks.
6. Redirect targets stored in a database editable by users/tenants.
7. URLs generated from job outputs, imports, CSV, XML, or AI/automation content.
8. Redirects embedded in emails, notifications, or QR codes.
9. OAuth/OIDC parameters like `redirect_uri`, `state`, and `post_logout_redirect_uri` when the app acts as an authorization server/client.

Even when data is stored in a database or session, trace back **who had write access and how authorization was checked**. Attacker-controlled data does not become a "trusted URL" merely because it was persisted.

## 6. Preferred Defense: Route IDs Instead of Arbitrary URLs

If a feature only transitions among a few screens within the app, **there is no need to accept a URL from the client**.

Instead of:

```http
GET /login?next=https://unknown.example.test
```

accept a **bounded navigation intent**:

```json
{
  "afterLogin": "dashboard"
}
```

Server maps ID → constant path:

| Value from Client | Server-Chosen Destination |
| --- | --- |
| `dashboard` | `/dashboard` |
| `myOrders` | `/account/orders` |
| `profile` | `/account/profile` |

A code-controlled route set eliminates the client's ability to supply `//external`, arbitrary URLs, or CR/LF characters into the source authority/path.

### Node.js/Express: Fixed Route Selection

```javascript
const AFTER_LOGIN = Object.freeze({
  dashboard: "/dashboard",
  myOrders: "/account/orders",
  profile: "/account/profile",
});

app.post("/login", async (req, res) => {
  const principal = await authenticateUser(req.body);
  if (!principal) return res.sendStatus(401);

  const routeKey = req.body.afterLogin;

  // Check own property; avoid inherited keys like constructor/__proto__.
  if (typeof routeKey !== "string" ||
      !Object.hasOwn(AFTER_LOGIN, routeKey)) {
    return res.status(400).send("Invalid destination");
  }

  // Session is established via a reviewed mechanism.
  await establishSession(req, res, principal);

  res.set("Cache-Control", "no-store");
  return res.redirect(303, AFTER_LOGIN[routeKey]);
});
```

In this example:

- `routeKey` is **never** placed directly into `Location`.
- `Object.hasOwn` ensures the key truly exists in the mapping.
- Every `Location` value is a server constant.
- `303` suits POST form → GET next page.
- Authentication and session management are separate security layers, not "proven" simply by redirecting.

A target route like `/account/orders` must still verify **the user has permission to view orders**, rather than assuming arrival from `/login` suffices.

## 7. Parameterized Paths: Build Structure Then Encode Components

You may need to redirect to a specific resource, such as `/orders/:orderId` after creating an order. Do not accept a full `nextPath` and concatenate strings.

Design:

1. Accept only `orderId` per an identifier contract.
2. Verify the principal has access to that resource.
3. Use a route builder or encode **each path segment**, never blindly encoding the entire URL.
4. Target is an **internal path with a fixed prefix**, never letting clients supply scheme/host.

Node.js example:

```javascript
function orderDetailsLocation(orderId) {
  if (typeof orderId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(orderId)) {
    throw new TypeError("Invalid orderId");
  }
  return "/orders/" + encodeURIComponent(orderId);
}

app.post("/orders", async (req, res) => {
  const principal = requirePrincipal(req);
  const order = await createAuthorizedOrder(principal, req.body);

  res.set("Cache-Control", "no-store");
  return res.redirect(303, orderDetailsLocation(order.id));
});
```

`encodeURIComponent` helps serialize a **path segment** when the input type might contain URL-significant characters. In this example the ID alphabet is already restricted, yet building the route remains transparent. If `/` can appear in an ID, determine whether the backend/router decodes encoded slashes; some proxies/routers re-decode and alter path segments. For internal IDs, **using a separator-free alphabet** is simpler.

**Never use URL encoding to make an off-domain URL safe.** Encoding characters does not prove source, ownership, or permitted scheme/host.

## 8. Open Redirect: Syntactically Valid URL, Out-of-Scope Target

Open redirect typically occurs when clients can specify the target the server places into `Location`:

```javascript
// UNSAFE if next comes from the request and is used directly.
app.get("/continue", (req, res) => {
  return res.redirect(302, req.query.next);
});
```

An off-origin URL can make a link start with a trusted application domain yet end at an external site. That can aid phishing, bypass redirect checks in other systems, or cause unexpected user navigation.

However, **external redirects are not always bugs**. Payment flows, OAuth/OIDC, enterprise login, and partner links sometimes require cross-origin redirects. The risk lies in **who can pick the target** and whether the target is within the **policy-approved set**.

Three models:

| Use Case | Permitted Target | Implementation Approach |
| --- | --- | --- |
| Internal navigation | Application-defined routes | Enum/route builder; prefer relative paths |
| Redirect to partner | Specific set of partner URLs | Registry/allowlist by exact origin, path, and flow |
| Fully user-entered URL | Intentional external navigation | Never use as trusted redirect; consider interstitial/confirmation, restrict so it cannot act as an open bounce |

In the third case, a notice page saying "You are leaving the app" helps users recognize the destination, yet **does not automatically make an unrestricted redirect safe in sensitive protocols**. If OAuth/SSO or trusted URL lists could be abused, fix it at **where URLs are authorized**, not merely by adding an interstitial.

## 9. Relative, Absolute, and Network-Path Reference URLs

A `Location` value can be:

```text
/dashboard
/orders/ord_1001?tab=details
https://app.example.test/dashboard
//external.example.test/login
../account
?view=details
#section
```

Distinguish:

- **Absolute URL:** has scheme/authority, e.g., `https://app.example.test/dashboard`.
- **Root-relative path:** starts with a **single** `/`, e.g., `/dashboard`.
- **Network-path reference:** starts with `//`. Clients may reuse the current scheme and take a **new host** from this string.
- **Path-relative reference:** `../account`, depends on base URL and can walk away from the current route.
- **Query-only/fragment-only references:** resolved relative to the currently accessed URI.

A check like `value.startsWith("/")` is **insufficient** to guarantee an internal redirect, because `//external.example.test` also starts with `/`. Likewise, `value.includes("app.example.test")` does not prove a matching origin.

When there is no reason to accept relative paths from users, **route ID mapping** eliminates nearly all of these confusion classes.

## 10. URL Forms That Break String-Based Validation

| Illustrative Value | Issue to Examine | Defense Direction |
| --- | --- | --- |
| `//other.example.test/path` | Network-path reference switches host | Reject in internal-only flows |
| `https://app.example.test.attacker.test/` | Hostname has a **different suffix** | Compare exact hostname/origin |
| `https://app.example.test@other.example.test/` | Part before `@` is **userinfo**, real host follows | Parse URL; forbid username/password |
| `https://other.example.test/?next=app.example.test` | Trusted domain appears only in query | Never use substring checks |
| `\other.example.test\path` | Backslash may be treated as a separator by URL parsers/browsers in some URLs | Reject backslashes when unneeded |
| `%2f%2fother.example.test` | Decoding across layers can alter path interpretation | Clear single parse/decode contract; no double decode |
| `%0d%0a` in query/path | After URL decoding may become CR/LF | Check value after parsing and before header |
| `https:other.example.test` | Parsers may interpret differently from raw string expectations | Use URL parser and scheme/origin allowlist |
| `https://APP.EXAMPLE.TEST:443/` | Casing/default port may normalize | Use parsed origin and canonical form |
| Unicode/IDN domains | Punycode resolution, homographs/confusables | Trusted registry; verify origin after parsing |
| Fragment `#...` | Not sent in next HTTP request, yet can carry client state | Never embed secrets in URLs |
| URL with spaces/CTL | Some parsers auto-trim/strip chars unexpectedly | Reject control chars and out-of-schema input **before** parsing |

A syntactically valid URL can still fall **outside the allowlist**; a URL on a trusted origin can still lead to an **intermediary route that redirects onward** to another origin. Checking only the first hop is insufficient if policy must govern the **final destination** of a partner flow.

**Do not infer that every string containing `%0d%0a` causes header splitting.** It is only dangerous in flows where URL decoding, normalization, or raw header assembly turns it into CR/LF interpreted at the sink. Real tests must reproduce the exact processing chain.

## 11. If External URLs Must Be Supported: Parse Then Match Against an Allowlist

Example of a service permitted to redirect solely to one partner's HTTPS callbacks. The Node.js pattern below separates the steps:

```javascript
const APPROVED_CALLBACKS = new Set([
  "https://checkout.partner.example.test/complete",
  "https://checkout.partner.example.test/cancel",
]);

function approvedPartnerLocation(candidate) {
  if (typeof candidate !== "string" ||
      candidate.length < 1 || candidate.length > 2048) {
    throw new TypeError("URL has invalid type or length");
  }
  if (/[\x00-\x1F\x7F]/.test(candidate)) {
    throw new TypeError("URL contains control characters");
  }
  if (candidate.includes("\\")) {
    throw new TypeError("URL contains disallowed backslash");
  }

  let parsed;
  try {
    parsed = new URL(candidate);
  } catch {
    throw new TypeError("Invalid URL");
  }

  if (parsed.protocol !== "https:" ||
      parsed.username || parsed.password ||
      parsed.hash) {
    throw new TypeError("URL outside policy");
  }

  // If only query-less URLs are allowed, block queries.
  if (parsed.search !== "") {
    throw new TypeError("URL query outside policy");
  }

  const canonical = parsed.origin + parsed.pathname;
  if (!APPROVED_CALLBACKS.has(canonical)) {
    throw new TypeError("URL not in allowlist");
  }
  return canonical;
}
```

**Example contract:** accepts only two callback paths **without query/fragment**. Using `parsed.origin` covers scheme, host, and port normalized by the URL parser; using `canonical` avoids hostname suffix or userinfo tricks. All other paths are rejected.

If the business callback needs query params like `transactionId` or `state`, **never accept arbitrary raw URL queries**; start from a static URL and use `URLSearchParams` to add individually type- and permission-checked fields. Avoid placing sensitive tokens in queries unless necessary; consider logging, browser history, referrers, and redirect chains.

Design notes:

- The allowlist must be protected by privileged code/config; never let clients add partner origins.
- If policy permits an entire host with any path, check whether routes on that host contain open redirects or sensitive endpoints. An **exact target registry** is easier to control.
- Using HTTPS is insufficient if the endpoint is not trusted.
- URL parsers can normalize characters and dot segments; test raw/normalized inputs on the real runtime.
- Block CTL, backslashes, and ambiguous input before parsing, as some parsers may **trim** or strip special characters.

**This is a very narrow use-case example**, not a universal "safe URL validator" for email links, webhook fetches, image URLs, iframes, OAuth client registration, and all other features.

## 12. Dynamic Internal Redirects: Do Not Invent a Universal Safe-Path Regex

Some developers might try:

```javascript
// INCOMPLETE APPROACH if treated as a general validator.
if (next.startsWith("/") && !next.startsWith("//")) {
  res.redirect(next);
}
```

Many questions remain unanswered:

- Are there `\` characters or URL forms browsers treat as authority?
- Has the input already been URL-decoded once? Will downstream middleware **decode again**?
- Are there path traversals, dot segments, or encoded slashes altering router semantics?
- Are internal routes like `/logout`, `/admin`, or `/redirect?to=...` disallowed as destinations?
- Could query parameters trigger side effects on GET or initiate a second redirect?
- Could a redirect loop spin the browser/client?
- Is there authorization on the chosen resource path?

If the feature needs "return to previous page before login," store a **verified route key and resource ID** in the server-side session instead of storing an arbitrary raw URL. For URLs held across a login flow, enforce expiration, session-fixation protection, and re-check permissions upon use.

**Avoid creating a single `safeRedirect(url)` used everywhere** if it takes free-form URLs and tries to handle every normalization/browser quirk. Narrower APIs like `redirectToOrder(orderId)` or `redirectAfterLogin(routeKey)` are much easier to review.

## 13. Host and Reverse Proxies: Risk of Generating Absolute `Location` with Wrong Authority

A server-side pattern:

```python
# RISKY if request.host_url comes from an unverified Host header.
absolute = request.host_url + "reset-password?token=" + token
return redirect(absolute)
```

HTTP `Host` can be client-supplied. Behind a reverse proxy, the app may receive `Forwarded`, `X-Forwarded-Host`, and `X-Forwarded-Proto`. If proxy trust configuration is wrong, attackers can influence the **scheme or host** in generated absolute URLs.

Potential consequences:

- `Location` redirects to an unintended authority.
- Email verification or password-reset links are emitted with an attacker-chosen host.
- Cache poisoning or origin confusion in certain architectures.
- Incorrect cookie domain/secure handling or wrong canonical URL generation.
- Secret tokens transmitted via links/redirects to unapproved locations.

Defenses:

1. Maintain a **canonical public origin** configured by deployment, e.g., `https://app.example.test`.
2. When an absolute URL is unnecessary, use an application-defined **relative path**.
3. Configure the reverse proxy to **strip/overwrite** untrusted client-supplied forwarded headers and pass metadata only from authorized hops.
4. Configure the framework to trust proxy headers only from **trusted proxy IPs/hops**, not all incoming requests.
5. Validate HTTP `Host` against valid/trusted hosts per framework before generating absolute URLs.
6. Never build security-sensitive absolute URLs (email verification/reset, OAuth callbacks) from an unverified `Host` header.
7. Test both direct access and access via proxy/CDN/gateway, over HTTP/1.1 and HTTP/2 if supported.

**Host header injection and CRLF injection can both affect `Location`**, yet they are not the same flaw. Both require dedicated policies.

## 14. Express: Where `res.redirect` Is Safe and Where It Falls Short

Express provides `res.redirect([status,] path)` to send redirect responses. Compared to building raw HTTP bytes, the framework API greatly reduces header-serialization risks. However:

```javascript
// UNSAFE regarding destination, even when using the framework:
app.get("/go", (req, res) => {
  res.redirect(req.query.to);
});
```

`res.redirect` does not mean "automatically check if this URL belongs to an allowed domain." If `to` points outside, the browser can follow `Location`.

Better pattern:

```javascript
const NAV = Object.freeze({
  home: "/",
  settings: "/account/settings",
  orders: "/account/orders",
});

app.get("/go", (req, res) => {
  const key = req.query.to;
  if (typeof key !== "string" || !Object.hasOwn(NAV, key)) {
    return res.status(400).send("Invalid destination");
  }

  res.set("Cache-Control", "no-store");
  return res.redirect(303, NAV[key]);
});
```

If the route requires authentication, run middleware/session authorization before redirecting; **the final destination must also check permissions** when accessed.

Regarding CRLF, server frameworks/Node HTTP typically reject invalid characters in header values, though exact policies and errors depend on version. Do not rely on an `"Invalid character in header content"` error message as your **primary URL validation**. Avoid catching the error and falling back to raw header concatenation or modifying libraries to "let input through."

## 15. Flask: `url_for` Instead of Raw `next` URLs

In Flask, a common anti-pattern:

```python
from flask import redirect, request

@app.post("/login")
def login():
    principal = authenticate(request.form)
    if not principal:
        abort(401)

    # UNSAFE: next can be an absolute external URL.
    return redirect(request.args.get("next", "/dashboard"))
```

A version allowing only route keys:

```python
from flask import abort, redirect, request, url_for

AFTER_LOGIN = {
    "dashboard": "dashboard",
    "orders": "account_orders",
    "profile": "account_profile",
}

@app.post("/login")
def login():
    principal = authenticate(request.form)
    if not principal:
        abort(401)

    choice = request.form.get("afterLogin")
    if choice not in AFTER_LOGIN:
        abort(400)

    establish_session(principal)

    # url_for builds a path from a code-defined endpoint.
    destination = url_for(AFTER_LOGIN[choice])
    response = redirect(destination, code=303)
    response.headers["Cache-Control"] = "no-store"
    return response
```

**Important:** `url_for` with constant endpoints reduces the client's ability to control scheme/host/path structure. If using `url_for(..., _external=True)` to generate absolute URLs, ensure host/proxy/canonical origin are configured and verified; never let it produce URLs whose authority depends on an untrusted `Host`.

If the route references an order/document ID, validate format and authorization before building the URL, and check again when the destination endpoint is invoked.

## 16. Spring MVC: Do Not Return `"redirect:"` Plus Raw Input

Spring MVC supports returning redirect views:

```java
// UNSAFE if next is controlled by the request.
@GetMapping("/continue")
public String unsafe(@RequestParam String next) {
    return "redirect:" + next;
}
```

A valid redirect view does not automatically block off-host URLs. Choose routes via an enum/key:

```java
import java.net.URI;
import java.util.Map;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

@RestController
public class NavigationController {
    private static final Map<String, String> DESTINATIONS = Map.of(
        "dashboard", "/dashboard",
        "orders", "/account/orders",
        "profile", "/account/profile"
    );

    @PostMapping("/continue")
    public ResponseEntity<Void> next(@RequestParam String destination) {
        String path = DESTINATIONS.get(destination);
        if (path == null) {
            return ResponseEntity.badRequest().build();
        }

        return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .header(HttpHeaders.LOCATION, URI.create(path).toASCIIString())
            .header(HttpHeaders.CACHE_CONTROL, "no-store")
            .build();
    }
}
```

This method focuses strictly on **redirect destination selection**. For routes needing sessions or permissions, the controller must enforce authentication/authorization via Spring Security or an equivalent layer before returning the response; `Location` pointing to a valid path does not imply the user has permission for the resource at that path.

Some framework APIs may percent-encode or validate header values; **do not assume having a builder API suffices for open redirect prevention**. What matters most is that destinations come from a **server-controlled list**.

## 17. URL Header Validation: Reject Control Characters at the Right Boundary

Beyond choosing valid destinations, URL-accepting layers should validate values:

- Enforce **string type** per contract; reject unexpected objects/arrays/multiple values.
- Enforce reasonable **byte/character length** limits for redirect targets.
- Reject **CR, LF, NUL, and control characters** unnecessary for URI references.
- Do not silently trim ambiguous input and unintentionally change meaning; have an explicit whitespace policy.
- Parse URLs using a standard runtime API, not just a regex starting with `http`.
- Match scheme/host/origin/path against a server-managed allowlist.
- Reserialize the URL from validated components.
- Emit the result via the **framework response API**, never manually creating raw header lines.

JS example illustrating only a pre-parse guard layer:

```javascript
function assertRedirectInputShape(value) {
  if (typeof value !== "string" ||
      value.length === 0 || value.length > 2048) {
    throw new TypeError("Redirect target has invalid type/length");
  }
  if (/[\x00-\x1F\x7F]/.test(value)) {
    throw new TypeError("Control characters are not allowed");
  }
  if (value !== value.trim()) {
    throw new TypeError("Leading/trailing whitespace is not allowed");
  }
  return value;
}
```

**This guard does not determine which URLs are trusted destinations.** A string like `https://outside.example.test` passes character checks yet remains an out-of-policy external redirect. You must combine **guard + parser + allowlist or route registry**.

For Unicode and IDN, URL parsers can normalize hosts; never compare raw host strings to domain names with substring checks. Often the simpler choice is **not accepting raw URLs at all**.

## 18. Percent-Encoding, Decoding, and Double Interpretation

HTTP queries can contain encoded values. Many frameworks **URL-decode** query parameters before application code reads `req.query` or `request.args`. If code decodes again manually, a string can change meaning after already being checked.

Conceptual example:

```text
Raw query value:     %252f
After one decode:    %2f
After second decode: /
```

If a system has proxies, gateways, frameworks, and applications all decoding, define **the canonical input at each layer**. Risks include:

- Encoded slashes becoming path separators when passing through another router.
- Percent-encoded CR/LF becoming control characters at a later step.
- Dot segments and path normalization altering routes.
- Query-vs-fragment separation shifting during manual string concatenation.
- A first redirect leading to a **second redirect route** carrying reinterpreted parameters.

**Rule:** parse per contract the exact number of times required; avoid "decoding until no `%` remains." Validation must apply to the **representation actually used at the sink**. Use builders to encode **each component** of the output URL, rather than accepting a client-encoded string claiming to be "safe."

If the input is a route ID/enum instead of a raw URL, the double-decoding surface is much smaller.

## 19. Query Strings, Fragments, and Secrets in Redirects

A redirect may carry a query:

```text
/account/orders?tab=recent
```

This query is part of the target URL. If the application wants to adjust `tab`, use an allowlist:

```javascript
function ordersLocation(tab) {
  const allowed = new Set(["recent", "all"]);
  if (!allowed.has(tab)) {
    throw new TypeError("Invalid tab");
  }
  const url = new URL("/account/orders", "https://app.example.test");
  url.searchParams.set("tab", tab);
  return url.pathname + url.search;
}
```

**Do not** accept an entire `?next=https://...` string and append it to a redirect target without understanding how the target route behaves.

Avoid placing into redirect URLs:

- Session tokens, passwords, credentials, or refresh tokens.
- Server secrets, API keys, or broad-scope signed URLs.
- Personal data unnecessary for navigation.
- Unbound state parameters lacking user/session binding.

URLs can appear in browser history, logs, analytics, referrers, and redirect chains. Fragments are normally not sent in HTTP requests to servers, yet are processed by browsers/JavaScript at the destination; never treat them as automatically safe secret storage.

For callbacks needing state, use **random/session-bound state tokens with expiration and integrity checks** per the relevant protocol, rather than stuffing sensitive data directly into URL queries.

## 20. Login `returnTo`: Notes on Sessions, OAuth, and Authorization

A common login flow:

```text
User opens /orders/ord_1001
  -> unauthenticated
  -> /login
  -> authenticates successfully
  -> redirects back to order page
```

Hazards:

1. `returnTo` is a client-chosen raw absolute URL → open redirect.
2. `returnTo` is stored in the session, yet its original source was uncontrolled → **second-order open redirect**.
3. User logs in successfully and is redirected to a spoofed page, creating confusion over where credentials go.
4. After redirect, the order page fails to check ownership and the user can access someone else's order → **BOLA/IDOR**.
5. If the response is `307` to a POST request containing credentials, **method/body preservation** to an unintended destination can occur in dangerous configurations.
6. Redirect loops between `/login` and `/protected` due to cookie/session bugs.

Better design:

- Initially, internal routes can be represented via **route key + resource ID** after syntax/scope checks.
- Server stores navigation intent in a **session protected against fixation/CSRF** suited to the flow.
- After login, verify fresh permissions and build the verified destination via a route builder.
- Use `303 See Other` for the post-login form pattern when the next request should be GET.
- If no valid target exists, redirect to a trusted default page.
- Destination endpoints always enforce authorization themselves; never use "redirected from login" as proof.

### OAuth/OIDC Has Its Own Rules

In OAuth/OIDC, `redirect_uri` is a **sensitive protocol parameter**, not replaceable by a generic open-redirect validator. Authorization servers must enforce **client registration and exact matching** rules per standard/profile; clients must verify `state`, PKCE/nonce where applicable, and use only reliably configured callback URIs.

`state`, `post_logout_redirect_uri`, and `returnTo` have different meanings. Never use a raw `next` parameter as a backdoor to redirect authorization responses, codes, or tokens to caller-chosen targets.

A redirect chain with an **open redirect on an allowlisted host** can still impact certain protocol flows. Thus, for OAuth callbacks, **hostname matching alone is insufficient**, and never rely on interstitials to protect tokens.

## 21. Redirect After POST: `302`, `303`, `307`, and `308`

This distinction is critical when `Location` is emitted after forms/APIs carrying sensitive data.

| Code | How Clients Typically Handle the Next Request | Guidance |
| --- | --- | --- |
| `302` | Browsers historically convert POST to GET | Avoid when deterministic method semantics are required |
| `303` | Follow-up GET/HEAD per HTTP semantics | Appropriate for POST/Redirect/GET |
| `307` | Preserves method and request body | Use only when destination is surely trusted and method preservation is intended |
| `308` | Like `307`, but permanent redirect | Be careful with caching and changing targets |

Example of checkout after processing a form successfully:

```http
HTTP/1.1 303 See Other
Location: /orders/ord_1001/confirmation
Cache-Control: no-store

```

This is the **Post/Redirect/Get** pattern: refreshing the confirmation page will not accidentally re-POST the initial action.

Conversely, if a POST endpoint receiving sensitive data returns `307 Location: https://external...`, compliant clients can forward the **same method/body** to the new target. Thus, redirect status codes are part of the **data threat model**, not just a UX choice.

**Do not assume `303` alone is always safe**: if `Location` still points to the wrong domain, users are still redirected. Status semantics and destination validation are **two independent layers**.

## 22. Cookies, Caching, and Other Response Headers During Redirects

An HTTP redirect may accompany several headers:

```http
HTTP/1.1 303 See Other
Location: /dashboard
Cache-Control: no-store
Referrer-Policy: strict-origin-when-cross-origin

```

Other headers have distinct impacts:

- **Cache-Control:** redirects can be cached depending on status/headers. Login, password reset, or state-bearing redirects generally need cautious cache policies such as `no-store`.
- **Set-Cookie:** session cookies are issued per appropriate `Secure`, `HttpOnly`, and `SameSite` policy; never use redirect URLs as a cookie-passing channel.
- **Referrer-Policy:** reduces referrer data sent to other origins; does not replace keeping secrets out of URLs.
- **HSTS:** enforces HTTPS for configured hosts; does not decide whether an external redirect is allowed.
- **CSP:** adds page-level defenses, not a universal destination allowlist governing all HTTP `Location` redirects.
- **CORS:** cross-origin JavaScript policy; not a mechanism blocking top-level navigation redirects.

CRLF response splitting on a genuinely flawed stack can affect header structure, yet do not assume it can always alter cookies/caches across every HTTP server. Frameworks and proxies typically block control characters; observe real responses to assess.

## 23. Proxy/CDN/Gateway and Redirect Chains

Not every `Location` is directly created by the backend. An application may traverse:

```text
Browser
  -> CDN
  -> WAF / reverse proxy
  -> gateway
  -> application
  -> upstream service
```

Each layer can:

- Generate HTTP → HTTPS redirects.
- Canonicalize hostnames/trailing slashes.
- Rewrite `Location` from an internal host to a public host.
- Translate HTTP/2 ↔ HTTP/1.1.
- Preserve or strip `Forwarded`/`X-Forwarded-*`.
- Cache a redirect response long-term.
- Create redirect chains or loops due to mismatched rewrite rules.

Operational checks:

1. Does the public origin come from deployment config?
2. Are forwarded headers sanitized at the **trusted edge**?
3. Does the backend accidentally emit `Location` with an internal hostname?
4. Do CDNs/proxies rewrite absolute/relative `Location` per rules?
5. Is there a redirect loop between HTTPS termination and the app?
6. Are old `301`/`308` routes to obsolete targets cached by browsers/proxies?
7. Is there a multi-hop external redirect where the first hop sits on an allowlisted host?
8. Do browsers and server-side HTTP clients behave differently when following redirects?

For backend HTTP clients that automatically follow redirects, also evaluate **SSRF, token forwarding, and request credential scope**; that is a **separate surface** from browsers receiving `Location`. Do not call every open redirect SSRF; SSRF only occurs when **a server** actually sends requests to out-of-scope resources based on input/redirects.

## 24. Why Not Trust `Referer` as a Return Destination?

An anti-pattern:

```python
# RISKY: Referer can be missing or influenced by the client.
return redirect(request.headers.get("Referer", "/dashboard"))
```

`Referer` is an HTTP request header related to navigation context, yet:

- It may be omitted by privacy policies, browser settings, or networks.
- It can come from an external site if the user just clicked a link.
- It can be forged by non-browser clients.
- It may contain private URLs/queries.
- It is neither proof of **authorization** nor a redirect allowlist.

If the goal is merely "return to previous screen," use **server-side flow state** or validated route IDs. For non-sensitive web UX, client-side navigation history may be an option, yet never use `Referer` as a trust boundary for login/logout/OAuth callbacks or security actions.

## 25. `Content-Location`, `Refresh`, and Response Bodies Are Not `Location`

Do not equate different redirect/resource-addressing mechanisms:

| Mechanism | Purpose | Considerations |
| --- | --- | --- |
| `Location` + 3xx | HTTP redirect semantics | URL validation, header validation, method semantics |
| `Location` + 201 | Identifies newly created resource | Resource ID/authorization |
| `Content-Location` | URI of representation in HTTP semantics | Does not replace 3xx `Location` |
| HTML meta refresh | Browser may navigate after a delay | Not a header redirect; HTML injection if source is untrusted |
| JavaScript `window.location` | Client-side navigation | Separate URL allowlist and DOM/script context |
| `Refresh` response header (if used) | Non-standard relative to `Location`/3xx | Does not replace redirect target validation |
| `Link` header | Describes URI resource relationships | Has its own URL/serialization policy |

For instance, replacing `Location` with:

```html
<meta http-equiv="refresh" content="0;url=USER_INPUT">
```

does not fix open redirect, and opens an **HTML attribute context** needing output encoding. Likewise, `window.location = userInput` still risks **untrusted navigation** if URLs go unchecked.

Safe destinations must come from **application decisions and policies**, not a cosmetic sink swap.

## 26. Testing CRLF: Observing Real Headers and Decoding Paths

Testing aims to verify **client input cannot create unintended headers**, with no fallback to raw HTTP assembly.

Test groups:

- Raw input containing CR `\r`, LF `\n`, CRLF `\r\n`.
- Input with NUL or other control characters.
- Input containing encoded forms like `%0d%0a`; trace how middleware decodes them.
- Double-encoded input like `%250d%250a` through gateway/app.
- Input with leading/trailing whitespace and unusual delimiters.
- Very long header values to test limits.
- Direct HTTP/1.1 and paths through HTTP/2/HTTP/3 proxies (if architecture supports them).
- Framework error handling on invalid values; verify no catch-and-retry with raw strings exists.

**PASS criteria stronger than checking status 400:** The final response **contains no client-injected headers**, no unintended status/body changes, and logs leak no out-of-scope data.

Do not send harmful payloads to production systems to prove issues. Use authorized test environments and harmless header fixtures like `X-Test-Marker` to verify rejection behavior.

## 27. Testing Open Redirect: Parsers and Origins Are the Target

| Test Case | Input Value or Condition | Expected Outcome |
| --- | --- | --- |
| Valid route ID | `dashboard` | Accurate internal `Location` |
| Route key outside allowlist | `adminPanel` | Rejected / trusted fallback per contract |
| Inherited JS keys | `constructor`, `__proto__` | Not treated as valid routes |
| External absolute URL | `https://other.example.test/` | Rejected in internal-only flows |
| Scheme-relative | `//other.example.test/` | Not treated as an internal path |
| Domain suffix | `https://app.example.test.attacker.test/` | Does not match trusted origin |
| Userinfo trick | `https://app.example.test@other.example.test/` | Real host outside allowlist rejected |
| Backslash | `\other.example.test\path` | Rejected when URL contract forbids it |
| Percent-encoded separator | `%2f%2fother.example.test` | Does not become external origin after decode |
| Double-encoded | `%252f%252f...` | No second-decode bypass of policy |
| CR/LF | Control chars or encoded forms | Creates no extra response header |
| Unusual port | `https://app.example.test:8443/` | Rejected if outside origin allowlist |
| Disallowed scheme | `javascript:`, `data:`, `file:` | Rejected in HTTP navigation contract |
| Unicode/IDN hostname | Confusable name outside registry | Does not match origin by raw substring |
| Whitespace | URL with prefix/suffix whitespace | Not auto-repaired into out-of-policy URL |
| Query and fragment | Out-of-schema parameters | Rejected or serialized from typed fields |
| Redirect chain | Trusted route redirects onward externally | Inspect end of chain if flow requires |
| OAuth callback | Unregistered URI | Rejected; authorization response not sent |
| POST 307 | Redirect preserves body to foreign host | Does not occur outside policy |
| 201 Location | Newly created path chosen by server | Never taken from raw client URL |
| Host spoofing | Untrusted Host/Forwarded in request | Absolute URL uses configured origin |
| Cross-tenant | User A requests redirect to B's order | Unauthorized / no data leaked |
| Cache | User A/B have different targets | Redirect not improperly reused |
| Redirect loop | Two rewrite routes point to each other | Hop limit / loop detection |
| Different browsers/proxies | HTTP/1.1, HTTP/2, proxy | Verified meaning remains unchanged |

### Test `Location` Response Headers Instead of Only Response Bodies

A good integration test inspects **status code and `Location` header**:

```javascript
// Conceptual example using Supertest/Express in a test project.
await request(app)
  .post("/continue")
  .send({ destination: "orders" })
  .expect(303)
  .expect("Location", "/account/orders");

await request(app)
  .post("/continue")
  .send({ destination: "constructor" })
  .expect(400);
```

To confirm no open redirect exists, test external origins and encoding variants on the **exact supported route/parameter**. If the endpoint only accepts route keys, raw URLs must be rejected as invalid keys.

**Do not claim security solely from unit testing a URL parser helper**; test the request parser, reverse proxy, redirect response, follow behavior, and destination authorization.

## 28. Authorization: An Internal `Location` Is Not Necessarily Authorized

Suppose a user in Tenant A submits a valid order ID belonging to Tenant B. The backend returns:

```http
HTTP/1.1 303 See Other
Location: /orders/ord_B_010
```

This is **not an external open redirect**, nor necessarily CRLF injection. Yet if the destination endpoint lets User A view Order B, that is **Broken Object Level Authorization (BOLA)**.

Therefore check:

1. Principal from verified authentication context.
2. Permission to perform the action (view/edit/create order).
3. Permission on the **specific order/document**, even when the ID format is valid.
4. Tenant/owner from the database or trusted metadata, not self-declared queries.
5. Resource state and permissions after redirect — especially in flows with races or recently revoked access.
6. Response headers/caches do not leak `Location` containing unauthorized IDs/tokens.
7. The final destination always enforces its own authorization; never trust a prior route as "trusted."

`Location` merely points the browser to a URI; it **does not grant permission to access that URI**.

## 29. Second-Order `Location` Injection: URLs Stored in DB or Session

A string may be saved via a safe prepared statement:

```text
Day 1:
  Client sends "returnUrl".
  Backend stores it in database via SQL bind.
  => No SQL injection occurs on write.

Day 2:
  Background job or login page reads returnUrl.
  Server puts it directly into Location.
  => Open redirect, or CRLF if header serializer is weak.
```

This is a form of **second-order injection**: data initially stored as data is later used as a **navigation URL or header value**.

Sources to audit:

- Return URLs in sessions, cookies, databases, or caches.
- `postLogoutRedirect` configured by tenant admins.
- OAuth client metadata imported from partners.
- URLs in email campaigns, invoices, or reports.
- "Trusted" websites that themselves have an open redirect on a sub-route.
- URLs generated by webhooks, third-party callbacks, or jobs.
- URLs suggested by LLMs/automation.

Never treat data "from internal configuration" as safe if users can edit that config. For privileged URLs like OAuth callbacks, enforce an approval workflow, immutable storage, update permissions, and auditing.

## 30. Resource Limits, Errors, and Logging

HTTP redirects can create operational risks when:

- Oversized `Location` headers cause proxies/browsers to behave differently or bloat logs.
- Redirect loops generate excessive requests and exhaust resources.
- Long redirect chains leak cookies/referrers or send users to other hosts.
- Requests redirect through uncontrolled partner services, hindering debugging.
- URLs carrying PII/secrets in queries get written verbatim into access logs.
- Caches accidentally store redirects containing user-specific tokens.
- When a URL validator errors, code **falls back to redirecting raw**.

Controls to establish:

| Item | Control |
| --- | --- |
| Input size | Limit length and type before URL parsing |
| Header value | Framework API, no CTL, no raw serialization |
| Destination | Route/partner registry, no allow-any URL |
| Redirect hops | Track and bound chains per client/service |
| Cache | `no-store` when targets carry private state; mind permanent redirects |
| Logging | Log route key, category, status; avoid raw secrets/queries |
| Error handling | Reject / fall back to trusted route; never fail open |
| Monitoring | Rate of failed redirects, external domains, invalid URLs, loops |
| Tenant isolation | Resource permissions and cache scoping |
| Partner registration | Review, versioning, revocation, audit trail |

Sample audit event:

```json
{
  "event": "navigation.redirect",
  "routeKey": "myOrders",
  "status": 303,
  "tenantId": "tenant-a",
  "outcome": "allowed",
  "correlationId": "req-183"
}
```

Fields such as `tenantId` and `outcome` must be server-verified/generated. Never write destination URLs containing tokens or personal data into shared logs solely for convenience.

## 31. Code Review Checklist for the `Location` Header

When reviewing an endpoint that redirects, ask:

1. Where is `Location` generated from: fixed route, client input, `Referer`, session/DB, `Host`, or partner metadata?
2. Do users truly need free-form URLs, or can a route enum/ID replace them?
3. Are raw HTTP responses/header lines constructed via string concatenation?
4. Could the header value contain CR/LF, NUL, control characters, or sequences decoded later by another layer?
5. Does the running framework/server/proxy validate header names/values properly in that version?
6. Does code rely on `startsWith("/")`, `includes(domain)`, `endsWith(domain)`, or semantically weak URL regexes?
7. If accepting absolute URLs, is there a standard parser matching **exact origin/host/path** per policy?
8. Are scheme, username/password, port, fragment, query, IDN, backslashes, and network-path references checked?
9. Could URLs be decoded multiple times or paths re-normalized by another router?
10. If dynamic queries/paths are needed, are they built from **typed fields** and builders instead of raw strings?
11. Is a configured canonical origin used instead of untrusted `Host`/Forwarded headers?
12. If reverse proxies supply Forwarded headers, are trusted proxy hops/IPs and edge rewrites clearly defined?
13. Could an external redirect chain pass through an allowlisted host onward to an unwanted host?
14. Is `201 Location` derived from the newly created resource rather than a raw request URL?
15. Do `302/303/307/308` match method/body semantics and sensitive data handling?
16. Are `returnTo` or OAuth `redirect_uri` handled per protocol and client registration?
17. Are principal/tenant/object authorizations checked at both source and destination?
18. Are state-bearing login/logout/cache redirects protected by cache policies?
19. Do secrets appear in URL queries, logs, referrers, or browser history?
20. Are actual `Location` responses tested in browsers/clients/proxies rather than testing helpers alone?
21. Do invalid URLs **fail closed**, never retrying with a direct redirect?
22. Are redirect loops and anomalous destinations monitored?

**Quick audit targets:** search for `redirect(`, `Location`, `setHeader(`, `ResponseEntity.location`, `RedirectView`, `url_for(_external=True)`, `request.host_url`, `req.headers.host`, `X-Forwarded-Host`. Then trace where the data comes from and whether it can affect **header syntax or URL authority**.

## 32. Practice Scenario: Logging In and Returning to the Orders Page

A SaaS application has a login form:

```http
POST /login?next=//external.example.test/account
Content-Type: application/x-www-form-urlencoded

username=tester&password=example
```

Current backend:

```javascript
// UNSAFE: illustrates concatenating raw next and Host.
app.post("/login", async (req, res) => {
  const principal = await authenticateUser(req.body);
  if (!principal) return res.sendStatus(401);

  const next = req.query.next || "/dashboard";
  const host = req.get("host");

  await establishSession(req, res, principal);
  // URL parser interprets //external.example.test as a new authority.
  // Base from Host is also unsafe if Host is unverified.
  const destination = new URL(next, "https://" + host).toString();
  return res.redirect(307, destination);
});
```

The application sits behind a reverse proxy, though the backend is sometimes directly reachable. A Tenant A user can submit `next` pointing to Tenant B's order ID. The development team proposes fixing it merely by blocking `\r` and `\n`.

### 32.1. Identifying Independent Risks

1. **Open redirect:** `next` allows network-path references/ambiguous URLs without a route allowlist.
2. **Host header trust:** `host` comes from the HTTP request; if unchecked, generated absolute URLs can carry the wrong authority.
3. **CRLF is not the whole problem:** blocking CR/LF reduces one type of header injection but does not stop external URLs.
4. **307 preserves method/body:** redirecting from a login POST risks forwarding the POST body/credentials to an unintended target if the destination is controlled.
5. **Cross-tenant authorization:** `next` can target unauthorized resources; the destination must still check ownership.
6. **Wrong login-flow semantics:** `303` is usually preferred to turn a POST form into GET.
7. **No query/fragment policy:** `next` can carry state/tokens or side-effecting routes.
8. **Proxy/cache:** reverse proxies/CDNs can rewrite `Location` or cache redirects improperly; check all hops.
9. **Second-order:** if `next` was stored in session before login, reading it back post-login does not make it trusted.
10. **Resource/monitoring:** missing redirect hop limits, input length limits, and URL-safe logging.

### 32.2. Safe Remediation Contract

Replace `next` with:

```json
{
  "afterLogin": "myOrders"
}
```

If opening a specific order is truly required:

```json
{
  "afterLogin": "orderDetails",
  "orderId": "ord_1001"
}
```

Server checks `orderId` against the ID contract and **order permissions**, then builds `/orders/ord_1001` via a route builder. Never let clients provide arbitrary absolute URLs, authorities, schemes, or queries.

### 32.3. Proposed Processing Flow

```text
POST /login { credentials, afterLogin, orderId? }
  -> parse schema, enforce type/length limits
  -> authenticate principal
  -> securely rotate/create session
  -> select afterLogin from enum
  -> if orderDetails: check principal has permission for orderId
  -> build trusted relative Location from route builder
  -> return 303 See Other + Cache-Control: no-store
  -> GET destination with independent authorization
```

Illustrative example:

```javascript
function destinationAfterLogin(choice, orderId, principal) {
  if (choice === "dashboard") return "/dashboard";
  if (choice === "myOrders") return "/account/orders";

  if (choice === "orderDetails") {
    if (typeof orderId !== "string" ||
        !/^ord_[A-Za-z0-9_-]{1,40}$/.test(orderId)) {
      throw new TypeError("Invalid orderId");
    }

    // Must be called only after real authorization completes;
    // below illustrates path construction per contract only.
    return "/orders/" + encodeURIComponent(orderId);
  }

  throw new TypeError("Invalid afterLogin");
}

// In real controller: authorizeOrderRead(principal, orderId)
// before calling destinationAfterLogin for orderDetails.
```

If genuine external partner redirects exist, use a **separate feature with a callback URL registry and dedicated policy**, rather than expanding `afterLogin` to arbitrary URLs.

### 32.4. Minimum Test Cases

- `afterLogin=myOrders` returns `303 Location: /account/orders`.
- Invalid route keys are rejected.
- `next=//external.example.test` is not accepted as a route.
- URLs with CR/LF/encoded CRLF cannot emit a second header.
- Spoofed `Host`/Forwarded headers do not alter relative `Location`.
- `orderDetails` with Tenant B's ID is not authorized for User A.
- Login POST requests never receive a `307` forwarding bodies to another host.
- Redirects carry no passwords/session tokens in the URL.
- `201 Location` (when creating orders) uses a server-issued resource ID.
- No redirect loops or cross-tenant cache mix-ups occur.
- Behind proxies/CDNs, verify the actual `Location` at the public endpoint.

## 33. Key Takeaways

**The `Location` header has two independent injection boundaries:** the header value must not corrupt **HTTP syntax** via CRLF/response splitting, and the URI reference must not send clients to **out-of-policy destinations** via open redirect. Framework APIs help protect header structure, yet **do not replace URL allowlists**. Conversely, checking scheme/host properly must still pair with rejecting control characters and safe header serialization.

Prefer **route ID/enum → server-decided relative path**. When external URLs are truly necessary, use a **standard URL parser + exact origin/path allowlist**, forbid userinfo, out-of-policy ports/queries/fragments, and avoid ambiguous decoding paths. Never trust `Host`, `Forwarded`, `Referer`, raw `next`, or URLs stored in a database merely because they passed an earlier processing step.

Choose status codes by semantics—especially `303` after POST and minding method/body preservation in `307/308`. Verify **tenant/object authorization**, destination permissions, OAuth callback registration, tokens/cookies/caches/referrers, and proxy redirects. Test **actual response headers, redirect chains, and client behavior**, not just parsers/helpers — so input never becomes header syntax or authority over where users and data are sent.
