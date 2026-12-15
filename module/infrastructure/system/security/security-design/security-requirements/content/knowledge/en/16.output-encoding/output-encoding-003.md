# HTML encoding

## 1. Objective and scope

HTML encoding is the practice of representing characters with syntactic meaning in HTML as appropriate character references so the browser displays them as data. When a product name contains a `<` character, the application usually needs to display that sign, not allow the product name to open a new HTML tag.

In security requirements design, the statement "the application must prevent XSS" does not clarify what the development team must implement or what the testing team must observe. For HTML encoding, the requirement must identify which data enters HTML, where the data is inserted, what protection mechanism applies at that location, and what evidence confirms the data does not become unintended structure or executable code.

After this lesson, learners will be able to:

- Explain why business-valid data still requires HTML encoding when displayed.
- Distinguish HTML text, attribute values, and contexts with dedicated rules such as URLs or JavaScript.
- Specify encoding requirements with clear scope, owners, and acceptance criteria.
- Identify bugs caused by HTML string concatenation, bypassing auto-escaping, or multiple encoding.
- Apply the principles to Java applications and frontend code while preserving original data meaning.

This lesson focuses on data displayed as text within HTML documents and certain ordinary text attributes. User-authored HTML content requires an additional sanitization policy; data inside JavaScript, CSS, and URLs requires handling tailored to each respective context.

## 2. Risk arises where data enters HTML

### 2.1. The same string can be data or syntax

A security requirements management system allows users to enter a title:

```text
Check <access permissions> & "admin roles"
```

From a business standpoint, this can be a completely valid title. However, when the server builds the page by concatenating the data directly into an HTML string:

```java
String html = "<h2>" + requirementTitle + "</h2>";
```

the browser cannot tell which part came from the UI template and which part came from the user. It parses the entire result according to HTML syntax. The `<` in the title can start markup; data carrying other structures can also introduce unintended elements or attributes outside the design.

The data path can be very long:

```text
Form → API → database → admin API → HTML template → browser
```

That data has been stored in a database, imported from an internal file, or returned from another service does not make it inherently safe for HTML. The point requiring protection is where data enters the HTML parser.

### 2.2. Encoding maintains the boundary between data and structure

If the title above is encoded for an HTML text region, the page source might contain:

```html
<h2>Check &lt;access permissions&gt; &amp; &quot;admin roles&quot;</h2>
```

The browser displays the content the user expects:

```text
Check <access permissions> & "admin roles"
```

Characters produced from character references in this text region are not re-read as new markup. Thus, `&lt;` produces a `<` character for display, rather than opening a user-controlled tag.

This is a scoped guarantee. If frontend code reads the text content back and passes it into `innerHTML`, a new HTML parse can occur. Encoding at the initial render does not allow skipping evaluation of subsequent usage points.

### 2.3. Do not equate encoding with validation or cryptographic encryption

Validation answers "does this value satisfy the data and business contract?". Encoding answers "how is this value represented at the output location currently used?". The two questions complement each other.

For example, a username limited to 100 characters may still contain quotation marks or `&`. Prohibiting all special characters breaks valid names and does not create contextual protection. Conversely, proper encoding does not replace length limits or permission checks to edit names.

HTML encoding is also not encryption. It does not conceal content, protect secrets, or prevent users authorized to view the page from reading the data. It is a data representation designed for HTML syntax.

## 3. Identify the right context before choosing an encoder

An HTML page has multiple regions with different interpretation rules. The generic term "escape HTML" is insufficient to protect every position.

| Data insertion position | Example | Appropriate approach |
| --- | --- | --- |
| Text inside an ordinary HTML element | `<p>VALUE</p>` | HTML text encoding or text node creation API |
| Text attribute with fixed name, value enclosed in quotes | `<span title="VALUE">` | Attribute-appropriate encoding and always keep quotes enclosing the value |
| URL inside an attribute | `<a href="VALUE">` | Check URL policy, handle URL components as needed, then protect HTML attribute context |
| JavaScript code or event attribute | `<script>...</script>`, `onclick="..."` | Avoid inserting data directly; HTML encoding is not a sufficient control |
| CSS or `style` attribute | `<style>...</style>`, `style="..."` | Structured data design and CSS-specific handling |
| Tag name, attribute name, HTML comment | `<VALUE>`, `<!-- VALUE -->` | Do not allow untrusted data to decide these structures |

### 3.1. HTML text

This is the most suitable case for HTML text encoding:

```html
<p class="requirement-title">VALUE</p>
```

The `p` tag, class name, and page structure are determined by the application. The user controls only the text inside.

If the data is `<strong>Important</strong>` but the data field is defined as plain text, the user must see that exact literal string. No `strong` element may be created from the input.

### 3.2. Quoted text attributes

For an attribute like `title`, an unhandled quote can terminate the value prematurely:

```html
<span title="VALUE">Details</span>
```

The requirement must keep the attribute name fixed, enclose the entire value in quotes, and encode for the attribute context. Do not allow user data to create attribute names, choose delimiters, or append arbitrary attribute fragments.

An attribute holding text is not equivalent to an attribute holding executable content. `title`, `onclick`, `style`, `href`, and `srcdoc` have different semantics; do not apply one rule to all of them just because they appear inside `<...>`.

### 3.3. Nested contexts

In the link below, the search parameter is inside a URL, and the URL is inside an HTML attribute:

```html
<a href="/search?q=VALUE">Search</a>
```

HTML encoding does not replace properly constructing URL parameters. Likewise, an HTML-encoded full URL can still violate navigation policy if the application permits a dangerous scheme or an out-of-scope destination.

Therefore, a good security requirement separates two decisions: which URLs are accepted, and how that valid URL is represented in HTML. For more complex contexts such as JavaScript inside an HTML attribute, the preferred option is redesigning so data is not inserted directly into code.

## 4. Commonly encoded characters

The characters below commonly appear in HTML escaping mechanisms:

| Original character | Common representation | Syntactic significance |
| --- | --- | --- |
| `&` | `&amp;` | Can begin a character reference |
| `<` | `&lt;` | Can begin markup |
| `>` | `&gt;` | Participates in markup delimiters |
| `"` | `&quot;` or `&#34;` | Can close a double-quoted attribute value |
| `'` | `&#39;` or `&#x27;` | Can close a single-quoted attribute value |

Not every valid encoder produces the exact same byte sequence. One library may use numeric references while another uses named ones; an HTML text encoder may leave quotes unencoded when they carry no structural meaning in that position.

Security criteria should focus on the usage context and the resulting DOM tree. When selecting a specific encoder, unit tests can check exact output against the library's contract; however, system-wide requirements should not confuse "a single specific entity format" with "safe."

### 4.1. Do not write ad-hoc replacement chains

Code that replaces `<` first and then replaces `&` can turn:

```text
< → &lt; → &amp;lt;
```

As a result, the user sees `&lt;` instead of `<`. This is a representation bug caused by re-encoding the output just generated.

Approaches that "block dangerous keywords" such as deleting `script`, `onerror`, or angle brackets also do not constitute an HTML encoder. HTML has specific parsing rules; data must be represented safely per context rather than patched using a blocklist.

### 4.2. Encoding does not mean banning Unicode

An HTML encoding requirement should not force the system to convert all Vietnamese characters to ASCII. Strings like `Nguyễn Ánh`, `quyền sở hữu`, and emojis must still render accurately per the data contract.

Consistent use of UTF-8 across the HTTP layer, templates, and data avoids character interpretation bugs. Charset and HTML encoding solve different problems: one mechanism defines how bytes are read, while the other keeps data characters from becoming unintended syntax.

## 5. From risk to verifiable security requirements

### 5.1. Describing the threat scenario

Consider a system storing security requirements. A contributor can edit a requirement title but lacks admin privileges. Administrators regularly open the requirements list to review content.

If the title is inserted directly into HTML, text-entry permission can become the ability to alter the page an administrator views. Potential damage goes beyond degraded UI: content can alter DOM structure or create an opportunity to execute code in the viewer's session.

The HTML encoding requirement must protect the exact boundary between permission to provide data and permission to dictate page structure.

### 5.2. An incomplete specification

```text
The system must escape inputs to be safe.
```

This leaves many things open: escape at input reception or at rendering; escape for HTML or for URLs; does it include database data; are admin pages and error pages in scope; how is rich text handled.

### 5.3. A clearer specification

```text
REQ-HTML-ENC-01

At every position displaying plain text within the body of an HTML page,
the system must pass data originating outside the template through the
presentation layer's HTML text encoding mechanism or through an equivalent
text node creation API.

Scope includes data from users, databases, imported files, and integrated
services across standard interfaces, admin interfaces, and error pages.

Input data must not create additional elements, attributes, or executable code
outside the structure defined in the template. Valid text content must be
displayed accurately after the browser parses the document.
```

"Outside the template" here refers to the data source, not that all data is malicious. Applying this by default to dynamic data spares the development team from guessing how many systems a string passed through to be considered trusted.

### 5.4. Supporting requirements

| Requirement ID | Content | Acceptance evidence |
| --- | --- | --- |
| REQ-HTML-ENC-02 | Auto-escaping must be enabled for HTML templates used in in-scope flows | Template configuration and representative rendered outputs |
| REQ-HTML-ENC-03 | Dynamic data in text attributes must use fixed attribute names, quoted values, and an appropriate encoder | Templates and post-render DOM trees |
| REQ-HTML-ENC-04 | Escaping bypass points must be inventoried, have an owner, and describe the provenance of inserted values | Inventory of intentional HTML render points and design decisions |
| REQ-HTML-ENC-05 | Do not store HTML-encoded forms in place of original business data for plain text fields | Storage contract and original data read results |
| REQ-HTML-ENC-06 | Frontend code must insert plain text into the DOM using appropriate APIs rather than passing directly to HTML sinks | DOM update sites and behavioral tests |
| REQ-HTML-ENC-07 | The system must preserve Vietnamese and Unicode characters permitted by the data contract | Display results and data recovered from DOM |

The number of requirements depends on architecture. There is no need to invent many codes just to pad a list; each requirement should protect a condition that a specific team can implement and prove.

## 6. Java example: illustrating a mechanism for HTML text

In real applications, prefer template auto-escaping or a project-selected encoder library. A hand-written helper is easily misused for URL attributes, JavaScript, or contexts outside its initial design.

The following example only illustrates the principle for text inside an ordinary HTML element. It scans the input in a single pass so it does not re-encode entities it just produced:

```java
public final class HtmlTextExample {
    private HtmlTextExample() {
    }

    public static String encodeText(String value) {
        if (value == null) {
            throw new IllegalArgumentException("value must not be null");
        }

        StringBuilder result = new StringBuilder();

        for (int i = 0; i < value.length(); i++) {
            char ch = value.charAt(i);

            switch (ch) {
                case '&':
                    result.append("&amp;");
                    break;
                case '<':
                    result.append("&lt;");
                    break;
                case '>':
                    result.append("&gt;");
                    break;
                case '"':
                    result.append("&quot;");
                    break;
                case '\'':
                    result.append("&#39;");
                    break;
                default:
                    result.append(ch);
            }
        }

        return result.toString();
    }

    public static String renderTitle(String title) {
        return "<h2>" + encodeText(title) + "</h2>";
    }
}
```

Given the input:

```text
R&D <Admin> "A" 'B'
```

`renderTitle` produces:

```html
<h2>R&amp;D &lt;Admin&gt; &quot;A&quot; &#39;B&#39;</h2>
```

The browser displays the original string back inside `h2`. No `Admin` element appears in the DOM.

The limitations of the example must be understood alongside the source code:

- The method contract rejects `null`; the application must decide separately how to represent missing data.
- The input is text already satisfying the application's character and length contract. The helper does not replace validation.
- The code preserves other characters; it does not validate URLs, filter intentional HTML, or produce JavaScript strings.
- The method name explicitly says `encodeText` to reduce the risk of treating it as a protector for all outputs.

This helper should not be used as a blanket measure for the entire response. A response may contain multiple contexts or be JSON, file downloads, and binary data; encoding the whole response will break protocols or miss contexts requiring different mechanisms.

## 7. Templates and DOM: use the right mechanism at the render site

### 7.1. Template auto-escaping

A template engine with an escaping mechanism helps reduce the number of places requiring manual encoder calls. For example, with an HTML template using Thymeleaf:

```html
<h2 th:text="${requirement.title}">Requirement Title</h2>
<span th:title="${requirement.title}">View details</span>
```

In this usage, the application provides raw data; the template is responsible for representing the data at the corresponding output position. During implementation, the development team must confirm the template mode and actual escaping behavior of the engine in use.

An unescaped content rendering operation has a different meaning:

```html
<div th:utext="${requirement.description}"></div>
```

If `description` is defined as plain text, this rendering breaks the contract: content can be parsed as HTML. Switching to unescaped rendering to "fix an entity display bug" can also mask double encoding bugs and create new risk.

For fields designed as HTML, the development team must separately specify the permitted content policy, sanitization mechanism, and source of values that passed that policy. A field name or variable name like `safeHtml` is not proof that it is safe.

### 7.2. Inserting text via DOM APIs

When an API returns JSON data and the browser builds the UI itself, you can use:

```javascript
const titleElement = document.querySelector("#requirement-title");
titleElement.textContent = requirement.title;
```

`textContent` creates or replaces text content; it does not require the application to construct an HTML string containing dynamic values. Input like `<b>Admin</b>` is displayed literally without creating an extra `b` tag.

Do not HTML-encode the string before assigning to `textContent`. The API already accepts data as text; passing `&lt;b&gt;` will cause the user to see that exact entity string. The goal is passing data to the right API, not increasing encoding counts.

Conversely, the following snippet asks the browser to parse the string into HTML:

```javascript
titleElement.innerHTML = requirement.title;
```

For plain text fields, this is a usage point that must be changed. Safety cannot be inferred from the fact that the preceding JSON API serialized valid data; JSON serialization and HTML parsing are two distinct layers.

### 7.3. Do not concatenate structural names from data

Even when values are encoded properly, data should not decide tag names, attribute names, or template strings. For example, letting a user input an attribute name and then assigning a value does not provide the same guarantee as a fixed `title` attribute.

The specification should require the application to select structures from a source-code-controlled set of choices, while dynamic data enters only defined data positions. This reduces the number of contexts the development team must prove safe.

## 8. Store raw data, encode at the output boundary

### 8.1. Why not encode before storing

A `displayName` field may be used in an HTML page, a JSON API, a text notification, or an export file. If stored pre-HTML-encoded, every downstream consumer must understand an HTML-specific decision.

For example:

```text
Business data:            R&D <Ops>
Mispurposed stored form:  R&amp;D &lt;Ops&gt;
```

When a template continues escaping the second stored form, the HTML source becomes:

```html
R&amp;amp;D &amp;lt;Ops&amp;gt;
```

Viewers see entities instead of the business string. A developer might disable escaping to treat the symptom; when new unencoded data enters the same flow, the security boundary is lost.

Normal design should retain original data per the business contract, then apply the appropriate representation at each output. If the system genuinely stores a processed HTML data type, that data type must be clearly distinguished from plain text.

### 8.2. "Encode once" must be tied to a single interpretation

Do not write a requirement saying "each string may only be encoded once in its lifecycle." A string can be sent to multiple different outputs. The point is that each parsing boundary needs the right representation, not counting total function calls.

For example:

- Original string passed into HTML template: template escapes per HTML position.
- Same original string passed to `textContent`: passed directly as text.
- Same original string as a URL parameter value: build parameter per URL rules, then handle the URL-containing position if rendered in HTML.

Do not invoke a decoder to guess whether a string is "already safe" or "already encoded." The literal string `&lt;` might be the exact content a user wants to discuss in a technical document. Automatically decoding it alters data meaning.

### 8.3. Avoid marking safety via plain strings

An application may need to distinguish plain text from HTML produced by a controlled source. Using `String` for everything with an `isSafe` flag makes it easy for call sites to pass the wrong value.

At the design requirement level, one can mandate that intentional HTML render paths accept a dedicated data type or a dedicated API produced by the responsible component. The concrete mechanism depends on the platform, but it must prevent arbitrary strings from declaring themselves safe without meeting explicit conditions.

## 9. Plain text and rich text are two different contracts

Consider two fields in the same form:

| Field | Product contract | Desired behavior for `<strong>Urgent</strong>` |
| --- | --- | --- |
| Requirement title | Plain text | Display literal string, including `<` and `>` |
| Formatted description content | Only allows a defined subset of HTML | May display bold text if `strong` is in the allowed policy |

HTML-encoding all rich text content destroys formatting effects; rendering everything raw grants the sender unlimited structural control. Therefore, rich text needs a sanitization policy aligned with the product: which tags, attributes, and URLs are retained, and which component handles processing.

When transferring a value between the two field types, re-evaluate the contract. An HTML snippet accepted for body display is not inherently safe when placed into an attribute, JavaScript, CSS, or another structured document.

Within the scope of this lesson, the key decision is accurately identifying plain text fields and forcing them through a text rendering mechanism. Do not open an HTML render path just to accommodate typing angle brackets or quotes.

## 10. Acceptance criteria and representative test data

### 10.1. Verify the result received by users and browsers

A useful test must observe both displayed content and DOM structure. Merely searching for `&lt;` in the response is not enough: data might be in the wrong context, double-encoded, or re-parsed afterward by frontend code.

For a plain text field rendered inside a `p` element, conditions can be defined:

1. `textContent` of the target element matches the input value per the published normalization contract.
2. The input does not introduce elements or attributes outside the template structure.
3. Quote characters do not break out of a quoted text attribute.
4. UI update flows after API calls preserve the same behavior.
5. Valid Unicode characters are preserved per the data contract.

For HTML, certain characters like line breaks may undergo parser normalization rules; therefore, use expected values defined for those cases rather than assuming every byte sequence is preserved verbatim.

### 10.2. Sample dataset

| Data | What to observe when displayed as text |
| --- | --- |
| `Nguyễn Ánh` | Accurate Vietnamese text, no replacement characters |
| `R&D` | `&` character displays accurately |
| `<strong>Urgent</strong>` | Does not create a `strong` element from input |
| `"Role" and 'permission'` | Quotes display accurately; does not break text attributes |
| `&lt;entered literally&gt;` | Preserves literal string meaning, does not auto-decode into other content |
| Empty string | Empty behavior per design |
| String at valid length limit | Not truncated in a way that violates data or output contract |
| `Approved 🔐` | Non-ASCII characters still display accurately |

Do not feed all sample data into every context and expect one encoder to protect everything. Test suites must separate HTML text regions, text attributes, URLs, and other render paths per design requirements.

### 10.3. Acceptance scenario for stored data

```text
Given:
  User A has permission to enter a requirement title as plain text.
  User B has permission to view the requirements list.

When:
  A saves a title containing <strong>Urgent</strong> and quotes.
  B opens the list page via the initial render flow.
  B continues loading or filtering data via the UI update flow.

Then:
  Both flows display the exact title under the text contract.
  No strong element or new attributes created by the title appear.
  Stored data retains the original business value.
```

This scenario matters because risk often lies on another viewer's page, not only in the immediate response to the submitter. If there are admin pages, print pages, or HTML emails, establish separate criteria for those in-scope outputs.

### 10.4. Evidence must be tied to requirements

Evidence can include templates applying escaping, DOM update sites, rendered output results, and behavioral tests across representative flows. Every piece of evidence must identify which requirement it verifies.

A unit test for an encoder function proves the function's character transformation rules; it does not prove every template calls the right function. An end-to-end test for the list page proves that flow; it does not cover detail pages or error pages. Coverage must be tracked across all identified render positions.

## 11. Architectural responsibility assignment

HTML encoding works effectively when placed in a component with sufficient information about the output. A filter at the start of an API typically does not know whether the final string will land in HTML text, an attribute, a URL, or an export file.

| Component | Related responsibility |
| --- | --- |
| Specification and security design team | Classify data fields, identify render positions, define acceptance criteria |
| Business and storage layer | Preserve values per data contract, authorization checks, and business validation |
| Server template layer | Enable default escaping, place data into defined contexts |
| Browser-side UI code | Use text sinks for text and control HTML sinks |
| Rich text component | Apply approved intentional HTML policy |
| Testing team | Verify DOM structure and content across representative display paths |

A service returning JSON does not necessarily need to HTML-encode every value inside JSON. It must adhere to the JSON contract and response delivery mechanism; the component placing values into HTML is responsible for handling that HTML context.

When changing a UI from server-side rendering to browser-side DOM construction, or adding a report export page, output positions change. This is the time to review encoding requirements, even if database schemas and APIs remain unchanged.

## 12. Design mistakes to avoid

### 12.1. Trusting data just because the source is labeled internal

Internal data can contain user-entered content, data synced from external sources, or long-stored legacy data. An internal source does not substitute for evaluating the output context.

### 12.2. Only replacing `<`

Replacing a single character does not address all data insertion positions. A quote can matter in an attribute even with zero `<` characters. Choose mechanisms by context, not by the first character that comes to mind.

### 12.3. Using URL encoding instead of HTML encoding

The two mechanisms serve two different syntaxes. Percent-encoding data is not an HTML text display contract; HTML-encoding a URL also does not validate whether the navigation destination is permitted.

### 12.4. Disabling escaping because the UI displays entities

This can be a sign that data was encoded before entering the template or encoded and then passed to `textContent`. Re-examine the data contract and encoding position rather than removing protection across the entire screen.

### 12.5. Relying entirely on CSP or edge filters

Browser policies and filters can supplement defense but do not replace the responsibility of keeping data in its proper position. Unwanted HTML can still alter content, links, or page structure even when execution behavior is blocked.

### 12.6. Assuming that not executing one script sample means it is safe

Observing that one behavior did not occur does not prove input did not alter the DOM. Testing must verify positive properties of the contract: content is kept as text, structure cannot be controlled, and all in-scope render paths apply the proper mechanism.

## 13. Applying to a concrete design decision

For a security requirements list screen, a decision could state:

```text
Data: requirement.title.
Content type: plain text per business contract.
Source: users authorized to create or edit requirements; data stored and read back.
Output: h2 content on the list page and title of the view-details button.

Implementation approach:
  - Server template escapes per output position.
  - Browser update flow uses textContent for title content.
  - No raw HTML render path is used for this field.

Acceptance:
  - Strings with <, >, &, quotes, and Vietnamese characters display accurately.
  - Data creates no extra elements or attributes in the DOM.
  - Initial render and post-API updates share the same guarantee.
  - Stored value retains original business content.
```

If the product later wants titles to support formatting, that is a content contract change requiring redesign. It should not be done by quietly swapping a text sink for an HTML sink.

HTML encoding achieves its purpose when users can enter and read valid characters while still controlling only their data. Security requirements must maintain that boundary wherever data enters HTML, while producing evidence concrete enough to verify across the development lifecycle.
