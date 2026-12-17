# Blocking Scripts, Event Handlers, and Dangerous URLs

HTML content uploaded by users or composed in a rich text editor must be treated as untrusted data. A document may contain script elements, event-handling attributes, URLs that trigger unwanted behavior, or markup belonging to special namespaces. If an application inserts such content directly into the DOM, the browser can create nodes and links beyond the product's intent, leading to cross-site scripting (XSS), malicious navigation, external resource loading, or data leakage.

The reliable defense is to use a parser-based HTML sanitizer, apply an element and attribute allowlist tailored to product requirements, validate URLs with a URL parser, and render the processed output only in a designated HTML sink. Stripping only script tags or searching for `javascript:` with regex is not sufficient. You must control event handlers, URLs across all allowed attributes, malformed HTML, character references, namespaces, embedded content, and how uploaded HTML files are served.

This lesson focuses on three categories to block: scripts and active content, event handlers in attributes, and dangerous URLs. It also explains how to design a sanitizer policy, handle HTML uploads and rich text, test the DOM after browser parsing, and operate policies as libraries evolve.

## 1. Trust Boundaries for HTML Uploads and Rich Content

HTML is a format capable of expressing interactive content and structure. A file with a `.html` extension is not like an image or plain text file: when a browser opens it, markup can create scripts, forms, links, iframes, network resource requests, and interactive components.

An HTML source does not automatically become trusted simply because it comes from:

- An authenticated user.
- An internal employee or administrator.
- A CMS, webhook, or partner service.
- A file stored in a database or object storage.
- A file that passed antivirus or MIME checks.
- Content sanitized under an earlier version.

Classify sources and how they are displayed:

| Content Type | Examples | Handling |
|---|---|---|
| Static HTML authored by the application | Templates and components in source code | Review as code; do not concatenate untrusted data into markup |
| User-entered rich text | Articles, descriptions, comments | Sanitize with an allowlist before rendering HTML |
| Uploaded HTML file | HTML documents or exports from external tools | Treat as active content; sanitize for preview or serve from a separate origin / as an attachment |
| Third-party HTML | CMS, imports, webhooks | Treat as untrusted; verify source and sanitize under the same policy |
| Plain text | Names, titles, notes | Render via a text sink; no HTML parser needed |

A file scanned clean by antivirus can still contain valid HTML that is unsafe to render. Antivirus and MIME sniffing do not replace HTML sanitization. Likewise, authenticating the uploader does not prove their content complies with display policy.

## 2. Three Content Categories to Block

| Category | Example Constructs | Risk |
|---|---|---|
| Scripts and active content | `script`, `iframe`, `object`, `embed` elements; unsupported SVG/MathML content | Unintended execution or content loading |
| Event handlers | Attributes starting with `on`, e.g. `onclick`, `onerror`, `onload` | The browser may invoke the handler when an event fires |
| Dangerous URLs | URLs with disallowed schemes or values obfuscated via encoding/whitespace | Navigation, script execution, content loading, or unintended data transmission |

Blocking these three categories must be based on parsed structure. Do not search the entire string for words like `script`, `onerror`, or `javascript:` and conclude it is safe. Those words can appear in legitimate text; conversely, markup can use mixed case, entities, whitespace, or syntactic forms that regexes miss.

A practical policy also needs to define which elements are allowed to appear. If the product only needs paragraphs, lists, emphasis, and links, there is no reason to allow all other HTML elements.

## 3. Use a Parser-Based and Allowlist-Based Sanitizer

HTML has a complex grammar. Browsers repair invalid markup, decode character references, normalize tag/attribute names, and handle namespaces. Therefore, do not write custom sanitizers with regex or string replace.

An appropriate HTML sanitizer should:

1. Parse the input using a proper HTML parser.
2. Traverse the node tree and apply the element allowlist.
3. Check attributes per element type.
4. Check URLs using a URL parser and scheme allowlist.
5. Handle namespaces, special nodes, and nested content.
6. Remove or unwrap disallowed nodes according to policy.
7. Serialize the filtered tree back into HTML.
8. Have a regression test suite against actual browser DOMs.

### Minimal Policy Example

If the product only needs basic rich text, a policy might start with:

| Category | Allow | Strip by Default |
|---|---|---|
| Text and paragraphs | `p`, `br` | `script`, `style`, `template` if unnecessary |
| Emphasis | `strong`, `em`, `b`, `i` | Unnecessary tags |
| Lists | `ul`, `ol`, `li` | Embedded elements |
| Headings | `h2`, `h3`, `h4` if required by the product | Unapproved headings |
| Links | `a` with validated `href` and `title` | Event handlers, uncontrolled `target` |
| Images | `img` with validated `src`, `alt`, and valid dimensions if needed | Unknown sources, active attributes |
| Namespaces | HTML namespace | SVG/MathML/custom namespaces unless required |

Do not copy this policy mechanically. If the product does not need images, remove `img`. If it does not need external links, allow only internal URLs. Every added element and attribute increases the testing surface.

### Sanitizer Usage Pseudocode

~~~javascript
const cleanHtml = sanitizer.sanitize(untrustedHtml, {
  allowedTags: [
    "p", "br", "strong", "em",
    "ul", "ol", "li", "a"
  ],
  allowedAttributes: {
    a: ["href", "title"]
  },
  allowedSchemes: ["https", "http", "mailto"]
});
~~~

Option names are illustrative only; use the actual API of the chosen library. Configurations must be reviewed and tested against the exact library version. Do not add tags, attributes, or schemes merely to preserve all original content.

## 4. Blocking Script Elements and Active Elements

If rich text has no requirement to run code or embed documents, the sanitizer should remove active elements from user content. The list to consider depends on policy and typically includes:

- **script:** script content is not allowed in rich text.
- **iframe:** can embed another document or origin.
- **object** and **embed:** can load active content or plugin-like content.
- **style** and **link:** can load stylesheets or alter appearance outside policy.
- **form**, **input**, **button**: can create interactive UI or submit data.
- **base:** can alter how relative URLs resolve in the document.
- **meta:** can contain refresh behaviors or inappropriate metadata.
- **template:** can contain hidden markup that client code later clones and inserts.
- **SVG/MathML:** have separate namespaces and attributes; support only with dedicated policies and tests.

Do not blindly delete an element while discarding child content in every case, nor blindly unwrap it in every case. Policy must explicitly specify whether to remove the entire subtree or unwrap to keep text. For example, when stripping an unapproved formatting element, keeping child text may be reasonable; for embedded or active content, removing the entire subtree is usually more appropriate. This decision depends on the product and must be tested.

Do not rely merely on the absence of a `script` element in the output string. Parse the output in a browser and inspect the final DOM, including elements, namespaces, and nodes produced by nested markup.

## 5. Blocking Event Handlers on Every Element

HTML event handlers are attributes whose names start with `on`, not just a few familiar names like `onclick` or `onerror`. Examples include `onload`, `onfocus`, `onmouseover`, and handlers bound to other events. The list of events varies by element type and platform, so a blocklist of specific handler names easily misses cases.

The proper rule for rich text is **disallow all event-handler attributes**:

- Remove every attribute whose name starts with `on`, case-insensitively.
- Apply this across all allowed elements, not only `a` or `img`.
- Check attribute names after parser normalization.
- Disallow event handlers in SVG or other namespaces if those namespaces are supported.
- Do not retain an attribute simply because the handler value is an empty string or looks harmless.
- Do not let the application attach handlers after the sanitization step.

Example markup whose event attributes must be stripped:

~~~html
<p onclick="marker">Content</p>
<img src="/media/photo.png" onerror="marker" alt="Image">
~~~

In tests, `marker` is merely an inert identifier value. Executable code is unnecessary to prove the attribute must be removed. After sanitization and browser parsing, assertions should confirm no attribute has a name starting with `on`.

~~~javascript
for (const element of root.querySelectorAll("*")) {
  for (const attribute of element.attributes) {
    assert(!/^on/i.test(attribute.name));
  }
}
~~~

This is an additional assertion. It does not replace an attribute allowlist, because an attribute that does not start with `on` can still pose risks in a specific context.

## 6. Do Not Confuse Event Attributes with Data Attribute Names

Not every attribute containing the letters `on` is an event handler. For example, application-defined data attributes may start with `data-`. Check attribute naming rules accurately and allowlist per tag, avoiding broad regexes that misclassify valid data or narrow regexes that catch only a few handlers.

For rich text, the easiest approach to review is usually a per-element allowlist. For example, `a` may be permitted `href` and `title`; `img` may be permitted `src`, `alt`, `width`, and `height` after validation; `p` may need no attributes at all. Every attribute outside the list is removed.

Do not allow `style`, `srcdoc`, `formaction`, `xlink:href`, `srcset`, `action`, or `background` by default. If a feature genuinely needs one of these, define a separate grammar and policy, and add tests for the corresponding values and context.

## 7. Dangerous URLs and Scheme Allowlists

A URL is not just a string starting with `https`. Browsers parse URLs according to specific rules, handling whitespace, character references, percent-encoding, Unicode, and base URLs. A value that looks normal before parsing can have a different scheme or destination after normalization.

A URL policy for rich content should start with deny-by-default:

- Allow only schemes the product needs, typically `https` and `http` for links; `mailto` if email links are required.
- Allow relative URLs only if the application has a controlled base URL.
- Strip disallowed schemes such as `javascript`, `vbscript`, and `data` by default.
- Disallow `file` or custom schemes unless there is an explicit requirement and dedicated handling.
- Disallow ambiguous or unparseable URLs.
- If only internal hosts are permitted, check the host after parsing and resolution.
- Do not rely on prefix regexes or substring checks.

`data:` should not be broadly allowed. It can represent many content types and MIME types; if the product requires inline images, a separate policy is needed to restrict MIME types, sizes, and data construction, paired with thorough browser behavior testing. For typical rich content, storing images via an upload pipeline and using application-issued media URLs is easier to control.

`blob:` should also not be allowed by default in long-lived stored content. Blob URLs have a session-bound lifecycle and origin context; a URL created in the current session may stop working or behave inappropriately when the content is reopened elsewhere.

## 8. Normalize URLs Before Deciding

URL checks must reflect how the browser will interpret the value. General workflow:

1. Let the HTML parser decode character references in attributes.
2. Read the parsed attribute value from the node.
3. Apply rules to strip or reject control characters and unusual whitespace per policy.
4. Parse with a URL parser using a trusted base URL if relative URLs are allowed.
5. Check the normalized protocol/scheme.
6. Check host, port, username/password, and path if required by policy.
7. Record or emit the normalized value per the sanitizer library's rules.

Do not percent-decode multiple times manually. Do not strip whitespace manually and check with a regex while the browser might parse the value differently. Use the same parser model in the validation layer and verify the final DOM again.

Example URL check in JavaScript:

~~~javascript
function isAllowedHref(rawValue, baseUrl) {
  try {
    const parsed = new URL(rawValue, baseUrl);
    return ["https:", "http:", "mailto:"].includes(parsed.protocol);
  } catch {
    return false;
  }
}
~~~

This is a starting example. A real policy may need to distinguish relative URLs from absolute URLs, restrict hosts, reject username/password components, handle `mailto` separately, and control redirects. If the product only permits internal links, a broad protocol allowlist like the one above is not enough.

### Relative URLs and the `base` Element

Relative URLs are resolved against the document's base URL. If rich HTML can inject a `base` element or the application changes the base URL, a link that looks internal can point elsewhere.

Therefore:

- Do not allow the `base` element in rich HTML.
- Use an application-controlled base URL when validating relative URLs.
- Verify the URL after browser resolution.
- Do not derive the base URL from uploaded content.
- If only same-origin URLs are allowed, compare origins after parsing.

### Redirects and External Links

An `https` URL can still lead to an external website or a redirect endpoint. If the product intends only internal links, check the origin/host and account for redirect endpoints. If external links are allowed, consider indicating external link status, avoiding automatic content fetching, and applying `rel="noopener noreferrer"` when opening in a new tab with `target="_blank"`.

## 9. Check URLs Across All Allowed Attributes

URLs can appear in many attributes, not only `href`. If the policy allows an element that takes a URL, list the exact attribute to check.

| Element/Attribute | Role | Recommended Default Policy |
|---|---|---|
| `a[href]` | Navigation when a user clicks a link | Scheme/host allowlist and URL parser |
| `img[src]` | Load image | Application-issued media URL or permitted host |
| `source[src]` | Media source | Allow only when product needs audio/video |
| `video[poster]` | Load poster image | Control URL and media type |
| `form[action]` | Form submission target | Strip `form` in rich text |
| `button[formaction]` | Per-button form submission target | Strip `button`/`form` |
| `iframe[src]` | Load embedded document | Strip unless a dedicated sandbox design exists |
| `object[data]` | Load embedded content | Strip |
| SVG `href`/`xlink:href` | Link or resource inside SVG | Strip SVG unless a specialized policy exists |

Do not allow an element merely because it does not contain a script. An `img` can load resources from external hosts; a `form` can submit data to unintended destinations; an `iframe` can embed another origin. If rich text does not need these features, removing the elements is the safest and simplest choice.

`srcset` has its own grammar containing multiple candidate URLs and descriptors. Without an appropriate parser and thorough tests, strip this attribute. Do not treat it as a simple URL and apply `href` validation to it.

## 10. SVG, MathML, and Namespaces

SVG and MathML have namespace, element, and attribute rules distinct from standard HTML. A sanitizer configured only for basic HTML may fail to meet security requirements when these namespaces are enabled.

If the product does not need SVG or MathML in rich content:

- Remove elements belonging to those namespaces.
- Remove attributes with special namespaces.
- Do not retain `xlink:href` or out-of-policy references.
- Do not convert a foreign-namespace node into trusted HTML without re-checking.
- Verify the final DOM using `namespaceURI`, not only `localName`.

If SVG is needed, use a sanitizer with explicit SVG support and a specialized policy. Tightly constrain elements/attributes, control URLs and resource references, and run browser tests. Do not expand the HTML allowlist to include all of SVG.

## 11. Sanitization Does Not Replace Output Encoding in Other Sinks

Sanitized HTML must only be used as HTML at its designated sink. Do not take that string and place it into a JavaScript string, CSS, URL, or SQL. Conversely, HTML-encoded text is not sanitized rich HTML.

Representations must be distinguished:

| Representation | Purpose | Output Method |
|---|---|---|
| Plain text | Text content without markup | `textContent` or template auto-escaping |
| Raw uploaded HTML | Untrusted source | Do not render directly |
| Sanitized HTML | Policy-checked rich text | Designated HTML sink |
| URL | Resource or navigation address | Parse, check scheme/host, then assign via appropriate API |
| JSON | Structured data | JSON serializer; client must still safely render each field |

Do not disable template-wide auto-escaping just to display rich text. Use a separate field for sanitized HTML and keep other fields as plain text. Do not append untrusted data to sanitized HTML after the sanitizer runs.

## 12. Serving Uploaded HTML Files Safely

If a user uploads a complete HTML file, the safest option is usually not to serve that file as a same-origin page with access to the application's session.

Options by requirement:

- **Download:** serve as an attachment with an appropriate `Content-Disposition`, avoiding inline rendering if unnecessary.
- **Plain text preview:** read the content and display it through a text sink.
- **Rich content preview:** sanitize via policy and render the filtered output inside a controlled container.
- **Original HTML document preview:** if strictly required, use a separate origin that does not share cookies/sessions with the primary application, along with sandboxing and strict response policies.

Useful headers when serving files:

~~~http
Content-Disposition: attachment; filename="uploaded-document.html"
X-Content-Type-Options: nosniff
Content-Type: application/octet-stream
~~~

Exact headers depend on serving mechanics and product requirements. `nosniff` mitigates certain cases of browser MIME sniffing; it does not make active HTML safe if the server still serves it inline as HTML.

If using an `iframe` for previews:

- Use the `sandbox` attribute with minimal privileges.
- Do not grant `allow-scripts` or `allow-same-origin` without an evaluated requirement.
- Do not host untrusted files on the same origin as the session-bearing application.
- Do not send cookies or tokens to the preview origin.
- Control CSP and response headers on the preview origin.
- Do not let uploaded content pick arbitrary URLs or perform out-of-policy top-level navigation.

Sandboxing is an additional layer of defense. Misconfigured sandboxes—especially combining script execution with same-origin—can weaken isolation. If only a rich text content preview is needed, sanitizing and rendering a constrained representation is usually easier to control.

## 13. Safe DOM APIs for Dynamic Content

After the sanitizer runs, avoid concatenating untrusted strings onto the filtered HTML. If the client needs to create links or nodes dynamically, use DOM APIs and assign text via `textContent`.

Example of creating a link from validated data:

~~~javascript
const link = document.createElement("a");
link.textContent = label;

const parsed = new URL(rawUrl, trustedBaseUrl);
if (["https:", "http:"].includes(parsed.protocol)) {
  link.href = parsed.href;
  link.rel = "noopener noreferrer";
  container.append(link);
}
~~~

This snippet illustrates separating the text label from the URL. Add host/origin checks if required by policy. Do not assign arbitrary URLs to `href` merely because `setAttribute` or a property API is being used.

Avoid:

- String concatenation into `innerHTML`.
- Assigning raw HTML from an API to `v-html` or `dangerouslySetInnerHTML`.
- Assigning user data to event handler properties.
- Using `document.write` with untrusted content.
- Passing unparsed URLs into `src`, `href`, `action`, or `poster`.
- Using `javascript:` or string code as callbacks.

## 14. Testing the Sanitizer and Browser DOM

Test suites must verify the post-parse result, not just search for substrings in HTML output.

Minimum test groups:

| Group | Inert Marker Payload | Assertion |
|---|---|---|
| Script elements | `script` element with inert marker content | No `script` element in the final DOM |
| Embedded content | `iframe`, `object`, `embed` | No out-of-policy elements |
| Event handlers | `onclick`, `onerror`, `onload` with inert marker | No attribute name starting with `on` |
| Case variation | Uppercase or mixed-case tag/attribute names | Policy still applies after parser normalization |
| URL schemes | `javascript`, `vbscript`, `data`, or disallowed schemes | Attribute stripped or URL rejected |
| Character references | Scheme written via entities | Browser DOM does not retain out-of-policy URLs |
| Whitespace/control | Whitespace and control characters in unusual positions | URL parser and policy reject invalid forms |
| Relative URLs | Relative links and `base` URLs | Resolves to the expected origin |
| Duplicate attributes | Multiple `href` or repeated attributes | Deterministic output complying with policy |
| Namespaces | SVG/MathML when unsupported | Out-of-policy namespace nodes do not appear |
| Mutation | Serialize/reparse or hydration | DOM still satisfies invariants |
| File uploads | Served/previewed HTML files | Does not run in an origin holding the application session |

Example DOM verification after sanitization:

~~~javascript
const clean = sanitizer.sanitize(untrustedHtml, policy);
const parsed = new DOMParser().parseFromString(clean, "text/html");

assert.equal(parsed.querySelector("script, iframe, object, embed"), null);

for (const element of parsed.body.querySelectorAll("*")) {
  assert(allowedTags.has(element.localName));
  assert.equal(element.namespaceURI, HTML_NAMESPACE);

  for (const attribute of element.attributes) {
    assert(allowedAttributesFor(element.localName).has(attribute.name));
    assert(!/^on/i.test(attribute.name));
  }
}
~~~

Adapt the pseudocode to the actual policy, including namespaced attributes and URLs across all permitted attributes. If the policy permits `img`, check `src`; if it permits `a`, check `href`. Do not check only event attributes while skipping URLs.

### Verifying URLs After Browser Parsing

~~~javascript
for (const anchor of parsed.body.querySelectorAll("a[href]")) {
  const url = new URL(anchor.getAttribute("href"), trustedBaseUrl);
  assert(allowedProtocols.has(url.protocol));
}
~~~

If only internal links are allowed, the assertion must verify the origin. If `mailto` is allowed, handle it separately because such URLs lack a host like `http`/`https`. Checking URLs in the browser catches discrepancies between the source value and how the actual parser interprets it.

Do not trigger clicks, submissions, or resource loads to confirm policy enforcement. Use an isolated browser context and block network access in tests. For event handlers, an inert marker and attribute inspection are sufficient.

## 15. Regression Testing, Fuzzing, and Sanitizer Updates

An HTML sanitizer is a critical security dependency. It must be updated when patches arrive, though version changes can alter how valid markup is parsed or serialized.

Regression workflow:

1. Maintain a payload corpus with test IDs and expected policy outcomes.
2. Record sanitizer, parser, and browser engine versions.
3. Run unit tests on sanitizer output.
4. Parse output in a browser and check DOM invariants.
5. Check URLs, namespaces, event attributes, and insertion contexts.
6. Diff changes where valid content is unwrapped or removed.
7. Save any new bypass or bug as a regression fixture.
8. Review policy changes before updating baselines.

Fuzzing can generate variations in tag case, attribute order, entities, malformed nesting, namespaces, and URL encoding. Bound input size, execution time, and memory. When a crash or policy violation occurs, minimize the input and keep the seed for reproduction. Do not run unbounded fuzzing on every commit if it hurts CI stability; run a smoke suite frequently and deeper fuzzing on a schedule.

Do not auto-accept new snapshots merely because the sanitizer version changed. Snapshots can hide the sudden appearance of an out-of-policy element, event attribute, or URL.

## 16. Observability and Error Handling

When the sanitizer rejects or strips content, the application should behave predictably:

- Optionally retain text and valid markup if permitted by policy.
- Optionally reject the entire document if the structure fails product requirements.
- Inform the user which formats are unsupported.
- Do not fall back to raw HTML when the sanitizer throws an error.
- Do not store sanitized output as trusted if sanitization did not complete.

Telemetry should record policy type, sanitizer version, types of stripped nodes/attributes, and request ID. Do not log full uploaded HTML, cookies, or personal data unless necessary. Bound log sizes and escape control characters to prevent log injection.

If content requires investigation, store the original in a separate repository with appropriate access controls and retention. The original remains untrusted data and must not be used directly as a preview.

## 17. Implementation Checklist

- [ ] HTML uploads and rich text are treated as untrusted data.
- [ ] The sanitizer uses a maintained HTML parser, not regex as the primary filter.
- [ ] The allowlist policy explicitly specifies elements, attributes, namespaces, and URL schemes.
- [ ] `script`, `iframe`, `object`, `embed`, and active content are stripped unless required by the product.
- [ ] All event-handler attributes starting with `on` are stripped, case-insensitively.
- [ ] Attributes are allowlisted per element; arbitrary attributes are disallowed.
- [ ] Dangerous URLs are rejected after parsing and normalization.
- [ ] Default schemes include only those the product needs; `data`, `vbscript`, `javascript`, and custom schemes are rejected.
- [ ] Relative URLs are resolved against an application-controlled base URL.
- [ ] `base` elements and out-of-policy resource references are stripped.
- [ ] SVG/MathML are supported only with dedicated policies and specialized tests.
- [ ] Sanitized HTML goes only into designated HTML sinks.
- [ ] Plain text uses `textContent` or template auto-escaping.
- [ ] Original HTML files are not served from the same origin holding the application session.
- [ ] Upload previews use a sanitizer or a separate origin with an appropriate sandbox.
- [ ] Browser tests inspect the DOM, attributes, namespaces, and URLs after parsing.
- [ ] Tests do not need to execute payloads; browser contexts are isolated and networking is blocked.
- [ ] Regression suites run when upgrading the sanitizer, parser, or browser.
- [ ] Sanitizer failures never fall back to rendering raw HTML.
- [ ] Logs are minimized, bounded, and free of unnecessary raw upload content.

Blocking scripts, event handlers, and dangerous URLs must be implemented as a unified policy over the parsed HTML tree. Use allowlists for elements and attributes, strip all event handlers, validate URLs using a parser and scheme policy, and verify the final DOM in the browser. For uploaded HTML files, prefer serving as attachments or sanitized previews; if original HTML must be opened, isolate it from session-bearing origins. These layers let rich content retain necessary formatting without granting untrusted data the power to drive behavior inside the application.
