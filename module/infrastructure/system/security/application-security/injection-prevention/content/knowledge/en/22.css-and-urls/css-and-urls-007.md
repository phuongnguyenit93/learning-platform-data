# Contextual URL Encoding

## Learning Objectives

After completing this lesson, you will be able to:

- Explain **contextual URL encoding**: data must be encoded according to the exact position where it is used; there is no single "escape URL" function for every case.
- Distinguish **path segment, query key/value, fragment, whole URL**, and URLs embedded inside **HTML attributes, DOM, JavaScript, or CSS**.
- Use `URL`, `URLSearchParams`, and `encodeURIComponent` in JavaScript alongside corresponding Python/Java APIs to construct structured URLs.
- Identify why **percent-encoding does not replace scheme/origin allowlists**, resource access controls, HTML output encoding, CSS sanitization, or SSRF protection.
- Spot string concatenation bugs, double-encoding, double-decoding, path traversal, open redirects, dangerous URL schemes, and multi-parser data transitions.
- Write tests ensuring URLs preserve `&`, `?`, `#`, `+`, `/`, `%`, and Unicode as data without introducing unintended syntax.

This lesson belongs to the **CSS and URLs** chapter, module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. The module studies injection flaws where untrusted data is interpreted as commands, queries, or executable syntax: SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. Here, the primary boundary is **data → URL parser**, and the subsequent boundary may be **URL → HTML/CSS/JavaScript/DOM parser**. Each step requires protection tailored to its own syntax.

## 1. Why Is Contextual URL Encoding Needed?

Suppose a search feature receives:

~~~text
An & Bình? #1
~~~

If the application concatenates directly into a URL:

~~~js
// INTENTIONALLY WRONG: data may be parsed as URL syntax.
const href = "/search?q=" + userSearchTerm;
~~~

Result:

~~~text
/search?q=An & Bình? #1
~~~

`&` may be interpreted as a query parameter separator; `#` starts a fragment. Characters carrying business meaning have been treated as **control syntax**.

Proper approach:

~~~js
const url = new URL("/search", "https://app.example");
url.searchParams.set("q", "An & Bình? #1");

console.log(url.toString());
// https://app.example/search?q=An+%26+B%C3%ACnh%3F+%231
~~~

With `URLSearchParams`, spaces are represented as `+` in form-style query serialization; `&` becomes `%26`, and `#` becomes `%23`. A URL parser reading it back restores the exact original data value.

**Practical definition:** Contextual URL encoding means **representing a value as literal data within the exact URL component**, so that it cannot create delimiters, fields, or structure the caller did not intend to allow.

## 2. A URL Has Multiple Components

~~~text
https://app.example:443/profiles/u_123?tab=orders&q=An#details
└─┬─┘ └────┬─────┘ └┬┘ └───────┬──────┘ └──────┬───────┘ └──┬───┘
scheme     host     port        path            query       fragment
~~~

| Component | Example | Risk when passing raw input |
| --- | --- | --- |
| Scheme | `https:` | Switching to an out-of-policy protocol |
| Host/port | `app.example:443` | Routing to a target outside approved origins |
| Path | `/profiles/u_123` | Adding segments, dot-segments, or altering routes |
| Query key | `q` | Selecting unpermitted business parameters |
| Query value | `An` | `&`, `=`, `#` alter query structure |
| Fragment | `#details` | Altering navigation target or client-side state |
| Whole URL | `https://...` | Valid URL yet unpermitted destination |

The **origin** of an HTTP(S) URL is determined by **scheme, hostname, effective port**. Path/query/fragment are not part of origin; conversely, **matching origin does not mean the user is authorized for every path**.

## 3. Multi-Parser Flow

~~~mermaid
flowchart TD
  U["User, DB, file, API, AI"] --> V["Controlled parse/decode"]
  V --> Q["Schema/range validation + authorization"]
  Q --> D["Pure data business value"]
  D --> C{"Where is the value placed?"}
  C -->|"Query"| P1["URLSearchParams"]
  C -->|"Path segment"| P2["Validate ID + component encoding"]
  C -->|"Fragment"| P3["Validate/serialize fragment"]
  C -->|"Whole destination"| P4["Parse + scheme/origin policy"]
  P1 --> S["Serialized URL"]
  P2 --> S
  P3 --> S
  P4 --> S
  S --> O{"Next sink?"}
  O -->|"HTML href"| H["Attribute encoding / template"]
  O -->|"DOM"| DOM["URL property + safe DOM API"]
  O -->|"CSS url(...)"| CSS["Asset allowlist + CSS grammar"]
  O -->|"JavaScript"| JS["JS/HTML context serializer"]
  O -->|"Redirect/fetch"| R["Destination/network policy"]
~~~

There are three **independent** decisions:

1. Which **URL component** holds the value, and how is it serialized?
2. Is the **destination URL** permitted under scheme/origin/route/resource policies?
3. Into which **output language** is the complete URL placed, and does it need that language's encoder?

Never call a single escape function to substitute for all three.

## 4. Encoder/API Selection Matrix

| Where data is placed | Recommended approach | What is insufficient |
| --- | --- | --- |
| Query value | `URLSearchParams.set` or query builder | `encodeURI(value)` |
| Query key | Fixed/allowlisted keys, query builder | Accepting arbitrary key names |
| Path segment | Validate public ID + component encoding | Accepting raw filesystem paths |
| Fragment | Section/fragment policy + URL API | Assigning fragment then `innerHTML` |
| Whole URL | Parse with `URL`, check scheme/origin | Encoding entire URL with `encodeURIComponent` |
| HTML `href`/`src` | URL policy then quoted HTML attribute encoding | Only percent-encoding queries |
| DOM link/image | URL policy, `a.href`/`img.src` | Building raw HTML via `innerHTML` |
| CSS `url(...)` | Asset registry, CSS class/typed API | Applying `CSS.escape` indiscriminately |
| JavaScript source | Avoid concatenating raw data; use JS/HTML serializer | Generic HTML escaping |
| HTTP redirect | URL destination policy, framework redirect API | Only encoding `next` query |
| Server-side fetch | Network allowlist/SSRF controls | Syntactically valid URL |

## 5. Percent-Encoding Is a Representation, Not an Access Check

Percent-encoding represents a byte with `%` followed by two hexadecimal digits:

~~~text
Space in path component        → %20
&                              → %26
#                              → %23
?                              → %3F
/ as data within a segment     → %2F
Literal %                      → %25
"ì" as UTF-8 bytes             → %C3%AC
~~~

Encoders typically convert Unicode to **UTF-8** and percent-encode necessary bytes. Not every character needs encoding in every context; certain delimiters serve syntactic roles when in their proper positions.

Percent-encoding **does not**:

- Protect secrets or prove data trustworthiness.
- Grant permission to read files/records.
- Verify a URL scheme/host is permitted.
- Stop the backend from decoding and consuming data in another syntax.
- Replace HTML attribute escaping, CSS/JS context defenses, or SSRF policies.

## 6. `encodeURI` Differs from `encodeURIComponent`

~~~js
const value = "An & Bình? #1";

console.log(encodeURIComponent(value));
// An%20%26%20B%C3%ACnh%3F%20%231
~~~

`encodeURIComponent` fits a **component** because it encodes delimiters like `&`, `?`, `#`, and `/`. By contrast, `encodeURI` preserves many delimiters so an already-structured URL keeps working.

~~~js
// Do not use for an arbitrary query value:
const unsafe = "/search?q=" + encodeURI(userTerm);

// Do not use when the goal is a whole navigation URL:
const wrong = encodeURIComponent(
  "https://app.example/search?q=abc"
);
~~~

The preferred tool for queries is `URLSearchParams`. For whole destinations, parse and validate the URL rather than merely encoding it.

## 7. Query Values: `URLSearchParams` Handles Individual Components

~~~js
const VALID_SORTS = new Set(["recent", "oldest", "relevant"]);

function buildSearchUrl(term, sort) {
  if (typeof term !== "string" ||
      term.length < 1 || term.length > 120) {
    throw new Error("Invalid term");
  }
  if (!VALID_SORTS.has(sort)) {
    throw new Error("Invalid sort");
  }

  const url = new URL("/search", "https://app.example");
  url.searchParams.set("q", term);
  url.searchParams.set("sort", sort);

  return url.toString();
}
~~~

Example:

~~~js
const url = new URL(buildSearchUrl("An & Bình? #1", "recent"));

console.log(url.searchParams.get("q"));
// An & Bình? #1

console.log(url.searchParams.get("sort"));
// recent
~~~

`set` replaces existing values for a key, while `append` adds a value. If the backend handles repeated query keys, define explicit behavior; never rely on framework discrepancies for access control.

## 8. Plus Signs and Spaces in Queries

`URLSearchParams` uses form-style encoding:

~~~js
new URLSearchParams({ q: "An Bình" }).toString();
// q=An+B%C3%ACnh

encodeURIComponent("An Bình");
// An%20B%C3%ACnh
~~~

Both representations decode back to space when parsed appropriately. However, literal plus signs must be encoded:

~~~js
new URLSearchParams({ q: "C++" }).toString();
// q=C%2B%2B

new URLSearchParams("q=C++").get("q");
// "C  " because + in form-encoded queries means space
~~~

Never pass a raw string containing `+` into a constructor expecting **query syntax** when intending a value. Use `set("q", rawValue)`.

## 9. Query Keys Are Also a Business Decision

Anti-pattern:

~~~js
// Query value is encoded, yet the client still chooses the key name.
const query = userChosenKey + "=" +
  encodeURIComponent(userTerm);
~~~

If the backend recognizes sensitive keys like `admin`, `debug`, or `role`, letting users choose keys causes **parameter confusion**. Instead:

- Define fixed keys in code.
- If dynamic keys are needed, use an enum/allowlist of business fields.
- Use a URL builder to serialize.
- Have the backend validate types and repeated keys.
- Enforce authorization by principal + resource + action, not by having a well-formed query string.

**Foundation takeaway:** Encoding **values** properly is insufficient if users still control **field names, URL syntax, or action privileges**.

## 10. Path Segments: A Value Must Not Create New Segments

Suppose a route has the shape `/profiles/{publicId}`. If raw input is concatenated into the path:

~~~js
// DISCOURAGED: /, ?, and # can alter URL structure.
const path = "/profiles/" + rawPublicId;
~~~

For server-issued public IDs, enforce a narrow schema before constructing the segment:

~~~js
function buildProfilePath(publicId) {
  if (typeof publicId !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(publicId)) {
    throw new Error("Invalid ID");
  }
  return "/profiles/" + encodeURIComponent(publicId);
}
~~~

`encodeURIComponent` protects a single component, yet ID validation is what restricts resource-name selection. For business-specific Unicode/slash names, define route contracts, URL builders, and tests against the real router.

## 11. Encoded Slashes, Dot Segments, and Path Traversal

Variants to test:

~~~text
../private
%2e%2e%2fprivate
%252e%252e%252fprivate
a%2fb
~~~

A request may traverse **URL parser → reverse proxy → router → handler → filesystem**. Each layer may normalize/decode differently; a validator checking representation A while the sink uses representation B can be bypassed.

Key defenses:

1. Clients send a **resource ID**, never a raw filesystem path.
2. Server looks up metadata by ID and verifies owner/tenant/permission.
3. Real file paths are resolved within server-managed storage.
4. Guard against symlinks, hardlinks, and TOCTOU per threat model.
5. Align decoding policies across proxy/router/handler.
6. Test encoded separators and dot segments on the actual deployment stack.

**Percent encoding is neither a filesystem sandbox nor authorization.**

## 12. `URL.pathname` Does Not Replace Validation and Permissions

~~~js
const url = new URL("https://app.example/");
const id = "u_123";

if (!/^[A-Za-z0-9_-]{1,48}$/.test(id)) {
  throw new Error("Invalid ID");
}

url.pathname = "/profiles/" + encodeURIComponent(id);
// https://app.example/profiles/u_123
~~~

URL parsers apply path-normalization rules; servers/routers may decode and route differently. Assigning `pathname` does not prevent traversal if values are not validated as business IDs.

## 13. Fragments and DOM-Based XSS

Fragments follow `#` and are normally not sent to the HTTP server:

~~~text
https://app.example/docs#introduction
~~~

When a fragment is merely a section ID, enforce a narrow contract:

~~~js
function buildSectionUrl(id) {
  if (typeof id !== "string" ||
      !/^[A-Za-z][A-Za-z0-9_-]{0,63}$/.test(id)) {
    throw new Error("Invalid section");
  }
  const url = new URL("/docs", "https://app.example");
  url.hash = encodeURIComponent(id);
  return url.toString();
}
~~~

Never treat fragments as trusted just because they never reach the server. Avoid:

~~~js
// UNSAFE: fragment becomes HTML source.
preview.innerHTML = location.hash.slice(1);

// Appropriate text sink if displaying plain characters:
preview.textContent = location.hash.slice(1);
~~~

If decoding a fragment into Unicode text, handle malformed percent sequences and still use a text sink; decoders do not replace DOM protections.

## 14. Whole URLs Are Not Components

~~~js
encodeURIComponent(
  "https://partner.example/checkout?order=123"
);
// https%3A%2F%2Fpartner.example%2Fcheckout%3Forder%3D123
~~~

The output is no longer a navigable absolute URL. For a **whole destination**, parse the URL, validate scheme, origin/host/port, credentials, redirect policy, and permissions, then serialize the result. When embedding it into HTML/CSS/JavaScript, apply the **encoder specific to the enclosing parser**.

## 15. Scheme Policy: Encoding Does Not Block Dangerous Destinations

These schemes are commonly disallowed in internal links:

~~~text
javascript:alert(1)
data:text/html,Hello
file:///some/local/path
~~~

A perfectly HTML-escaped URL can still point to an out-of-policy scheme. Example allowing only same-origin HTTPS:

~~~js
const APP_ORIGIN = "https://app.example";

function requireInternalUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 || raw.length > 2048 ||
      raw !== raw.trim() ||
      /[\u0000-\u001f\u007f]/.test(raw)) {
    throw new Error("Invalid URL");
  }

  let url;
  try {
    url = new URL(raw, APP_ORIGIN);
  } catch {
    throw new Error("Malformed URL");
  }

  if (url.protocol !== "https:" ||
      url.origin !== APP_ORIGIN ||
      url.username !== "" ||
      url.password !== "") {
    throw new Error("Destination not allowed");
  }

  return url.toString();
}
~~~

This is an **illustrative policy**. If a product accepts external links, build dedicated scheme/host allowlists and test redirect chains, privacy, and real behavior.

## 16. Origin Is Scheme + Hostname + Effective Port

For origin `https://app.example`:

| Destination | Evaluation |
| --- | --- |
| `https://app.example/help` | Potentially allowed |
| `https://app.example:443/help` | Same default HTTPS port |
| `http://app.example/help` | Different scheme |
| `https://app.example:8443/help` | Different port |
| `https://app.example.attacker.test/help` | Different host |
| `https://shop.app.example/help` | Different subdomain |
| `//other.example/help` | Protocol-relative different host |
| `https://app.example@other.example/path` | True host is `other.example` |
| `javascript:alert(1)` | Disallowed scheme |

Never use `startsWith("https://app.example")` to check origins. For userinfo, URL parsers separate username from hostname:

~~~js
const parsed = new URL(
  "https://app.example@other.example/path"
);
console.log(parsed.hostname); // other.example
console.log(parsed.username); // app.example
~~~

URL parsing must rely on standard libraries, never splitting strings on `@` or `/`. A valid origin also **does not grant access to every route**.

## 17. URLs in HTML `href` Need Two Layers of Encoding

Suppose a query URL has been serialized:

~~~text
https://app.example/search?q=An+%26+B%C3%ACnh&sort=recent
~~~

In HTML source, the attribute value should be encoded for the **HTML attribute context**:

~~~html
<a href="https://app.example/search?q=An+%26+B%C3%ACnh&amp;sort=recent">
  View results
</a>
~~~

- **URL query encoding** keeps `An & Bình` inside one query value.
- **HTML attribute encoding** keeps the full URL inside `href="..."`.

Use template autoescaping with a URL-policy-validated value:

~~~html
<!-- Developer-managed template source -->
<a href="{{ approved_href }}">View results</a>
~~~

Fix attribute names and quote values; never pass data into `onclick`, `srcdoc`, or client-selected attribute names.

## 18. DOM URL Properties Avoid Building Raw HTML

~~~js
const link = document.createElement("a");
link.href = requireInternalUrl("/help?q=abc");
link.textContent = "Help";
document.getElementById("links").appendChild(link);
~~~

The DOM property receives a URL string; `textContent` places the label into a text node. Yet `href` does not check scheme/origin automatically: `requireInternalUrl` remains necessary.

Avoid:

~~~js
// UNSAFE: data is interpreted by the HTML parser.
links.innerHTML = '<a href="' + userProvidedUrl + '">Open</a>';
~~~

Similarly for images, use `img.src = approvedImageUrl` and evaluate content/asset/privacy policies. HTTPS alone does not prove an image is authorized.

## 19. `srcset` Is a Grammar of Resource Lists

~~~html
<img
  src="/assets/cover-1x.webp"
  srcset="/assets/cover-1x.webp 1x, /assets/cover-2x.webp 2x"
  alt="Cover image"
>
~~~

`srcset` contains a list of URLs, commas, and descriptors. Letting clients send raw strings lets them control **multiple resources and list structure**, not just one URL component.

Better design:

- Clients select an image ID or variant ID.
- Server checks owner/tenant, file type, and asset storage.
- Application builds candidates from fixed variants.
- Never let clients dictate raw comma-separated `srcset`.
- `srcdoc` is HTML document source, not a URL to percent-encode.

**URL/HTML takeaway:** Percent-encoding, destination validation, and HTML/DOM output encoding protect **distinct boundaries**.

## 20. CSS `url(...)`: A URL Inside the CSS Language

CSS has syntax:

~~~css
.banner {
  background-image: url("/assets/banner.webp");
}
~~~

An app letting clients dictate **raw CSS declarations** or CSS `url(...)` snippets opens multiple boundaries:

- **URL destination:** is fetching this resource permitted?
- **CSS parser:** quotes, parentheses, delimiters, and escape sequences can alter declarations.
- **Privacy/content policy:** is the external resource appropriate?

Pattern to avoid:

~~~js
// DISCOURAGED: user controls entire CSS.
node.setAttribute("style", userRawStyle);

styleElement.textContent =
  ".banner { background-image: url(" + userUrl + "); }";
~~~

Narrower design: let users pick a **theme/asset ID**, while code selects CSS classes and URLs.

~~~js
const CLASS_BY_THEME = Object.freeze({
  default: "banner-default",
  ocean: "banner-ocean",
  sunset: "banner-sunset"
});

function applyTheme(node, theme) {
  if (typeof theme !== "string" ||
      !Object.hasOwn(CLASS_BY_THEME, theme)) {
    throw new Error("Unsupported theme");
  }

  node.classList.remove(
    "banner-default", "banner-ocean", "banner-sunset"
  );
  node.classList.add(CLASS_BY_THEME[theme]);
}
~~~

CSS for fixed classes is authored and reviewed in stylesheets. If dynamic image URLs are unavoidable, enforce URL policies, context-appropriate CSS serialization, and browser tests; **`encodeURIComponent` is not a CSS escaper**.

## 21. `CSS.escape` Serves Specific CSS Purposes Only

For example, `CSS.escape` is useful when constructing a selector from an identifier:

~~~js
const selected = document.querySelector(
  "#" + CSS.escape(userControlledId)
);
~~~

Never assume `CSS.escape(rawCssUrl)` turns a raw URL into a safe CSS value or protects an entire stylesheet.

For dynamic styles, prefer fixed properties and **bounded typed values**:

~~~js
function setCardWidth(node, widthPx) {
  if (!Number.isInteger(widthPx) ||
      widthPx < 120 || widthPx > 640) {
    throw new Error("Invalid width");
  }
  node.style.width = widthPx + "px";
}
~~~

Permission to set a pixel width must never become permission to submit arbitrary CSS source.

## 22. JavaScript Source Uses a Different Parser from URLs

When placing a URL into an inline script:

~~~html
<script>
  // NEVER concatenate raw URLs into source string literals.
  const destination = "RAW_USER_URL";
</script>
~~~

data crosses the **HTML parser** (closing the `script` element) and then the **JavaScript parser** (quotes, backslashes, tokens). A percent-encoded URL does not protect those two layers.

Preferred solution: return a JSON API response and use URL/DOM APIs in client JavaScript. If bootstrapping JSON inside server-rendered HTML is required, use a **JS/HTML context-aware serializer**.

~~~js
function serializeForHtmlScript(value) {
  // Illustrates handling '<' when embedding JSON inside a script element.
  // Production should use a vetted framework serializer.
  return JSON.stringify(value).replace(/</g, "\\u003c");
}

const data = {
  destination: requireInternalUrl("/reports/u_123")
};

const encodedData = serializeForHtmlScript(data);
~~~

When embedding `encodedData` in `<script>`, verify the template engine does not decode or transform it in a way that undoes protection. Avoid raw inline interpolation whenever a JSON endpoint is viable.

## 23. URLs Inside URLs: Each Encoding Layer Has a Purpose

A link wrapper:

~~~text
https://app.example/redirect?next=<destinationUrl>
~~~

Here, the **whole destination URL** is a **query value of the outer URL**.

~~~js
const destination = requireInternalUrl(
  "/dashboard?tab=recent"
);

const wrapper = new URL(
  "/redirect",
  "https://app.example"
);

wrapper.searchParams.set("next", destination);
console.log(wrapper.toString());
~~~

When the backend reads `next` via a query parser, it gets back the **destination URL text**. The backend must validate the destination per redirect policy rather than assuming "query-encoded means safe."

Intentional URL-as-query-value encoding differs from accidentally double-encoding one value by confusing raw values with serialized text.

## 24. Open Redirect: Query Encoding Does Not Validate Destinations

Example:

~~~text
GET /redirect?next=https%3A%2F%2Fother.example%2F
~~~

The query encoding is completely valid, yet if the server freely redirects to that destination, the app suffers from an **open redirect**.

Express example:

~~~js
app.get("/redirect", (req, res) => {
  const next = requireInternalUrl(req.query.next);
  res.redirect(302, next);
});
~~~

For production code:

- Handle duplicate query keys, array/object types, and empty values.
- Allow only flow-appropriate routes rather than accepting every internal path implicitly.
- Validate redirects/callbacks and authorization.
- Never construct raw `Location` headers directly from input.
- If external destinations are a feature, use explicit host/origin allowlists and check multi-step redirects.

This is a **destination control** risk, not merely a URL encoding bug.

## 25. SSRF: Valid URLs Can Still Lead Servers to Forbidden Resources

When the backend uses a user-supplied URL to **fetch** data, evaluate **Server-Side Request Forgery (SSRF)**. A valid HTTPS URL does not automatically lack access to internal networks.

Policies may require:

- Feature-specific scheme/hostname/port allowlists.
- Post-DNS-resolution address checks rejecting loopback/private/link-local/privileged networks.
- Mitigations against DNS rebinding and redirects to other targets, per architecture.
- Egress firewalls/proxies and least-privilege OS accounts.
- Never forwarding internal credentials or cookies to untrusted hosts.
- Timeouts, max redirects, downloaded byte caps, content-type checks, and concurrency limits.

Percent-encoding preserves URL structure, yet **never governs which host/IP the server is allowed to call**.

## 26. Decoding and Canonicalization Must Be Consistent

A value can take multiple forms:

~~~text
/    → %2F    → %252F
&    → %26    → %2526
.    → %2E    → %252E
~~~

Across the flow:

~~~text
Client → CDN/proxy → framework router → handler → downstream service
~~~

layers may decode/normalize differently. If validation inspects representation A while the final sink consumes representation B, delimiters can reappear after passing checks.

Defenses:

1. Clearly designate which layer decodes URL/form/JSON.
2. Never decode repeatedly searching for the "real data."
3. Validate the **business value** after parsing and before use.
4. Never pass an already percent-encoded string into an API expecting raw values that will encode it again.
5. For paths/resources, enforce backend routing and authorization using real resource identifiers.
6. Test together with the deployed reverse proxy/router/versions.

## 27. Double Encoding Corrupts Data and Creates New Boundaries

~~~js
const once = encodeURIComponent("An & Bình");
// An%20%26%20B%C3%ACnh

const twice = encodeURIComponent(once);
// An%2520%2526%2520B%25C3%25ACnh
~~~

If the server decodes once, it gets `%20` and `%26` tokens instead of the original data; if a downstream service decodes again, semantics shift.

Principles:

- Store **raw validated business values**.
- Hand raw query values to `URLSearchParams`.
- Distinguish `rawValue`, `serializedComponent`, and `wholeUrl` in variable names and contracts.
- Encode an extra layer only when a **URL is genuinely a query value of another URL** or similar nesting demands it.
- Test round-trips with real parsers instead of guessing via string inspection.

## 28. Unicode and IDN

With Vietnamese text:

~~~js
const term = "Bình".normalize("NFC");
const url = new URL("/search", "https://app.example");

url.searchParams.set("q", term);

const decoded = new URL(
  url.toString()
).searchParams.get("q");

console.log(decoded === term); // true
~~~

Beyond UTF-8 percent-encoding, determine:

- Whether and when Unicode normalization is applied.
- Size limits by bytes, code points, or grapheme clusters.
- Whether public IDs are opaque ASCII keys or user-supplied Unicode names.
- Whether control/bidi/zero-width characters are permitted.
- How IDN hostnames are canonicalized/Punycode-encoded.
- Whether display URLs can differ from actual destinations.

Use standard URL parsers and test concrete hostname policies. Never rely on substrings of Unicode hostnames.

## 29. Python: `quote` and `urlencode` Serve Different Contexts

~~~python
from urllib.parse import quote, urlencode

term = "An & Bình? #1"

query = urlencode({
    "q": term,
    "sort": "recent"
})

url = "https://app.example/search?" + query
print(url)
# https://app.example/search?q=An+%26+B%C3%ACnh%3F+%231&sort=recent
~~~

For path segments:

~~~python
from urllib.parse import quote

public_id = "u_123"

if not (
    isinstance(public_id, str)
    and 1 <= len(public_id) <= 48
    and public_id.isascii()
    and all(c.isalnum() or c in "_-" for c in public_id)
):
    raise ValueError("Invalid ID")

path = "/profiles/" + quote(public_id, safe="")
~~~

Notes:

- `urlencode` uses form-style query serialization (spaces typically become `+`).
- `quote(value, safe="")` encodes slashes when part of a single segment's data, yet **does not handle path traversal/authorization** for the app.
- `urllib.parse.urlsplit` parses URLs without acting as a scheme/origin/SSRF policy.
- URLs embedded in HTML still require HTML attribute output encoding.

## 30. Java: `URLEncoder` Is Typically for Form-Style Queries

~~~java
import java.net.URLEncoder;
import java.nio.charset.StandardCharsets;

String term = "An & Bình? #1";

String queryValue = URLEncoder.encode(
    term,
    StandardCharsets.UTF_8
);

String url = "https://app.example/search?q=" + queryValue;
~~~

`URLEncoder` normally uses `+` for spaces per `application/x-www-form-urlencoded`. Do not use it as a **general path-segment encoder** or whole-URL validator.

In Java, prefer URI builders whose APIs distinguish path segments from query parameters; pass raw component values per the builder's contract and test against double encoding.

Pseudocode for the desired API style:

~~~text
builder
  .pathSegment("profiles")
  .pathSegment(validatedId)
  .queryParam("q", rawTerm)
  .build()
~~~

This is not a guaranteed signature for a specific Java library. Use the actual API of your project's dependency and verify outputs across routers/backends.

## 31. Node.js: End-to-End URL Construction

A profile search feature:

~~~js
const ORIGIN = "https://app.example";

function validateProfileId(id) {
  if (typeof id !== "string" ||
      !/^[A-Za-z0-9_-]{1,48}$/.test(id)) {
    throw new Error("Invalid ID");
  }
  return id;
}

function validateTerm(term) {
  if (typeof term !== "string") {
    throw new Error("Invalid term");
  }

  const value = term.normalize("NFC");
  if ([...value].length < 1 ||
      [...value].length > 120 ||
      /[\u0000-\u001f\u007f]/u.test(value)) {
    throw new Error("Invalid term");
  }
  return value;
}

function buildProfileSearchUrl(id, term) {
  const publicId = validateProfileId(id);
  const q = validateTerm(term);

  const url = new URL(
    "/profiles/" + encodeURIComponent(publicId),
    ORIGIN
  );
  url.searchParams.set("q", q);

  return url.toString();
}
~~~

Round-trip result:

~~~js
const href = buildProfileSearchUrl("u_123", "An & Bình? #1");
const parsed = new URL(href);

console.log(parsed.pathname);              // /profiles/u_123
console.log(parsed.searchParams.get("q")); // An & Bình? #1
~~~

This code **does not itself enforce authorization** on profiles, check filesystem storage, or secure URLs when placed into HTML/DOM/CSS/JS. Those are separate steps in the application.

**Practical takeaway:** URL builders must work alongside destination validation, output contexts, authorization, and resource bounds.

## 32. Unit Tests: Query Round-Trip and Preventing Structure Modification

With JavaScript `node:test`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("preserves query value with &, ?, #, and Unicode", () => {
  const term = "An & Bình? #1";
  const url = new URL(buildProfileSearchUrl("u_123", term));

  assert.equal(url.origin, "https://app.example");
  assert.equal(url.pathname, "/profiles/u_123");
  assert.equal(url.searchParams.get("q"), term);
  assert.equal(url.searchParams.has("admin"), false);
  assert.equal(url.hash, "");
});

test("delimiters do not introduce new params or fragments", () => {
  const term = "x&admin=true#fragment";
  const url = new URL(buildProfileSearchUrl("u_123", term));

  assert.equal(url.searchParams.get("q"), term);
  assert.equal(url.searchParams.has("admin"), false);
  assert.equal(url.hash, "");
});

test("literal plus signs are preserved", () => {
  const url = new URL(buildProfileSearchUrl("u_123", "C++"));
  assert.equal(url.searchParams.get("q"), "C++");
});

test("ID cannot control path grammar", () => {
  for (const id of [
    "../admin", "a/b", ".", "..", "a?b", "%2F", ""
  ]) {
    assert.throws(() => buildProfileSearchUrl(id, "hello"));
  }
});

test("type and length validation", () => {
  assert.throws(() => buildProfileSearchUrl(null, "hello"));
  assert.throws(() => buildProfileSearchUrl("u_123", ""));
  assert.throws(() => buildProfileSearchUrl("u_123", "a\nb"));
  assert.throws(() => buildProfileSearchUrl(
    "u_123", "x".repeat(121)
  ));
});
~~~

These tests confirm **raw value → serialized URL → parsed value** preserves semantics. They do not prove the backend checked permissions or that HTML/CSS/JS output sinks are safe.

## 33. Unit Tests: URL Destination Policy

For `requireInternalUrl` from section 15:

~~~js
test("allows HTTPS internal destination", () => {
  assert.equal(
    requireInternalUrl("/help?q=abc"),
    "https://app.example/help?q=abc"
  );
});

test("rejects out-of-policy schemes or origins", () => {
  for (const raw of [
    "javascript:alert(1)",
    "data:text/html,hello",
    "http://app.example/help",
    "https://app.example:8443/help",
    "https://app.example.attacker.test/help",
    "https://app.example@other.example/",
    "//other.example/help",
    "https://other.example/help",
    "  https://app.example/help  "
  ]) {
    assert.throws(() => requireInternalUrl(raw));
  }
});

test("URL parser normalizes HTTPS default port", () => {
  assert.equal(
    requireInternalUrl("https://app.example:443/help"),
    "https://app.example/help"
  );
});
~~~

For features permitting external destinations, define policies matching that feature rather than defaulting every product to same-origin.

## 34. Real Browser and Backend Testing

An integration suite should trace from input request to the **final parser**:

1. Create an HTML link whose `href` has multiple query parameters and `&`; verify DOM attributes are not split incorrectly.
2. Query values containing `&`, `=`, `?`, `#`, `+`, `%`, and Unicode arrive intact on the server.
3. Invalid IDs never route the backend to another profile or asset.
4. `javascript:` and out-of-policy schemes are blocked even when HTML escaping is correct.
5. Fragments never enter `innerHTML` or `eval`.
6. Raw CSS, `srcset`, and inline JS interpolation never arise from user data.
7. Passing serialized URLs through another query builder does not cause unintended double encoding.
8. Proxy/router/handler handle encoded slashes and dot segments consistently.
9. Redirect chains never escape the allowlist across hops.
10. Server-fetched URLs connect only to approved network destinations.
11. URLs referencing another tenant's files/records are denied despite valid syntax.
12. URLs originating from DBs, queues, AI, or imported files are still validated at new sinks.

Tests must observe more than string equality: verify **DOM, actual HTTP requests, `Location` headers, route selection, resource permissions, and side effects**.

## 35. Contextual URL Encoding Test Matrix

| Boundary | Input/case | Expectation |
| --- | --- | --- |
| Query value | `An & Bình` | Does not create a new query key |
| Query value | `x=y` | Equals sign remains inside value |
| Query value | `C++` | Literal plus signs round-trip |
| Query value | `? # %` | Does not alter fragment/path |
| Query value | Unicode | UTF-8 round-trips cleanly |
| Query key | Key not in allowlist | Rejected |
| Duplicate keys | `role=user&role=admin` | Backend enforces policy |
| Path segment | `u_123` | Single valid segment |
| Path segment | `../admin` | Rejected |
| Path segment | `a/b` or `%2F` | Does not alter route |
| Fragment | Valid section ID | Never becomes DOM HTML source |
| Whole URL | HTTPS on right origin | Allowed only per policy |
| Whole URL | HTTP/different port | Rejected |
| Whole URL | Host sharing origin prefix | Rejected |
| Whole URL | `javascript:`, `data:` | Rejected if outside policy |
| Whole URL | Userinfo `@` | Host not misidentified |
| HTML `href` | URL with `&` and quotes | Quoted attribute + HTML encoding |
| DOM URL property | Policy-checked URL | Avoids HTML string parser |
| CSS `url(...)` | Input trying to alter declaration | Rejects raw CSS |
| `srcset` | Arbitrary commas/descriptors | Cannot control candidate list |
| JavaScript | URL containing script-like text | Context-appropriate serializer |
| Redirect | `next` targeting external host | No open redirect |
| Server fetch | Out-of-policy host/IP | No SSRF |
| Double encode | String with repeated `%25` | Does not corrupt raw value |
| Double decode | Encoded separators | Does not bypass route/permissions |
| Authorization | Another tenant's profile/asset | Rejected |
| Stored/AI source | Saved URL or AI-suggested URL | Not trusted implicitly |

## 36. Anti-Patterns to Spot

| Code/behavior | Issue |
| --- | --- |
| `"/search?q=" + rawTerm` | Unencoded query value |
| `encodeURI(rawTerm)` | Preserves reserved delimiters |
| `encodeURIComponent(wholeUrl)` | Wrong context for whole URLs |
| `"/files/" + userPath` | Path/traversal/access control |
| `url.pathname = rawPath` | Unvalidated route semantics |
| `raw.startsWith("https://app.example")` | Prefix does not determine host |
| Checking only `hostname` | Ignores scheme and port |
| `href="{{ userUrl }}"` without URL policy | HTML escaping does not block schemes |
| `innerHTML = '<a href="' + raw + '">'` | Raw data in HTML parser |
| CSS `url(...)` concatenating raw values | CSS grammar controlled by input |
| `srcset = rawCandidates` | Client controls resource list |
| `location.href = untrustedUrl` | Redirect/destination policy gap |
| Server HTTP client fetching arbitrary URLs | SSRF |
| Additional decoding after validation | Canonicalization mismatch |
| HTML/URL encoding before saving to DB | Double encoding and wrong context |
| Skipping permission checks after parsing | Authorization failure |
| Trusting AI URLs for valid syntax | Missing destination/role policy |

## 37. Practice Scenarios

**A — Search term with `&`:** Frontend concatenates `"/search?q=" + term` with `term="An & Bình"`.

*Analysis:* `&` can be parsed as a query delimiter. Use `URLSearchParams.set`.

**B — Query value using `encodeURI`:** Developer assumes `encodeURI` equals `encodeURIComponent`.

*Analysis:* `encodeURI` preserves many delimiters; query values need component encoders or `URLSearchParams`.

**C — Encoding a whole URL:** Developer calls `encodeURIComponent` on an absolute URL before setting `href`.

*Analysis:* Destroys absolute URL syntax. Parse/validate the whole URL, encoding individual data components separately.

**D — HTML `href` with dangerous scheme:** HTML autoescaping is enabled yet `href` holds `javascript:...`.

*Analysis:* HTML escaping is not a URL scheme policy. Validate destinations before rendering.

**E — Path `../private`:** Backend percent-encodes the filename and assumes traversal is impossible.

*Analysis:* Downstream decode/normalization can still alter paths. Use file IDs, resource lookups, auth, and storage policies.

**F — Query `C++` altered in meaning:** API concatenates raw `q=C++`, and the backend reads the two pluses as spaces.

*Analysis:* That is form-encoding semantics; `URLSearchParams` emits `C%2B%2B`.

**G — Dynamic CSS background:** User passes a full CSS URL into `url(...)`.

*Analysis:* Policies are needed for both CSS grammar and URL destinations. Prefer asset/theme IDs and CSS classes.

**H — Query-encoded URL in raw HTML:** Code concatenates `href="..."` strings directly.

*Analysis:* Quoted HTML attribute encoding or a DOM URL property is still required.

**I — `next` redirect to another host:** Query is properly encoded, yet the endpoint fails to check origin.

*Analysis:* Open redirect remains; URL encoding does not authorize destinations.

**J — Backend fetches arbitrary HTTPS URL:** The URL is syntactically valid and canonicalized.

*Analysis:* Can still be SSRF; DNS/IP/redirect/egress network policies are needed.

**K — URL from AI:** Model suggests image URLs and CSS, and the frontend drops them directly into styles.

*Analysis:* AI output is untrusted. Accept only asset IDs or policy-checked URLs, avoiding raw CSS.

**L — Double-decoded path:** Frontend encodes, proxy decodes once, handler decodes again.

*Analysis:* Layers observe different representations. Enforce a canonicalization contract and backend authorization by real IDs.

## 38. End-of-Lesson Checklist

- [ ] Identified whether values reside in a **path segment, query key/value, fragment, or whole URL**.
- [ ] Queries built via `URLSearchParams`/query builders without raw concatenation.
- [ ] Avoided `encodeURI` for query values and avoided blindly calling `encodeURIComponent` on whole URLs.
- [ ] Query keys fixed/allowlisted; repeated keys governed by backend policy.
- [ ] Path segments follow ID schemas rather than user-supplied raw filesystem paths.
- [ ] Tested encoded slashes/dots and proxy/router decoding rules.
- [ ] Inputs decoded/normalized intentionally before validation, without implicit repeated decoding.
- [ ] Avoided double-encoding already-serialized components when only one parser layer exists.
- [ ] Whole destinations verified for **scheme, origin/host, port, credentials, redirects**.
- [ ] Never used raw URL text prefixes/substrings to verify hosts.
- [ ] Disallowed schemes such as `javascript:`/`data:` rejected.
- [ ] HTML `href`/`src` use fixed names, quoted values, and HTML attribute encoding.
- [ ] Used DOM URL properties/`textContent` instead of raw HTML where appropriate.
- [ ] `srcset`, CSS `url(...)`, and JavaScript source have dedicated grammars/policies or serializers.
- [ ] Never treated `CSS.escape` as a generic CSS URL sanitizer.
- [ ] Redirect endpoints verify destinations and flow permissions.
- [ ] Server-side URL fetches enforce SSRF/network destination policies, timeouts, and quotas.
- [ ] Backend checks **principal, tenant, resource, action** even when URLs are properly encoded.
- [ ] URLs from DB, CMS, files, queues, partners, and AI are re-validated at new sinks.
- [ ] Unit tests cover round-trips for reserved characters and Unicode.
- [ ] Integration/browser tests cover HTML/DOM/CSS/JS and routes/redirects.
- [ ] Regression tests run when upgrading URL builders, frameworks, proxies, or changing URL policies.

## 39. Takeaways

- **Contextual URL encoding** keeps data inside the **exact URL component**; no single escape function works everywhere.
- **`URLSearchParams`** fits query keys/values; **component encoding** fits individual components; **URL parsers + destination policies** fit whole URLs.
- **Encoding URLs neither grants access rights nor validates destinations.** Scheme/origin checks, authorization, and redirect/SSRF policies remain necessary.
- **URLs can pass through HTML, DOM, CSS, and JavaScript parsers.** URL component encoding does not replace HTML attribute encoding, CSS policies, or JavaScript serialization.
- **Decoding/normalization must stay consistent** across browsers, proxies, routers, servers, and downstream services; avoid double encoding/decoding that shifts semantics.
- **Store business data as plain values**, encoding/serializing only at the exact sink that needs it.
- Durable defense combines **schema validation, URL builders, destination allowlists, contextual output handling, authorization, and round-trip/end-to-end testing**.
