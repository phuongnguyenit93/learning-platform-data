# Output Encoding: Context-Aware Output Encoding

> Chapter: Hardening controls  
> Topic: Output encoding

## Learning Objectives

After this lesson, learners can:

- Explain why untrusted data placed into HTML, attributes, JavaScript, CSS, URLs, JSON, XML, and other output formats can alter how the browser or target system interprets content.
- Distinguish input validation, data normalization, output encoding, and HTML sanitization.
- Choose the appropriate context-specific encoding mechanism at the point where data is emitted.
- Use framework auto-escaping mechanisms, safe DOM APIs, and standard serializers.
- Test output paths to detect XSS, content injection bugs, and browser parsing discrepancies.
- Integrate output encoding into hardening, code review, and security testing workflows.

## 1. What Is Output Encoding?

Output encoding is the process of transforming data into a representation suited to a specific output context so that the data is interpreted strictly as content rather than becoming unintended syntax or commands.

A string such as:

`<img src=x onerror=alert(1)>`

may simply be text entered by a user. If an application concatenates that string directly into HTML, the browser can parse it as an HTML element and execute the event attribute. When the application encodes properly for an HTML context, special characters are represented as entities and the browser displays them as text.

The goal of output encoding is to preserve the meaning of data within the target context where the application outputs it. The same string may require different handling when placed inside HTML body text, an HTML attribute, a JavaScript string, a URL component, or an XML document.

Output encoding is a hardening control at the data egress point. It reduces the ability of untrusted data to alter the structure or behavior of output content. In web applications, this control is especially critical for preventing cross-site scripting (XSS).

### Example of the data vs. syntax boundary

Suppose an application displays a profile name:

```text
Data value:  Lan <script>alert(1)</script>
```

If concatenated directly into HTML:

```html
<div>Lan <script>alert(1)</script></div>
```

the browser interprets the script tag. When emitted as encoded text:

```html
<div>Lan &lt;script&gt;alert(1)&lt;/script&gt;</div>
```

the browser displays the character string rather than creating a script element.

Encoding must happen at the exact point of output. If data is stored in a database, cache, message queue, or log and then rendered in another UI, that UI must still apply controls matching its own context.

## 2. Distinguishing Data Processing Controls

The following measures solve different problems and cannot replace one another.

| Measure | Purpose | When Used |
|---|---|---|
| Input validation | Verify whether data meets business rules and allowed formats | Upon receiving data |
| Canonicalization (normalization) | Convert equivalent representations to a canonical form for consistent checking | Before or during validation by design |
| Output encoding | Keep data in a data-only role within the output context | Immediately before output |
| HTML sanitization | Strip or restrict HTML structure when business needs allow HTML content | Before storing or displaying rich text content per policy |
| Parameterized query | Separate data from SQL statement syntax | When querying a database |
| Escaping for shell or specialized APIs | Prevent data from being interpreted as target system syntax | When invoking that system, using its corresponding safe API |

For example, validating a display name may limit length and reject control characters per business requirements. However, a valid name must still be encoded when displayed in HTML. Conversely, HTML encoding does not make that name a valid business value.

Do not use HTML encoding to address SQL injection. SQL queries must use parameterized queries or prepared statements. Do not use URL encoding to sanitize shell commands. For OS processes, prefer APIs passing an argument list and avoid shell interpolation.

## 3. Core Rule: Context-Aware Encoding

Before outputting data, determine its exact position within the output structure:

- Text inside an HTML element.
- Value of an HTML attribute.
- JavaScript code or data passed into JavaScript.
- CSS values or selector names.
- Path or query components of a URL.
- JSON, XML, or other structured formats.
- Download contents such as CSV or filenames in HTTP headers.

There is no single escape function safe for every context. A string that has been HTML-encoded is not automatically safe when placed inside JavaScript, a URL, or CSS.

The workflow should be:

1. Identify untrusted data sources and transformations already applied.
2. Determine the exact target context at the sink.
3. Use a serializer, template engine, or encoder built for that context.
4. Keep data separated from syntax; avoid string concatenation to build code or structures.
5. Test normal data, special characters, and benign test payloads.
6. Verify the output after the browser or target system parses it.

**Encode exactly once at the output boundary.** Double-encoding can cause users to see strings like `&amp;lt;` instead of the intended character. Encoding too early also stores data tied to a single context, making reuse difficult and causing double-encoding or missing-encoding bugs in other output paths.

## 4. Encoding HTML Text

In an HTML text context, syntactically meaningful characters must be safely represented. Common characters to handle include:

- `&` to `&amp;`
- `<` to `&lt;`
- `>` to `&gt;`
- Double and single quotes encoded appropriately by the encoder used, especially when data may move into attributes.

Example:

```python
from html import escape

display_name = '<b>Admin</b> & "guest"'
safe_text = escape(display_name, quote=True)

html = f"<p>{safe_text}</p>"
```

When using a template engine with auto-escaping, pass data as plain values so the template engine encodes it automatically. Avoid marking user data as safe HTML or using APIs like `safe`, `raw`, or `Markup` without reliable sanitization controls.

Template example:

```html
<p>{{ profile.display_name }}</p>
```

In frameworks with auto-escaping, the expression above is treated as text. Exact syntax and behavior depend on the framework, template configuration, and template type. Verify that auto-escaping is enabled for the specific template and context.

Do not write custom character-replacement functions when the standard library or template engine provides a maintained encoder. Custom functions can miss characters, mishandle Unicode, or be safe only in narrow cases.

## 5. Encoding HTML Attributes

HTML attributes have different parsing rules than text content. When placing data into an attribute:

- Surround the entire attribute value with quotes.
- Use an encoder supporting HTML attribute encoding.
- Do not let data determine attribute names.
- Never place untrusted data into event attributes such as `onclick`, `onerror`, or attributes accepting executable code.
- Separately inspect attributes with special semantics such as `href`, `src`, `style`, `srcdoc`, and `formaction`.

Safe template example when the framework supports auto-escaping:

```html
<input type="text" name="displayName" value="{{ profile.display_name }}">
```

Double quotes enclose the value and the template engine encodes characters appropriately. Do not construct attributes by concatenating untrusted strings into attribute names or structures.

Attribute encoding does not verify that a URL is safe. For example, a `javascript:...` value can remain dangerous when placed in `href` even if characters are encoded under attribute rules. For URLs, add scheme and destination policy checks as covered next.

## 6. Handling URLs in HTML

A URL is a structure comprising scheme, authority, path, query, and fragment. Each component has its own rules. Do not encode an entire URL as a single string if the goal is to keep the URL functional.

When constructing URLs:

1. Build URLs from known components.
2. Encode each path segment or query parameter value with the corresponding API.
3. Permit only required schemes, typically `https` and in some cases `http`.
4. Verify the host or destination against an allowlist when the URL points to places controlled or validated by the application.
5. Then HTML-attribute-encode the complete URL when placing it into `href` or `src`.

JavaScript example:

```javascript
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", userQuery);

link.href = url.href;
link.textContent = "View results";
```

Here `URL` and `searchParams` handle URL structure and query parameters. Assigning attributes via DOM APIs avoids HTML string concatenation. If the host or scheme comes from untrusted data, still verify them against an allowlist before assignment.

Example scheme check for external links:

```javascript
function approvedExternalUrl(value) {
  const parsed = new URL(value);
  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("URL scheme is not allowed");
  }
  return parsed.href;
}
```

In real applications, also verify the hostname if only a specific set of destinations is permitted. Restricting only the scheme does not prevent users from creating phishing links or redirecting to unwanted hosts. Browser-side URL checks also do not replace server-side SSRF protections when the server actively fetches URLs.

Do not call `encodeURIComponent` on an entire URL. It suits a single data component, such as a query value, whereas URL structure should be built using URL APIs or equivalent libraries.

## 7. Passing Data into JavaScript

Passing untrusted data directly into JavaScript code is a high-risk boundary. Quotes, slashes, brackets, and script-closing sequences can alter code structure if the application concatenates strings improperly.

Prefer the following approaches:

- Separate JavaScript from inline HTML.
- Fetch data via JSON APIs and use standard JSON parsers.
- Assign display content using `textContent`.
- Use a trusted JSON serializer when structured data must be passed.
- Do not build JavaScript code via string concatenation containing user data.
- Avoid `eval`, `Function`, `setTimeout(string)`, and similar APIs accepting code as strings.

Example fetching JSON data:

```javascript
const response = await fetch("/api/profile");
if (!response.ok) {
  throw new Error("Could not load profile");
}

const profile = await response.json();
document.querySelector("#profile-name").textContent =
  profile.displayName;
```

The JSON parser handles JSON structure; `textContent` inserts the display name into a text node. Using `innerHTML` instead of `textContent` would reinterpret the data as HTML and potentially create XSS.

If an application must embed JSON inside an HTML document, use a serializer with an HTML-embedding safe mode. Some serializers can be configured to escape `<`, `>`, `&`, and sequences that could prematurely close a script tag using Unicode escapes. Never assemble JSON by string concatenation. A `script` element with `type="application/json"` is still subject to HTML parsing rules for script elements; use a serializer designed for safe embedding or a separate JSON endpoint.

Do not assume placing data inside single or double quotes is enough. JavaScript string escaping rules differ from HTML rules, and the boundary between the HTML parser and the JavaScript parser must both be handled.

## 8. CSS and Dynamic Data

CSS can contain values, selectors, URLs, and syntax-bearing constructs. Do not interpolate untrusted data into CSS strings or `style` attributes via string concatenation.

Prefer:

- Fixed CSS classes selected from an allowlist.
- Setting style properties through DOM APIs with values validated by type and range.
- Never letting user data determine CSS property names or create arbitrary CSS rules.
- If constructing a selector from an identifier, using a selector-specific escaping API such as `CSS.escape()`; this API is not a general encoder for all CSS values.
- Never using CSS escaping for URLs, HTML, or JavaScript.

Example:

```javascript
const allowedColors = new Set(["blue", "green", "gray"]);
const requestedColor = userPreference;

const color = allowedColors.has(requestedColor)
  ? requestedColor
  : "gray";

element.classList.add(`theme-${color}`);
```

In this example, the value is chosen from an allowlist and selects only a pre-designed class. If dynamic dimensions or coordinates are needed, convert to numeric types, enforce min/max bounds, and assign via appropriate APIs rather than injecting free-form CSS into the page.

## 9. JSON, XML, and Structured Data

### JSON

When generating JSON, use the language's serializer rather than manually concatenating braces and quotes.

```python
import json

payload = {
    "displayName": user_display_name,
    "message": user_message
}

response_body = json.dumps(payload, ensure_ascii=False)
```

When returning JSON over HTTP, set an appropriate content type, such as `application/json; charset=utf-8`. Clients should use a standard JSON parser. Do not concatenate untrusted values into a hand-built JSON string.

JSON serialization protects JSON structure. It does not automatically make data safe if later inserted into HTML via `innerHTML` or injected into JavaScript code. Every transition to a new context requires applying appropriate controls.

### XML

When generating XML, use an XML serializer or DOM API. Do not concatenate user strings directly into text nodes, attributes, or XML structures.

```python
from xml.etree.ElementTree import Element, SubElement, tostring

root = Element("profile")
name = SubElement(root, "displayName")
name.text = user_display_name

xml_bytes = tostring(root, encoding="utf-8", xml_declaration=True)
```

The serializer handles escaping XML characters in text and attributes. When parsing XML from untrusted sources, configure the parser to disable external entities and unnecessary features to reduce XXE risk. That is a parser-side control, distinct from output encoding when generating XML.

## 10. Rich Text: When Business Needs Allow HTML

Some products must allow users to format content with HTML, such as article editors or formatted comments. In these cases, encoding all HTML strips formatting. A reliable HTML sanitizer with an explicit allowlist is needed.

The sanitizer policy should specify:

- Which elements are allowed, such as a small set of paragraphs, lists, and emphasis tags.
- Which attributes are allowed on each element.
- Which schemes are permitted in `href` and `src`.
- Whether images, embeds, styles, or external links are permitted.
- How event attributes, namespaces, SVG, MathML, and nested content are handled.
- How the sanitizer library is updated and tested when new versions release.

Strip all event attributes such as `onclick` and `onerror`, all dangerous elements, and all URLs with disallowed schemes. Do not use simple regexes to sanitize HTML; HTML is a structured language requiring a purpose-built parser/sanitizer.

Sanitization is not equivalent to output encoding. After sanitization, if content is placed into another context, it must still be evaluated for that context. Do not concatenate content marked as safe into attributes, JavaScript, or CSS.

## 11. Safe DOM APIs and Sinks to Review

In the browser, some APIs treat data as text while others parse data as HTML or code. During frontend reviews, identify critical sinks:

| API or Sink | Behavior | Usage Guidance |
|---|---|---|
| `textContent` | Creates/updates text | Preferred for text content |
| `innerText` | Sets rendered text | Can be used for text content |
| `createTextNode()` | Creates a text node | Suitable for appending text |
| `setAttribute()` | Sets an attribute | Use only with fixed attribute names and validate values per attribute semantics |
| `innerHTML` | Parses string as HTML | Avoid with untrusted data; use only with policy-sanitized content |
| `outerHTML` | Replaces element with parsed HTML | Avoid with untrusted data |
| `insertAdjacentHTML()` | Parses string as HTML | Avoid with untrusted data |
| `document.write()` | Writes content into parser | Avoid in modern applications |
| `eval()` / `Function()` | Interprets string as code | Never pass untrusted data |

Even attribute-setting APIs require semantic checks. Setting `href` with `setAttribute` avoids HTML syntax injection via concatenation, yet does not stop dangerous URLs. Setting `style` with a string also does not guarantee CSS values comply with policy.

Example of safe content creation:

```javascript
const item = document.createElement("li");
item.textContent = commentFromApi;
document.querySelector("#comments").append(item);
```

This keeps the comment as plain text. If rich text display is required, invoke an approved sanitizer and follow the library's documented integration guidance.

## 12. Other Output Formats

### CSV and spreadsheets

CSV does not share the same model as HTML. A value starting with characters such as `=`, `+`, `-`, or `@` may be interpreted by some spreadsheet applications as a formula when a user opens the file. This is CSV/formula injection risk.

When exporting CSV for users to open in spreadsheets:

- Identify target applications and export policies.
- Handle cells that could be interpreted as formulas according to platform security guidelines.
- Ensure delimiters, quotes, and newlines are properly CSV-serialized.
- Do not assume wrapping all values in double quotes neutralizes formulas in every application.
- Test with the spreadsheet applications users actually open.

CSV quoting protects CSV field structure; it does not necessarily prevent spreadsheets from executing formulas. Dedicated controls for spreadsheet formula injection are needed.

### HTTP headers and filenames

Do not place user data directly into HTTP headers. Newline characters can cause header injection/splitting if the library or framework does not block them. Use framework response/header APIs, validate values, and strip CR/LF per protocol requirements. For download filenames, use the framework's `Content-Disposition` mechanism or a standards-compliant library to encode `filename` and `filename*`; do not concatenate header strings manually.

### Markdown and rich text content

Markdown renderers can generate HTML from text. If Markdown content comes from users, inspect the parser, extensions, link schemes, and whether raw HTML embedding is allowed. After rendering, if the output is HTML, apply a sanitizer or appropriate renderer policy. Do not treat Markdown as plain text if the application converts it to HTML.

## 13. Charsets, Unicode, and Processing Order

Output encoding must match the charset declared by the server and used by the client. For modern web applications, UTF-8 is usually the right choice. Explicitly declare the charset on responses and HTML documents to reduce discrepancies in byte interpretation.

Principles:

- Use UTF-8 consistently across application, database, APIs, and templates when architecture permits.
- Set `Content-Type` accurately, e.g., `text/html; charset=utf-8`.
- Declare charset in HTML documents when needed.
- Do not slice or alter UTF-8 bytes by byte offset; operate on characters or code points properly.
- Check Unicode normalization when comparing identifiers or applying allowlists; do not assume strings with different byte representations are always different content.
- Do not use normalization as a substitute for output encoding.

Processing order depends on data type. Typically, validate based on canonical representation per business requirements; store data in the application's canonical form; encode for the exact context at the sink. Do not HTML-encode data before storing it hoping every future consumer will be safe.

## 14. Content-Type and Browsers

Browsers use MIME types and sniffing rules to decide how to handle responses. Returning the correct `Content-Type` prevents browsers from interpreting content in unintended ways.

Examples:

- HTML pages: `text/html; charset=utf-8`.
- JSON APIs: `application/json; charset=utf-8`.
- Plain text: `text/plain; charset=utf-8`.
- File downloads: use accurate MIME types and appropriate `Content-Disposition`.

For user-supplied downloads or content that should not render inline, consider `Content-Disposition: attachment`, safe filenames, and `X-Content-Type-Options: nosniff` when appropriate. Header configurations must align with how content is served and compatibility requirements.

Do not serve user-controlled content under an HTML MIME type if the intent is only a text download. Likewise, do not rely on `text/plain` as an excuse to skip controls if the client later inserts that content into HTML.

## 15. Defense in Depth: CSP and Supplementary Controls

Output encoding is the primary control to keep data in its data role within a context. Content Security Policy (CSP) is a supplementary defense layer restricting where and how browsers execute scripts. CSP does not replace encoding, sanitizers, or safe DOM APIs.

An appropriate CSP can:

- Restrict script sources using nonces or hashes.
- Avoid `unsafe-inline` and `unsafe-eval` when the application can operate without them.
- Restrict `object-src`, `base-uri`, `frame-ancestors`, and other directives per architecture.
- Use report-only mode to observe violations before enforcing, then address reports and deploy.

Other supplementary layers include:

- Up-to-date frameworks and libraries.
- Session cookies with appropriate `HttpOnly`, `Secure`, and `SameSite` flags.
- Access controls minimizing sensitive data rendered.
- Automated security testing and reviews of dangerous sinks.
- Origin isolation for user-uploaded content if it must be served.

CSP can mitigate the impact of certain XSS bugs, yet it does not guarantee output data was handled properly. Do not use CSP as justification for accepting unsafe HTML or JavaScript string concatenation.

## 16. Common Implementation Mistakes

| Mistake | Why It Is Dangerous | Remediation |
|---|---|---|
| Using one escape function for every context | Each parser has different rules | Choose encoders by HTML, attribute, URL, JS, CSS, or serializer |
| Disabling auto-escaping | Template data can become executable HTML | Keep auto-escaping enabled; use safe markup only after controlled sanitization |
| Using `innerHTML` with API data | Browser parses data as HTML | Use `textContent` or an appropriate sanitizer |
| Encoding on storage instead of at sink | Data becomes tied to first context and breaks in others | Store canonical data; encode at output point |
| Double-encoding | Display corruption or unintended transformations | Establish one clear encoding boundary |
| URL-encoding an entire URL | Breaks URL structure and fails to verify scheme/host | Use URL APIs, encode each component, and check allowlist |
| Concatenating data into JavaScript | Can break out of strings or script blocks | Separate scripts, use JSON parsers/serializers, and DOM APIs |
| Using regex to sanitize HTML | Cannot fully handle HTML grammar | Use a parser-based sanitizer with an allowlist |
| Allowing event attributes | Can create script execution points | Strip event handlers and attach listeners in trusted code |
| Assuming JSON serialization suffices for HTML | JSON can still enter HTML/JS contexts later | Apply controls at each context transition |
| Ignoring CSV formula injection | Spreadsheets can interpret cell contents as formulas | Apply safe cell policy and test target applications |
| Relying solely on CSP | Encoding bugs still exist and may be exploited elsewhere | Keep encoding as primary control, CSP as defense in depth |

## 17. Hardening Process for Output Encoding

### Step 1: Inventory output points

Locate everywhere data flows from untrusted sources to responses or UIs:

- Templates rendering profiles, comments, notifications, and search results.
- APIs returning JSON or XML data.
- Frontends updating the DOM from APIs, WebSockets, or local storage.
- Links, images, iframes, and HTML attributes containing dynamic data.
- CSV files, PDFs, reports, and downloadable files.
- Emails, logs, or messages passed to systems with their own parsers.

Record source, data variable, sink, context, framework, encoder, and owner. Flag sinks capable of parsing HTML or code.

### Step 2: Classify context and risk level

Prioritize outputs controlled by users or third parties, especially on high-privilege pages, admin portals, multi-user content, and sharing features. Consider both persistently stored data and data reflected immediately in responses.

### Step 3: Select standard mechanisms

Prefer framework default auto-escaping, JSON/XML serializers, URL APIs, and DOM APIs. Document cases requiring HTML sanitizers or dedicated CSV handling. Do not build custom encoders when standard libraries meet requirements.

### Step 4: Fix output paths

Replace string concatenation with auto-escaping templates, DOM APIs, or serializers. Remove paths through `innerHTML`, `eval`, or raw templates unless explicitly approved. Verify URL and style attributes have dedicated semantic checks.

### Step 5: Test

Use a test dataset including:

- Special HTML characters such as `<`, `>`, `&`, single and double quotes.
- Strings with Vietnamese diacritics, emojis, and combining Unicode characters.
- Strings resembling markup or scripts that must render as text.
- URLs with disallowed schemes and out-of-allowlist hosts.
- Values with delimiters, quotes, and newlines in CSV.
- Empty, very long, malformed, and boundary-length inputs.

Use benign test payloads in authorized environments. The objective is to verify data does not alter the DOM or execution structure. Never run destructive payloads on production systems.

### Step 6: Monitor and maintain

Monitor rendering errors, CSP reports, security testing feedback, framework upgrades, and newly added sinks. Whenever updating template engines, sanitizers, or frontend libraries, rerun the corresponding context test suite.

## 18. Example Assessment of a Data Flow

An application lets users post comments. Comments are stored in a database, rendered on a detail page, and exported in CSV reports.

**Data Flow**

```mermaid
flowchart TD
    A["User enters comment"] --> B["Validate length and business rules"]
    B --> C["Store canonical text in database"]
    C --> D["HTML page renders comment"]
    C --> E["JSON API returns comment"]
    C --> F["Generate CSV file"]
    D --> G["HTML text encoding in template"]
    E --> H["JSON serializer and Content-Type"]
    F --> I["CSV serializer and formula injection control"]
    G --> J["Browser displays text"]
    H --> K["Client parses JSON, assigns textContent"]
    I --> L["User opens file in spreadsheet"]
```

**Controls per Output Path**

| Output Path | Control | Required Evidence |
|---|---|---|
| HTML page | Template auto-escaping in text context | Comment displays as text; no new elements created |
| JSON API | JSON serializer and accurate `Content-Type` | JSON parses cleanly; client does not use `innerHTML` |
| CSV | CSV quoting and formula injection control | CSV fields well-formed; dangerous cells blocked from formula interpretation per policy |
| Admin page | Same output encoding controls, tested with high privilege | Data cannot execute scripts in admin origin |

Data is stored once yet has multiple sinks. Each sink applies controls matching its target format. This is why HTML-encoded data should not be stored in the database and reused in JSON or CSV.

## 19. Testing and Acceptance Criteria

An output encoding item should be marked complete only when both the mechanism and runtime behavior are demonstrated.

| Check | How to Perform | Pass Criteria |
|---|---|---|
| Template auto-escaping | Render values with special characters | Characters display accurately without unintended markup |
| Attribute context | Supply quotes and delimiter characters in data | Values do not break out of attributes |
| URL | Test out-of-policy schemes and hosts | Invalid URLs rejected or handled per allowlist |
| DOM sink | Inspect all data paths reaching `innerHTML`/`outerHTML` | No untrusted data passed directly to HTML sinks |
| JavaScript | Inspect how data passes to client | No string concatenation into code; JSON parser or DOM APIs used |
| Rich text | Test sanitizer with allowed and disallowed HTML sets | Only allowlisted structures and attributes remain |
| JSON/XML | Re-parse generated responses | Valid structure; data does not break syntax |
| CSV | Open file in target spreadsheet app | Fields retain accurate data and unintended formulas are prevented per policy |
| Unicode | Test Vietnamese, emojis, and combining characters | No encoding corruption or unintended content alteration |
| Regression | Rerun tests after template/framework changes | No new unguarded sinks introduced |

Evidence to retain includes code or template paths, context type, encoder or API used, test cases, results, reviewer, and test date. For security findings, record the page, user role, data source, and sink for reproducibility.

## 20. Implementation Checklist

### Inventory and Design

- [ ] Untrusted data sources and output sinks are listed.
- [ ] HTML text, attribute, URL, JavaScript, CSS, JSON, XML, CSV, and other formats are accurately classified.
- [ ] Framework, auto-escaping, and actual template configurations are verified.
- [ ] Dangerous sinks such as `innerHTML`, `document.write`, `eval`, and raw templates are documented.
- [ ] Output encoding is distinguished from input validation, sanitization, and parameterized queries.

### Implementation

- [ ] Standard context-appropriate encoders or serializers are used.
- [ ] Auto-escaping remains enabled.
- [ ] `textContent` or `createTextNode` is used for text content.
- [ ] URL schemes and hosts are validated against policy.
- [ ] Allowlist-based HTML sanitizer is used when rich text is genuinely required.
- [ ] Untrusted data is never concatenated into JavaScript or CSS.
- [ ] Appropriate `Content-Type` and charset are set.
- [ ] CSV formula injection and HTTP headers are handled per their specific semantics.

### Verification and Maintenance

- [ ] Tests cover special characters, Unicode, and benign test payloads.
- [ ] Positive behavior and rejected cases are tested.
- [ ] All output paths of the same data field are tested.
- [ ] Framework, template, and sanitizer library changes are reviewed.
- [ ] Evidence, owner, and retest schedule exist.

## 21. Hands-On Exercises

**Exercise 1: Classifying Contexts**

Given a page displaying a username inside a paragraph, a `value` attribute, an `href` link, and a JSON notification, identify the context at each position and select the appropriate API or encoder. Explain why a single escape function cannot serve all four positions.

**Exercise 2: Reviewing DOM Sinks**

In a test application, locate uses of `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and `eval`. Trace the data sources and propose replacements using DOM APIs or a sanitizer.

**Exercise 3: Protecting Rich Text**

Build an allowlist for a formatted comment editor. Define permitted elements, attributes, and URL schemes. Create a test suite covering valid HTML and constructs that must be stripped.

**Exercise 4: Checking Multi-Format Outputs**

Use a sample comment record to produce HTML, JSON, and CSV. Verify each format uses an appropriate serializer or encoder and data is not interpreted as unintended syntax.

**Completion Criteria**

Learners succeed when they distinguish contexts, choose appropriate handling mechanisms, pinpoint dangerous sinks, test output behavior, and explain the limits of output encoding relative to other security controls.

## Glossary

- **Output encoding:** Encoding data according to its output context so it is not interpreted as syntax.
- **Context:** Position and parsing rules of data in output, e.g., HTML text, attribute, or JavaScript.
- **Sink:** Point where data is received for rendering, parsing, or execution.
- **XSS:** Vulnerability allowing unwanted script content to execute in a user's browser.
- **Auto-escaping:** Template engine mechanism that automatically encodes values by context during rendering.
- **Sanitization:** Cleaning content against an allowlist policy, commonly used for HTML rich text.
- **Serializer:** Component converting structured data into a valid representation of a target format.
- **CSP:** Content Security Policy, browser policy restricting sources and how content is loaded/executed.
- **Double-encoding:** Encoding an already-encoded value, which can corrupt displayed content.
- **CSV formula injection:** Situation where data in a CSV cell is interpreted as a formula by a spreadsheet application.

Output encoding must be designed at each data output boundary. When applications keep data separate from syntax, use context-appropriate serializers and encoders, and test actual sinks, user-controlled data is far less likely to alter output structure or behavior. This is a foundational control for reducing XSS and hardening the application attack surface.
