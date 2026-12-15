# Hostname Allowlisting: Restricting URL Origins in CSS and Web Interfaces

## 1. Why Is Hostname Allowlisting an Injection Defense?

Websites can reference images, fonts, stylesheets, icons, and other resources via URLs. In CSS, URLs appear in properties such as `background-image`, `mask-image`, `cursor`, or `@font-face` and `@import` rules. If an application lets untrusted data decide URL targets freely, the browser or a backend service may connect to servers the system never intended to use.

Example of changing a background image:

~~~css
/* System-controlled image source. */
.banner {
  background-image: url("/assets/banners/default.webp");
}
~~~

If a developer instead takes a raw URL and concatenates it into CSS source:

~~~javascript
// UNSAFE: rawUrl both chooses the destination
// and participates in constructing CSS syntax.
function unsafeBanner(element, rawUrl) {
  element.style.cssText =
    "background-image: url(" + rawUrl + ")";
}
~~~

two **trust boundaries** arise:

- **CSS syntax:** input is concatenated into text that the CSS parser interprets as syntax.
- **URL destination:** the URL may point to an out-of-policy domain, causing the browser or server to issue unwanted network requests.

**Hostname allowlisting** accepts only hostnames belonging to **an organization-defined and controlled set**, rejecting all hostnames outside that set by default. For example, a dashboard might allow images only from `static.example.org` and `images.example.org`, never from arbitrary hosts across the Internet.

~~~text
Permitted (per example policy):
    static.example.org
    images.example.org

Disallowed:
    unknown-cdn.test
    static.example.org.evil.test
    fake-static.example.org
    127.0.0.1
~~~

A hostname allowlist is **not an absolute guarantee of safety**. After verifying the hostname, the application still must check **scheme, port, path, content provenance, resource permissions, redirects, and the context where the URL is used**.

This **"Hostname Allowlisting"** lesson belongs to the **"CSS and URLs"** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module examines vulnerabilities where untrusted data is interpreted as commands, queries, or executable syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. For CSS/URLs, the objective is keeping URLs and CSS structures under program control, limiting which network sources can be accessed, and protecting data at each sink.

### Learning Outcomes

After this lesson, you will be able to:

1. Distinguish **hostname, domain, origin, scheme, port, path, query, and fragment**.
2. Understand why ad-hoc `includes`, `startsWith`, or `endsWith` checks are insufficient to validate hosts.
3. Use standard URL parsers and exact allowlists per resource type.
4. Handle spoofed hosts, userinfo, IDN/Unicode, trailing dots, relative URLs, and IP literals.
5. Distinguish **CSS URL grammar escaping** from **hostname validation**.
6. Design separate source policies for images, stylesheets, and fonts.
7. Know when to add CSP, asset authorization, network egress, and SSRF defenses.
8. Write tests targeting realistic boundary-bypass cases.

## 2. Where Do URLs Appear in CSS?

| CSS syntax | Resource | What must be controlled |
| --- | --- | --- |
| `background-image: url(...)` | Background image | Host, scheme, size, tracking |
| `border-image-source: url(...)` | Border image | Image source and CSS grammar |
| `list-style-image: url(...)` | List marker image | Image source |
| `cursor: url(...), auto` | Cursor resource | Source and file type |
| `mask-image: url(...)` | Mask | Image source, privacy |
| `@font-face { src: url(...) }` | Font | Font host, CORS, size |
| `@import url(...)` | Stylesheet | Trustworthiness of imported **CSS code** |
| CSS image functions | Referenced resource | CSS grammar at that specific position |

Example application-owned stylesheet:

~~~css
@font-face {
  font-family: "UiSans";
  src: url("/fonts/ui-sans.woff2") format("woff2");
}

.card {
  background-image: url("/assets/cards/neutral.webp");
}

.badge {
  mask-image: url("/assets/icons/check.svg");
}
~~~

These literal URLs are far easier to audit than URLs assembled from requests. In particular, an **imported stylesheet via `@import`** is not equivalent to an image: imported CSS can alter numerous selectors, trigger additional requests, and affect the UI far more broadly than an image file.

## 3. A Hostname Is Not the Whole URL

An absolute URL structure:

~~~text
https://static.example.org:443/media/banner.webp?v=2#preview
  |            |          |        |            |     |
scheme      hostname     port     path         query fragment
~~~

- **Scheme:** `https:`, `http:`, or another scheme.
- **Hostname:** server name identified by the URL parser.
- **Port:** connection port, potentially normalized away by the parser if default.
- **Origin:** essentially the `(scheme, host, port)` tuple in the web model, not just the hostname.
- **Path:** identifies the resource on the server.
- **Query:** parameters following `?`.
- **Fragment:** client-side identifier after `#`; typically not sent in HTTP requests.
- **Userinfo:** optional username/password before `@` in a URL.

| Check type | Question |
| --- | --- |
| Hostname allowlist | Is the true host inside the trusted set? |
| Origin policy | Do protocol and port match the intended use? |
| Resource policy | Does the URL point to an approved image/font/CSS or asset? |
| Authorization | Is the actor/tenant allowed to read that resource? |
| Network policy | Are the resolved IP, redirects, and network path allowed? |
| CSS/HTML encoding | Is the URL expressed safely in the sink's grammar? |

**A matching hostname does not prove the URL is valid in every respect.** For example, a CDN permitting user uploads can host both approved assets and untrusted content under the very same hostname.

## 4. Trust Boundaries Diagram

~~~mermaid
flowchart TD
    A["Input URL from HTTP / DB / CMS / AI"] --> B["Check schema, length, control chars"]
    B --> C["Standard URL parser"]
    C --> D{"Do scheme, hostname, port,<br/>userinfo match policy?"}
    D -->|No| E["Reject + audit metadata"]
    D -->|Yes| F{"Sink type?"}
    F -->|HTML img.src| G["DOM property + asset controls"]
    F -->|CSS url| H["CSS-safe asset builder / preset"]
    F -->|CSS import/font| I["Approved stylesheet/font origins"]
    F -->|Server fetch| J["SSRF controls:<br/>DNS, IP, redirects, egress"]
    G --> K["Browser request"]
    H --> K
    I --> K
    J --> L["Backend HTTP client"]
    M["Resource ID + tenant authorization"] -.-> G
    M -.-> H
    N["CSP and resource limits"] -.-> K
~~~

The critical decision point is **classifying the sink before picking the allowlist**. A host valid for images is not automatically valid for stylesheets, JavaScript, or backend network requests.

## 5. Why Substring Checks on URLs Are Wrong

### 5.1. `includes` Checks on Raw URLs

~~~javascript
// ANTI-PATTERN.
if (rawUrl.includes("static.example.org")) {
  useResource(rawUrl);
}
~~~

All of the strings below contain the trusted host name yet have a different real hostname:

~~~text
https://static.example.org.evil.test/img/a.webp
https://evil.test/path/static.example.org/a.webp
https://static.example.org@evil.test/img/a.webp
~~~

In the last line, `static.example.org` sits in **userinfo**, while the hostname is `evil.test`. Never identify a host via substring matching in a URL.

### 5.2. `startsWith` Checks

~~~javascript
// ANTI-PATTERN: hostname suffix can still vary.
rawUrl.startsWith("https://static.example.org")
~~~

A longer host can start with those exact characters. Schemes and hosts also undergo canonicalization, making raw string prefix checks unreliable.

### 5.3. Unbounded `endsWith` Checks

~~~javascript
// ANTI-PATTERN: character suffix is not a DNS label boundary.
host.endsWith("example.org")
~~~

To match subdomains, enforce a **dot label separator** matching the root domain; better yet, use exact hostnames whenever feasible.

## 6. Preferred Policy: Exact Hostnames, Deny by Default

If the system needs only two image hosts:

~~~javascript
const IMAGE_HOSTS = new Set([
  "static.example.org",
  "images.example.org",
]);
~~~

After parsing the URL, check:

~~~javascript
if (!IMAGE_HOSTS.has(url.hostname)) {
  throw new Error("Unsupported image hostname");
}
~~~

Benefits:

- Unlisted hosts are denied by default.
- Newly created subdomains do not inherit permissions implicitly.
- Staging/upload hostnames cannot bleed into production.
- Aligns with **least privilege**.
- Adding a new partner requires an explicit policy change.

### 6.1. When Are Wildcard Subdomains Appropriate?

Consider wildcard subdomains only when the organization **genuinely governs the entire permitted subdomain tree**, including DNS record creation, CNAMEs, tenant provisioning, and served content.

~~~javascript
function withinApprovedSubdomain(hostname, root) {
  return hostname === root ||
    hostname.endsWith("." + root);
}
~~~

Assume `root="assets.example.org"`:

| Hostname | Result |
| --- | --- |
| `assets.example.org` | Match |
| `a.assets.example.org` | Match |
| `a.b.assets.example.org` | Match |
| `notassets.example.org` | No match |
| `assets.example.org.evil.test` | No match |

**Warning:** this function checks only DNS name boundaries; it does not prove every subdomain is trustworthy. `hostname` must be canonicalized by a URL parser, while `root` must be a deployment-managed literal. If users can provision subdomains or subdomain takeover is possible, avoid wildcards.

## 7. Scheme, Port, and Userinfo Must Be Controlled

The same hostname does not guarantee the same origin or behavior:

~~~text
https://static.example.org/media/a.webp
http://static.example.org/media/a.webp
https://static.example.org:8443/media/a.webp
~~~

If the policy requires HTTPS on the standard port, also check:

~~~javascript
function originFieldsAllowed(url) {
  return url.protocol === "https:" &&
    url.hostname === "static.example.org" &&
    url.port === "" &&
    url.username === "" &&
    url.password === "";
}
~~~

In the WHATWG URL parser, default ports such as 443 for HTTPS are normally normalized to `url.port === ""`. Do not apply that exact check unchanged across non-WHATWG parsers. If the policy must detect whether a **port was written explicitly**, test and specify that explicitly.

**Userinfo should be rejected** in standard image, font, and stylesheet URLs: it is rarely needed and obscures the true hostname. Never accept a URL because a trusted domain appears before `@`.

## 8. JavaScript: Validator for CDN Images

Example accepting only **absolute HTTPS URLs** from two approved hostnames, rejecting userinfo, non-default ports, trailing-dot hostnames, and raw control chars:

~~~javascript
const ALLOWED_IMAGE_HOSTS = new Set([
  "static.example.org",
  "images.example.org",
]);

function validateImageCdnUrl(raw) {
  if (typeof raw !== "string" ||
      raw.length < 1 ||
      raw.length > 2048 ||
      raw !== raw.trim()) {
    throw new Error("Invalid URL");
  }

  // Check before the URL parser normalizes certain characters away.
  if (/[\u0000-\u001f\u007f]/u.test(raw)) {
    throw new Error("Control character");
  }

  let url;
  try {
    // No base: reject relative URLs.
    url = new URL(raw);
  } catch {
    throw new Error("Invalid URL syntax");
  }

  if (url.protocol !== "https:") {
    throw new Error("HTTPS is required");
  }
  if (!ALLOWED_IMAGE_HOSTS.has(url.hostname)) {
    throw new Error("Unsupported image hostname");
  }
  if (url.hostname.endsWith(".")) {
    throw new Error("Trailing-dot host not allowed");
  }
  if (url.port !== "") {
    throw new Error("Unsupported port");
  }
  if (url.username !== "" || url.password !== "") {
    throw new Error("Userinfo not allowed");
  }

  return url.href;
}
~~~

**Scope:** this is a **destination validator for browser-loaded images**, not an SSRF defense, does not verify the file is truly an image, does not check asset ownership, and does not allow using the URL directly as arbitrary CSS source. Applications must apply additional resource/ownership policies as needed.

### 8.1. Use the Exact Parsed and Validated Value

~~~javascript
const approvedUrl = validateImageCdnUrl(userSelectedUrl);

const img = document.createElement("img");
img.alt = "Illustrative image";
img.src = approvedUrl;
container.replaceChildren(img);
~~~

Benefits:

- DOM property assignment avoids constructing raw HTML source.
- `img.src` receives the exact URL evaluated by the parser.
- Scheme and host are constrained before any network request fires.

Keep in mind redirects, privacy, referrers, and the possibility of the remote source changing content.

### 8.2. When the Product Needs Only Internal Storage Images

There is no need to accept full URLs from clients. Use `asset_id` so the server validates permissions and builds the image route. Narrowing API capability carries far less risk than trying to "sanitize" arbitrary URLs.

## 9. IDNA and Unicode: Similar-Looking Hosts Are Not the Same Host

Internationalized Domain Names (IDNs) can contain Unicode and convert to ASCII/Punycode per the URL parser's IDNA rules. A hostname with Latin-like characters may actually be a completely different domain.

Key reminders:

1. Store allowlists as **canonical ASCII hostnames** under administrative control.
2. Compare the **hostname returned by the URL parser**, never "visually similar" strings.
3. Never replace Unicode dot/hyphen lookalikes with ad-hoc regexes.
4. Test parity between frontend (WHATWG URL) and backend parsers when both enforce policies.
5. Never use fuzzy matching or homoglyph-insensitive comparisons.

The validator in section 8 permits only exact `static.example.org` and `images.example.org`. Any other Unicode host fails to match after parsing and is rejected.

### 9.1. Uppercase Hostnames and Trailing Dots

DNS hostnames are normally case-insensitive; URL parsers canonicalize hostnames on common URLs. Thus raw `HTTPS://STATIC.EXAMPLE.ORG/...` parses to a lowercase hostname and passes an exact allowlist.

A host like `static.example.org.` with a trailing dot can be equivalent in DNS, yet the example above **chooses to reject it** to keep policy simple and tests unambiguous. Another system might normalize trailing dots before comparison; do so consistently across the entire pipeline without ignoring parser mismatches.

## 10. IP Literals, IPv6, and Internal Network Addresses

URLs can use IP addresses instead of domain names:

~~~text
https://192.0.2.10/media/a.webp
https://[2001:db8::10]/media/a.webp
~~~

These addresses use documentation ranges. Under an exact hostname policy, they **fail to match the allowlist** and are rejected.

However, there is a major difference between **browser-loaded URLs** and **backend-loaded URLs**:

- For browsers, network requests are subject to browser policies and CSP where applicable. Hostname allowlists govern which origins the product permits.
- For backends, an HTTP client can reach private networks, loopback, or metadata services. A hostname allowlist is **only the first step against SSRF**.

Notably, a DNS name can resolve to unexpected IPs, traverse CNAME chains, or change between check time and connect time. If the server fetches URLs itself, independent DNS/IP and network egress policies are mandatory.

## 11. CSS `url()` Has Its Own Language: Never Concatenate Raw URLs

CSS `url(...)` has different tokenization, quoting, and escaping rules from HTML attributes or URL syntax.

Code-owned literal example:

~~~css
.hero {
  background-image: url("/assets/banners/hero.webp");
}
~~~

Wrong example:

~~~javascript
// ANTI-PATTERN: raw input dictates CSS source.
element.style.cssText =
  "background-image: url(" + rawUrl + ")";
~~~

**A URL with a valid hostname can still contain characters meaningful to CSS grammar.** Checking `url.hostname` does not guarantee `rawUrl` can be safely interpolated into CSS values in every context.

### 11.1. Three Separate Layers

| Layer | Question | Defense |
| --- | --- | --- |
| CSS grammar | Can data break out of `url(...)` or alter declarations? | Avoid concatenating raw CSS; CSS-safe serialization/presets |
| URL destination | Which hostname, scheme, and origin does the URL target? | URL parser + allowlist |
| Resource trust | Is the fetched file trustworthy and authorized? | Asset mapping, content checks, authorization |

### 11.2. Why Is `CSS.escape` Not Enough?

`CSS.escape(...)` is primarily for escaping **CSS identifiers** such as class/ID names inside selectors. It is **not a URL validator** and not a multipurpose encoder for arbitrary CSS values.

`encodeURIComponent` likewise fits **URL components**, not validating hostnames or serializing full CSS grammar. Never substitute either API for controlling CSS source structure.

### 11.3. Do Not Equate CSS URLs with `javascript:` Links

In modern browsers, a `javascript:` URL in an ordinary CSS image property **must not be equated** with `a.href="javascript:..."` or `script.src`. URL consumers have distinct semantics. Even without executing JavaScript that way, CSS injection can still load external resources, manipulate UI, and hurt privacy.

## 12. Stronger Design: Use Asset IDs or Theme Presets

If a product only needs users to pick a banner, **do not let them submit full URLs**.

Client:

~~~json
{
  "banner": "spring_campaign"
}
~~~

Frontend literal mapping:

~~~javascript
const BANNER_ASSETS = Object.freeze({
  spring_campaign: "/assets/banners/spring.webp",
  autumn_campaign: "/assets/banners/autumn.webp",
  neutral: "/assets/banners/neutral.webp",
});

function setBanner(element, bannerKey) {
  if (!Object.prototype.hasOwnProperty.call(
    BANNER_ASSETS, bannerKey
  )) {
    throw new Error("Unsupported banner");
  }

  // Both URL and CSS syntax are fully code-controlled.
  const asset = BANNER_ASSETS[bannerKey];
  element.style.backgroundImage = 'url("' + asset + '")';
}
~~~

With this design, external input is only a **key choosing an allowed option**, unable to introduce hostnames or alter CSS grammar. Code-defined asset URL literals contain no unexpected CSS syntax.

### 12.1. When Using Dynamic Asset IDs

~~~javascript
function bannerRoute(assetId) {
  if (typeof assetId !== "string" ||
      !/^[A-Za-z0-9_-]{1,64}$/.test(assetId)) {
    throw new Error("Invalid asset ID");
  }
  return "/assets/banners/" + encodeURIComponent(assetId) + ".webp";
}
~~~

A well-formed ID still must be **server-authorized per actor/tenant**, and the endpoint must enforce access checks on every fetch. Generated URL structure stays fixed; users never control hostnames or raw CSS.

If URLs carry signed tokens or complex paths, never copy that concatenation pattern for arbitrary URLs; consider an `<img>` element or a strictly contracted CSS URL serializer.

## 13. When External Images Must Render, Prefer DOM `img.src`

If the product genuinely requires images from two approved CDNs:

~~~javascript
function showExternalImage(container, rawUrl) {
  const approvedUrl = validateImageCdnUrl(rawUrl);

  const image = document.createElement("img");
  image.alt = "Selected image";
  image.loading = "lazy";
  image.src = approvedUrl;

  container.replaceChildren(image);
}
~~~

Here the URL skips CSS source concatenation; the DOM property holds the URL directly. Still:

- The source host can change served content over time.
- Image requests can reveal metadata per browser/referrer policy.
- URLs can carry query tokens or tracking identifiers.
- Private assets still need separate authorization.
- Browser/CSP can restrict loads without replacing app-side policy.

**`img.src` does not filter hostnames automatically.** Skipping validation while switching from `innerHTML` to DOM APIs eliminates only one HTML injection layer, not network destination control.

## 14. `@import`: Stylesheets Need Stricter Policy Than Images

`@import` loads **a stylesheet**:

~~~css
@import url("/css/theme-base.css");
~~~

If customers can enter an `@import` URL:

~~~css
/* DISCOURAGED when source is client-controlled. */
@import url("https://unreviewed.example/theme.css");
~~~

the app grants an external stylesheet sweeping influence over the UI and further network requests. A hostname allowlist for **images** does not authorize **CSS code**.

### 14.1. Use Theme IDs and Approved Sources

~~~json
{"theme": "dark"}
~~~

Server or frontend maps `dark`/`light` to build/deployment-managed classes or stylesheets. When CDN loading is necessary, policies should name **exact stylesheet assets/versions** rather than every file on a host.

### 14.2. CSS Can Cause Security Impact Without Running JavaScript

An external stylesheet can:

- Hide/show elements to misrepresent state to users.
- Alter buttons, warnings, and notices.
- Issue network requests to resources inside CSS rules.
- In certain threat models, combine selectors and resource loads to infer DOM/attribute data.
- Trigger heavy resource loads or expensive layout/parsing work.

Therefore, **never assume arbitrary CSS is safe merely because it differs from JavaScript**.

## 15. `@font-face`: Dedicated Font Hostname Policy

System-managed font example:

~~~css
@font-face {
  font-family: "ProductSans";
  src: url("https://static.example.org/fonts/product.woff2")
       format("woff2");
  font-display: swap;
}
~~~

Fonts have specific loading rules, often needing proper CORS for web fonts, file integrity/versioning, and size bounds. If allowing external fonts, check:

1. Exact host or origin designated for fonts.
2. HTTPS scheme and standard port.
3. Approved file source/version.
4. Appropriate CSP `font-src`.
5. Never let users submit raw `@font-face` rules.
6. Privacy, consent, and performance when loading externally.

**An allowed image host is not automatically an allowed font host.**

## 16. CSP Supports Hostname Allowlists in the Browser

**Content Security Policy (CSP)** can restrict resource origins by type. Illustrative policy:

~~~http
Content-Security-Policy: default-src 'self'; img-src 'self' https://static.example.org https://images.example.org; font-src 'self' https://static.example.org; style-src 'self'; object-src 'none'
~~~

General meaning:

- `img-src` governs many image sources, including images loaded via CSS.
- `font-src` restricts web font origins.
- `style-src` governs stylesheets and certain style usages per CSP level.
- `default-src` acts as fallback for covered resource directives.
- `object-src 'none'` restricts rarely needed embedded plugin content.

This is a **conceptual sample**, not production CSP safe to copy verbatim. In practice, evaluate `style-src-attr`, `style-src-elem`, nonces/hashes, frameworks, browser compatibility, and legitimate resource sources.

### 16.1. CSP Does Not Replace Application Policy

Even with CSP `img-src`, backend/frontend still need policy because:

- Out-of-policy URLs could still be stored in the DB before the browser blocks them.
- URLs may be reused in endpoints not protected by CSP.
- Users/tenants may have different permissions.
- CSP host allowlists do not verify **paths and ownership** of assets.
- Apps should return clear validation errors rather than relying on browser network failures.

### 16.2. CSP Does Not Prevent Server-Side SSRF

If the backend fetches images from URLs, CSP does not control the backend HTTP client. Dedicated **DNS/IP, redirect, and egress controls** are required.

## 17. Server-Side Fetch: Hostname Allowlists Are Only the First Layer Against SSRF

A backend may fetch images from URLs to resize and store them:

~~~text
Request image_url
    -> URL validation
    -> HTTP client fetch
    -> Image parser/processor
    -> Storage
    -> Frontend uses server-managed asset
~~~

Here, risks extend beyond hostnames:

- **Redirects:** an allowlisted host might redirect to another host/IP.
- **DNS:** an allowed hostname might resolve to private, loopback, link-local, or metadata addresses.
- **DNS rebinding:** the IP changes between check time and connection time.
- **CNAME/proxies:** actual connection paths can differ from expectations.
- **Credentials:** HTTP clients might send sensitive headers/tokens externally.
- **Resource exhaustion:** huge files, slow downloads, decompression/image bombs.
- **Parser bugs:** image libraries may have vulnerabilities independent of URLs.

### 17.1. Defense in Depth

1. Parse and allowlist scheme, hostname, port.
2. Select only hostnames genuinely governed by the organization.
3. Block redirects by default or **revalidate every hop** if permitted.
4. Resolve DNS, inspect IPv4/IPv6, and reject addresses outside permitted networks.
5. Pin connections to the checked IP where client/runtime supports it to prevent DNS TOCTOU.
6. Enforce independent network egress firewall/proxy policies.
7. Never send unintended credentials.
8. Bound timeouts, response bytes, content types, decode sizes, and max redirects.
9. Process media inside least-privilege, quota-bounded workers.
10. After importing, reference system-owned asset IDs instead of raw external URLs.

This is a suggested architecture, not a complete guide to writing an SSRF-proof HTTP client from scratch. For sensitive systems, use vetted components/network proxies.

## 18. Python: Example Checking Hosts Before Further Processing

A Python function inspecting only the **URL string**, without making network fetches:

~~~python
from urllib.parse import urlsplit

IMAGE_HOSTS = frozenset({
    "static.example.org",
    "images.example.org",
})

def validate_image_url_string(raw: object) -> str:
    if type(raw) is not str or not (1 <= len(raw) <= 2048):
        raise ValueError("Invalid URL")

    if raw != raw.strip():
        raise ValueError("Unexpected whitespace")
    if any(ord(c) < 0x20 or ord(c) == 0x7f for c in raw):
        raise ValueError("Control characters not allowed")

    try:
        parsed = urlsplit(raw)

        if parsed.scheme.lower() != "https":
            raise ValueError("HTTPS required")
        if parsed.hostname not in IMAGE_HOSTS:
            raise ValueError("Unsupported host")
        if parsed.hostname.endswith("."):
            raise ValueError("Trailing dot not allowed")
        if parsed.username is not None or parsed.password is not None:
            raise ValueError("Userinfo not allowed")
        if parsed.port not in (None, 443):
            raise ValueError("Unsupported port")
    except ValueError:
        raise ValueError("URL rejected") from None

    return raw
~~~

**Limitations:**

- `urllib.parse` is not a full security validator; frontend WHATWG URL and Python may parse/normalize edge cases differently.
- For Unicode hostnames, the example admits only two exact ASCII hosts; other IDNs are rejected.
- The function does not fully canonicalize; returning raw input is unsuitable if downstream code transforms it further.
- It does not handle DNS/IP resolution, redirects, egress, or resource permissions. **Never call this function alone and issue an HTTP request with unguarded defaults claiming SSRF is solved.**
- Default ports can be represented differently across URL parsers; test each runtime.

When arbitrary URLs are unnecessary, **resource IDs** are the superior design.

## 19. Right Hostname Does Not Equal Right Path/Asset

URLs sharing a hostname can point to resources with different permissions or contents:

~~~text
https://static.example.org/media/banner.webp
https://static.example.org/uploads/tenant-b/file.svg
https://static.example.org/redirect?to=...
https://static.example.org/private/document
~~~

These routes are illustrative fixtures. If a host serves user uploads or multiple tenants, permitting the hostname does not ensure access rights to individual assets.

### 19.1. When Paths Are a Security Condition

Checking `url.pathname.startsWith("/media/")` can filter functionality, yet **does not replace** verifying asset IDs against permissions—especially if the origin has multiple path-normalization behaviors or redirects.

Preferred API:

~~~json
{
  "asset_id": "asset_123",
  "operation": "use_as_banner"
}
~~~

Server:

1. Authenticate actor.
2. Verify the asset belongs to the right tenant and is valid for the operation.
3. Check media type, size, and asset status.
4. Return a server-managed route/storage URL.
5. The asset endpoint re-checks access permissions on download if private.

### 19.2. Queries and Referrers

Image URLs can hold tokens or tracking identifiers in queries. Resource requests can appear in logs/proxies or leak referrers depending on policy. Never treat hostname allowlists as secret protection. Avoid placing secrets into public URLs, limit logging full queries, and apply an appropriate referrer policy.

## 20. Relative URLs and Protocol-Relative URLs

Strings:

~~~text
/assets/banner.webp
images/banner.webp
//static.example.org/media/banner.webp
~~~

are not absolute HTTPS URLs.

- Relative URLs resolve against a **base URL**.
- `//host/path` is a *network-path reference*, which can choose a different hostname upon resolution.
- An internal relative route may fit the product, yet must be governed under a separate contract from full external URLs.

### 20.1. Two Explicit Contracts

**A. Absolute CDN URLs only:** use `new URL(raw)` without a base, then allowlist scheme/host/port. Relative URLs are rejected.

**B. Internal only:** accept an asset ID and have the server construct paths starting with `/assets/...`. Never infer routes from raw user-supplied URLs.

If resolving relative URLs with `new URL(raw, base)`, the base must be app-controlled and the **resulting origin** must be checked against policy. Never assume every string starting with `/` is an internal route, because `//evil.test/...` has different semantics.

## 21. CSS Custom Properties Are Not URL Sanitizers

CSS custom properties like `--banner-image` can hold reusable CSS tokens:

~~~css
.banner {
  background-image: var(--banner-image);
}
~~~

Yet this is unsafe if code assigns raw user CSS strings into custom properties:

~~~javascript
// DISCOURAGED when rawCssValue comes from external sources.
element.style.setProperty("--banner-image", rawCssValue);
~~~

`var(...)` does not turn untrusted CSS source into harmless data. Map presets to literal CSS values instead:

~~~javascript
const IMAGE_PRESETS = {
  neutral: 'url("/assets/banners/neutral.webp")',
  spring: 'url("/assets/banners/spring.webp")',
};

const safeCssValue = IMAGE_PRESETS[requestedPreset];
if (!safeCssValue) {
  throw new Error("Unsupported image preset");
}
element.style.setProperty("--banner-image", safeCssValue);
~~~

Here users pick only a **key**, never supplying CSS tokens or hostnames. If dynamic URLs are genuinely required, use a strictly contracted CSS-safe serializer rather than concatenating raw URLs into `url(...)`.

## 22. React, Vue, and Jinja2 Still Need URL Policies

Framework bindings normally prevent HTML string concatenation, yet do not automatically pick valid hostnames.

### 22.1. React

~~~jsx
function ApprovedImage({ rawUrl, alt }) {
  let url;
  try {
    url = validateImageCdnUrl(rawUrl);
  } catch {
    return <span>Invalid image</span>;
  }

  return <img src={url} alt={alt} loading="lazy" />;
}
~~~

This uses a validator specifically for image URLs, not scripts, stylesheets, or backend fetches. When users select banner presets, class/asset-ID mapping is even simpler.

### 22.2. Vue

~~~html
<template>
  <img :src="approvedImageUrl" :alt="altText" loading="lazy">
</template>
~~~

`approvedImageUrl` must be returned by policy. Never treat `:src` or `:style` as an automatic URL allowlist.

### 22.3. Jinja2

~~~html
<img src="{{ approved_image_url }}" alt="{{ alt_text }}">
~~~

With HTML autoescaping enabled, values are rendered safely inside **quoted attribute contexts**. Yet `approved_image_url` still must be validated for hostname/origin and asset permissions before rendering.

**HTML escaping, URL validation, and authorization are three independent defenses.**

## 23. Case Study: Dashboard Allowing Background Image Changes

A multi-tenant dashboard lets users pick a banner image.

### 23.1. Initial Design

~~~json
{
  "banner_url": "https://somewhere.example/image.webp"
}
~~~

~~~javascript
// ANTI-PATTERN: raw URL becomes CSS source without host policy.
dashboard.style.cssText =
  "background-image: url(" + settings.banner_url + ")";
~~~

Problems:

1. No control over network request targets.
2. Raw input can affect CSS parsing.
3. External hosts can track viewers.
4. Image contents can change over time.
5. If backend imports it, SSRF/redirect/DNS risks arise.
6. URL could reference another tenant's resource.

### 23.2. Fixed Design Using Asset IDs

API:

~~~json
{
  "banner_asset_id": "asset_123"
}
~~~

The backend checks actor/tenant, verifies the asset, and issues an internal URL. Frontend:

~~~javascript
function setDashboardBanner(element, approvedAssetId) {
  if (typeof approvedAssetId !== "string" ||
      !/^[A-Za-z0-9_]{1,64}$/.test(approvedAssetId)) {
    throw new Error("Invalid asset ID");
  }

  const path = "/assets/banners/" +
    encodeURIComponent(approvedAssetId) + ".webp";

  // Code fixes URL shape and ID constrains characters.
  element.style.backgroundImage = 'url("' + path + '")';
}
~~~

**Assumption:** the backend already verified the actor may use the asset, and the asset endpoint continues enforcing read access. The frontend regex does not replace authorization.

### 23.3. If Images from External Partners Are Mandatory

Separate an import workflow:

1. API accepts URLs under strict partner policies.
2. Backend importer enforces SSRF controls and egress restrictions.
3. Verify content type, size, and decoding inside a restricted worker.
4. Save file as a server-managed asset.
5. Return `asset_id` rather than letting the frontend use arbitrary external URLs directly as CSS source.

This adds operational overhead yet cuts tracking and runtime dependency on external hosts.

## 24. JavaScript Unit Tests for Hostname Allowlists

Node.js test runner example, assuming `validateImageCdnUrl` from section 8 is exported from `image-url-policy.js`:

~~~javascript
import test from "node:test";
import assert from "node:assert/strict";
import { validateImageCdnUrl } from "./image-url-policy.js";

test("accepts an approved HTTPS image URL", () => {
  assert.equal(
    validateImageCdnUrl(
      "https://static.example.org/media/banner.webp"
    ),
    "https://static.example.org/media/banner.webp"
  );
});

test("normalizes scheme and hostname casing", () => {
  assert.equal(
    validateImageCdnUrl(
      "HTTPS://STATIC.EXAMPLE.ORG/media/banner.webp"
    ),
    "https://static.example.org/media/banner.webp"
  );
});

test("rejects misleading hosts and userinfo", () => {
  for (const raw of [
    "https://static.example.org.evil.test/media/a.webp",
    "https://notstatic.example.org/media/a.webp",
    "https://evil.test/path/static.example.org/a.webp",
    "https://static.example.org@evil.test/media/a.webp",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});

test("rejects unsupported schemes and ports", () => {
  for (const raw of [
    "http://static.example.org/media/a.webp",
    "javascript:console.log('demo')",
    "data:image/png;base64,AA==",
    "https://static.example.org:8443/media/a.webp",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});

test("rejects relative URLs and trailing dot", () => {
  for (const raw of [
    "/media/a.webp",
    "//static.example.org/media/a.webp",
    "https://static.example.org./media/a.webp",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});

test("rejects unexpected whitespace and control chars", () => {
  for (const raw of [
    " https://static.example.org/media/a.webp",
    "https://static.example.org/media/a.webp ",
    "https://static.example.org/media/a.webp\n",
  ]) {
    assert.throws(() => validateImageCdnUrl(raw));
  }
});
~~~

This is a **test template**, not executed within the scope of this article. When integrating, export the function from the module and also verify URL parser behavior on real production browsers/runtimes.

### 24.1. Why Test Negative Cases Too?

A unit test accepting only valid URLs never proves an allowlist works. Testing **spoofed hosts, userinfo, ports, schemes, whitespace, and relative URLs** is what verifies safety boundaries.

### 24.2. URL Parsers and Browser Parity

Node.js `URL` and modern browsers share the WHATWG URL model, yet implementation versions can diverge. Python/Java backends can have different parser rules. When policies run across multiple layers, verify consistency so a backend never accepts a URL that a browser resolves to a different host.

## 25. Comprehensive Test Matrix

| Case | Input / environment | Expectation |
| --- | --- | --- |
| Exact host | `static.example.org` | Accepted in image policy |
| Unknown host | `evil.test` | Rejected |
| Spoofed suffix host | `static.example.org.evil.test` | Rejected |
| Spoofed prefix host | `notstatic.example.org` | Rejected |
| Trusted domain in path | `evil.test/path/static.example.org` | Never treated as trusted hostname |
| Userinfo | `static.example.org@evil.test` | Rejected |
| HTTP | `http://static.example.org/...` | Rejected if HTTPS-only |
| Non-default port | `:8443` | Rejected |
| Default port | `:443` | Handled consistently per parser normalization and policy |
| Host with trailing dot | `static.example.org.` | Rejected/normalized consistently |
| Uppercase host | `STATIC.EXAMPLE.ORG` | Canonicalized/compared consistently |
| Unicode IDN | Homoglyph resembling trusted domain | Rejected by exact canonical allowlist |
| IP literal | IPv4/IPv6 URL | Rejected by host-only allowlist |
| Special schemes | `javascript:`, `data:`, `blob:` | Rejected by HTTPS CDN policy |
| Relative URL | `/assets/a.webp` | Permitted only under dedicated internal route policy |
| Network-path URL | `//evil.test/a.webp` | Never treated as an internal route |
| CSS `url()` | URL with quotes/parentheses | Never interpolated raw into CSS source |
| `@import` | External stylesheet | Does not reuse image allowlist |
| `@font-face` | External font | Dedicated font policy + CORS/CSP |
| CSS custom property | User-supplied raw CSS | Never treated as sanitizer |
| Redirect | Valid initial host, different target | Appropriate browser/CSP or server redirect policy |
| DNS private IP | Allowlisted host resolves to internal network | Backend fetch blocked per SSRF controls |
| CDN with uploads | Right host, user-controlled path | Content not trusted automatically |
| Cross-tenant resource | Another tenant's asset ID | Rejected by backend |
| CSP | Image from host outside `img-src` | Blocked per browser policy where supported |
| Token in query | Sensitive URL | Never exposed in logs/referrers |
| Post-validation normalization | URL transformed afterward | Never pass unverified forms to final sink |
| Browser/backend mismatch | Same raw URL across two parsers | No dangerous host disagreement |

### 25.1. What Should Browser Integration Tests Check?

- DOM receives allowlisted URLs, never raw URLs.
- With presets, CSS values contain only literal asset sources.
- No network requests hit out-of-policy hosts.
- Resource CSP directives fire in real environments.
- Users cannot select another tenant's assets.
- CMS source updates do not grant permission to load stylesheets/scripts.
- Decoded URLs read from the DOM are not re-injected unprotected into HTML/CSS source.

## 26. Common Misconceptions

**"Just checking that the URL contains a trusted hostname."** False. A trusted host can sit inside the path, query, or userinfo. Always compare **parsed hostnames**.

**"`startsWith("https://static.example.org")` is strict enough."** False. Hostnames can append suffixes that change the real host.

**"`endsWith("example.org")` checks valid subdomains."** False without checking the `.` label boundary; moreover, subdomains must genuinely lie inside the trust boundary.

**"Once the hostname matches, the URL is safe."** False. Scheme, port, path, asset permissions, and redirects remain.

**"HTTPS means the image/CSS is vetted."** No. HTTPS secures transport to that host, not whether untrusted users uploaded files onto that host.

**"One hostname allowlist works for CSS, images, fonts, and scripts."** No. Each resource type carries different trust levels and impact.

**"Once URL-encoded, it can be concatenated into `url(...)`."** No. URL component encoding does not replace CSS syntax-safe serialization.

**"`CSS.escape` is a URL sanitizer."** No. It is for CSS identifiers/selectors in appropriate contexts.

**"`element.style.setProperty` automatically keeps inputs safe."** No. CSSOM still parses value grammar/semantics, and embedded URLs still require control.

**"CSP replaces hostname validation."** No. CSP is browser defense in depth; business policies and backend network checks remain essential.

**"Backend allowlisted the hostname, so auto-following redirects is fine."** No. Redirects and DNS can reach out-of-scope hosts/IPs.

**"Hosts in the DB are always trusted."** No. Configs/URLs may come from tenants, CMS, or imports. Trust depends on provenance, write access, and target sinks.

**"CSS doesn't run JavaScript, so there's no injection risk."** False. CSS still carries network effects, parser/syntax injection, UI tampering, and privacy risks.

**"We checked the hostname, so tenant checks aren't needed."** False. Hostnames govern origin policy; authorization governs access to individual resources.

## 27. Code Review Checklist

1. Where does the URL originate: request, DB, CMS, webhook, import, AI?
2. Exact sink: CSS `url()`, `@import`, `@font-face`, HTML `src`, backend fetch?
3. Can the API switch to **asset IDs/presets** instead of raw URLs?
4. Is the URL parsed via a standard library rather than raw substring/prefix checks?
5. Is the **canonical hostname** compared against an exact allowlist?
6. If subdomains are allowed, are DNS boundaries and full-zone governance verified?
7. Do scheme, port, userinfo, trailing dots, IP literals, and relative URLs have explicit policies?
8. Are IDNA/Unicode and frontend/backend URL parsers aligned?
9. Is the URL decoded, normalized, or concatenated again after validation?
10. Are policies separated across images, fonts, stylesheets, and scripts?
11. Are raw URLs ever concatenated into **CSS source** or `style` strings?
12. Are `CSS.escape`/`encodeURIComponent` misused as URL validators?
13. Does the CDN host also serve untrusted user uploads/files?
14. Are resource/tenant/role permissions checked on the asset?
15. Are CSP `img-src`, `style-src`, and `font-src` appropriate?
16. If the backend fetches URLs, are redirects, DNS/IP, egress, timeouts, and size controlled?
17. Could the HTTP client forward sensitive credentials or headers externally?
18. Could URL queries/logs/referrers leak tokens or user information?
19. Are negative hosts, userinfo, IDN, trailing dots, ports, and redirects tested?
20. Do browser integration tests confirm network requests hit only allowed origins?
21. When outputs pass onward to HTML, JavaScript, templates, shells, SQL, or AI, are downstream sinks evaluated?

## 28. Applied Exercises

### Exercise 1 — Fix the URL Check

Code:

~~~javascript
if (rawUrl.includes("static.example.org")) {
  image.src = rawUrl;
}
~~~

**Task:** replace with `new URL(rawUrl)`, enforce `https:`, exact hostname, port, and userinfo; propose negative tests.

### Exercise 2 — Subdomain Boundaries

An app allows only `assets.example.org` and its subdomains.

**Task:** write `host === root || host.endsWith("." + root)`; explain why this remains insufficient if customers can create arbitrary subdomains or CNAMEs.

### Exercise 3 — Valid URL, Unsafe CSS

Frontend:

~~~javascript
element.style.cssText =
  "background-image: url(" + validatedUrl + ")";
~~~

**Task:** identify the two boundaries (CSS syntax and URL hostname). Redesign using presets/asset IDs or a grammar-safe CSS URL serializer.

### Exercise 4 — Backend Image Importer

An image importer allows one CDN hostname yet auto-follows redirects. The initial host redirects to an internal address.

**Task:** explain why the initial hostname check does not stop SSRF; specify controls for redirects, DNS/IP, connection pinning, egress, timeouts, and size limits.

### Exercise 5 — Fonts Are Not CSS Imports

A website permits images from `images.example.org` yet forbids user stylesheets.

**Task:** design separate allowlists and matching CSP; explain why permitting images does not permit `@import`.

### Exercise 6 — Multi-Tenant Permissions

Tenant A submits URL `https://static.example.org/uploads/tenant-b/secret.webp`.

**Task:** explain how a valid hostname can still violate access control. Design an API accepting `banner_asset_id`, checking owner/tenant, and issuing an access-controlled route.

## 29. Summary

**Hostname allowlisting** restricts URLs used by browsers or backends to an **organization-approved set of canonical hostnames**. Never rely on raw substrings; use a **URL parser**, compare exact hostnames, and enforce scheme, port, userinfo, Unicode/IDNA, relative URL, and trailing-dot policies.

Yet **a valid hostname alone is insufficient**. In CSS, keep untrusted input out of `url(...)` syntax and raw stylesheets; images, fonts, and stylesheets need separate policies. For backend fetches, defend against **SSRF across redirects, DNS, IP, and egress**. For multi-tenant data, enforce **asset-level authorization** rather than trusting the host. CSP provides browser-level mitigation without replacing API design.

Whenever a product only needs banner or theme selection, **server-controlled asset IDs or presets** are far safer and simpler than free-form URLs: users never decide hosts, CSS grammar, or internal paths. This reflects the core injection-prevention principle: **keep untrusted data strictly as data while controlling structure, permissions, and sinks at every boundary**.
