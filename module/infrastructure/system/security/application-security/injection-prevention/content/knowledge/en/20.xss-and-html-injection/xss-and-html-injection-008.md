# URL context encoding: Context-appropriate URL encoding to prevent XSS and HTML injection

## 1. What is URL context encoding, and why not just “escape HTML”?

Web applications frequently place user-provided data into URLs: search keywords, order codes, image paths, article links, redirect URLs, pagination queries, or tracking parameters. That URL may sit in `href`, `src`, `action` attributes, be passed to DOM APIs, or be used to navigate the browser.

A simple example:

```html
<a href="/search?q=study-desk">View search results</a>
```

If `study-desk` is replaced with untrusted data, the application must keep it in the role of a **URL query parameter value**. If also building the HTML as strings, the application must keep the URL in the role of an **HTML attribute value**. And if users can supply **an entire URL**, the application must control the **protocol and target destination**.

Those three distinct questions correspond to three types of defense:

1. **URL component encoding (percent-encoding):** turns data into **a single URL component**, preventing `&`, `?`, `#`, or other delimiters from altering URL structure.
2. **HTML attribute encoding:** when writing a URL into HTML source, escapes `&`, quotes, and HTML-significant characters so it does not break out of the attribute value.
3. **URL validation and policy:** permits only **schemes, origins, hosts, paths, and navigation targets** approved by the application; never treat `javascript:` strings as safe links merely because HTML quotes were escaped.

**URL context encoding** means using the right encoding at the **data → URL component boundary**, while also applying the proper encoder for the **enclosing context**. No single encoder handles every context.

This lesson belongs to the **XSS and HTML injection** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies injection when untrusted data is interpreted as commands, queries, or executable syntax across SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection; controls include parameterization, output encoding, testing, and context-aware defense. In this chapter, URLs are a sublanguage with their own syntax and are typically embedded inside **HTML, DOM, CSS, or JavaScript** — hence every layer must be clearly distinguished.

### Learning objectives

After this lesson, readers will be able to:

- Distinguish **URL encoding**, **HTML attribute encoding**, **JavaScript string encoding**, **CSS encoding**, and **URL validation**.
- Use `URL`, `URLSearchParams`, `encodeURIComponent`, `urllib.parse.urlencode`, and `quote` in their proper roles.
- Design `href` links, `src` images, internal URLs, external URLs, and redirects where untrusted data cannot alter structure.
- Understand why `javascript:`, `data:`, `blob:`, and URLs with ambiguous user/host info require **scheme and destination allowlists**, not just percent-encoding.
- Avoid dangerous sinks such as concatenating `innerHTML`, inline event handlers, inline JavaScript, `srcdoc`, and dynamic CSS URLs.
- Test the path parser → serializer → HTML/DOM → browser, along with access permissions and operational factors.

## 2. Clearly separating URL structure and data

An HTTPS URL can consist of these components:

```text
https://docs.example.com:443/articles/intro?q=hello%20world&lang=vi#section-2
  └─scheme─┘ └──host──────┘port└──path─────┘└──query───────────┘└fragment┘
```

Meaning of some delimiters:

| Character/structure | Common role | Risk if raw data enters the wrong position |
| --- | --- | --- |
| `:` after scheme | Separates `https` from the rest | Input can choose a different scheme |
| `/` | Path hierarchy | Path data can change segment count or redirect |
| `?` | Starts query | Path data can turn into query |
| `&` | Separates query parameters | Value can inject additional parameters |
| `=` | Separates key and value in query | Parser may interpret differently from contract |
| `#` | Starts fragment | Part of input leaves the query sent to server |
| `%HH` | Byte representation via percent-encoding | Repeated decoding/encoding can change meaning |
| `@` in authority | Separates userinfo from host | Easy to misread which host is real |

Suppose a search API expects **one `q` parameter**:

```text
/search?q=<keyword>
```

If the keyword is text:

```text
desk & price=low
```

then direct concatenation creates a URL that parsers treat as multiple query components:

```javascript
// DISCOURAGED: rawQuery dictates URL query structure.
const href = "/search?q=" + rawQuery;
```

Here `&` can start another parameter, and `#` can cause the remainder to be processed as a fragment. This is **URL structure injection** and can create business-logic bugs or exploit chains if data continues into unsafe HTML/DOM.

The right approach passes the **value** into a URL builder:

```javascript
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", rawQuery);

const href = url.pathname + url.search;
// URLSearchParams handles encoding of the query value.
```

An input string containing `&` or `=` now stays within the **single value of key `q`**, without becoming a new key.

**Important:** do not interpret this example as saying every URL built with `new URL` is already safe. If input is used as an **entire URL or scheme**, you must also apply the policies covered in later sections.

## 3. Encoding, escaping, and validation: three distinct purposes

| Defense | Input | Goal | What it does not solve |
| --- | --- | --- | --- |
| **URL component encoding** | A query/path/fragment value | Prevents data from becoming URL delimiters | Does not forbid dangerous schemes if user picks whole URL |
| **HTML attribute encoding** | Completed URL placed in HTML source | Prevents breaking quotes or creating new HTML attributes | Does not forbid `javascript:` or out-of-policy URLs |
| **URL policy validation** | Untrusted URL or navigation target | Allows only valid schemes/origins/paths | Does not replace HTML escaping when interpolated into HTML strings |
| **DOM property assignment** | URL passed via DOM API | Avoids HTML source parsing when creating elements | `href` property can still hold disallowed schemes |
| **JavaScript string encoding** | Data inside JavaScript source | Prevents breaking string/program syntax | Does not replace URL encoding or URL scheme policy |
| **CSS encoding** | Value entering CSS source | Prevents breaking CSS syntax per context | Does not prove URL/resource is authorized |
| **Authorization** | Object, action, user | Controls who may read/navigate/fetch what | Does not replace syntax encoding steps |

Very important example:

```html
<!-- UNSAFE if hrefValue is freely accepted from client. -->
<a href="javascript:alert(1)">Open link</a>
```

The value `javascript:alert(1)` contains no quotes breaking the HTML attribute. Even when HTML attribute encoding is properly applied, a browser can process **this scheme under navigation semantics**, triggering script execution when the link is activated, depending on element and environment.

Therefore **“properly HTML-attribute-escaped” is insufficient when the value is an arbitrary URL**. Scheme/destination policy is required.

## 4. Safe workflow: classify context, parse, validate, build, serialize

Design along a deterministic flow:

```mermaid
flowchart TD
    A["Input from HTTP, DB, CMS, webhook, or third party"] --> B["Check type/length/intent"]
    B --> C{"What is the input?"}
    C -->|"A URL component"| D["Attach to path/query via structural API"]
    C -->|"An entire URL"| E["Parse with URL parser"]
    E --> F{"Scheme/origin/host/path allowed?"}
    F -->|"No"| G["Reject or use fixed fallback"]
    F -->|"Yes"| H["Validated URL"]
    D --> H
    H --> I{"Usage target"}
    I -->|"HTML source"| J["HTML attribute encoding or template autoescape"]
    I -->|"DOM property"| K["Assign href/src via DOM API"]
    I -->|"JS/CSS/other"| L["Use context-specific serializer and policy"]
    J --> M["Browser receives and parses"]
    K --> M
    L --> M
```

Invariants:

1. Input must not choose **URL syntax** when the contract only needs a value.
2. Complete URLs from external sources must be **parsed and checked against policy**, not merely escaped.
3. When embedded in **HTML source**, use template/encoder HTML escaping at the attribute position.
4. When constructing DOM, prefer `createElement`, `textContent`, and property assignment over concatenating `innerHTML`.
5. Never re-decode a string after validation and feed the meaning-altered version into a sink.
6. Never use a syntactically valid URL as a substitute for **authorization** checks on resources.

## 5. Percent-encoding for URL components

**Percent-encoding** represents special bytes as `%HH`. For example, a space can appear as `%20`; in queries following form-encoding rules, spaces are commonly serialized as `+`.

This is a **URL structure** mechanism, not HTML escaping. For example, `&` inside a query value should be encoded as `%26` so it is not read as a parameter separator.

### 5.1. JavaScript: `encodeURIComponent` for a single component

```javascript
const keyword = "desk & chair";
const href = "/search?q=" + encodeURIComponent(keyword);
// /search?q=desk%20%26%20chair
```

`encodeURIComponent` is suitable when a **value** is used as a URL component. It encodes many URL delimiters such as `&`, `=`, `?`, `#`, `/`; do not treat its output as cleaning a **complete** URL.

Frequently confused difference:

```javascript
const data = "red&blue?x=1";

encodeURI(data);          // Preserves certain URL delimiters.
encodeURIComponent(data); // Encodes delimiters within a component.
```

`encodeURI` is designed for **strings carrying URL structure**, intentionally leaving certain URL-meaningful characters unencoded. Using it on a query value allows `&` or `?` to alter how parsers interpret the query.

**For new code, prefer `URL`/`URLSearchParams` over manually concatenating `encodeURIComponent`** because structural APIs make positions, keys, and encoding easier to audit.

### 5.2. JavaScript: `URLSearchParams` for query values

```javascript
function buildSearchPath(rawKeyword) {
  if (typeof rawKeyword !== "string" || rawKeyword.length > 120) {
    throw new TypeError("Invalid keyword");
  }

  const url = new URL("/search", "https://app.example.com");
  url.searchParams.set("q", rawKeyword);
  url.searchParams.set("lang", "vi");

  return url.pathname + url.search;
}
```

This ensures:
- `q` and `lang` are **application-defined keys**.
- User data cannot inject a new key via `&role=admin`.
- The URL builder serializes the query portion automatically.
- `set` replaces the value for that key in the URL object rather than blindly concatenating strings.

`URLSearchParams` follows query serialization rules close to `application/x-www-form-urlencoded`, so **spaces can become `+` instead of `%20`**. Both representations can be equivalent once decoded by an appropriate query parser, yet you should not sign/canonicalize or compare raw URLs assuming byte-for-byte identity.

When an application signs URLs, define the **exact canonicalization and serialization algorithm** before signing, avoiding encoding under one rule and verifying under another.

### 5.3. Fragment (`#...`)

Fragments are not sent to the server in normal HTTP requests, yet can still be read by client JavaScript via `location.hash` to drive SPA/routers.

```javascript
const u = new URL("/manual", location.origin);
u.hash = "section 2";
const path = u.pathname + u.hash;
```

Do not conclude fragments are harmless simply because the server does not receive them. If the frontend reads fragment content and assigns it to `innerHTML` or uses it as a selector/HTML source, injection risk arises at the **client-side sink**.

## 6. Path segment encoding: filenames, IDs, and paths

If a URL has a dynamic path segment:

```text
/products/<productId>
```

then `productId` must be treated as **one segment**, not the entire path. In JavaScript:

```javascript
function productPath(productId) {
  if (typeof productId !== "string" || !/^[A-Za-z0-9_-]{1,40}$/.test(productId)) {
    throw new TypeError("Invalid product ID");
  }
  return "/products/" + encodeURIComponent(productId);
}
```

The allowlist regex here expresses the **business ID schema**. It is not a universal XSS filter; Unicode display names may need different rules, and usually **server-issued IDs** should be used instead of turning arbitrary filenames/user text into path segments.

### 6.1. Do not confuse `encodeURI` with segment encoding

```javascript
const itemId = "x/y?mode=full";

// UNSUITABLE if itemId must be one segment:
const wrong = "/products/" + encodeURI(itemId);

// ENCODES component instead of preserving slash/query syntax:
const encoded = "/products/" + encodeURIComponent(itemId);
```

However, **percent-encoding does not by itself solve path traversal**. Segments `.` and `..` have special navigation semantics; URL parsers/servers/routers can normalize dot-segment variants or decode encoded slashes at different times.

Notably, `encodeURIComponent("..")` still returns `..` — it does not turn a special path segment into a safe ID. Therefore:
- IDs must have an allowed schema and forbid special values when needed.
- Never accept raw paths to read filesystem files from clients.
- Never build access control around “URL starts with `/products/` prefix” assuming everything after it is harmless.
- Check actual permissions by **product ID in the repository**, not by path shape.
- Test path normalization and decoding across proxy, router, and backend, as they can differ.

### 6.2. Python: `quote` for path segments

```python
from urllib.parse import quote

product_id = "A/B 10"
segment = quote(product_id, safe="")
path = "/products/" + segment
# /products/A%2FB%2010
```

`safe=""` encodes `/` characters when data must remain within a single segment. Yet `quote` must not be used as a permission/path-traversal check; characters not requiring percent-encoding like dots remain untouched. Routers/servers may decode `%2F` under their own rules; applications must test real paths.

When the goal is an alphanumeric/hyphen product code, **validating ID and route by schema** before building the URL is usually clearer than letting arbitrary strings become paths.

## 7. Embedding URLs in HTML attributes: adding a layer of HTML escaping

Even when a URL is validly built, writing it into HTML source requires escaping for the **attribute context**:

```html
<a href="/search?q=desk%20chair&amp;lang=vi">Search</a>
```

In HTML source, `&amp;` represents a `&` belonging to the URL. The browser decodes HTML entities when parsing the attribute value, then processes the URL under URL rules. Without proper HTML escaping, quotes in untrusted values can close the attribute and inject extra markup/attributes.

**Order when building HTML strings manually**:

1. Build structured URL via URL/query APIs.
2. Validate scheme/destination as needed.
3. Escape the **completed serialized URL** for HTML attribute context.
4. Embed inside a **quoted** HTML attribute.

Do not run a URL encoder blindly over an entire HTML string. Do not mix HTML encoding into data **before** building the URL if doing so alters data or double-encodes.

### 7.1. Python example: query encoding first, HTML attribute escaping second

```python
from html import escape
from urllib.parse import urlencode

def build_search_html(raw_query: object) -> str:
    if type(raw_query) is not str or len(raw_query) > 120:
        raise ValueError("Invalid search query")

    href = "/search?" + urlencode({
        "q": raw_query,
        "lang": "vi",
    })

    # Escape for HTML attribute context after building URL.
    safe_href = escape(href, quote=True)
    return '<a href="' + safe_href + '">View results</a>'
```

`urlencode` constructs the query string from keys/values; `html.escape(..., quote=True)` handles `&`, quotes, and special characters when placed into an HTML attribute. The function merely illustrates encoding boundaries; in real applications, **prefer template engine autoescaping or DOM APIs** over manual HTML string concatenation.

### 7.2. Jinja2: server-built URL, autoescaped attribute

```python
from urllib.parse import urlencode
from flask import render_template

def show_search_page(search_text: str):
    if len(search_text) > 120:
        raise ValueError("Search too long")

    search_url = "/search?" + urlencode({"q": search_text})
    return render_template("search.html", search_url=search_url)
```

```jinja2
{# search.html: developer-controlled HTML template source. #}
<a href="{{ search_url }}">View results</a>
```

With appropriate HTML template autoescaping, `{{ search_url }}` is escaped for HTML source. **This does not mean any arbitrary client-supplied URL is safe.** In the example above, the URL starts with the server-chosen `/search` path; the user controls only the `q` value.

Do not use `|safe` or disable autoescape just to avoid seeing `&amp;` in HTML source. The browser resolves `&amp;` back to `&` in the attribute value; that is the desired encoding.

### 7.3. HTML attributes always need quotes

Incorrect pattern:

```html
<!-- Wrong if data is unescaped and unquoted. -->
<a href={{ dynamic_url }}>Open</a>
```

A value containing spaces or delimiters can corrupt markup. Use **quoted** attributes and default framework HTML escaping; yet never let raw URLs pass through without a scheme policy.

### 7.4. With DOM APIs, no manual HTML escaping needed

```javascript
const link = document.createElement("a");
link.textContent = "View results";

const u = new URL("/search", location.origin);
u.searchParams.set("q", userInput);

link.href = u.pathname + u.search;
document.querySelector("#results").append(link);
```

`textContent` and the `href` property avoid manually building HTML source. **Do not call `escapeHtml` before assigning `link.href`**: HTML escaping is for HTML source, not data passed directly to DOM properties.

However, calling `link.href = untrustedFullUrl` without validating scheme/origin **still poses URL semantics risks**, even without HTML parsing.

## 8. Full URLs from users: validation before placing in `href`

Some products let users save a “personal website,” article URL, or documentation link. Here **the entire URL** is user-supplied, not just one query value.

Do not handle by:

```javascript
// Insufficient: encodes/escapes without verifying protocol/destination.
const href = rawUserUrl;
link.href = href;
```

With a policy allowing only documentation links under a specific HTTPS host, use a parser and compare origins strictly:

```javascript
const APPROVED_ORIGIN = "https://docs.example.com";

function parseApprovedDocUrl(input) {
  if (typeof input !== "string" || input.length > 2048) {
    throw new TypeError("Invalid URL");
  }

  let url;
  try {
    url = new URL(input); // Accepts only parseable absolute URLs.
  } catch {
    throw new TypeError("Invalid absolute URL");
  }

  if (
    url.protocol !== "https:" ||
    url.origin !== APPROVED_ORIGIN ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new TypeError("URL destination not allowed");
  }

  return url.href;
}
```

**Why is each step needed?**

- `new URL(input)` passes the URL through a standard parser, rather than custom regex to “find the hostname.”
- `url.protocol` ensures the scheme is HTTPS, not `javascript:`, `data:`, or another form.
- `url.origin` compares normalized **scheme + host + port**; a lookalike host such as `docs.example.com.evil.example` fails the comparison.
- `username`/`password` are rejected to avoid userinfo URLs causing confusion and unwanted behavior.
- Returns the serialized `url.href`; never validate one string and reuse the unchecked raw version.

A policy allowing **all HTTPS pages** may allowlist `http:`/`https:` or HTTPS-only per business rules, though it will not restrict external destination sites. For security-sensitive navigation, an **origin/host allowlist** or internal-paths-only rule is usually needed.

**Limitations:** URL validation like the above does not verify access rights to documents at `docs.example.com`, does not control downstream redirects, and does not replace CSP, SSRF policies, or HTML source encoding if the URL enters HTML source.

## 9. URL schemes requiring attention

| Scheme/URL type | Relevant semantics | Reference policy |
| --- | --- | --- |
| `https:` | HTTPS resource/navigation | Preferred for external links after host/origin policy |
| `http:` | Unencrypted HTTP transport | Accept only with reason; prefer HTTPS |
| `javascript:` | Carries code-execution semantics at certain navigation sinks | Reject from user data in links/actions |
| `data:` | Inline data; can be HTML/SVG or other types | Do not accept freely in links/iframes; evaluate per sink |
| `blob:` | Environment-generated blob reference | Use only when actively created and lifecycle-controlled by app |
| `file:` | Environment-local resource path | Reject in public application URLs |
| `mailto:` | Triggers email handler | Allow only if business needs; validate address and params |
| `tel:` | Triggers phone handler | Allow only if needed; validate format |
| Relative URL | Resolved against base URL | Accept only when internal links are intended |
| `//`-prefixed URL | Network-path reference, inherits base scheme | Do not treat as internal path; parse and check origin |

A blacklist “merely banning the word `javascript`” is too weak: URL parsers have many normalization rules, schemes can be written in alternate casings, and browsers/engines may strip whitespace/control characters before determining scheme. Use a **post-parse scheme allowlist**, rather than trying to match every variant via regex.

### 9.1. HTML entity escaping does not neutralize dangerous schemes

HTML entities can be **decoded when HTML is parsed**. If a string is HTML-escaped yet after parsing into `href` still carries a disallowed scheme, the browser still acts under URL semantics.

Thus avoid logic like:

```javascript
// Flawed thinking: "quotes were escaped so href must be safe."
const safe = htmlEscape(untrustedFullUrl);
container.innerHTML = '<a href="' + safe + '">Open</a>';
```

Replace with **URL validation → build/serialize → use DOM or HTML attribute encoding**.

### 9.2. `data:`, SVG, and image policies

An application using `<img src=...>` may have a policy for images from an HTTPS CDN. Do not blindly allow arbitrary `data:` or SVG just to “support uploads”:

- Content type, loading path, browser behavior, and CSP dictate risk level.
- A resource may be consumed in different contexts (image, iframe, navigation, download).
- Uploaded content must be format-checked, stored on an appropriate origin/bucket, and permission-scoped.
- For images, prefer storing files internally and serving server-managed HTTPS URLs instead of accepting arbitrary URIs in `src` fields.

## 10. Build internal URLs; do not accept arbitrary redirect paths

A “back to previous page” or post-login callback feature often takes `next`, `returnUrl`, or `redirect`. This input can become an **open redirect** if the app redirects using the raw URL:

```javascript
// RISKY: client can choose redirect destination.
res.redirect(req.query.next);
```

This is primarily an **uncontrolled redirect/navigation target**, aiding phishing or attack chains; not every open redirect is XSS. Yet the same URL-handling discipline applies: **parse, validate origin/path, use only the verified result**.

Example accepting only same-origin relative/internal URLs:

```javascript
const APP_ORIGIN = "https://app.example.com";

function safeInternalReturnPath(input) {
  if (typeof input !== "string" || input.length > 1024) {
    throw new TypeError("Invalid return path");
  }

  let url;
  try {
    url = new URL(input, APP_ORIGIN);
  } catch {
    throw new TypeError("Invalid return path");
  }

  if (url.origin !== APP_ORIGIN) {
    throw new TypeError("Cross-origin redirect denied");
  }

  const allowedPaths = new Set([
    "/dashboard",
    "/profile",
    "/orders",
  ]);
  if (!allowedPaths.has(url.pathname)) {
    throw new TypeError("Redirect path not approved");
  }

  return url.pathname + url.search + url.hash;
}
```

`new URL(input, APP_ORIGIN)` resolves inputs pointing to other origins, including network-path references like `//another.example`. Checking `url.origin` blocks cross-origin navigation, while `allowedPaths` reduces redirecting to **unintended internal routes**.

**Note:** this is a very narrow policy example. If the target route takes another URL, performs a second redirect, or requires authorization, same-origin checks alone do not prove the final outcome is safe. Test redirect chains and permissions per real application.

### 10.1. Do not compare URLs with `startsWith`

```javascript
// DISCOURAGED: "https://docs.example.com.evil.test"
// shares the same prefix as a trusted URL.
if (rawUrl.startsWith("https://docs.example.com")) {
  allow(rawUrl);
}
```

Likewise, bare `endsWith("example.com")` can accept hosts lacking boundary checks. For host policies, use a parser and **compare structured `hostname`/`origin`**. If subdomains are permitted, match **exact hostname or dot-boundary**, and verify which domains your organization actually controls.

### 10.2. Misleading userinfo and host parts

```text
https://docs.example.com@other.example/path
```

In this URL, the part before `@` can be **username/userinfo**, while the actual host sits after `@`. Humans reading by eye may mistake `docs.example.com` as the destination. A URL parser splits fields accurately; never extract hostnames via naive string splitting.

## 11. DOM XSS: right DOM APIs do not fix bad URLs

Suppose code creates a link:

```javascript
const a = document.createElement("a");
a.textContent = "Documentation";
a.href = userProvidedUrl;
document.body.append(a);
```

Benefit: `textContent` does not turn the label into HTML, and property assignment avoids manual markup concatenation. Yet **`a.href` carries URL semantics**; a dangerous scheme can still exist.

Version aligned with an external link policy:

```javascript
const a = document.createElement("a");
a.textContent = "Documentation";
a.href = parseApprovedDocUrl(userProvidedUrl);
a.target = "_blank";
a.rel = "noopener noreferrer";
document.body.append(a);
```

`rel="noopener noreferrer"` is an additional defense when opening new tabs; it **does not replace scheme validation**. Many modern browsers imply `noopener` in some cases, yet declaring it explicitly keeps policy clear.

### 11.1. `setAttribute` does not filter schemes automatically

```javascript
a.setAttribute("href", userProvidedUrl);
```

This API avoids HTML string concatenation yet **does not confirm the URL is allowed**. Distinguishing *immune to HTML parser injection* from *immune to URL scheme injection* is essential when reviewing DOM code.

### 11.2. Avoid `innerHTML` when only creating a link

```javascript
// DISCOURAGED: label and URL can break HTML syntax.
container.innerHTML =
  '<a href="' + rawUrl + '">' + rawLabel + "</a>";
```

The fix uses `document.createElement`, `textContent`, and a validated URL. If HTML source must be generated on the server, use an autoescaping template and URL policy; never apply partial fixes like escaping `rawLabel` while leaving `rawUrl` raw.

## 12. React, Vue, and template frameworks: autoescape differs from URL policy

UI frameworks normally escape values in text/attribute bindings, or use DOM property setters. This helps prevent **HTML source injection**, yet you should not assume they safely block all URL schemes or behave identically across versions.

React example showing how to pass a validated URL:

```jsx
function ExternalDocsLink({ rawUrl, title }) {
  let href = null;
  try {
    href = parseApprovedDocUrl(rawUrl);
  } catch {
    return <span>{title}</span>;
  }

  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {title}
    </a>
  );
}
```

The key is not that the framework itself acts as a URL sanitizer. **Application policy** is enforced first via `parseApprovedDocUrl`, the `title` label is handled by the framework as text, and `href` receives only approved results.

In Vue or other frameworks, the same idea applies:

```html
<!-- safeHref has been parsed/validated by application logic. -->
<a :href="safeHref">{{ label }}</a>
```

Do not use escape-bypass paths such as `dangerouslySetInnerHTML`, `v-html`, or equivalents to assemble raw URLs and labels when only a link is needed. Those APIs reopen HTML parsing surfaces.

## 13. Common URL attributes and policy differences

| Attribute/sink | How is data used? | Defense direction |
| --- | --- | --- |
| `a[href]` | Navigation target | Validate scheme/origin, use attribute escape or DOM |
| `img[src]` | Image loading URL | Only images from allowed sources; verify format/upload |
| `script[src]` | JavaScript loading URL | Never let clients choose; use deployment-managed assets |
| `link[href]` | CSS/stylesheet/resource | Asset allowlist; policy by `rel` |
| `iframe[src]` | Embedded page | Origin policy, sandbox, frame permissions |
| `form[action]` | Form submission target | Fixed routes or allowlist; auth/CSRF |
| `video[src]`, `audio[src]` | Media resource | Permitted media sources, size limits |
| `source[srcset]`, `img[srcset]` | List of URLs + descriptors | Dedicated parser/structure; never concatenate raw lists |
| `meta[http-equiv=refresh]` | Refresh/redirect syntax | Avoid free-form input in refresh content |
| SVG `href`/`xlink:href` | URL/reference in SVG | Account for SVG semantics and separate policy |
| `iframe[srcdoc]` | **HTML source**, not a URL | Avoid raw HTML input; sanitization/isolation if truly needed |

**A single `encodeURIComponent` cannot cover the entire table.** For example, `srcset` is a sublanguage holding multiple URLs and descriptors, while `srcdoc` is **HTML source**. A valid URL may still be forbidden in `script[src]`.

### 13.1. Form action and CSRF

Do not let a form containing user information submit to a request-chosen `action`. URL encoding may preserve link structure, yet **does not prevent exfiltrating data to external sites** if the form action points to an unapproved source. Form action policies should generally rely on server routes and dedicated CSRF/authorization controls.

### 13.2. Iframes need multiple layers

Even a valid HTTPS URL can embed an untrusted page. For iframes, evaluate origin, sandbox tokens, CSP `frame-src`, interaction permissions, and `postMessage`. **URL validation does not restrict scripts or content inside an iframe.**

### 13.3. Do not pass client URLs into `script src`

Letting clients choose script sources means deciding **which code the browser executes**. CDN/SRI/CSP policies and deployment privileges differ completely from letting users provide article links. For scripts and stylesheets, prefer fixed application-generated asset names, never arbitrary input as resource URLs.

## 14. CSS URL context: do not apply HTML escaping to CSS source

A UI pattern might attach a background image:

```html
<!-- Do not pass raw image URL into style string. -->
<div style="background-image: url(USER_INPUT)">...</div>
```

Here there are **at least three parser layers**: HTML attribute, CSS value, and URL. HTML attribute encoding does not ensure data sits safely inside CSS `url(...)`. Conversely, percent-encoding a value does not prove all CSS syntax or schemes are constrained.

Preferred approach:
1. Do not accept CSS source or `style` strings from users.
2. Let users pick an **asset ID or theme enum**.
3. The server maps the asset ID to an HTTPS CDN URL after checking permissions and content.
4. Use DOM style properties or fixed CSS classes instead of concatenating `style="..."` from requests.
5. If the system genuinely processes user-supplied CSS, use a **proper CSS sanitizer/parser** paired with a URL policy, never HTML escaping alone.

Theme selection example:

```javascript
const BACKGROUND_CLASSES = new Map([
  ["plain", "theme-plain"],
  ["soft", "theme-soft"],
]);

function setTheme(element, inputTheme) {
  const chosenClass = BACKGROUND_CLASSES.get(inputTheme);
  if (!chosenClass) throw new Error("Unsupported theme");

  element.classList.remove("theme-plain", "theme-soft");
  element.classList.add(chosenClass);
}
```

This **removes dynamic URLs from CSS context** when the feature only needs preset themes.

## 15. JavaScript source context: do not insert URLs directly into `<script>` strings

An anti-pattern:

```html
<script>
  // DISCOURAGED: server interpolates raw URL into JavaScript source.
  const nextUrl = "USER_INPUT";
  window.location.href = nextUrl;
</script>
```

If data contains quotes, backslashes, newlines, or HTML script-closing tags, JavaScript/HTML parsers can interpret it differently than expected. `JSON.stringify` alone **does not solve all risks of embedding JSON in HTML `<script>`**, because the HTML parser can spot `</script>` even inside a JavaScript string.

Prefer:
- Keeping untrusted URL values out of JavaScript **source code**.
- Rendering info in escaped HTML attributes or returning JSON via an endpoint with the right Content-Type, then reading via DOM/API.
- Using property setters and URL policies inside static JavaScript code.

Example avoiding interpolating data into JavaScript source:

```html
<a id="next-link" href="/dashboard">Continue</a>
```

```javascript
const anchor = document.querySelector("#next-link");
const approved = safeInternalReturnPath(nextFromApplicationData);
anchor.href = approved;
```

If JSON data must be embedded in HTML, use the framework's **HTML-embedding-safe JSON serializer**, ensuring characters dangerous in `<script>` context are escaped and considering CSP. Afterward, still verify URL policy at the point of use. Do not treat URL encoding as JavaScript-string encoding.

## 16. `srcset`, `meta refresh`, and URLs inside sublanguages

URLs are not always the **entire attribute value**.

### 16.1. `srcset`

A `srcset` typically takes the form:

```html
<img
  src="/assets/default.jpg"
  srcset="/assets/small.jpg 1x, /assets/large.jpg 2x"
  alt="Illustration"
/>
```

It has a syntax of a **list of candidate URLs and descriptors**, not a single URL. If users provide raw `srcset`, they control **an entire sublanguage**. A URL encoder applied to the whole string is not equivalent to parsing/validating each candidate.

Safe direction: the application owns the list of asset URLs and image densities/sizes, or processes structured data containing **validated asset IDs** and builds `srcset` itself.

### 16.2. `meta refresh`

`meta http-equiv=refresh` can contain timing and URLs under specialized grammar. Do not insert arbitrary input into `content` assuming HTML attribute escaping suffices. When business rules require redirects, prefer server-side redirect APIs with policies or `window.location` with validated URLs and explicit paths.

### 16.3. URLs in user-authored Markdown

Markdown content can contain links and image references. When Markdown converts to HTML, link URLs need a **scheme policy in the renderer/sanitizer**, not only HTML encoding; likewise, raw HTML in Markdown must be handled per policy. A standard Markdown renderer is not automatically a comprehensive sanitizer.

## 17. Canonicalization and multiple decodes: one value can change meaning

Data can pass through:

```text
HTTP request
  -> URL decode at proxy/router
  -> Framework query parser
  -> Business validation
  -> URL serializer
  -> HTML entity parsing
  -> Browser URL parsing
  -> Redirect/router or another consumer
```

If the validation layer inspects **representation A** while the consuming layer decodes it into **representation B**, an encoded character can become a delimiter or syntax at a later stage.

### 17.1. Avoid arbitrary double decoding

Example:

```text
Raw text data:     &
URL-encoded once:  %26
URL-encoded twice: %2526
```

After one decode, `%2526` becomes `%26`; after two decodes, `&`. If one layer treats `%26` as data while a later layer decodes it into a URL delimiter, the data contract breaks.

**There is no rule to “decode many times to be safe.”** Define **which layer is responsible for decoding what**, run validation on the contract-normalized form, and use the checked result directly. Avoid validating a URL and then altering/normalizing it via uncontrolled concatenation before use.

### 17.2. URL parsers can normalize characters and hosts

Browser URL parsers can:
- Normalize scheme/hostname casing.
- Handle certain whitespace/control characters per WHATWG URL rules.
- Normalize internationalized hostnames into ASCII/Punycode.
- Interpret userinfo, default ports, backslashes, or relative references contextually.
- Normalize dot segments in paths.

For this reason, **never validate raw URLs merely via lowercase + `startsWith` or homemade regex**. Parse with a standard URL API, inspect **post-parse properties**, and use the URL serialized from that same object.

For URLs fetched by the backend, parsing with a browser-compatible parser **does not replace DNS/IP/redirect checks** — that is a separate SSRF requirement.

### 17.3. Unicode and lookalike domain names

IDNs can convert to Punycode and produce domain names that visually resemble legitimate names. A domain merely “looking like the company” on screen does not prove it shares the same origin/owner. For access control or destination policies, compare normalized host/origin against an exact allowlist instead of relying on visual appearance.

### 17.4. Duplicate query parameter keys

```text
/search?role=user&role=admin
```

Different parsers may take the first value, last value, or an array. If the policy checks one interpretation while the consumer uses another, results diverge. For single-valued parameters, enforce an **explicit contract for duplicate keys**, typically rejecting at the boundary. Proper URL encoding does not replace application semantic validation.

## 18. Distinguishing URL XSS from open redirect and SSRF

Three bug classes can involve the same URL field yet have **different sinks**.

| Bug class | Sink | Primary consequence | Additional defenses |
| --- | --- | --- | --- |
| **XSS via URL** | Link/DOM/navigation or HTML containing URL | Browser can execute unintended script or markup | Scheme policy, HTML/DOM sink safety, CSP |
| **Open redirect** | HTTP `Location` or client navigation | Sends user to out-of-policy target | Origin/path allowlist, redirect chain review |
| **SSRF** | Backend HTTP client/fetcher | Server sends request to disallowed service/resource | Egress policy, DNS/IP/redirect checks, network isolation |
| **Path traversal** | Route/file resolver | Accesses out-of-scope files/resources | ID/schema/authorization, filesystem constraints |
| **BOLA/IDOR** | Resource handler | User reads/edits unauthorized object | Subject/action/resource authorization |

A properly HTML-escaped URL can still be **SSRF** if the backend fetches that URL and gets redirected to an internal network. Conversely, an allowlisted external HTTPS URL for outbound links may lack XSS yet still lead to a partner-controlled page. Boundaries must be evaluated by the **actual action**, without calling every URL issue XSS.

## 19. Authentication and authorization must not be inferred from URL shape

Suppose the backend generates a link:

```text
/orders/ORD-123
```

An order code matching regex and a properly encoded URL only prove **format**. They do not prove the person reading the link is authorized to view `ORD-123`.

Required:
1. Verify principal from server session/token.
2. Check tenant/owner/ACL against the real order.
3. Check action: view, edit, download invoice, or share.
4. Ensure resource URLs/IDs do not disclose unauthorized contents.
5. Account for tokens placed in query strings: URLs can enter browser history, logs, referers, and analytics tools.
6. Set TTL/scope on signed URLs and restrict recipients per policy.
7. Never pass system secrets in URLs to clients.

**URL encoding is not security encryption and does not keep secrets.** A token in a query string, even percent-encoded, can be seen/logged once decoded. Prefer session/authorization mechanisms or narrowly scoped signed URLs when business logic requires.

## 20. CSP, Trusted Types, and supplementary layers

An application should use output encoding and safe DOM APIs as primary defenses. Additions include:

- **Content Security Policy (CSP):** reduces certain script execution or out-of-policy resource loading paths. Effectiveness depends on directives, nonces/hashes, rollout mode, and browser.
- **Trusted Types:** helps constrain operations on certain DOM injection sinks in supporting browsers, especially when paired with proper policies.
- **Referrer-Policy:** restricts URL details sent via `Referer` in specific contexts.
- **`rel="noopener noreferrer"`:** reduces risky interactions when opening links in new tabs and limits referrer per config.
- **Asset allowlists and upload isolation:** separates user-uploaded content from the application origin holding sensitive sessions.

These are **defense in depth**. Never use CSP or Trusted Types as an excuse to pass arbitrary `javascript:` into `href`, or to skip URL/HTML context checks at the source.

## 21. Unit tests for URL component encoding

A test suite must prove **special characters remain data**, without becoming new parameters.

### 21.1. Node.js: checking query serialization

```javascript
import test from "node:test";
import assert from "node:assert/strict";

function buildSearchPath(keyword) {
  if (typeof keyword !== "string" || keyword.length > 120) {
    throw new TypeError("Invalid keyword");
  }
  const url = new URL("/search", "https://app.example.com");
  url.searchParams.set("q", keyword);
  url.searchParams.set("lang", "vi");
  return url.pathname + url.search;
}

test("query characters remain in one parameter", () => {
  const raw = "desk &role=admin#section";
  const path = buildSearchPath(raw);
  const url = new URL(path, "https://app.example.com");

  assert.equal(url.searchParams.get("q"), raw);
  assert.equal(url.searchParams.get("role"), null);
  assert.equal(url.searchParams.get("lang"), "vi");
  assert.equal(url.hash, "");
});

test("search query is not a nested URL grammar", () => {
  const raw = "a?x=1&y=2";
  const url = new URL(
    buildSearchPath(raw),
    "https://app.example.com"
  );

  assert.equal(url.searchParams.get("q"), raw);
  assert.equal([...url.searchParams.keys()].length, 2);
});

test("invalid input is rejected", () => {
  assert.throws(() => buildSearchPath(null), TypeError);
  assert.throws(() => buildSearchPath("x".repeat(121)), TypeError);
});
```

These tests verify **query encoding** and type/length validation. They do not prove the URL has access permissions to resources or is free of XSS if placed into another HTML context.

### 21.2. Testing scheme/origin allowlists

For `parseApprovedDocUrl` from section 8:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("accepts only the approved HTTPS origin", () => {
  assert.equal(
    parseApprovedDocUrl("https://docs.example.com/guide?q=1"),
    "https://docs.example.com/guide?q=1"
  );
});

test("rejects disallowed schemes and origins", () => {
  const cases = [
    "javascript:alert(1)",
    "data:text/html,hello",
    "file:///etc/passwd",
    "https://docs.example.com.evil.test/page",
    "https://docs.example.com@other.example/page",
    "http://docs.example.com/page",
    "https://docs.example.com:444/page",
    "//docs.example.com/relative",
    "/relative",
  ];

  for (const url of cases) {
    assert.throws(() => parseApprovedDocUrl(url));
  }
});
```

Tests should use the **exact URL parser and allowlist of the application environment**. `example.com` strings in this lesson are illustrative domains, not trusted websites by default.

### 21.3. Path IDs and canonicalization

Test additionally:
- Valid product IDs, empty values, oversized values, out-of-schema numbers/characters.
- `.` or `..` values when the router takes segments from external sources.
- Encoded slashes, encoded question marks, and strings with `%` percent signs.
- Relative URLs or network-path references.
- Uppercase hostnames, default ports, and userinfo.
- Duplicate-key query parameters and how the framework actually parses them.

No need to build an endless list of XSS payloads. **Testing along concrete parser boundaries** and checking post-parse properties evaluates the real objective better.

## 22. Integration tests: from data to real browser

URL encoder unit tests do not prove the entire system is safe. Test against **actual sinks**.

### 22.1. HTML rendering

For an HTML template with a search link:
1. Pass keywords with `&`, quotes, spaces, `<`, `>`.
2. Render the template on the server.
3. Parse HTML with a suitable browser/HTML parser.
4. Verify there is **one expected anchor tag**, with no event-handler attributes created by input.
5. Check `anchor.href` resolves to the expected URL.
6. Parse `URL(anchor.href)` and verify exact `q` and application-created keys.
7. Verify the label via `textContent`, ensuring data never becomes new HTML.

### 22.2. User-stored URLs

For user-configured links:
1. Accept only schemes/hosts per policy.
2. Reject `javascript:`, `data:`, and URLs with unapproved origins.
3. Test lookalike hosts/userinfo strings and URLs with normalized characters.
4. Check all render paths: main page, email previews, PDF generation, CMS, and mobile webviews if any.
5. Enforce policy when reading URLs from databases/queues/webhooks at usage time, not only save time.
6. Verify click/navigation and `target`/`rel` of external links.

### 22.3. Redirects and resource loading

Test:
- `next` is same-origin and inside path allowlist.
- `next` cross-origin, network-path, disallowed relative paths.
- Redirect chains from internal routes leading to external sites.
- Form actions/iframes/scripts/CDN links reject URLs outside allowlists.
- Query strings holding tokens do not leak via `Referer`, logs, or analytics per policy.
- Backend URL fetches enforce separate SSRF controls if present.

### 22.4. Client-side DOM and fragments

Inspect which sinks receive `location.search`, `location.hash`, storage, `postMessage`, and backend data. Specifically look for:
- `innerHTML` or `outerHTML`.
- `document.write` or HTML string concatenation.
- `setAttribute("href", ...)` or `href` property lacking URL policy.
- `window.location`/`location.assign` driven by external URLs.
- Inline event handlers, `srcdoc`, CSS strings, and dynamic script sources.

**The goal is inspecting data flow**, rather than spotting `encodeURIComponent` in code and declaring it safe.

## 23. Comprehensive test matrix

| Scenario | Boundary | Expected |
| --- | --- | --- |
| `q=hello world` | Query value encoding | Exact data after decoding |
| `q=a&role=admin` | Query structure | No unintended `role` parameter appears |
| `q=part#2` | Query vs fragment | `#` stays part of `q` data |
| `q` containing quotes | HTML attribute context | Creates no other HTML attributes |
| Full URL `javascript:...` | Scheme policy | Rejected |
| URL `data:text/html,...` | Scheme policy | Rejected per link policy |
| URL `https://docs.example.com.evil.test` | Origin allowlist | Rejected |
| URL with `@` userinfo | Host parsing | Host not evaluated visually/by string split |
| Network-path URL `//evil.test` | Relative resolution | Not treated as internal path |
| `http:` URL under HTTPS-only policy | Scheme | Rejected |
| Valid scheme URL on wrong port | Origin | Rejected if disallowed |
| Path `/orders/ORD-42` | Authorization | Unauthorized user cannot read |
| User uploads out-of-policy image link | Resource loading | Rejected or replaced with internal asset ID |
| Dynamic `script[src]` | Code loading | Users cannot choose script source |
| Dynamic `srcset` | Nested grammar | Constructed from validated asset list |
| URL in CSS `url(...)` | CSS + URL | No raw string interpolation |
| URL in JavaScript source | JS + HTML context | Do not embed raw input in script |
| Fragment from `location.hash` | DOM sink | Not passed into `innerHTML` |
| Double-encoded query | Canonicalization | Meaning unchanged across decoding layers |
| URL from DB/queue | Second-order injection | Validated at point of use |
| External link opening new tab | Tab isolation | `noopener` per policy |
| CSP enabled | Defense in depth | URL policy and output encoding still required |
| Out-of-whitelist redirect | Open redirect | Rejected |
| Server fetches untrusted URL | SSRF | Separate network-level destination policy present |
| Properly HTML-encoded yet disallowed scheme | URL semantics | Still rejected |

## 24. Common anti-patterns and replacements

| Anti-pattern | What is wrong? | Replacement |
| --- | --- | --- |
| Concatenating `"?q=" + rawValue` | Raw value can inject `&`, `#` | `URLSearchParams.set("q", value)` |
| Using `encodeURI` for query value | Fails to encode some delimiters | `encodeURIComponent` or URL builder |
| Running `encodeURIComponent` on full URL | Breaks URL structure without applying policy | Parse URL, allowlist, encode each component separately |
| Only HTML-escaping raw external URL | Fails to forbid `javascript:` scheme | URL parser + scheme/origin policy |
| Using `startsWith` regex for trusted host | Accepts prefix-spoofed hosts | Compare standard `URL.origin`/`hostname` |
| Concatenating `innerHTML` to create links | Reopens HTML parsing | `createElement` + `textContent` + validated `href` |
| Calling `htmlEscape` before assigning DOM `href` | Wrong encoder used | Assign validated URL directly to property |
| Inserting URL into inline `<script>` string | Combines JS/HTML parsing | Use DOM/API/context-appropriate JSON serializer |
| Putting raw URL into CSS `url(...)` | Independent CSS grammar | Asset ID/class allowlist |
| Using Jinja2 `safe` filter to skip URL escaping | Disables HTML escaping | Keep autoescape and URL policy |
| Allowing arbitrary `next` URL | Open redirect | Same-origin + path allowlist |
| Only URL-encoding tokens/secrets | Does not protect secrecy | Keep privileged tokens out of URLs; use scope/TTL |
| Checking one form then re-decoding | Validation/consumer disagree | Unified parse/validate/serialize pipeline |
| Relying solely on CSP | CSP has scope and limits | Encoding + policy + DOM safety |

## 25. Applied scenario: product page and link sharing

An e-commerce app has three features:

1. Users search keywords; browser constructs `/search?q=...` links.
2. Sellers enter an external product documentation URL, displayed in `href`.
3. Users share product links containing `productId`, embedded into HTML emails.

### 25.1. Risky design

```javascript
// A: Raw query can alter URL structure.
const searchHref = "/search?q=" + keyword;

// B: Raw URL can pick arbitrary scheme and origin.
const docHref = sellerProvidedUrl;

// C: HTML string has two untrusted regions.
emailHtml =
  '<a href="/products/' + productId + '">' + productName + "</a>";
```

The problem cannot be fixed by “HTML-escaping every string” or “running `encodeURIComponent` over all HTML.” The three cases call for **three data contracts**.

### 25.2. Better design

**Feature A — search:**

```javascript
const u = new URL("/search", "https://shop.example.com");
u.searchParams.set("q", keyword);
const searchHref = u.pathname + u.search;
```

**Feature B — external documentation:**

```javascript
const docHref = parseApprovedDocUrl(sellerProvidedUrl);
// Illustrative policy allows only https://docs.example.com.
```

**Feature C — HTML email:**

```python
from html import escape
from urllib.parse import quote

def product_link_html(product_id: str, product_name: str) -> str:
    if not product_id.isascii() or not product_id.isalnum():
        raise ValueError("Invalid product ID")

    href = "/products/" + quote(product_id, safe="")
    return (
        '<a href="' + escape(href, quote=True) + '">'
        + escape(product_name, quote=True)
        + "</a>"
    )
```

In real products, emails usually need **absolute HTTPS URLs** with a server-configured origin and should be built via an autoescaping HTML template rather than string concatenation. This example focuses on separating **URL segment encoding**, **HTML attribute escaping**, and **HTML text escaping**. `product_id` must still be checked for authorization/data provenance; product names require escaping when placed in HTML.

### 25.3. Defensive layers beyond encoding

- Is the seller authorized to edit this product's documentation URL?
- Should stored documentation URLs be re-checked at render time?
- Can the documentation URL redirect to another site? Which policy applies?
- Are uploaded images or external documents served on a session-bearing origin?
- Are emails sent strictly to intended recipients without leaking tokens or financial data?
- Are HTML/email templates developer-controlled or seller-editable?
- Do caches and logs record URLs containing private data?
- Does an SPA read queries/fragments and pass them into `innerHTML`?

**URL context encoding is an important boundary for XSS/HTML injection, yet does not solve overall data and resource security alone.**

## 26. Self-assessment questions

1. Why can `encodeURIComponent(keyword)` suit a query value yet **not** validate a complete URL?
2. If a template automatically HTML-escapes `href`, why must `javascript:` still be rejected?
3. What happens if a user submits a query value containing `&role=admin` and code concatenates it directly into the URL?
4. Why can `URLSearchParams` produce `+` instead of `%20` for spaces, and how does that affect URL signing?
5. In `<a href="{{ url }}">`, which step handles URL policy and which step handles HTML attribute escaping?
6. Why does `a.href = rawUrl` avoid one layer of HTML parsing yet still need validation?
7. How do `srcset` and `srcdoc` differ in target language?
8. In the URL `https://trusted.example@outside.example`, how is the real host determined?
9. Why does a validly encoded `/orders/ORD-42` route not prove the caller has permission to view the invoice?
10. If a backend fetches a URL that has been HTML-escaped, why can SSRF still occur?
11. Why is checking raw URLs with `startsWith` less safe than parsing and comparing origin?
12. If a string is already percent-encoded, how can decoding it once more in another middleware break the contract?
13. When putting a URL into JavaScript source inside `<script>`, why must `JSON.stringify` alone be evaluated further regarding the HTML parser?
14. Why can output encoding never keep a token secret once placed in a query string?

## 27. Code review checklist

When reviewing any feature using URLs from untrusted sources, check:

1. **Data source:** request, query, fragment, CMS, database, webhook, upload, LLM output?
2. **Is the data one component or a full URL?** Are the two contracts confused?
3. **URL builder:** are `URL`/`URLSearchParams`, `quote`/`urlencode`, or equivalent structural APIs used?
4. **Scheme:** allowlisted, rejecting executable or unneeded schemes?
5. **Origin/host/port:** compared post-parse rather than prefix strings?
6. **Relative URLs:** handling of `//host` and explicit base resolution?
7. **Path:** validated segments, special paths, router normalization, and resource permissions?
8. **HTML source:** URL placed in quoted and properly autoescaped attributes?
9. **DOM:** nodes created via safe APIs rather than `innerHTML`?
10. **Attribute semantics:** do `href`, `src`, `action`, `srcset`, `srcdoc`, and resource types have dedicated policies?
11. **JS/CSS source:** avoided interpolating raw URLs into source code and style strings?
12. **Canonicalization:** do parser/serializer/consumer agree on one URL without arbitrary repeated decoding?
13. **URLs from storage:** checked at point of use, including second-order flows?
14. **Redirects:** origin/path allowlist and redirect chain reviewed?
15. **Server-side fetch:** separate SSRF policy covering DNS/IP/redirects/network egress?
16. **Authorization:** does the principal hold rights to the document/order/image/signed URL?
17. **Secret hygiene:** are tokens or sensitive data kept out of URLs/logs/referers?
18. **Output:** CSP, Trusted Types, `rel=noopener`, and upload isolation applied where appropriate?
19. **Testing:** unit tests for query serialization, URL policy, and browser integration tests?
20. **Environment versions:** tested against production URL parsers, framework serializers, and target browsers?

A satisfactory review must answer: **who decides the URL structure, who decides the URL destination, and which parser will read that value next?**

## 28. Summary

**URL context encoding** keeps untrusted data in its exact **path segment, query value, or fragment** position using percent-encoding/URL builders. When embedding URLs in HTML source, apply **HTML attribute escaping** as well; when using the DOM, prefer **property assignment on validated URL values**. Never mix URL, HTML, JavaScript, and CSS encoders because each parser has distinct semantics.

**Encoding is not validation.** A URL with a `javascript:` scheme or an out-of-policy destination can still be a perfectly escaped HTML attribute string; it remains unsuitable for a link or navigation action. Use a URL parser, **allowlist schemes/origins/paths**, and use only the normalized value. Images, forms, iframes, scripts, `srcset`, and CSS URLs each require policies tailored to the **exact sink**.

Finally, **URL encoding is neither authorization nor a secret-keeping mechanism**. A safely constructed link can still point to another user's resource if the backend lacks permission checks; a percent-encoded token can still be exposed in a URL. Combine **context-specific encoding, destination validation, data minimization, authorization, and parser-to-sink testing** to prevent XSS and HTML injection in practice.

The most important review question: **“Has this value been handled properly as a *URL component*, approved as a *navigation target*, and escaped properly in its *enclosing context*?”**
