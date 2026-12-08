# Origin Comparison: How the Browser Determines Whether Two Contexts Share the Same Origin

## Learning Objectives

After this lesson, learners will be able to:

1. Accurately compare the origins of two HTTP(S) URLs based on normalized **scheme, host, and port**.
2. Distinguish **same-origin**, **cross-origin**, **same-site**, and **cross-site**; explain why matching hostnames or sharing a domain is not enough to conclude same-origin.
3. Recognize special cases such as `about:blank`, `data:`, `blob:`, `file:`, and iframes with `sandbox`, where URL string comparison alone is insufficient.
4. Connect origin comparison results to the **Same-Origin Policy (SOP)**, **CORS**, DOM, storage, cookies, `postMessage`, CSRF, and certain security headers.
5. Write and test safe origin comparison code; identify flawed checks using `includes`, `startsWith`, `endsWith`, or trusting the string `"null"`.

> **Scope:** This lesson belongs to the **Origin** chapter of the **Application Security / Browser Security** module, grounded in modern browser URL handling and security policies. Address examples in the `.test` zone are purely illustrative, not public servers. The ultimate goal is to accurately delineate permissions among the browser, origin, cookies, and web applications when defending against XSS, CSRF, clickjacking, and CORS misconfigurations.

## 1. What Does "Same-Origin" Mean?

For standard HTTP(S) URLs, the origin is a tuple:

```text
origin = (scheme, host, port)

https://shop.example.test:8443/catalog?sort=price#section
  └─scheme─┘ └──────host──────┘ └port┘
```

- **Scheme**: URL protocol, typically `http` or `https`. Two URLs with different schemes have different origins, even if the hostname and port match.
- **Host**: domain name or IP address after normalization by the URL parser. Host includes subdomains; `app.example.test` and `api.example.test` are two different hosts.
- **Port**: effective port. The default port for HTTP is **80**, and for HTTPS is **443**; specifying the default port explicitly or omitting it yields the same origin.

**Origin comparison** answers the question: *Do two documents or resources belong to the same web privilege boundary?* In the HTTP(S) case, they are **same-origin** when all three components match after normalization; otherwise they are **cross-origin**.

**Not part of the origin:** path (`/account`), query (`?tab=orders`), fragment (`#details`), userinfo in the URL, and DNS/TLS state. Two hostnames resolving to the same IP **can still have different origins**.

Example:

```text
A = https://app.example.test:443/dashboard
B = https://APP.EXAMPLE.TEST/settings?theme=dark

A.origin = https://app.example.test
B.origin = https://app.example.test
=> same-origin
```

Hostnames are case-normalized; `:443` is the default HTTPS port. Differences in path and query do not alter the origin.

### Distinguishing Origin from the Full URL

A URL locates a specific resource. An origin defines the security scope the browser assigns to a group of URLs. Thus `/profile` and `/admin` on the same origin **are not separated by the browser into two independent privilege domains**: access control between them must be enforced by the server and application.

## 2. HTTP(S) Origin Comparison Rules

The process can be visualized as follows:

```mermaid
flowchart TD
    A["Two URLs to check"] --> B["Parse and normalize URLs"]
    B --> C{"Same scheme?"}
    C -->|"No"| X["Cross-origin"]
    C -->|"Yes"| D{"Same host?"}
    D -->|"No"| X
    D -->|"Yes"| E{"Same effective port?"}
    E -->|"No"| X
    E -->|"Yes"| Y["Same-origin"]
```

This is a convenient model for **HTTP(S) with tuple origins**. The web platform's general origin algorithm also includes **opaque origins** and origin inheritance relationships, explained in Section 4.

### Component-by-Component Comparison Table

Taking `https://app.example.test/dashboard` as the base URL:

| URL Compared | Same-origin? | Deciding Component |
| --- | :---: | --- |
| `https://app.example.test/settings` | **Yes** | Differs only in path |
| `https://app.example.test/dashboard?mode=dark#top` | **Yes** | Query and fragment are not part of origin |
| `https://APP.EXAMPLE.TEST:443/a` | **Yes** | Host is normalized; HTTPS defaults to port 443 |
| `https://app.example.test:8443/a` | No | Different port |
| `http://app.example.test/a` | No | Different scheme |
| `https://api.example.test/a` | No | Different subdomain/host |
| `https://example.test/a` | No | Parent host is not identical to subdomain |
| `https://app.example.test.evil.test/a` | No | Completely different host; only shares a similar-looking prefix |
| `https://app.example.test./a` | No | Trailing dot can be preserved in the URL host; do not treat both origins as identical |
| `https://user@app.example.test/a` | **Yes** | Userinfo is not part of origin |
| `https://127.0.0.1:443/a` | No | IP literal differs from hostname even if both point to the same machine |

> **Note on trailing dots and DNS:** DNS may resolve `app.example.test.` and `app.example.test` to the same IP address, but comparing hosts for origin does not rely merely on identical resolution. Check with the browser's URL parser whenever special normalization cases are in doubt.

### What Does the Browser Normalize?

For HTTP(S) URLs, the `URL` API handles many details on the developer's behalf:

- **Scheme and hostname:** case-insensitive under URL rules.
- **Default ports:** `https://x.test:443` is same-origin with `https://x.test`; `http://x.test:80` is same-origin with `http://x.test`.
- **Internationalized domain names:** hosts may be normalized via IDNA/Punycode; avoid writing your own lowercase helper and comparing raw input strings.
- **IP addresses:** IP literal formats have their own normalization rules and cannot rely on naive text comparison.

The `URL.origin` output for an HTTP(S) URL reflects the **serialized** origin. For instance, `new URL("https://app.example.test:443/a").origin` returns `"https://app.example.test"`.

## 3. How Does Same-Origin Differ from Same-Site?

**Origin** is used in many JavaScript/DOM permission checks and CORS. **Site** is a broader boundary commonly used for `SameSite` cookies and many browser isolation policies. For standard HTTP(S) URLs, the **schemeful site** concept includes the scheme and the **registrable domain (eTLD+1)** per the Public Suffix List, without requiring matching subdomains or ports.

With the base URL `https://app.example.test`:

| Second URL | Same-origin | Same-site (schemeful) | Explanation |
| --- | :---: | :---: | --- |
| `https://app.example.test/a` | Yes | Yes | Same origin and same site |
| `https://api.example.test/a` | No | Yes | Different host, but both share `example.test` |
| `https://app.example.test:8443` | No | Yes | Port is part of origin, generally not part of site |
| `http://app.example.test/a` | No | No | Schemeful site distinguishes HTTP from HTTPS |
| `https://other.test/a` | No | No | Different registrable domain |

```mermaid
flowchart TB
    S["Schemeful site: https://example.test"] --> O1["Origin: https://app.example.test:443"]
    S --> O2["Origin: https://api.example.test:443"]
    S --> O3["Origin: https://app.example.test:8443"]
    O1 --> P["/profile and /dashboard<br/>same origin"]
```

Key takeaways:

- **Same-origin ⇒ typically same-site** for standard HTTP(S); **same-site ⇏ same-origin**.
- Scripts from `https://app.example.test` **cannot automatically** read the DOM of `https://api.example.test`, even if cookies are considered same-site.
- `SameSite=Lax/Strict` cookies rely on **site** context, whereas SOP relies on **origin**. Cookie policy and DOM read privileges answer two different questions.
- A registrable domain is not always simply the "last two labels." Many regions have multi-label public suffixes; use the **Public Suffix List** if your application genuinely needs site comparison.

**Common mistake:** checking `hostname.endsWith("example.test")` will mistakenly accept `notexample.test` as an allowed domain. Similarly, `origin.includes("app.example.test")` can accept a URL containing that string in userinfo, path, or a spoofed domain. When checking **origin**, compare normalized origins exactly; when checking **site**, use a library that understands the Public Suffix List.

## 4. Opaque Origins and Special URLs

Not every document has an origin in the form of a `(scheme, host, port)` tuple. Some contexts have an **opaque origin** — a distinct security identity created by the browser that cannot be equated simply by inspecting a URL's string representation.

| Case | Origin Characteristics | Comparison Consequence |
| --- | --- | --- |
| Normal HTTP(S) document | Tuple origin | Compare scheme, host, port |
| `data:text/html,...` | Typically creates a **new opaque origin** | Do not infer same-origin with the page that created the URL |
| `about:blank` created by a document | Normally **inherits the creating document's origin**, subject to constraints like sandboxing | Cannot deduce the document's real origin solely from `new URL("about:blank").origin` |
| `iframe srcdoc` | Normally inherits the embedding page's origin when not isolated by sandbox | Same-origin status depends on how the iframe was created and sandbox policy |
| `blob:` URL | Typically carries the origin of the environment that created the blob URL | Inspect the origin bound to the blob URL, not just the `blob:` prefix |
| `file:` URL | Origin behavior partly depends on browser implementation and security policies | Do not rely on `file:` to design authorization mechanisms or verify SOP |
| Iframe with `sandbox` but **without** `allow-same-origin` | Document is assigned an opaque origin | Cannot access the parent's DOM even if content originates from the same server |

### Why Does the String `"null"` Not Identify an Origin?

An opaque origin can be **serialized** to the string `"null"` in certain APIs, messages, and HTTP headers. Multiple **distinct** opaque origins can also all print as `"null"`, which **does not make them same-origin**.

For instance, two independent `data:` documents typically have separate opaque origins even though `event.origin` or display info may show the same string `"null"`.

Therefore:

- Do not use `new URL(url).origin === "null"` to let a group of documents share data access.
- Do not automatically add `Access-Control-Allow-Origin: null` to "support files or sandboxes"; attacker-controlled contexts can also have serialized origin `null`.
- When accurately evaluating DOM privileges of `about:blank` or `srcdoc`, you must know **in which context the actual document was created**, not just the address written in the `src` attribute.

## 5. Where Are Origin Comparison Results Applied?

Origin comparison is part of many mechanisms. **Not every browser feature uses the exact same boundary.**

| Surface | Typically Governing Boundary | Example |
| --- | --- | --- |
| DOM across frames/windows | **SOP: origin**, along with specific API exceptions | Page A cannot read `iframe.contentWindow.document` of Origin B |
| `fetch` and XMLHttpRequest | **CORS** to allow JavaScript to read cross-origin responses | Server B must accept Origin A if sharing data via CORS |
| `localStorage`, IndexedDB | Typically **origin**, plus storage partitioning depending on browser/context | App and API on different subdomains do not share storage by default |
| Cookies | **Domain/host, path, Secure, SameSite**, third-party/partitioning policies; **not split by port** | A host cookie can apply to multiple ports if other conditions allow |
| `postMessage` | Cross-origin channel allowed; receiver must **validate origin and sender source** | Cross-origin iframe sends message to parent |
| CSRF | Session/credential privileges and request validation; checking `Origin` can be one defense layer | State-changing requests can still occur even if JavaScript cannot read responses |
| Clickjacking | Framing policies like CSP `frame-ancestors`, `X-Frame-Options` | Prevent unauthorized origins from embedding sensitive pages |
| XSS | Malicious code executes in the **injected origin** | SOP does not stop same-origin XSS scripts from reading app data |
| Site Isolation | **Site** and Chromium process constraints | Cross-site iframes may be separated into different renderers |

### SOP and CORS: Requests Can Be Sent Without Response Reads Being Allowed

Suppose app `https://app.example.test` calls API `https://api.example.test`. The two addresses are **cross-origin**, even though they are same-site:

```js
fetch("https://api.example.test/profile", {
  credentials: "include"
});
```

If the server allows the app to read responses along with cookies, a standard CORS response needs a specifically designated origin:

```http
Access-Control-Allow-Origin: https://app.example.test
Access-Control-Allow-Credentials: true
Vary: Origin
```

This is **solely** a policy for sharing the response with JavaScript. Whether cookies are actually sent still depends on cookie conditions and browser policies. When using credentials, `Access-Control-Allow-Origin: *` **is invalid** for letting JavaScript read the response.

**CORS is not login control, API authorization, or CSRF defense**. Some cross-origin requests may already have been sent to the server before the browser blocks JavaScript from reading the result. The server must still authenticate, authorize, and validate state-changing requests.

### Cookies: Same-Site Is Not Same-Origin

Suppose two applications run at:

```text
https://app.example.test:443
https://admin.example.test:8443
```

They are cross-origin because host and port differ. However, a cookie with `Domain=example.test` can match both hosts if other attributes permit; cookies **are not partitioned by port** the way origins distinguish ports. Host-only cookies apply only to the host that set them and are not automatically shared with other subdomains. `HttpOnly` blocks JavaScript from directly reading the cookie value, but does not stop the browser from sending the cookie on qualifying requests.

**Security implication:** Do not rely on different ports or different subdomains as a self-sufficient mechanism to isolate sessions. Use narrow cookie scopes, appropriate `Secure`, `HttpOnly`, `SameSite` flags, and server-side request validation.

## 6. Safe Origin Comparison in JavaScript

### Use a URL Parser Instead of String Slicing

The snippet below handles **absolute HTTP(S) URLs** within the scope of comparing tuple origins:

```js
function areSameHttpOrigin(firstUrl, secondUrl) {
  let a;
  let b;
  try {
    a = new URL(firstUrl);
    b = new URL(secondUrl);
  } catch {
    return false; // Invalid URL
  }

  const supported = new Set(["http:", "https:"]);
  if (!supported.has(a.protocol) || !supported.has(b.protocol)) {
    return false; // Exclude opaque/special schemes from this comparison function
  }

  return a.origin === b.origin;
}

console.log(areSameHttpOrigin(
  "https://app.example.test:443/a",
  "https://APP.EXAMPLE.TEST/b"
)); // true

console.log(areSameHttpOrigin(
  "https://app.example.test",
  "https://api.example.test"
)); // false

console.log(areSameHttpOrigin(
  "https://app.example.test",
  "https://app.example.test:8443"
)); // false

console.log(areSameHttpOrigin(
  "https://app.example.test",
  "https://app.example.test.evil.test"
)); // false
```

**Limitation:** This function only compares the origins of two parsed HTTP(S) URLs. It **does not check whether a URL is safe for the server to fetch** (SSRF), does not grant data access permissions, does not replace auth/authz, and does not represent origin comparisons for special documents with inherited or opaque origins.

If you need to compare a user-supplied URL against the current page's origin, for example:

```js
function isSameOriginNavigation(input) {
  try {
    const target = new URL(input, window.location.href);
    return (target.protocol === "https:" || target.protocol === "http:") &&
      target.origin === window.location.origin;
  } catch {
    return false;
  }
}

isSameOriginNavigation("/account"); // true on an HTTP(S) page
isSameOriginNavigation("https://attacker.test/"); // false if cross-origin
```

`new URL(input, base)` accepts relative URLs; this behavior differs from `new URL(input)` which requires an absolute URL. For rules redirecting to a **specific permitted destination**, consider an allowlist or strict internal paths rather than relying solely on origin relationships.

### Easily Bypassed Check Patterns

```js
const candidate = "https://app.example.test.evil.test/login";

// WRONG: treating hostname prefix as proof of same-origin
candidate.startsWith("https://app.example.test"); // true

// WRONG: origin appearing anywhere in a URL does not prove the source
("https://evil.test/?next=https://app.example.test")
  .includes("https://app.example.test"); // true

// RIGHT for HTTP(S) same-origin check
areSameHttpOrigin(candidate, "https://app.example.test"); // false
```

Do not compare hostnames by stripping `http/https`; **scheme is a security component of an origin**. Do not consider two origins identical because DNS returns the same IP, because they share a TLS certificate, because the same company owns both domains, or because an iframe is in the same tab.

## 7. Origin Comparison in `postMessage` and CORS Configuration

### The `postMessage` Receiver Must Check Both Origin and Sending Window

Suppose `https://app.example.test` embeds an authorized widget at `https://widget.partner.test`:

```js
// Code in parent page
const widget = document.querySelector("#partner-widget");
const EXPECTED_ORIGIN = "https://widget.partner.test";

widget.contentWindow.postMessage(
  { type: "REQUEST_SUMMARY" },
  EXPECTED_ORIGIN
);

window.addEventListener("message", (event) => {
  if (event.origin !== EXPECTED_ORIGIN) return;
  if (event.source !== widget.contentWindow) return;

  const message = event.data;
  if (!message || message.type !== "SUMMARY") return;
  if (typeof message.total !== "number" || !Number.isFinite(message.total)) return;

  // Use only fields validated against the expected schema.
  console.log("Total:", message.total);
});
```

- **`event.origin`:** the browser provides the sender's origin when the message is sent. Compare **strictly** against the trusted origin.
- **`event.source`:** identifies the expected window/frame, helping avoid accepting messages from another window with the same origin. Note that a window can navigate after sending.
- **`event.data`:** remains untrusted data; validate message type, fields, and values before using.
- **`targetOrigin`:** specify an exact origin when sending, avoiding `"*"` because sensitive content could be delivered to a different target after navigation.

A sandboxed iframe with an opaque origin is typically represented as `event.origin === "null"`; **do not accept all senders with origin `"null"` as a trusted group**.

### CORS Server Needs an Exact Origin Allowlist

Java Spring Boot example when genuinely wanting to share an API with one specific frontend:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.servlet.config.annotation.CorsRegistry;
import org.springframework.web.servlet.config.annotation.WebMvcConfigurer;

@Configuration
class ApiCorsConfiguration {
    @Bean
    WebMvcConfigurer corsConfigurer() {
        return new WebMvcConfigurer() {
            @Override
            public void addCorsMappings(CorsRegistry registry) {
                registry.addMapping("/api/**")
                    .allowedOrigins("https://app.example.test")
                    .allowedMethods("GET", "POST")
                    .allowedHeaders("Content-Type", "X-CSRF-Token")
                    .allowCredentials(true);
            }
        };
    }
}
```

This is a **CORS** example, not a complete security configuration for an API. Real deployments also need authentication, authorization, appropriate CSRF protection, data scoping, and endpoint validation. If the server accepts multiple valid origins, use an explicit allowlist and ensure caches vary on `Origin` when responses depend on origin.

**Do not blindly reflect `Origin`**:

```text
Origin: https://evil.test

Access-Control-Allow-Origin: https://evil.test
Access-Control-Allow-Credentials: true
```

If the server automatically copies any request origin into the response alongside allowing credentials, an attacking website may be granted permission by the browser to read cross-origin responses accessible via the user's credentials. Origin is only one factor of the sharing policy; the server must still verify permission to access the data.

## 8. Checking `Origin` to Help Defend Against CSRF

For state-changing actions such as payments, email changes, or data deletion, the server can inspect the HTTP request's **`Origin`** and reject sources outside the application's allowlist. However:

1. Not every request carries `Origin`; handling missing headers must follow explicit rules per endpoint. `Referer` can be considered as a supplemental signal with exact URL validation, or reject when evidence is insufficient.
2. `Origin: null` **is not** proof the request came from a trusted page.
3. `Sec-Fetch-Site` can supplement with `same-origin`, `same-site`, `cross-site`, or `none` in supporting browsers; **same-site does not mean same-origin**.
4. `SameSite` cookies mitigate some CSRF, but do not replace CSRF tokens or proper request validation in all scenarios, especially when untrusted subdomains exist.
5. Do not confuse **Origin header validation** with **CORS**: a CSRF request can cause side effects on the server even when the browser denies script access to the response.

Conceptual logic example for a sensitive API:

```text
If request modifies state:
    authenticate user
    check authorization on object/action
    check CSRF token or chosen anti-CSRF mechanism
    check Origin / Fetch Metadata when available
    reject Origin not on the trusted list
    reject Origin "null" unless a special case is explicitly designed safely
```

**Architectural note:** If multiple frontends on different origins are allowed to call the API, the anti-CSRF allowlist must reflect the exact authorized frontends. Origin checking does not replace session/tokens and user authorization checks.

## 9. Hands-On Verification via the Browser Console

### Exercise A — Comparing URLs Without a Real Server

Open DevTools → **Console** on any HTTP(S) page and run:

```js
const baseline = new URL("https://app.example.test/home");
const cases = [
  "https://app.example.test/a",
  "https://APP.EXAMPLE.TEST:443/a",
  "http://app.example.test/a",
  "https://app.example.test:8443",
  "https://api.example.test/a",
  "https://app.example.test.evil.test/",
  "https://user@app.example.test/path",
  "https://app.example.test./",
  "https://127.0.0.1/"
];

console.table(cases.map((raw) => {
  const url = new URL(raw);
  return {
    input: raw,
    origin: url.origin,
    sameOrigin: url.origin === baseline.origin
  };
}));
```

**Expected:** the URLs in items 1, 2, and 7 share the same origin as `baseline`; the remaining items are cross-origin. Cross-check `.origin`, `.protocol`, `.hostname`, and `.port` when explaining why.

### Exercise B — Distinguishing `URL.origin` from a Document's Actual Origin

In the console, check URLs without an HTTP(S) tuple origin:

```js
console.table([
  "data:text/plain,hello",
  "about:blank",
  "blob:https://app.example.test/12345678-1234-1234-1234-123456789012"
].map((input) => ({
  input,
  serializedOrigin: new URL(input).origin
})));
```

Then on an HTTP(S) page you control, create a regular `srcdoc` iframe and a `srcdoc` iframe with the `sandbox` attribute (without `allow-same-origin`). Use DevTools to observe whether the parent page can access `contentDocument`.

**Question to answer:** Why is `new URL("about:blank").origin` insufficient to determine the origin of an `about:blank` document just created by a parent page? Because **the document's real origin can be inherited from its creating context**, whereas serializing a standalone URL does not capture the document's creation history.

### Exercise C — Reading Signals of Same-Origin Policy, CORS, and CSRF

In a test environment under your control, use two different origins, such as two subdomains or two ports:

1. Embed a cross-origin iframe and try reading `iframe.contentWindow.document.title`; observe the `SecurityError` message or access denial.
2. Perform a cross-origin `fetch`; inspect `Origin`, `Access-Control-Allow-Origin`, `Access-Control-Allow-Credentials`, and CORS errors in the **Network/Console** tabs.
3. Compare `Sec-Fetch-Site` if the browser sends the header: `same-origin` or `same-site`? Those two labels carry different meanings.
4. If the request uses cookies, inspect cookie attributes in **Application → Cookies** and how the browser decides to send cookies; do not assume each port has separate cookies.
5. Verify that the server actually rejects sensitive actions when a CSRF token is missing or when `Origin` is unauthorized, rather than only observing CORS errors in the console.

Record findings in the table:

| Experiment | Origin/Site Relationship | Observed Signal | Underlying Mechanism |
| --- | --- | --- | --- |
| Same host, same scheme, different path | Same-origin, same-site | `URL.origin` matches | Origin tuple ignores path |
| Same root domain, different subdomain | Cross-origin, same-site | DOM blocked by SOP | Origin checks full hostname |
| Same host, different port | Cross-origin, typically same-site | DOM blocked by SOP | Origin checks port |
| Same host, different scheme | Cross-origin, cross-site under schemeful site | Different scheme | Both origin and schemeful site check scheme |
| Cross-origin API sends request but response blocked by CORS | Cross-origin | Console shows CORS error | Blocks JavaScript from reading response, does not undo request |

## 10. Common Misconceptions

| Misconception | Accurate Analysis |
| --- | --- |
| "Two URLs with the same root domain are same-origin." | Differing subdomains are already cross-origin. |
| "Different ports are just server config and do not affect origin." | Port is one of the three components of an origin. |
| "HTTP and HTTPS on the same hostname can be considered same-origin." | Different schemes mean cross-origin. |
| "Two sites pointing to the same IP have the same DOM access privileges." | DNS/connection IP does not dictate the SOP boundary between two different hostnames. |
| "Cookies are sent only within the same origin." | Cookies follow domain/path/SameSite rules and are not separated by port like origins. |
| "CORS blocks malicious requests from reaching the API." | CORS primarily controls response read access from JavaScript; the server needs CSRF defenses and authorization. |
| "`event.origin === 'null'` proves two iframes are same-origin." | Multiple distinct opaque origins share the serialized string `null`. |
| "Comparing origins with `includes()` is enough." | The substring can appear in userinfo, path, query, or a spoofed host. |
| "If the origin matches, data received from postMessage is always valid." | You must also validate `event.source`, message type, schema, and contextual permissions. |
| "SOP prevents all XSS in an application." | XSS runs inside the affected origin itself, requiring CSP/Trusted Types, context-appropriate encoding, and fixing DOM/script injection flaws. |

## 11. Reinforcement Questions

**Question 1.** Are `https://shop.example.test:443/cart` and `https://SHOP.EXAMPLE.TEST/pay` same-origin?

**Answer:** Yes. The HTTPS scheme matches, the normalized hostname matches, and default port 443 matches; different paths do not affect origin.

**Question 2.** Are `https://app.example.test` and `https://api.example.test` same-origin, same-site, or neither?

**Answer:** Cross-origin yet same-site (schemeful) under the registrable domain `example.test`.

**Question 3.** Why is `Access-Control-Allow-Origin: *` insufficient when JavaScript calls an API with `credentials: "include"`?

**Answer:** The browser does not allow reading credentialed responses when CORS returns a wildcard origin. The server must specify the exact permitted origin and `Access-Control-Allow-Credentials: true`, while also enforcing authentication/authorization/CSRF protections.

**Question 4.** Two different sandboxed iframes both report serialized origin `"null"`. Are they same-origin?

**Answer:** You cannot conclude that from this string; opaque origins have separate identities and multiple distinct origins can all serialize to `"null"`.

**Question 5.** Why cannot verifying `Origin` on sensitive requests completely replace CSRF tokens and authorization?

**Answer:** The header can be absent or sent in special contexts, and origin does not represent user identity or permissions for individual actions/resources. Multi-layered server-side defenses are required.

## 12. Summary

For HTTP(S), **same-origin** means **scheme + host + port** match after URL normalization. Accurately distinguishing this concept from **same-site** helps avoid errors when configuring CORS, sending cookies, sharing storage, communicating via `postMessage`, and protecting endpoints. When a document carries an opaque origin or an inherited origin, you must examine the **document creation context** rather than inferring from `URL.origin` strings or serialized `"null"`.

In practice, use a URL parser, enforce exact origin allowlists where appropriate, verify payloads and permissions on the server, and combine CSP/Trusted Types for XSS, CSRF tokens and SameSite cookies for CSRF, and `frame-ancestors` to limit clickjacking. **Origin comparison is the step of determining trust boundaries, not a complete authentication or authorization mechanism.**

## References

1. [WHATWG — URL Standard, Origin](https://url.spec.whatwg.org/#origin): tuple origin model, opaque origin, and URL handling.
2. [WHATWG — HTML Standard, Origin](https://html.spec.whatwg.org/multipage/browsers.html#origin): document origins, inherited origins, and cross-context relationships.
3. [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): cross-origin access rules and special cases.
4. [MDN — Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin): how HTTP(S) origins are determined.
5. [MDN — Same-site](https://developer.mozilla.org/en-US/docs/Glossary/Site): distinguishing same-site, schemeful site, and same-origin.
6. [MDN — Cross-Origin Resource Sharing (CORS)](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): cross-origin response sharing policies and credentials.
7. [MDN — Window.postMessage()](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage): `event.origin`, `event.source`, and `targetOrigin`.
8. [OWASP — Cross-Site Request Forgery Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): Origin/Referer checks, Fetch Metadata, SameSite cookies, and CSRF tokens.
