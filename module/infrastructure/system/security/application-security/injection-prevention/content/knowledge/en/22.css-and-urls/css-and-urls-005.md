# `data` Scheme: Understanding and Controlling `data:` URLs in CSS and Web Contexts

## 1. Why Can a URL Directly Contain Resource Content?

In most web interfaces, the `src` attribute or CSS `url(...)` syntax points to a resource via an address like `https://cdn.example.com/icon.png`. However, a URL does not have to point to a server. The **`data:` scheme** lets a **resource's content be embedded directly inside the URL**.

For example, a tiny PNG image can be represented as:

```text
data:image/png;base64,<base64 string of PNG data>
```

When placed in CSS:

```css
.badge {
  background-image: url("data:image/png;base64,iVBORw0KGgo...");
}
```

the browser can decode the URL content to create an image resource for the `background-image` property. The `iVBORw0KGgo...` portion is merely an abbreviated illustration, **not a complete PNG image**.

This mechanism is convenient for small icons, fixed CSS-embedded images, and self-contained assets. Yet it also creates an **unusual trust boundary**: a string called a "URL" can carry **HTML, SVG, JavaScript, CSS, fonts, or binary data**, not merely a navigation address.

If an application lets users input arbitrary URLs and places them into `href`, `src`, `iframe`, or CSS, the question is not only **"is the URL properly escaped?"**, but also **"what content type does this scheme carry, and in which sink will the browser process it?"**

This lesson belongs to the **CSS and URLs** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module explores injection where untrusted data is interpreted as commands, queries, or executable syntax across SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, using parameterization, output encoding, testing, and context-aware defense. This lesson focuses on the **`data:` scheme**, particularly in **CSS `url(...)`**, along with implications for XSS, HTML injection, resources, Content Security Policy (CSP), and safe URL design.

### Learning Objectives

After this lesson, readers will be able to:

1. Read `data:` URL structure accurately and distinguish **media type**, `;base64`, the comma delimiter, and the payload.
2. Explain why **Base64 is not security encryption**, and a self-declared MIME type does not prove content is trustworthy.
3. Distinguish how browsers consume `data:` across CSS images, fonts, links, iframes, scripts, and SVGs.
4. Explain why **HTML escaping, CSS escaping, URL validation, and CSP** have distinct responsibilities.
5. Design a **deny `data:` by default** policy, opening it only for clearly defined cases.
6. Build an appropriate image ingestion pipeline: validate data, enforce byte/pixel bounds, normalize or re-encode, and serve internal URLs/assets.
7. Write unit/integration tests checking scheme, MIME, size, CSS/HTML structure, CSP, and access permissions.

## 2. `data:` URL Syntax

The general syntax is typically written:

```text
data:[<media-type>][;base64],<data>
```

Components:

- `data:`: scheme indicating a data-bearing URL.
- `<media-type>`: MIME-syntax content type, e.g., `image/png`, `text/plain`, `text/html`.
- `;base64`: optional marker indicating the data portion is Base64-encoded.
- `,`: separator between metadata and payload; part of the syntax.
- `<data>`: represented content, using percent-encoding or Base64 as appropriate.

Illustrative examples:

```text
data:,Hello%20world
data:text/plain,Hello%20world
data:text/plain;charset=UTF-8,Ch%C3%A0o
data:image/png;base64,<complete Base64 PNG data>
data:image/svg+xml,%3Csvg%20xmlns%3D%22http%3A%2F%2Fwww.w3.org%2F2000%2Fsvg%22%3E...
```

The last two examples illustrate structure only, not complete payloads. When no media type is declared, the default convention for `data:` is `text/plain;charset=US-ASCII`. Do not rely on defaults if the application processes images or media-type-sensitive content.

### 2.1. Base64 Is Not Encryption

Base64 is a **way to represent bytes as text characters**, not a secrecy algorithm. Anyone who can read the URL can decode the data portion without a key.

A URL such as:

```text
data:text/plain;base64,SGVsbG8=
```

carries the content `Hello`. Seeing a Base64 string that looks harder to read than plaintext **does not protect secrets, tokens, or customer data**.

Never put access tokens, credentials, session secrets, or private records inside a `data:` URL assuming Base64 makes it safe. If the URL is written into HTML, CSS, logs, analytics, snapshots, or emails, **the payload can be copied and decoded**.

### 2.2. A Media Type Does Not Prove Content Was Verified

For instance, a string beginning with:

```text
data:image/png;base64,...
```

only reflects **the content type declared by the URL's creator**. It does not prove the payload is truly a valid PNG, within size bounds, or free of malformed structures.

Likewise, `data:image/svg+xml,...` does not mean SVG content has been sanitized. **Format verification must inspect decoded bytes through a proper processing pipeline**, not just prefixes or file extensions.

### 2.3. Percent-Encoding Differs from Base64

For text payloads, bytes/characters may be percent-encoded—for example, spaces as `%20`. For Base64 payloads, `+`, `/`, and `=` belong to the standard Base64 alphabet.

Never indiscriminately apply `application/x-www-form-urlencoded` query rules to a Base64 payload. In form queries, `+` can mean space; in standard Base64, `+` is meaningful data. **The parser used must match the exact URL component and context.**

When generating `data:` URLs, use a **serializer or fixed-format builder** rather than concatenating raw data from untrusted sources.

## 3. The Same `data:` URL Carries Different Risks Depending on Sink

A URL does not inherently "execute" or "not execute." Practical impact depends on **how the browser or application consumes the URL**.

| Sink / usage | Role of `data:` | Security questions |
| --- | --- | --- |
| CSS `background-image: url(...)` | Data loaded as a background image | Are image type, CSS parser, size, and CSP controlled? |
| HTML `img[src]` | Resource processed in image context | Is content a genuine valid image from an allowed source? |
| CSS `@font-face src: url(...)` | Font data passed to font parser | Are user fonts needed; are data limits enforced? |
| CSS `@import url(...)` | Loads stylesheet per browser capability | Should users control CSS source at all? |
| HTML `a[href]` | Navigation target on link activation | Should this scheme/data document be permitted? |
| HTML `iframe[src]` | Loads a document into a frame | Can content be HTML/script, and what policy applies? |
| HTML `script[src]` | Loads content as script if allowed | Never let users choose code sources |
| HTML `object[data]` / `embed[src]` | Embeds resource with specific semantics | Blocked by CSP and properly sandboxed? |
| JavaScript `fetch(...)` | Data URL processed by fetch semantics | Are protocol, type, size, and result usage restricted? |
| Server-side fetch | Backend consumes URL | URL, resource, and network policies differ from browsers |

**There is no rule saying "`data:` always causes XSS" or "`data:` is always a harmless image."** Determine **media type, consumer, permissions, browser policy, and subsequent usage**.

Specifically, an SVG loaded as an image via `<img>` generally faces **image-document restrictions** and does not execute scripts as when opened/loaded as an active document. Do not extrapolate from that to allow arbitrary SVG bytes in iframes, objects, or navigation. Safety must be verified per **actual sink**.

## 4. How `data:` Appears in CSS `url(...)`

CSS supports URL values on many properties. Example with a fixed PNG icon:

```css
.small-icon {
  background-repeat: no-repeat;
  background-position: center;
  background-size: contain;
  background-image: url("data:image/png;base64,iVBORw0KGgo...");
}
```

Two **languages** are involved in this expression:

1. The CSS parser reads `background-image` and `url(...)` syntax.
2. The URL parser / resource loader consumes the `data:` URL to obtain the image.

If CSS is placed in an HTML `style="..."` attribute, an **HTML attribute parser** wraps it on the outside. When an HTTP variable traverses these layers, a URL encoder does not automatically protect the CSS or HTML layers.

### 4.1. Bad Pattern: Concatenating Raw URLs into CSS Source

```javascript
// UNSAFE when rawBackground comes from a request or CMS.
const cssText =
  ".banner { background-image: url(" + rawBackground + "); }";

styleElement.textContent = cssText;
```

Data is concatenated **directly into CSS source**. If input contains characters significant to CSS grammar, `url(...)` structure and subsequent CSS declarations can be altered. Even without breaking syntax, users can still choose out-of-policy URLs or resource types.

**Best fix:** do not let users pick CSS sources; let them select an **asset ID or theme key** mapped server-side to fixed CSS/URLs.

### 4.2. Good Pattern: Predefined Classes and Assets

```css
.banner--plain {
  background-image: none;
}

.banner--brand {
  background-image: url("/assets/brand-banner.png");
}

.banner--neutral {
  background-image: url("/assets/neutral-banner.webp");
}
```

```javascript
const ALLOWED_CLASSES = new Map([
  ["plain", "banner--plain"],
  ["brand", "banner--brand"],
  ["neutral", "banner--neutral"],
]);

function applyBannerTheme(element, rawTheme) {
  const selected = ALLOWED_CLASSES.get(rawTheme);
  if (!selected) throw new TypeError("Unsupported theme");

  for (const className of ALLOWED_CLASSES.values()) {
    element.classList.remove(className);
  }
  element.classList.add(selected);
}
```

Users can only pick `plain`, `brand`, or `neutral`. They have **no power to author CSS source or pick arbitrary URLs**. When sufficient for business requirements, this is the simplest and most testable design.

### 4.3. When Dynamic `data:` Images Are Unavoidable

If a feature genuinely requires embedded `data:` images, control them **before they touch the CSS parser**. For instance, accept only a `data:image/png;base64,...` produced by the backend after decoding/validating/re-encoding the image.

```javascript
function setTrustedPngBackground(element, approvedDataUrl) {
  // approvedDataUrl must come from a trusted asset path
  // or have passed a complete policy validator.
  element.style.backgroundImage =
    'url("' + approvedDataUrl + '")';
}
```

**This snippet is not a sanitizer.** It only shows setting the CSS property. If `approvedDataUrl` is user-controlled, data can still affect CSS grammar and URL semantics. A **strict input contract** is required: only canonical Base64 PNG produced by a trusted pipeline, no arbitrary quotes/backslashes/semicolons, size-bounded, and byte-verified.

An even safer approach removes **dynamic CSS URLs altogether**: the server stores the image as an asset and gives the client an authorized HTTPS URL.

## 5. Distinguishing CSS Escaping, URL Encoding, and HTML Escaping

Consider a style attribute:

```html
<div style="background-image: url('DATA_URL_HERE')"></div>
```

If `DATA_URL_HERE` is untrusted, multiple parsing layers apply:

```mermaid
flowchart TD
    A["Data source: URL or uploaded image"] --> B["Validate scheme, MIME, bytes, size, and permissions"]
    B --> C["URL serializer: produce well-formed URL"]
    C --> D{"How is it used?"}
    D -->|"CSS source"| E["Value conforms to CSS grammar and url() syntax"]
    D -->|"HTML style attribute"| F["CSS grammar + HTML attribute escaping"]
    D -->|"DOM style property"| G["CSSOM property setter"]
    E --> H["CSS parser"]
    F --> H
    G --> H
    H --> I["URL/resource loader"]
    I --> J["Image/font/document parser per sink"]
```

Key rules:

- **URL percent-encoding** protects URL components; it does not quote/escape CSS `url(...)`.
- **HTML escaping** protects putting strings into **HTML source**; it does not make dangerous URL schemes safe.
- **CSS escaping** must match **CSS string/identifier/URL syntax**; never reuse an HTML escaper for CSS.
- `CSS.escape()` escapes **CSS identifiers** (e.g., when building selectors), **not** URLs or CSS `url(...)` expressions.
- Assigning `element.style.backgroundImage` avoids building an entire HTML string, yet **the value is still processed by the CSS parser**.
- If only managed images are needed, **fixed asset URLs** or class allowlists are safer and clearer than stacking escaping layers.

### Comparison Table

| Data | Target location | Primary control |
| --- | --- | --- |
| Theme name `brand` | Selecting a CSS class | Exact-match allowlist |
| Image ID `IMG-42` | Selecting a stored asset | Look up ID, check permissions, return fixed URL |
| Query value in HTTPS URL | Query component | `URLSearchParams`/urlencode |
| Entire user-submitted image URL | `img[src]` or CSS image URL | Scheme/host/type policy and asset handling |
| Backend-generated `data:image/png` | CSS `url(...)` | Bytes/type/size validation before building CSS |
| Untrusted CSS string | `style` attribute | Avoid CSS source; if required, proper CSS parser/sanitizer |
| Untrusted HTML content | HTML document | HTML sanitizer or render as text, not URL encoder |
| User-submitted link | `a[href]` | Parse scheme/origin, use DOM or HTML attribute escaping |

## 6. How `data:` Content Types Differ in Active Behavior

### 6.1. `data:image/png`, `data:image/jpeg`, `data:image/webp`

Raster image formats are the typical case for embedded icons, yet still require:
- Verifying exact media type.
- Confirming decoded bytes are valid images rather than trusting the MIME label.
- Limiting byte count, pixel dimensions, and image-processing resources.
- Preventing user input from becoming raw CSS source.
- Using updated image processors/decoders; considering re-encoding images before storage/serving.
- Controlling where output is used: `img[src]`, CSS backgrounds, downloads.

**An image without JavaScript source** does not mean decoders cannot have bugs or suffer DoS on oversized inputs. These are distinct surfaces from XSS.

### 6.2. `data:image/svg+xml`

SVG is an XML-based image format capable of representing complex structures. It can be processed in multiple modes:

- **SVG in an image context** (such as `img[src]` or CSS images) typically faces restrictions disabling scripts and certain interactions.
- **SVG as an active document** (such as when navigated to or embedded in a way providing a document context) has different capabilities and policies depending on browser and load mode.
- SVG can also contain links, references, CSS, or expensive structures; specific restrictions must be tested on target platforms.

Do not conclude "SVG always executes script" in `background-image`; nor conclude "SVG is always safe" and reuse the same bytes in an iframe or object. **The boundary is the rendering context.**

If the need is simply user-uploaded avatars/logos, the simplest path is **rejecting arbitrary SVGs** and accepting only raster images decoded and re-encoded in a controlled pipeline. If the product truly requires SVG, apply a **dedicated sanitizer, upload/origin/CSP policies, and browser testing**—never merely filter `<script>` strings.

### 6.3. `data:text/html`

A `data:text/html,...` URL carries HTML content. When handled as a **document**, the HTML parser can construct a DOM and perform other actions depending on browser, CSP, sandboxing, and navigation policies.

Never put such a URL from a user into a link/iframe expecting **HTML attribute escaping** to stop risks. HTML inside `data:` does not become harmless text merely because it rode inside a URL.

Modern browsers often **restrict top-level navigation to `data:` URLs**. That is an extra safeguard, **not a reason to allow arbitrary `data:text/html`** in other sinks or assume every browser/webview shares the same policy.

### 6.4. `data:text/javascript` and Script Resources

If a `data:` URL containing JavaScript is attached to a **script-loading** sink, consequences depend on whether the browser accepts the resource as script, MIME checking, and CSP.

**Never grant users control over `script[src]` or module sources with arbitrary `data:` URLs.** That grants code execution in the browser, not merely image selection.

### 6.5. `data:font/...` and Other Resources

Fonts can be embedded via CSS `@font-face`:

```css
@font-face {
  font-family: "TrustedIconFont";
  src: url("data:font/woff2;base64,...") format("woff2");
}
```

This is an abbreviated syntax example. Fonts normally do not carry HTML scripts, yet font parsers still process binary data and incur memory/CPU cost. If users can upload fonts, verify format, resource limits, licensing, and distribution sources per business policy. A dedicated **CSP `font-src`** may apply.

Do not open `data:` across all resource sinks just because one feature embeds an icon font.

## 7. Why Is `data:` Not a "Trusted Origin"?

With network URLs, applications can restrict destinations via `https://cdn.example.com` or an allowlisted origin. `data:` has no comparable host to match; it carries inline data.

In the modern browser model, **a document navigated to a `data:` URL typically receives a unique opaque origin** instead of inheriting the creating page's origin. This is an important isolation boundary, yet **not a license to skip data checks**:

- Never treat an `origin` like `"null"` as proof a document is trusted.
- Never use `data:` to bypass authorization or hand secrets to a frame.
- Never assume the parent document's sandbox/CSP automatically resolves every embedding risk.
- Never treat a `data:` URL as an internal app-origin path granting API access.

In `postMessage` APIs, `event.origin` and `event.source` checks must be designed explicitly for opaque-origin frames. **Never allow arbitrary messages with origin `"null"` to perform sensitive operations.**

## 8. Content Security Policy: Granting `data:` Per Resource Type

**Content Security Policy (CSP)** provides directives restricting which resources the browser may load or execute. The `data:` scheme source can be listed in a specific directive.

Illustrative policy for a site displaying certain embedded PNGs alongside same-origin images:

```http
Content-Security-Policy: default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self'; font-src 'self'; object-src 'none'; frame-src 'none'; base-uri 'self'
```

Explanation:

- `img-src 'self' data:`: permits images from same-origin and `data:` at **image resource sinks** governed by this directive.
- `script-src 'self'`: does not actively permit `data:` in script sources.
- `style-src 'self'`: does not actively permit data stylesheet sources; inline style policies depend further on `style-src-elem`/`style-src-attr` details and browser behavior.
- `font-src 'self'`: disallows `data:` font data under this illustrative policy.
- `object-src 'none'` and `frame-src 'none'`: restrict unnecessary embedding paths.
- `base-uri 'self'`: limits dynamic base URL impact.

**This is a sample policy, not a copy-paste CSP configuration suitable for every website.** It may block legitimate app stylesheets/scripts/iframes; tailor to real needs and test thoroughly.

### 8.1. `img-src data:` Does Not Mean `script-src data:`

A misconception is allowing embedded images and assuming the browser allows the same URL in script contexts. CSP enforces **per-resource-type directives**.

Conversely, an overly broad configuration:

```http
Content-Security-Policy: default-src * data:; script-src * data: 'unsafe-inline'
```

is not an appropriate defense for an app defending against XSS. Opening `data:` and inline script in code-execution contexts creates a far more dangerous surface. Actual syntax and enforcement depend on the full policy and browser, yet the **principle is never granting schemes where unneeded**.

### 8.2. CSP Is Not a URL Sanitizer

Even when CSP blocks certain `data:` resources, the application still must:
- Keep user data out of raw HTML/CSS source.
- Validate URL scheme/host/type per sink.
- Enforce resource permissions and allowed outputs.
- Bound sizes and processing costs.
- Test on target browsers/webviews.
- Never rely solely on CSP when content goes through email renderers, PDF renderers, or consumers not enforcing CSP like browsers.

CSP helps limit impact **when another boundary fails**. It does not know whether a user is authorized to use another tenant's avatar.

### 8.3. Allowing `data:` Only in `img-src` Remains a Broad Policy Choice

`img-src data:` permits **inline images in that sink**, without distinguishing "server-generated PNG" from "user-pasted image data URL." If a feature only needs two fixed icons, storing `/assets/icon.png` files avoids **needing `data:` in `img-src` at all**.

When inline images are required for performance, enforce input constraints at the **application layer** and never treat CSP as a MIME or image-dimension validator.

## 9. Designing URL Policies by Field Type

Even when fields are all "URL strings," business rules differ.

### 9.1. Personal Website Link

Users may provide a public website:

```text
Contract: HTTPS URL with policy-compliant host.
Used in: a[href].
Not needed: data:, javascript:, file:, blob:.
```

JavaScript validator example:

```javascript
function parsePublicWebsite(raw) {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new TypeError("Invalid URL");
  }
  let u;
  try {
    u = new URL(raw);
  } catch {
    throw new TypeError("Invalid URL");
  }
  if (u.protocol !== "https:" ||
      u.username !== "" ||
      u.password !== "") {
    throw new TypeError("Unsupported destination");
  }
  return u.href;
}
```

If the product needs a host allowlist, compare `hostname`/`origin` after parsing. The snippet above restricts only scheme and userinfo; it **does not certify every HTTPS site as trustworthy** or eliminate redirects/phishing.

### 9.2. Avatars or Product Images

Users may upload images without **needing to place arbitrary URLs into CSS**. A better contract:

```text
Input: asset ID / uploaded bytes
Server: verify owner, format, size, pixels
Storage: issue internal asset ID
Output: server/CDN-managed HTTPS URL
Used in: img[src] or background-image
```

If UX allows pasting a `data:` URL, treat it as an **untrusted byte container**: decode and pass it through the exact image-upload pipeline. Never store the raw URL and echo it back into HTML/CSS.

### 9.3. Static Application Icons

If an icon is a developer-provided asset bundled into CSS during builds, `data:image/png` may be reasonable. The source set is controlled in deployment; **no user influences the URL**.

Even then, evaluate CSP, CSS/HTML size, caching, and parse overhead. Reused icons may be faster and easier to maintain as separate CDN files.

### 9.4. Redirect URLs

A `data:` URL must never enter `next` or `returnUrl` simply because the `URL` parser accepts it. Redirects require **same-origin, path allowlist**, or approved external destinations.

**A URL parser accepting a string does not authorize the destination.**

## 10. Reducing Risk with Asset IDs Instead of Raw Data URLs

A safer pipeline for avatars:

```mermaid
flowchart TD
    A["User uploads bytes or form image"] --> B["Verify auth and upload permission"]
    B --> C["Enforce request byte and file-count limits"]
    C --> D["Decode with trusted image library under quota"]
    D --> E{"Valid format/dimensions/pixels?"}
    E -->|"No"| F["Reject"]
    E -->|"Yes"| G["Normalize and re-encode as PNG/WebP"]
    G --> H["Store under server-generated storage key"]
    H --> I["Issue asset ID + ACL"]
    I --> J["Return HTTPS asset URL per policy"]
    J --> K["Assign img.src or CSS class/property"]
```

Advantages:

- Keeps arbitrary content out of CSS source.
- Decouples original upload filenames/metadata from storage paths and serving URLs.
- Provides a clear place to verify **true MIME, byte size, pixel count, metadata, and decoder errors**.
- Enables serving uploads from a **separate origin/CDN** to reduce impact if a file is mishandled.
- Enables revoking/deleting assets, verifying ownership, and controlling caching.
- Allows blocking `data:` completely in client-supplied URLs while still supporting image uploads.

### 10.1. Access Control and Private Data

User images are not inherently public. If an image contains private content or belongs to an internal document store, the server must verify principal/tenant/ACL when issuing and serving the URL. With signed URLs, tokens act as **bearer capabilities** needing appropriate scope, TTL, and delivery channels.

**A properly encoded asset URL does not replace authorization.** Nor should private content be embedded as `data:` URLs inside HTML unless every recipient of that HTML is authorized to read the entire image.

## 11. Python: Generating `data:image/png` from a Trusted PNG

When genuinely needing to embed a **static app-controlled asset**, build the URL from bytes rather than concatenating user data:

```python
import base64
from pathlib import Path

MAX_ICON_BYTES = 16 * 1024
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

def trusted_png_to_data_url(asset_path: Path) -> str:
    # asset_path must be picked from a deployment asset allowlist,
    # never a path constructed from an HTTP request.
    payload = asset_path.read_bytes()

    if not payload.startswith(PNG_MAGIC):
        raise ValueError("Not a PNG asset")
    if not (0 < len(payload) <= MAX_ICON_BYTES):
        raise ValueError("Icon size outside policy")

    encoded = base64.b64encode(payload).decode("ascii")
    return "data:image/png;base64," + encoded
```

This example applies **only to trusted deployment-managed PNG files**. Magic-byte checks **do not prove** an untrusted upload is a safe PNG or has bounded pixel dimensions. For user-supplied bytes, decode/validate/re-encode through a controlled image pipeline as shown next.

### 11.1. Handling Untrusted Uploads

One approach using Python and Pillow (external library):

```python
from io import BytesIO
from PIL import Image, UnidentifiedImageError

MAX_INPUT_BYTES = 512 * 1024
MAX_PIXELS = 2_000_000
MAX_OUTPUT_BYTES = 512 * 1024

def reencode_upload_as_png(raw: object) -> bytes:
    if type(raw) is not bytes:
        raise ValueError("Image bytes required")
    if not (1 <= len(raw) <= MAX_INPUT_BYTES):
        raise ValueError("Image input exceeds budget")

    try:
        with Image.open(BytesIO(raw)) as image:
            if image.format not in {"PNG", "JPEG", "WEBP"}:
                raise ValueError("Unsupported image type")

            width, height = image.size
            if width < 1 or height < 1 or width * height > MAX_PIXELS:
                raise ValueError("Image dimensions exceed budget")

            # Decode image; keep only pixels and strip unneeded metadata.
            converted = image.convert("RGBA")
            out = BytesIO()
            converted.save(out, format="PNG")
            png_bytes = out.getvalue()
    except (UnidentifiedImageError, OSError) as exc:
        raise ValueError("Invalid image") from exc

    if len(png_bytes) > MAX_OUTPUT_BYTES:
        raise ValueError("Encoded image exceeds budget")
    return png_bytes
```

After re-encoding, the application can **save `png_bytes` as an asset** and return an internal URL. If a `data:` URL is strictly necessary, call `base64.b64encode(png_bytes)` and prepend the **fixed `data:image/png;base64,` prefix**.

**Important limitations:** this is an illustration, not a complete image-processing service. Enforce timeouts, memory/CPU quotas, frame-count/animated-image checks, metadata/decoder bounds, and library updates. Pillow warns on decompression bombs by pixel threshold, yet does not replace runner-level resource limits. Production may need handling for truncated images, color modes, EXIF/ICC policies, pre/post-decode pixel checks, and isolated image decoders.

### 11.2. Why Not Check Only the Prefix?

Error-prone pattern:

```python
def looks_safe(raw_url: str) -> bool:
    return raw_url.startswith("data:image/png;base64,")
```

An input with that prefix can still carry:
- Malformed Base64 payloads.
- Non-PNG bytes or corrupted PNGs.
- Oversized data causing decode/parse overhead.
- Images with abnormally high pixel counts.
- Content causing unexpected transcoding/metadata behavior.
- Strings unsuitable for concatenation into CSS source.

**A prefix validates only part of a declaration**, not the bytes/cost, and grants no permission to use the URL across arbitrary sinks.

## 12. JavaScript/Node.js: When Parsing External `data:` URLs

If an API genuinely accepts a **`data:image/png;base64,...`** from a client, treat it as an **untrusted byte container**, not an authorized link.

Initial Node.js validator example:

```javascript
const PNG_SIGNATURE = Buffer.from([
  0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a,
]);

const MAX_INPUT_BYTES = 256 * 1024;

function parseCandidatePngDataUrl(value) {
  if (typeof value !== "string") {
    throw new TypeError("Expected data URL string");
  }
  if (value.length > 400_000) {
    throw new TypeError("Data URL too long");
  }

  // INTENTIONALLY narrow policy: accept only PNG + canonical Base64.
  const match = /^data:image\/png;base64,([A-Za-z0-9+/]+={0,2})$/.exec(value);
  if (!match) {
    throw new TypeError("Unsupported data URL syntax");
  }

  const encoded = match[1];
  const maxEncodedLength = 4 * Math.ceil(MAX_INPUT_BYTES / 3);
  if (encoded.length > maxEncodedLength) {
    throw new TypeError("Image payload too large");
  }

  const bytes = Buffer.from(encoded, "base64");
  if (
    bytes.length === 0 ||
    bytes.length > MAX_INPUT_BYTES ||
    bytes.toString("base64") !== encoded ||
    !bytes.subarray(0, 8).equals(PNG_SIGNATURE)
  ) {
    throw new TypeError("Invalid PNG candidate");
  }

  return bytes;
}
```

This is only **superficial format, size, and PNG-signature screening**. It **does not verify a complete PNG or safe decoding**; bytes must proceed to a trusted, quota-bounded decode/re-encode pipeline. Never echo the client-submitted URL directly back into CSS or HTML.

Design points:

- The regex intentionally requires **exact `data:image/png;base64,...`**, rejecting arbitrary MIME parameters.
- Size limits apply **before and after** decoding.
- Base64 round-tripping rejects non-canonical forms that `Buffer.from` would otherwise tolerate.
- Signature checking is screening only—**not a digital signature or proof of file safety**.
- Passing `new URL(value)` does not prove MIME/bytes are trustworthy.
- After validation, convert into a **storage asset** and issue an ID; do not treat client-supplied data URLs as the final artifact.

### 12.1. Do Not Use `new URL` as a Sanitizer

```javascript
const u = new URL("data:text/html,Hello");
console.log(u.protocol); // "data:"
```

`new URL` parses URL syntax; it **does not judge whether content is safe**. If logic checks only "the parser didn't throw," `data:text/html` slips through even when business rules expected an HTTPS image URL.

Conversely, if uploading images as bytes suffices, avoid accepting URLs altogether; a **blob/file upload** API design is often clearer.

## 13. Browser DOM: Setting Images Safely Without Building User HTML/CSS Source

Example where the product returns a server-generated HTTPS image URL:

```javascript
const img = document.createElement("img");
img.alt = "Product image";
img.src = "/assets/products/IMG-42.webp";
document.querySelector("#product").appendChild(img);
```

This avoids HTML string concatenation.

If background images come from a fixed asset set:

```javascript
const imageByTheme = new Map([
  ["plain", null],
  ["soft", "/assets/backgrounds/soft.webp"],
  ["contrast", "/assets/backgrounds/contrast.png"],
]);

function applyBackground(element, rawTheme) {
  if (!imageByTheme.has(rawTheme)) {
    throw new TypeError("Invalid theme");
  }

  const url = imageByTheme.get(rawTheme);
  element.style.backgroundImage = url
    ? 'url("' + url + '")'
    : "none";
}
```

Here all URLs are **constants in code**, with no client URL/CSS fragments. If URLs come from the backend, verify provenance and format; if from users, enforce per-sink policies as in section 9.

**DOM APIs do not automatically block dangerous schemes.** Assigning unverified strings to `img.src` or `element.style.backgroundImage` does not make them safe. DOM APIs merely avoid certain **HTML source concatenation** bugs.

## 14. HTML `style` Attribute and Multi-Parser Ambiguity

A server-rendered page might contain:

```html
<div style="background-image: url('data:image/png;base64,...')">
  Content
</div>
```

If code builds a `style="..."` string from untrusted values, it simultaneously faces:
- HTML attribute quoting/escaping.
- CSS declaration syntax.
- CSS `url(...)` syntax.
- URL/data scheme semantics.
- Image/font/stylesheet resource parsers.

**No single generic `htmlEscape` handles all five layers.** For user-controlled data, prefer rendering **allowlisted class names** or server-generated asset URLs in templates; never accept raw CSS from users.

Jinja2 template example:

```jinja2
{# class_name is chosen only from a mapping in server code. #}
<div class="{{ class_name }}">Content</div>
```

Properly autoescaping a class name is still insufficient if the server lets raw input pick arbitrary classes or inject free-form CSS values. **Business allowlists** eliminate the need to escape CSS grammar.

### 14.1. Why `CSS.escape` Is Unsuitable for Raw URLs

`CSS.escape` helps build safe **CSS identifiers** (such as class/ID names in selectors). It does not parse `data:`, verify MIME types, bound sizes, or guarantee a URL is safely placed inside CSS `url(...)`.

Do not use it as a substitute for:
- Asset ID allowlists.
- CSS property contracts.
- URL scheme/type policies.
- Image decode/re-encode pipelines.
- Resource-type CSP.

## 15. When CSS Contains External Network URLs

Not all CSS URLs are `data:`. If an attacker can edit **full CSS**, they may attempt to make the browser fetch external resources via `url(...)`, `@import`, or other resource-fetching constructs.

Risks can include:
- Loading out-of-policy resources, impacting privacy.
- Tracking viewers via requests.
- Generating excessive requests/performance degradation.
- In certain setups, abusing selectors and resource loading to infer page state/data.

**Key distinction:** letting users pick a validated `data:image/png` **differs** from letting them write **entire CSS source**. Risk assessment must reflect the exact capabilities granted.

`data:` does not issue a network fetch to an external origin for its main payload, yet **content/consumers or other URLs in CSS** carry their own semantics. Never treat "no network URL at the prefix" as absolute proof that everything in a CSS/HTML string is safe.

## 16. Differences Between `data:`, `blob:`, and HTTPS Asset URLs

| URL type | Data source | Advantages | What must be controlled |
| --- | --- | --- | --- |
| `data:` | Payload embedded directly in URL | Self-contained, handy for very small assets | MIME, payload, size, sink, CSP |
| `blob:` | Runtime-created Blob/object URL | Good for in-session binary data | Creation authority, blob type, lifecycle and revocation |
| HTTPS asset URL | File/resource on server/CDN | Caching/ACL/revocation, easy distribution | Auth/ACL, host/origin policy, upload processing |
| Third-party HTTPS URL | Resource on external server | No internal storage needed | Destination policy, privacy, redirects, content trust |

**`blob:` is not `data:`**, nor is it trusted by default. A Blob can hold HTML/SVG or binary files; risk depends on sink, blob creation rights, and origin semantics. For local image previews, `URL.createObjectURL(blob)` can be appropriate when file type, resource limits, and `URL.revokeObjectURL` cleanup are enforced.

For frequently reused assets, an HTTPS file is typically easier to cache, audit, and revoke than repeating inline `data:` URLs across CSS/HTML. Never assume "inline is always faster."

## 17. Performance Impact and Resource Limits

A very large `data:` URL can:
- Bloat HTML/CSS size and transfer time.
- Increase parse, decode, and memory allocation cost.
- Cause duplication across pages or components reusing the same payload.
- Reduce independent caching efficiency compared to asset URLs.
- Generate oversized logs/traces if raw URLs are recorded.
- Overload decoders when pixel dimensions vastly exceed compressed bytes.

Distinguish:

- **URL length limits in characters/bytes.**
- **Decoded byte limits.**
- **Dimension and total pixel limits.**
- **CPU, RAM, job count, and output budgets.**
- **Limits on embedded resources per page.**

Base64 expands size beyond the raw bytes, so weigh payload size before inlining. Never set huge size thresholds just to "allow all data URLs" when the business only needs small icons of a few kilobytes.

### 17.1. Where to Decode?

Do not push all verification onto the browser when data is uploaded and shown to other users. Server-side verification/re-encoding avoids forcing recipients to parse arbitrary attacker-crafted bytes. Nevertheless, server-side image processing also exposes parser/DoS surfaces and needs quotas, updated libraries, and proper isolation.

### 17.2. Logs Must Not Contain Full Data URLs

A `data:` string can be huge and carry private data. Instead of logging raw URLs:

```text
bad:  background_url=data:image/png;base64,<hundreds of KB of data>
good: asset_id=IMG-42, mime=image/png, bytes=12345, status=accepted
```

For security logs, record enough metadata for investigation without leaking private images or causing log amplification. Never log full payloads in telemetry, tracing, or exception messages.

## 18. Canonicalization: Same Content Can Have Multiple Representations

Different inputs can decode to the same data or be parsed under similar rules:

- Schemes are typically **case-insensitive** per URL semantics, though an app may intentionally accept only one canonical form.
- Media types and parameters have their own comparison rules; never verify formats via naive string checks.
- Payloads can use percent-encoding or Base64.
- Some parsers accept Base64 with or without padding; validators must define **accepted forms**.
- HTML entity parsing, CSS string parsing, and URL decoding can occur across **multiple layers**.
- A string validated before decoding can change meaning after a subsequent decode.

**Do not "decode until no `%` remains"** and assume it is safe normalization. Designate one parser per layer, validate post-decode data per contract, and pass the **validated output** forward instead of reverting to the raw string.

### 18.1. Anti-Pattern: Prefix-Based Policy

```javascript
// UNSAFE: trusts any data URL with a matching prefix.
function isImage(raw) {
  return raw.startsWith("data:image/");
}
```

This function:
- Can accept unwanted image subtypes.
- Imposes no payload bounds or byte verification.
- Does not verify the image actually decodes.
- Does not verify the URL is safe for CSS source concatenation.
- Does not govern reusing the same URL in iframes, links, or documents.

**Allowlists must express real policy**, such as PNG/JPEG/WebP processed through the image pipeline and served as HTTPS assets—not merely containing `image/`.

## 19. CSS Data URLs and HTML XSS: Do Not Conflate the Two

Distinguish these flaws:

| Situation | Primary issue class | Defense |
| --- | --- | --- |
| User puts raw string in `style="..."` | CSS/HTML injection | Avoid source concatenation; class/asset allowlists |
| User supplies `data:text/html` for iframe | HTML document injection | Disallow arbitrary data HTML; frame policy/sandbox |
| User supplies `data:text/javascript` for script | Script loading/injection | Never let users pick script sources; CSP |
| User supplies external SVG for CSS background | Image/XML parsing + sink semantics | SVG/decoder policy, browser testing |
| User puts external HTTPS URL in CSS | Resource loading/tracking | Origin/host policy, CSP |
| User embeds huge image | Availability/DoS | Size/pixel/CPU quotas |
| User references another tenant's image URL | Authorization | Server-side ACL/ownership check |
| Data URL with secrets is rendered | Information disclosure | Never place secrets in output |
| User passes HTML into `innerHTML` | DOM XSS | `textContent`/DOM APIs or sanitizer |
| Server fetches user-supplied URL | SSRF if hitting unauthorized targets | Network/DNS/IP/redirect policy |

**URL encoding** solves one syntax boundary, **CSP** enforces a set of resource policies, **authorization** governs access rights, and **image processing** validates byte structures. None replaces all the others.

## 20. Testing: Proving `data:` Is Used Only in the Right Context

### 20.1. Test Matrix

| Input/scenario | Target or boundary | Expected result |
| --- | --- | --- |
| Build-pipeline Base64 PNG | CSS image | Displays properly if policy allows |
| Internal HTTPS asset URL | CSS image | Displays when asset is permitted |
| `data:text/plain,...` | Image/png only | Rejected |
| `data:text/html,...` | Link/iframe | Rejected per policy |
| `data:image/svg+xml,...` | Avatar upload | Rejected if raster-only |
| `data:text/javascript,...` | Script URL | Not authorized |
| `data:image/png;base64,....` invalid Base64 | Decoder | Rejected |
| Valid PNG prefix but invalid bytes | Image pipeline | Rejected after decode |
| Oversized data URL | Boundary validation | Rejected before heavy decoding |
| Small compressed file with huge pixel dimensions | Image decoder budget | Rejected |
| Raw URL with quotes/CSS delimiters | CSS source | Never becomes CSS code |
| Out-of-allowlist theme input | CSS class selection | Rejected |
| `img-src` allows data, `script-src` does not | CSP | Only appropriate images load |
| Font data URL when `font-src` disallows | CSP | Blocked per directive |
| URL retrieved from DB and re-rendered | Second-order flow | Re-validated at sink |
| User A references User B's private asset | Authorization | Access denied |
| Data URL with sensitive data | Output/logs | Never emitted or logged raw |
| `data:` as redirect target | URL policy | Rejected |
| SVG in `img` vs. iframe | Browser sink difference | Never extrapolate one sink's safety to another |
| Deleted/revoked image | Asset lifecycle | No longer accessible per policy |
| Browser/CSP version upgrade | Regression | Re-run resource loading tests |

### 20.2. Node.js Unit Tests for the Initial Validator

For `parseCandidatePngDataUrl` from section 12:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("rejects unsupported data URL content types", () => {
  const inputs = [
    "data:text/html,Hello",
    "data:image/svg+xml,%3Csvg%3E",
    "data:text/javascript,hello",
    "data:application/octet-stream;base64,AA==",
    "https://cdn.example.com/picture.png",
  ];
  for (const input of inputs) {
    assert.throws(() => parseCandidatePngDataUrl(input));
  }
});

test("rejects malformed base64", () => {
  assert.throws(() =>
    parseCandidatePngDataUrl("data:image/png;base64,not-base64!")
  );
});

test("rejects bytes that are not PNG", () => {
  const data = Buffer.from("not an image").toString("base64");
  assert.throws(() =>
    parseCandidatePngDataUrl("data:image/png;base64," + data)
  );
});

test("rejects oversized string before decoding", () => {
  assert.throws(() =>
    parseCandidatePngDataUrl("data:image/png;base64," + "A".repeat(400001))
  );
});
```

These tests **do not** prove a PNG with a valid signature is a safe image. Pair them with image decoder/re-encoding integration tests plus pixel, quota, and storage ACL checks.

### 20.3. CSS Class Allowlist Tests

For `applyBannerTheme` from section 4:

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("known theme becomes fixed class", () => {
  // DOM test environment provided by test runner.
  const el = document.createElement("div");
  applyBannerTheme(el, "brand");
  assert.equal(el.classList.contains("banner--brand"), true);
});

test("arbitrary CSS value is rejected", () => {
  const el = document.createElement("div");
  assert.throws(() => applyBannerTheme(el, "url(data:text/html,hello)"));
});
```

This unit test needs a **DOM test environment** (e.g., browser runner) because plain Node.js lacks global `document`. Selecting classes does not take URL/CSS source from input, so special characters cannot turn into CSS declarations through this branch.

### 20.4. Integration Tests with Browser/CSP

Verify:

1. A pre-built PNG icon using `data:image/png` actually renders under the app's `img-src`/CSS policy.
2. `data:text/html` URLs cannot appear in `iframe[src]` or `a[href]` when disallowed by policy.
3. CSP blocks unpermitted resource types—not merely appearing in headers.
4. When users enter raw CSS-like text, the actual DOM **contains no unintended style rules or attributes**.
5. If SVG is permitted, test **image context** separately from allowed/disallowed document contexts.
6. No secrets or private content are Base64-embedded in HTML/CSS/network logs.
7. HTML/CSS size, render latency, and memory remain within budgets.
8. Any email/PDF/WebView renderers enforce dedicated policies; never assume Chrome parity.
9. Re-run regression tests whenever updating browsers, frameworks, sanitizers, or CSP.
10. Remember outputs, logs, traces, and caches may retain inline URLs even if the browser blocks resource loads.

**Test in an authorized environment with mock data**, never using real private documents or real secrets as test payloads. Verify authorization across separate test-tenant objects.

## 21. Second-Order Data URL Injection: Stored Data Entering CSS Later

A URL string might come from a DB record or CMS:

```text
1. Tenant admin saves avatar_url to DB.
2. Backend returns avatar_url in API.
3. Frontend assigns avatar_url to CSS background-image.
4. Another widget reuses avatar_url in <a href>.
```

If step 1 checked only "starts with `data:image/`," that data could be reused at a **different sink with different semantics**. Even when an image is approved for image context, reusing the exact URL in links/iframes is not automatically authorized.

Better policy:
- Store **verified asset IDs and metadata**, not raw URLs acting as an "all-access pass."
- When the frontend receives data, bind fields to purpose: `avatarAssetId` is distinct from `externalWebsiteUrl`.
- UI components fetch URLs only from image-specific endpoints/serializers.
- When rendering HTML/CSS, use the proper sink and layer-appropriate encoding.
- Re-check asset permissions on read/load and sharing.
- Never emit a URL consumable as a document/script when only an image was intended.

This is **second-order injection**: input causes no issue when stored, but triggers when another consumer decodes or parses it as syntax.

## 22. If `data:` Must Stay in CSS: Review Process

If a product team decides to inline PNG icons in CSS, set explicit rules:

1. **Source:** bytes come solely from developer/build-pipeline-managed asset directories.
2. **Format:** verified PNG, never convertible arbitrarily to SVG/HTML.
3. **Limits:** small icons only; byte and pixel caps enforced.
4. **Serialization:** data URL generated by build scripts with a fixed prefix, never from requests.
5. **CSS:** `url("...")` structure authored by developers; no raw CSS concatenation.
6. **CSP:** `img-src` opens `data:` only if strictly required; never open `script-src data:`.
7. **No secrets:** assets are publishable content.
8. **Caching/performance:** evaluate number of inlined icons and reuse frequency.
9. **Testing:** verify real browser rendering, non-executable-sink regressions, and active CSP.
10. **Ownership:** icon sources and build pipelines cannot be altered by less-trusted parties.

If requirements fall outside these rules, an **internal HTTPS asset URL** or CSS class allowlist is usually cleaner.

## 23. Anti-Patterns and Alternatives

| Anti-pattern | Why is it wrong? | Replace with |
| --- | --- | --- |
| Accepting any URL starting with `data:` | Opens multiple MIME/content types | Per-sink scheme policy, deny by default |
| Accepting any `data:image/` | Can admit SVGs or out-of-policy formats | MIME allowlist and image pipeline |
| Checking only `data:image/png;base64,` | Does not verify bytes/pixels/size | Quota-bounded decode/re-encode |
| Treating Base64 as secret encryption | Easily decoded, exposed in source/logs | Never put secrets in URLs |
| Concatenating raw URLs into CSS `url(...)` | CSS parser still interprets input | Asset URL/class allowlist |
| Only HTML-escaping raw `style` | Does not protect full CSS grammar | Avoid raw styles; use properties/classes |
| Using `CSS.escape` to sanitize URLs | Escapes identifiers, not URLs | Dedicated URL/asset policy |
| Enabling CSP `data:` across all directives | Opens unneeded sinks | Enable only for exact resource types |
| Letting users put `data:text/html` in iframes | Documents can contain active content | Disallow data HTML; frame policies |
| Letting users pick script data URLs | Users choose executable code | Deployment-managed script sources |
| Trusting any SVG because "it's an image" | SVGs have multiple execution contexts | Separate image/document, sanitize or rasterize |
| Reusing raw DB data URLs across fields | Different consumers carry different privileges | Purpose-specific fields + asset IDs |
| Accepting huge images because URL makes no network fetch | Decoding/parsing still consumes resources | Size/pixel/CPU/RAM quotas |
| Assuming encoded URL grants viewing rights | Encoding is not authorization | Asset/tenant ACLs |
| Logging raw data URLs | Leaks data and bloats logs | Log minimal metadata |

## 24. Applied Scenario: User Avatars in a Dashboard

A dashboard lets users change their avatar and optionally use it as the background image of their profile card.

### 24.1. Risky Initial Design

Frontend receives:

```json
{
  "avatar": "data:image/svg+xml,<svg ...>",
  "theme": "custom"
}
```

and runs:

```javascript
card.style.backgroundImage =
  "url(" + response.avatar + ")";
```

Issues:
- The client has no assurance the image bytes were checked.
- `avatar` is untrusted data interpolated into CSS `url(...)` source.
- No MIME/type policy, size/pixel budget, or asset authorization.
- If another view reuses `avatar` in `iframe[src]` or `a[href]`, the consumption context shifts.
- Potential log/data leaks if full Base64 is saved in analytics.
- Cannot rely on `img-src data:` to treat all avatar data as safe.

### 24.2. Better Design

Backend upload:

```text
POST /api/avatar
  -> authenticate user
  -> cap upload bytes
  -> decode/re-encode PNG/WebP
  -> cap pixels and strip metadata
  -> store asset with owner/tenant
  -> return {"assetId":"IMG-42"}
```

Frontend receives the asset ID and system-derived URLs only:

```javascript
function avatarUrl(assetId) {
  if (typeof assetId !== "string" ||
      !/^IMG-[0-9]{1,10}$/.test(assetId)) {
    throw new TypeError("Invalid asset ID");
  }

  // /assets/... endpoint checks permissions for private resources.
  return "/assets/avatars/" + encodeURIComponent(assetId);
}

function renderAvatar(img, assetId) {
  img.src = avatarUrl(assetId);
  img.alt = "Avatar";
}
```

For backgrounds, assign the CSS property with a **code-built URL**, never a raw data URL:

```javascript
function renderAvatarBackground(card, assetId) {
  const approvedPath = avatarUrl(assetId);
  card.style.backgroundImage = 'url("' + approvedPath + '")';
}
```

If avatars require access control, the image endpoint must check **principal/ACL or capability**. `IMG-42` is just an illustrative ID format; **matching a regex does not grant permission to read an image**.

### 24.3. What If an Offline Preview as `data:` Is Needed?

You can create a **short-lived local preview** from client-selected bytes. That remains untrusted data before server processing. Avoid persisting preview URLs as permanent entitlements or letting users submit others' data URLs to arbitrary sinks.

Once the upload is verified, the server issues a stable asset ID/URL. Distinguish:
- Unapproved previews, used strictly temporarily inside controlled UI scope.
- Official assets verified for format, permissions, size, and storage.
- Shared links or public URLs requiring separate policies.

## 25. Self-Assessment Questions

1. How does a `data:` URL differ from an HTTPS URL regarding where content lives?
2. Why is `data:image/png;base64,...` insufficient to prove a file is a valid PNG?
3. Does Base64 protect private images or API keys? Why?
4. For the exact same SVG, why can using it in `<img>` vs. an iframe have different semantics?
5. When `data:` appears inside CSS `url(...)`, which parsers participate at minimum?
6. Why is `CSS.escape` not a validator/sanitizer for data URLs?
7. If CSP allows `img-src data:` but disallows `script-src data:`, what distinction is created?
8. If a page only needs developer-supplied icons, why are CSS classes or HTTPS assets easier to govern than raw URLs?
9. Why should `data:text/html` not be accepted for external links even with HTML-attribute escaping?
10. What risks can a data URL with a tiny compressed image yet huge pixel dimensions pose?
11. Why can storing raw data URLs in a DB and reusing them in another widget create second-order injection?
12. Why must files with a matching media type still pass through a decoder and resource limits?
13. When a data URL is written to logs, does Base64 prevent information leakage?
14. For another tenant's avatar, can URL encoding or CSP replace ACLs?
15. How does `blob:` differ from `data:` and HTTPS asset URLs regarding lifecycle and usage rights?

## 26. Code Review Checklist

When inspecting a field or code path using the `data:` scheme, check:

1. **Source:** developer asset, upload, request, CMS, DB, email, LLM output, or webhook?
2. **Sink:** CSS image, `img[src]`, font, link, iframe, script, stylesheet, or backend fetch?
3. **Is `data:` actually needed?** Could an asset URL or CSS class work instead?
4. **Scheme policy:** only required schemes allowed, never accepting a URL merely because parsing succeeded?
5. **MIME:** content types allowlisted and SVG/HTML/script excluded unless required?
6. **Payload:** bounded before/after Base64 decoding and byte-validated?
7. **Decoder:** checks pixel dimensions, handles malformed files, re-encodes?
8. **CSS:** avoids concatenating raw input into `url(...)` or style source?
9. **HTML:** applies attribute escaping and avoids `innerHTML`?
10. **CSS escape:** avoids mistaking `CSS.escape` or HTML escaping for URL sanitization?
11. **CSP:** `data:` restricted to needed directives, especially never opening script sources?
12. **Browser:** tested across sinks and navigation/document restrictions?
13. **SVG:** distinguishes image mode vs. document mode and non-browser renderers?
14. **Network:** any external/host fetches or resource loaders needing separate policies?
15. **Authorization:** user permitted to use/read the asset, right tenant and TTL?
16. **Secrets:** does payload contain private data placed into HTML/CSS/logs/emails?
17. **Storage:** internal asset IDs and filenames used instead of raw data URLs where suitable?
18. **Resource bounds:** byte, pixel, CPU, RAM, output, and concurrency budgets enforced?
19. **Second-order:** URLs from DB/cache/queues re-validated at the consumer?
20. **Testing:** validator unit tests and browser integration/CSP regression tests present?
21. **Lifecycle:** permissions, revocation, deletion, or blob URL revocation managed?
22. **Production parity:** browsers, PDF/email renderers, CSP, sanitizers, and decoders tested at real versions?

The goal of code review is not merely asking **"does the URL start with `data:image/`?"** but determining **who created the payload, what data it holds, which sink processes it, and who is permitted to view the result**.

## 27. Summary

The **`data:` scheme** embeds payloads directly inside URLs. In CSS, it often appears in `background-image: url("data:image/...")` or `@font-face`, useful for small developer-controlled assets. Yet the same scheme can carry HTML, SVG, JavaScript, or binary data; **risk shifts according to media type and consumption context**.

No single escape function provides complete protection. **URL encoding** preserves URL structure; **HTML/CSS escaping** preserves syntax in outer wrappers; **validation** enforces permitted schemes/MIME/sources; **CSP** restricts resource sinks; **authorization** governs who can view and use data; **quotas/decoders** limit bugs and DoS.

The preferred design **does not accept raw user `data:` URLs for direct insertion into CSS/HTML**. For uploaded images, decode, verify, re-encode, and serve via **server-managed asset IDs/HTTPS URLs**. Use inline data URLs only when clearly justified, from trusted sources, and bounded by bytes, types, and sinks.

The defining question is: **"Is this `data:` string strictly a controlled image inside a CSS image context, or are we letting untrusted data decide the content and how the browser interprets the resource?"**
