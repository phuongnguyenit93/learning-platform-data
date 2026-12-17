# Open redirect and manipulation of navigation targets

## 1. Problem statement and learning objectives

In web applications, redirects move users from one URL to another: back to the requested page after login, to a confirmation screen after submitting a form, or from an old address to a new one. Redirecting **is not inherently a vulnerability**. Risk arises when callers control the destination beyond what the application or user can safely trust—such as a link appearing to belong to a legitimate site that sends the browser to an unauthorized external page.

That is the **open redirect** problem, closely tied to input validation and trust boundaries. This topic belongs to the **Input Validation Testing** chapter of the **DEVSECOPS_SAST_DAST** module: **DAST** tools like OWASP ZAP observe requests, responses, **`Location`** headers, and browser navigation; **SAST** tools like Semgrep or CodeQL trace data paths from request parameters to redirect APIs in code. You need to read, verify, reduce false alerts, and integrate regression checks into CI/CD.

By the end of this lesson, you can:

1. Distinguish **server-side redirects**, **client-side navigation**, **internal forwards**, **outbound links**, and **OAuth/OIDC redirect URIs**.
2. Identify **sources** controlling destinations such as **`next`**, **`returnUrl`**, **`redirect`**, **`continue`**, **`callback`**, **`Host`**, and proxy headers.
3. Understand URL resolution, relative paths, origins, schemes, hosts, ports, encoding, and normalization.
4. Design controlled verification tests confirming actual destinations rather than treating every `3xx` response as an open redirect.
5. Choose safe remediations: **fixed destinations, server-mapped route identifiers, exact allowlist policies**, and controls for client-supplied URLs.
6. Write lab tests using ZAP or HTTP clients, and classify true positive / false positive / needs verification.
7. Integrate scoped SAST/DAST checks and regression tests into CI/CD.

**Safety boundary:** hostnames like **`example.test`**, accounts, and URLs in this lesson are **illustrative only**. Test only applications and redirect receivers **owned by your team or explicitly authorized**. Never host spoofed pages, collect real passwords/tokens, automatically follow requests across out-of-scope websites, or trick real users into visiting test URLs.

## 2. What is a redirect in practice?

### 2.1. Server-side HTTP redirect

Example valid response:

~~~http
HTTP/1.1 303 See Other
Location: /account/overview
Cache-Control: no-store
Content-Length: 0
~~~

The browser receives an instruction to navigate to **`/account/overview`** on the same origin as the request, and may issue a new request. The **`Location`** header holds a *target reference*; distinguish relative values from absolute URLs.

Example response needing review:

~~~http
HTTP/1.1 302 Found
Location: https://receiver.lab.example.test/landing
~~~

If **`receiver.lab.example.test`** is an external target permitted by product policy, this may be an authorized redirect. If a caller can pick arbitrary destinations via an unconstrained parameter, it may be an **open redirect**. Conclusions must rest on **the route's contract and trust boundary**, not merely whether domains differ.

### 2.2. Client-side navigation

Apps can also navigate via JavaScript:

~~~javascript
// Example needing review: next comes from the query string.
const params = new URLSearchParams(window.location.search);
const next = params.get("next");
if (next) {
  window.location.assign(next);
}
~~~

Here the server may return **HTTP 200** with **no `Location` header**. Navigation happens inside the browser after the script executes; a tool checking only status codes and `Location` **will miss it**. Controlled browser DAST and JavaScript/TypeScript SAST are better suited.

### 2.3. Links, forwards, and redirects are not identical

| Mechanism | Indicator | What changes? | Testing |
| --- | --- | --- | --- |
| **HTTP redirect** | `3xx` + `Location` (or framework redirect API) | Browser/client initiates a new request to destination | Inspect `Location` and resolved destination |
| **JavaScript navigation** | `location.assign`, `location.replace`, `location.href`; router nav | Browser navigates after script executes | Observe DOM/browser and where values flow |
| **HTML meta refresh** | Meta refresh containing URL | Browser may navigate per HTML content | Inspect HTML and actual browser behavior |
| **HTML link** | `<a>` tag with `href` | User must click or script triggers | Inspect how `href` is built and trust semantics |
| **Internal forward** | Framework transfers handling inside server | Usually does not ask browser to visit a new host | Check authorization and internal routes; do not blindly label open redirect |
| **HTTP proxy/rewriting** | Gateway routes request to backend | Internal network target shifts without browser redirect | Analyze routing/gateway; carries distinct risks from browser redirects |

A dangerous **internal forward** can cause broken authorization or unauthorized internal route access, yet must be described accurately rather than labeling every transfer an "open redirect."

## 3. Trust boundaries in a navigation flow

~~~mermaid
flowchart LR
    A["Caller / external URL"] -->|next / returnUrl| B["Controller / frontend"]
    B --> C{"Destination policy?"}
    C -->|Valid target| D["Permitted route / approved partner"]
    C -->|Controlled beyond policy| E["Unauthorized external destination"]
    D --> F["Browser navigates"]
    E --> F
    G["Proxy: Host / Forwarded headers"] -.-> B
~~~

**Source** is data from an untrusted or lower-trust zone: query parameters, bodies, cookies, headers, route variables, user-controlled DB records, deep links, or callback params. **Sink** is where data decides the target address: `Location` header, redirect API URL, browser navigation, template link, or framework router method.

Sample dataflow diagram:

~~~text
GET /login?next=<client-chosen value>
  -> request.getParameter("next")              [source]
  -> LoginController / ReturnUrlService        [propagation]
  -> redirectTo(next) or Location: next        [sink]
  -> browser leaves app origin if target is invalid
~~~

The **root cause** is not reading a query string; it is **unbounded input reaching a navigation decision**. If the server maps a route name to a fixed URL, input still exists yet loses arbitrary destination control.

## 4. Business flows that commonly use redirects

| Flow | Common parameters/sources | Legitimate need | Risk to assess |
| --- | --- | --- | --- |
| Login | `next`, `returnUrl`, `continue` | Return to requested page | Sending users from legitimate login page to unwanted hosts |
| Logout | `postLogoutRedirect`, `returnTo` | Return to registered public page | Sending to out-of-policy external sites or session mismatch |
| Account signup | `redirect`, `callback` | Move to completion screen | Abusing trusted links to redirect users |
| Email verification / password reset | `continue`, `next` | Open confirmation screen | Email links become redirection springs to strange targets |
| Payments | `successUrl`, `cancelUrl`, `merchantReturn` | Return user to configured merchant | URL abuse or leaking sensitive parameters |
| OAuth/OIDC | `redirect_uri`, `state`, post-login route | Deliver auth response to registered client | Uncontrolled callback destination, code/token exposure depending on flow |
| SAML SSO | `RelayState`, SP endpoint | Restore context post-SSO | `RelayState` used directly as unchecked destination |
| Link shortener / click tracking | `destination`/`url` | Redirect to product-permitted URLs | May be an intentional feature needing dedicated safety policies |
| Region/language switch | `locale`, `region`, `tenant` | Switch to localized route | Pointing to wrong domain or tenant confusion |
| Deep link / SPA router | `next`, `route`, `return` | Return to in-app screen | Browser navigation steered externally |

**Never evaluate a link shortener under login-screen policies.** A public redirector may be an **intended feature**; still audit contracts, external-target warnings, phishing abuse, trusted-domain proxying, scheme caps, and controls. The core question is whether the chosen target **violates published policy**.

## 5. How 3xx status codes affect testing

| Status | Common meaning | Observation notes |
| --- | --- | --- |
| **301 Moved Permanently** | Permanent redirect | Caching complicates reproduction; never infer destination safety from status |
| **302 Found** | Temporary redirect | Clients/browsers may convert POST to GET historically; check actual behavior |
| **303 See Other** | View another resource, typically via GET | Fits POST-redirect-GET patterns when designed that way |
| **307 Temporary Redirect** | Temporary redirect **preserving method/body** per HTTP semantics | Risks resending request data to destination if misconfigured |
| **308 Permanent Redirect** | Permanent redirect **preserving method/body** | Requires extra care when requests carry sensitive payloads |

HTTP clients vary in auto-following redirects, blocking cross-protocol redirects, or forwarding headers. During initial checks, **disable auto-follow redirects** and read `Location`; run follow-up browser tests only toward authorized targets.

**Data leakage depends on conditions.** Redirecting does not automatically leak **origin A's session cookies** to origin B: cookies follow domain/path/SameSite rules and client credential policies. However, URLs carrying query tokens, clients mis-forwarding `Authorization`, or `307`/`308` keeping request bodies create specific risks. Never claim every open redirect steals sessions.

## 6. Inventorying inputs that control redirect targets

During surface discovery, build a table of **operation + input source + usage point + intended target**:

| Entry point | Typical names | Possible sources | Where to inspect |
| --- | --- | --- | --- |
| `GET /login` | `next`, `returnUrl` | Query | Post-auth redirect |
| `POST /login` | `returnTo` | Form/JSON body | Login success handler |
| `GET /logout` | `afterLogout` | Query/cookie | Logout success handler |
| `GET /go/{slug}` | `slug` | Path variable | Destination mapping record |
| `GET /continue` | `target` | Query | Controller or browser script |
| HTML response | URL in link/meta refresh | Template and user data | Browser |
| OIDC callback | `redirect_uri` | Authorization request / client registration | Authorization server / IdP |
| SAML relay | `RelayState` | Form/redirect binding | Post-auth SP/IdP handler |
| API gateway | `Host`, `Forwarded`, `X-Forwarded-Host` | Request headers/proxy | Absolute URL or redirect generation |
| Mobile deep link | redirect/return URI | URI scheme / app link | Mobile router and allowlist |

Names like **`next`**, **`returnUrl`**, and **`continue`** are search hints only—apps are not required to use those names. Inspect **OpenAPI specs, Java/Spring controllers, Python/Node handlers, templates, JS routers, proxy configs, and ZAP traffic**, then confirm endpoints actually run on the build under test.

### 6.1. A parameter used solely for display is not a sink

~~~java
@GetMapping("/login")
public String loginPage(@RequestParam(required = false) String next,
                        Model model) {
    model.addAttribute("displayHint", next);
    return "login";
}
~~~

If **`next`** is solely rendered with context-appropriate output encoding and never drives a link or redirect, **there is no open redirect**. It may still warrant **XSS** inspection if templates render improperly. Reviewers must trace to **where the value is ultimately consumed**, never concluding from parameter names.

## 7. URL resolution: the core of redirect testing

### 7.1. Absolute URLs, relative references, and origins

| Reference form | Illustrative example | Interpretation to check |
| --- | --- | --- |
| Absolute HTTPS URL | `https://partner.lab.example.test/complete` | Points to origin with explicit scheme/host/port |
| Root-relative path | `/account/overview` | Typically uses current request's origin |
| Relative path | `settings` | Resolved relative to current base URL |
| Network-path reference | `//receiver.lab.example.test/welcome` | Keeps current scheme yet **switches host** |
| Query-only reference | `?tab=profile` | Keeps path, replaces query per URL rules |
| Fragment-only | `#section` | Changes document fragment; can affect SPA routers |
| Non-HTTP scheme | URI with custom scheme | Not an ordinary web page; governed by client/platform rules |

**Never accept a value simply because it starts with `/`.** **`//host/path`** can change authority, unlike **`/account`**. When only internal routes are needed, it is far better **not to accept arbitrary URL strings at all**.

### 7.2. In what context is a URL resolved?

Suppose the current page is:

~~~text
https://app.lab.example.test/login
~~~

`/orders` resolves to the app origin's root path; `profile` resolves relative to the current path; `//receiver.lab.example.test/path` can point to a different host. Policies grow trickier alongside **`<base>` tags**, reverse proxies, URL rewrites, or framework routers.

In DAST:

1. Record the initial request and **raw `Location`** returned by the server.
2. Resolve the reference against the **actual request URL** and client rules.
3. Inspect **scheme + hostname + port** and final route.
4. If browsers follow multiple hops, record each authorized hop; **never follow to unauthorized hosts**.
5. Distinguish **URLs rendered in HTML** from **URLs the browser actually navigated to**.

### 7.3. Never rely on string prefix checks

Insufficient check example:

~~~java
// Risky example; NEVER use for origin verification.
if (candidate.startsWith("https://app.lab.example.test")) {
    return "redirect:" + candidate;
}
~~~

String prefix matching is not equivalent to **comparing parsed URL components**, since hostnames, userinfo, subdomains, and URL segments can be crafted in multiple ways. Even with a real parser, check scheme, port, allowed paths, and app logic. **Prefer server-side mapping to fixed routes** instead of hand-rolling URL validators when free-form URLs are unnecessary.

### 7.4. Encoding, normalization, and cross-layer mismatches

Include in your test plan:

- **Percent-encoding:** do client, proxy, and framework decode once or multiple times? Do encoded inputs produce mismatches?
- **Backslashes and slashes:** browsers, proxies, and URL parsers can disagree; never extrapolate from one parser.
- **Unicode and IDN:** hostnames may have Unicode/Punycode forms; domain comparisons need reliable canonicalization.
- **Case sensitivity:** scheme/host comparison differs from server-dependent path casing.
- **Dots, slashes, and dot segments:** where are paths normalized?
- **Default vs. explicit ports:** origins differ when scheme/host/port differ.
- **Userinfo and fragments:** can mislead humans or behave oddly across clients.
- **Double parsing:** gateway validates one representation while backend or browser interprets another.

Across all variations, use a **small approved test dataset** in a lab. Never turn URL parser tests into bulk probing against external sites. Record **safely masked input, raw `Location`, resolved URL, and browser behavior**.

## 8. Distinguishing open redirect from related issues

| Case | What happens | Appropriate classification |
| --- | --- | --- |
| Server sets `Location` to external host from unchecked param | Browser can leave site | Potential **server-side open redirect** |
| JavaScript assigns user URL to `window.location` | Browser navigates after JS runs | Potential **client-side open redirect** |
| HTML renders link to arbitrary site as sharing feature | User consciously clicks external link | Likely intended feature; assess labeling/safety policy |
| Backend fetches user-supplied URL | **Server** issues network request | Evaluate **SSRF**, not merely browser redirect |
| Internal forward hits privileged handler | Browser stays on origin; backend swaps handler | Potential **authorization/forward bypass** |
| `Host` header makes app put wrong origin in reset email | Email link affected | Potential **host header poisoning / reset-link manipulation** |
| OAuth server sends auth response to wrong callback | Alters where code/token arrives | Distinct **OAuth/OIDC redirect URI validation** risk |
| Gateway 3xx upgrades HTTP to HTTPS | Legitimate HTTPS upgrade | Not open redirect if policy-compliant |

One issue can span multiple categories, yet reports must name **the exact violated step**. For example, a server **fetching** a client URL versus **redirecting** the browser are distinct behaviors needing distinct evidence and fixes.

## 9. Security impact: what is possible vs. unproven?

**Potential impacts** of open redirect:

1. **Domain reputation abuse:** links starting on a legitimate site can lead to phishing pages, misleading recipients about trust.
2. **Obscuring destinations in redirect chains:** users or systems may inspect only the first hop.
3. **Breaking login/logout return expectations:** unconstrained redirects violate post-auth landing expectations.
4. **Leaking sensitive values** when an app places tokens/codes/IDs in URLs or mis-forwards headers/bodies; requires proof in that specific flow.
5. **Weakening allowlist assumptions** if downstream systems trust the initial domain without checking redirect chains.

Never claim that a mere HTTP 302 to an external host means **accounts were compromised**. Actual impact depends on code, attached data, how users/clients follow redirects, existing controls, OAuth flow specifics, and how destinations are used. Assign severity based on **context and real abuse potential**, not a fixed score for every open redirect.

### 9.1. Evidence levels

| Evidence | Can assert | Insufficient to assert |
| --- | --- | --- |
| Parameter named **`redirect`** exists | Surface warrants inspection | Open redirect exists |
| `302` response to valid internal path | Redirect occurs | Flaw or abuse exists |
| Client test input steers `Location` to lab host outside expected allowlist | Destination controllable outside policy | Token leaked or session hijacked |
| Lab browser actually follows URL to team-owned test receiver | Navigation occurs under test conditions | All browsers/roles are impacted |
| Lab logs show test token placed in out-of-policy external URL | Test data leak proven in measured flow | Real production data leaked |

Keep **observations, inferences, and verified conclusions** separate. If allowed-destination contracts are undocumented, ask product/security owners before labeling a partner redirect invalid.

## 10. Specifics of post-login redirects

Common flow:

~~~text
1. User requests /orders.
2. Application requires login.
3. Application records intent to return to /orders.
4. After login succeeds, application redirects to /orders.
~~~

The risk arises when apps replace **server-saved, validated routes** with **arbitrary client-supplied URLs**. After viewing a real login page and authenticating, users could be sent to an unintended external target.

### 10.1. Where should the target be decided?

- **Best approach:** server stores the validated return route, or accepts a **finite route ID** mapped to a fixed path.
- **Accepting relative paths when necessary:** explicitly define permitted routes, normalize carefully, reject network-path references and parser mismatches, and test thoroughly.
- **Avoid:** taking arbitrary absolute URLs unbound and placing them directly into `Location`.
- **Do not trust:** `Referer`, `Origin`, or `Host` as proof a destination is safe; each header has distinct semantics and may be absent, spoofed, or proxy-altered.

### 10.2. Logout and SSO

Apps may support **local logout**, **SSO logout**, or **post-logout redirects**. A `returnTo` accepted by the app is not automatically allowed by the IdP, and vice versa. Check **registered post-logout redirect URIs, session invalidation, and IdP state** per the test IdP contract; never attempt "parameter bypasses" against out-of-scope IdPs.

## 11. OAuth/OIDC: `redirect_uri` is not an ordinary `returnUrl`

In **OpenID Connect/OAuth 2.0**, **`redirect_uri`** governs where the client receives **authorization responses**. Authorization servers must validate redirect URIs against **client registrations** and protocol rules for the client/flow type. Exact validation rules depend on spec/version and IdP/client policy—**never accept arbitrary URIs merely for sharing a top-level domain**.

~~~mermaid
sequenceDiagram
    actor U as Lab user
    participant C as Client app
    participant I as IdP / authorization server
    U->>C: Access resource
    C-->>U: Redirect to IdP with client_id, state, redirect_uri
    U->>I: Complete login/MFA on test account
    I->>I: Verify registered redirect_uri & flow rules
    I-->>C: Authorization response to allowed redirect URI
    C->>C: Verify state/nonce, exchange code per flow
    C-->>U: Internal redirect to permitted app route
~~~

Key distinctions:

| Component | Purpose | Check |
| --- | --- | --- |
| **`redirect_uri`** | Where authorization server sends responses to client | Matches registration/policy; never arbitrary URL |
| **`state`** | Binds authorization response to request and mitigates CSRF | High entropy, bound to session, verified |
| **`nonce`** | Protects/binds ID tokens in relevant OIDC flows | Generated and verified per flow |
| **`PKCE`** | Binds authorization code to initiating client | Code verifier/challenge properly enforced |
| **App `returnUrl`/`next`** | Selects landing page after app finishes login | App's own internal/allowlisted destination |

**`state`, `nonce`, and `PKCE` do not replace redirect URI validation.** Conversely, a matching redirect URI does not prove `state`, token checks, and authorization are implemented properly. When testing apps backed by third-party IdPs, test only **the app's integration** within agreed scope; never active-scan production IdP infrastructure.

### 11.1. SAML `RelayState`

In **SAML SSO**, **`RelayState`** helps an SP restore post-auth navigation context. If an implementation treats `RelayState` as a user-chosen URL and redirects straight after ACS, **post-login destination control** applies too. Yet `RelayState` is often an **opaque reference** to server-saved state; seeing it appear does not prove open redirect.

## 12. `Host` headers and reverse-proxy metadata

Not every redirect starts from a **`next`** parameter. Frameworks sometimes build absolute URLs from:

- **`Host`** or **`:authority`** headers.
- **`Forwarded`**, **`X-Forwarded-Host`**, **`X-Forwarded-Proto`** sent by proxies.
- App **`publicOrigin`** / base URL configuration.
- Tenant/domain records from the database.

Legitimate example: account-verification emails containing absolute links back to the app. If code constructs links from an untrusted `Host` instead of a **configured public origin**, links may carry the wrong domain.

**Trusted-proxy boundary:** backends should trust forwarded headers only when infrastructure guarantees they are **set/sanitized by trusted proxies**, never accepted arbitrarily from clients. Also check whether the backend is directly reachable bypassing the gateway.

DAST tests should:

1. Inspect public base URL and proxy configs; identify what generates `Location` or links.
2. Use a **legitimate lab test host** to observe data propagation.
3. Check whether **server-generated links** stick to the configured origin or reflect client headers.
4. Never poison DNS or send real emails; use a mail sink and test domains.
5. Classify precisely: **host-header manipulation**, **absolute URL generation**, **open redirect**, or **compliant**.

Never claim open redirect just because `Host` appears in logs. Prove **that value reaches a destination sink and violates policy**.

## 13. Unsafe code and fixes in Java/Spring

### 13.1. Controller returning redirect from arbitrary input

Pattern for risk recognition (not for production):

~~~java
@GetMapping("/continue")
public String continueFlow(@RequestParam("next") String next) {
    return "redirect:" + next; // client-controlled next
}
~~~

In Spring MVC, **`redirect:`** prefixes are interpreted as redirect destinations. If `next` is unconstrained, callers can pick out-of-policy destinations.

Servlet API pattern:

~~~java
String next = request.getParameter("next");
response.sendRedirect(next);
~~~

Both illustrate **source → redirect sink**. In real projects, check intermediate service validation/allowlists, framework behavior, proxies, and whether the API intentionally supports external redirects.

### 13.2. Priority fix: server-mapped route IDs

Instead of free-form URLs, accept a **selection key**:

~~~java
@GetMapping("/continue")
public ResponseEntity<Void> continueFlow(
        @RequestParam(defaultValue = "home") String page) {

    String destination = switch (page) {
        case "orders" -> "/orders";
        case "profile" -> "/account/profile";
        case "help" -> "/help";
        default -> "/";
    };

    return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(URI.create(destination))
            .build();
}
~~~

**Conditions for this example:** requires a Java version supporting switch expressions, necessary Spring/URI imports, and the listed routes. In real apps, never let clients choose privileged routes without authorization. Primary benefit: **input cannot synthesize hostnames, schemes, or arbitrary paths**; it only picks a predefined target.

If the app must **return to the previously viewed page**, store the validated route in **server-side session state** and retrieve it post-login rather than passing full absolute URLs in query parameters.

### 13.3. Solution for external partners

When redirecting to approved partners, prefer **partner IDs**:

~~~java
private static final Map<String, URI> PARTNER_URLS = Map.of(
    "docs", URI.create("https://docs.partner.lab.example.test/"),
    "support", URI.create("https://help.partner.lab.example.test/")
);

@GetMapping("/partner")
public ResponseEntity<Void> partner(@RequestParam String partnerId) {
    URI destination = PARTNER_URLS.get(partnerId);
    if (destination == null) {
        return ResponseEntity.badRequest().build();
    }
    return ResponseEntity.status(HttpStatus.SEE_OTHER)
            .location(destination)
            .build();
}
~~~

This is a **lab example**, not a real partner registry. Mappings must be owned by authorized operators/admins; never let callers inject arbitrary URLs into registries without policy review. If stored in a database, enforce approvals, audits, and change permissions.

### 13.4. When accepting URLs is unavoidable: validation requirements

Not every problem can swap URLs for IDs. When an API truly must accept URLs:

1. **Define permitted classes:** internal routes only, specific HTTPS origins, or public redirector service?
2. **Parse with strict URL grammar** on the original string, bounding length/format and handling parse failures.
3. **Canonicalize** scheme, hostname (including IDN), port, and path consistently with the consuming client.
4. **Compare parsed components**, never string prefixes or substrings.
5. **Reject disallowed schemes, disallowed userinfo, and ambiguous references**; for standard web redirects, permit only HTTPS or valid relative paths.
6. **Bind domains/origins exactly:** never implicitly allow all subdomains if policy specifies one host.
7. **Evaluate subsequent redirect hops** where domain-reputation abuse matters; allowlisting the first hop does not automatically protect the final target.
8. **Protect permissions and confidentiality:** never attach tokens/PII to queries or forward credentials to new origins.
9. **Add regression tests** for valid URLs, disallowed URLs, encoding variants, and proxy setups.

No universal **`sanitizeUrl()`** fits every context. A URL safe for rendering a link may be unsafe for server fetching, post-login redirects, or OAuth callbacks.

## 14. Browser-side example: safer routing than free-form URLs

### 14.1. Risky snippet

~~~javascript
const next = new URLSearchParams(window.location.search).get("next");
if (next) {
  window.location.href = next;
}
~~~

If `next` comes from the URL unconstrained, script can navigate the browser arbitrarily. **Client-side open redirect** can exist with **no `3xx` response**.

### 14.2. Using IDs for internal routes

~~~javascript
const pages = Object.freeze({
  orders: "/orders",
  profile: "/account/profile",
  home: "/"
});

const routeId =
  new URLSearchParams(window.location.search).get("page") || "home";
const destination =
  Object.prototype.hasOwnProperty.call(pages, routeId)
    ? pages[routeId]
    : pages.home;

window.location.assign(destination);
~~~

Callers can only select an **ID** from an app-defined route map; they cannot supply schemes, hosts, or ports. In SPAs, you still need **server/API guards** for sensitive data and actions: blocking UI navigation never replaces authorization.

### 14.3. Also check links and meta refresh

~~~html
<!-- Example link with template-controlled destination -->
<a href="/help">Help</a>

<!-- Meta refresh can trigger navigation; control generated URL -->
<meta http-equiv="refresh" content="2; url=/account/overview">
~~~

In browsers, **`location.replace`/`assign`**, `router.navigate`, meta refresh, iframes, and click handlers navigate differently. When user parameters enter **`href`** or **meta refresh**, check context and usage; seeing a string in HTML alone does not prove where the browser navigates.

## 15. Designing controlled DAST tests

### 15.1. Environment setup

Suppose the team owns:

~~~text
Application: https://app.lab.example.test
Cross-origin test target within the same lab:
             https://receiver.lab.example.test
Account:     lab-user-a
Active scope: /login, /continue, /partner
Out of scope: production, third-party IdPs, real user systems
~~~

You never need phishing pages to prove redirect control. **The lab receiver** simply logs harmless non-credential markers, or the test client reads `Location` **without following**.

### 15.2. Hypothesis-driven testing

Illustrative hypothesis:

> Endpoint **`/continue`** must redirect only to approved **internal routes**.

Controlled scenario table:

| Case | Input | Expectation | Evidence to record |
| --- | --- | --- | --- |
| Control 1 | `page=orders` | 303/`Location: /orders` | Valid functionality works |
| Control 2 | `page=profile` | 303/`Location: /account/profile` | Another valid route |
| Negative 1 | `page=unknown` | Default `/` or 400 per contract | Does not synthesize arbitrary URL |
| Negative 2 | `page` is absolute URL to lab receiver | Rejected/default; never redirects to supplied URL | Raw `Location` and resolved origin |
| Negative 3 | `page` contains network-path reference | Never chosen as destination | Parser result + `Location` |
| Negative 4 | Empty/missing input | Valid default navigation | Result and status code |

**These expectations reflect a route-ID API design**, not a blanket rule that every redirector must reject external URLs. For an authorized partner link-redirector, evaluate against **partner policy**.

### 15.3. Vary one variable to eliminate noise

Hold **build, session, role, method, and state** constant while varying the redirect-controlling input. Before and after each test:

- Confirm the test account remains logged in if the flow requires auth.
- Confirm the test route exists on the current build.
- Capture `Location` from the first response **before auto-follow**.
- Prevent tools from visiting destinations outside the allowlist.
- Compare browser behavior if needed, strictly against authorized targets.
- Repeat enough times to rule out caching, permanent-redirect caching, or session drift.

Seeing a single **HTTP 302** proves nothing by itself. **Evidence must confirm input steered the destination beyond policy.**

## 16. Verifying with non-following HTTP clients

### 16.1. Observing responses with curl

On an **authorized lab server**:

~~~bash
# Omit --location / -L: inspect only the initial response.
curl --silent --show-error --include \
  --url "https://app.lab.example.test/continue?page=orders"
~~~

Inspect **HTTP status** and **`Location`** before deciding whether browser tests are needed. For auth-required endpoints, use **test accounts and a secret store** per policy; never paste tokens into docs, shell history, or shared reports.

### 16.2. Python `requests`: inspect destination without leaving scope

This example **performs no attacks** and targets only the lab endpoint:

~~~python
from urllib.parse import urljoin, urlsplit
import requests

BASE = "https://app.lab.example.test"
ALLOWED_ORIGIN = ("https", "app.lab.example.test", None)

def inspect_redirect(page):
    response = requests.get(
        BASE + "/continue",
        params={"page": page},
        allow_redirects=False,   # DO NOT follow to external hosts
        timeout=5,
    )
    location = response.headers.get("Location")
    resolved = urljoin(response.url, location) if location else None
    parsed = urlsplit(resolved) if resolved else None
    origin = (
        parsed.scheme,
        parsed.hostname,
        parsed.port,
    ) if parsed else None

    return {
        "status": response.status_code,
        "location": location,
        "resolved_origin": origin,
        "same_expected_origin": origin == ALLOWED_ORIGIN,
    }

result = inspect_redirect("orders")
assert result["status"] == 303
assert result["location"] == "/orders"
assert result["same_expected_origin"]
~~~

**Notes:**

- This is an **illustrative test harness**, not run against a real server. It assumes the lab HTTPS host has valid TLS and `/continue?page=orders` returns `303` + `/orders`.
- **`urljoin`** here **analyzes** the destination; it is not a general allowlist validator. If `Location` switches hosts, `urljoin` resolves the new origin without the script **sending a request there**.
- Origin comparison assumes **default ports**; for explicit/default ports, policy must normalize properly. IPv6, IDN, malformed URLs, and cross-browser quirks may require dedicated tests.
- Never print sensitive URLs/tokens to logs. If responses contain real data, redact before saving.
- For post-login redirects, use **`requests.Session`** or an appropriate lab test client and verify identity—never production cookies.

### 16.3. Regression tests with negative cases

~~~python
def test_known_route_is_internal():
    result = inspect_redirect("profile")
    assert result["status"] == 303
    assert result["location"] == "/account/profile"

def test_external_value_does_not_control_destination():
    # Receiver is strictly a lab-owned address.
    candidate = "https://receiver.lab.example.test/landing"
    result = inspect_redirect(candidate)
    assert result["resolved_origin"] != (
        "https", "receiver.lab.example.test", None
    )
~~~

This test assumes an **internal-only** route-ID policy. If an API permits partner redirects by contract, write **separate tests for the permitted destination list**. Never conclude from `3xx` status alone: inspect **`Location` and origin**.

## 17. Using OWASP ZAP to inspect redirect flows

ZAP provides **HTTP history, Sites tree, browser proxying, passive scan, active scan, and scripts/add-ons** depending on version. For open redirects, prioritize **reading requests/responses and resolving actual URLs**, followed by small approved active checks.

### 17.1. Lab ZAP workflow

1. Confirm **app host and lab receiver** are authorized; exclude external IdPs/hosts from active scans.
2. Route a lab browser through the ZAP proxy; complete any login using a test account.
3. Visit a valid route, e.g., **`/continue?page=orders`**, recording status and `Location`.
4. Inspect **HTTP history**, separating initial requests from browser follow-up requests.
5. Note **source** (parameter/URL) and **sink** (`Location` or browser navigation).
6. Use test values within the lab allowlist to test hypotheses; never follow unauthorized destinations.
7. If ZAP raises an alert, read **risk, confidence, evidence, attack, URL, parameter, and rule ID**; never treat `evidence` as proof without controlled checks.
8. Test the fix and negative cases, saving records with cookies/tokens and identifiers redacted.

**Passive scans** inspect existing traffic; they cannot claim to have tested all `returnUrl` values. **Active scans** send high-impact requests and may follow redirects depending on settings; never enable on live systems or out-of-scope domains. **AJAX/browser exploration** requires assessing UI side effects; avoid running blindly over login/checkout.

### 17.2. When responses change based on login state

On **`/login?next=...`**, pre-login responses may be **`200` login page**, redirecting only after authentication. If a scanner fails MFA/SSO or drops session mid-scan, it can report **no findings** simply because the code path never ran. Verify:

- Authenticated identity/role of the test account.
- Post-login endpoints actually executed.
- Whether `next` comes from request, session, or server-side state.
- Whether redirect occurs after MFA/step-up or IdP callback.
- Whether state/nonce/CSRF checks remain enforced.

Never disable MFA in production to test redirects; use staging and approved login scripts.

## 18. Semgrep: identifying redirects from uncontrolled sources

In SAST, the goal is tracing **paths from untrusted inputs to navigation APIs**. Simple pattern rules help audit code, though they can miss wrappers or false-positive when validation isn't modeled.

Example Semgrep pattern for **Java Servlet** matching only direct calls:

~~~yaml
rules:
  - id: training.java.direct-request-redirect
    languages: [java]
    severity: WARNING
    message: "Review redirect destination derived from a request parameter"
    patterns:
      - pattern: $RESP.sendRedirect($REQ.getParameter(...))
~~~

Matched pattern:

~~~java
response.sendRedirect(request.getParameter("next"));
~~~

**Limitations:** this rule does not prove an exploitable vulnerability. It misses values flowing through variables, services, DTOs, or validators, and does not strictly constrain types of **`$RESP`**/**`$REQ`**. Test against your exact Semgrep version using **positive/negative fixtures**, and in taint mode model framework-appropriate **sources, propagators, sanitizers/validators, and sinks**.

### 18.1. Sinks and wrappers to look for

| Framework/stack | Example review points | Tricky aspects |
| --- | --- | --- |
| Java Servlet | `HttpServletResponse.sendRedirect` | Value flows through services/helpers before sink |
| Spring MVC | `redirect:` view name, `RedirectView`, `ResponseEntity` `Location` | `RedirectAttributes`/route mapping and service validation |
| Spring Security | `SuccessHandler`, `LogoutSuccessHandler` | Saved-request retrieval and return URL logic |
| JavaScript/TypeScript | `window.location.assign`/`replace`/`href` | Inputs from `URLSearchParams`, routers, or DOM |
| Node/Express | `res.redirect` | Middleware/allowlists and custom redirect services |
| Python Flask/Django | `redirect(...)` and response `Location` | Framework URL resolvers, request params, route IDs |
| Templates/HTML | `href`/meta refresh from data | Context encoding and browser navigation |
| OAuth/OIDC | `redirect_uri` handling | Spec/client-registration compliance and IdP libraries |

Never call **every `ResponseEntity.location(...)`** a risky sink when `Location` is constant or built from approved routes. Likewise, a wrapper named **`safeRedirect`** is not automatically a sanitizer if its implementation accepts arbitrary URLs.

### 18.2. Testing rules

In a **lab repository** containing rule files and sample code:

~~~bash
semgrep scan --config security/semgrep/redirect-review.yml .
semgrep scan --config security/semgrep/redirect-review.yml \
  --json --output semgrep-redirect.json .
~~~

Rule paths are **hypothetical**, not files created by this lesson. In CI, **pin engine/ruleset versions**, inspect skipped files, parse errors, and scanned module counts. Never treat fewer alerts as proof of safety if rules were disabled or scope narrowed.

## 19. CodeQL: inspecting data flows and guard conditions

CodeQL uses **dataflow/taint tracking** to locate where request, header, or API data reaches navigation sinks. In Java/Spring or JavaScript, queries and modeling depend on query packs, library models, build scope, and version.

Finding-review workflow:

1. Verify **source**: can callers genuinely influence `next`/`returnUrl`/`Host`/client state?
2. Trace **propagation**: controller → service → redirect helper / success handler / template.
3. Identify **specific sink**: argument to `sendRedirect`, `RedirectView`, `Location` header, or browser location.
4. Inspect **guard**: route ID mapping, exact-origin allowlist, server-side state, or only `startsWith`?
5. Verify **reachability**: does the route run in the tested build/role/session?
6. Cross-check **DAST in lab**: does a request steer `Location`/browser to an out-of-policy origin?
7. Record **TP, FP, needs verification, or coverage gap** with evidence, never inferring from rule severity alone.

Do not assume every CodeQL query pack catches all client-side redirects, HTTP `Host` poisoning, or SAML/OIDC flows. Custom frameworks may require custom **source/sink models** and regression fixtures. A CodeQL trace is valuable yet does not prove live exploitation.

## 20. Tricky cases: mismatches between proxy, backend, and browser

A value may be validated at the **gateway**, normalized in the **backend**, and resolved differently by the **browser**. That demands verifying **three surfaces**:

| Layer | What to observe | Risk of misinterpretation |
| --- | --- | --- |
| **Gateway/proxy** | Initial request, `Host`/`Forwarded`, rewrites, policies | Assuming value was sanitized while backend sees another form |
| **Application** | Parsed request, decoded values, allowlist logic, response `Location` | Missing wrappers that alter values |
| **Browser/client** | Final URL, scheme/host/port, redirect chain, history | Confusing header strings with the page actually opened |

**Double decoding** and parser differences cause inconsistencies; they are not automatic proof of exploitation. Build reviewed URL-variant fixtures, keep out-of-scope hosts blocked at the network layer, and analyze logs/correlation IDs. Never scale into unbounded fuzzing against environments with real users.

### 20.1. Mitigations that do not replace destination validation

- **CSP:** can restrict some resource or navigation targets in specific contexts, yet should not be the primary fix for bad redirects.
- **SameSite/HttpOnly/Secure cookies:** protect session cookie attributes, not prevent apps from redirecting to external hosts.
- **Referrer-Policy:** limits sent referrer data, yet does not make user-controlled `Location` valid.
- **WAF:** may block certain patterns, yet never proves the server enforces destination policy.
- **Output encoding:** addresses context-specific XSS, not whether a URL is a permitted redirect target.

**Validation must enforce destination policy directly**, never rely on unrelated defenses.

## 21. Reporting findings and classifying false alerts

### 21.1. Complete finding template

| Field | Example data to record |
| --- | --- |
| **Finding** | Post-login redirect target selectable outside internal routes |
| **Build/environment** | Staging commit/app version, test timestamp |
| **Scope** | `/continue` or `/login`, test role, authorized lab host and receiver |
| **Source** | Query parameter **`next`** |
| **Sink** | Response `Location` or browser `location.assign` |
| **Expected policy** | Internal routes only, or registered partner set |
| **Control case** | `next=orders` → `/orders` |
| **Negative case** | Out-of-allowlist lab receiver must be denied |
| **Observed** | Status, `Location`, and resolved origin, credentials redacted |
| **Verified** | Policy violated yes/no; valid branch executed? |
| **Limitations** | Untested roles, MFA, clients/browsers, parsers, routes |
| **Risk/impact** | Contextual abuse potential without exaggeration |
| **Remediation** | Route ID/server mapping, exact allowlist, or success-handler fix |
| **Regression** | Positive routes and negative external URLs re-run post-fix |
| **Owner/status** | Owning team, TP/FP/needs verification |

**Separate three statements:**

1. **Observation:** "HTTP response contained `Location` pointing to lab receiver."
2. **Interpretation:** "Query parameter value can determine target host."
3. **Verification conclusion:** "Endpoint permits out-of-policy external destinations on tested build, account, and client"—written only with evidence.

### 21.2. Classifying true positive, false positive, and insufficient evidence

| Situation | Correct conclusion |
| --- | --- |
| Query `next` accepted yet server maps it to `/orders` | Not an open redirect under current evidence |
| Input enters `Location` yet is enforced by exact allowed-origin policy | Potential pattern-rule false positive; verify parsing and policy |
| Redirects to external partner registered legitimately | Not automatically a flaw; verify policy and context |
| Scanner saw `200` login page due to expired session | **Post-login redirect unverified** |
| ZAP alerted on suspicious string in `Location`, yet browser won't follow or route removed | Needs verification or justified FP depending on cause |
| Lab user alters `next` steering browser to out-of-allowlist receiver post-login | **Confirmed open redirect** in tested scope |
| Scanner failed to crawl redirect path | **Coverage gap/scan failure**, not confirmed 0 findings |

Never call a finding FP merely because it is **hard to reproduce**. Check sessions, MFA, caching, browser redirect behavior, `Location`, proxies, builds, and scope. Without permission to test a branch, **untested/needs verification** beats guessing.

### 21.3. Prioritizing severity

No single severity fits every open redirect. Evaluate:

- Is the target selectable **before or after login**, and are users routed through a trusted app domain?
- Does the redirect sit in an **email/password-reset/SSO flow**, public link, or internal tool?
- Does sensitive data actually appear in the URL, headers, or body following the redirect?
- Is there an external-destination interstitial/warning?
- Exposure frequency, affected roles, and realistic abuse conditions?
- Is redirecting intended per contract or a policy violation?

**Never run real phishing to "prove severity."** A team-owned lab receiver and test data suffice to prove destination control.

## 22. Verifying fixes and preventing regressions

A fix is complete when:

1. **Valid routes still work:** `/orders`, `/profile`, and approved partners if applicable.
2. **Unapproved external targets are blocked or replaced with safe defaults.**
3. **Source code no longer feeds free-form URL parameters into redirect sinks**, or enforces tested policy guards.
4. **Login/logout/SSO complete with proper state**, preserving CSRF/state/nonce and authorization.
5. **Both HTTP responses and browser navigation are tested** if both server-side and client-side logic exist.
6. **Proxies and canonicalization** behave consistently across relevant environments.
7. **Negative tests produce evidence**, rather than alerts disappearing because endpoints fell out of scan scope.
8. **Zero credentials/logs leak** while collecting evidence, and test accounts are revoked/cleaned up.

```mermaid
flowchart TD
    A["Open redirect alert / suspicion"] --> B["Identify route and destination policy"]
    B --> C["Control + negative tests in lab"]
    C --> D{"Destination exceeds policy?"}
    D -->|No| E["Triage FP / needs verification"]
    D -->|Yes| F["Fix: mapping/allowlist & guard"]
    F --> G["SAST rule regression"]
    G --> H["DAST response + browser regression"]
    H --> I["Coverage, evidence & close finding"]
```

## 23. Integrating SAST and DAST into CI/CD

An effective DevSecOps program pairs **static scanning**, **controlled integration tests**, and **scoped DAST**, rather than relying purely on heuristic alerts.

| Stage | Activities | Pass criteria |
| --- | --- | --- |
| **PR: static analysis** | Semgrep/CodeQL inspect redirect sinks and request data | Rules valid, scan finishes; new findings triaged |
| **PR: unit tests** | Route ID mapping, allowlist policy, URL parsing, redirect status | Valid accepted, invalid cleanly blocked |
| **PR: auth integration** | Login/logout/OIDC/SAML callbacks against lab IdP | State/PKCE/nonce and post-login destinations match contract |
| **Staging: DAST** | ZAP and test clients inspect `Location`/browser routes | Hosts in scope, sessions valid, never follow external hosts |
| **Reporting** | SARIF/JSON, evidence, roles, and coverage | No secrets; TP/FP/scan failures distinguished |
| **Release gate** | Block per policy on confirmed regressions | Never equate 0 findings with skipped scanner |

Conceptual **policy logic** example (not a directly executable CI/ZAP file):

~~~yaml
open_redirect_checks:
  preflight:
    - verify_approved_staging_target
    - verify_lab_receiver_and_no_external_follow
    - verify_test_identity_if_login_required
  sast:
    - scan_redirect_sources_and_sinks
    - check_scan_health_and_coverage
  integration:
    - verify_internal_route_ids
    - verify_partner_allowlist_if_any
    - reject_unapproved_external_destination
    - verify_login_redirect_state
  dast:
    - inspect_location_without_following
    - run_browser_check_only_within_approved_hosts
    - collect_redacted_evidence
  gate:
    - fail_on_confirmed_policy_violation
    - fail_on_incomplete_required_checks
    - route_heuristic_alerts_to_triage
~~~

**YAML-described policy does not enforce itself**: configure allowlists in the CI runner, browser/ZAP, gateway, and test harness. Never let runners automatically follow `Location` onto the public Internet when staging emits unexpected redirects. Always record **tool versions, rulepacks, build commit, accounts/roles, routes tested, and skipped cases**.

## 24. Practical lab: verifying navigation targets in a lab

### 24.1. Context

A team-owned lab app exposes:

~~~text
GET /continue?page=orders
GET /continue?page=profile
GET /continue?page=home
GET /login?next=/orders
GET /partner?partnerId=docs
~~~

**Assumed contract:**

- **`/continue`** accepts only route IDs to internal paths.
- **`/login`** returns only to in-app routes after valid authentication.
- **`/partner`** navigates only to destinations registered under `partnerId`.
- **`receiver.lab.example.test`** is team-owned and serves solely as a harmless test target with **no login forms or data collection**.
- Zero real emails, payments, or users exist.

### 24.2. Execution steps

1. **Inventory:** methods, routes, inputs, sources, sinks, destination policies, auth requirements, and owners.
2. **Trace source-to-sink:** from **`page`/`next`/`partnerId`** through controllers/services to `Location` or JS navigation.
3. **Run controls:** verify `/continue?page=orders` returns an internal `Location` via `curl` or a non-following client.
4. **Run negative cases:** pass an authorized lab receiver URL where only a route ID belongs; record initial response and origin.
5. **Test login branches:** using approved test accounts and test MFA, confirm identity post-login before checking redirects; never active-scan IdPs.
6. **Test client-side:** open SPA in lab browser, verifying no JavaScript steers users outside policy hosts.
7. **Fix code:** replace raw URLs with route-ID mapping; for external partners, use server-managed partner maps.
8. **Write regression tests:** at least two positive and three negative; log expected vs. observed destinations.
9. **Run SAST:** configure Semgrep/CodeQL for the stack, noting blind spots like custom redirect wrappers.
10. **Summarize:** classify TP/FP/needs verification, impact, and coverage; redact all sessions/tokens.

### 24.3. Acceptance checklist

| Criterion | Required evidence |
| --- | --- |
| Valid scope | App/receiver hosts, roles, goals, and test authorization |
| Boundary model | Input → guard → redirect sink diagram |
| HTTP evidence | Sanitized requests, statuses, and raw `Location` |
| Browser evidence | Final origin when browser testing is authorized |
| Controls | Valid route IDs and external target input |
| Accurate policy | Clear definition of permitted routes/partners |
| Fix | Route mapping or proper destination validation |
| Regression | Positive/negative tests and build version |
| SAST/DAST | Rules/queries, findings, scope limits, and scan health |
| Safety | No phishing, no token exposure, never follow unauthorized hosts |

## 25. Misconceptions to avoid

| Misconception | Accurate understanding |
| --- | --- |
| "Every 302 to another domain is a bug." | Redirecting to external domains may be an approved feature. |
| "Requiring URLs to start with `/` is safe." | Network-path **`//host`** switches origin; parser/encoding nuances remain. |
| "`startsWith(goodDomain)` equals origin allowlist." | Prefix checks differ from validating scheme, host, and port post-parsing. |
| "No `Location` means no open redirect." | JavaScript, routers, or meta refresh can still redirect clients. |
| "Valid login means any `returnUrl` is safe." | MFA/SSO do not replace destination validation or authorization. |
| "OAuth `state`/`PKCE` fixes all `redirect_uri` bugs." | They protect different stages; callback validation must still hold. |
| "Redirects automatically leak tokens/cookies." | Must verify what data actually travels per client/flow. |
| "`Host` header present means host poisoning confirmed." | Must observe impact on generated URLs/sensitive decisions violating policy. |
| "Semgrep flagging `sendRedirect` proves a bug." | Could be constant or allowlisted; inspect full path. |
| "ZAP 0 alerts means all redirects were tested." | Auth, SPA routes, or rules may be missing; measure real coverage. |

## 26. Self-assessment questions

**Question 1.** If **`GET /continue?page=orders`** returns `Location: /orders`, is that an open redirect?

**Question 2.** Why is accepting any URL starting with a slash insufficient to guarantee same-origin?

**Question 3.** A login page returns HTTP 200 with **`window.location.assign(next)`**. Why might DAST checking only `Location` headers miss it?

**Question 4.** An app redirects to a registered partner site via `partnerId`. Is that automatically a flaw?

**Question 5.** Why don't **`state`**, **`nonce`**, and **`PKCE`** replace `redirect_uri` validation in OAuth/OIDC?

**Question 6.** After changing `Host` in a lab request, the server puts that host into a synthetic password-reset email link. What may you conclude and not conclude?

**Question 7.** When testing `307`/`308`, what should you watch for regarding HTTP method and body?

**Question 8.** An SAST finding traces a request param to **`sendRedirect`** through a wrapper named `safeRedirect`. Can you trust it as a sanitizer by name?

**Question 9.** ZAP found nothing because the test account never finished MFA and post-login endpoints never ran. What is the conclusion?

**Question 10.** A test client auto-followed a redirect to an out-of-scope host. What is a safer design?

**Question 11.** Why is **`Location` pointing to a lab host** proof of destination control yet not proof of account takeover?

**Question 12.** Which solution is usually simpler and more reliable for "return after login": client-entered URLs or server route IDs?

### Answer hints

1. No. It is legitimate internal navigation if the route is permitted; check whether inputs can pick external targets.
2. Network-path references starting with `//` can alter authority/host; encoding and parser mismatches also need handling.
3. Client-side JS can update `location` without any server `3xx`; browser tests and JS SAST are required.
4. No. Registered external targets can be contract features; verify registry integrity and access controls.
5. Those mechanisms bind/protect other parts of the flow; `redirect_uri` must still match registered URIs/policy.
6. Indicates **host header manipulation / wrong-origin link generation** in the lab; cannot claim real token theft or production exploitation.
7. These statuses preserve method/body per HTTP semantics; clients may forward request payloads, requiring strict origin control and lab-only testing.
8. No. Inspect the implementation to verify exact origin/route validation per policy.
9. Record **untested/coverage gap**—never treat zero alerts as safe.
10. Set **`allow_redirects=False`**, inspect raw `Location`, verify origin before allowing clients/browsers to follow, and block egress outside allowlists.
11. It proves target control under test conditions, not that users submit secrets or sensitive data leaked.
12. Server-mapped route IDs pointing to fixed paths; removes client control over hostnames/schemes and simplifies regressions.

**Takeaway:** to test **open redirects and navigation manipulation**, trace **source → target decision → redirect/navigation sink → final origin**, compare against **permitted policy**, and verify with controlled lab requests. Prefer **server-side route mapping or exact origin allowlists** over variable names, string prefixes, or `3xx` status codes alone. Combine **Semgrep/CodeQL** with **scoped ZAP and browser tests**, documenting TP/FP, scope, impact, and untested branches before promoting findings into CI/CD.
