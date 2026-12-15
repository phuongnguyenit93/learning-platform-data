# Double Encoding: Repeated Encoding, Multi-Layer Decoding, and Output Encoding Boundaries

In web applications, a user-submitted string may travel through a URL parser, reverse proxy, backend, database, template engine, and browser. Each layer has its own syntax: **percent-encoding** for URLs, **HTML character references** for HTML text/attributes, **JavaScript string escaping** for JS code, and **CSS escaping** for CSS syntax. When encoding, decoding, or normalization occurs in the wrong order, a single string can take on multiple representations and be interpreted unexpectedly.

**Double encoding** typically refers to applying the same encoding **twice to a value already encoded for the same context**. Conversely, **double decoding** is repeated decoding that exposes special characters previously hidden inside an intermediate representation as meaningful syntax at another layer. Both must be understood accurately: double encoding may only cause display corruption, yet combined with parser differences, trusted-data assumptions, or downstream re-decoding, it can contribute to XSS, traversal, filter bypasses, or second-order injection.

This lesson belongs to the **Output encoding** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module, directly addressing injection prevention when untrusted data is interpreted as executable syntax, queries, or markup. The central principle is **encoding for the exact final output context at emission time**, distinguishing encoding across **independent syntactic layers**, and preventing any downstream component from unexpectedly decoding data into syntax after security validation has made its decision.

> **Two things to remember:** (1) Encoding twice for the **same syntactic layer** is usually a bug; (2) encoding for **two different syntactic layers** is sometimes the exact right behavior—such as URL-encoding a query value and then HTML-attribute-encoding the full URL when placing it inside an `href` attribute. Never conflate the two.

This lesson uses small examples and test fixtures on learner-controlled strings. Any payload descriptions serve solely to illustrate data flows and defensive design, not instructions for attacking systems outside authorized scope.

## 1. Learning Objectives

After this lesson, you can:

- Explain the differences between **encoding**, **escaping**, **decoding**, **normalization/canonicalization**, **sanitization**, and **validation**.
- Show why **`&amp;lt;`** differs from **`&lt;`**, and **`%252F`** differs from **`%2F`**.
- Distinguish a **same-context double-encoding bug** from **two proper encoding steps for two nested contexts**.
- Describe boundaries across client, gateway, URL router, backend, database, template renderer, browser, and downstream jobs.
- Understand why HTML parsers **do not decode entities across multiple rounds during a single normal text parse**.
- Analyze cases where a component re-decodes data already validated as safe, changing its semantic value after the security check.
- Choose the appropriate encoder for HTML text, quoted attributes, URL query parameters, JavaScript data, DOM text, CSS, and structured outputs.
- Know how to use **`textContent`**, **`setAttribute`** with safe attributes, URL APIs, framework autoescaping, and context-aware serialization.
- Avoid manually escaping inputs and letting templates escape them a second time.
- Prevent trust-boundary confusion between **encoded strings** and **trusted HTML** or **`SafeString`/`Markup`**.
- Design encode/decode contracts across reverse proxies, gateways, services, queues, and persistent storage.
- Evaluate URL routing/canonicalization, path traversal, or WAF bypasses caused by double decoding under a threat model.
- Test output in both **source bytes** and **DOM/semantic value**, rather than comparing an HTML string alone.
- Build review checklists and test matrices for real applications.

## 2. Key Terminology and Boundaries

### 2.1. Encoding and Decoding

**Encoding** represents a value in the notation required by a given context. For example:

- In a URL query, a literal **&** belonging to data must be percent-encoded so it does not act as a parameter separator.
- In HTML text, **<** must be HTML-escaped so it does not open an element.
- In a JavaScript string literal, quotes and backslashes must be handled per JavaScript lexical grammar.

**Decoding** converts a representation back to a value under that layer's rules. Two decoding layers can yield a different value from the first decode if they operate on the same escaping scheme.

### 2.2. Escaping, Sanitization, and Validation

| Term | Purpose | Example |
| --- | --- | --- |
| **Escaping/output encoding** | Keeps data characters from becoming syntax in one context | HTML text encodes `<` |
| **URL percent-encoding** | Represents data/bytes inside a URL component | `&` in a query value becomes `%26` |
| **Decoding** | Interprets one layer's representation | `%26` becomes `&` in a query value |
| **Canonicalization** | Converts equivalent valid representations to a single standard form | Unicode NFC; path normalization per policy |
| **Validation** | Decides whether a value/structure obeys the contract | `itemCode` allows only `A-Z`, `0-9`, `-` |
| **Sanitization** | Strips or transforms dangerous syntax per policy | HTML sanitizer for limited rich text |
| **Parameterization** | Separates data from query syntax | Prepared SQL statement |

**Encoding does not replace authorization or validation.** An HTML-encoded string can still target the wrong tenant, hold a dangerous URL, or form a SQL command if decoded and passed to another engine.

### 2.3. Data and Representation Are Not the Same

Distinguish clearly:

~~~text
Data value:           <b>Lan</b>
HTML text source:     &lt;b&gt;Lan&lt;/b&gt;
Displayed in UI:      <b>Lan</b> (characters, not markup)
~~~

If a template engine encodes a string **already containing literal entity text**:

~~~text
Value passed to template:  &lt;b&gt;Lan&lt;/b&gt;
Emitted HTML source:       &amp;lt;b&amp;gt;Lan&amp;lt;/b&amp;gt;
UI displays:               &lt;b&gt;Lan&lt;/b&gt;
~~~

This is a form of **double HTML encoding** that typically causes "leaked entities" in the UI, though it **does not automatically equal XSS**.

### 2.4. Syntactic Layers That Must Be Kept Separate

~~~mermaid
flowchart LR
    A["Original text value"] --> B["URL query-component encoding"]
    B --> C["Properly built URL"]
    C --> D["HTML attribute encoding"]
    D --> E["HTML source"]
    E --> F["Single-pass HTML parser"]
    F --> G["DOM href: URL semantics"]
    G --> H["URL parser/query decoder"]
    H --> I["Original query value"]
~~~

In this model, **URL percent-encoding** and **HTML attribute encoding** are not double encoding of the same grammar. They protect two independent layers, applied from **inner content** outward to the **outer container**.

## 3. Double HTML Encoding: What Actually Happens?

### 3.1. Progression Table for `<`

| State | String Representation | Interpretation |
| --- | --- | --- |
| Original text | **<** | Data character |
| HTML-encoded once | **&lt;** | HTML source representing `<` as text |
| Encoded again at same layer | **&amp;lt;** | HTML source representing `&`, followed by `l`, `t`, `;` |
| Browser parses once-encoded source | **<** character in text node | Does not become an HTML tag |
| Browser parses twice-encoded source | Literal **&lt;** string in text node | Displays entity text |

The HTML parser resolves character references in HTML source while parsing. Once it turns **&amp;** into **&** inside a text node, it **does not re-parse that same text node** to turn newly produced characters into another character reference.

This means an HTML response containing **&amp;lt;script&amp;gt;** normally displays **&lt;script&gt;** as text, never creating a `script` element merely from two layers of encoding.

### 3.2. When Does Double Decoding Create Risk?

Suppose a UI reads a text node already containing **&lt;b&gt;Hello&lt;/b&gt;**, runs that string through another **HTML decoder**, and assigns it to **`innerHTML`**.

~~~text
Stored string:              &lt;b&gt;Hello&lt;/b&gt;
Extra decode step:          <b>Hello</b>
Assigned to innerHTML:      browser parses into <b> element
~~~

The issue is not the HTML parser decoding twice during normal rendering. The issue is **the application calling an extra decoder and passing the output to an HTML-parsing API at a subsequent trust boundary**. If the content is dangerous markup, the impact can go far beyond a harmless `b` tag.

### 3.3. Never Use Entity Decoding as a "Cleanup" Step

An anti-pattern:

~~~javascript
// AVOID: takes untrusted text, decodes, and treats as HTML.
const decoded = htmlEntityDecode(savedText);
container.innerHTML = decoded;
~~~

When you only need to display data as text:

~~~javascript
container.textContent = savedText;
~~~

When using **`textContent`**, you do not pre-HTML-encode data; the browser creates a text node per semantics. If storage already held encoded entities, `textContent` will show literal entities—which is a sign of an inconsistent storage contract, not a reason to switch to `innerHTML`.

### 3.4. Double Encoding Corrupts Data and UX

Double encoding also causes:

- Usernames displaying as **Tom &amp; Jerry** instead of **Tom & Jerry**;
- Search terms failing to match displayed values;
- HTML snapshots or emails containing nested entities;
- CSV exports pulling an HTML-encoded string and outputting corrupted content;
- Comparisons, deduplication, search indexes, and logs operating on mismatched representations;
- Developers adding "one more decode to make it look right" in an uncontrolled spot.

**Keeping semantic text raw and encoding at the output sink** avoids this chain of compensatory hacks.

### 3.5. HTML Attributes Have Their Own Requirements

In a quoted HTML attribute:

~~~html
<div title="Tom &amp; Jerry">...</div>
~~~

An HTML attribute encoder protects characters that could break attribute and markup structure. Double HTML escaping would display **Tom &amp; Jerry** in the tooltip instead of the expected value.

Never allow an arbitrary string to serve as an **event-handler attribute**, `javascript:` URL, or CSS declaration merely because it was HTML-escaped. Those contexts are not protected by HTML text escaping alone.

## 4. Double Percent-Encoding in URLs

### 4.1. Once vs. Twice

For the slash character **`/`**:

~~~text
Semantic value:       /
Percent encoded:      %2F
Percent encoded again:%252F
~~~

In the second step, the **`%`** in **`%2F`** is percent-encoded to **`%25`**. Thus:

~~~text
%252F --decode once-->  %2F
%2F   --decode again--> /
~~~

Similarly:

| Semantic Value | Percent-Encoded Once | Percent-Encoded Twice |
| --- | --- | --- |
| **/** | **%2F** | **%252F** |
| **&** | **%26** | **%2526** |
| **=** | **%3D** | **%253D** |
| **<** | **%3C** | **%253C** |
| **space** | **%20** | **%2520** |
| **.** | **%2E** | **%252E** |

This table illustrates percent-encoding syntax, without claiming every URL parser or browser canonicalizes identically across all URL components.

### 4.2. URL Encoding Is per Component, Not Arbitrarily Over Whole URLs

A URL string:

~~~text
/search?q=Tom%20%26%20Jerry&lang=vi
~~~

has:

- Path: **`/search`**;
- Parameter `q`: value containing spaces and `&`;
- Separator **`&`** between parameters;
- Parameter `lang`: **`vi`**.

If you percent-encode **the entire URL** as a query component when no nested URL is needed, **`/`**, **`?`**, **`=`**, and **`&`** get encoded and URL semantics break. If you percent-encode `q` **twice**, the backend receives a string still holding **`%20`** and **`%26`** instead of semantic text **Tom & Jerry**—unless another layer decodes again.

### 4.3. JavaScript `URLSearchParams` Example

~~~javascript
const url = new URL("/search", "https://example.invalid");
url.searchParams.set("q", "Tom & Jerry");
url.searchParams.set("lang", "vi");

// URLSearchParams selects standard encoding for query values.
// Some characters, such as space, may serialize as "+".
const href = url.pathname + url.search;
~~~

**Do not call `encodeURIComponent` before `URLSearchParams.set`** when that API already handles query-value encoding.

~~~javascript
const value = "Tom & Jerry";

// Semantically wrong if URLSearchParams encodes a second time.
const preEncoded = encodeURIComponent(value);
url.searchParams.set("q", preEncoded);

// Server receives a semantic query value with "%" and hex codes,
// instead of original text, if it decodes queries once per contract.
~~~

### 4.4. A Valid Case: Nested URL as a Value

If an application embeds a URL as a **redirect target** inside a **`next`** parameter, URL-encoding that URL as a query value is an appropriate layer:

~~~javascript
const nextUrl = "https://example.invalid/welcome?lang=vi";

const outer = new URL(
  "/continue",
  "https://service.example.invalid"
);
outer.searchParams.set("next", nextUrl);
~~~

Here percent-encoding the nested URL is **exactly one step at the query value boundary**. Any inner query components were already built under the inner URL's grammar. Never use this as an excuse to allow **open redirects**: destination URLs still require allowlists and separate policies.

### 4.5. Never Loop Decoding Until "No `%` Remains"

An anti-pattern:

~~~text
while (value contains "%xx"):
    value = percentDecode(value)
~~~

mutates semantic data unboundedly and can introduce path separators or operators after validation completes. It also corrupts valid data containing literal percent sequences.

Every system must specify **how many percent-decoding layers belong to the protocol**, which layer performs decoding, and validate the final value that business code will use.

## 5. Double Decoding and Canonicalization Bypasses

### 5.1. A Path Routing Example

Suppose an API serves files from a controlled path identifier. A request path may cross:

~~~text
Client request target
  -> CDN
  -> reverse proxy
  -> framework/router
  -> application path validator
  -> filesystem API
~~~

One component may decode percent-encoding before forwarding; another may decode again. If validation checks "no slashes or `..`" on one representation while the filesystem receives another, the security check no longer protects the actual used data.

Illustrative representation progression:

~~~text
Raw text:           %252E%252E%252F
After decode 1:    %2E%2E%2F
After decode 2:    ../
~~~

**Not every gateway/framework decodes twice.** The risk arises only when the pipeline actually contains such decode steps or when the application explicitly decodes again. Verify versions, configurations, and logs at each hop rather than assuming a payload works across every system.

### 5.2. Why Validation Must Match the Final Representation

A misconfiguration:

~~~text
Proxy sees:      %2E%2E%2F
WAF/validator:   sees no literal ../
Backend decodes: ../
Filesystem:      parent directory traversal
~~~

Even when a WAF decodes, the backend can still interpret differently if normalization disagrees. Defense requires an **application-level path policy** and **filesystem-safe operations**, never relying solely on proxy string filters.

### 5.3. Canonicalize in the Right Order

Design guidance:

1. Pick one **canonical representation** for the endpoint's data.
2. Specify the exact decode steps required at transport/parser boundaries.
3. Never decode the same layer again after authorization/validation.
4. Validate the semantic value form that business logic will consume.
5. Never treat raw client paths as filesystem destinations; use logical IDs and path containment.
6. Reject ambiguous/invalid encodings when disallowed by contract.
7. Verify consistency across gateway, router, backend, and intermediate caches.
8. When strings containing percent signs are valid data, preserve semantics per contract rather than decoding arbitrarily.

**There is no rule saying "the more decoding the safer."** A contract allowing literal **`%2F`** in a product name differs from one accepting a URL path. The goal is preventing **interpretation drift**, not stripping every percent sign.

### 5.4. Separate Path Traversal from Output Encoding

HTML output escaping does not protect filesystem paths. A value containing **`../`** is completely harmless when rendered via `textContent`, yet dangerous if passed as a path to a file-writing API.

Conversely, a properly normalized path is not automatically safe when emitted as HTML template source. Each trust boundary needs its own controls.

### 5.5. WAF, Cache, and Backend Can Disagree

A single request might be:

- Cached by CDN by raw path;
- Authorized by gateway by decoded path;
- Routed by backend by normalized path;
- Queried in DB using another string;
- Audited using original input.

If layers operate on different representations, a "deny `/admin`" policy or cache-key lookup might not bind to the same resource. Write integration tests against the actual deployment topology, not merely a unit test on one decode helper.

Never rely on a WAF as the sole check. **The application must define and validate the exact semantic value it uses.**

## 6. Same-Layer Double Encoding vs. Proper Two-Layer Encoding

This is the most important distinction during code review.

### 6.1. Valid Example: URL Query Value Inside an HTML Attribute

User value:

~~~text
Tom & Jerry
~~~

Step 1: Build the URL query parameter. The semantic **`&`** must be **`%26`**.

~~~text
/search?q=Tom%20%26%20Jerry&lang=vi
~~~

Step 2: Place that URL into **HTML source** for an `href` attribute. The **`&`** separating two query parameters must be represented as **`&amp;`** inside HTML attribute source:

~~~html
<a href="/search?q=Tom%20%26%20Jerry&amp;lang=vi">
  Tìm kiếm
</a>
~~~

The browser HTML parser decodes **`&amp;`** back to **`&`** in the DOM attribute; then the URL parser decodes **`%26`** back to **`&`** inside `q`. Two mechanisms operate at two independent layers.

**This is not a double-encoding bug.**

### 6.2. Wrong: URL-Encoding a Query Value Twice

~~~text
q semantic:         Tom & Jerry
q encoded once:     Tom%20%26%20Jerry
q encoded twice:    Tom%2520%2526%2520Jerry
~~~

If the server performs only one query-decoding step, semantic `q` becomes text containing **`%20`** and **`%26`**, breaking search and data fidelity. Adding an extra backend decode to "fix" it can introduce ambiguity or trust-boundary bugs on other values.

### 6.3. Wrong: Pre-HTML-Encoding Data Before an Autoescaping Template

~~~javascript
const userDisplayName = "Tom & Jerry";

// Illustrates a hypothetical HTML-escape function.
const preEscaped = htmlEscape(userDisplayName);

// If the template autoescapes again: &amp;amp; appears in HTML source,
// and the UI may display "Tom &amp; Jerry".
renderTemplate({ displayName: preEscaped });
~~~

Right direction: pass **raw semantic text** to the autoescaping template without pre-escaping at the same layer.

### 6.4. Wrong: `htmlEscape` After URL Encoding, Then `htmlEscape` Again

If a URL-building helper already returns an HTML-safe attribute source fragment, an extra template escape pass turns **`&amp;`** into **`&amp;amp;`**.

The fix is not "disabling autoescaping globally." Define clearly whether the helper returns a **semantic URL string** or an **HTML source fragment**, and match the API accordingly. Best practice is having URL helpers return a **URL string** while the template engine handles HTML context encoding.

### 6.5. Right: Safe Data Across Two Nested Grammars

| Final Structure | Typical Required Encoding |
| --- | --- |
| Text in an HTML text node | HTML text encoding once at HTML serialization |
| URL query value | Query-component percent-encoding |
| URL string placed in HTML `href` source | URL construction, then HTML attribute encoding |
| JSON data inside an HTML script element | JSON serialization plus HTML-script-safe embedding |
| Data from DB into DOM `textContent` | Do not pre-HTML-encode; DOM text API preserves text |
| Data into JavaScript source | Avoid inline scripts; if mandatory, JS serialization plus HTML parser safety |
| Text used as CSS property value | Prefer CSSOM/type-specific validation, not HTML encoding alone |

**Context dictates the encoder.** Never pick an encoder from the input alone or from a variable name.

## 7. HTML Text, Quoted Attributes, and DOM: Encode at the Actual Sink

### 7.1. Keep Semantic Data for DOM Text

If a user's name is **Alice <Developer> & Team**, server-generated HTML source can be:

~~~html
<p>Alice &lt;Developer&gt; &amp; Team</p>
~~~

The browser renders the exact name as text without creating a `Developer` element. With DOM APIs, no manual HTML encoding is needed:

~~~javascript
const name = "Alice <Developer> & Team";
document.getElementById("profile-name").textContent = name;
~~~

Yet if you assign pre-encoded **`name`**, e.g. **Alice &lt;Developer&gt;**, to **`textContent`**, the UI displays literal entity characters. That is a representation bug, not a reason to switch to `innerHTML`.

### 7.2. `innerHTML` Is an HTML Parser, Not a Text Sink

~~~javascript
const userValue = "<b>Xin chào</b>";

// Use textContent when displaying exact user characters.
container.textContent = userValue;

// Never use this directly with untrusted raw text.
container.innerHTML = userValue;
~~~

**`innerHTML`** and **`outerHTML`** parse markup. Having been HTML-encoded once does not grant a string **`trusted HTML`** status. If a feature genuinely lets users author rich text, use an HTML sanitizer with an element/attribute/URL-scheme allowlist and a dedicated trusted-HTML contract.

### 7.3. Quoted Attributes and `setAttribute`

HTML source uses attribute encoding:

~~~html
<span title="Alice &quot;Developer&quot; &amp; Team">
  Profile
</span>
~~~

In the DOM API, pass the semantic value:

~~~javascript
const title = 'Alice "Developer" & Team';
const element = document.createElement("span");
element.setAttribute("title", title);
~~~

**`setAttribute`** does not take HTML source, so do not pre-encode `title` into **`&quot;`** or **`&amp;`**. Even so, this API **does not make every attribute safe**. Event-handler attributes, **`srcdoc`**, URL **`href`/`src`/`action`**, and CSS/`style` each carry their own grammar and rules. Data used as event-handler code is not ordinary attribute text.

### 7.4. Never Pick an Encoder by Variable Name

A string safe to render as HTML text may be unsafe inside SQL, shells, URLs, CSS, or JavaScript source. A variable named **`safeName`** does not replace type/sink policy. Proper output encoding depends on **how the final interpreter reads the data**.

## 8. JavaScript/JSON Embedded in HTML Scripts: Two Independent Parsers

### 8.1. `JSON.stringify` Does Not Cover the Whole Script Context

A server might embed JSON inside HTML:

~~~html
<script>
  const state = {"message":"hello"};
</script>
~~~

**The HTML parser determines where the script element ends before the JavaScript engine parses the string literal inside.** A valid JSON string can still hold sequences that alter the HTML script boundary if embedded unprotected.

This is not merely JS quote escaping; it is an **HTML parser context** issue. Prefer serving JSON via a dedicated API or a verified framework hydration serializer.

### 8.2. Protecting the HTML-Script Layer for Server-Side Hydration

A common strategy: JSON-serialize first, then escape characters hazardous to the HTML parser as **JSON Unicode escapes**:

~~~javascript
function serializeForHtmlScript(value) {
  return JSON.stringify(value)
    .replace(/</g, "\\u003c")
    .replace(/>/g, "\\u003e")
    .replace(/&/g, "\\u0026")
    .replace(/\u2028/g, "\\u2028")
    .replace(/\u2029/g, "\\u2029");
}
~~~

When HTML source contains no raw **`<`** inside serialized JSON data, the parser will not mistake a data angle bracket for a closing script tag. The JS/JSON runtime interpreter still restores the exact semantic text. **Never use this helper as an HTML attribute encoder or URL encoder**, and verify alongside your real framework/serializer/CSP.

### 8.3. `application/json` Script Blocks Are Still HTML Source

~~~html
<script id="initial-state" type="application/json">
  {"message":"hello"}
</script>
~~~

This script type does not execute JavaScript from the block, yet the HTML parser still scans for the script closing tag. Embedded JSON must be safe for the **HTML script data context**, and the client can then run:

~~~javascript
const raw = document.getElementById("initial-state").textContent;
const state = JSON.parse(raw);
~~~

Never assign `state.message` to `innerHTML` if it is only plain text.

### 8.4. JavaScript String Escaping Differs from HTML Escaping

The sequence **`&lt;`** inside JavaScript source is not turned into **`<`** by the JS parser; HTML character references belong to HTML parser semantics. Conversely, quotes escaped properly for JavaScript do not stop the HTML parser from seeing a raw closing tag inside an inline script.

Never concatenate user data into JavaScript code or template literal source. Use JSON/runtime data APIs and keep script execution separate from data.

## 9. URLs in HTML Attributes: Two Right Layers, Not a Double-Encoding Bug

### 9.1. Correct Example

~~~text
Value:                Tom & Jerry
URL query value:      Tom%20%26%20Jerry
URL string:           /search?q=Tom%20%26%20Jerry&lang=vi
HTML attribute source:/search?q=Tom%20%26%20Jerry&amp;lang=vi
~~~

~~~html
<a href="/search?q=Tom%20%26%20Jerry&amp;lang=vi">
  Tìm kiếm
</a>
~~~

**`%26`** protects the ampersand **inside `q`'s value**; **`&amp;`** protects the ampersand acting as **URL parameter separator** in HTML source. They belong to two different contexts.

### 9.2. Do Not Percent-Encode Before `URLSearchParams`

~~~javascript
const url = new URL("/search", "https://app.example.invalid");

// RIGHT: pass the semantic query value.
url.searchParams.set("q", "Tom & Jerry");

// WRONG if preEncoded already called encodeURIComponent on the same value:
// url.searchParams.set("q", preEncoded);
~~~

If you pre-encode once and let `URLSearchParams` encode again, `%` turns into **`%25`**, yielding a double percent-encoded value.

### 9.3. URL Policy Is Not Included in HTML Escaping

A properly HTML-escaped `href` can still carry a disallowed URL scheme or destination. Pick URLs from allowlists/relative paths, parse with the URL API, verify scheme/host/path per use case, and only then render.

For redirect parameters like **`next`**, enforce an open-redirect policy. For **`srcdoc`**, note it is HTML document source rather than a URL, requiring sanitization/sandboxing. For CSS `url(...)`, enforce a dedicated remote-resource policy.

### 9.4. Percent Signs Can Be Valid Data

Values like **Discount 20% today** or literal **`%2F`** do not necessarily need decoding. Decode only at the parser step defined by protocol. Decoding blindly until no percent signs remain corrupts semantic text and breaks validation.

## 10. CSS Encoding and Contexts Unsuited for String Concatenation

CSS has grammars for identifiers, strings, function calls, URLs, and declarations. An HTML-encoded value is not automatically safe in CSS stylesheet source. Conversely, a CSS-escaped identifier is not automatically URL-safe or HTML-safe.

### 10.1. Prefer Typed Values and CSSOM

If a feature only needs choosing a theme color:

~~~javascript
const ALLOWED_COLORS = new Set(["navy", "teal", "maroon"]);

function applyThemeColor(element, selected) {
  if (!ALLOWED_COLORS.has(selected)) {
    throw new Error("Color not permitted");
  }
  element.style.color = selected;
}
~~~

Here a business allowlist narrows user-controlled CSS structure. There is no need to call HTML escape and CSS escape twice.

### 10.2. CSS URLs Trigger Resource Loads

If users can pick a background image, never accept an arbitrary CSS declaration and concatenate it into a stylesheet. Accept an asset ID, verify tenant/authorization, and resolve to a server-owned URL.

When remote URLs are genuinely used:

- Verify scheme/host/CDN policy;
- Restrict permitted content types;
- Configure an appropriate CSP;
- Never place client raw CSS declarations into `style` elements;
- Never treat HTML escaping as a CSS sanitizer.

### 10.3. Double CSS Escaping

Applying CSS escaping twice can corrupt selectors or `content` properties: a backslash escape can turn into a literal backslash instead of a semantic identifier. Yet dropping one escape layer does not solve safety if the value subsequently enters an HTML attribute, JavaScript, or CSS URL. A **per-context contract** is required.

## 11. Template Engines and Trusted-HTML Markers

### 11.1. Autoescaping Is the Starting Point

In Jinja2:

~~~jinja2
<p>{{ display_name }}</p>
~~~

When autoescaping is enabled and **`display_name`** is semantic text, the template escapes HTML source. If the backend already called `html.escape`, the renderer escapes **`&`** again, causing double encoding.

Python example:

~~~python
import html

name = "Tom & Jerry"
once = html.escape(name, quote=True)
twice = html.escape(once, quote=True)

assert once == "Tom &amp; Jerry"
assert twice == "Tom &amp;amp; Jerry"
~~~

In a Jinja2 autoescaping flow, pass **`name`**, not **`once`**.

### 11.2. Never Fix Double Escaping Using Raw Output

~~~jinja2
{# RISKY if display_name has not been HTML-sanitized: #}
<p>{{ display_name | safe }}</p>
~~~

The **`safe`** filter or **`Markup`** wrapper marks content as trusted, normally skipping autoescaping. This may hide the double-encoding symptom while stripping XSS protection.

When rich HTML is needed, distinguish:

~~~text
plain_text:      raw data, rendered via autoescape/text APIs
sanitized_html:  HTML processed by a sanitizer under an explicit policy
trusted_markup:  server-owned HTML or a tightly controlled wrapper
~~~

Never mark user data as trusted simply because it contains **`&lt;`** or was encoded once.

### 11.3. EJS, Razor, and React

Common examples:

~~~ejs
<p><%= displayName %></p>
~~~

In EJS, this interpolation emits escaped output. Raw-output variants need review when data is untrusted.

~~~razor
<p>@Model.DisplayName</p>
~~~

In ASP.NET Core Razor, string expressions are normally HTML-encoded; **`Html.Raw`** bypasses encoding and is unsuitable for untrusted text.

~~~jsx
function DisplayName({ name }) {
  return <span>{name}</span>;
}
~~~

React text interpolation does not parse strings as HTML. Raw HTML escape hatches like **`dangerouslySetInnerHTML`** require a sanitizer or trusted source. Vue **`v-html`**, bypass trust APIs in other UI frameworks, and server-side hydration follow the same principle.

**Never abuse "safe," "raw," or "unescaped" just to hide misrendered entity strings.** Fix where encoding occurs and how data is stored.

### 11.4. `SafeString` Is a Context-Specific Capability

A string wrapper marked **trusted HTML** causes renderers to skip encoding. It does not mean the string is safe inside JavaScript, URLs, CSS, SQL, or shells.

Best practices:

- Never let arbitrary code construct trusted wrappers;
- Create them only from controlled template sources or sanitizers;
- Restrict the wrapper's lifetime and scope;
- Never ship wrappers over JSON/queues expecting another consumer to preserve their semantics;
- Audit all **`markSafe`**, **`Html.Raw`**, and raw HTML props;
- Test cases where input is genuinely literal entity text.

## 12. Stored Data and Second-Order Double Encoding

### 12.1. Anti-Pattern: HTML-Encoding at Input

~~~text
User text:
  Tom & Jerry

Backend writes into database:
  Tom &amp; Jerry

Template autoescaping:
  Tom &amp;amp; Jerry

Browser UI:
  Tom &amp; Jerry
~~~

When the application stores **semantic text**, each consumer applies output encoding per sink:

~~~text
DB text -> HTML template autoescape
        -> JSON serializer
        -> CSV export policy
        -> search index text
        -> structured log string
~~~

An HTML entity is not a neutral data format across all consumers.

### 12.2. Never Blindly Decode All Legacy Records

Suppose two users submitted:

~~~text
User A entered literally: &lt;b&gt;
User B entered:           <b>
~~~

If a legacy backend HTML-encoded B's text before saving, the two records look identical in storage. Without provenance, you cannot safely deduce from a raw DB string which was a literal entity and which was pre-encoded.

Migrations must track provenance/versions, take backups, and test literal-entity cases. Never auto-decode "until no ampersand remains," and never assume decoded content is trusted HTML.

### 12.3. Data Stored in the DB Remains Untrusted Data

A user-controlled field saved a year ago can still flow through:

- An admin page using `innerHTML`;
- HTML emails;
- PDF reports;
- CSV/spreadsheets;
- Search-index snippets;
- Template engines;
- URL redirects;
- SQL/NoSQL query builders;
- LLM/RAG prompts;
- Object storage keys.

Enforce authorization/tenant isolation and per-interpreter protections at the **current point of use**, without relying on past storage or encoding.

### 12.4. Encoded Data and Checksums/Signatures

Some systems sign or hash raw bytes. Altering percent-encoding, HTML entities, newlines, or Unicode normalization can invalidate the digest/signature.

Never decode/re-encode a signed payload and verify against a different representation if the signing protocol specifies exact raw/canonical bytes. Define clearly:

- Does the signature cover raw bytes or a canonical representation?
- Which party performs canonicalization?
- Is any data re-encoded after signing?
- Does the consumer decode differently from the producer?
- Are tests covering representations with identical semantic values yet different bytes?

**Signature security depends on defining the exact signed byte sequence**, not "normalizing as many times as possible."

## 13. Normalization and Decoding at Gateways, Proxies, and Routers

### 13.1. Processing Layers Can Diverge

~~~mermaid
flowchart TD
    A["HTTP request target raw bytes"] --> B["CDN / WAF"]
    B --> C["Reverse proxy"]
    C --> D["Framework URL router"]
    D --> E["Application validation"]
    E --> F["Authorized resource lookup"]
    F --> G["Filesystem / DB / cache"]
    H["Each layer has different decode/canonicalize rules"] -.-> B
    H -.-> C
    H -.-> D
    I["After validation, never re-decode<br/>into a new resource identifier"] -.-> E
~~~

A WAF may inspect the raw string, a proxy normalize the path, a router decode path components, and the application call `decodeURIComponent` again. If each layer checks permissions on a different representation, the system can disagree on the real target resource.

### 13.2. Validation Should Bind to Data After Permitted Transport Decoding

Never base security validation on "the request target has no literal slash" if the backend later decodes encoded slashes into path-semantic slashes.

Conversely, there is no universal rule to **always decode every percent sequence *n* times**. For routes accepting semantic identifiers, you can:

- Allow only IDs matching a strict ASCII grammar, such as canonical UUIDs;
- Reject encoded separators when unneeded by protocol;
- Prevent downstream code from decoding or re-normalizing the identifier differently;
- Never pass raw path strings as filesystem targets;
- When real URL paths are needed, use tested router/URL APIs and path containment.

### 13.3. A Value May Remain Unchanged System-Wide

If a service accepts literal **`%2F`** as a product name, the percent sequence is genuine text. A "helpful URL-decode" helper in a business service could turn it into **`/`** without any contract permitting it. That is **data corruption** even without injection.

### 13.4. Cache Keys and Authorization Must Share Resource Identity

A request might be cached by raw path yet authorized by decoded path, or vice versa. If two representations target the same resource under different cache keys, cache collisions/poisoning or leaks can occur depending on topology.

Test:

- Raw paths;
- Single-encoded paths;
- Double-encoded paths;
- Case normalization;
- Trailing slashes/dots;
- Unicode normalization;
- Query parameter order;
- Duplicate query parameters.

**Invariant:** cache identity, resource authorization, and backend lookups must bind to the exact same semantic resource, not merely "similar-looking" strings.

### 13.5. Query Parameters and Repeated Decoding

URL query parsing normally returns decoded parameter values. If a service runs `decodeURIComponent` again on a value already decoded by the framework, the semantic string changes once more. If the contract embeds a nested encoded URL, parse that nested URL explicitly with a `URL` constructor and enforce open-redirect/SSRF policies instead of running a generic decode loop.

### 13.6. Error Handling for Malformed Percent Sequences

Invalid percent-encoding or byte sequences undecodable under the target charset require consistent policy: reject, keep literal, or raise an error matching the protocol and framework. Never "try multiple decoders until one succeeds" when making authorization decisions.

## 14. Common Mistakes in Microservices and Queues

### 14.1. JSON Does Not Require Pre-HTML-Escaping

When Service A sends:

~~~json
{
  "displayName": "Tom & Jerry"
}
~~~

to Service B via JSON, the JSON serializer handles JSON syntax escaping. Do not HTML-encode ampersands before sending. If Service B renders HTML, **B** applies HTML escaping at its output.

### 14.2. Schemas Should Define Representation

A field named **`encodedText`** without stating which context it is encoded for is an ambiguous contract. Better approach:

~~~text
displayName:
  semantic UTF-8 text
  never pre-HTML-encoded
  renderer encodes per output sink

downloadUrl:
  absolute or relative URL string after URL policy
  not HTML attribute source

sanitizedRichHtml:
  a sanitized HTML fragment under versioned sanitizer policy
  not accepted as arbitrary client data
~~~

Separate field names/types for **semantic data**, **trusted markup**, and **serialized HTML source** if the product genuinely stores the latter.

### 14.3. Queue Retries Can Encode Twice

A worker receives a message already holding an HTML-escaped string, re-runs an escape helper, and republishes the message. Across retries or consumer hops, entity nesting grows.

Requirements:

- Define message payloads as semantic values;
- Never mutate text fields with presentation encoders;
- Ensure idempotency so retries never alter data;
- Never try to detect "already escaped" via heuristic regex;
- Write tests covering A→B→C and retries;
- If format encoding is required, assign a schema/version and a single owning stage.

### 14.4. Log/SIEM Pipelines

A log formatter may JSON-escape text while a collector escapes further for an HTML viewer; those are separate layers and can both be right. Yet if the app pre-HTML-escapes log text, analysts reading JSON/plain-text logs see entities.

Never decode HTML entities inside a log viewer and insert the string into raw HTML. Use structured logs and text-safe rendering; avoid logging PII, secrets, or unnecessary full payloads.

### 14.5. CSV/Spreadsheets Do Not Use HTML Escaping

A text value **Tom & Jerry** exported to CSV does not turn **`&`** into **`&amp;`**. CSV has its own quoting rules, and spreadsheets have formula interpretation rules. If text starts with characters consumers might evaluate as formulas, enforce a **cell policy** suited to the real consumer; HTML escaping will not help.

### 14.6. Nested URLs Inside HTML Emails

HTML emails can hold tracking links wrapping nested target URLs:

~~~text
Original target URL
  -> encode as tracking URL query value
  -> construct final tracking URL
  -> HTML-attribute encode href in email source
~~~

These are multiple valid encoding layers. Still, the tracking/redirect service must validate redirect destinations, tenant ownership, and URL schemes; proper encoding does not grant open-redirect rights.

## 15. Controlling Length, Time, and Performance

Double encoding expands data size:

- **`&`** in HTML source expands to **`&amp;`**;
- `%` in URL encoding expands to **`%25`** on repeated encoding;
- A string encoded across multiple rounds grows with each round.

Systems must enforce:

- Input size limits;
- Maximum decode step count per contract (never unbounded decode loops);
- Maximum output bytes;
- Maximum URL/path length;
- Validation CPU/time budgets;
- Maximum nesting depth;
- Truncated logging/error responses;
- Queue/concurrency budgets;
- Controlled retention of raw and encoded forms.

**Never guess encoding depth by looping until the string stops changing.** A URL containing literal percent signs or valid entity text can break such heuristics and corrupt data.

## 16. Designing Test Oracles: Inspect Both Source and Semantic Value

Double encoding is easy to test poorly because multiple representations exist. A test checking only raw HTML source strings might fail when browsers display correctly, or pass when data becomes dangerous syntax after another decode step.

### 16.1. Three-Level Testing

**Level 1 — Data model:** Does the semantic value in the DTO/DB/message match what the user entered?

~~~text
Input semantic:      Tom & Jerry
Stored semantic:     Tom & Jerry
API JSON value:      Tom & Jerry
~~~

**Level 2 — Serialized source:** Is the string placed into HTML/URL/JS source properly escaped per that grammar?

~~~text
HTML source:        Tom &amp; Jerry
URL query value:    Tom%20%26%20Jerry
~~~

**Level 3 — Decoded/rendered behavior:** Does the browser/URL parser recover the exact semantic value without creating unintended code or markup?

~~~text
DOM textContent:       Tom & Jerry
URLSearchParams.get:   Tom & Jerry
DOM child element:     only elements created by the trusted template
~~~

Tests should clearly state **which level they assert**, never mixing raw source with rendered values.

### 16.2. Python Test for Single-Pass HTML Escaping

~~~python
import html

def render_html_text_source(value: str) -> str:
    return html.escape(value, quote=True)

def test_escape_once():
    raw = 'Tom & <Friends> "Team"'
    encoded = render_html_text_source(raw)

    assert encoded == (
        "Tom &amp; &lt;Friends&gt; &quot;Team&quot;"
    )

    # This is only a single HTML entity decode step.
    assert html.unescape(encoded) == raw

def test_double_escape_changes_ui_semantics():
    raw = "Tom & Jerry"
    once = render_html_text_source(raw)
    twice = render_html_text_source(once)

    assert once == "Tom &amp; Jerry"
    assert twice == "Tom &amp;amp; Jerry"

    # After parsing HTML source once,
    # displayed text no longer matches raw semantic text.
    assert html.unescape(twice) == once
~~~

**`html.unescape` in tests** approximates HTML character references here for illustration and does not replace browser integration tests for complex HTML parser states. Never take a single `html.unescape` pass as proof that every markup/sink is safe.

### 16.3. Browser Test with DOM Text Nodes

In an integration test with browser DOM:

~~~javascript
const sourceText = "<b>hello</b> & friends";
const el = document.createElement("div");

el.textContent = sourceText;

console.assert(el.textContent === sourceText);
console.assert(el.querySelector("b") === null);
~~~

This oracle verifies **data remains text and creates no elements from input**.

If code uses **`innerHTML`**, tests must make specific DOM assertions rather than checking string equality on untrusted HTML. For rich-text sanitizers, test allowed/disallowed tags/attributes and URL policy separately.

### 16.4. Node.js Test for Query Component Encoding

~~~javascript
const semanticValue = "Tom & Jerry";
const url = new URL("/search", "https://example.invalid");

url.searchParams.set("q", semanticValue);

console.assert(url.searchParams.get("q") === semanticValue);

// Catch bug of pre-encoding before URLSearchParams encodes again.
const bad = new URL("/search", "https://example.invalid");
bad.searchParams.set(
  "q",
  encodeURIComponent(semanticValue)
);

console.assert(
  bad.searchParams.get("q") !== semanticValue
);
~~~

This test proves the **semantic value** changes under redundant same-layer encoding. Exact serialized URL strings may vary across APIs on space encoding, so avoid hardcoding one representation when protocols allow equivalent forms.

### 16.5. HTML Attribute Source and DOM Value

Source:

~~~html
<a id="search"
   href="/search?q=Tom%20%26%20Jerry&amp;lang=vi">
  Search
</a>
~~~

In the browser:

~~~javascript
const anchor = document.getElementById("search");
const url = new URL(anchor.href);

console.assert(
  url.searchParams.get("q") === "Tom & Jerry"
);
console.assert(
  url.searchParams.get("lang") === "vi"
);
~~~

HTML attribute source containing **`&amp;`** is right; the URL API restores semantic query values. Never mistakenly assert that DOM `href` must contain literal **`&amp;`**.

### 16.6. Test That HTML Parsers Do Not Unescape Twice

Fixture:

~~~html
<div id="sample">&amp;lt;b&amp;gt;Hi&amp;lt;/b&amp;gt;</div>
~~~

After browser parsing:

~~~javascript
const el = document.getElementById("sample");

console.assert(
  el.textContent === "&lt;b&gt;Hi&lt;/b&gt;"
);
console.assert(el.querySelector("b") === null);
~~~

If an application calls another HTML decoder before assigning to `innerHTML`, **that is a new parse step** requiring separate testing and policy, not covered by asserting browsers do not parse entities repeatedly.

### 16.7. Script-Safe JSON Serialization Test

Tests for a helper embedding JSON into script source should use strings containing:

- Raw **`<`**, **`>`**, **`&`**;
- Quotes and backslashes;
- Newlines;
- Unicode and U+2028/U+2029;
- Strings shaped like closing script tags;
- JSON nesting and arrays.

Oracle:

~~~text
HTML source cannot let data close the script element.
DOM script block keeps the single expected boundary.
JSON.parse returns the exact semantic value.
No extra markup/executable script created outside trusted template.
CSP does not need weakening for data embedding.
~~~

Never test solely whether **`JSON.stringify` runs**, because that covers JSON syntax only, not the HTML script context.

### 16.8. Test URL Decode Contract with Percent Literals

Small fixture:

~~~text
Input semantic 1: /
Encoded once:     %2F
Encoded twice:    %252F

Input semantic 2: %2F (literal text)
Encoded once:     %252F
~~~

Two different semantic inputs can produce related representations across multiple decodes. Tests must confirm the router/decoder **knows when to stop** per protocol rather than inferring from whether `%` remains.

### 16.9. Proxy/Router Integration Test

In an isolated environment, route requests through the actual chain:

~~~text
CDN/test gateway
  -> reverse proxy
  -> application router
  -> authorization
  -> resource lookup
~~~

and capture values **at each layer** with controlled instrumentation (never logging secrets):

- Raw request target vs. parsed pathname;
- Final router path parameter;
- Authorized tenant/resource ID;
- Cache key used;
- Backend lookup identifier;
- HTTP status and side effects.

The oracle is **identical resource identity/scope** or policy-compliant rejection. Testing the controller directly cannot catch double decoding in a gateway.

### 16.10. Test When Input Genuinely Contains Literal Entities

A user may legitimately want to write literally:

~~~text
How to type &lt; in HTML?
~~~

If the UI renders **`<`** instead of literal **`&lt;`**, the application decoded out of contract. This test prevents the wrong workaround of calling **`html.unescape`** on all text to patch an earlier double-escaping bug.

### 16.11. Test Retries/Queues/DB Across Multiple Hops

~~~text
User text
  -> API
  -> DB
  -> event queue
  -> worker
  -> template
  -> HTML source
  -> browser
~~~

Seed a string containing **`&`**, **`<`**, literal entity **`&lt;`**, and literal percent **`%2F`**; verify the semantic value survives intact across API/DB/queue, is encoded only per output context, and does not accumulate extra entity layers on retries.

### 16.12. No Side Effects When Validation Fails

For path/URL/security validation, a rejected request with an encoded traversal representation must never proceed to:

- Access files outside root;
- Select another tenant's resource;
- Issue redirects outside allowlists;
- Write a cache key for another resource;
- Create unauthorized export files;
- Write decoded data into DB as commands/syntax.

Do not assert only 4xx status; verify outputs, DB/FS state, and audits if required by the threat model.

## 17. Double Encoding Test Matrix

This table serves as a reference suite. **Concrete expectations** must match each endpoint's contract; never claim all literal percent sequences must be rejected. All tests can use small fixtures in an owned environment.

| ID | Category | Fixture / Scenario | Expected Result |
| --- | --- | --- | --- |
| DE-01 | HTML text | Raw **Tom & Jerry** | HTML source escapes once |
| DE-02 | HTML text | Raw **`<b>hi</b>`** | Browser renders text, no `b` element created |
| DE-03 | HTML text | Raw literal entity **&lt;** | UI displays exact literal entered by user |
| DE-04 | HTML text | Backend pre-escapes, template autoescapes | Double escaping detected |
| DE-05 | HTML text | **&lt;** in HTML source | DOM text is `<`, no tag created |
| DE-06 | HTML text | **&amp;lt;** in HTML source | DOM text is literal `&lt;` |
| DE-07 | HTML text | Multiple ampersands and entity-like text | No arbitrary decoding |
| DE-08 | HTML attr | Quotes in `title` | Proper attribute encoding |
| DE-09 | HTML attr | Ampersand in `title` | DOM value matches semantic input |
| DE-10 | HTML attr | `setAttribute` with raw text | No pre-HTML-encoding |
| DE-11 | DOM | `textContent` with markup-like string | Creates no HTML elements |
| DE-12 | DOM | `innerHTML` receiving plain text | Flagged/blocked or sanitized |
| DE-13 | DOM | `innerHTML` receiving double-decoded value | Untrusted markup never parsed |
| DE-14 | DOM | Event-handler attribute from input | Never use text encoding instead of code policy |
| DE-15 | DOM | `srcdoc` from input | Separate HTML/sandbox policy |
| DE-16 | DOM | Data flowing through `outerHTML` | Never implicitly elevated to trusted |
| DE-17 | URL | Query value containing `&` | URL API preserves semantic value |
| DE-18 | URL | Query value containing `=` | Does not become parameter separator |
| DE-19 | URL | Query value containing `%` | Not decoded repeatedly |
| DE-20 | URL | Single-encoded `/` | Decoded per defined protocol |
| DE-21 | URL | Double-encoded `/` | Creates no resource ambiguity |
| DE-22 | URL | Literal text **%2F** | Preserved per endpoint contract |
| DE-23 | URL | `URLSearchParams` given raw text | No double encoding |
| DE-24 | URL | `URLSearchParams` given pre-encoded text | Test detects semantic mismatch |
| DE-25 | URL | Query value containing spaces | Browser/URL API round-trips cleanly |
| DE-26 | URL | Invalid percent sequence | Consistent protocol-defined behavior |
| DE-27 | URL | Unicode/non-ASCII query value | Accurate semantic round-trip |
| DE-28 | URL | Nested URL query parameter | Nested URL parsed once per layer |
| DE-29 | URL | `next` redirect target outside allowlist | Rejected even if multi-encoded |
| DE-30 | URL | Protocol-relative redirect URL | Enforces redirect policy |
| DE-31 | URL | Disallowed scheme | Rejected outside URL allowlist |
| DE-32 | URL | HTML `href` containing `&amp;` separator | DOM URL preserves `&` separator |
| DE-33 | URL | Semantic URL string HTML-encoded twice | Test detects broken `href` |
| DE-34 | URL | Raw URL string used as HTML attribute source | Proper attribute encoding |
| DE-35 | Path | Raw `..` parent segment | Rejected per path policy |
| DE-36 | Path | Percent-encoded parent segment | Does not bypass validator |
| DE-37 | Path | Double percent-encoded parent segment | Does not bypass via double decoding |
| DE-38 | Path | Encoded path separator | Does not alter path semantics off-contract |
| DE-39 | Path | Backslashes and platform differences | Platform-accurate path policy |
| DE-40 | Path | Encoded slash at CDN/backend | Same resource identity or rejected |
| DE-41 | Proxy | Gateway and backend normalize differently | Test catches differential |
| DE-42 | Proxy | Router decodes an extra time | Does not bypass authorization |
| DE-43 | Proxy | WAF checks raw, backend uses semantic | App-level validation protects |
| DE-44 | Cache | Raw/decoded paths yield two cache keys | No cross-scope leak |
| DE-45 | Cache | Different query parameter order | Consistent resource/cache auth |
| DE-46 | JS | `JSON.stringify` data embedded inline | HTML-script boundary protected |
| DE-47 | JS | Raw `<` inside serialized state | HTML parser cannot exit script |
| DE-48 | JS | Script closing-shaped text in data | Creates no extra script/markup |
| DE-49 | JS | Quotes/backslashes in serialized JSON | `JSON.parse` round-trips cleanly |
| DE-50 | JS | U+2028/U+2029 | Serialized per runtime policy |
| DE-51 | JS | `application/json` script data block | HTML-parser-safe source |
| DE-52 | JS | Parsed JSON data passed to `innerHTML` | Text/sanitizer policy enforced |
| DE-53 | JS | User text into JS source/template literal | Untrusted code never compiled |
| DE-54 | CSS | Enum-only theme color | Rejects arbitrary declarations |
| DE-55 | CSS | CSS URL outside allowlist | Rejected per asset/URL policy |
| DE-56 | CSS | CSS-escaped identifier escaped again | Does not alter selector semantics |
| DE-57 | Template | Jinja autoescape with raw text | Single layer of HTML encoding |
| DE-58 | Template | Jinja pre-escape + autoescape | Regression test catches double encoding |
| DE-59 | Template | Jinja `safe` on untrusted raw data | Bypass forbidden |
| DE-60 | Template | `Markup` wrapper on unsanitized data | Never elevates trust |
| DE-61 | Template | EJS escaped interpolation | Displays semantic text |
| DE-62 | Template | EJS raw interpolation from client | Rejected outside policy |
| DE-63 | Template | Razor string interpolation | Autoescapes per contract |
| DE-64 | Template | `Html.Raw` on user input | Forbidden |
| DE-65 | React | JSX string interpolation | Does not parse markup |
| DE-66 | React | `dangerouslySetInnerHTML` from input | Sanitization/trusted policy |
| DE-67 | Vue | `v-html` with user data | Sanitization/trusted policy |
| DE-68 | Storage | Raw semantic text stored in DB | No pre-HTML-encoding |
| DE-69 | Storage | DB containing literal entity text | No heuristic unescaping |
| DE-70 | Storage | Legacy pre-escaped record | Migration with provenance/rollback |
| DE-71 | Queue | Retrying same semantic payload | Encoding layers do not grow |
| DE-72 | Queue | Service A HTML-encodes before sending JSON | Test catches contract drift |
| DE-73 | Logging | JSON log then HTML log viewer | Two proper layers, no raw-HTML injection |
| DE-74 | Logging | Raw user value with CRLF | Structured logging, no event split |
| DE-75 | CSV | HTML entities in CSV output | Never use HTML encoding instead of CSV policy |
| DE-76 | CSV | Formula-like cell text | Spreadsheet-specific policy |
| DE-77 | Email | Tracking URL with nested URL | Percent+HTML encoding in right order |
| DE-78 | Signed data | Raw bytes vs. normalized bytes | Signature verified on exact representation |
| DE-79 | Auth | Encoded resource ID differs from decoded ID | Cannot cross principal/tenant scope |
| DE-80 | Auth | Redirect URL after multi-layer decode | Cannot bypass allowlist |
| DE-81 | Output | One response holding HTML and JSON | Each sink uses matching serializer |
| DE-82 | Output | HTML text value is literal `&amp;` | Not decoded into `&` erroneously |
| DE-83 | Output | Non-HTML PDF plain text | No unnecessary entities inserted |
| DE-84 | Resource | Very long percent-encoded string | Byte/time bounds enforced |
| DE-85 | Resource | Infinite decode loop | No unbounded loops |
| DE-86 | Resource | Repeated validation errors/encoded variants | Error logs bounded |
| DE-87 | CSP | Inline script hydration | CSP never weakened for data embedding |
| DE-88 | Sanitizer | Rich HTML needing tag allowlist | Sanitizer tested on URI/attr policy |
| DE-89 | Sanitizer | Sanitize then transform/decode further | Does not break sanitized output invariants |
| DE-90 | Unicode | NFC/NFD differences in identifiers | Consistent canonicalization contract |
| DE-91 | Search | Search index receiving HTML entity text | Does not corrupt semantic search values |
| DE-92 | Search | Search preview/snippet | Text-safe rendering/proper escaping |
| DE-93 | Support | Admin viewer rendering stored text | Never uses raw HTML because "internal" |
| DE-94 | DB | Stored filter used in SQL | Parameterization/grammar, no decode bypass |
| DE-95 | API | REST query values parsed by framework | No extra `decodeURIComponent` off-contract |
| DE-96 | API | Plain UUID resource identifier | Rejects encoded aliases if disallowed |
| DE-97 | Upgrade | Proxy/framework changes decode semantics | Regression PASS |
| DE-98 | Upgrade | Template engine changes autoescape settings | Regression PASS |
| DE-99 | Privacy | Audit raw/decoded representations | No secret/PII leakage |
| DE-100 | E2E | Browser + proxy + API + DB + render | Semantic value and permissions preserved |

### 17.1. Selecting Cases by Use Case

Not every product runs React, Jinja, CSS, PHP, CDN, and PostgreSQL simultaneously. Pick tests matching actual boundaries, while **never ignoring other consumers of an encoded value**. At minimum, a web API typically needs:

- HTML text/attribute tests;
- URL query encoding tests;
- Parser/validation/authorization consistency;
- Autoescaping regressions;
- DB semantic storage;
- API JSON round-trips;
- Browser DOM assertions.

### 17.2. Test Ordering Should Follow Real Data Flow

Do not just invoke isolated helpers. Chain:

~~~text
Input bytes
  -> middleware/router parsing
  -> DTO/service
  -> storage/queue
  -> renderer/source serializer
  -> browser/parser
  -> observable semantic value
~~~

At each boundary, inspect a bounded test-only representation (no real sensitive data). If two stages decode the same encoding unintentionally, tests should catch and pinpoint the offending step.

### 17.3. Seeing Multiple Entities in Source Is Not Proof Either Way

An HTML document containing **`&amp;`** is completely normal. The right questions are:

- Is data passed into the renderer semantic or pre-escaped?
- Does browser `textContent` restore the exact text?
- Can raw input create HTML nodes or JS code?
- Does an extra decode step occur after validation?
- Which grammar does each escaping layer protect?

**Never fix a double-encoding report by stripping a needed outer encoding layer.**

### 17.4. Do Not Abuse Canonicalization in Security Logging

Audits should record reason codes, request IDs, and routes; if raw/canonical representations are needed for investigation, store them separately in an access-controlled evidence store with proper retention. Avoid logging unbounded raw, multi-decoded, and HTML-rendered strings, which increase leakage and log-injection risk.

### 17.5. Monitoring Concrete Signals

Useful counters include:

~~~text
output_double_encoding_regression_total
url_decoding_policy_rejection_total
template_raw_output_usage_total
unsafe_dom_sink_finding_total
ambiguous_encoded_path_rejected_total
~~~

These are illustrative metric names, not a universal standard. Labels should use route/context/reason codes, never raw user values, encoded URLs, or PII causing high cardinality.

## 18. Common Mistakes

### "Encoding on input and again on output makes it twice as safe"

Incorrect. HTML-encoding before saving and HTML-encoding again on render usually shows literal entities in the UI. It also tempts another developer to enable raw HTML to fix display issues, losing XSS protection.

### "Seeing `&amp;lt;` in HTML source means there is XSS"

No. In an ordinary HTML text node, the parser decodes character references in a single pass; **`&amp;lt;`** renders literally as **`&lt;`**. XSS occurs only if there is an additional decode/HTML-parse step or another unsafe sink.

### "The HTML parser keeps decoding entities recursively"

No. Never assume automatic recursion in a single HTML text parse. Identify the exact decoder invoked at each step.

### "Just decode until no `%` or `&amp;` remains"

Wrong. Literal percent signs or entities can be legitimate user text. Decode loops alter semantics, bypass validation, or exhaust resources.

### "Data in the DB is clean and needs no checking on output"

No. Data can be decoded or interpreted in HTML, JavaScript, URLs, SQL, CSV, templates, or prompts. Stored data still needs output encoding/sanitization matching the sink.

### "One HTML escape helper works everywhere on the page"

No. HTML text, HTML attributes, HTML scripts, JavaScript strings, CSS, URL components, and `srcdoc` follow different grammars. Never use one generic encoder across all contexts.

### "Every percent-encoded string can safely be decoded one more time"

No. A value may hold literal **`%2F`**. Decode only per protocol contract at the designated layer.

### "The WAF/proxy already decoded and filtered it, so the backend can skip checking"

No. Proxies and backends may normalize differently. Applications must validate the final semantic identifier and use safe filesystem/query APIs.

### "If a URL contains `%252F`, it will definitely be interpreted as a slash"

Not necessarily. That happens only if the pipeline actually decodes percent-encoding twice. Test the topology rather than guessing.

### "URL-encoding once and then HTML-attribute-encoding is a double-encoding bug"

No. That can be two accurate encoding layers because URL components and HTML source are two separate grammars.

### "`URLSearchParams.set` needs `encodeURIComponent` first"

No. `URLSearchParams` already encodes query values on serialization. Pre-encoding causes double percent-encoding and corrupts the semantic value.

### "HTML source containing `&amp;` in `href` means the URL query is broken"

No. The HTML parser restores **`&amp;`** to **`&`** inside the DOM attribute. This is proper encoding for placing a URL with query separators into HTML source.

### "`setAttribute` requires passing HTML-escaped text"

No. `setAttribute` accepts semantic attribute values; pre-HTML-encoding corrupts the attribute value. Still, URL/event/CSS attributes require separate policies.

### "`textContent` decodes `&lt;` into `<`"

No. `textContent` accepts and stores a literal string; it does not parse HTML entities from input.

### "`JSON.stringify` is enough to embed any user value into an HTML script"

No. The HTML parser determines script boundaries before the JavaScript parser runs. HTML-script-safe JSON serialization or avoiding inline embedding is required.

### "`<script type=application/json>` is not an HTML parser context"

Incorrect. Its content does not run as JS, yet the closing script element is still matched by the HTML parser.

### "`Html.Raw`, Jinja `safe`, or `dangerouslySetInnerHTML` will fix double encoding"

They can disable/bypass escaping and open XSS risks. Use them only for trusted/sanitized HTML under explicit policy, never as a UX patch for mis-encoded semantic text.

### "React, Razor, or EJS is automatically safe in every prop and sink"

No. Text interpolation typically has safe handling, while raw HTML, URLs, CSS, script hydration, and special APIs require separate checks.

### "Once rich HTML is sanitized, any decoding/transform afterward is safe"

No. Any decode or re-parse after a sanitizer can alter markup/attribute semantics. Render sanitized output only through a defined, tested pipeline.

### "HTML escaping protects against SQL injection and path traversal"

No. SQL needs parameterization; paths need allowlists/normalization/containment; HTTP URLs need parsers/URL policies. HTML escaping fits none of those grammars.

### "Safety can be verified by comparing raw HTML source alone"

Insufficient. Compare **semantic text**, **serialized source**, and **DOM behavior**, since the same data can have multiple valid representations.

### "Renaming a field to `encodedText` is enough to document its representation"

No. Document encoding type, context, encoding level, decode/encode ownership, and consumer policy. A variable name never stops other services from encoding again.

### "A UI entity glitch is purely cosmetic"

It usually indicates a representation/contract bug. Workarounds like extra decoding or disabling autoescape can create security regressions. Trace the second encoding to its source instead of patching in the browser.

### "Signatures or caches aren't affected because the semantic value is the same"

Not guaranteed. Signatures may hash raw bytes; cache keys, WAFs, and authorization may evaluate canonical values. Disagreement across layers risks integrity bugs or data leaks.

## 19. Practical Scenarios and Architectural Decisions

### 19.1. Form Displaying a Name with an Ampersand

**Scenario:** User enters **Tom & Jerry**. Backend HTML-encodes it to **Tom &amp; Jerry** before writing to DB. Autoescaping template renders it.

**Observation:** UI shows **Tom &amp; Jerry** instead of the original name.

**Fix at the right boundary:** Keep semantic text in the data model; let the renderer autoescape once. For legacy records, run a migration with provenance rather than enabling raw HTML indiscriminately.

### 19.2. Search Containing Percent Signs

**Scenario:** Frontend calls `encodeURIComponent` on `searchTerm` before passing it to `URLSearchParams.set`.

**Observation:** Server receives literal percent sequences; search fails to match.

**Fix:** Pass semantic `searchTerm` to `URLSearchParams`; backend reads only the framework-parsed query value per contract. Test round-trips with `%`, `&`, slashes, spaces, and Unicode.

### 19.3. API Route Behind a Gateway with Two Decoders

**Scenario:** Gateway inspects the raw request target, framework decodes the path parameter, and service decodes again.

**Risk:** Resource ID can change after validation. If the path hits filesystem or authorization, impact goes beyond display bugs.

**Fix:** Define a canonical path contract, a single owning decode layer, and reject ambiguous forms where needed; authorize on the final semantic identifier and use safe filesystem APIs. Test the real gateway/router chain.

### 19.4. Internal Dashboard Rendering Stored Customer Notes

**Scenario:** Notes are stored as text. Dashboard uses `innerHTML` to preserve line breaks.

**Risk:** User-supplied text is parsed as markup; if notes contain entities, extra decoding or raw HTML can introduce second-order XSS.

**Fix:** Use `textContent` and CSS **`white-space: pre-wrap`** to preserve line breaks where appropriate. Rich HTML must go through a dedicated sanitizer/allowlist.

### 19.5. Email Tracking Link with Nested URL

**Scenario:** A destination URL with query params is embedded inside a tracking URL's parameter, which is then placed into an HTML email `href`.

**Distinction:** This legitimately requires multiple encoding layers. Build each URL using URL parser/query APIs, then attribute-encode the HTML source. Also enforce open-redirect protections and protect signed/tracking destinations.

### 19.6. Microservices A and B Disagree on Contract

**Scenario:** A sends HTML-escaped strings inside JSON; B assumes raw semantic text and encodes again on output.

**Fix:** Specify in the JSON contract that fields are semantic text, never presentation-encoded. Add consumer contract tests and migrate legacy data.

### 19.7. Log Viewer Displays Entities

**Scenario:** Application logs hold HTML entities because a frontend encoder was reused, and the log viewer HTML-escapes again.

**Fix:** Log privacy-checked structured semantic fields, and render text safely in the viewer; never decode and dump into raw HTML. Never put raw user fields in metric labels or event field names.

### 19.8. Hydration State in a Script Element

**Scenario:** Server renders JSON into an inline script from an object holding user text. JSON is valid, yet the HTML parser can match a script boundary in raw source.

**Fix:** Switch to a JSON API or a context-accurate framework hydration serializer. If embedding is required, use script-safe JSON encoding and test both HTML parser DOM structure and `JSON.parse` semantic round-trips; never relax CSP off-policy.

### 19.9. Search Index and Autocomplete Suggestions

**Scenario:** An index ingests pre-HTML-encoded data; search ranking, highlights, and suggestions operate on corrupted semantic values.

**Fix:** Index semantic text and encode per output sink. When highlighting adds markup, ensure the markup comes from trusted search component/server code and query snippets are escaped/sanitized properly.

### 19.10. Redirecting via User-Supplied `returnTo`

**Scenario:** Login flow accepts a `returnTo` URL. A helper decodes repeatedly to support legacy query strings.

**Risk:** URL validation may inspect one representation while the redirect emits another.

**Fix:** Parse the exact semantic destination, enforce relative/host/scheme policy after exact protocol decoding, and avoid decode loops. Test URL aliases, double encoding, and error paths.

## 20. Pull Request Review Checklist

### 20.1. Data Representation and Ownership

- [ ] Identified the semantic value of each field prior to encoding.
- [ ] Specified whether each DB/queue field is raw semantic text, HTML source, or a semantic URL value.
- [ ] Avoided storing pre-HTML-escaped text in the DB when only text is needed.
- [ ] Avoided heuristically decoding literal entities/percent sequences.
- [ ] Never marked user text as trusted HTML simply because it was encoded.
- [ ] Included type/schema/version metadata whenever sanitized HTML must be persisted.
- [ ] Never used **`safe`**, **`raw`**, or **`unescaped`** to mask double-encoding bugs.
- [ ] Verified retry/queue workers never add encoding layers per processing attempt.
- [ ] Planned legacy migrations with provenance, literal-entity tests, and rollback plans.

### 20.2. HTML, JS, CSS, and Templates

- [ ] Plain text renders via `textContent`/framework text bindings or HTML autoescaping.
- [ ] HTML text escaping runs only when generating HTML source, never prematurely.
- [ ] Quoted HTML attributes are encoded for attribute context.
- [ ] DOM `setAttribute` receives semantic values, not pre-HTML-encoded strings.
- [ ] `innerHTML`/`outerHTML` are never used with untrusted plain text.
- [ ] Rich HTML passes through a sanitizer with tag/attribute/URL-scheme allowlists.
- [ ] Event-handler attributes never receive untrusted code.
- [ ] `srcdoc`, CSS declarations, and URL attributes are reviewed separately.
- [ ] Script/hydration JSON includes HTML-script parser boundary protection.
- [ ] `JSON.stringify` alone is never treated as proof that inline scripts are safe.
- [ ] User text is never concatenated into JavaScript source/template literals.
- [ ] Template autoescaping is never disabled to patch double escaping.
- [ ] React/Vue/Razor/EJS/Jinja raw HTML APIs have explicit authorization paths.
- [ ] CSS values use CSSOM/allowlists wherever possible.
- [ ] CSP and Trusted Types are applied as defense in depth where appropriate.

### 20.3. URL, Proxy, and Decoding Boundaries

- [ ] Query params are encoded per component, never encoding entire URLs arbitrarily.
- [ ] Never call `encodeURIComponent` before `URLSearchParams.set` for the same value.
- [ ] URLs rendered in HTML attributes receive separate HTML attribute encoding.
- [ ] Two layers (URL percent + HTML attribute) are distinguished from same-context double encoding.
- [ ] URL scheme/host/path/destination policies are enforced separately.
- [ ] Redirect URLs stay within allowlists and prevent open redirects.
- [ ] Parsers decode only the exact number of layers defined by protocol.
- [ ] No decode loop runs "until no percent/entity remains."
- [ ] Invalid percent sequences have consistent handling.
- [ ] Path authorization binds to canonical semantic identity.
- [ ] Filesystem access uses safe path APIs without relying on proxy string filters.
- [ ] CDN/WAF/reverse proxy/router/backend are tested end-to-end.
- [ ] Cache keys and authorization share the same identity/scope.
- [ ] Literal percent text and encoded delimiters have regression tests.
- [ ] Unicode/case/path normalization differences are reviewed.

### 20.4. Downstream, Reliability, and Observability

- [ ] DB and search indexes store semantic data suited to the use case.
- [ ] JSON APIs use JSON serializers without pre-HTML-escaping.
- [ ] CSV/spreadsheets enforce formula policies without relying on HTML encoding.
- [ ] Logs use structured fields and text-safe viewers; no raw secrets logged.
- [ ] Signed payload validation uses exact raw/canonical bytes per protocol.
- [ ] Policies cap input/output size, time, and decode steps.
- [ ] Error messages never reflect raw payloads or decoded secrets.
- [ ] Metric labels exclude raw encoded paths/PII causing high cardinality.
- [ ] Authorization and tenant isolation hold even when content is encoded.
- [ ] Data from the DB remains treated as untrusted at every new interpreter.
- [ ] Source bytes, semantic values, and DOM behavior are tested separately.
- [ ] Browser integration tests verify HTML entity non-recursion.
- [ ] Gateway integration tests cover encoded/double-encoded routing.
- [ ] Tests cover retries, queues, and legacy stored entities.
- [ ] Regression suites run after template/URL/framework/proxy upgrades.
- [ ] Step 4 covers write/readback/status only; specialized Content QA runs in Step 6.

## 21. Self-Assessment Questions

**Question 1. What is double encoding?**

**Answer:** Usually applying the same encoding twice to a value already encoded for the same context. It can corrupt display or create inconsistent representations. Not every two-step encoding is a bug: if the two steps protect two different syntactic layers, that can be completely valid.

**Question 2. How do `&lt;` and `&amp;lt;` differ in HTML source?**

**Answer:** In an ordinary text node, the HTML parser turns **`&lt;`** into **`<`** as text. With **`&amp;lt;`**, it turns **`&amp;`** into **`&`**, leaving literal **`&lt;`** in the text node without re-parsing it into **`<`** or an HTML element.

**Question 3. What happens if `html.escape` runs twice on "Tom & Jerry"?**

**Answer:** The first pass yields **Tom &amp; Jerry**, and the second yields **Tom &amp;amp; Jerry**. When the HTML parser reads the source, the UI displays **Tom &amp; Jerry** instead of the original name.

**Question 4. Does a double HTML encoding bug automatically cause XSS?**

**Answer:** Not automatically. It usually corrupts displayed text; XSS risk arises if data is decoded/parsed again at an HTML-interpreting sink or if a developer disables escaping to hide the display symptom.

**Question 5. How do `%2F` and `%252F` differ?**

**Answer:** **`%2F`** is the percent-encoding of **`/`**. **`%252F`** is the encoding of the literal string **`%2F`**, because the percent sign was encoded as **`%25`**. Decoding once produces **`/`** and **`%2F`**, respectively.

**Question 6. Why must you not loop `decodeURIComponent` until no percent sign remains?**

**Answer:** Because literal percent sequences can be valid user data. Extra decoding alters the semantic value and can introduce path separators/operators after validation, causing bypasses or data corruption.

**Question 7. Is HTML attribute source containing `&amp;` inside `href` double encoding?**

**Answer:** Not necessarily. Ampersands separating query parameters in a URL must be HTML-attribute-encoded to **`&amp;`** when written in HTML source; URL query values may also be percent-encoded separately.

**Question 8. When using `URLSearchParams.set`, should you call `encodeURIComponent` on the value first?**

**Answer:** Normally no. `URLSearchParams` serializes query values with percent-encoding automatically. Pre-encoding encodes the percent sign a second time, changing the semantic value.

**Question 9. Why does `setAttribute("title", value)` not need HTML-escaping first?**

**Answer:** The DOM API accepts semantic attribute values, not HTML source strings. The browser handles serialization if needed. Still, URL, event-handler, and CSS attributes require separate controls.

**Question 10. When displaying plain user text, should you pick `innerHTML` or `textContent`?**

**Answer:** Pick **`textContent`**, because it creates a text node without parsing the user string as markup.

**Question 11. Does the browser automatically HTML-decode a string passed to `textContent`?**

**Answer:** No. If input is literal **`&lt;`**, `textContent` renders **`&lt;`**. Never switch to `innerHTML` just to decode a field, as that changes the trust boundary.

**Question 12. Why is `JSON.stringify` alone unsafe for embedding user data into an inline script?**

**Answer:** Because the HTML parser handles script element boundaries before the JavaScript engine parses the JSON/JS source. Data must be safe for the HTML-script context, or moved to a separate JSON API.

**Question 13. Does an `application/json` script block bypass the HTML parser?**

**Answer:** No. The block is not executed as JS, yet the HTML parser still matches the closing script tag. HTML-script-safe serialization is required when embedding untrusted data into the source.

**Question 14. Does HTML escaping make an `href` URL safe?**

**Answer:** It protects HTML attribute structure, yet never validates URL scheme, host, redirect target, or authorization. Those policies must be enforced before rendering.

**Question 15. Why is stored data not automatically trusted?**

**Answer:** Stored data can be read back and passed into SQL, templates, HTML, JS, CSV, URLs, or prompts. At each interpreter, data must be protected per the current context and permissions.

**Question 16. Why should text not be pre-HTML-encoded before saving to the DB?**

**Answer:** It mixes presentation format with the data model, causing JSON/search/CSV consumers to receive corrupted strings and template autoescaping to emit double encoding. Store semantic text and encode at the sink.

**Question 17. Can you automatically decode all legacy data just because many `&amp;` strings appear?**

**Answer:** No. Users may have genuinely entered literal entity text. Without provenance, heuristic decoding can corrupt data or produce live markup during an unsafe render. Plan a verified migration.

**Question 18. What bugs can double decoding in a gateway cause?**

**Answer:** If gateway, router, and backend validate or authorize on a different representation than the filesystem, query, or cache uses, path/identifier ambiguity, traversal, or cross-scope access can occur depending on the pipeline. Not every deployment decodes twice.

**Question 19. If a WAF filters URLs, can application path validation be skipped?**

**Answer:** No. The WAF and backend may decode/normalize differently. The application must validate the final semantic identifier and use safe filesystem/parameterized query APIs.

**Question 20. When are two layers of encoding right?**

**Answer:** When data spans two nested languages. For example, URL-encoding a query value and then HTML-attribute-encoding the URL when placing it in an `href` inside HTML source.

**Question 21. Why is HTML escaping insufficient against stored SQL injection?**

**Answer:** SQL grammar differs from HTML. When a stored string enters SQL, it must be a bound parameter or go through a typed query/identifier allowlist, never HTML-escaped text inside SQL syntax.

**Question 22. How should rich HTML and plain text be treated differently?**

**Answer:** Plain text renders via autoescape/`textContent`. Rich HTML renders only after a reviewed sanitizer policy; never use a raw HTML sink for plain text or decode arbitrarily after sanitization.

**Question 23. What must double-encoding tests measure?**

**Answer:** Verify semantic input/DB values, serialized output source, browser DOM values/structure, URL parser outputs, and proxy/backend boundaries where relevant. Inspecting raw source alone is insufficient.

**Question 24. Why do signed bytes vs. canonicalized bytes matter?**

**Answer:** Signatures normally bind to a specific byte representation. If producer and consumer encode/normalize differently, verification can fail or resource identities diverge. Follow an explicit canonicalization/signing protocol.

**Question 25. What should a good code review ask first when spotting nested HTML entities?**

**Answer:** What was the original semantic value? Where and by whom was it HTML-encoded? Did the template encode it again? What text does the browser display? Did anyone enable raw HTML or decode after validation to patch display?

**Question 26. Why is encoding twice not "defense in depth"?**

**Answer:** Defense in depth layers **distinct** controls across boundaries: validation, authorization, parameterization, output encoding, and resource limits. Repeating the same grammar's encoding does not replace those controls.

**Question 27. Should text be HTML-encoded before sending a JSON API response to protect the frontend?**

**Answer:** Not by default. JSON APIs should return semantic values via a JSON serializer; the frontend chooses safe sinks like `textContent` or framework text bindings. If the server embeds JSON directly in HTML source, that is a separate context with its own rules.

**Question 28. Why does cache identity matter when a URL has multiple representations?**

**Answer:** If cache keys use raw paths while authorization/backend lookups use decoded paths, requests may map inconsistently to the same or different resources. Unify canonical identity and tenant scope.

**Question 29. When should you sanitize instead of encode?**

**Answer:** When business requirements intentionally permit a subset of HTML markup such as bold, links, or lists. A sanitizer decides which tags/attributes/URLs remain; an encoder turns markup into text. The two do not replace each other.

**Question 30. What is the overarching principle for preventing double encoding and decoding bypasses?**

**Answer:** Keep semantic data and trust provenance clear; define which parser/serializer owns each layer; decode strictly per contract without decode loops; validate and authorize on the final used value; encode for the current sink; and test end-to-end across both source and semantic output.

## Conclusion

**Double encoding is not merely about HTML entities showing up literally on screen.** It reflects components across a system failing to agree on whether a string is **semantic data**, a **serialized URL**, **HTML source**, **script data**, or **trusted markup**. Encoding twice in the same grammar corrupts data; decoding too many times across boundaries can turn a validated value into navigation syntax or unintended markup.

Keep the two cases clear: **same-layer double encoding is usually a bug**, whereas **encoding across nested syntactic layers**—like URL query component then HTML attribute—is accurate behavior. Persist semantic data wherever possible, use framework autoescaping/text APIs at the right sink, never toggle on raw HTML to mask errors, never loop percent/entity decoding, and keep authorization/identifier semantics consistent across proxies, services, caches, databases, and browsers.

A system stands on firmer ground when tests prove **original values are preserved, data never becomes code at the final interpreter, no extra decode happens after security checks, and resource access cannot be shifted by equivalent encoded spellings**. That is the role of context-aware output encoding inside a layered injection-prevention strategy.
