# Open Redirect

> **Chapter:** Navigation  
> **Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — Application Security / Browser Security

An **open redirect** (sometimes called an *unvalidated redirect*) occurs when an application allows user-supplied or untrusted input to determine a redirect destination without validating that destination against an appropriate policy. A URL that appears to belong to a trusted website can direct the browser to another website controlled by an attacker.

In browser security, open redirects sit at the intersection of **navigation**, **origin**, **cookies**, and **web applications**. Browsers routinely allow users to navigate to other origins; this is a legitimate feature of the web, so Same-Origin Policy (SOP), CORS, SameSite cookies, or security headers do not automatically fix application bugs that choose the wrong navigation target. This lesson focuses on the mechanism, real-world risks, fixing the decision point where URLs are chosen, and verifying fixes in a test environment.

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **server-side redirects** from **client-side navigation/redirects**, and identify untrusted inputs used to select destinations.
2. Explain why open redirects can facilitate **phishing**, abuse of login/authorization flows, and data leakage in poorly designed flows.
3. Recognize easily bypassed URL checks: prefix string matching, domain checks using `includes`, misinterpreting `@`, `//`-prefixed URLs, normalization discrepancies, and repeated decoding.
4. Select defenses by priority: **fixed IDs/routes**, internal path restrictions, or exact allowlists when external redirects are unavoidable.
5. Explain the roles and limits of SOP, CORS, CSP, Trusted Types, `SameSite` cookies, and `Referrer-Policy` regarding open redirects.
6. Verify `Location`, navigation destinations, and HTTP behavior using DevTools, `curl`, and safe test cases.

## 2. What Is a Redirect in the Navigation Mechanism?

**Navigation** is the process by which a browser or browsing context loads a new document. A redirect is a mechanism causing a browser or HTTP client to transition from an initial URL to another URL. Legitimate redirects occur when returning to a previous page after login, updating old paths to new ones, upgrading HTTP to HTTPS, or sending users to a designated payment provider.

### 2.1. Server-Side Redirects

A server can return a `3xx` status code and a `Location` header:

```http
GET /old-page HTTP/1.1
Host: app.example.test

HTTP/1.1 302 Found
Location: /new-page
```

The browser reads the response and issues a subsequent request to `Location` per the corresponding redirect rules. The `Location` value can be a relative path or an absolute URL:

```http
Location: /dashboard
Location: https://docs.example.test/guide
```

| Status | Common Meaning | HTTP Method Notes |
| --- | --- | --- |
| `301 Moved Permanently` | Permanent new location | Some clients may change POST to GET when following the redirect; the result may be cached |
| `302 Found` | Temporary redirect | Browsers typically switch POST to GET; do not rely on 302 to preserve the method |
| `303 See Other` | Directs the client to fetch the new URL, usually with GET | Suitable for the **POST → redirect → GET** pattern after form handling |
| `307 Temporary Redirect` | Temporary redirect preserving the method | Preserves method and body; dangerous if the target is attacker-chosen |
| `308 Permanent Redirect` | Permanent redirect preserving the method | Preserves method and body; may be cached |

Specifically, if an endpoint receives a POST containing sensitive data and returns `307/308` to an untrusted external URL, the client may **re-send the method and request body** to the new destination. Cookies from the original site do not automatically transfer to an attacker's domain because cookies follow their own scoping rules, yet the body and any client-forwarded headers still require scrutiny. Do not treat temporary redirects and method-preserving redirects as interchangeable.

### 2.2. Client-Side Navigation

JavaScript can initiate navigation directly:

```js
window.location.assign("/dashboard");
window.location.replace("/login");
```

Other mechanisms include `<a href="...">` links, forms, `meta refresh`, the `Refresh` header, and single-page application routers. If an application reads `next`/`returnUrl`/`redirect` directly from the URL and passes it into a navigation operation, the vulnerability can exist entirely on the **client** even when the server never returns an HTTP `3xx`.

### 2.3. General Flow

```mermaid
flowchart TD
    A["User opens URL on trusted app"] --> B["App reads next/returnUrl/target"]
    B --> C{"Is target validated against policy?"}
    C -->|"Yes"| D["Navigate only to permitted target"]
    C -->|"No"| E["Third-party URL is used directly"]
    E --> F["Browser navigates to arbitrary origin"]
```

The security issue lies in the application's **destination selection decision**, not in the browser supporting redirects.

## 3. How Does an Open Redirect Arise?

Suppose a website provides a forwarding feature:

```text
https://app.example.test/go?next=/help
```

A developer writes the following endpoint (an **intentionally insecure** example):

```js
// VULNERABLE EXAMPLE: never use directly in production.
app.get("/go", (req, res) => {
  res.redirect(302, req.query.next || "/");
});
```

An attacker can craft a link bearing the legitimate application hostname:

```text
https://app.example.test/go?next=https%3A%2F%2Flogin.attacker.test%2F
```

The user sees `app.example.test`, clicks it, receives a `302` response with `Location: https://login.attacker.test/`, and the browser navigates to another website. The post-redirect site may mimic a login page. **An open redirect does not steal passwords by itself**; risk arises when users are convinced to enter data at the spoofed destination or when another flow inadvertently forwards sensitive data across the redirect.

The following client-side code suffers from the same root flaw:

```js
// VULNERABLE EXAMPLE: unvalidated next value.
const next = new URLSearchParams(location.search).get("next");
if (next) window.location.assign(next);
```

Untrusted input can originate from query parameters, fragments, forms, cookies, `postMessage`, storage, API data, or third-party-managed configuration. Trace **data source → processing → navigation operation**.

## 4. Real-World Impact and Limits of the Vulnerability

| Scenario | How Open Redirect Contributes | Conditions/Limits |
| --- | --- | --- |
| **Phishing** | Uses a trusted hostname as an intermediary link to a spoofed page | The user must still take action on the target page; does not mean the original app leaked data |
| **URL reputation abuse** | Bypasses filters that only inspect the first hostname in a link | Effectiveness varies by tool, filter, and whether it follows redirect chains |
| **OAuth/OIDC and login flows** | Sends the browser to an unexpected place during callback or `returnUrl` | Severity depends on `redirect_uri` validation, code/token forwarding, and session controls |
| **Information leakage** | Target URL, query, or fragment may be constructed improperly, carrying codes/tokens/data | Only occurs if the actual flow forwards data; `Referrer-Policy` and browser URL handling affect outcomes |
| **Redirect method/body** | With `307/308`, the request body can be forwarded to an external target | Requires a data-bearing request and a client that follows the redirect |
| **Redirect chains** | An open redirect on an intermediate host bridges across multiple sites | Earlier validation does not guarantee downstream hops are safe |

Do not equate every open redirect with **account takeover** or **XSS**. Severity depends on whether the endpoint sits in a sensitive flow, carries secrets, serves as an OAuth target, forwards data, or simply alters where a user is led.

## 5. Open Redirects in Login and OAuth/OIDC

Applications often want to return users to their previous page after signing in:

```text
/login?returnUrl=/orders
```

If the app redirects to an arbitrary `returnUrl` after login, it introduces an open redirect directly inside a flow users inherently trust. In OAuth/OIDC, the issue can be more severe because the flow involves **authorization codes, tokens, `state`, sessions**, and the identity provider's allowed `redirect_uri` list.

Conceptual model:

```mermaid
sequenceDiagram
    actor U as User
    participant I as Identity Provider
    participant A as App callback
    participant X as External site
    U->>I: Initiate login
    I->>A: Redirect to registered callback
    A->>A: Process code/state and session
    alt callback validates returnUrl
      A-->>U: Redirect to permitted route
    else callback trusts arbitrary URL
      A-->>X: Redirect via untrusted returnUrl
    end
```

A secure callback must **verify `state`**, handle the authorization code properly (typically with **PKCE**), and select the return page from server-controlled choices. The identity provider must register and match `redirect_uri` strictly without arbitrary wildcards. Never place `code`, access tokens, ID tokens, session tokens, or sensitive data into URLs forwarded elsewhere.

**Distinguish two risks:** an open redirect at `/go` does not by itself leak an OAuth code. Leakage only occurs when that redirect path actually interacts with an authorization flow, misconfigured callback/redirect URI, or improperly constructed sensitive data. Inspect the entire redirect chain and where codes/tokens appear rather than extrapolating solely from the existence of a `next` parameter.

A practical design is to store the **return destination as a route ID** or validated internal path in session-bound state; never blindly trust a `returnUrl` supplied directly on the callback request.

## 6. Why String-Based URL Checks Usually Fail

A URL is not a simple domain string. Browsers apply parsing rules for scheme, authority, host, port, percent-encoding, special characters, and relative URLs. The following inputs routinely fool naive validation code.

| Input Value | Risk with Naive Validation | What to Check |
| --- | --- | --- |
| `https://app.example.test.evil.test/` | `startsWith("https://app.example.test")` evaluates true | Actual host is `app.example.test.evil.test` |
| `https://app.example.test@evil.test/path` | The part before `@` looks like the legitimate domain | Actual host is `evil.test`; the part before `@` is userinfo |
| `//evil.test/path` | Mistaken for a `/`-prefixed path | *Scheme-relative* URL can lead to a different host |
| `https://evil.test/?to=app.example.test` | `includes("app.example.test")` evaluates true | Host is still `evil.test` |
| `/\\evil.test/path` | Backslashes `\\` may be interpreted differently across parsers or intermediaries | Reject non-standard paths and inspect the parsed URL |
| `%2F%2Fevil.test` | Multiple decoding passes can turn the string into `//evil.test` | Do not repeatedly decode or concatenate before redirecting |
| `javascript:...` or `data:...` | Data flows directly into client navigation sinks | Disallow arbitrary schemes; some sinks introduce script injection risks |
| `https://trusted.test:444/` | Checking only hostname misses unexpected ports | Compare origin or port per policy, not just hostname |
| Unicode/IDN domains | Display string and canonical form differ | Use a standard URL parser, inspect normalized hostname and allowlist |

> **Context warning:** Each string above is a **test input**, not guaranteed to bypass every framework or browser automatically. What must be verified is **what final URL the browser/client resolves**, after all application decoding and normalization steps.

Typical buggy examples:

```js
// WRONG: a spoofed domain can start with this prefix.
if (next.startsWith("https://app.example.test")) {
  res.redirect(next);
}

// WRONG: a valid hostname can appear in query, path, or userinfo.
if (next.includes("app.example.test")) {
  res.redirect(next);
}
```

Even when an initial URL passes validation, an **allowed intermediate target** that itself has an open redirect can still bounce users externally. Defenses must cover both permitted routes and downstream redirect endpoints within the system.

## 7. Remediation Principle: Do Not Grant Arbitrary URL Choice

The easiest approach to control is **not accepting full URLs at all**. Instead, accept a **destination key** from a finite set, or select the target route from server state.

Express example:

```js
import express from "express";

const app = express();
const routes = Object.freeze({
  home: "/home",
  orders: "/orders",
  profile: "/profile",
});

app.get("/go", (req, res) => {
  const key = req.query.to;
  const destination =
    typeof key === "string" && Object.hasOwn(routes, key)
      ? routes[key]
      : routes.home;

  return res.redirect(303, destination);
});
```

Valid requests now look like:

```text
/go?to=orders    → /orders
/go?to=profile   → /profile
/go?to=unknown   → /home
/go?to=https://evil.test/ → /home
```

Advantage: the input never directly supplies arbitrary schemes, hosts, or paths. When adding pages, developers review and add routes to the map. `303` fits when intending to transition to a GET page; on a GET endpoint, it also yields GET. However, status selection should match the endpoint's actual HTTP semantics.

**Note:** If a route in the map itself redirects via an unchecked `next`, an open redirect chain can still exist. Include only **final destinations or controlled navigation flows** in the map.

## 8. When Internal Paths Must Be Permitted

Many products have too many routes to assign an ID to every page. You can accept an **internal path** rather than an absolute URL, but validation is still required because `//host` is a scheme-relative URL, and backslashes `\\` or multiple decoding passes can produce unexpected interpretations.

Safer workflow:

1. Constrain data type, length, and allowed characters on input.
2. Accept only paths starting with a **single** `/`, rejecting `//`, backslashes, control characters, and ambiguous forms.
3. Parse against a fixed base URL using a standard URL parser; confirm the resulting `origin` matches the application's origin.
4. Further validate **allowed routes/paths** and downstream redirect behavior. Otherwise, fall back to a fixed default.
5. Do not decode again after validation before handing the result to another redirect helper.

Node.js illustration:

```js
const BASE = new URL("https://app.example.test");
const allowedPaths = new Set(["/home", "/orders", "/profile"]);

function safeInternalDestination(input) {
  const fallback = "/home";
  if (typeof input !== "string" || input.length > 2048) return fallback;

  // Accept only explicit root-relative paths, not scheme-relative URLs.
  if (!input.startsWith("/") || input.startsWith("//")) return fallback;
  if (/[\\\\\u0000-\u001F\u007F]/.test(input)) return fallback;

  try {
    const target = new URL(input, BASE);
    if (target.origin !== BASE.origin) return fallback;
    if (!allowedPaths.has(target.pathname)) return fallback;
    return `${target.pathname}${target.search}${target.hash}`;
  } catch {
    return fallback;
  }
}
```

This snippet illustrates handling **internal URL paths** in an app with three allowed routes. In real systems, also test routing, encoding, sensitive queries, reverse proxy configuration, `basePath`, trailing slashes, and redirect library behavior. If you only need fixed post-login destinations, the **route ID** solution in Section 7 is simpler with fewer edge cases.

## 9. When Redirecting to External Websites Is Unavoidable

Some flows—such as redirecting to a payment processor or approved partner—require cross-origin destinations. Define an **exact allowlist**: HTTPS scheme, permitted origins, and, if needed, permitted paths.

```js
const allowedOrigins = new Set([
  "https://checkout.partner.example",
  "https://accounts.partner.example",
]);

const allowedPaths = new Set(["/start", "/continue"]);

function safeExternalDestination(input) {
  if (typeof input !== "string" || input.length > 2048) return null;
  if (/[\\\\\u0000-\u001F\u007F]/.test(input)) return null;

  try {
    const target = new URL(input); // Requires an absolute URL.
    if (target.protocol !== "https:") return null;
    if (target.username || target.password) return null;
    if (!allowedOrigins.has(target.origin)) return null;
    if (!allowedPaths.has(target.pathname)) return null;
    return target.href;
  } catch {
    return null;
  }
}
```

For partner redirects, a **server-maintained fixed list** is usually preferable to accepting a URL from the client and filtering it. If a partner uses multiple dynamic hostnames, maintain an approval process for hostnames/identities; never allow all subdomains via `hostname.endsWith("partner.example")` without verifying dot boundaries, subdomain ownership, and subdomain takeover risks.

Additional rules:

- **Do not trust `Referer`, `Host`, `X-Forwarded-Host`, or client-supplied HTTP headers** as proof a URL is safe. When building redirects from a base URL, rely on trusted, validated server or proxy configuration.
- Reject `http:`, `javascript:`, `data:`, or unneeded schemes.
- Avoid `301/308` for uncertain dynamic redirects due to permanence and caching; avoid `307/308` forwarding request bodies cross-domain unless intentional and data-safe.
- Never place access tokens, session IDs, auth codes, or personal data in external URL query strings.
- You may show a **“You are leaving this website”** confirmation screen for external targets; this is a user-transparency layer, **not a substitute for validation**.

## 10. Client-Side Defenses for Page Navigation Flows

Even when redirects are purely JavaScript-driven, input sources must still be treated as untrusted. The simplest pattern is selecting routes from a lookup map:

```js
const routeMap = new Map([
  ["home", "/home"],
  ["settings", "/settings"],
  ["orders", "/orders"],
]);

const params = new URLSearchParams(window.location.search);
const targetKey = params.get("next");
const destination = routeMap.get(targetKey) ?? "/home";
window.location.assign(destination);
```

If the client receives messages from an iframe or another window, verify **`event.origin` and data structure**, then allow only predefined destinations. Never assign `event.data.url` directly to `location.href`.

Some APIs or frameworks apply custom URL parsing/escaping, so do not conclude “the framework router prevents open redirects” without checking absolute URLs, protocol-relative URLs, escaping, and where the component actually triggers navigation.

**Client-side open redirects and DOM-based XSS can overlap** when an untrusted URL reaches a sink allowing script-executing schemes or dynamic HTML. Validating URL schemes and sinks is necessary; CSP and Trusted Types can mitigate certain attack paths but do not replace safe target selection.

## 11. Do SOP, CORS, Cookies, or CSP Block Open Redirects?

Open redirects are often misunderstood as “the browser ought to block redirecting to another website.” However, **top-level navigation** to another origin is normal web behavior.

| Mechanism | Primary Function | Role Regarding Open Redirects |
| --- | --- | --- |
| **SOP** | Restricts scripts from reading cross-origin resources/DOM | Does not stop the browser from navigating from one page to another origin |
| **CORS** | Determines which origins may read cross-origin responses via JavaScript | Not an allowlist for top-level navigation; `fetch` redirects have separate CORS rules, which do not fix app-chosen redirect targets |
| **`SameSite` cookies** | Restricts sending cookies based on request site context | Does not forbid redirects; cookies of the original site do not automatically transfer to another domain |
| **CSP** | Restricts resource sources, script execution, frames, and supported behaviors | CSP does not replace server-side redirect validation; navigation-control support varies across browsers |
| **Trusted Types** | Reduces risk at supported DOM injection sinks | Not an allowlist of allowed redirect hostnames/URLs |
| **`Referrer-Policy`** | Limits source URL details sent via `Referer` | Reduces some referrer leakage, does not prevent application-chosen target URLs |
| **`frame-ancestors`, `X-Frame-Options`** | Restricts framing to help prevent clickjacking | Does not block top-level page redirects |
| **HTTPS/HSTS** | Protects transport and enforces HTTPS on policy-covered hosts | Does not verify whether a redirect target belongs to a trusted partner |

Regarding `Referrer-Policy`, `Referer` transmission depends on the policy, scheme, and request type. Do not assert that **every** redirect leaks full query strings or tokens to subsequent sites. Good policy is **never putting secrets in redirectable URLs** and never relying on the browser to hide everything automatically.

**CSRF** vulnerabilities are likewise not fixed merely by locking down CORS or blocking open redirects. The server must still authenticate, authorize, and protect state-changing operations with CSRF tokens/origin checks. An open redirect may serve as one link in another attack chain, but causal links and specific conditions must be verified.

## 12. Process for Auditing an Application with Redirect Parameters

When reviewing source code or testing, start from **all redirect/navigation sinks** and trace backward to the URL source.

| Area to Review | Specific Question | Risk Indicator |
| --- | --- | --- |
| HTTP redirects | Where is `Location` constructed? | `req.query.next`, `returnUrl`, `redirect_uri` used directly |
| Client navigation | What data is assigned to `window.location`, links, or routers? | Unvalidated query string, `postMessage`, localStorage, or API data |
| HTTP method | Does the response return `302`, `303`, `307`, or `308`? | Method/body-preserving redirect to external URL |
| URL parser | How does the app check scheme/hostname? | Ad-hoc `startsWith`, `includes`, `split(".")` |
| Allowlist | Are destinations allowed by ID, origin, or prefix? | Host wildcards, all subdomains, userinfo, unexpected ports |
| Redirect chain | Can an allowed target itself redirect onward? | Passing through a second `/go` or `/out` to an external host |
| Authentication/OAuth | How are `state`, `redirect_uri`, `returnUrl` bound? | Secrets or codes/tokens passed through redirects, session-unbound callbacks |
| Logging/monitoring | Are abnormal redirects detected? | Logging only the initial URL while ignoring `Location` or redirect chains |

Not every application needs external redirects. A conservative default is **fixed internal routes**; expand destination capabilities only when there is a clear business requirement and matching validation controls.

## 13. Lab Verification Exercises

Use only local machines or test websites you are authorized to administer. Domains like `example.test` and `attacker.test` below are illustrative only. Never capture real user credentials, tokens, or data.

### Lab A — Observing an HTTP Open Redirect

1. Create a `/go` lab endpoint using the **insecure** snippet from Section 3.
2. Send a request:

```bash
curl -i "http://localhost:3000/go?next=https%3A%2F%2Fattacker.test%2Fdemo"
```

3. Observe the status code and `Location` header. You do not need `curl` to follow redirects automatically to confirm the server issued the redirect instruction.
4. Replace the code with the route ID table from Section 7; retry with the same input.

**Expected:** The vulnerable version returns `Location` pointing to the external hostname; the fixed version falls back to the default route or returns an error. Draw conclusions only from the actual `Location` header, not just the input URL.

### Lab B — Inspecting the Navigation Chain in DevTools

In the browser, open **DevTools → Network**, enable **Preserve log**, and visit the lab endpoint. Observe each `3xx` status, `Location` header, and final document request in order. Compare the domain in the address bar at the start and upon completion.

**Expected:** A trusted origin may appear in the initial URL, while the final destination is a different origin. Do not confuse this with a `fetch` request whose response reading was blocked by CORS; **navigation** follows different rules.

### Lab C — Testing the URL Parser

Run the following in the DevTools Console or a trusted JavaScript environment:

```js
const inputs = [
  "https://app.example.test.evil.test/path",
  "https://app.example.test@evil.test/path",
  "//evil.test/path",
  "/dashboard",
  "https://app.example.test:444/path",
];

console.table(inputs.map((input) => {
  const url = new URL(input, "https://app.example.test");
  return {
    input,
    href: url.href,
    protocol: url.protocol,
    hostname: url.hostname,
    origin: url.origin,
  };
}));
```

**Expected:** Inspecting `.hostname` and `.origin` explains why prefix string checks are unreliable. Note that `//evil.test` resolves to a different host when resolved against an HTTPS base.

### Lab D — Testing Edge Cases After Fixing

On the **fixed** endpoint, prepare a request matrix and compare against expected results:

| Input | Expected with Route ID Table from Section 7 |
| --- | --- |
| `to=home` | Goes to `/home` |
| `to=orders` | Goes to `/orders` |
| `to=https://attacker.test` | Falls back to `/home` |
| `to=//attacker.test` | Falls back to `/home` |
| `to=__proto__` | Falls back to `/home` |
| Missing `to` | Falls back to `/home` |
| `to=orders&to=profile` | Falls back if the framework parses it into a non-string value; verify actual behavior |

The goal is not merely confirming “external URLs are blocked,” but also verifying that **valid routes still work**, **ambiguous inputs do not slip through**, and no other unrestricted redirect branch remains.

### Lab E — Methods and Redirects

In the lab, create a POST endpoint returning `303` and a POST endpoint returning `307` pointing to **another collector endpoint you control**. Send a POST with dummy non-sensitive data and observe the method/body of the follow-up request.

**Expected:** `303` typically produces a GET, whereas `307` preserves POST and the body. This test illustrates why `307/308` must not be used with untrusted targets. Never test using real tokens or personal data.

## 14. Open Redirect Defense Checklist

- [ ] Inventory all places returning `Location`, assigning `window.location`, triggering router navigation, or reading `returnUrl`/`next`.
- [ ] Accept only **route keys** or server-determined destinations when flows do not require arbitrary URLs.
- [ ] If using internal URLs, validate the parsed URL, origin, and target route; reject `//`, abnormal characters, and repeated decoding.
- [ ] If external redirects are needed, use an exact allowlist of HTTPS origins and paths, and verify who controls the hostname.
- [ ] Never use string prefixes/substrings to prove a URL belongs to a trusted domain.
- [ ] Never pass tokens, authorization codes, session IDs, or sensitive data into external URLs.
- [ ] Audit redirect chains and login/OAuth flows; protect `state`, PKCE, and corresponding callback configurations.
- [ ] Choose semantically accurate redirect status codes; be cautious with `307/308` method/body preservation.
- [ ] Verify using `Location` headers, actual browser destinations, and negative test cases in the lab.
- [ ] Never cite SOP, CORS, CSP, or SameSite as proof that redirects are safe.

## 15. Self-Check Questions

1. Why can `https://app.example.test/go?next=...` be used for phishing even though the initial hostname is legitimate?
2. When a response includes `Location`, what determines where the browser sends the next request?
3. How do `302`, `303`, and `307` differ for POST requests? Which case risks forwarding the request body?
4. Why is `next.startsWith("https://app.example.test")` insufficient to prove a redirect target belongs to a trusted origin?
5. What is the main difference between a **route ID** lookup table and a full URL allowlist?
6. What do SOP and CORS protect, and why do they not forbid top-level navigation to another website?
7. In an OAuth flow, under what conditions does an open redirect affect authorization codes or sensitive data? Why can that not be concluded from an isolated `/go` endpoint alone?
8. When testing for this vulnerability, what should you observe in Network to distinguish the initial URL from the final destination?

## 16. Conclusion

**An open redirect is a navigation target validation flaw.** Browsers follow redirects per valid protocol or JavaScript requests, but cannot know on their own whether a `next` parameter pointing to an unfamiliar URL aligns with the application's business intent. Therefore, the primary fix is **validating the destination before redirecting**, preferring fixed route IDs or exact-matched parsed URL allowlists.

Browser defenses such as SOP, CORS, SameSite cookies, CSP, Trusted Types, and security headers remain necessary for XSS, CSRF, clickjacking, and resource isolation, yet they operate on **different boundaries**. Audit the entire navigation chain, protect authentication/authorization flows, and verify results via both HTTP responses and real browser behavior.
