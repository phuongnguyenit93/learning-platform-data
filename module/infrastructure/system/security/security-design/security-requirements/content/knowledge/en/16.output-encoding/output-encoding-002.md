# Contextual encoding — Output encoding tailored to the exact context

## 1. A value does not have a single "safe everywhere" form

Suppose a user has the display name:

~~~text
Lan & Minh <Ops>
~~~

This can be completely valid data. When the application places the name into HTML content, the `<` character must not cause the browser to interpret what follows as a tag. When placing the name into a quoted attribute, quotation marks in the data must not terminate the attribute. If the name is used as a URL parameter value, `&` must not split it into a new parameter.

**Contextual encoding** means choosing a data representation matching the **actual syntactic context receiving it**, so the data continues to be interpreted as a value rather than altering the structure of the document or code.

The same display name can travel to multiple places:

| Usage location | What role must the data maintain? |
| --- | --- |
| Content of a `span` in HTML | Text |
| Element's `title` attribute | Ordinary attribute value |
| `q` parameter of a search link | A URL parameter value |
| JSON response | A JSON string |
| DOM updated after page load | Text or property value |
| String in JavaScript code embedded in HTML | Data inside a string and inside the enclosing HTML document |

Do not create a `safeName` variable and use it across all of these places. Suitability depends on the usage location, not merely the data source.

In security requirements design, the phrase "encode all output" must be specified into an inventory of output points, contexts, enforcement mechanisms, and acceptance criteria. OWASP recommends choosing protection based on where data is used: text-handling APIs, context-appropriate output encoding, or sanitization if the product genuinely accepts HTML. [OWASP XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

Pages, data fields, and requirement IDs in this lesson are design examples, not mandatory configurations for every framework.

## 2. Identify the context from the output point, not the field name

To choose an encoder, you must first know which component will interpret the value. A field named `description` could still be placed into HTML text, an attribute, or a snippet of JavaScript code.

An output point can be described by four pieces of information:

~~~text
Value source:
    displayName from user profile.

Insertion position:
    Content of a span with a fixed name and structure.

Interpreting component:
    HTML parser.

Mechanism:
    Autoescape for HTML text or HTML-content encoder.
~~~

Changing the insertion position to `title="..."` changes the contract. Changing to `onclick="..."` introduces a JavaScript code context. An encoder for ordinary text attributes does not thereby become a solution for event handlers.

Practical classification table:

| Context | Appropriate approach | What must not be inferred |
| --- | --- | --- |
| Text between ordinary HTML tags | Autoescape or HTML text encoding | Does not automatically apply to script, style, or raw markup |
| Quoted text attribute value, fixed name | Attribute encoding when generating HTML source | Does not validate URLs or event handler safety |
| A URL component | URL builder or component encoding | Does not confirm the full URL is permitted to access |
| URL inside an HTML attribute | Build URL per contract, then protect enclosing attribute | Do not use a single step to replace both contexts |
| Data inside JavaScript source | Avoid embedding if possible; if needed use a specialized mechanism for that exact position | Do not accept arbitrary code, variable names, or expressions |
| Dynamic style | Typed/allowlisted values, fixed property name | Do not treat an encoder as a validator for all CSS |
| Runtime DOM text | Appropriate text/value creation API | No need to pre-encode into HTML entities |
| User-authored HTML content | Policy-based sanitizer and dedicated sink | Do not treat any string as trusted HTML |

This table is a selection map, not an `encode(value, contextName)` function where callers arbitrarily label contexts. The team must control the usage position and how data is passed in the design.

## 3. Separate business data from output representation

A clean way to organize this is:

~~~mermaid
flowchart LR
    A[Validated business data] --> B[HTML renderer]
    A --> C[JSON serializer]
    A --> D[URL builder]
    B --> E[Context-appropriate HTML text or attribute]
    C --> F[JSON response]
    D --> G[Contract-compliant URL]
    F --> H[Client receives value]
    H --> I[Appropriate DOM text or property]
~~~

Business data should not be stored HTML-encoded by default just because it is displayed on the web today. Tomorrow the same data may be used in JSON, plain-text email, or another application.

With the name `Lan & Minh <Ops>`, storing `Lan &amp; Minh &lt;Ops&gt;` immediately leaves consumers unsure whether it is the original name or an HTML-targeted representation. Downstream consumers might encode it again or decode it unintentionally.

The specification should distinguish:

- Text data conforming to the input contract.
- HTML source generated for a specific position.
- URL or URL component.
- JSON document.
- HTML fragment processed by a sanitizer under a dedicated policy.

Do not label a string "trusted" merely because it passed through an encoder. For instance, a string suitable for HTML text must still not be passed to `innerHTML` as a way to grant arbitrary markup creation.

Charset is also a separate decision. UTF-8 defines how characters are represented as bytes; HTML output encoding defines how characters participate in HTML syntax. Using UTF-8 does not automatically prevent `<` from starting markup.

Base64 or URL encoding also does not create a "permanently safe" state. After decoding, the value still needs to be used in the proper context at the final output point.

## 4. HTML text: keep text as text

Suppose the profile page only needs to display the name inside a fixed element:

~~~html
<p class="display-name">DATA_POSITION</p>
~~~

For the data `Lan & Minh <Ops>`, the HTML source might look like:

~~~html
<p class="display-name">Lan &amp; Minh &lt;Ops&gt;</p>
~~~

The browser displays the name with the `&` and angle brackets as text. No `Ops` element is created from the name.

The acceptance criterion is **post-parse semantics**: accurate text and a DOM structure unaltered by data. It is not necessary to force every encoder to produce the exact same entity spelling if the variants are equivalent in the chosen context.

In Java, OWASP Java Encoder provides context-specific APIs such as `Encode.forHtmlContent` for HTML text and `Encode.forHtmlAttribute` for quoted text attributes. The library does not replace identifying the proper context or data policy. [OWASP Java Encoder](https://owasp.org/projects/java-encoder).

If the template engine already autoescapes properly for this position, pass the original data to it. Do not pre-HTML-encode in the service and then let the template engine encode it a second time.

Illustrative requirement:

> The display name must be rendered as text inside a fixed element. Characters with HTML syntactic meaning must not create new elements or attributes. Rendering must preserve valid content without double encoding.

Do not use a list of "suspicious" keywords to replace this mechanism. Names with quotes, `&`, or tag-like text can still be valid data.

## 5. HTML attributes: both quoting and attribute type matter

For ordinary attributes:

~~~html
<input type="text" value="DATA_POSITION">
~~~

The element name and attribute name are determined by the application. Data enters only the quoted value and is handled under the attribute contract.

An input containing `"` must not terminate `value` and open another attribute. Protection must be applied before generating HTML source, rather than waiting for the browser to repair malformed documents.

HTML has different syntax rules for quoted and unquoted attribute values. Therefore, the design should require dynamic values to always be quoted instead of relying on accidental character sets of the input. [WHATWG HTML — Attributes](https://html.spec.whatwg.org/multipage/syntax.html#attributes-2).

However, not every attribute is harmless text:

| Attribute | Context or additional requirement |
| --- | --- |
| `title` | Ordinary text |
| `value` on text input | Value controlled by the input's contract |
| `href` | URL requiring an appropriate scheme/destination policy |
| `style` | CSS content, not merely an HTML string |
| `onclick` and event handlers | JavaScript code |
| `srcdoc` | Another HTML document |
| Client-chosen attribute name | Can change the meaning of the entire element |

Do not accept arbitrary attribute names from a request and assume an attribute encoder protects all behaviors. An API like `setAttribute` with a fixed `title` name is completely different from letting data decide the attribute name.

On the client side, assigning a runtime value to an ordinary text attribute is not regenerating HTML source. For example:

~~~javascript
const input = document.querySelector("#display-name");
input.value = profile.displayName;
input.setAttribute("title", profile.displayName);
~~~

For elements conforming to the page contract, these APIs accept the value directly. Do not pre-encode `profile.displayName` into HTML entities before assignment; doing so may cause the user to see literal `&amp;` text.

## 6. URLs: protect components and validate semantics

Suppose the profile page has a search-by-name link:

~~~text
/search?q=<name value>&page=1
~~~

If the name `A&B` is concatenated directly into the URL, the `&` may be interpreted as a parameter delimiter rather than part of `q`.

The workflow must clearly separate:

1. Passing raw data into the exact URL component.
2. Using an appropriate builder or encoder for that component.
3. Ensuring the overall URL complies with application policy.
4. If placing the URL into HTML source, protecting the enclosing attribute context as well.

With a fixed search path within the same application, Java can construct the query value using `Encode.forUriComponent`. Do not pass the entire URL into a component encoder because structural delimiters would also be treated as data.

When the client supplies the **entire URL**, validate the scheme, destination, and components the application cares about. HTML attribute encoding does not turn a prohibited scheme into an allowed one. Successful parsing alone is not a decision to permit navigation.

Do not equate `java.net.URLEncoder` with an encoder for every URL position. This API implements `application/x-www-form-urlencoded` and represents spaces as `+`; it must be used according to the corresponding form/query contract, not by default for paths or entire URLs. [Java SE 21 — URLEncoder](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/net/URLEncoder.html).

On the browser side, the URL API can be used with an application-controlled origin and path:

~~~javascript
const link = document.querySelector("#search-name");
const url = new URL("/search", window.location.origin);
url.searchParams.set("q", profile.displayName);
url.searchParams.set("page", "1");

link.href = url.toString();
~~~

`searchParams.set` accepts the parameter value; the caller does not need to call `encodeURIComponent` first. `URLSearchParams` has its own parse/serialize contract in the URL Standard. [WHATWG URL — URLSearchParams](https://url.spec.whatwg.org/#interface-urlsearchparams).

The code above assigns the URL via a DOM property, not by inserting the URL into HTML source. Therefore, do not add an HTML entity encoding step before `link.href`.

The example's URL requirement is solely for links to a fixed search path. It is not a reusable validator for every redirect, file download, or server-fetched URL.

## 7. Java illustration for two HTML contexts and one nested URL

The code below illustrates a renderer generating HTML source directly. The template contains fixed tag names, attributes, path, and delimiters; data enters only designated positions.

~~~java
import java.util.Objects;

import org.owasp.encoder.Encode;

public final class ProfileHtmlRenderer {
    public static String render(String displayName) {
        Objects.requireNonNull(displayName, "displayName");

        String searchUrl =
                "/search?q="
                + Encode.forUriComponent(displayName)
                + "&page=1";

        return "<p class=\"display-name\">"
                + Encode.forHtmlContent(displayName)
                + "</p>"
                + "<input type=\"text\" value=\""
                + Encode.forHtmlAttribute(displayName)
                + "\">"
                + "<a href=\""
                + Encode.forHtmlAttribute(searchUrl)
                + "\">Search by name</a>";
    }
}
~~~

Here there are three distinct targets:

- `displayName` inside `p` is HTML text.
- `displayName` inside `value` is a quoted attribute value.
- `displayName` inside `q` is a URL component; the assembled URL is then handled for the HTML attribute.

The official Java Encoder usage guide provides String/Writer APIs and examples of building a URL component and then protecting the outer attribute. It also notes avoiding double escaping when the framework already performs the corresponding HTML step. [OWASP Java Encoder — Usage](https://github.com/OWASP/owasp-java-encoder/blob/main/docs/usage.md).

This renderer returns an HTML representation for a fixed position, not business data to pass into another autoescaping template. If the architecture uses a template engine, the typical choice is to let the engine perform HTML encoding at the render point, while input data maintains a clear type and source.

Do not take the entire renderer output and use it as a JavaScript string, CSS source, or another attribute. Moving to a new output point creates a new contract.

The code only illustrates encoding. Profile view authorization, name length limits, HTTP headers, and how data is fetched from services belong to separate requirements.

## 8. JavaScript and JSON: do not forget the enclosing HTML

A string placed into JavaScript code has characters with special syntactic meaning such as quotes and backslashes. If that JavaScript code resides inside a `script` element of an HTML document, there is also an outer HTML parser layer.

Structural example:

~~~html
<script>
  const displayName = "DATA_POSITION";
</script>
~~~

A serializer or encoder suitable only for a standalone JavaScript resource does not necessarily protect properly when the result is embedded in HTML. A closing `script` sequence is an example that must be considered at the HTML layer, even though it looks like string data to the inner language.

The HTML Standard separately describes restrictions on `script` contents and special sequences processed by the HTML parser. Therefore, do not infer that protecting JavaScript quotes protects the entire document structure. [WHATWG HTML — Restrictions for contents of script elements](https://html.spec.whatwg.org/multipage/scripting.html#restrictions-for-contents-of-script-elements).

A design with easier-to-maintain boundaries is:

~~~text
HTML contains page structure and fixed JavaScript.
    → JavaScript fetches data from a JSON endpoint.
    → JSON parser creates values.
    → Values are assigned to appropriate text/properties.
~~~

Example:

~~~javascript
async function loadProfile() {
    const response = await fetch("/api/profile", {
        headers: { Accept: "application/json" }
    });
    if (!response.ok) {
        throw new Error("PROFILE_UNAVAILABLE");
    }

    const profile = await response.json();
    if (typeof profile.displayName !== "string") {
        throw new Error("INVALID_PROFILE_RESPONSE");
    }

    document.querySelector("#profile-name").textContent =
            profile.displayName;
}
~~~

The endpoint must serialize a JSON document per contract and return the appropriate media type. Do not HTML-encode every string in JSON just because the client will later display it on the web. The client must still choose the right sink when using parsed values.

If the architecture requires embedding a string into an inline script, use the mechanism documented by the library or framework for **that exact position**, keeping code and quotes fixed. Do not allow data to become variable names, expressions, code snippets, or event handlers.

Similarly, a valid JSON document placed inside `script type="application/json"` is still subject to how the HTML parser determines element boundaries. A serializer supporting safe HTML embedding or an alternative data-passing approach is required; `type="application/json"` does not remove the HTML layer.

The Java Encoder documentation distinguishes JavaScript inside script blocks, event attributes, standalone resources, and JSON strings, and states the limits of each contract. Do not replace them with a project-guessed "generic JavaScript" encode function. [OWASP Java Encoder — Output contexts and boundaries](https://github.com/OWASP/owasp-java-encoder/blob/main/docs/contexts.md).

## 9. Runtime DOM: creating text differs from generating HTML source

When JavaScript already has a runtime string, it can avoid the HTML parser by assigning to the text of an ordinary element:

~~~javascript
const label = document.querySelector("#profile-name");
label.textContent = profile.displayName;
~~~

The DOM Standard defines setting text content on an Element as creating a text node and replacing child content, not parsing the string as HTML source. [WHATWG DOM — textContent](https://dom.spec.whatwg.org/#dom-node-textcontent).

This differs from:

~~~javascript
label.innerHTML = profile.displayName;
~~~

The second statement instructs the browser to interpret the value as HTML. If the goal is solely displaying a name, it opens an unnecessary context.

Do not call `textContent` an "HTML encoder." This API sets text directly; pre-encoding before assignment causes data to render differently than intended.

The scope of the claim also matters. Setting `textContent` of a `span` holding a display name differs from putting text into a `script` or `style` element with execution semantics. The design must fix the element type and intended use, not merely check the API name.

A value read from `textContent` and then passed to `innerHTML` encounters a different output point. Having passed through a text node does not grant it permission to be HTML in a subsequent step.

Illustrative requirement:

> Client-side profile updates must use approved text nodes or data properties. Do not use HTML-parsing APIs to display fields that have purely textual meaning. Do not decode entities and pass them back into an HTML sink.

## 10. CSS, event handlers, and positions to avoid freeform data

Contextual encoding does not mean every position should accept arbitrary data if an encoder can be found.

For profile status, instead of accepting client-sent CSS source, a set of statuses can be mapped to fixed classes:

~~~javascript
const statusClasses = {
    ACTIVE: "status-active",
    PENDING: "status-pending",
    DISABLED: "status-disabled"
};

const statusClass = Object.hasOwn(statusClasses, profile.status)
        ? statusClasses[profile.status]
        : "status-unknown";

document.querySelector("#profile-status").className =
        "status " + statusClass;
~~~

Data selects a value from an application-managed set; it does not decide selectors, property names, or CSS declarations.

If dynamic style values exist, a dedicated contract per property is needed: e.g., an integer within a range with the application appending the chosen unit. A CSS string encoder is not a validator for widths, an entire `style`, or URLs inside CSS.

For click behavior, keep the handler as fixed code:

~~~javascript
document.querySelector("#show-profile").addEventListener(
        "click",
        () => showProfile(profile.id)
);
~~~

Do not build event handler source by concatenating data into `onclick`. Passing a value into a pre-written function separates data from code; the called function must still have its own contract and controls.

Other positions requiring restriction or specialized handling include tag names, attribute names, HTML comments, `srcdoc` documents, and arbitrary code snippets. Do not accept a requirement to "support encoding for any position" without specifying the actual parser and purpose.

For URLs in CSS, allowed schemes and destinations must also be decided. Switching to a CSSOM API does not automatically validate that the URL fits product policy.

## 11. Sanitization and encoding serve two different goals

Suppose a user enters:

~~~html
<strong>Notice</strong>
~~~

If the field is **plain text**, encoding to display all characters is appropriate. The viewer can see the exact tag-like content.

If the field is **product-supported HTML content**, the goal may be allowing bold text while stripping unapproved structures or capabilities. In that case, an HTML-policy sanitizer is needed, not just output encoding.

The two contracts must be separated:

| Contract | What the user provides | How it is presented |
| --- | --- | --- |
| Plain text | String per data policy | Text, creating no markup from input |
| Rich text HTML | A product-permitted subset of markup | HTML passed through policy-based sanitizer and dedicated sink |

Do not disable autoescape for a field just because its name is `descriptionHtml`. Evidence is needed that the field passed through the proper processing pipeline and has not had unprocessed content concatenated prior to rendering.

Nor does a sanitized HTML fragment thereby become usable as a JavaScript string or arbitrary attribute. When the context changes, a new contract must be evaluated.

For plain text, do not use a sanitizer to strip angle brackets and call that preserving data. Stripping markup and displaying markup as text are two different product behaviors.

Authorization checks to view data and business content controls remain independent. Encoding prevents data from altering syntax at the output point; it does not confirm the viewer is authorized to receive that data.

## 12. Encode at the right point and avoid double encoding

A value often flows through services, mappers, caches, templates, and JavaScript. If every layer "encodes just to be safe," the result may be altered multiple times:

~~~text
Business value:
    A & B

Single HTML encoding:
    A &amp; B

Second HTML encoding:
    A &amp;amp; B
~~~

In this example, the user may see `A &amp; B` instead of `A & B` after HTML parsing.

One must also distinguish double encoding from protecting **two nested contexts**:

~~~text
Wrong:
    HTML encode → HTML encode the same position again.

Intentional:
    Encode URL parameter value
    → build URL using fixed delimiters
    → encode URL for enclosing HTML attribute.
~~~

The order for nested cases moves from the inner language's value to the outer layer's representation. Do not reverse the order intuitively.

A global response filter typically does not know which bytes belong to HTML text, JSON, URLs, or JavaScript. Therefore, "encoding the whole response in one place" can both miss contexts and corrupt data.

The design should establish clear ownership:

| Layer | Illustrative responsibility |
| --- | --- |
| Domain/service | Business values and access control; do not mark arbitrary strings as HTML-safe |
| URL builder | Build and validate URLs per policy |
| HTML template/renderer | Encoding at designated HTML positions |
| JSON serializer | Create JSON documents conforming to contract |
| Client component | Choose text/property/sink matching the received value |
| Rich text renderer | Accept only appropriate artifacts from policy-based sanitizer |

If a framework provides "raw," "safe HTML," or equivalent bypass mechanisms, every usage must have a clear justification and data source. Do not use them to quickly patch double encoding without identifying the layer that encoded erroneously.

## 13. Translating design into security requirements

An illustrative requirement set for the profile page:

| ID | Requirement | Risk addressed | Acceptance evidence |
| --- | --- | --- | --- |
| CTX-001 | Every output point of user fields has an identified context | Using wrong mechanism | Mapping field → sink → parser → mechanism |
| CTX-002 | Display name in HTML is text | Markup creation from data | Accurate DOM text, no elements added from name |
| CTX-003 | Text attributes have fixed names and quoted/encoded values when generating HTML | Breaking out of attribute value | Input with quotes creates no new attributes |
| CTX-004 | URL components are built separately from URL structure | Unintended parameter splitting | Query receives exact original value, no added parameters |
| CTX-005 | Overall URLs comply with navigation policy | Accepting out-of-scope schemes/destinations | Disallowed URLs rejected or not rendered as links |
| CTX-006 | Do not embed user text as JavaScript code | Data becoming code | Fixed script/handler, data flows via data channel |
| CTX-007 | JSON is serialized and transmitted per contract | Using HTML encoding instead of serialization | JSON parses and preserves values |
| CTX-008 | DOM text updates do not use HTML-parsing sinks | DOM injection | Components use approved text/value sinks |
| CTX-009 | Dynamic CSS follows allowed value sets or types | Unintended CSS alteration | No arbitrary selectors/declarations accepted |
| CTX-010 | Rich text has a dedicated sanitizer flow | Granting HTML capability to plain strings | Plain text and rich text artifacts are not mixed |
| CTX-011 | Do not double encode or decode into an unprotected new sink | Display corruption or re-interpretation | Special character cases preserved across consumers |
| CTX-012 | Changing sink or template requires updating the encoding contract | Loss of protection during refactoring | Mapping and regression cases updated |

In the CTX-001 mapping, "source is database" is insufficient to mark data safe. One must consider who can write and the current context consuming the value.

Do not accept the requirement merely by having an encoder library in dependencies. Each output point must be proven to actually invoke the right mechanism or be properly protected by the framework.

If the same field appears on a user HTML page and an admin page, both are in scope. Stored content can have greater impact in a high-privilege UI if that location uses a different sink.

## 14. Acceptance criteria based on post-parse semantics

The table below describes required test cases for the example, not executed results:

| Case | Data or condition | Expected outcome |
| --- | --- | --- |
| T01 | `Lan & Minh <Ops>` in name | Text displays accurately; no `Ops` element created |
| T02 | Name with `"`, `'` and `&` | Does not break out of attribute; accurate DOM value |
| T03 | String `<b id="encoding-canary">x</b>` in plain text field | Does not create `b` element from data |
| T04 | Original input is literal text `&lt;b&gt;` | Displays exact original characters; does not auto-decode into markup |
| T05 | Valid Vietnamese name and emoji | No charset corruption or out-of-policy content loss |
| T06 | Query containing `A&B+C #x/?` | Server receives intended single `q` value; no added parameters from data |
| T07 | Complete URL with out-of-policy scheme | Does not become an allowed link merely because it was encoded |
| T08 | `title` value with quotes and angle brackets | Single fixed `title` attribute, no new attributes |
| T09 | Client assigns name via `textContent` | Accurate text; no entities visible from redundant pre-encoding |
| T10 | JSON containing valid quotes, backslashes, and newlines | Serializer/parser preserves string value |
| T11 | Data with script-closing-like sequence in supported embed channel | Does not prematurely end `script` element or alter page structure |
| T12 | Client changed from `textContent` to `innerHTML` | Regression test must detect contract violation |
| T13 | Style status outside allowed set | Uses agreed fallback, creates no CSS source from input |
| T14 | Policy-compliant rich text | Permitted formatting renders properly via sanitizer flow |
| T15 | Plain text passing through service/cache/template | Not HTML-encoded multiple times |
| T16 | Rendered value read back and used elsewhere | New output point still applies its matching contract |
| T17 | Same data on admin page | Protected properly at admin page's sink |
| T18 | Autoescape bypass mechanism appears during refactoring | Has source evaluation and evidence for intended usage |

Markup cases can use a harmless canary element to observe DOM modification without executing code or affecting real accounts.

For HTML text, inspect text content and DOM structure. For attributes, inspect both value and attribute list. For URLs, parse the link and inspect the parameter set and post-decode values. Such evidence is stronger than searching for an entity string in the response.

Do not lock tests onto a single escape format if the library allows multiple equivalent representations. Conversely, if the product relies on exact bytes for caching or signatures, that contract must be managed separately when upgrading libraries.

CSP or other mitigation controls can support defense, but a case where "no code ran because policy blocked it" does not prove encoding preserved structure. Data boundaries and parser behavior must be observed.

## 15. Anti-patterns that break context boundaries

**A single escape function for all outputs.** The function name does not indicate whether it protects HTML text, attributes, JavaScript, or URLs.

**Encode at input and store as canonical data.** Consumers lose information about the original value and representation intent.

**Assume an HTML-encoded URL is a permitted URL.** Attribute syntax and navigation policy are two distinct decisions.

**Use a JSON serializer and insert straight into any script block.** Valid JSON does not automatically resolve the outer HTML layer.

**Pre-encode before `textContent`.** Text-creation APIs do not want data as HTML source.

**Use an attribute encoder for event handlers.** The value carries an additional JavaScript context and execution behavior.

**Use a CSS string encoder for entire declarations or arbitrary measurements.** The narrow context supported by the encoder does not represent the entire CSS language.

**Disable autoescape to fix a display bug.** You may be removing output protection instead of fixing the layer that double-encoded.

**Trust data because another screen rendered it safely.** Changing the usage location changes the contract.

**Decode on the client and pass into an HTML sink.** Decoding may expose data to the parser in a new representation without protection.

Contextual encoding begins with the question: which component is about to interpret this value, and in which syntactic position? Security requirements must keep that answer concrete for every output point while preserving valid data and separating encoding from authorization, URL policy, sanitization, and business validation.
