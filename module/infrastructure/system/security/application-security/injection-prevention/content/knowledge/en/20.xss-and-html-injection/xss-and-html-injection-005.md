# Attribute context encoding: properly encoding HTML attribute values to prevent XSS

## 1. Why are HTML attributes a distinct security boundary?

In HTML, data can appear in **element content** or in an **attribute value**. These two positions do not share the same parsing rules. For example:

~~~html
<p>Display name</p>
<input type="text" value="Display name">
~~~

In the `p` tag, data sits in the **HTML text context**. In the `input` tag, data sits in the **HTML attribute value context**—specifically the value of the `value` attribute, enclosed in double quotes. If an application places untrusted data into this position via raw string concatenation, the sender can cause the HTML parser to misread where the attribute ends or create additional HTML structure the application never intended.

**Attribute context encoding** is the representation of characters significant to HTML attribute syntax in a safe form, keeping user-supplied values **inside an attribute predetermined by the application**. The standard practice is to **enclose attribute values in quotes** and use **HTML attribute escaping/encoding** provided by a library or template engine.

Illustrative example:

~~~python
# UNSAFE: user_name goes directly into HTML source.
html = '<input type="text" value="' + user_name + '">'
~~~

For inputs containing only ordinary text, the result looks fine. However, when the string contains double quotes or HTML symbols, the concatenated HTML can be interpreted by the parser as unintended attributes or elements.

In the lesson **“Attribute context encoding”** under the **“XSS and HTML injection”** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, the focus is keeping untrusted data in the role of an **attribute value**, preventing it from becoming **HTML syntax or syntax in sublanguages nested inside attributes**.

The module covers SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection, with a common principle: **untrusted data must not be interpreted as commands, queries, code, or authoritative instructions**. An HTML attribute is a sink requiring **context-appropriate output encoding**, distinct from SQL parameter binding or shell argument arrays.

### Learning goals

1. Distinguish HTML text context, quoted/unquoted attribute values, and **nested contexts** such as URL, JavaScript, and CSS.
2. Understand how quotes, `&`, and special characters affect the HTML parser.
3. Use proper **attribute encoding** when generating HTML via a template engine or dedicated API.
4. Know why you must avoid unquoted attributes or letting users choose attribute names.
5. Distinguish **HTML attribute escaping** from **URL validation**, JavaScript escaping, CSS policy, and HTML sanitization.
6. Apply safely in Jinja2/Flask, Java, DOM APIs, and frontend frameworks.
7. Write tests proving input creates no extra attributes, elements, or unintended behavior.

## 2. How does the HTML parser understand attributes?

An element can consist of a **tag name**, **attribute names**, and **attribute values**:

~~~html
<input
  id="customer-name"
  type="text"
  value="Alice Nguyen"
  aria-label="Customer name"
>
~~~

Here, `id`, `type`, `value`, and `aria-label` are attribute names defined by code. `Alice Nguyen` and `Customer name` are **values**. External input should only fill value positions controlled by the application.

HTML can represent attributes in several forms:

~~~html
<div title="Double-quoted value">...</div>
<div title='Single-quoted value'>...</div>
<div title=an_unquoted_value>...</div>
~~~

For security, **prefer always placing dynamic values in quotes**. Unquoted values have more characters to guard against, including whitespace and certain special symbols; placing a user-controlled value in an unquoted position makes code hard to verify and error-prone.

### 2.1. Three scenarios when placing the same string into HTML

| Position | Pattern | Issue to control |
| --- | --- | --- |
| HTML text | `<span>DATA</span>` | Data does not create unintended tags/markup |
| Quoted attribute | `<input value="DATA">` | Data does not terminate quotes or create new attributes |
| Unquoted attribute | `<input value=DATA>` | Whitespace, quotes, and many characters can shift token boundaries |

Beyond these three scenarios lie **subcontexts**: `href` values are URLs, `style` is CSS, `onclick` is JavaScript code, and `srcdoc` is HTML of another document. For these, HTML attribute encoding is **necessary but insufficient**—or not even the right approach to permit arbitrary content.

### 2.2. Flow diagram from input to browser

~~~mermaid
flowchart TD
    A["Untrusted data<br/>request / database / webhook"] --> B["Permission check + schema validation"]
    B --> C{"Where is data placed?"}
    C --> D["Text / attribute value<br/>bound by framework"]
    C --> E["Concatenated raw into HTML source"]
    D --> F["Context-specific encoding"]
    E --> G["HTML parser may misinterpret<br/>as syntax"]
    F --> H["HTML parser"]
    G --> H
    H --> I{"Does attribute have a sub-interpreter?"}
    I -->|No| J["Data value"]
    I -->|URL| K["URL policy + URL parser"]
    I -->|JavaScript / CSS / srcdoc| L["Do not accept raw code;<br/>use restricted API/DSL"]
~~~

**Decision point:** the data's position in output must be determined **before selecting an encoder**. An HTML escaping function applied indiscriminately to every case does not substitute for identifying the sink.

## 3. Bug example: data terminating an attribute early

Suppose an application builds HTML via string concatenation:

~~~python
def render_search_box_unsafe(query: str) -> str:
    return '<input name="q" value="' + query + '">'
~~~

If a user enters:

~~~text
" data-preview="enabled
~~~

The generated HTML becomes:

~~~html
<input name="q" value="" data-preview="enabled">
~~~

The program's author intended to create `name` and `value`, yet the parser can receive an additional `data-preview` attribute. This is a **non-destructive HTML structural modification** example illustrating *attribute breakout*. In real situations, creating an unintended attribute or structure can open paths to HTML injection/XSS depending on the tag, attribute, browser, and system policies.

**The root cause is not that the user entered a “bad” character, but that the application placed the string into HTML source without encoding for the attribute context.**

### 3.1. Using an encoder instead of raw concatenation

Python provides `html.escape` with parameter `quote=True` to handle a key set of characters when generating HTML:

~~~python
from html import escape

def render_search_box(query: str) -> str:
    if type(query) is not str or len(query) > 200:
        raise ValueError("Invalid query")

    safe_value = escape(query, quote=True)
    return '<input name="q" value="' + safe_value + '">'
~~~

With the input above, the value source takes the form:

~~~html
<input name="q" value="&quot; data-preview=&quot;enabled">
~~~

The HTML parser understands the entire encoded segment as **one `value` value**. No new `data-preview` attribute is created by the input.

**Note:** the example above is for learning purposes when producing a simple HTML fragment. In real applications, a **template engine with context-aware autoescaping** or DOM/framework binding is usually easier to maintain and less error-prone than manually concatenating HTML even when calling `html.escape`.

## 4. Characters requiring encoding in quoted attributes

In HTML attribute value context, syntactically significant characters and entity reference characters must be handled per HTML rules.

| Data character | Common HTML entity form | Reason |
| --- | --- | --- |
| `&` | `&amp;` | Prevents data from being read as a character reference; preserves literal value |
| `<` | `&lt;` | Avoids markup-opening symbol and supports safe serialization |
| `>` | `&gt;` | Avoids markup-closing symbol in HTML source |
| `"` | `&quot;` | Does not terminate values wrapped in double quotes |
| `'` | `&#x27;` or `&#39;` | Does not terminate values wrapped in single quotes |

These are common reference forms; **there is no requirement to use one exact entity spelling**. Libraries may use equivalent numeric character references. Do not write a string of `replace(...)` calls yourself; use a proven **HTML attribute encoder**.

### 4.1. Do both quote types always need encoding?

If a value is wrapped in **double quotes**, the double quote is the character that directly terminates the attribute value; the single quote has no equivalent role in that exact context. When wrapped in **single quotes**, the reverse applies. Many common encoders encode **both quote types** to work reliably with quoted attributes. This is a good practical choice.

However, **having an encoder that encodes quotes does not mean you may omit quotes around attributes**. Unquoted values have different delimiter rules and should be avoided completely for dynamic data.

### 4.2. Do not encode special characters by guesswork

Example:

~~~python
# Do not build an ad-hoc contextless encoder.
safe = user_input.replace('"', "&quot;")
~~~

This snippet misses `&`, single quotes, and other encoding cases; it easily leads to double-encoding bugs or missing encoding when code is reused in another context.

**Do not use HTML escaping to sanitize CSS, JavaScript, URL schemes, or template expression source.** A value can be properly encoded at the HTML layer yet remain dangerous when evaluated by an inner nested parser.

## 5. Always quote dynamic attribute values

Compare two patterns:

~~~html
<!-- DISCOURAGED: unquoted dynamic attribute value -->
<input value={{ user_name }}>

<!-- RECOMMENDED: quoted dynamic attribute value -->
<input value="{{ user_name }}">
~~~

The example assumes a template engine with HTML autoescaping enabled and `user_name` passed as a context variable, not user-written template source.

In the unquoted version, if `user_name` contains spaces, the parser can read the following part as a new attribute token if escaping is insufficient for unquoted contexts. **Quoting makes boundaries explicit and simplifies encoding rules**.

### 5.1. Common mistake when switching HTML style

A team might use the same variable in two templates:

~~~html
<input title="{{ note }}">
<input title={{ note }}>
~~~

Even though both look similar, **do not carry over safety conclusions from the first to assume the second is right**. For dynamic data, the review rule is: **quotes + attribute-context encoder**, not luck with the current input sample.

### 5.2. Boolean attributes are not arbitrary “true/false” strings

Certain HTML attributes such as `disabled`, `checked`, and `required` act as **presence-based booleans**. Generating markup like `disabled="false"` can still cause the element **to be disabled** because the attribute is present.

Do not create such attributes via arbitrary string interpolation:

~~~html
<!-- May not mean what the author thinks -->
<button disabled="{{ user_flag }}">Save</button>
~~~

Instead, use server-controlled template conditions or framework DOM property bindings:

~~~javascript
button.disabled = Boolean(isDisabledByTrustedPolicy);
~~~

`isDisabledByTrustedPolicy` must be the result of server/application-verified logic; toggling UI enable/disable states does not replace API authorization.

## 6. HTML attribute encoding differs from HTML text encoding

When data sits in body text:

~~~html
<p>{{ display_name }}</p>
~~~

the main goal is stopping text from becoming markup. When data sits in an attribute:

~~~html
<input aria-label="{{ display_name }}">
~~~

the goal also includes **preserving the boundary of a single attribute value**. In many template engines, HTML autoescape for both text and quoted attribute values typically handles common special characters. Still, choosing dedicated encoder APIs remains vital in libraries that separate contexts.

| Where data is used | Appropriate mechanism |
| --- | --- |
| HTML text node | HTML text encoding / safe text binding |
| HTML quoted attribute value | HTML attribute encoding / quoted attribute binding |
| HTML attribute name | Choose **literal/allowlisted name**; do not treat as a value to escape arbitrarily |
| URL in `href` | URL construction + scheme/host policy **and** HTML attr binding |
| JavaScript in event attribute | Do not put raw input in JS source; use event listeners and data APIs |
| CSS in `style` | Use classes/presets or CSS property binding with type/value restrictions |
| HTML in `srcdoc` | Do not allow arbitrary raw HTML; separate HTML document sink |
| Template source | Keep source trusted; pass input through render variables |

**Do not rely on the name “HTML escape” to infer safety everywhere.** Verify that the library/framework genuinely supports quoted attribute contexts and has no option disabling escaping.

## 7. How does the browser decode HTML entities?

Safe HTML source might look like:

~~~html
<input value="&quot; data-preview=&quot;enabled">
~~~

When the browser parses it, it **decodes character references inside the attribute value**. The parsed DOM value is:

~~~text
" data-preview="enabled
~~~

This **does not mean encoding failed**. The HTML tokenizer already determined that the decoded characters lie **within the current attribute value**, not as delimiters outside the attribute. Quotes produced when decoding entities **are not reused by the parser to close the attribute** in the same tokenization pass.

### 7.1. Do not double-decode and concatenate back into HTML

A pipeline becomes dangerous if:

1. Data is HTML-encoded before output.
2. A helper or browser script reads the decoded value.
3. Code concatenates that value into a new HTML source string.
4. `innerHTML` or another HTML parser parses the source again.

Example:

~~~javascript
const original = input.getAttribute("value");

// ANTI-PATTERN: putting the decoded value into new HTML source.
preview.innerHTML = '<input value="' + original + '">';
~~~

Instead, assign data via DOM properties:

~~~javascript
const field = document.createElement("input");
field.type = "text";
field.value = original;
preview.replaceChildren(field);
~~~

**Every time data enters a new parser is a new trust boundary.** Do not keep a mindset of “escaped once so safe forever.”

### 7.2. Why must `&` be encoded?

If the original input contains the literal six-character string `&quot;` and the application wants to **display that exact string**, `&` must be encoded as `&amp;` in HTML source. Otherwise, the browser will interpret `&quot;` as a character reference and display a quote mark instead of the original six data characters.

What matters is **preserving the data value**, not merely preventing structural breaks.

## 8. Python/Jinja2: attribute binding with autoescape

In Jinja2, a common safe approach keeps template source controlled by code, passes user values into the **render context**, and enables HTML autoescape:

~~~python
from jinja2 import DictLoader, Environment, select_autoescape

TEMPLATES = {
    "profile.html": """
        <label for="display-name">Display name</label>
        <input
            id="display-name"
            type="text"
            name="display_name"
            value="{{ display_name }}"
            aria-label="{{ label }}"
        >
    """,
}

env = Environment(
    loader=DictLoader(TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
)

def render_profile(display_name: str, label: str) -> str:
    if type(display_name) is not str or len(display_name) > 120:
        raise ValueError("Invalid display name")
    if type(label) is not str or len(label) > 200:
        raise ValueError("Invalid label")

    return env.get_template("profile.html").render(
        display_name=display_name,
        label=label,
    )
~~~

**Why is this safer than raw concatenation?**

- `value` and `aria-label` are fixed attribute names.
- Quotes enclosing values are written **in the template source**.
- Autoescape processes data before generating HTML output.
- User strings with quotes, `<`, or `&` remain **values**.
- User content is never compiled as template source in a subsequent step.

### 8.1. Ways protection is accidentally disabled in Jinja

~~~html
<!-- DISCOURAGED with untrusted input: skips escaping -->
<input value="{{ display_name | safe }}">
~~~

And:

~~~python
from markupsafe import Markup

# DISCOURAGED: marking raw input as trusted HTML.
trusted = Markup(user_input)
~~~

The `safe` filter or `Markup(...)` is appropriate only when the value is genuinely **HTML with verified provenance and policy-compliant sanitization**. Do not use them to “fix” quotes appearing as entities in HTML source: the browser decodes entities properly when reading the value.

### 8.2. Flask render_template and render_template_string

With Flask, the common pattern:

~~~python
from flask import render_template, request

@app.get("/profile")
def profile():
    display_name = request.args.get("name", "")
    return render_template(
        "profile.html",
        display_name=display_name,
        label="Display name",
    )
~~~

Template names should be chosen by the server, template files reside in trusted sources, and variables pass through the context. `render_template_string` **is not automatically dangerous** when the source is a trusted literal; SSTI risk arises if user content becomes parsed source. That is a **separate vulnerability class** alongside HTML attribute injection.

## 9. Java: using an encoder for HTML attributes

In Java applications generating HTML in code, use a context-specific encoder such as the **OWASP Java Encoder** library with `Encode.forHtmlAttribute(...)` (declaring the appropriate project dependency).

~~~java
import org.owasp.encoder.Encode;

public final class ProfileHtml {
    public static String input(String displayName) {
        if (displayName == null || displayName.length() > 120) {
            throw new IllegalArgumentException("Invalid name");
        }

        return "<input type=\"text\" name=\"display_name\" value=\""
            + Encode.forHtmlAttribute(displayName)
            + "\">";
    }
}
~~~

**Meaning of `Encode.forHtmlAttribute`:** encodes a string as the **value of an HTML attribute**, not as an arbitrary attribute name or semantics. The `value` name and tag structure must still be controlled by code.

Even with an encoder, concatenating large HTML fragments directly is hard to review; for full views, a properly configured autoescaping template engine or DOM/component framework is better.

### 9.1. Do not mix encoders across contexts

- An HTML attribute encoder is not an encoder for **JavaScript source**.
- URL encoding is only for **URL components** per URL rules; it does not replace HTML attribute encoding when a URL is put into HTML source.
- XML escaping and HTML5 parsing do not share every detail; pick the API matching the output format.
- CSV escaping does not replace HTML escaping, even for a field originating from CSV.
- SQL parameter binding does not prevent XSS when DB content is placed into HTML.

If an encoded value is later moved by the application to another sink (HTML text, JS code, CSS, or JSON), **keep the original data as data** and apply the mechanism for the new sink rather than copying an entity-encoded string as a global “safe string.”

## 10. JavaScript DOM: avoid building markup strings

When building UI in the browser, the more reliable approach is using DOM APIs for fixed attributes and text:

~~~javascript
function makeProfileInput(userName) {
  if (typeof userName !== "string" || userName.length > 120) {
    throw new Error("Invalid username");
  }

  const input = document.createElement("input");
  input.type = "text";
  input.name = "display_name";
  input.value = userName;
  input.setAttribute("aria-label", "Display name");

  return input;
}
~~~

Here `input.value = userName` sets the value via property API, avoiding forcing the browser to parse an HTML string as source. Quotes inside `userName` are simply input data.

Compare:

~~~javascript
// UNSAFE: dynamic HTML source with raw attribute value.
container.innerHTML =
  '<input name="display_name" value="' + userName + '">';

// RECOMMENDED: create element and assign data via DOM API.
const field = document.createElement("input");
field.name = "display_name";
field.value = userName;
container.replaceChildren(field);
~~~

### 10.1. Is setAttribute always safe?

**No.** `setAttribute("title", userText)` puts text into a text-semantic attribute and normally bypasses the HTML markup parser. Yet `setAttribute("onclick", userCode)` places the value into an **event-handler code context**, where the browser can evaluate it as JavaScript. Similarly, `setAttribute("href", rawUrl)` does not validate the URL scheme, and `setAttribute("style", rawCss)` hands data to the CSS parser.

DOM APIs eliminate the **HTML serialization/parsing** step, but do not automatically disable **attribute sub-interpreters**.

### 10.2. Keep attribute names fixed

Avoid:

~~~javascript
// DISCOURAGED: attribute name comes directly from user input.
element.setAttribute(requestedAttribute, userValue);
~~~

Instead, permit only **product-appropriate literal attributes**:

~~~javascript
const ALLOWED_TEXT_ATTRIBUTES = new Set([
  "title",
  "aria-label",
  "data-note",
]);

function setAllowedTextAttribute(element, name, value) {
  if (!ALLOWED_TEXT_ATTRIBUTES.has(name)) {
    throw new Error("Unsupported attribute");
  }
  if (typeof value !== "string" || value.length > 500) {
    throw new Error("Invalid value");
  }
  element.setAttribute(name, value);
}
~~~

This list includes attributes with relatively text-appropriate semantics for an **illustrative scenario**. Production code must evaluate each tag, role, privacy aspect, and downstream use.

## 11. React, Vue, and framework bindings

Modern UI frameworks normally provide **data binding** to assign text and attributes without concatenating HTML strings manually. React JSX example:

~~~jsx
function ProfileField({ displayName, description }) {
  return (
    <input
      type="text"
      name="display_name"
      value={displayName}
      title={description}
      readOnly
    />
  );
}
~~~

When `displayName`/`description` are ordinary strings, React uses the framework's rendering/binding mechanism instead of requiring raw text insertion into HTML source. This reduces **attribute breakout** risks. Still, frameworks do not enforce user permissions or policies for attributes with special semantics.

Vue:

~~~html
<template>
  <input
    type="text"
    :value="displayName"
    :title="description"
    readonly
  >
</template>
~~~

This binds **fixed attribute names**. In Vue, avoid using `v-html` to insert external HTML into the DOM without an appropriate sanitization policy. Likewise, React's `dangerouslySetInnerHTML` requires separate evaluation.

### 11.1. URLs still need policy

~~~jsx
// Insufficient if rawUrl is externally controlled.
<a href={rawUrl}>Open link</a>
~~~

Binding `href` through JSX does not prove the URL scheme/host is trusted. Apply an appropriate **URL policy** before setting the value; while frameworks have version-specific warnings/restrictions, do not rely solely on defaults if the app permits external URL navigation.

### 11.2. Do not put external text into event-handler source

~~~jsx
// RECOMMENDED: handler is trusted code; value is data.
<button onClick={() => openAuthorizedDocument(documentId)}>
  Open document
</button>
~~~

`openAuthorizedDocument` must still verify document permissions on the backend. Framework binding does not replace API authorization. Never turn a client-received string into JavaScript handler source.

## 12. URL attributes: encoding does not replace URL checks

Values of `href`, `src`, `action`, `formaction`, and other URL-valued attributes sit inside an **HTML attribute** while also being interpreted by the browser as **URLs** or resources.

Example:

~~~html
<a href="{{ destination }}">View document</a>
~~~

If the template engine autoescapes, quotes and `&` will not break out of the HTML attribute. However, a **URL validly encoded in HTML can still carry a disallowed scheme or destination**.

### 12.1. Two independent control steps

1. **Construct and validate the URL:** scheme, origin/host, path, redirects, userinfo, and other constraints matching the purpose.
2. **Place the URL into a quoted HTML attribute** using an appropriate template engine/DOM property/attribute encoder.

Example building a link with a **server-defined internal path**:

~~~python
from urllib.parse import urlencode

def product_link(product_id: str) -> str:
    if type(product_id) is not str or not product_id.isascii():
        raise ValueError("Invalid product ID")
    if not (1 <= len(product_id) <= 64) or not product_id.isalnum():
        raise ValueError("Invalid product ID")

    # Fixed path; data goes solely into URL-encoded query parameter.
    return "/products/view?" + urlencode({"id": product_id})
~~~

Then, in Jinja2:

~~~html
<a href="{{ product_url }}">View product</a>
~~~

`urlencode` protects the **URL query component**, while HTML autoescape protects the **HTML attribute context**. If `product_url` were built from arbitrary raw input rather than a server-controlled URL builder, a policy blocking dangerous URLs would be required.

### 12.2. Do not merely check if the string starts with "http"

Checks like `rawUrl.startswith("http")` or substring `"example.org" in rawUrl` are error-prone. URL parsers have rules for schemes, hosts, slashes, encodings, userinfo, and redirects. When permitting external links, use a standard URL library and **allowlist schemes like `https` along with exact purpose-matched hosts/origins**; also evaluate redirects and resource loading policies.

A narrow example policy for external links (illustrative only, not a universal URL verifier):

~~~python
from urllib.parse import urlsplit

ALLOWED_HOSTS = frozenset({"docs.example.org"})

def validate_external_link(raw: str) -> str:
    if type(raw) is not str or len(raw) > 2048:
        raise ValueError("Invalid URL")
    if any(ord(c) < 0x20 or ord(c) == 0x7f for c in raw):
        raise ValueError("Control characters are not allowed")

    parsed = urlsplit(raw)
    if parsed.scheme.lower() != "https":
        raise ValueError("HTTPS is required")
    if parsed.hostname not in ALLOWED_HOSTS:
        raise ValueError("Unsupported host")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Userinfo is not allowed")
    if parsed.port not in (None, 443):
        raise ValueError("Unsupported port")

    return raw
~~~

**Scope:** this example is for **displayed links** to a fixed host. It is not sufficient for server-side URL fetching or SSRF; fetching requires DNS/IP, redirect, network egress, and TLS controls. For tricky URLs, also align backend and browser parsers, and verify proper normalization/encoding and canonicalization.

### 12.3. Avoid attributes that can trigger unintended effects

Even a valid URL can leak data via image loads, tracking, form submissions, or opening external pages. Select appropriate attributes/tags, CSP, referrer policy, navigation policy, and authorization. For links opening in a new tab, use `rel="noopener noreferrer"` matching security/privacy goals.

**An HTML-attribute-encoded string does not mean the URL is trustworthy.**

## 13. Event-handler attributes are JavaScript context, not text

A serious mistake is placing user input into an event attribute:

~~~html
<!-- UNSAFE by design: data sits inside JS source. -->
<button onclick="performSearch('{{ search_term }}')">
  Search
</button>
~~~

Even if `search_term` is HTML-attribute-encoded, the browser **decodes HTML character references** before the JavaScript engine evaluates the handler content. In that second stage, quotes or other characters can carry syntactic meaning inside the **JavaScript string literal**.

Therefore:

- **Do not place external data into inline event attributes** such as `onclick`, `onmouseover`, or `onerror`.
- Do not treat HTML escaping as sufficient to build JavaScript source.
- Use `addEventListener` with fixed code; retrieve data via DOM properties or safely passed variables.
- If data must pass from backend to JS, use context-appropriate JSON serialization/transport instead of concatenating directly into JavaScript source within HTML.

### 13.1. Safer approach

~~~html
<input id="search-term" type="text" value="{{ search_term }}">
<button id="search-button" type="button">Search</button>
~~~

~~~javascript
const button = document.getElementById("search-button");
const input = document.getElementById("search-term");

button.addEventListener("click", () => {
  const term = input.value;
  performSearchWithAuthorizedApi(term);
});
~~~

`performSearchWithAuthorizedApi` is an illustrative application interface. The backend API must still check inputs/permissions separately; keeping external data out of JavaScript source addresses only part of the attack path.

### 13.2. setAttribute does not make event handlers safe

~~~javascript
// ANTI-PATTERN: DOM API is not automatically safe when the attribute is code.
button.setAttribute("onclick", untrustedString);
~~~

This still puts text into a **JavaScript handler context**, even without HTML concatenation. The fix is **never accepting handler source from users**.

## 14. The style attribute is a CSS context

The `style` attribute is read by the HTML parser as an attribute value, then evaluated by the **CSS parser**. HTML attribute encoding only protects quote/markup boundaries; it **does not restrict CSS semantics**.

~~~html
<!-- Do not let the client decide an entire CSS string -->
<div style="{{ user_supplied_css }}">...</div>
~~~

Risks depend on browser, CSS features, URL loading, and system policies. Never run an HTML escape function and then treat user-supplied raw CSS as trustworthy.

### 14.1. Choose classes or presets

If the goal is selecting a badge color, accept an enum:

~~~json
{"badge_style": "warning"}
~~~

Backend/frontend maps it to fixed classes:

~~~javascript
const CLASS_BY_STYLE = {
  neutral: "badge badge--neutral",
  success: "badge badge--success",
  warning: "badge badge--warning",
};

function applyBadgeStyle(element, styleKey) {
  const cls = CLASS_BY_STYLE[styleKey];
  if (!cls) throw new Error("Unsupported style");
  element.className = cls;
}
~~~

If a dynamic CSS property such as size is needed, accept a **typed numeric value with bounds and a fixed unit**, rather than accepting raw declarations or stylesheets. Even `element.style.setProperty(...)` is a CSS interface, so property names and values must be restricted to requirements.

## 15. srcdoc, srcset, and composite attributes

Not every attribute accepts a simple string:

| Attribute / group | Inner semantics | Defense direction |
| --- | --- | --- |
| `iframe` `srcdoc` | **HTML document** parsed separately by browser | Reject arbitrary raw HTML; sandbox/isolation/sanitizer per threat model |
| `srcset` | List of URLs and image descriptors | Build from validated URLs/descriptors; do not concatenate raw lists |
| `style` | CSS declarations | Use classes/presets or property-specific restrictions |
| `on*` | JavaScript event handler source | Reject data in code; use `addEventListener` |
| `href`, `src`, `action`, `formaction` | URL/navigation/resource | Validate URL semantics, then attr binding |
| `target` | Where to open browsing context | Pick from enum and pair with appropriate `rel` |
| `sandbox` / `allow` on iframe | Capability policy | Decided by trusted code, no free-form text |
| `nonce`, `integrity` | Attributes affecting CSP/subresource integrity | Issued by application's security mechanisms; clients cannot set |

### 15.1. srcdoc can receive HTML after the attribute is parsed

An iframe:

~~~html
<iframe srcdoc="{{ user_html }}"></iframe>
~~~

can be built as a **valid quoted attribute** thanks to HTML autoescape, yet the browser still interprets the `srcdoc` value as an **HTML document**. Therefore, if `user_html` is uncontrolled, you have created a **new HTML injection sink** inside the iframe. Evaluate sanitizers, iframe sandboxing, origin isolation, and resource policies if the product truly requires rendering user-authored HTML.

**HTML attribute encoding does not turn an arbitrary HTML string into a “plain text document” inside `srcdoc`.**

### 15.2. srcset is not a single URL

`srcset` has a list syntax of URLs paired with width/density descriptors. If the application lets clients send an entire raw `srcset`, a single-link URL validator may not cover it. Use a **schema-validated array of objects** containing verified URLs and valid widths/densities, then serialize with a trusted builder.

## 16. Attribute names are structure, not attribute values

Another anti-pattern:

~~~python
# UNSAFE: user picks attribute name or entire fragment.
html = "<div " + user_attribute_name + '="' + safe_value + '"></div>'
~~~

Even if `safe_value` is properly encoded, `user_attribute_name` sits in a **syntactic position**. It can dictate whether the browser interprets the value as text, URL, event code, CSS, or even alter security-sensitive attributes.

**There is no universal “attribute name encoder” that turns arbitrary input into a semantically safe attribute name.** You must use:

- Literal names chosen by developers.
- A very small **allowlist** scoped by tag and purpose.
- Permission checks before allowing sensitive attributes to be chosen.
- DOM/component APIs with fixed attribute names whenever possible.

### 16.1. Let users pick options instead of attributes

Instead of:

~~~json
{"attribute_name": "onclick", "attribute_value": "some text"}
~~~

design:

~~~json
{"field_hint": "shipping_address"}
~~~

The backend maps `field_hint` to an appropriate data attribute, such as `aria-label` or displayed text, from an approved set. Users select only **business features**, never HTML grammar.

## 17. data-* and aria-* are not automatically trusted at downstream sinks

`data-*` attributes are useful for passing metadata to JavaScript and normally carry data semantics:

~~~html
<div id="preview" data-note="{{ note }}"></div>
~~~

With proper autoescaping, `note` does not break out of the HTML attribute. Yet JavaScript might read it:

~~~javascript
const note = document.getElementById("preview").dataset.note;
~~~

The extracted value **is still untrusted data**. If code continues:

~~~javascript
// ANTI-PATTERN: turning data-note into HTML source.
panel.innerHTML = note;
~~~

**DOM XSS** can arise at the second sink. Safer way:

~~~javascript
panel.textContent = note;
~~~

Similarly, `aria-label`, `title`, or `alt` are not automatically trusted data sources for subsequent processing steps. If the string is used in selectors, URLs, JSON, search expressions, or LLM prompts, evaluate the **new context**.

### 17.1. Do not misuse data-* to store secrets

`data-*` is typically accessible from DOM/page scripts, extensions, or anyone viewing the page. Do not store auth tokens, secrets, internal information, or another tenant's data in attributes merely because they are “hidden in the UI.”

HTML encoding **does not encrypt secrets** and is not an access control mechanism.

## 18. Input validation, encoding, and sanitization serve different roles

| Measure | Primary problem solved | Cannot replace |
| --- | --- | --- |
| **Schema validation** | Data type, length, enum, business format | Contextual output encoding |
| **HTML attribute encoding** | Prevents value from becoming markup/new attributes | URL policy, JS/CSS code safety |
| **URL validation** | Controls scheme/host/path and navigation targets | HTML attribute encoding when serialized |
| **HTML sanitization** | Permits safe HTML subset when rich text is needed | Template source safety, authorization, nested sinks outside policy |
| **DOM safe APIs** | Passes data via properties/text instead of parsing HTML strings | URL/CSS/event semantics of attributes |
| **CSP / Trusted Types** | Reduces impact of certain XSS and restricts unsafe DOM sinks | Code-side contextual encoding |
| **Authorization** | Checks whether actor may view/modify resource | Browser parsing and output encoding |

### 18.1. Is “alphanumeric only” sufficient?

A form for full names, addresses, or notes can validly contain quotes, `&`, or Unicode characters. Banning all special characters both breaks functionality and fails to fix the root cause if code concatenates raw input into HTML source.

Validate per business rules, then **encode on output matching the sink**. For instance, the name `O'Brien` fits safely inside `value="..."` when attribute-encoded.

### 18.2. Rich text is a distinct requirement

If the app lets users enter formatted HTML, do not put raw markup into `title`, `value`, or an ordinary attribute. Use a rich-text editor/AST, a sanitizer with allowed tags/attributes/URLs, render at a controlled **HTML content sink**, and still restrict sensitive attributes. Sanitizers must be version-maintained and tested realistically.

## 19. When to encode? Avoid double encoding and mixed contexts

**Rule:** store and process data as value data; **encode as close to the output sink as possible** matching that sink's type.

Example of a username containing `&`:

~~~text
Source data:
  R&D

HTML source in quoted attr:
  value="R&amp;D"

DOM value after parsing:
  R&D
~~~

If the application encodes when writing to the database and encodes a second time when rendering, the browser may display `R&amp;D` as text instead of `R&D`, causing **double encoding**.

### 19.1. Do not decode manually to “fix” display

A similar mistake is calling HTML entity decoding on user-entered values **before putting them back raw into HTML source**, destroying the escaping boundary. Better rules:

- Never mark untrusted data as safe HTML.
- Never store an “already escaped for all purposes” string.
- Let the template engine/DOM API handle the exact final context.
- If a pipeline truly has multiple encoding layers, define an explicit contract at each step and test end-to-end.

### 19.2. Canonicalization differs from encoding

URL decoding, Unicode normalization, whitespace trimming, and case folding can alter values before output. They must follow the **field's contract**; never validate one value and use a different post-transform version without rechecking.

Still, canonicalization **does not replace** HTML attribute escaping. A normalized string can still contain quotes or `&` meaningful to HTML.

## 20. Case study: user profile and open-document button

A profile page displays a name and provides a link to a document the user is permitted to view.

Request:

~~~json
{
  "display_name": "O'Brien & Co.",
  "document_id": "doc_123"
}
~~~

### 20.1. Initial design with three flaws

~~~python
# UNSAFE: concatenating raw input into HTML.
name = request_data["display_name"]
url = request_data.get("document_url", "")

html = (
    '<input name="display_name" value="' + name + '">'
    '<a href="' + url + '">Open document</a>'
)
~~~

Problems:

1. `name` can break out of the attribute value.
2. `url` is arbitrarily chosen by the client with no URL policy.
3. No proof the actor is authorized to view the document; a valid URL or ID is not authorization.

### 20.2. Improved design

Backend:

~~~python
from urllib.parse import quote

def build_document_path(actor, doc_id, repository):
    if type(doc_id) is not str or not 1 <= len(doc_id) <= 64:
        raise ValueError("Invalid document ID")
    if not doc_id.isascii() or not doc_id.replace("_", "").isalnum():
        raise ValueError("Invalid document ID")

    # Business helper: verify actor + tenant permission for document.
    repository.require_can_view(actor, doc_id)

    # Pick fixed internal route, encode path component as needed.
    return "/documents/" + quote(doc_id, safe="")
~~~

Template `profile.html`:

~~~html
<label for="display-name">Display name</label>
<input
  id="display-name"
  type="text"
  name="display_name"
  value="{{ display_name }}"
>

<a href="{{ document_path }}" rel="noopener">
  Open document
</a>
~~~

The server renders `display_name` and `document_path` using a template engine with **HTML autoescape enabled**. `document_path` is constructed from a server-controlled route, not an arbitrary client-sent URL. The `/documents/...` endpoint must **verify permissions again** when the document is loaded, not only when generating the link.

`repository.require_can_view` is an illustrative application helper, not a built-in API. Real systems must verify tenant/owner/role and document state; never treat paths as access-control secrets.

### 20.3. What to test

- Names with quotes, `&`, `<`, `>` render back accurately inside the input.
- The HTML parser sees only the exact attributes defined by the template.
- `href` remains the server-generated internal route.
- A tenant A user cannot generate or open links to tenant B documents.
- DOM contains no inline event handlers or dynamic styles created by input.
- User data read from DB is not labeled safe HTML upon re-rendering.
- A value decoded from the DOM is not concatenated into `innerHTML` in a subsequent step.

## 21. Writing unit tests for attribute encoding

An HTML fragment can be checked with Python's `html.parser.HTMLParser`. This is a standard Python parser test, **not a full browser**, yet useful for detecting when input creates extra attributes.

~~~python
from html import escape
from html.parser import HTMLParser

def render_input(name: str) -> str:
    return '<input name="display_name" value="' + escape(name, quote=True) + '">'

class InputCollector(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.input_attrs = []

    def handle_starttag(self, tag, attrs):
        if tag == "input":
            self.input_attrs.append(dict(attrs))

def parse_inputs(html: str):
    parser = InputCollector()
    parser.feed(html)
    parser.close()
    return parser.input_attrs

def test_quotes_do_not_create_attributes():
    value = '" data-preview="enabled'
    attrs = parse_inputs(render_input(value))

    assert len(attrs) == 1
    assert attrs[0]["name"] == "display_name"
    assert attrs[0]["value"] == value
    assert "data-preview" not in attrs[0]

def test_symbols_are_preserved_as_data():
    value = 'O\'Brien & Co. <review> "ready"'
    attrs = parse_inputs(render_input(value))

    assert attrs[0]["value"] == value
    assert set(attrs[0]) == {"name", "value"}

def test_literal_entity_text_is_preserved():
    value = "&quot;"
    attrs = parse_inputs(render_input(value))

    assert attrs[0]["value"] == value
~~~

Key assertions:

- The parser finds only **one input element**.
- The set of attribute names remains the **fixed set** created by code.
- The DOM/parsed attribute value equals the **original data**.
- Do not assert only that output source contains `&quot;` since encoders may use equivalent entity forms.

### 21.1. Limitations of this unit test

`HTMLParser` does not fully simulate browser HTML5 parsing, DOM mutations, JavaScript execution, CSS/URL semantics, or framework hydration. For critical UI applications, supplement with **browser-based integration tests** to check post-render DOM and real events.

Do not use destructive test strings, outbound network calls, or real data access. Harmless inputs containing quotes and extra attribute names suffice to demonstrate markup boundaries.

## 22. Browser integration test: inspect DOM rather than only HTML strings

Illustrative Playwright (JavaScript) test example, assuming the test page loads a form rendered from synthetic data:

~~~javascript
import { test, expect } from "@playwright/test";

test("quoted attribute preserves user data", async ({ page }) => {
  const value = '" data-preview="enabled';

  // Test routes in real systems must receive test data via fixtures
  // or mock APIs; never send real customer data.
  await page.goto("/test/profile-attribute");

  const input = page.locator('input[name="display_name"]');
  await expect(input).toHaveCount(1);

  // Assumes the server rendered value from the fixture.
  await expect(input).toHaveAttribute("value", value);
  await expect(input).not.toHaveAttribute("data-preview");
});
~~~

This is a **test skeleton**; fixtures/routes must be built in the test application. You cannot verify encoding from `page.goto` unless the fixture actually passes `value` through the **server render path under test**. Build a test fixture with that exact input string and render it using the corresponding production template.

### 22.1. What should be asserted?

1. DOM has the exact expected count of elements/tags.
2. No new attributes appear beyond those defined by the template.
3. `getAttribute` or DOM properties return the **exact original literal value**.
4. No inline `on*` handlers arise from data.
5. Links carry no out-of-policy schemes/hosts.
6. Displayed text and input field values show no double encoding.
7. Secondary render paths like email previews, table cells, tooltips, and exports are also tested if they use attribute bindings.

## 23. Context-based test matrix

| Context | Input or scenario | Expected |
| --- | --- | --- |
| `value="..."` | Double quote | Does not close attribute; DOM preserves value |
| `title='...'` | Single quote | Does not close attribute |
| Quoted attribute | `&`, `<`, `>` | Value preserved, source encoded |
| Quoted attribute | Literal `&quot;` text | DOM preserves literal string |
| Unquoted value | Data containing spaces | Design avoided; switched to quoted binding |
| Event handler | Raw user text in `onclick` | No data-to-code; use event listener |
| `href` | URL with out-of-allowlist scheme | Rejected before binding |
| `src` / `formaction` | Navigation/resource-load URL | Dedicated URL policy matching purpose |
| `style` | User-submitted CSS source | Rejected or mapped to classes/presets |
| `srcdoc` | User-authored HTML | Isolated/sanitized per policy; attribute encoding not treated as enough |
| `srcset` | List of URLs/descriptors | Validate each component then serialize structurally |
| Dynamic attribute name | Client sends `onerror`/`href` | Rejected if outside allowlist |
| `data-*` | String with HTML-like text | Stored as data; downstream consumer uses `textContent` |
| Boolean attribute | Value is string `false` | Bind boolean semantics rather than interpolating strings |
| Server template | Input containing `{{ ... }}` | Only a value, not compiled as template |
| Stored content | Text read from database | Still encoded at output sink |
| Unicode | Vietnamese, emoji, combining characters | Data and encoding preserved |
| Double encoding | `R&D` | DOM is `R&D`, not `R&amp;D` |
| Cross-tenant | Field/URL to another tenant's resource | API rejects despite valid encoding |
| Output reuse | DOM attribute fed into `innerHTML` | Not reparsed; use safe DOM properties |
| Browser differences | Same fragment across supported browsers | DOM has the exact same expected attributes and values |

## 24. Common misconceptions

**“Escaping `<` and `>` alone is enough.”** No. In quoted attributes, delimiting quotes play a crucial role; `&` also must be handled to preserve data and avoid entity interpretation.

**“Putting quotes around attributes makes them safe.”** Insufficient if input is unencoded. Quotes inside input can terminate the value early during raw concatenation.

**“With an HTML attribute encoder, any attribute is safe.”** No. `onclick` holds JavaScript, `style` holds CSS, `href` holds URLs, and `srcdoc` holds HTML documents. Each has distinct semantics and policies.

**“setAttribute eliminates all XSS.”** No. The DOM API does not parse ordinary markup strings, yet values in event handlers or URL attributes can still be processed by other interpreters.

**“URL encoding replaces HTML attribute encoding.”** No. URL encoding constructs URL components; when serializing a URL into HTML source, HTML attribute binding/encoding is still needed. And neither replaces URL scheme validation.

**“Autoescape keeps things safe even when using `|safe`.”** No. “Safe” markers typically skip escaping per engine design, require strict auditing, and must not be applied to raw input.

**“HTML entities in source are what users will see.”** Browsers decode entities. Test parsed DOM values and avoid double escaping.

**“Unquoted attributes with autoescape are definitely safe.”** Do not assume so. Quoted attribute values are a simpler and more reliable design rule.

**“Data attributes only hold data so they're always safe.”** Creating the attribute may be safe. If JS reads `dataset` and passes it into `innerHTML`/URL/code sinks, new risk arises.

**“Stored via prepared SQL so HTML encoding is unnecessary.”** False. SQL binding prevents SQL injection at the database; DB content remains untrusted when placed into HTML.

**“CSP replaces escaping.”** No. CSP is defense in depth under specific conditions, not a substitute for keeping data in its proper context. Markup, URL, and data-leak bugs can still happen with CSP enabled.

**“Encoding right when saving to the database is best.”** Not by default. A string encoded for an HTML attribute can be wrong when used in JSON/SQL/CSV; encode per sink at render time.

## 25. Code review checklist

1. **Identified the HTML sink?** Does data go into a text node, quoted attribute, unquoted attribute, URL, JS, CSS, or `srcdoc`?
2. **Concatenating HTML source from input?** Look for string concatenation, template literals, or `innerHTML` containing request/DB values.
3. **Are attribute values always quoted?** Avoid `title=DATA` or `value=DATA` with dynamic text.
4. **Does the attribute encoder match the context?** Is library/template engine autoescape genuinely enabled and not marked `safe`?
5. **Are `& < > " '` handled and data preserved properly?**
6. **Are attribute/tag names fixed?** If dynamic, allowlisted per tag/operation?
7. **Do URL-valued attributes have a dedicated URL policy?** Scheme, host/origin, path, redirects, and authorization?
8. **Do inline `on*` event handlers receive raw input?** Replace with listeners and variables.
9. **Are `style`/`srcdoc`/`srcset` sublanguage sinks present?** Use structured builders, presets, or isolation instead of raw text.
10. **Are boolean/security attributes decided by code/permissions?** Prevent input from arbitrarily setting `disabled`, `sandbox`, `nonce`, `integrity`.
11. **Is DOM `setAttribute` used on dangerous attributes or `innerHTML` used?**
12. **Does data from `data-*`/DOM attributes flow to another parser?** Protect at the downstream sink too.
13. **Is the template engine rendering twice?** User data must be context variables, never template source.
14. **Is there unintended double encoding/decoding?** Test parsed DOM values with inputs containing `&quot;` and `&`.
15. **Is tenant/resource authorization enforced before rendering and at target endpoints?**
16. **Tested in a real browser?** Assert DOM attribute names, values, link destinations, and handlers.
17. **Tested Unicode, quotes, whitespace, null/empty, lengths, and multi-source data?**
18. **Is output reused in email, PDF, JSON, CSV, or AI tools?** Each sink needs its own policy.

## 26. Practice exercises

### Exercise 1 — Preserving attribute boundaries

Given the code:

~~~python
html = '<input value="' + request.args["name"] + '">'
~~~

**Task:** explain why input with a double quote can create a new attribute. Rewrite using an HTML attribute encoder and explain why the parsed DOM still preserves the exact value.

### Exercise 2 — Quoted vs unquoted

Compare:

~~~html
<input title="{{ note }}">
<input title={{ note }}>
~~~

**Task:** present the HTML parser context differences and why the first pattern is chosen with autoescape enabled. State a case where it remains unsafe despite full quoting (for example, when the attribute name is an event handler).

### Exercise 3 — URLs are more than markup

An application has:

~~~html
<a href="{{ target_url }}">Open page</a>
~~~

**Task:** list two independent steps to protect the link; explain why HTML encoding does not prove a valid scheme/origin. Propose a pattern generating a relative URL from a server-verified route and ID.

### Exercise 4 — DOM APIs and sub-interpreters

A developer switches from concatenating `innerHTML` to:

~~~javascript
button.setAttribute("onclick", userValue);
~~~

**Task:** analyze why the data-to-JavaScript risk remains. Rewrite using `addEventListener` and `input.value` or `dataset`, without compiling strings as handler source.

### Exercise 5 — Double encoding

An app stores `R&amp;D` in the DB thinking it “cleaned HTML,” then Jinja autoescapes a second time.

**Task:** describe why the displayed name becomes corrupted; propose storing `R&D` in the data layer and encoding only at the appropriate HTML/attribute sink. Specify a test checking the post-parse DOM value.

### Exercise 6 — data-* leading to DOM XSS

Safe template:

~~~html
<div id="comment" data-note="{{ note }}"></div>
~~~

A script reads `dataset.note` and concatenates it into `innerHTML`.

**Task:** identify how creating the attribute can be right while consuming the value at the new sink is wrong; fix using `textContent`.

## 27. Conclusion

**Attribute context encoding** is the foundational technique against HTML injection/XSS when untrusted values are placed into **quoted HTML attributes**. Applications must keep **attribute names, tag structure, and data placement** controlled by trusted code, using an HTML attribute encoder or appropriate framework binding so quotes, `&`, and special characters cannot escape their role as **values**.

However, **an HTML attribute can contain another language**: URLs in `href`, JavaScript in `onclick`, CSS in `style`, HTML documents in `srcdoc`, or URL lists in `srcset`. Therefore, **correct HTML encoding alone does not make content inside those subcontexts safe**. The durable approach is keeping data from dictating code/attribute names, using DOM/component APIs, URL validation, class/preset allowlists, minimal data models, and appropriate authorization.

The overarching principle across the injection prevention module is **separating data from syntax at every sink**. A string safely saved in SQL still needs HTML attribute encoding when rendered; a value already safe in an HTML attribute still needs fresh controls if passed into JavaScript, CSS, shell, template, XPath, or AI tools. Reading the exact context before picking an encoding is the key to defending this boundary.
