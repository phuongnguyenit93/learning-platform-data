# URLs in CSS Require Scheme and Context Validation

CSS can load resources from URLs through functions and rules such as url(), @import, @font-face, and image-set(). Those URLs can point to background images, fonts, masks, cursors, or another stylesheet. When a URL comes from a user, third-party API, or stored data, placing the raw string directly into CSS can cause the browser to send unexpected requests, load unwanted content, or create an injection point in the stylesheet.

URLs in CSS have two syntax layers to handle: CSS syntax and URL syntax. Wrapping a string in quotes or HTML-escaping it does not verify the scheme, host, or target resource. A syntactically valid URL can still point to a tracking domain, an unsafe resource, or a disallowed endpoint. Conversely, a URL with a validated host can still alter CSS structure if concatenated improperly into CSS.

This lesson falls within the scope of protecting CSS context in input and output controls. The goal is to identify the exact sink, validate URLs against policy, construct CSS through safe mechanisms, and restrict which requests the browser is permitted to make.

## Learning Outcomes

After this lesson, developers can:

- Identify CSS locations capable of loading resources via URLs.
- Distinguish CSS parsing, CSS string escaping, and URL validation.
- Validate scheme, hostname, port, credentials, and path against an allowlist.
- Avoid concatenating untrusted URLs directly into stylesheets or style attributes.
- Use asset identifiers and fixed URLs when the product does not need arbitrary URLs.
- Understand risks of @import, @font-face, image-set, CSS custom properties, and relative URLs.
- Apply CSP and browser policies as defense-in-depth layers.
- Distinguish browser-initiated requests from SSRF when the server fetches CSS or resources.
- Test CSS injection, out-of-allowlist URLs, and resource-loading behaviors.

## 1. Where URLs appear in CSS

CSS has many positions that accept URLs. Not only background-image can load resources.

| CSS position | Purpose | Risks to consider |
|---|---|---|
| background-image | Background image or multiple image layers | Requests to external hosts, viewer tracking, unwanted content |
| list-style-image | Image for list markers | Loading external resources |
| border-image | Image used as border | Loading resources and image processing |
| mask-image / -webkit-mask-image | Display mask | Loading resources and altering displayed content |
| cursor | Custom cursor image | Loading external files, unsuitable formats |
| content | Image or resource content in pseudo-elements | Loading resources from URLs |
| @font-face src | Web fonts | Tracking, loading external fonts, and risks from untrusted sources |
| @import | Loading another stylesheet | Loading external CSS, expanding applied CSS scope |
| image-set() | Selecting images by resolution or supported type | Can contain multiple URLs in a single declaration |

Examples of CSS capable of loading resources:

~~~css
.card {
  background-image: url("/assets/card-background.webp");
}

@font-face {
  font-family: "BrandFont";
  src: url("/assets/brand-font.woff2") format("woff2");
}

@import url("/themes/customer-theme.css");
~~~

If URLs are constants managed by the application, input risk is lower. If a URL comes from a profile, rich text content, API, or user-editable configuration, it must be treated as untrusted data and validated against policy before entering CSS.

### 1.1 URLs in CSS differ from URLs in HTML

A URL in an HTML href or src attribute sits in HTML attribute context. A URL in CSS sits in a CSS token or CSS string context, which the browser then interprets as a URL.

Therefore:

- HTML attribute escaping is not CSS escaping.
- CSS string escaping is not URL validation.
- URL encoding does not by itself guarantee an allowed scheme or host.
- A string escaped for HTML text cannot be assumed safe when moved to CSS.
- A valid URL does not automatically become a valid CSS value if concatenated into wrong syntax.

Always identify the final sink. If data flows from an API through a component and lands in background-image, protections must match CSS and URL rules at that point.

## 2. Distinguish three processing layers

Safe handling separates three questions:

| Layer | Question | Mechanism |
|---|---|---|
| URL validation | Is the target resource permitted to be loaded? | URL parser, scheme/host/port/path allowlist |
| CSS serialization | How is the URL value represented in CSS syntax? | CSSOM or appropriate CSS serializer |
| Output policy | Where is the browser allowed to load resources from? | CSP and resource-loading policies |

### 2.1 URL validation

Parse URLs with a standard library; do not use simple regexes looking for strings starting with https. Check the following components:

- Scheme: allow only schemes serving the exact use case.
- Hostname: allow only configured domains or origins.
- Port: accept only required ports; do not allow arbitrary ports.
- Username/password: reject URLs with userinfo if the application has no explicit use case.
- Path: restrict to allowed resource areas if required by contract.
- Fragment/query: disallow unnecessary parameters or sensitive data.
- Redirects: if the server fetches the URL, recheck every redirect; for browser navigation/resources, control destinations per product policy.
- Encoding: reject ambiguous or malformed representations; do not decode repeatedly.

The scheme should normally be checked in the canonical form returned by the URL parser. Do not compare raw string prefixes alone because schemes are case-insensitive and URLs may contain whitespace, control characters, or unusual encodings.

### 2.2 CSS serialization

Once a URL is accepted, it still must be inserted into CSS properly. CSS has specific syntax for strings, escape sequences, tokens, and the url() function.

Do not concatenate raw data into stylesheets. Prefer:

- Using CSSOM or property bindings to update properties with fixed names.
- Using URLs parsed and serialized by a standard library.
- If generating stylesheet strings is required, using a tested CSS serializer for CSS string/token contexts.
- Preventing data from controlling property names, selectors, at-rules, or syntactic parentheses.

CSS.escape() escapes a CSS identifier, such as part of a selector name. It is not a function for escaping URLs, CSS strings, or full values inside url().

### 2.3 CSP and resource-loading policies

CSP restricts the sources from which the browser is permitted to load resources. For example, img-src controls image sources, font-src controls fonts, and style-src controls stylesheets and style blocks per policy. If a specific directive is omitted, default-src can serve as a fallback under CSP rules.

CSP helps limit the consequences if a URL or stylesheet slips past application checks, but it does not replace URL validation or CSS serialization. A host permitted by CSP may still be disallowed for a specific product feature.

## 3. Validate scheme before using a URL in CSS

The scheme determines how the browser or runtime handles a URL. Do not allow arbitrary schemes merely because the browser can parse them.

| Scheme | Common policy | Reason |
|---|---|---|
| https: | Usually preferred if external resources are needed | Encrypted connection with server authentication |
| http: | Usually rejected in HTTPS applications | Can create mixed content and be blocked by browsers |
| data: | Rejected by default or tightly restricted | Can embed large payloads, hard-to-control content types, or SVG |
| blob: | Allowed only if generated and managed by the application itself | URL tied to runtime-created object with its own lifecycle |
| file: | Rejected in typical web applications | Not a valid web resource source; can create environment differences |
| javascript: | Rejected | Not a valid CSS resource source for this use case; do not rely on browser blocking behavior |
| ftp: and other schemes | Rejected unless explicitly required | Unnecessary in most web applications |

One should not assert that javascript: inside url() executes JavaScript in all browsers. Behavior depends on the loading context and browser; modern browsers generally do not treat it as script navigation in CSS resources. Application policy should still reject this scheme and any non-allowlisted schemes rather than relying on individual browser behaviors.

### 3.1 Do not use simple prefix checks

A check like startsWith("https://") can miss:

- Hostnames outside the allowlist.
- URLs with userinfo misleading readers about the true host.
- Unusual ports.
- Redirects to another host if the server fetches resources.
- URLs with ambiguous encodings or delimiters.
- Internationalized hostnames or unexpected IP forms.

Parse into a URL object and compare each component. If the product only needs images from a fixed CDN, it is better to check the exact origin rather than allowing any HTTPS URL.

### 3.2 Relative URLs and base URLs

Relative URLs lack a scheme. The browser resolves them against the base URL of the document or containing stylesheet. For external CSS files, relative URLs are usually resolved relative to the stylesheet's location; for inline CSS, the document's base URL applies.

This can cause the same string to point to different resources when CSS is moved to a CDN, changes paths, or is embedded on another page.

If relative URLs are allowed:

- Define the base URL explicitly.
- Allow only paths within a managed asset area.
- Normalize and validate the path after resolution.
- Disallow scheme-relative URLs starting with double slashes if external hosts are not permitted.
- Test when stylesheets are served from different domains or directories.

## 4. CSS injection and impact of external URLs

CSS injection occurs when untrusted data can alter the syntax or semantics of a stylesheet. If users can control part of CSS, they can add resource-loading URLs, alter UI, obscure components, or trigger unintended requests.

Impacts can include:

- The browser sending requests to externally controlled servers.
- Disclosing public IP addresses, access timestamps, and some request metadata.
- Creating viewer-tracking signals via unique URLs.
- Loading external stylesheets that can alter UI or trigger additional requests.
- Leaking data via other CSS behaviors if the application also has weaknesses in selectors or the DOM.
- Increasing bandwidth, request count, and page load time.
- Displaying inappropriate content or degrading UI readability.

One should not assume CSS resource requests can read all cookies or cross-origin responses. Data access depends on browser, origin, credential policy, SameSite, CORS, and resource type. Still, merely generating an external request can disclose information about the visitor or page state.

### 4.1 @import expands stylesheet scope

@import can load another stylesheet, which in turn can contain more rules and URLs. If an @import URL is controlled by the user, the application may inadvertently allow loading CSS from arbitrary domains.

For user content, @import should generally be stripped. If a theming feature needs to load external stylesheets, use managed theme IDs mapped to fixed URLs in server configuration.

### 4.2 @font-face and image-set

@font-face can load fonts from external sources. image-set() can contain multiple candidate URLs for the browser to pick based on resolution or format. Do not check only the first URL; every candidate must comply with the same policy.

For external fonts, check host, format, size, and usage rights. For images, consider a server-managed proxy or image-processing pipeline if content inspection is needed. Do not let CSS content define an unbounded list of resource sources.

## 5. Do not concatenate untrusted URLs directly into CSS

The following pattern is dangerous if backgroundUrl can be influenced by users:

~~~ts
element.setAttribute(
  "style",
  "background-image: url('" + backgroundUrl + "')"
);
~~~

Data can contain quotes, parentheses, escape characters, or other CSS syntax. Putting the URL in quotes does not make the string safe.

A better approach is using allowlisted asset IDs mapped to application-controlled URLs:

~~~ts
const approvedBackgrounds = {
  dashboard: "/assets/dashboard-background.webp",
  profile: "/assets/profile-background.webp",
  report: "/assets/report-background.webp"
} as const;

type BackgroundId = keyof typeof approvedBackgrounds;

function setBackground(
  element: HTMLElement,
  rawId: unknown
): void {
  if (
    typeof rawId !== "string" ||
    !Object.hasOwn(approvedBackgrounds, rawId)
  ) {
    throw new Error("Unsupported background");
  }

  const id = rawId as BackgroundId;
  const assetUrl = approvedBackgrounds[id];

  // The URL is a constant managed by the application.
  element.style.backgroundImage = 'url("' + assetUrl + '")';
}
~~~

In this example, the user only picks an asset ID from the allowlist. The actual URL does not come from the payload and cannot control CSS syntax.

If the product genuinely requires user-supplied URLs, parse and validate the URL against an allowlist first. Then use CSSOM or an appropriate serializer to place the validated URL into the CSS string context. Do not write a generic escape function and use it for every URL or CSS property.

### 5.1 Prefer HTML elements when appropriate

If the goal is displaying content images, using img with the src attribute and validating the URL per policy is usually clearer than using CSS background-image. The img element also supports alt, loading, dimensions, and better accessibility.

CSS backgrounds fit UI decoration. Do not use them as the primary mechanism for displaying image data when a semantic content element fits better.

## 6. CSS custom properties and dynamic values

CSS custom properties can contain token streams substituted when the browser computes properties. If an untrusted variable is placed into a custom property and then used inside url(), data can still become a URL.

Architectural example to avoid:

~~~css
.user-card {
  background-image: var(--user-background);
}
~~~

If the application lets users control the entire value of --user-background, they can supply unexpected CSS syntax.

Do not treat custom properties as safe data storage. Instead:

- Restrict property names and property values via allowlists.
- Allow only simple data types such as palette colors, numbers in a valid range, or asset IDs.
- Do not let users submit full CSS declarations.
- Do not put unvalidated URL strings into custom properties.
- Generate UI tokens on the server from validated selections.

For example, instead of accepting backgroundCss, accept backgroundId and map it to a fixed CSS value.

## 7. CSS string escaping does not replace URL validation

A URL may need to be serialized into a CSS string. Quotes, backslashes, newlines, and control characters have special meaning in CSS strings.

Common mistakes:

- Using HTML entities in CSS strings assuming the browser treats them like HTML.
- Using JSON.stringify as a CSS serializer.
- Using CSS.escape() for URLs.
- Simply percent-encoding the entire URL, altering schemes or delimiters.
- Stripping quotes or parentheses manually with regex.
- Escaping a string before parsing the URL and then checking a different representation.

CSS.escape() is designed for identifiers, not URLs or CSS strings. JSON serialization ensures JSON structure, not CSS syntax. URL percent-encoding applies only to URL components under their respective rules and does not replace scheme and host checks.

The safest approach is to avoid generating CSS source strings from untrusted data. Use CSSOM, property bindings, and asset mappings. If dynamic CSS must be serialized, use a library that understands CSS grammar properly and test on target browsers.

## 8. External URLs and privacy

When the browser fetches CSS resources from external hosts, the destination server may receive a request. Depending on browser and policy, the request can expose IP addresses, timestamps, user agents, or restricted referrers. Per-user unique URLs can become tracking tokens.

Mitigations:

- Allow only necessary hosts.
- Do not put tokens, emails, or personal data inside resource URLs.
- Use public resource URLs; do not embed credentials in query strings.
- Configure an appropriate Referrer-Policy to limit outgoing referrers.
- Use HTTPS and control mixed content.
- Consider an organization-managed proxy or CDN when source control is needed.
- Monitor resource-loading domains and detect unexpected hosts.
- Do not let users pick tracking URLs viewed by everyone if the feature is unnecessary.

Not all image requests send cookies or allow reading responses. Evaluate per resource type and browser, while still applying data and source minimization.

## 9. CSP for CSS and CSS-loaded resources

CSP provides dedicated directives to restrict resource sources:

| Directive | Related role |
|---|---|
| style-src | Stylesheet sources and certain style application methods |
| img-src | Image sources, including many CSS-loaded resources like background images |
| font-src | Font sources loaded by @font-face |
| default-src | Fallback source when a specific directive is not declared |

A starter policy can restrict stylesheets and resources to the same origin or selected CDN:

~~~http
Content-Security-Policy: default-src 'self'; style-src 'self'; img-src 'self' https://static.example.test; font-src 'self' https://static.example.test
~~~

This is an illustrative example. Real applications must add required sources for scripts, APIs, media, and other services; avoid adding wildcards or unsafe-inline just to make the page work.

Notes:

- img-src restricts image sources but does not replace feature-level URL validation.
- style-src controls stylesheets and styles per CSP policy; it does not validate URL content inside a CSS value.
- default-src is only a fallback; declaring specific directives governs sources for those resource types.
- CSP can block a request, but does not fix bad input data or eliminate CSS injection.
- Test in report-only mode before enforcing if the application has many resource origins.
- Monitor violation reports without placing sensitive data into the report endpoint.

## 10. Distinguish browser resource loading from SSRF

When CSS is rendered in a browser, URLs typically cause the user's browser to send requests. This is client-side resource loading, not automatically SSRF.

SSRF can occur if the server or a backend service fetches CSS or URLs referenced by CSS, for example:

- Server-side rendering or screenshot services fetching pages and stylesheets.
- Thumbnail generation or document conversion services fetching images/fonts.
- Workers analyzing CSS and then fetching @import or url().
- Proxies or crawlers fetching content from user-supplied URLs.

In those cases, the URL becomes input to an outbound request from the server. Separate SSRF controls must be applied:

- Allow only configured hostnames and schemes.
- Block loopback, private, link-local, and metadata addresses per network policy.
- Validate DNS resolution and all redirects.
- Limit ports, timeouts, redirect counts, and response sizes.
- Do not forward internal credentials to external hosts.
- Run renderers or fetchers with restricted network access and privileges.

Do not assume that a URL validated for a browser is safe for a server fetcher. Each environment has different risks and access rights.

## 11. Relative URLs, redirects, and canonicalization

URLs can have multiple representations. Before comparing, parse and canonicalize with a standard library.

Examples to check:

- Uppercase/lowercase schemes.
- Hostnames with trailing dots or IDNs.
- Default ports and non-default ports.
- Userinfo before the hostname.
- Percent-encoding in paths.
- Backslashes or control characters.
- Relative URLs and scheme-relative URLs.
- Redirects from an allowed host to a disallowed host.

Do not decode URLs multiple times manually. Do not check one string and then use a differently decoded or parsed string. The validated value must be the exact value used to make the request or CSS resource.

For CSS files, relative URLs resolve against the stylesheet's base URL. If a stylesheet is moved from one origin to another, the same path can fetch resources from elsewhere. When deploying a CDN, re-test base URLs and asset paths.

## 12. CSS sanitization when allowing users to customize themes

If a product allows users to create themes, it should not accept full arbitrary CSS and only filter url(). CSS has many syntaxes, at-rules, custom properties, and value combinations. Regex is insufficient to identify all dangerous URLs or rules.

Options by flexibility level:

1. **Theme tokens:** users select colors, font IDs, spacing, and asset IDs from supported lists.
2. **UI schema:** accept JSON with defined fields, validate types and value ranges, then generate CSS from constants and validated tokens.
3. **CSS subset:** if custom CSS is needed, use a grammar-aware CSS parser, allowing only allowlisted properties, selectors, functions, and at-rules; strip URLs or restrict sources per policy.
4. **Arbitrary CSS:** consider only with a threat model, origin isolation, CSP, resource-loading controls, and deep testing. Do not treat regex sanitizers as sufficient.

CSS sanitization must understand CSS structure and handle variants of escapes, comments, functions, at-rules, and custom properties. After the sanitizer processes input, do not concatenate untrusted strings onto the result.

## 13. Example of URL validation via allowlist

The following example validates an image URL from a predefined CDN. The function returns a parsed and serialized URL; the caller uses this result solely for the defined image purpose.

~~~ts
function parseApprovedImageUrl(raw: unknown): URL {
  if (typeof raw !== "string" || raw.length > 2048) {
    throw new Error("Invalid image URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    url.hostname !== "images.example.test" ||
    url.port !== "" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new Error("Image URL is not allowed");
  }

  if (!url.pathname.startsWith("/public/")) {
    throw new Error("Image path is not allowed");
  }

  if (url.search !== "") {
    throw new Error("Query parameters are not allowed");
  }

  return url;
}
~~~

This is a simple allowlist. In production, consider path traversal after URL parsing, how the CDN handles paths, redirects, IDN, DNS, size limits, and content formats. If arbitrary URLs are not needed, asset IDs mapped to fixed URLs remain easier to control.

Do not pass a URL object or raw string directly into CSS source by concatenation. Pass to the sink via an appropriate API/serializer or use managed fixed URLs.

## 14. Testing URLs in CSS

Testing must confirm both that invalid data is rejected and what the browser actually loads.

### 14.1 URL groups to test

- HTTPS host in the allowlist.
- HTTPS host outside the allowlist.
- HTTP inside an HTTPS application.
- javascript:, data:, file:, blob:, and unfamiliar schemes.
- URLs with userinfo, unusual ports, or spoofed hostnames.
- Relative URLs, scheme-relative URLs, and paths with dot segments.
- Unicode/IDN hostnames and equivalent hostname forms.
- URLs containing quotes, parentheses, backslashes, newlines, and CSS escapes.
- URLs with redirects or out-of-contract query strings.
- Unusually long URLs or URLs containing control characters.

Do not use a simple regex checklist as proof that all variants were tested. Parse with the same library used in the application and verify browser behavior.

### 14.2 CSS groups to test

- background-image and multiple url() layers.
- @import from external hosts.
- @font-face src.
- image-set with multiple candidates.
- CSS custom properties used inside url().
- Dynamic style attributes and runtime-generated stylesheets.
- CSS comments, escape sequences, and string delimiters.
- User-supplied themes or rich CSS.

### 14.3 What to verify

- Non-allowlisted URLs are rejected before rendering.
- No requests to unexpected hosts appear in the browser's network log.
- CSS cannot close strings or add unintended declarations.
- Relative URLs resolve to the expected base URL.
- CSP blocks disallowed sources.
- Server-side renderers do not fetch internal addresses or metadata endpoints.
- No tokens or personal data appear in URLs.
- Logs and error messages do not reflect sensitive raw URLs.

## 15. Common implementation mistakes

- **Checking only that URLs start with https:** misses host, port, userinfo, and redirects.
- **Allowing any parseable URL:** valid syntax does not mean an allowed source.
- **Thinking quotes make url() safe:** CSS escapes and URL semantics still require validation.
- **Using HTML escaping for CSS:** wrong context.
- **Using CSS.escape() for URLs:** this function is for CSS identifiers.
- **Using regex to filter CSS:** easily misses escape sequences, comments, functions, and at-rules.
- **Allowing arbitrary @import:** can load external stylesheets and expand resource-loading scope.
- **Checking only the first URL in image-set:** other candidates can still load unwanted sources.
- **Putting untrusted data into custom properties:** values may be substituted into a URL context later.
- **Assuming CSP replaces validation:** CSP only restricts loading origins; it does not fix bad data.
- **Confusing browser requests with SSRF:** server-side renderers or fetchers introduce separate SSRF risks.
- **Validating one representation while using another:** decoding, redirects, or base URLs can change the destination.

## 16. Pre-release checklist

- [ ] Listed all CSS properties and at-rules capable of loading URLs.
- [ ] URL data is parsed with a standard library, not checked with prefix regexes.
- [ ] Schemes are restricted to an allowlist; HTTPS is preferred for external resources.
- [ ] Hostname, port, userinfo, path, query, and fragment are checked per use case.
- [ ] Relative URLs have a defined and tested base URL.
- [ ] Raw URLs are never concatenated into CSS strings or stylesheets.
- [ ] Asset IDs and application-managed fixed URLs are preferred.
- [ ] CSS custom properties do not accept arbitrary CSS or URLs.
- [ ] @import, @font-face, and image-set are fully controlled.
- [ ] User-authored CSS is parsed and restricted via allowlist; simple regex sanitizers are not used.
- [ ] CSSOM or an appropriate serializer is used for dynamic values.
- [ ] CSP restricts style-src, img-src, and font-src to required sources.
- [ ] No tokens or personal data are placed in resource URLs.
- [ ] Referrer policy and mixed content are reviewed.
- [ ] Server-side renderers/fetchers have independent SSRF controls.
- [ ] Tests cover unusual URL schemes, external hosts, CSS escapes, redirects, @import, and image-set.
- [ ] Browser network logs confirm no unexpected requests occur.

## Conclusion

URLs in CSS must be handled under both CSS syntax and URL rules simultaneously. Parse URLs, check schemes and hosts against an allowlist, control ports/paths, and use CSSOM or an appropriate serializer instead of string concatenation. For decorative UI, asset IDs mapped to fixed URLs are generally the safest and most maintainable choice. Control @import, @font-face, image-set, and custom properties; use CSP to restrict loading origins and test actual browser requests. If the server fetches CSS or resources, apply additional SSRF controls. Verifying the right scheme and context at the final sink helps prevent CSS injection, unintended resource loading, and metadata leakage.
