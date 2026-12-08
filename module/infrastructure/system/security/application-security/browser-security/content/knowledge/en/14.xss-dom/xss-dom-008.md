# URL context

**URL context** is any location in an application where untrusted data is used to construct or modify a URL, such as **href**, **src**, **action**, calls to **window.open()**, or navigation via **location**. This is a critical **Cross-Site Scripting (XSS)** context because a URL can carry dangerous schemes like **javascript:**, point to a phishing website, or cause the browser to load unwanted content.

A syntactically valid URL string is not necessarily semantically safe. Escaping HTML characters protects attribute syntax, but **does not automatically prevent a URL from using a dangerous scheme**. Applications must parse URLs using standard APIs, validate scheme/host/port against policy, and properly encode each URL component before passing data into a sink.

This lesson belongs to the **XSS and DOM** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). It examines how data flows through the URL parser, HTML attributes, and DOM sinks, connecting to origins, SOP, CORS, CSP, Trusted Types, and practical verification.

## 1. Learning objectives

After this lesson, you can:

1. Identify URL sinks such as `href`, `src`, `action`, `formAction`, `location`, and `window.open()`.
2. Distinguish URL context from HTML attribute context, JavaScript context, and CSS context.
3. Explain why HTML escaping or percent-encoding alone is insufficient to validate a URL.
4. Parse and canonicalize URLs using `new URL()`, validating scheme, origin, hostname, port, and userinfo.
5. Use `URLSearchParams` and encode individual path segments rather than encoding an entire URL.
6. Prevent DOM-based XSS, open redirects, and navigation to untrusted URLs.
7. Understand the roles and limits of CSP, Trusted Types, template auto-escaping, and DOMPurify.
8. Practice safe URL validation using Node.js and browser DevTools.

## 2. Where does URL context sit in the data flow?

A URL typically has multiple components:

~~~text
https://shop.example.com:443/products?id=42#reviews
scheme / hostname / port / path / query / fragment
~~~

When an application accepts data from users, that data may flow into:

- Navigation links: `a` tag with the `href` attribute.
- Loaded resources: `img src`, `script src`, `iframe src`.
- Forms: `form action`, `button.formAction`.
- JavaScript navigation: `location.href`, `window.location`, `window.open()`.
- Fetch/XHR: `fetch(url)`, `XMLHttpRequest.open()`.
- CSS URLs: `url(...)` inside `style` or stylesheets.

These sinks do not share the same policy. For example, a URL may be valid to open via an HTTPS link yet invalid as a script source. Therefore, never build one generic "sanitize URL" function and reuse it across every context without defining specific policies.

### Processing flow and control points

~~~mermaid
flowchart TD
    A["Untrusted data source<br/>query, hash, form, API, postMessage"] --> B["Parse with URL API"]
    B --> C["Canonicalize hostname and URL"]
    C --> D{"URL policy"}
    D -->|Invalid scheme/host/port| E["Reject or fall back to safe default URL"]
    D -->|Valid| F["Use in the right URL sink"]
    F --> G["HTML template: attribute escaping<br/>DOM: property API"]
    G --> H["Browser enforces CSP, SOP,<br/>cookie, and navigation policies"]
~~~

Validating URLs and encoding are two separate tasks. **Validation** decides whether the URL is allowed; **encoding** preserves component structure when placing data into a URL or HTML.

## 3. URL context is more than HTML attribute context

Example link:

~~~html
<a href="https://example.com/search?q=security">Search</a>
~~~

The `href` value is a URL sitting inside a double-quoted HTML attribute. When the server renders HTML, at least two layers must be handled:

1. The URL must be valid and permitted by application policy.
2. The value must be escaped per HTML attribute rules so it does not break markup syntax.

**HTML escaping does not replace URL validation.** Even if a string is escaped into a valid attribute, if the URL still begins with `javascript:`, the browser can process it as a JavaScript URL in contexts where permitted.

### Contexts to distinguish

| Context | Example sink | Primary defense |
| --- | --- | --- |
| URL in HTML attribute | `a href` | Validate scheme/host for purpose + HTML attribute escaping |
| URL in DOM property | `anchor.href = value` | Parse/validate URL before assigning; property APIs do not filter dangerous schemes automatically |
| URL in JavaScript | `location.href = value` | Validate URL and allowlist targets; avoid inline scripts built from data |
| URL in CSS | `background-image: url(...)` | Never concatenate arbitrary data into CSS; use values verified against resource policy |
| Script source URL | `script.src = value` | Allowlist fixed script sources, CSP, and Trusted Types when applicable |
| Form target URL | `form.action = value` | Allow only expected business endpoints; CSP `form-action` as a supplemental layer |

### Example where HTML escaping is insufficient

~~~html
<!-- Even when value is escaped to preserve attribute syntax,
     dangerous schemes must still be rejected. -->
<a href="javascript:...">Open link</a>
~~~

In HTML, entities can be decoded by the parser before the browser handles the URL. Thus, filtering strings by a few text patterns or only escaping quotes is insufficient to determine whether a URL is safe.

## 4. Scheme: the first component to check

The scheme tells the browser which protocol type to use for the URL. Common schemes include:

| Scheme | Purpose | Typical policy |
| --- | --- | --- |
| `https:` | Resource over HTTPS | Commonly permitted, still validate host/port |
| `http:` | Unencrypted HTTP resource | Usually rejected in HTTPS apps or allowed only in development |
| `javascript:` | Executes JavaScript in certain navigation/script URL contexts | Reject for untrusted data |
| `data:` | URL containing inline data | Reject for navigation/scripts; allow specific MIME types only if genuinely needed by the product |
| `blob:` | URL pointing to a browser-created Blob | Trust only URLs created and managed by the app; never accept arbitrarily from users |
| `file:` | Local resource | Reject in typical web applications |
| `mailto:` | Opens email handler | Allow in links only if the feature requires it |
| `tel:` | Opens phone call handler | Allow in links only if the feature requires it |

Do not merely look for the string `javascript:` via `startsWith()` on raw input. A URL parser can normalize schemes, strip ASCII whitespace in specific positions, and resolve relative URLs against a base URL. Always parse first, then check `url.protocol` after parsing.

### 4.1. Examples of dangerous URL schemes

In a link context, values of the following forms must be rejected if the application only allows navigating to HTTPS websites:

~~~text
javascript:...
data:text/html,...
~~~

You do not need to—and should not—execute these values to check them; you can inspect the parsed result using the URL API.

### 4.2. A valid scheme can still point to the wrong place

`https://attacker.example` uses HTTPS yet can still be a phishing website. Therefore:

- Scheme allowlisting verifies only the protocol.
- Host/origin allowlisting determines permitted destinations.
- Server-side authorization decides which resources a user may access.

Never treat HTTPS as proof that a website belongs to the intended brand or partner.

## 5. Parse URLs using the standard API

Do not process URLs via string concatenation or splitting on `/`, `?`, `#` with regex. Use `URL`:

~~~js
const url = new URL('/products?id=42', 'https://shop.example.com');

console.log(url.protocol); // https:
console.log(url.hostname); // shop.example.com
console.log(url.port);     // empty string because default port
console.log(url.pathname); // /products
console.log(url.search);   // ?id=42
console.log(url.origin);   // https://shop.example.com
~~~

The `new URL(input, base)` constructor resolves relative URLs based on `base`:

~~~js
new URL('/account', 'https://app.example.com');
// https://app.example.com/account
new URL('https://other.example/path', 'https://app.example.com');
// https://other.example/path
new URL('//other.example/path', 'https://app.example.com');
// https://other.example/path
~~~

Consequently, checking only whether a string begins with `/` is not enough to confirm same-origin. A URL starting with `//` is a protocol-relative URL and can point to a different host.

### 5.1. Checking same-origin

If the application only permits same-origin URLs:

~~~js
function parseSameOriginUrl(input, baseUrl) {
  try {
    const base = new URL(baseUrl);
    const target = new URL(input, base);

    if (target.protocol !== 'https:') return null;
    if (target.origin !== base.origin) return null;
    if (target.username || target.password) return null;

    return target;
  } catch {
    return null;
  }
}

const safe = parseSameOriginUrl(
  '/account?tab=security',
  'https://app.example.com',
);
if (safe) {
  window.location.assign(safe.href);
}
~~~

In production environments, the base URL should come from trusted application configuration or from the origin established by the framework/server; never use an arbitrary user-supplied base value.

### 5.2. Specific host allowlist

If navigating to specific partner websites is needed, check the exact hostname:

~~~js
const allowedHosts = new Set([
  'docs.example.com',
  'support.example.net',
]);

function parseAllowedHttpsUrl(input) {
  try {
    const url = new URL(input);
    if (url.protocol !== 'https:') return null;
    if (url.username || url.password) return null;
    if (url.port && url.port !== '443') return null;
    if (!allowedHosts.has(url.hostname)) return null;
    return url;
  } catch {
    return null;
  }
}
~~~

The URL parser canonicalizes hostnames, including case folding and IDN handling per URL rules. Exact hostname comparison prevents flaws like:

~~~text
docs.example.com.attacker.net
attacker-docs.example.com
docs.example.com@attacker.net
~~~

Do not use `hostname.endsWith('example.com')` without checking label boundaries; `attacker-example.com` also ends with `example.com`. If subdomains are intentionally allowed, compare `hostname === domain || hostname.endsWith('.' + domain)` after canonicalization, and only when all subdomains are within the trust boundary.

### 5.3. Userinfo can mislead readers

URLs can contain userinfo before the `@` sign:

~~~text
https://trusted.example@attacker.example/path
~~~

The actual hostname is `attacker.example`; `trusted.example` is the userinfo portion. For payment confirmation, login, or partner-link flows, reject URLs containing a username or password to prevent confusion.

## 6. Encode URL components properly

URL encoding preserves the structure of a URL when data is inserted into a component. Never encode an entire URL as a single string.

### 6.1. Query string: use URLSearchParams

~~~js
const url = new URL('https://shop.example.com/search');
url.searchParams.set('q', 'shirt & accessories');
url.searchParams.set('page', '2');

console.log(url.href);
// Query is properly serialized per URL rules.
~~~

`URLSearchParams` handles spaces, `&`, `=`, and Unicode in query values. Avoid manual concatenation:

~~~js
// Wrong: values containing & or = can alter query structure.
const url = '/search?q=' + userInput;
~~~

### 6.2. Path segment: encode each segment individually

If a value truly needs to be placed as a path segment:

~~~js
const productId = 'model A/blue';
const url = '/products/' + encodeURIComponent(productId);
~~~

`encodeURIComponent()` encodes delimiter characters such as `/` inside the value. However, validate business data and routing rules before use. Special segments like `.` or `..` carry path navigation semantics; encoding alone does not replace path traversal validation.

### 6.3. Do not encode an entire URL

~~~js
// Wrong: destroys delimiters for scheme, host, path, and query.
encodeURIComponent('https://example.com/search?q=hello world');
~~~

Parse the URL, set `pathname` or `searchParams` appropriately, and serialize via `url.href`.

### 6.4. Do not decode repeatedly

A string can contain multiple layers of percent-encoding. If a proxy decodes once and the application decodes again, the two layers can interpret the data differently. Never run `decodeURIComponent()` in a loop until the string "looks clean"; parse and decode exactly once at the appropriate protocol boundary.

## 7. Common URL sinks and safe usage

| Sink | Risk | Mitigation |
| --- | --- | --- |
| `a.href` | Phishing, `javascript:`, navigation outside allowlist | Parse URL, allowlist scheme/host; assign via property |
| `img.src` | Loading trackers or unwanted external resources; inappropriate data URLs | Allowlist HTTPS hosts or app-generated URLs |
| `script.src` | Executing third-party code in app origin | Use trusted script sources only, CSP, SRI/Trusted Types when applicable |
| `iframe.src` | Embedding malicious pages, clickjacking, or untrusted content | Allowlist origins, sandbox iframe, CSP `frame-src` and `frame-ancestors` |
| `form.action` | Submitting form data to attacker website | Allow only expected endpoints; CSP `form-action` |
| `button.formAction` | Overriding form destination unexpectedly | Validate target and check DOM logic |
| `location.href` / `assign()` | Open redirect/phishing | Allow only trusted routes or origins |
| `window.open()` | Navigating to attacker URL; tabnabbing | Validate URL, use `noopener` and `noreferrer` when appropriate |
| `fetch()` / XHR | Sending data to untrusted origin, token leakage | Validate URL, server-side CORS allowlist, never send credentials indiscriminately |
| CSS `url(...)` | Loading external resources, parser/context exploits | Avoid interpolating arbitrary strings into CSS; use verified sources |

### 7.1. DOM property assignment does not automatically validate URLs

This avoids HTML string parsing, yet can still be dangerous if `userUrl` is not validated:

~~~js
link.href = userUrl;
~~~

Property assignment avoids certain HTML injection bugs from markup concatenation, yet the browser still parses the URL and may accept unwanted schemes. Validate first:

~~~js
const parsed = parseAllowedHttpsUrl(userUrl);
if (parsed) {
  link.href = parsed.href;
  link.textContent = 'Open partner site';
} else {
  link.removeAttribute('href');
  link.textContent = 'Invalid link';
}
~~~

### 7.2. `window.open` and tabnabbing

When opening a new tab:

~~~js
const url = parseAllowedHttpsUrl(userProvidedUrl);
if (url) {
  window.open(url.href, '_blank', 'noopener,noreferrer');
}
~~~

`noopener` prevents the newly opened page from accessing the opener page's `window.opener`; `noreferrer` restricts sending the `Referer` header and also implies `noopener` in modern browsers. When referrer details do not need to be retained, this is a solid choice for links opening new tabs. Most importantly, still validate the target URL before opening.

### 7.3. Form action

Never let user data arbitrarily decide where the browser submits forms containing sensitive information. Use application-controlled endpoints and configure CSP:

~~~http
Content-Security-Policy: form-action 'self'
~~~

`form-action` restricts the document's form submission targets. This is a supplemental defense layer; the server must still verify `Origin`/CSRF tokens and business authorization.

## 8. DOM-based XSS via URLs

URLs are frequently a source of untrusted data:

- `location.search`: query string.
- `location.hash`: fragment.
- `location.pathname`: path.
- `document.referrer`: URL of the referring page.
- `postMessage`: data from another window/iframe.

Passing these values directly into dangerous sinks can create DOM-based XSS or open redirects.

### 8.1. DOM XSS example

~~~js
const message = new URLSearchParams(location.search).get('message') || '';

// Unsafe: string from URL enters the HTML parser.
document.querySelector('#message').innerHTML = message;

// Appropriate when only displaying text.
document.querySelector('#message').textContent = message;
~~~

This is an HTML context example where the URL is the data source. The fact that the query string was percent-encoded does not make the content safe; `URLSearchParams` decodes the query value before returning it.

### 8.2. Open redirect example

~~~js
const next = new URLSearchParams(location.search).get('next');
if (next) {
  // Unsafe: user can be redirected to a spoofed website.
  location.assign(next);
}
~~~

Fix using an internal route allowlist:

~~~js
const allowedRoutes = new Set([
  '/account',
  '/orders',
  '/settings/security',
]);

const requested = new URLSearchParams(location.search).get('next');
const safePath = allowedRoutes.has(requested) ? requested : '/';
location.assign(safePath);
~~~

If complex relative URLs must be supported, parse via `new URL(requested, location.origin)` and verify `target.origin === location.origin`, scheme, and route. Never use simple regexes to strip `http` or `//`.

### 8.3. Referrer is not trusted data

`document.referrer` can be empty or truncated depending on `Referrer-Policy`. Never use it as proof of authentication, authorization, or the sole origin of an action. If request verification is needed, the server should validate sessions, tokens, and appropriate headers per the threat model.

## 9. How do CSP and Trusted Types protect URL contexts?

### 9.1. Content Security Policy

CSP enables the server to set resource and behavior policies enforced by the browser. Example:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-YWJjMTIz'; img-src 'self' https://images.example.com; connect-src 'self' https://api.example.com; object-src 'none'; base-uri 'self'; form-action 'self'; frame-src 'self' https://player.example.net; frame-ancestors 'none'
~~~

The nonce value in the example only illustrates syntax; production must generate a fresh random nonce for every response and attach the exact same value to that response's legitimate scripts. The sample policy should be tailored to the application and tested in `Content-Security-Policy-Report-Only` mode before enforcing blocking.

Key directives:

| Directive | Relation to URL context |
| --- | --- |
| `script-src` | Restricts script sources and blocks many disallowed inline/script URL forms |
| `img-src` | Restricts where images can be loaded from |
| `connect-src` | Restricts endpoints for `fetch`, XHR, WebSocket, and certain connection APIs |
| `frame-src` | Restricts iframe sources the page may embed |
| `form-action` | Restricts form submission targets |
| `base-uri` | Restricts the document's base URL, reducing risk of malicious `base` tags altering relative URL targets |
| `object-src` | Restricts legacy plugin/object content |
| `frame-ancestors` | Controls which websites may embed this document itself |

CSP is defense-in-depth. It does not validate URLs for business rules, does not replace hostname allowlists, and does not replace authorization/CSRF checks. For example, `connect-src 'self' https://api.example.com` limits where the browser may connect, yet the API server must still authenticate and authorize requests.

### 9.2. Trusted Types

Trusted Types helps restrict arbitrary strings entering certain dangerous DOM sinks, such as `innerHTML` and specific URL/script sinks in supporting browsers. Enforcement can be enabled via CSP:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html app-script-url
~~~

Trusted Types **is not a validator for every URL**. An anchor `href` or navigation URL still requires an appropriate scheme/host/origin policy. For `script.src` or sinks requiring `TrustedScriptURL`, the policy must be tightly designed—never create a "trust any string" policy.

### 9.3. HTML sanitizers do not replace URL policy

When rich HTML is allowed, use a maintained sanitizer such as DOMPurify with an appropriate configuration to strip scripts and dangerous attributes. However, you still need to understand permitted protocols, URLs in attributes, and application configuration. An HTML sanitizer does not replace URL validation for a redirect or `fetch` API call.

## 10. Hands-on lab: checking URLs with Node.js

This lab uses **Node.js 18 or later**, with no external packages required. The goal is to parse multiple URLs, check scheme/origin/host, and catch cases where a URL looks trustworthy on the surface yet actually points to a different host.

### 10.1. Create `url-context-demo.mjs`

~~~js
const base = 'https://app.example.com';
const allowedHosts = new Set([
  'app.example.com',
  'docs.example.com',
]);

const samples = [
  '/account',
  'https://app.example.com/settings',
  '//attacker.example/path',
  'javascript:alert(1)',
  'data:text/html,example',
  'https://app.example.com.attacker.net/',
  'https://app.example.com@attacker.net/',
  'https://docs.example.com/guide',
  'http://app.example.com/insecure',
];

function inspectUrl(input) {
  try {
    const url = new URL(input, base);
    const allowed =
      url.protocol === 'https:' &&
      !url.username &&
      !url.password &&
      (!url.port || url.port === '443') &&
      allowedHosts.has(url.hostname);

    return {
      input,
      protocol: url.protocol,
      hostname: url.hostname,
      origin: url.origin,
      pathname: url.pathname,
      allowed,
    };
  } catch {
    return { input, allowed: false, error: 'Invalid URL' };
  }
}

console.table(samples.map(inspectUrl));
~~~

Run:

~~~bash
node url-context-demo.mjs
~~~

Observe:

- `/account` resolves to the base origin.
- `//attacker.example/path` inherits the HTTPS scheme from `base` yet points to a different host.
- `javascript:` and `data:` are rejected because they are not HTTPS.
- `app.example.com.attacker.net` and URLs with userinfo pointing to another host are rejected.
- Only hostnames on the allowlist satisfying scheme/port rules are accepted.

### 10.2. Construct queries safely

~~~js
const searchUrl = new URL('/search', base);
searchUrl.searchParams.set('q', 'XSS & URL context');
searchUrl.searchParams.set('page', '1');
console.log(searchUrl.href);
~~~

Avoid manually concatenating queries when values can contain `&`, `=`, `#`, or Unicode. Inspect `searchUrl.search` and try reading it back with `searchParams.get('q')`.

### 10.3. Test DOM sinks in the browser

Create an isolated test HTML page; never test on a live website:

~~~html
<label>Test URL <input id="candidate" value="/account"></label>
<button id="check">Check</button>
<a id="result">Result link</a>
<pre id="status"></pre>
<script type="module">
  const candidate = document.querySelector('#candidate');
  const result = document.querySelector('#result');
  const status = document.querySelector('#status');

  document.querySelector('#check').addEventListener('click', () => {
    const parsed = parseSameOriginUrl(candidate.value, location.origin);
    if (!parsed) {
      result.removeAttribute('href');
      result.textContent = 'URL rejected';
      status.textContent = 'Only same-origin HTTPS is allowed.';
      return;
    }
    result.href = parsed.href;
    result.textContent = parsed.pathname + parsed.search;
    status.textContent = 'Valid URL: ' + parsed.origin;
  });

  function parseSameOriginUrl(input, baseUrl) {
    try {
      const base = new URL(baseUrl);
      const target = new URL(input, base);
      if (target.protocol !== 'https:' ||
          target.origin !== base.origin ||
          target.username ||
          target.password) return null;
      return target;
    } catch {
      return null;
    }
  }
</script>
~~~

Try entering `/account`, `//attacker.example`, `javascript:...`, and `https://app.example.com.attacker.net`. Verify that the link is assigned only when the URL is same-origin and HTTPS. This example checks URL navigation; it does not replace CSP or server-side route authorization.

## 11. Code review checklist for URL context

When reviewing a change where data flows into a URL:

1. **Identify the source:** query, hash, form, API response, local storage, `postMessage`, or server data?
2. **Identify the sink:** `href`, `src`, `action`, `formAction`, `script.src`, `iframe.src`, `location`, `window.open`, `fetch`, or CSS `url`?
3. **Parse properly:** use the `URL` API with a trusted base; do not concatenate or split URLs with regex.
4. **Allowlist scheme:** typically HTTPS only for websites; allow `mailto`/`tel` or `data`/`blob` only when context and business need are explicit.
5. **Allowlist host/origin/port:** compare canonical hostname/origin; avoid broken suffix checks and misleading userinfo.
6. **Encode components properly:** `URLSearchParams` for queries, `encodeURIComponent` for a single path segment; never encode the entire URL.
7. **Escape HTML attributes:** if the server renders a URL into markup, use template auto-escaping or context-appropriate encoders after validating the URL.
8. **Avoid dangerous sinks:** avoid `innerHTML` and interpolating URLs into JavaScript/CSS; use DOM properties after validation.
9. **Block open redirects:** use an internal route allowlist or verify origin after URL parsing.
10. **Add CSP:** `form-action`, `base-uri`, `script-src`, `img-src`, `connect-src`, `frame-src` matching architecture.
11. **Consider Trusted Types:** enable enforcement for supported sinks; do not treat this as a general URL validator.
12. **Test canonicalization:** protocol-relative URLs, IDNs, userinfo, ports, dots, backslashes, percent-encoding, and relative URLs.

## 12. Misconceptions to avoid

| Misconception | Correct understanding |
| --- | --- |
| "Escaping HTML makes the URL safe." | HTML escaping protects markup syntax; scheme/host must still be validated. |
| "Just blocking the string `javascript` is enough." | The URL parser can normalize input; parse and allowlist schemes after parsing. |
| "A URL starting with `/` is always same-origin." | `//host/path` is protocol-relative and can switch hosts. |
| "HTTPS means the website is trustworthy." | HTTPS protects the connection to the hostname; it does not verify brand or business intent. |
| "`encodeURIComponent` on the entire URL is safe." | It breaks URL structure; encode only query values or appropriate path segments. |
| "Assigning `element.href` automatically sanitizes." | DOM properties avoid HTML string parsing yet still accept URL schemes allowed by the parser. |
| "CSP replaces URL allowlists." | CSP restricts loading/connections; the app must still validate destinations for business rules. |
| "Trusted Types checks all URLs." | Trusted Types protects specific DOM sinks; it does not replace general URL validation. |
| "URL fragments don't matter because they aren't sent to the server." | Fragments can still serve as sources for client-side DOM-based XSS or redirects. |
| "Same-origin means every URL is permitted." | Same-origin does not replace authorization, route policy, or data validation. |

## 13. Self-assessment questions

**Question 1.** Why is HTML attribute escaping insufficient to protect `a href`?

**Suggested answer:** It preserves attribute syntax, yet does not decide whether the scheme/host is permitted. Dangerous URL schemes must still be rejected after parsing.

**Question 2.** Which protocol and origin does `//attacker.example/path` have when parsed against an HTTPS base?

**Suggested answer:** It inherits the HTTPS scheme from the base while using host `attacker.example`, resulting in a different origin.

**Question 3.** Why should `hostname.endsWith('example.com')` not be used for allowlisting?

**Suggested answer:** A hostname such as `attacker-example.com` also has that suffix. Compare exact values or suffixes with label boundaries after canonicalization.

**Question 4.** Which flaw does `URLSearchParams` help avoid?

**Suggested answer:** It serializes query values properly, preventing data containing `&` or `=` from altering the query structure.

**Question 5.** Does CSP `form-action 'self'` replace CSRF tokens?

**Suggested answer:** No. CSP restricts form targets enforced by the browser; the server must still verify request intent, session, and permissions.

**Question 6.** Does Trusted Types automatically block open redirects?

**Suggested answer:** No. Open redirects require URL parsing, origin/route allowlists, and purpose-specific validation; Trusted Types only protects certain DOM sinks.

**Question 7.** Why must URL fragments still be treated as untrusted data?

**Suggested answer:** Fragments are not sent in HTTP requests, yet JavaScript can read `location.hash` and pass it into DOM or navigation sinks, causing DOM XSS or open redirects.

## References

- OWASP — [Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html).
- OWASP — [Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html).
- WHATWG — [URL Standard](https://url.spec.whatwg.org/).
- MDN — [URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL), [URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams), [CSP](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP).
- MDN — [Trusted Types API](https://developer.mozilla.org/en-US/docs/Web/API/Trusted_Types_API), [Window.open()](https://developer.mozilla.org/en-US/docs/Web/API/Window/open).
