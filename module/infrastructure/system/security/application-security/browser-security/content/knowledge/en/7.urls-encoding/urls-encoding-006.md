# URL confusion: when parsers and encodings create security vulnerabilities

> **Chapter:** URLs and Encoding  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyze security boundaries between browsers, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practice defending against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

URLs are critical inputs for navigation, resource loading, API calls, redirects, authentication, and origin checks. A URL can be parsed by the browser, reverse proxy, web server, framework, and application using different libraries or rules. If components **disagree on which URL is being requested**, an attacker can exploit that discrepancy to bypass allowlists, create open redirects, access wrong routes, break authorization, or inject data into the wrong context.

This phenomenon is commonly called **URL confusion**: the system views the same string in different ways, or validates one form of a URL and then uses a differently decoded/normalized form. Defense requires a consistent pipeline: **parse with a standard parser, normalize once, inspect structured components, and use the exact validated result**.

## Learning Objectives

After this lesson, learners will be able to:

1. Analyze URL components: scheme, authority, userinfo, hostname, port, path, query, and fragment.
2. Identify errors caused by substring checks, prefix checks, simple regexes, or manual string splitting on URLs.
3. Explain percent-encoding, double decoding, encoded delimiters, and the difference between URL encoding and HTML encoding.
4. Predict the impact of URL normalization, dot segments, backslashes, IDNs, and default ports on origins and routes.
5. Detect query parameter pollution and open redirects in login/navigation flows.
6. Write allowlist checks based on a URL parser, avoid trusting `Origin: null`, and restrict dangerous schemes.
7. Use the Node.js URL API and DevTools to verify how parsers interpret URLs.

## 1. URLs have structure, not an arbitrary string

### 1.1 Components of a URL

A common URL format:

~~~text
https://user:password@shop.example.com:8443/orders/item?id=42&view=full#details
|---|   |--------------| |-----------------| |--| |-------------------| |------|
scheme      userinfo          hostname       port        path/query     fragment
~~~

| Component | Example | Security significance |
|---|---|---|
| Scheme | **https** | Determines protocol; do not accept arbitrary schemes when expecting web URLs |
| Userinfo | **user:password@** | Not the hostname; easily abused to deceive people reading the URL |
| Hostname | **shop.example.com** | Participates in determining origin and connection target |
| Port | **8443** | Participates in determining origin; default ports are normalized |
| Path | **/orders/item** | Handled by the router; requires consistency in decoding and normalization |
| Query | **?id=42&view=full** | Application parameters; keys can repeat and have distinct decoding rules |
| Fragment | **#details** | Usually processed client-side only; not sent in HTTP requests |

A full URL can have the form:

~~~text
scheme://[userinfo@]host[:port]/path?query#fragment
~~~

Not every scheme has an authority or all of the components above. Relative URLs such as `/orders`, `../login`, or `//accounts.example.net` must be resolved against a **base URL**.

### 1.2 How is origin determined from a URL?

For HTTP(S) URLs, the typical origin is the tuple:

\[
\text{origin}=(\text{scheme},\ \text{hostname},\ \text{port})
\]

| URL | Normalized origin |
|---|---|
| https://shop.example.com/orders | https://shop.example.com |
| https://shop.example.com:443/orders | https://shop.example.com |
| https://shop.example.com:8443/orders | https://shop.example.com:8443 |
| http://shop.example.com/orders | http://shop.example.com |
| https://api.example.com/orders | https://api.example.com |

The default port for HTTPS is 443 and for HTTP is 80; URL parsers normalize default ports accordingly. Path, query, and fragment do not belong to the origin.

**Consequence:** checking hostname alone is insufficient. HTTP and HTTPS on the same hostname are two different origins; a non-default port also creates a different origin.

### 1.3 Authorities with userinfo easily fool human eyes

Consider:

~~~text
https://trusted.example@attacker.test/login
~~~

The real hostname is **attacker.test**; **trusted.example** is userinfo. Therefore, string checks such as:

~~~js
raw.startsWith('https://trusted.example')
~~~

can be tricked. A reader sees the trusted domain before `@`, while the browser connects to the host after `@`.

Another variant:

~~~text
https://trusted.example.attacker.test/
~~~

The hostname is **trusted.example.attacker.test**, not **trusted.example**. Misplaced `includes` or `endsWith` checks can likewise grant access erroneously.

### 1.4 Relative URLs depend on the base URL

The following strings do not carry the same meaning:

| Input | Resolved against base https://app.example/a/b |
|---|---|
| /login | https://app.example/login |
| login | https://app.example/a/login |
| ../login | https://app.example/login |
| //evil.example/x | https://evil.example/x |
| https://evil.example/x | Preserves absolute URL |
| ?next=/home | Keeps current path, replaces query |
| #section | Keeps current document, replaces fragment |

Do not validate a relative URL without knowing the actual base URL. A value starting with two slashes is a **scheme-relative URL**: the scheme is inherited from the base, while the host is replaced.

## 2. Parser differential: one string, multiple interpretations

### 2.1 Browsers and servers may not use the same parser

Modern browsers use the URL model defined by the WHATWG URL Standard. Servers, proxies, frameworks, and other libraries may use RFC-based parsers, custom parsers, or hand-rolled logic. Discrepancies often appear in:

- Backslashes and slashes in URLs with special schemes such as HTTP/HTTPS.
- Control characters, leading/trailing whitespace, and percent-decoding behavior.
- Unicode/IDN hostnames and Punycode conversion.
- Dot segments such as single dots and double dots, including percent-encoded forms.
- Encoded path/query delimiters such as `%2F`, `%3F`, `%23`.
- Relative URLs and base URLs.
- Default ports, casing, and trailing dots on hostnames.
- Userinfo data before `@`.

One layer may check the raw string while another parses and normalizes the URL; one layer may decode `%2F` into a slash before routing while another preserves it. If access control runs on one form and routing runs on another, policies can be bypassed.

### 2.2 Use the platform's parser instead of splitting strings

In JavaScript, `URL` is the standard API to parse and resolve URLs:

~~~js
const target = new URL(
  '/account',
  'https://app.example.com/shop/'
);

console.log(target.href);
// https://app.example.com/account

console.log(target.origin);
// https://app.example.com

console.log(target.hostname);
// app.example.com

console.log(target.pathname);
// /account
~~~

Key properties:

- **protocol:** scheme with trailing colon, e.g., `https:`.
- **username, password:** parsed userinfo.
- **hostname:** hostname normalized by the URL parser.
- **port:** non-default port; typically an empty string if the default port is used.
- **host:** hostname plus port if present.
- **pathname:** path after parser normalization.
- **search:** query including leading question mark.
- **hash:** fragment including leading hash mark.
- **origin:** serialized origin; for some schemes without a tuple origin, this evaluates to the string `null`.

Do not write custom parsers using `split`, homemade regexes, or string slicing to extract host/origin. Parse the URL once, inspect structured fields, and then use the exact validated `URL` object.

## 3. Percent-encoding and multiple-decoding vulnerabilities

### 3.1 What is percent-encoding?

Percent-encoding represents a byte with a percent sign followed by two hex digits.

| Character | Common code |
|---|---|
| Space | %20 |
| Slash | %2F |
| Question mark | %3F |
| Hash | %23 |
| @ | %40 |
| Percent | %25 |
| Dot | %2E |

Example:

~~~text
https://app.example/search?q=web%20security
~~~

In the query, `%20` can be decoded to a space when the application reads the value. Encoding allows data to contain special characters without altering the URL structure at that position.

**Percent-encoding is not secret encryption.** It does not protect sensitive data and does not replace authentication, input validation, or HTML/JavaScript context-aware encoding.

### 3.2 Encode the right component

There is no single "URL encode" function suitable for every context. You must know whether data is being inserted into a **path segment**, a **query value**, or an entire URL.

~~~js
const value = 'a/b?c=d & e';

// Encode a query value.
const query = new URLSearchParams({ q: value });
console.log(query.toString());

// Encode a path segment.
const segment = encodeURIComponent(value);
console.log(segment);
~~~

- **encodeURIComponent()** is suitable for encoding a component like a query value or path segment; it encodes delimiters such as slash, question mark, `&`, and `=`.
- **encodeURI()** preserves many characters with structural meaning in URLs; do not use it to encode data placed inside a query value.
- **URLSearchParams** handles query serialization per `application/x-www-form-urlencoded` rules, where spaces typically serialize as plus signs.
- When building URLs, prefer `URL` and `URLSearchParams` over manual string concatenation.

Incorrect example:

~~~js
const url = '/search?q=' + userInput;
~~~

If `userInput` contains **&admin=true**, the query string can split into an unintended parameter. Better approach:

~~~js
const url = new URL('/search', location.origin);
url.searchParams.set('q', userInput);
~~~

### 3.3 Double encoding and double decoding

A percent sign can itself be encoded as `%25`. For example:

~~~text
../admin       → %2E%2E%2Fadmin
%2E%2E%2Fadmin → %252E%252E%252Fadmin
~~~

If one layer decodes once, `%252E%252E%252Fadmin` becomes `%2E%2E%2Fadmin`. If the next layer decodes a second time, it becomes `../admin`.

This is the root of many **double decoding** bugs. For example, a proxy checks the path after one decode, while the application decodes a second time before accessing a file or route; the two layers are no longer inspecting the same resource.

Defense rules:

1. Explicitly define which layer is responsible for parsing/decoding.
2. Decode exactly once according to the chosen protocol and framework.
3. Never call `decodeURIComponent` repeatedly on already-decoded data.
4. Use the exact same canonical representation for authorization checks and routing.
5. If input contains malformed or invalid encoding, reject it in a controlled manner rather than trying to fix it in inconsistent ways.

### 3.4 Encoded slash, backslash, and dot segments

The following forms can cause parser differentials:

~~~text
/a/b
/a%2Fb
/a%252Fb
/a/../admin
/a/%2e%2e/admin
/a%5Cb
/a%255Cb
~~~

Exact meaning depends on the URL parser and server layers:

- `%2F` is a percent-encoded slash; some routers keep it within one segment, while another layer decodes it into a slash.
- `%5C` is a backslash; some platforms or Windows backends may treat backslashes as path separators.
- `%252F` becomes `%2F` after one decode; only after a second decode does it become a slash.
- Dot segments can be normalized during URL parsing; certain percent-encoded dot segment forms are also handled by the URL parser per its rules.

Do not assume the server keeps paths identical to the browser. Verify the actual path through CDN, reverse proxy, web server, router, and filesystem.

## 4. URL normalization: canonicalization and security boundaries

### 4.1 Normalization changes representation without necessarily changing the resource

Some differences normalized by URL parsers:

| Input | Typical post-parse representation | Notes |
|---|---|---|
| HTTPS://EXAMPLE.COM:443/a | https://example.com/a | Lowercased scheme/host, default port dropped |
| https://example.com/a/../b | https://example.com/b | Dot segments removed |
| https://example.com/%2e%2e/b | Can become https://example.com/b | Encoded dot segments handled per WHATWG rules |
| https://example.com/a%2Fb | Path may still preserve `%2F` | Backend may decode differently |
| https://example.com./ | Host with trailing dot | DNS often treats hostnames with/without trailing dot equivalently, but string allowlists may differ |
| https://example.com:443/ | https://example.com/ | Default port normalized |

Canonicalization brings input to a unified representation. It reduces ambiguity, but must align with downstream layers consuming the URL.

### 4.2 Do not check permissions on a different string from the one used

Dangerous pattern:

~~~text
raw input
   ↓
check string with regex/prefix
   ↓
proxy decodes and normalizes
   ↓
framework re-parses
   ↓
route/filesystem uses a different value
~~~

Better pattern:

~~~text
raw input
   ↓
parse with standard parser
   ↓
normalize/canonicalize under one policy
   ↓
check scheme + origin + path + query
   ↓
use the exact validated object/value
   ↓
router or navigation
~~~

If a reverse proxy and application are forced to handle paths differently, define an explicit encoding contract and test end-to-end across layers. Especially for resource paths, never let an auth check inspect one path while filesystem access uses a differently decoded/normalized path.

### 4.3 Unicode, IDNs, and visually spoofed hostnames

Internationalized Domain Names (IDNs) allow hostnames to contain non-ASCII characters. URL parsers can convert Unicode hostnames into DNS-compatible ASCII form, commonly called **punycode**.

Two hostnames can look nearly identical on screen while containing different Unicode characters (homograph attack). For instance, a Cyrillic character can visually resemble a Latin character.

Defenses:

- Parse hostnames with a standard URL parser and use the canonicalized hostname value.
- For security allowlists, match the exact normalized ASCII hostname; never rely on visual display.
- Do not use `includes` or suffix checks lacking a dot boundary.
- When displaying URLs to users, consider showing Punycode or warning on hostnames with confusable characters per product policy.
- Do not apply ad-hoc Unicode normalization to hostnames/paths; use the platform's IDNA and URL parser rules.

### 4.4 Backslashes in special URLs

For special schemes such as HTTP and HTTPS, the WHATWG URL parser can treat backslashes like forward slashes in certain positions. Therefore, a string containing backslashes can be parsed into a host/path differently from what a simple filter predicts.

Examples to test in your parser:

~~~js
const base = 'https://app.example/';
const inputs = [
  '//evil.example/path',
  '\\\\evil.example/path',
  '/\\\\evil.example/path'
];

for (const input of inputs) {
  const url = new URL(input, base);
  console.log(input, '=>', url.href, url.origin);
}
~~~

Do not rely on a rule like "only URLs starting with a slash are internal paths" without parsing first. Check `url.origin` after resolving against a trusted base.

## 5. Query parameter pollution and parameter interpretation

### 5.1 A key can appear multiple times

Example:

~~~text
https://app.example/search?role=user&role=admin
~~~

Libraries may handle repeated parameters in different ways:

- Take the first value.
- Take the last value.
- Return an array of multiple values.
- Concatenate strings.
- Reject duplicate parameters.

If middleware checks `role=user` while business logic reads the last value `role=admin`, **HTTP Parameter Pollution (HPP)** or a security logic flaw can occur.

With `URLSearchParams`:

~~~js
const params = new URLSearchParams(
  'role=user&role=admin'
);

console.log(params.get('role'));    // First value
console.log(params.getAll('role')); // All values
~~~

### 5.2 Explicitly define the cardinality of each parameter

For security-sensitive parameters such as `next`, `returnUrl`, `role`, `tenant`, `redirect_uri`, `state`:

1. Define whether the parameter is permitted once or multiple times.
2. If permitted only once, reject when `getAll(name).length` differs from 1 or when the backend parser detects duplicates.
3. Validate type, length, format, and value range.
4. Ensure gateway, middleware, and controller use the exact same extraction rule.
5. Never use client-supplied parameters to decide access permissions directly; permissions must derive from the server-authenticated identity/session.

Client/server JavaScript helper example:

~~~js
function getSingleParam(params, name) {
  const values = params.getAll(name);
  if (values.length !== 1) {
    throw new Error('Invalid parameter cardinality: ' + name);
  }
  return values[0];
}

const params = new URLSearchParams(location.search);
const returnTo = getSingleParam(params, 'returnTo');
~~~

This is only a structural check; `returnTo` still needs URL parsing and destination validation before navigating.

### 5.3 Plus signs in queries are not always literal pluses

In `application/x-www-form-urlencoded` format, a plus sign represents a space. To represent a literal plus sign inside a query value, it is usually encoded as `%2B`.

Example:

~~~js
const params = new URLSearchParams('q=C%2B%2B+security');
console.log(params.get('q')); // "C++ security"
~~~

If one layer treats plus as a literal plus while another treats it as a space, signature verification, canonicalization, or value matching can diverge. Align query serialization/parsing across the entire system.

## 6. URL confusion in redirects and allowlists

### 6.1 Why are prefix checks dangerous?

Faulty code:

~~~js
function isTrusted(raw) {
  return raw.startsWith('https://trusted.example');
}
~~~

Inputs that can pass this check without having the intended origin:

~~~text
https://trusted.example.attacker.test/
https://trusted.example@attacker.test/
https://trusted.example:443@attacker.test/
~~~

The problem is string comparison without understanding URL structure. Domain, userinfo, port, and scheme must be parsed into separate fields.

### 6.2 Checking origin with a URL parser

Absolute URL allowlist example:

~~~js
const allowedOrigins = new Set([
  'https://trusted.example',
  'https://accounts.example'
]);

function parseAllowedHttpsUrl(raw, base) {
  const url = new URL(raw, base);

  if (url.protocol !== 'https:') {
    throw new Error('Only HTTPS URLs are allowed');
  }

  if (url.username !== '' || url.password !== '') {
    throw new Error('URL userinfo is not allowed');
  }

  if (!allowedOrigins.has(url.origin)) {
    throw new Error('Destination origin is not allowed');
  }

  return url;
}

const target = parseAllowedHttpsUrl(
  '/profile',
  'https://trusted.example'
);

console.log(target.href);
~~~

Key points:

- `new URL(raw, base)` handles both absolute and relative URLs.
- `protocol` restricts the scheme; do not implicitly accept `javascript:`, `data:`, `file:`, `blob:`, or other schemes when expecting web HTTPS URLs.
- `origin` includes normalized scheme, hostname, and port.
- Userinfo is rejected to avoid URLs that mislead users or logging systems.
- Use the **exact validated `URL` object** for subsequent actions.

If multiple paths on the same origin need to be allowed, check `pathname` with explicit route rules after parsing. Never turn this into a hostname prefix check.

### 6.3 Allowing internal paths only

If the business logic only needs to redirect to an internal route, require the resolved URL to remain same-origin with the application:

~~~js
function safeInternalDestination(raw) {
  const base = new URL('https://app.example.com/');
  const target = new URL(raw, base);

  if (target.origin !== base.origin) {
    throw new Error('Only same-origin destinations are allowed');
  }

  if (target.username || target.password) {
    throw new Error('Userinfo is not allowed');
  }

  return target.pathname + target.search + target.hash;
}

const returnPath = safeInternalDestination('/orders?view=recent');
~~~

This rejects `//evil.example`, off-origin absolute URLs, and backslash variants after parser processing. For systems with base paths or tenant paths, add an explicit route allowlist; same-origin does not mean every route is safe.

### 6.4 Dangerous schemes and URLs in HTML

If an application accepts a URL to set an `href` attribute, checking origin alone is not enough. Permitted schemes must be decided. In particular, `javascript:` can execute script in certain navigation contexts; `data:` can create embedded documents; `file:` can access local contexts per browser permissions.

Example:

~~~js
function safeWebLink(raw) {
  const url = new URL(raw, location.origin);

  if (url.protocol !== 'https:' && url.protocol !== 'http:') {
    throw new Error('Unsupported URL scheme');
  }

  return url.href;
}

linkElement.href = safeWebLink(userSuppliedUrl);
~~~

The snippet above restricts the scheme but **does not decide which domains are trusted**. If only certain websites are permitted, add an origin allowlist. When inserting values into HTML strings or attributes via templates, you must also apply context-appropriate encoding/sanitization; URL validation does not replace HTML escaping.

## 7. URLs and browser security mechanisms

### 7.1 CORS: compare parsed origins, not arbitrary strings

CORS uses a serialized origin consisting of scheme, hostname, and port. Servers should never check:

~~~js
if (origin.includes('trusted.example')) {
  // Wrong: can match spoofed hostnames or unintended origins.
}
~~~

Instead:

- Parse and normalize `Origin` into a valid format; compare strictly against an origin allowlist.
- Never arbitrarily reflect the received `Origin` value into `Access-Control-Allow-Origin`.
- Never treat `Origin: null` as a trusted application; many opaque contexts serialize to `null`.
- If the response includes credentials, do not use wildcard `Access-Control-Allow-Origin: *`; return a single allowed origin and `Access-Control-Allow-Credentials: true` only when genuinely needed.
- Send `Vary: Origin` if responses vary by request `Origin` and may pass through caches.

CORS only governs response-reading privileges in the browser; APIs still need authentication, authorization, and CSRF protection.

### 7.2 CSP and the `base` tag can affect URL resolution

The HTML `base` tag changes the base URL used to resolve relative URLs in a document:

~~~html
<base href="https://cdn.example.net/assets/">
<a href="login">Log in</a>
~~~

The link above resolves to `https://cdn.example.net/assets/login`, not a relative route on the current origin. If an attacker can inject or alter the `base` element, many relative links/resources can be hijacked to another target.

You can restrict `base` using a response header:

~~~http
Content-Security-Policy: base-uri 'self'; object-src 'none'; frame-ancestors 'none'
~~~

`base-uri` controls which URLs are allowed in the `base` tag. It does not replace server-side URL validation or output encoding. For applications that do not need a custom base, consider `base-uri 'none'`.

Other CSP directives have distinct roles: `form-action` restricts form submission targets; `connect-src` restricts `fetch`/XHR/WebSocket; `frame-src` restricts iframes loaded by the page; `frame-ancestors` restricts which pages may embed the current document.

### 7.3 URLs in CSRF and navigation

URLs can trigger actions when a user or browser navigates to them. If a GET endpoint changes state, an external site can lure a user into opening that link. `SameSite=Lax` cookies can still accompany top-level cross-site GET navigations in many cases.

- GET/HEAD must be safe in application semantics—never transfer funds, change emails, or delete data.
- State changes require appropriate HTTP methods, CSRF tokens, or equivalent anti-CSRF mechanisms.
- Checking `Origin`/`Referer` and Fetch Metadata can provide defense in depth.
- Never rely on CORS blocking JavaScript from reading responses to conclude that requests cannot reach the server.

### 7.4 XSS: URL validation is not output encoding

A valid URL can still become dangerous if inserted into the wrong context. For instance, a query value containing HTML/JavaScript characters should not be concatenated directly into HTML:

~~~js
// Unsafe: constructs HTML from untrusted data.
container.innerHTML = '<a href="' + userInput + '">Open</a>';
~~~

A safer direction is creating DOM elements and setting properties after validating scheme/origin per business logic:

~~~js
const anchor = document.createElement('a');
anchor.textContent = 'Open';
anchor.href = safeWebLink(userInput);
container.replaceChildren(anchor);
~~~

If an application genuinely needs to render dynamic HTML, use a trusted sanitizer and appropriate CSP/Trusted Types policies. **URL parsing, HTML escaping, JavaScript string escaping, and CSS escaping are different tasks**; never use one encoding function for all contexts.

## 8. Safe URL handling checklist

When URLs come from users, query parameters, APIs, or configurations, follow this workflow:

1. **Identify URL type:** absolute, relative, scheme-relative, or scheme-specific URL?
2. **Choose a trusted base URL:** never resolve relative URLs against a user-controlled base.
3. **Parse with platform standards:** use WHATWG `URL` in browser/Node.js or an appropriate parser on the backend.
4. **Validate scheme:** allow only genuinely needed schemes; for standard web links, prefer HTTPS.
5. **Validate exact origin/host:** including scheme, hostname, and port; avoid prefix/substring checks.
6. **Validate userinfo:** reject username/password in URLs unless required by business logic.
7. **Normalize consistently:** handle dot segments, percent-encoding, slashes/backslashes, and Unicode with one uniform rule set across the stack.
8. **Validate path/query:** routes and parameter cardinality must be explicit; never allow gateway and application to interpret differently.
9. **Use the validated result:** do not re-parse or re-decode with a different library before use.
10. **Encode for the output context:** query values, path segments, HTML attributes, and JavaScript strings are distinct contexts.
11. **Control redirects and base URLs:** allowlist targets; restrict the `base` tag with CSP when appropriate.
12. **Test end-to-end:** browser → CDN/proxy → server → framework → router; safely log canonical values and never log secrets in URLs.

## 9. Hands-on: observing how the URL parser normalizes

This lab parses strings locally only and **sends no network requests**. Use built-in Node.js.

### 9.1 Create `url-confusion-lab.mjs`

~~~js
const base = 'https://app.example.com/a/b';

const inputs = [
  '/login',
  '../admin',
  '//evil.example/path',
  'https://trusted.example@attacker.test/login',
  'https://trusted.example.attacker.test/',
  'https://app.example.com:443/account',
  'https://app.example.com:8443/account',
  '/a/%2e%2e/admin',
  '/a%2Fadmin',
  '/a%252Fadmin',
  '\\\\evil.example/path',
  'https://例え.テスト/path'
];

for (const input of inputs) {
  try {
    const url = new URL(input, base);
    console.log({
      input,
      href: url.href,
      origin: url.origin,
      protocol: url.protocol,
      username: url.username,
      hostname: url.hostname,
      port: url.port,
      pathname: url.pathname,
      search: url.search
    });
  } catch (error) {
    console.log({ input, error: error.message });
  }
}
~~~

Run:

~~~bash
node url-confusion-lab.mjs
~~~

### 9.2 What to observe

| Input | Question to answer |
|---|---|
| //evil.example/path | Where does the scheme come from? Does the host change? |
| https://trusted.example@attacker.test/login | What is the hostname? Which part does `trusted.example` belong to? |
| https://trusted.example.attacker.test/ | Why can prefix checks fail here? |
| https://app.example.com:443/account | Why can the default port disappear? |
| https://app.example.com:8443/account | Which component causes the origin to differ? |
| /a/%2e%2e/admin | How does the URL parser handle encoded dot segments? |
| /a%2Fadmin | Does the path preserve the encoded slash? Could the backend handle it differently? |
| /a%252Fadmin | How many decodes are needed to become a slash? |
| \\evil.example/path | How are backslashes interpreted by the HTTP/HTTPS parser? |
| Unicode hostname | What form does the hostname canonicalize to? |

### 9.3 Test repeated query parameters

Run the following in Node.js:

~~~js
const params = new URLSearchParams(
  'role=user&role=admin&q=C%2B%2B+security'
);

console.log('first role:', params.get('role'));
console.log('all roles:', params.getAll('role'));
console.log('query:', params.get('q'));
~~~

Explain why a middleware reading the first value and a controller reading the last value can introduce an authorization or business-logic vulnerability.

### 9.4 Test the redirect filter yourself

Use the following inputs to test the `safeInternalDestination()` helper from section 6:

~~~text
/orders
../account
//attacker.example/path
https://attacker.example/path
https://app.example.com@attacker.example/
\\attacker.example/path
javascript:alert(1)
data:text/html,hello
~~~

A proper helper must parse the URL with a trusted base and reject any origin different from the application origin, while also disallowing inappropriate schemes. Add explicit route validation if the application only permits a specific set of paths.

## 10. Common mistakes and fixes

| Mistake | Impact | Fix |
|---|---|---|
| Checking URLs with `startsWith`/`includes` | Misses userinfo, spoofed hostname suffixes, ports, and schemes | Parse and compare exact origin/hostname fields |
| Using relative URLs without a trusted base | URLs can resolve to another host | Use a base from trusted configuration, parse, and compare origin |
| Multiple decoding | Bypasses path validation, routing, or file checks | Decode once; standardize parsers and canonical paths |
| Gateway and app decode slashes differently | Authorization checks route A while router handles route B | Define encoding rules end-to-end and test across layers |
| Checking only hostname while ignoring scheme/port | Allows HTTP or unintended ports | Compare full origins |
| Accepting `Origin: null` as a trusted frontend | Opens access to unwanted opaque origins | Do not allowlist `null` for credentialed data |
| Reading one query value while another layer reads another | Parameter pollution, flawed permissions/logic | Standardize duplicate keys; use matching parser/cardinality |
| Building queries with string concatenation | `&`, `=`, `+` alter structure | Use `URLSearchParams` |
| Trusting Unicode hostnames by visual appearance | Homograph/phishing attacks | Canonicalize hostnames and allowlist exact ASCII forms |
| Accepting all schemes | Can pass `javascript:`, `data:`, or unwanted schemes into sinks | Allowlist protocols per business logic |
| Trusting default `base` tag behavior | Relative URLs diverted to another target | CSP `base-uri`, control markup and URLs |
| Assuming URL encoding replaces HTML escaping | DOM XSS in attribute or HTML contexts | Encode/sanitize per output context; use safe DOM APIs |
| Assuming CORS blocks navigation/CSRF | Forms/links can still dispatch requests | CSRF tokens, SameSite, request checks, and server authorization |

## 11. Self-check questions

**Question 1.** What is the hostname of the URL `https://trusted.example@attacker.test/`?

**Answer:** `attacker.test`. The `trusted.example` part sits in userinfo before `@`.

**Question 2.** Why is `raw.startsWith('https://trusted.example')` not a safe allowlist check?

**Answer:** It can match `https://trusted.example.attacker.test/` or a URL containing userinfo `https://trusted.example@attacker.test/`. You must parse the URL and compare the exact origin.

**Question 3.** Do `https://app.example.com:443/` and `https://app.example.com/` have the same origin?

**Answer:** Yes, in the normalized URL model because 443 is the default port for HTTPS. Non-default ports such as 8443 create a different origin.

**Question 4.** Why can `%252e%252e%252fadmin` be dangerous when passing through two decoding layers?

**Answer:** Decoding once yields `%2e%2e%2fadmin`; decoding a second time yields `../admin`. If validation and consumption occur at different decoding stages, path validation can be bypassed.

**Question 5.** Is the fragment `#section` sent in an HTTP request?

**Answer:** Normally no. Fragments are handled client-side and are not part of the request target sent to the server.

**Question 6.** Is `encodeURIComponent()` an HTML sanitizer?

**Answer:** No. It encodes a URL component; it does not replace HTML attribute escaping, JavaScript string escaping, or a sanitizer.

**Question 7.** How should a query with `role=user&role=admin` be handled?

**Answer:** Define key cardinality. If only one value is allowed, reject duplicate keys; ensure all layers use the same parser and rules. Never derive roles from query parameters to grant privileges.

**Question 8.** Can a CORS allowlist use `origin.includes('example.com')`?

**Answer:** No. Parse/normalize and compare the exact origin including scheme, host, and port. Never arbitrarily reflect origins and never trust `null` for sensitive APIs.

**Question 9.** Is a URL `//evil.example/path` an internal path?

**Answer:** Not necessarily. It is a scheme-relative URL; when resolved against an HTTPS base, it points to `https://evil.example/path`. Parse with a trusted base and check the origin.

**Question 10.** If an application has validated a URL with a standard parser, can it be inserted directly into `innerHTML`?

**Answer:** No. URL validation is not HTML sanitization. Use DOM APIs and `textContent`/validated attributes; if dynamic HTML is required, use a sanitizer and appropriate CSP/Trusted Types.

## 12. Takeaway

URL confusion usually stems not from a single strange character, but from **disagreement across the steps of parsing, decoding, normalizing, validating, and consuming**. A secure system must ensure every layer agrees on the exact destination and route.

Remember four principles:

1. **Parse before trusting:** use a standard URL parser; never split strings manually to determine host/origin.
2. **Normalize consistently:** do not double decode; align slashes, dot segments, Unicode, and duplicate queries between proxy and application.
3. **Validate structurally:** scheme, origin, hostname, port, userinfo, path, and query cardinality must conform to policy.
4. **Apply context-specific defenses:** URL validation, CORS, CSRF protection, HTML escaping, CSP, and Trusted Types address different classes of risk.

## References

- [WHATWG URL Standard](https://url.spec.whatwg.org/)
- [MDN — URL API](https://developer.mozilla.org/en-US/docs/Web/API/URL)
- [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams)
- [MDN — encodeURIComponent()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/encodeURIComponent)
- [OWASP — Input Validation Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html)
- [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html)
- [OWASP — HTTP Parameter Pollution](https://owasp.org/www-community/attacks/HTTP_Parameter_Pollution)
- [MDN — Content Security Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/CSP)
