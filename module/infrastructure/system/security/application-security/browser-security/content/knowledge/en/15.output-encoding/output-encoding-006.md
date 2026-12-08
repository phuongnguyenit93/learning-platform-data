# URL encoding: encoding data for the right context to protect web applications

## Learning objectives

After this lesson, the learner will be able to:

1. Explain percent-encoding and distinguish a full URL, path segment, query parameter, fragment, and form data.
2. Choose the right JavaScript API: `encodeURIComponent()`, `encodeURI()`, `URLSearchParams`, and `URL`.
3. Understand UTF-8, reserved characters, space representations, and double encoding risks.
4. Distinguish URL encoding from HTML attribute encoding, JavaScript string encoding, and CSS encoding.
5. Prevent DOM XSS, open redirects, and URL injection by parsing, validating, allowlisting, and only then rendering or navigating.
6. Verify behavior using Chrome DevTools and build safe URLs on frontend/backend.

> **Context:** The Browser Security module analyzes boundaries between the browser, origin, cookies, and web applications, while practicing XSS, CSRF, and clickjacking defense using CSP, Trusted Types, security headers, and empirical verification. URL encoding is part of output encoding: data must be represented properly for the URL component receiving it, after which you still must validate the URL and encode for HTML/JavaScript/CSS contexts if the URL is embedded in those contexts.

## 1. What is URL encoding?

URL encoding generally refers to **percent-encoding**: representing a byte with a percent sign followed by two hexadecimal digits. For example, a space in a URL component can be represented as `%20`; a UTF-8 character may require multiple `%HH` sequences.

```text
Original text:  hello world
Encoded value:  hello%20world

Original text:  café
UTF-8 bytes:    63 61 66 C3 A9
Encoded value:  caf%C3%A9
```

URL encoding allows data to be transmitted inside URL structure without accidentally becoming a URL component delimiter. It is **not secret encoding**, is not encryption, and does not by itself make a URL trustworthy.

### A URL has multiple components

```text
https://shop.example.test:8443/products/search?q=red%20shoes&sort=price#results
└───── scheme ─────┘ └──────── host ────────┘ └port┘ └path┘ └──── query ────┘ └fragment┘
```

| Component | Example | Data handling required |
| --- | --- | --- |
| Scheme | `https:` | Protocol; must be checked against policy |
| Authority/host | `shop.example.test:8443` | Host/port; never construct from untrusted strings |
| Path segment | `red%20shoes` | Encode data for each individual segment |
| Query parameter | `q=red%20shoes` | Encode name/value of each parameter |
| Fragment | `#results` | Encode fragment value if dynamic data is included |

**Crucial rule:** do not blindly encode the entire URL. If you encode the whole URL, delimiters such as `://`, `/`, `?`, `=`, and `#` can also be turned into data, breaking structure. Build URLs using a structure-aware API, then encode each component properly.

## 2. Reserved characters and query injection

URLs have structural delimiter characters, commonly called **reserved characters**, such as:

```text
: / ? # [ ] @
! $ & ' ( ) * + , ; =
```

A character's meaning depends on its position:

- `/` separates path segments.
- `?` starts the query.
- `&` separates query parameters.
- `=` separates parameter names and values.
- `#` starts the fragment.
- `@` plays a role in authority/userinfo.

If user data contains `&` and is concatenated directly into a query, it can introduce unintended parameters.

Unsafe:

```js
const search = "red&admin=true";
const url = "/search?q=" + search;
console.log(url);
// /search?q=red&admin=true
```

The server may interpret this as two parameters: `q=red` and `admin=true`. Use the URL API:

```js
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", "red&admin=true");
console.log(url.href);
// https://current-host.example/search?q=red%26admin%3Dtrue
```

`URLSearchParams` encodes parameter values using form URL encoding rules during serialization, keeping `&` and `=` inside the data rather than turning them into new delimiters.

## 3. Choosing the right JavaScript API for the purpose

### `encodeURIComponent()`: a single data component

Use for an isolated value such as a query value, path segment, or fragment component:

```js
const value = "red shoes & bags";
const encoded = encodeURIComponent(value);
console.log(encoded);
// red%20shoes%20%26%20bags
```

This API encodes characters that could alter component structure. It leaves some characters such as `! ' ( ) * - _ . ~` untouched; if strict RFC 3986 normalization is required for a specific application, define the policy and test the corresponding encoder.

### `encodeURI()`: an already structured URL

`encodeURI()` is meant for an already structured URI, preserving many required delimiters:

```js
const uri = "https://shop.example.test/search?q=red shoes&sort=price";
console.log(encodeURI(uri));
// https://shop.example.test/search?q=red%20shoes&sort=price
```

`encodeURI()` does **not** encode delimiters such as `?`, `&`, or `=`. If untrusted data is concatenated into a URL before calling this API, the data can still alter the URL structure. Therefore, this API does not replace building URLs component by component.

### `URL` and `URLSearchParams`: preferred for dynamic URLs

```js
const url = new URL("https://api.example.test/search");
url.searchParams.set("q", "café & tea");
url.searchParams.set("page", "2");
url.searchParams.set("sort", "newest");
console.log(url.href);
// https://api.example.test/search?q=caf%C3%A9+%26+tea&page=2&sort=newest
```

`URLSearchParams` uses `application/x-www-form-urlencoded` rules when serializing queries: spaces typically become `+`, while literal plus signs are encoded as `%2B`. Browsers/servers parsing the corresponding query restore the exact value.

| API | Use when | Avoid when |
| --- | --- | --- |
| `encodeURIComponent(value)` | Encoding an isolated component | Encoding an entire full URL |
| `encodeURI(uri)` | Encoding an already structured URI | Protecting untrusted data concatenated alongside delimiters |
| `URLSearchParams` | Creating/serializing query parameters | Building authorities or complex path segments |
| `new URL(input, base)` | Parsing and constructing structured URLs | Replacing scheme/host/redirect policy checks |

### Encoding path segments individually

If an ID is placed inside a path segment, encode that specific segment:

```js
const productId = "sku/42 blue";
const path = "/products/" + encodeURIComponent(productId);
console.log(path);
// /products/sku%2F42%20blue
```

Do not encode the entire path after joining segments, because the slashes separating routes would also be encoded. Check how reverse proxies, web servers, and framework routers handle encoded slashes; some systems reject or decode them at different stages.

## 4. Spaces, plus signs, and UTF-8

There are two common representations of a space:

| Context | Space typically serializes to |
| --- | --- |
| URI component percent-encoding | `%20` |
| `application/x-www-form-urlencoded` query | `+` |

Do not blindly replace every `+` with a space unless you know which data format the parser is processing. In form encoding, a literal plus sign must be represented as `%2B`.

```js
const params = new URLSearchParams();
params.set("q", "C++ tutorial");
console.log(params.toString());
// q=C%2B%2B+tutorial
console.log(new URLSearchParams("q=C%2B%2B+tutorial").get("q"));
// C++ tutorial
```

Percent-encoding represents **bytes**, not Unicode characters directly. Web URL APIs use UTF-8 to convert Unicode strings into bytes before percent-encoding. For example, `é` has UTF-8 bytes `C3 A9`, so it is represented as `%C3%A9`.

When handling URLs across frontend and backend:

- Standardize on UTF-8.
- Decode only the exact number of times defined by the protocol; do not decode repeatedly on a whim.
- Do not compare an encoded string against a decoded string without normalizing both consistently.
- Test Unicode normalization if the application uses usernames, slugs, or IDs containing Unicode characters.

## 5. Double encoding and canonicalization

**Double encoding** occurs when an already percent-encoded value gets encoded again:

```js
const once = encodeURIComponent("a/b");
console.log(once); // a%2Fb
const twice = encodeURIComponent(once);
console.log(twice); // a%252Fb
```

`%25` represents the percent sign. When one layer decodes once, the result may still contain `%2F`; the next layer decoding again produces a slash. If proxies, frameworks, and applications decode a different number of times, the same input can be interpreted as different routes.

Variants such as:

```text
../admin
%2e%2e%2fadmin
%252e%252e%252fadmin
```

may be normalized or decoded differently by different layers. Do not rely on URL encoding as a path traversal defense. The server must parse requests consistently, normalize per the framework, verify resource authorization, and avoid decoding a value a second time after the framework has already decoded it.

**Canonicalization** is converting data to a standard form before comparison/policy evaluation. You must specify clearly which components are normalized, where decoding happens, and how many times. Never write multiple replace/decode layers to "clean" URLs.

## 6. URL encoding does not replace validation

Percent-encoding only changes how data is represented. It does not determine whether a URL is safe to navigate to, fetch, embed, or redirect to.

| Scheme | Example | Assessment |
| --- | --- | --- |
| `https:` | `https://docs.example.test` | Generally suitable for web links if host is allowed |
| `http:` | `http://docs.example.test` | Can cause downgrade/mixed content; usually disallowed for sensitive links |
| `javascript:` | `javascript:alert(1)` | Can execute script in supporting contexts; never accept from untrusted data |
| `data:` | `data:text/html,...` | Can contain active content; do not allow arbitrarily |
| `blob:` | `blob:https://app.example.test/...` | Temporary URL created by environment; use only when app flow controls the source |
| `mailto:`/`tel:` | `mailto:support@example.test` | Can be intentionally allowed for corresponding links |

A `javascript:...` payload does not become safe merely because some characters were percent-encoded. Browsers may parse, normalize, or decode URLs at different stages; inspect the scheme after parsing with the URL API and enforce an allowlist.

### Validate URLs before use

Example allowing only HTTPS and two trusted documentation hosts:

```js
const allowedHosts = new Set([
  "docs.example.test",
  "support.example.test"
]);

function getTrustedExternalUrl(input) {
  let url;
  try {
    url = new URL(input);
  } catch {
    return null;
  }

  if (url.protocol !== "https:") return null;
  if (!allowedHosts.has(url.hostname)) return null;
  if (url.username || url.password) return null;

  return url;
}

const safeUrl = getTrustedExternalUrl(userSuppliedUrl);
if (safeUrl) {
  link.href = safeUrl.href;
} else {
  // Do not render link; display an error or use a default internal destination.
}
```

If policy permits custom ports, check `url.port` explicitly. The example above only allowlists hostname and HTTPS; if the application allows only default ports, add an appropriate port condition. The URL parser normalizes hostnames; the allowlist must contain normalized values matching the defined policy.

**Do not use `hostname.endsWith("example.test")`** to validate hosts; an exact set is best. `evil-example.test` or `example.test.attacker.test` are not permitted hosts.

## 7. Preventing open redirects

Open redirects occur when an application redirects users to an externally controlled URL:

```js
// WRONG: target URL taken directly from query string
const next = new URLSearchParams(location.search).get("next");
if (next) {
  window.location.assign(next);
}
```

An attacker can send a link to the application's real domain with `next=https://evil.test/login`; the user sees the trusted domain initially but is redirected to a spoofed page.

### Safe approach: allow only specific internal paths

```js
const allowedPaths = new Set([
  "/account",
  "/orders",
  "/checkout/complete"
]);

function getSafeInternalPath(value) {
  if (typeof value !== "string") return null;
  if (!value.startsWith("/") || value.startsWith("//")) return null;

  let url;
  try {
    url = new URL(value, window.location.origin);
  } catch {
    return null;
  }

  if (url.origin !== window.location.origin) return null;
  if (!allowedPaths.has(url.pathname)) return null;
  return url.pathname + url.search + url.hash;
}

const destination = getSafeInternalPath(
  new URLSearchParams(location.search).get("next")
);

if (destination) {
  window.location.assign(destination);
}
```

In a real application, path allowlists need to account for dynamic routes and permitted queries. Verification is also needed at the **server redirect endpoint**; checking only in JavaScript does not protect backend redirect endpoints. Also test normalized URL variants, encoded separators, and proxy/framework slash handling rules.

If the product must redirect to multiple partner domains, configure an exact server-side origin allowlist, restrict to the HTTPS scheme, and validate the final URL against policy. Do not use wildcards or substrings.

## 8. Contextual output encoding: is the URL inside HTML, JavaScript, or CSS?

URL encoding is one layer in the processing chain. When a URL is placed into HTML, JavaScript, or CSS, you must also handle the **outer output context**.

### URL in an HTML attribute

```html
<a href="https://docs.example.test/search?q=red%20shoes">
  Search docs
</a>
```

There are two separate tasks:

1. Build the URL and properly encode query/path components.
2. HTML-attribute-encode the URL value when rendering into `href` (modern template frameworks typically escape attributes automatically).

If a URL value contains quotes, ampersands, or angle brackets and is concatenated directly into an HTML string, it can cause HTML injection even if the query component was partially encoded. Never disable template auto-escaping.

Prefer DOM APIs:

```js
const link = document.createElement("a");
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);
link.href = url.href;
link.textContent = "Search results";
document.querySelector("#results").append(link);
```

DOM APIs avoid manual HTML concatenation; you still need to validate the URL if the destination comes from untrusted input.

### URL in JavaScript

Do not insert untrusted strings directly into inline JavaScript code:

```html
<!-- WRONG: data can break out of string/script context -->
<script>
  const next = 'USER_INPUT';
</script>
```

Prefer loading data via JSON/APIs or attaching values to the DOM using safe APIs. If data must be serialized into a script, use a JSON serializer compatible with the template engine and ensure characters capable of closing the script tag in the HTML parser are escaped; calling `JSON.stringify` alone does not automatically protect all HTML template contexts.

### URL in CSS

Do not concatenate untrusted input directly into CSS:

```css
/* Do not build CSS by concatenating input strings */
.preview {
  background-image: url("USER_INPUT");
}
```

CSS has its own parser and escaping rules. If you need to display a user-selected image, validate scheme/host/type per policy and assign through an appropriate DOM/CSS API; do not treat URL encoding as CSS escaping.

### Output encoding selection table

| Where data is placed | Measure |
| --- | --- |
| Query parameter | `URLSearchParams` or `encodeURIComponent` for the value |
| A path segment | `encodeURIComponent` for the segment; check encoded slash rules |
| Full URL | URL parser/builder; validate scheme, host, port, and redirect policy |
| HTML `href`/`src` attribute | Build URL first, then apply HTML attribute encoding or DOM property |
| JavaScript string/script | Serialize data per context; prefer avoiding dynamic inline scripts |
| CSS value/`url()` | CSS-specific handling; avoid concatenating CSS from untrusted input |

## 9. Java backend examples

### Use a URI builder instead of string concatenation

With Spring, `UriComponentsBuilder` can be used to construct URLs:

```java
import org.springframework.web.util.UriComponentsBuilder;

String url = UriComponentsBuilder
    .fromUriString("https://api.example.test/search")
    .queryParam("q", userQuery)
    .queryParam("page", page)
    .build()
    .encode()
    .toUriString();
```

The builder manages URL structure and encodes components via the API; you still need to validate host/scheme if the base URL or redirect target comes from untrusted data. Base URLs should come from server configuration, not arbitrarily from requests.

### Java URLEncoder is not a generic URL encoder

`URLEncoder` in Java encodes according to **`application/x-www-form-urlencoded`** rules, suitable for form/query parameter values in corresponding contexts. It is not a tool for encoding full URLs or path segments:

```java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String value = "red shoes & bags";
String encoded = URLEncoder.encode(value, StandardCharsets.UTF_8);
// red+shoes+%26+bags
```

When using it for query parameters, let a URI builder manage delimiters and values rather than manually concatenating the entire URL. Do not use form-encoded output as a path segment without explicitly confirming the desired rules.

## 10. Verifying with Chrome DevTools

Perform these exercises in a test application or local page you control.

### Exercise A — Query parameter with delimiter characters

In the Console:

```js
const input = "red&admin=true + café";
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", input);
console.log(url.href);
console.log(url.searchParams.get("q"));
```

Verify:

1. Network tab: the request URL contains one `q` parameter with the encoded value.
2. The server receives `q` matching the exact input string.
3. No unexpected `admin` parameter appears.

### Exercise B — Comparing encoders

```js
const value = "a/b?c=d&e=f + café";
console.table({
  component: encodeURIComponent(value),
  uri: encodeURI(value),
  form: new URLSearchParams({ q: value }).toString()
});
```

Observe which delimiters are preserved and which become data. Explain why `encodeURI` is unsuitable for encoding an isolated query value.

### Exercise C — Testing disallowed URL schemes

With the validation function from section 6, test:

```js
[
  "https://docs.example.test/guide",
  "http://docs.example.test/guide",
  "javascript:alert(1)",
  "data:text/html,example",
  "https://docs.example.test.attacker.test/",
  "https://user@docs.example.test/"
].map(value => ({
  value,
  accepted: Boolean(getTrustedExternalUrl(value))
}));
```

Only HTTPS URLs with exact allowlisted hosts and no userinfo are accepted under the sample policy.

### Exercise D — Testing open redirects

Test `next` values with an array in the Console:

```js
[
  "/account",
  "//evil.test/",
  "https://evil.test/",
  "/%2f%2fevil.test/",
  "/orders"
].map(value => ({
  value,
  accepted: Boolean(getSafeInternalPath(value))
}));
```

Record which values are accepted by the path allowlist function. Verify on the server as well because URL parsers and proxies/frameworks can normalize encoded separators under their own rules.

### Test matrix

| Test case | Input | Expected result |
| --- | --- | --- |
| Query with ampersand | `red&admin=true` | Single `q` value, no extra `admin` parameter |
| Query with literal plus | `C++` | Server-side decoded value remains `C++` |
| Query with Unicode | `café` | Accurate UTF-8 round-trip |
| Path segment with slash | `sku/42` | Slash encoded inside segment; verify server routing |
| Dangerous URL scheme | `javascript:` | Rejected by scheme allowlist |
| Spoofed host | `docs.example.test.attacker.test` | Rejected by exact host allowlist |
| External redirect URL | `https://evil.test/` | Rejected by same-origin/path policy |
| Double encoding | `%252e%252e%252f` | Not decoded repeatedly; verify canonicalization on server |
| HTML attribute injection | Data containing quotes/ampersands | Template/DOM API creates no unintended attributes |

## 11. Common mistakes and fixes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Using `encodeURI` for query values | `&` and `=` can remain delimiters | Use `URLSearchParams` or `encodeURIComponent` |
| Encoding an entire URL with `encodeURIComponent` | URL turns into a single data string, losing structure | Build URLs with the URL API |
| Concatenating input into query/path before encoding | Query injection or altered routing | Encode each component before adding to the URL |
| Relying on URL encoding to stop XSS in HTML | Does not protect HTML/JS/CSS contexts | Encode for the exact output context or use DOM APIs |
| Encoding without validating scheme | `javascript:` or unwanted schemes can still be used | Parse URL and allowlist protocol |
| Checking hosts via substring | Accepts spoofed hosts | Compare exact hostname/origin |
| Decoding multiple times | Creates delimiters or path traversal after another decode layer | Normalize once per protocol, avoid re-decoding |
| Using `URLEncoder` for full URLs/paths | Spaces and delimiters handled with form semantics | Use a URI builder or component-appropriate encoder |
| Trusting a percent-encoded URL as safe | Encoding does not verify destination or access rights | Validate URL, authorize server-side |
| Checking redirects only on the frontend | Server redirect endpoints can still be abused | Validate redirect destinations on the server |

## 12. Reinforcement questions

**Q1.** Why is `encodeURIComponent("red&admin=true")` more suitable than `encodeURI()` when the value is placed in query parameter `q`?

**Answer:** A query value is a data component. `encodeURIComponent` encodes `&` and `=` so they do not create new parameters; `encodeURI` preserves many URL delimiters.

**Q2.** `URLSearchParams` can turn spaces into `+`. Is this a bug?

**Answer:** No. This is the serialization rule of `application/x-www-form-urlencoded`; corresponding parsers decode it properly. Literal plus signs are encoded as `%2B`.

**Q3.** If a URL contains `%252F`, should the server keep decoding until no `%` remains?

**Answer:** No. Repeated decoding can turn data into delimiters across layers and cause canonicalization/path traversal bugs. Determine the exact number of decodes per framework/protocol.

**Q4.** Can a partially percent-encoded `javascript:alert(1)` URL be assumed safe to assign to `href`?

**Answer:** No. Encoding is not validation. Parse the URL, check protocol/host against an allowlist, and only then assign to the DOM.

**Q5.** Does an already-encoded URL query value require HTML attribute encoding when rendered into `href`?

**Answer:** Yes. URL component encoding handles URL structure; HTML attribute encoding protects the outer HTML context. The two steps address two different parsers.

## 13. Summary

URL encoding is how data is represented per **URL component**. Use `URL`/`URLSearchParams` to build structured URLs, `encodeURIComponent` for an isolated component, and `encodeURI` only for an already structured URI. Understanding UTF-8, spaces, reserved characters, and avoiding double encoding ensures requests are interpreted consistently across browsers, proxies, and backends.

Encoding does not replace validation or authorization. Before navigating or rendering a URL, parse and validate scheme, host, port, and redirect targets; when placing a URL into HTML/JavaScript/CSS, continue handling the exact output context. For secure applications, combine this handling with CSP, Trusted Types, server-side checks, and practical verification with DevTools.

## References

1. [WHATWG — URL Standard](https://url.spec.whatwg.org/): URL structure, parser, percent-encoding, and `URLSearchParams`.
2. [RFC 3986 — Uniform Resource Identifier (URI): Generic Syntax](https://www.rfc-editor.org/rfc/rfc3986): reserved characters and percent-encoding.
3. [MDN — encodeURIComponent()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/encodeURIComponent): encoding a URI component.
4. [MDN — encodeURI()](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/encodeURI): encoding an already structured URI.
5. [MDN — URLSearchParams](https://developer.mozilla.org/en-US/docs/Web/API/URLSearchParams): handling query parameters and form serialization.
6. [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html): contextual output encoding and XSS prevention.
7. [OWASP — Unvalidated Redirects and Forwards Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html): controlling redirect destinations.
