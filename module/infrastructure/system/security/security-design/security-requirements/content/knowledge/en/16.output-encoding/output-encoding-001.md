# Output encoding requirement

## 1. What must the requirement guarantee?

Output encoding is representing data according to the rules of the output context so that the receiving parser does not interpret the data as unintended structure or code.

For example, a display name containing a less-than sign must not create a new HTML element. A note containing quotation marks must not break out of an attribute value. A search value must not inject another parameter into a URL.

The category of improper output encoding or escaping flaws is described in [CWE-116](https://cwe.mitre.org/data/definitions/116.html). For web interfaces, the risk is commonly associated with XSS, but output contracts also appear across many other formats and channels.

In a security requirements specification, stating "all data must be escaped" is not sufficient. It is necessary to specify:

- Which data can be influenced by untrusted parties.
- Which context it is placed into at output time.
- Which parser will process the output.
- Which mechanism keeps data in the data position.
- Which contexts prohibit direct insertion.
- Which evidence proves both safety and display semantics.

This lesson uses a hypothetical customer support portal. Display names, ticket titles, and notes may come from users, integrated systems, or stored data. These values appear on customer pages, admin pages, HTML emails, and JSON APIs.

## 2. Do not conflate different mechanisms

| Mechanism | Question addressed | Does not automatically guarantee |
| --- | --- | --- |
| Input validation | Does the value conform to the business contract? | Safety for every output context |
| Character encoding such as UTF-8 | How are characters represented as bytes? | Characters will not be parsed as HTML or script syntax |
| Contextual output encoding | Does data preserve its role in the target parser? | Access authorization or URL validity |
| Serialization | Is the object represented in the proper exchange format? | Safety when embedding that format into another context |
| HTML sanitization | Which markup is retained according to policy? | Suitability for use in all other contexts |
| Encryption | Who can read the data without the key? | That decrypted data is safe at the render point |

For example, a person's name containing an apostrophe or an `&` character may be completely valid for business purposes. Blocking all special characters is not an appropriate default requirement for a name field.

Conversely, using UTF-8 to return a response does not make a string with a less-than sign automatically safe as HTML text. Character encoding and contextual output encoding solve two different layers.

The requirement should specify both when needed: the response uses a consistent charset, and each value is placed into the proper data context of the format.

## 3. Source, output point, and parser model

### 3.1. Stored data can still be untrusted

In the support portal, the sources to consider include:

- Names and notes entered by customers.
- Content from webhooks or partners.
- Uploaded filenames.
- Data imported from legacy systems.
- Error messages containing part of a request.
- Configuration data editable via admin tools.

A value residing in a database does not automatically become trusted markup. If stored today and rendered on an admin page next week, it still requires control at next week's output point.

Nor should data entered by one staff member be considered safe for all colleagues. Permission to edit content does not implicitly include permission to execute code in the viewer's session.

### 3.2. One value can flow to multiple contexts

```mermaid
flowchart LR
    A[Display name as data] --> B[HTML text on page]
    A --> C[title attribute value]
    A --> D[JSON API]
    A --> E[HTML email]
    B --> F[HTML text context mechanism]
    C --> G[Quoted attribute mechanism]
    D --> H[JSON serializer]
    E --> I[Email template with appropriate escaping]
```

There is no single "already safe" string shared across all branches. Output encoded for HTML text should not automatically flow into JavaScript, URLs, or JSON.

The contract must track both server-side output points and subsequent client-side data usage in the browser.

## 4. Choosing mechanisms by context

OWASP distinguishes HTML text, attributes, JavaScript, CSS, URLs, and dangerous locations; see the [XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

The table below shows an illustrative policy for the support portal. It prioritizes reducing contexts that can hold code rather than expanding a generic escape function.

| Usage location | Example system requirement | Pitfall to avoid |
| --- | --- | --- |
| Text inside p, span, td | Template HTML text escaping or DOM text creation API | Concatenating data into an HTML string and parsing it |
| Ordinary title or value attribute | Fixed attribute name; value enclosed in quotes and attribute-encoded | Unquoted attributes |
| Content of a text input in DOM | Assign to value using an appropriate API | Building the entire input element from an uncontrolled string |
| Search URL parameter | Build URL from trusted structural parts and properly encoded component value | Concatenating raw data directly into a URL string |
| Full user-supplied URL | Parse, apply scheme/destination policy, then handle in usage context | Treating percent-encoding as URL validation |
| JavaScript or event handler | Use fixed code with separate data | Inserting data as an expression or code body |
| Dynamic CSS | Map business choices to approved classes or values | Accepting arbitrary raw CSS snippets |
| Intentional rich HTML | Sanitizer with a dedicated markup policy | Rendering raw just because an editor outputs HTML |
| JSON API | Appropriate serializer and media type | Manually concatenating JSON strings or using HTML escape instead of a serializer |

Tag names, attribute names, function names, and stylesheet structure are positions that can control how parsing works. The example system does not allow arbitrary data to determine them.

If an exception is needed, there must be a dedicated requirement for the use case and the relevant parser; do not apply a generic safe label and ignore the context.

## 5. Example of preserving text semantics

Suppose the display name is:

```text
Lan & <team> "QA"
```

When placed into the content of an HTML paragraph, a valid representation may be:

```html
<p class="display-name">Lan &amp; &lt;team&gt; "QA"</p>
```

After the browser parses it, the user must see the name with the original characters. No `team` element may be created from the data.

The exact output of a library may use equivalent character references. The requirement should not lock onto a single entity spelling if the goal is DOM semantics and post-parse text.

In a quoted attribute, characters related to the delimiter must be handled according to the attribute encoder's contract. Do not treat the HTML text encoding example above as automatic evidence for every attribute.

A name that already contains the character sequence `&lt;` must be interpreted according to the data contract. If it is the original text, the user must see that exact sequence; do not repeatedly decode it to turn it into another character or markup.

## 6. Encode at the output boundary, not via a global filter

### 6.1. Business data and output representation

In the example system, text data is managed in its validated business form. When rendering, the component that knows the target context applies the corresponding mechanism.

```text
Business value
    -> HTML text: representation for HTML text
    -> JSON response: JSON serializer
    -> URL query value: representation for URL component
```

Do not HTML-encode every field before storage and assume all consumers are protected. Doing so can:

- Cause JSON APIs to return HTML representations instead of business values.
- Create double encoding when templates perform further escaping.
- Fail to protect consumers that place data into a different context.
- Force downstream layers to decode in order to fix display, creating additional interpretation points.

If a pre-rendered document or sanitized rich HTML must be stored, it requires its own data type, policy, and contract. Do not mix processed documents with plain text fields without distinction.

### 6.2. Autoescape scope must be verified accurately

A template engine can help escape by default, but the implementation team still must know:

- Which mechanism is enabled per template type.
- Which APIs output raw or bypass escaping.
- Whether the framework validates URL schemes or only encodes characters.
- Whether third-party components convert data into HTML.
- Whether the client reads rendered data and re-parses it.

Do not disable page-wide autoescape to fix a single field displaying entities. Locate the exact boundary where repeated encoding occurred and fix the contract there.

### 6.3. Do not build a custom replace chain for everywhere

Replacing a few characters with entities can miss contexts, Unicode, or processing order. Even when using a chosen library, it must be invoked with the right API and contract.

The OWASP Java Encoder documentation describes methods per target parser and requires maintaining proper boundaries; see [Output contexts and boundaries](https://raw.githubusercontent.com/OWASP/owasp-java-encoder/main/docs/contexts.md).

The requirement should specify the approved class of mechanisms, not merely require a library name to appear in the dependency list.

## 7. Java example: HTML text and ordinary attributes

The code below illustrates an HTML output point with fixed structure. It uses a Writer to make clear which context each value enters.

```java
import java.io.IOException;
import java.io.Writer;
import java.util.Objects;
import org.owasp.encoder.Encode;

public final class ProfileHtmlWriter {
    private ProfileHtmlWriter() {
    }

    public static void writeProfile(
            Writer html,
            String displayName,
            String note
    ) throws IOException {
        Objects.requireNonNull(html, "html");
        Objects.requireNonNull(displayName, "displayName");
        Objects.requireNonNull(note, "note");

        html.write("<section><p class='display-name'>");
        Encode.forHtmlContent(html, displayName);
        html.write("</p>");

        html.write(
                "<input type='text' name='note' value='"
        );
        Encode.forHtmlAttribute(html, note);
        html.write("'></section>");
    }
}
```

The `forHtmlContent` and `forHtmlAttribute` APIs along with Writer overloads are illustrated in the [official OWASP Java Encoder usage guide](https://raw.githubusercontent.com/OWASP/owasp-java-encoder/main/docs/usage.md).

Assumptions of the example:

- `html` is a stream generating an HTML document with the proper charset and media type.
- Fixed structural parts are managed by the application.
- `displayName` and `note` are business data, not pre-HTML-encoded.
- Tag names, attribute names, and quotes do not come from users.
- Data is not routed into event handlers, CSS, or URLs merely by changing an attribute name.
- An integration layer does not further escape the entire HTML fragment only to open a raw sink elsewhere.

This is a manual rendering example at a specific boundary. If the system uses a suitable autoescaping template, preserve the template contract and pass business data into it, avoiding repeated encoding.

The code does not check profile view authorization, business length limits, or note content policies. Output encoding does not replace those requirements.

## 8. Client-side DOM: choose sinks that keep data as text

A JSON API can return `displayName` safely in JSON format. The frontend must still use that value in the proper context.

For ordinary text display elements:

```javascript
const nameNode = document.querySelector("#display-name");
nameNode.textContent = profile.displayName;
```

`textContent` on an ordinary content element replaces content with text; semantics are specified in the [DOM Standard](https://dom.spec.whatwg.org/#dom-node-textcontent).

Do not HTML-encode the value before assigning `textContent` just to display characters. Passing an entity-encoded string may cause the user to see the literal entities instead of the intended text.

The key point is the element context. Assigning text into a `script` or `style` element has different semantics than `p` or `span`. Do not generalize that every operation containing the word "text" protects every usage.

For input fields:

```javascript
const noteInput = document.querySelector("#note");
noteInput.value = profile.note;
```

Contrast with a counterexample:

```javascript
// Counterexample: data is passed to the HTML parser.
container.innerHTML = profile.displayName;
```

A safe server rendering step does not protect a new HTML parse on the client. The requirement must follow data to its final usage, including admin components, tooltips, previews, and error messages.

## 9. URLs require semantic checks and proper component encoding

### 9.1. A query value differs from a full URL

For an internal search feature, the URL structure can be kept fixed by the server or frontend; only the `q` value is data.

Example using the browser URL API:

```javascript
const url = new URL(
  "/people/search",
  window.location.origin
);
url.searchParams.set("q", query);

searchLink.href = url.href;
searchLink.textContent = "Search directory";
```

Here the path and origin are chosen by the application contract. `query` does not determine the scheme or navigation destination.

If the URL is inserted into HTML source rather than assigned via a DOM API, it must also be represented for a quoted HTML attribute. If the template already handles that, do not pre-HTML-encode it manually.

### 9.2. Full URLs require a dedicated policy

A percent-encoded string does not automatically become an allowed URL. For user-supplied links, the requirement must define allowed schemes, hosts, ports, relative forms, and destination restrictions per use case.

Successful parsing only proves the string was accepted by the parser. It does not prove the destination is permitted or that an executable scheme has been excluded.

In Java, `URLEncoder` has the `application/x-www-form-urlencoded` contract and represents spaces as plus signs. It is not a validator or general encoder for an entire URL; see [Java SE 17 URLEncoder](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/net/URLEncoder.html).

Do not percent-encode an entire URL expecting its structure to remain intact, nor concatenate multi-encoded parts without knowing each part's contract.

## 10. JavaScript, JSON, and nested contexts

### 10.1. Valid JSON is not automatically safe in HTML

A JSON serializer is responsible for producing data according to the JSON format. JSON and UTF-8 interchange rules are described in [RFC 8259](https://www.rfc-editor.org/rfc/rfc8259.html).

If JSON is returned as a separate data response, the consumer parses it and uses a safe sink for each value. This is the choice for the example support portal.

If JSON is embedded into an HTML document, an enclosing HTML parser comes into play. A serializer that only guarantees valid JSON does not necessarily protect the boundaries of its containing element.

Even a non-executing data block inside a `script` element is subject to HTML tokenization rules. The HTML Standard describes script element content restrictions at [Restrictions for contents of script elements](https://html.spec.whatwg.org/multipage/scripting.html#restrictions-for-contents-of-script-elements).

Therefore, if embedding is used, the requirement must choose a serialization mechanism configured for that context and verify the entire template. Do not simply replace one quote character per field and consider the document safe.

### 10.2. Data must not become code

The example system's policy prioritizes:

- Fixed JavaScript managed as application code.
- Data exchanged via APIs or approved data mechanisms.
- Event handlers registered via fixed code.
- Never using user data as function names, expressions, or event handler bodies.
- Never passing data into `eval` or APIs that evaluate strings as code.

If a legacy system must place a value into a JavaScript string, a contract is needed for the exact literal, its enclosing context, and the HTML parser if present. "JavaScript-escaping" does not permit arbitrary insertion into any program position.

### 10.3. Multi-layer encoding must follow actual structure

Do not use a fixed chain of encoders for all outputs. For nested languages, identify the inner and outer parsers, represent each layer properly, and preserve approved boundaries.

A recognizable example is a URL inside an HTML attribute: the query value must be represented as a URL component, and then the complete URL must be properly placed in the HTML source attribute.

This differs from accidental double encoding of the same HTML layer twice. The requirement must describe the exact contexts rather than merely counting encoder calls.

## 11. Rich HTML is a separate use case

If a note is purely plain text, output encoding keeps characters as display data. If the product lets authors create formatted HTML snippets, encoding all markup would break the intended display feature.

In that case, an HTML sanitizer with an explicit policy is needed:

- Which tags and attributes are retained.
- Which URL schemes and destinations are permitted.
- Whether styles or embedded content are allowed.
- Who may modify the policy.
- When the policy or library changes, how existing content is re-evaluated.

OWASP Java HTML Sanitizer is an example library that applies policy to untrusted HTML; see the [official project page](https://owasp.org/projects/java-html-sanitizer).

Do not use regexes to strip a few tags as a substitute for an HTML parser and sanitizer. Nor sanitize and then concatenate untrusted markup before rendering.

Output accepted as rich HTML in a designated container is not automatically suitable for embedding in attributes, scripts, emails with a different contract, or a template engine with its own expression language.

The requirement should provide a data type or API distinguishing plain text from policy-processed rich content. A variable named `safeHtml` that accepts any string provides no guarantee.

## 12. Illustrative security requirements set

| ID | Support portal requirement | Owner | Expected evidence |
| --- | --- | --- | --- |
| OE-01 | Inventory output points and their corresponding parser contexts | UI and architecture teams | Mapping from source to render point |
| OE-02 | Plain text is rendered as text, creating no markup outside the template | UI team | DOM and post-parse text |
| OE-03 | Attributes have fixed names, quotes, and context-appropriate mechanisms | Template owner | No new attributes generated from data |
| OE-04 | URLs have semantic policies and appropriate component construction mechanisms | UI and domain teams | Schemes/destinations outside policy are rejected |
| OE-05 | No arbitrary insertion of data into code or structural positions | UI platform team | List of prohibited APIs/contexts |
| OE-06 | JSON uses a serializer; consumers protect subsequent usage contexts | API and frontend teams | Valid responses and safe DOM |
| OE-07 | Rich HTML has a dedicated sanitizer and policy | Content team | Post-processing tags, attributes, and URLs |
| OE-08 | Do not store HTML-encoded values in place of plain text to protect all consumers | Data and API teams | Data contract across consumers |
| OE-09 | Default autoescape and every bypass has an owner, scope, and justification | Template platform team | Inventory of raw output points |
| OE-10 | Admin pages, emails, and error paths apply the same context-based principles | Channel owners | Verification cases per channel |
| OE-11 | Charset, Unicode, and malformed encoding have a consistent contract | API and UI teams | Valid text preserves original meaning |
| OE-12 | Libraries and policies are managed, with changes verified | Platform and security teams | Versions, usage scope, and verification results |

Requirements must apply to both direct request data and stored or partner-sourced data.

A framework with default escaping does not make OE-01 or OE-09 unnecessary. Bypasses, raw fragments, and components that alter rendering behavior often account for the remaining risk.

Headers such as `Content-Type` and CSP are related controls. They do not replace context-appropriate mechanisms at data output points.

## 13. A complete requirement ready for implementation

Example of OE-02 for display name:

```yaml
id: OE-02-PROFILE
title: Display name does not alter page structure
scope:
  - Customer profile page
  - Admin profile view page
data:
  field: displayName
  type: Plain text
  sources:
    - User input
    - Partner import
    - Stored data
destinations:
  - HTML text of the name display element
  - DOM text of the profile update component
requiredBehavior:
  - Use context-appropriate autoescape or an approved DOM text API
  - Do not use a raw HTML sink for this field
  - Do not decode entities to fix display before HTML parsing
  - Preserve valid text according to the Unicode contract
  - Do not add tags or attributes from data
evidence:
  - Text with less-than signs, quotes, and ampersands renders accurately
  - Markup-like strings produce only text
  - Client update flow does not re-parse as HTML
owner: Profile UI team
```

This is illustrative requirement content, not an auto-applied framework configuration.

The requirement does not merely say "no JavaScript executes." It also demands that page structure cannot be altered by data. A CSP layer can prevent script execution while HTML is still improperly injected; therefore, the exact property requiring protection must be observed.

## 14. Designing verification criteria

Prepare test data containing no real secrets, including ordinary text, quotes, less-than signs, ampersands, Unicode, and markup-like strings.

A suitable marker for testing plain text:

```text
<b data-probe="text-only">marker</b>
```

If the field is plain text, the viewer must see that exact string. No new `b` element with a `data-probe` attribute may appear from the data.

| Code | Scenario | Required outcome | Evidence |
| --- | --- | --- | --- |
| V-01 | Text containing `&` and less-than sign | Displays original characters accurately | Post-parse text and DOM structure |
| V-02 | HTML-like marker in `displayName` | Produces only text | No new element from marker |
| V-03 | Quotes in attribute value | Does not break out of designated attribute | Actual attribute count and names |
| V-04 | Input already containing entity sequence | Preserves plain text contract | No unintended decoding |
| V-05 | Data stored then rendered on admin page | Applies same mechanism at output point | Admin page DOM |
| V-06 | Frontend updates from JSON API | Uses safe sink per contract | No new HTML parse |
| V-07 | URL query containing `&` or delimiters | Remains a single query value | URL parsed per contract |
| V-08 | Full URL with out-of-policy scheme/destination | Does not become a permitted link | URL policy decision |
| V-09 | Rich HTML with prohibited tag or attribute | Removed or rejected per policy | Post-sanitizer structure |
| V-10 | Data flowing to HTML email | Represented properly for email context | Output and supported clients |
| V-11 | JSON with quotes, backslashes, and Unicode | Valid JSON, accurate value when parsed | Serializer output and parsed data |
| V-12 | JSON embedded in HTML if supported | Does not break containing element boundary | Both HTML parser and JSON parser |
| V-13 | Error message reflecting part of input | Creates no markup or sensitive data exposure | Error response and UI |
| V-14 | Template with raw-output bypass | Only approved exceptions are used | Inventory and call sites |
| V-15 | One value used across multiple contexts | Each point has its matching mechanism | Mapping and per-consumer results |

Do not simply search for an entity string in the response and mark the test case passed. Different representations can yield the same text, while an "escaped" string can still be in the wrong context.

Do not rely solely on UI screenshots. A normal-looking page can still contain unexpected attributes or nodes. Evidence must be appropriate: source, DOM, post-parse values, and consumer behavior.

Nor should CSP be disabled in production environments for testing. Separating evidence for encoding and CSP must be designed within a controlled verification environment.

The table above is a verification plan for the requirement, not a claim that a deployment has run and passed these cases.

## 15. Ownership, exceptions, and operations

Output encoding is often missed at the boundary between the API team and the frontend team:

```text
API team: JSON is properly serialized.
Frontend team: Data comes from an internal API so it can be rendered as HTML.
Result: Neither party takes responsibility for the final HTML parse.
```

The requirement must assign an owner to every output point. An API contract may document a field as plain text, but the consumer must still enforce that contract in the UI.

For raw HTML exceptions, at minimum there must be:

- The specific feature and data field.
- Data sources and principals allowed to edit.
- Sanitizer policy or trusted markup generation mechanism.
- Permitted containers and contexts.
- Owner and verification method.
- Behavior when the library or policy is unavailable.

Do not use the "internal" label to skip escaping on admin pages. Users can traverse customer or partner data before it reaches higher-privileged operators.

When an improper output point is discovered:

1. Identify the data source and all consumers using the same field.
2. Block or fix the problematic sink according to the proper context.
3. Check whether stored data can continue affecting other pages.
4. Fix the contract or bypass that allowed the flaw.
5. Add verification evidence at both server rendering and client updates.
6. Assess affected sessions or data based on incident evidence.

Do not remediate by HTML-encoding the entire database without a data and consumer plan. Doing so can corrupt content meaning while leaving context-mismatched sinks in place.

## 16. Conclusions to avoid

| Inaccurate conclusion | Missing requirement |
| --- | --- |
| "Input is validated so it can be rendered raw" | Mechanism at the output parser |
| "Using UTF-8 means it is safely encoded" | Distinguishing byte encoding from syntax |
| "HTML escape works for all contexts" | Mapping HTML, attributes, URLs, scripts, and other formats |
| "Valid JSON can be placed anywhere in HTML" | Enclosing HTML parser and subsequent consumers |
| "`setAttribute` is always safe" | Attribute name and value semantics must be controlled |
| "Encoded URL allows any scheme" | Scheme and destination policy |
| "Once sanitized, more HTML can be concatenated" | Guarantee must hold after all transformations |
| "With autoescape enabled, raw APIs need no review" | Default scope and exceptions |
| "CSP blocks scripts so encoding is unnecessary" | Structural integrity and sink controls |
| "The more times encoded, the safer" | Each layer must match its context, not blind repeated encoding |

A complete output encoding requirement clearly defines data, output points, parsers, mechanisms, exceptions, and evidence. The goal is to keep data in the role of data at every usage boundary while preserving the content meaning permitted by the product.
