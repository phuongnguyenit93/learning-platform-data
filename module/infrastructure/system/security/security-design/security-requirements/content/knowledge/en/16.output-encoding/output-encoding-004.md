# JavaScript encoding

## 1. Data must remain data when entering the browser

JavaScript encoding in security design is the representation of data appropriate for the JavaScript context it enters, so that data does not alter program structure unexpectedly. However, a more easily verifiable protection in many flows is not constructing JavaScript source using data from outside the trust boundary in the first place.

For example, an application wants to display a username. If the server builds a snippet like the following by directly substituting a placeholder, the username is being placed into JavaScript syntax:

```javascript
// Illustrates a source insertion position, not a safe implementation pattern.
const displayName = '<USER_VALUE>';
```

A value containing quotes, backslashes, or newlines can break the intended grammar of the source snippet. Merely checking that the name does not contain a familiar keyword does not guarantee preservation of program grammar.

If that same name is fetched via a JSON API and then assigned via `textContent`, the data never needs to become JavaScript source. This is an important architectural distinction when writing security requirements.

Requirements should not stop at "escape input for JavaScript." They must specify where data enters, which parser reads it first, which serializer or API protects the boundary, and what evidence demonstrates data does not become executable code.

## 2. Different contexts do not share a single encoder

| Data position | Interpreting layers involved | Design direction |
| --- | --- | --- |
| Separate JSON response | JSON parser | Standard JSON serialization, return proper media type, use JSON parser |
| Runtime data assigned to DOM text | JavaScript runs fixed code then DOM receives text | Use APIs like `textContent` for plain text content |
| String literal in inline script | HTML parser then JavaScript parser | Prefer moving data to a separate channel; if retained, protect both contexts |
| JavaScript template literal | Backtick syntax and expression interpolation | Do not use data to construct source; ordinary string encoders do not automatically protect this position |
| Inline event handler | HTML attribute then JavaScript | Use event listeners with fixed code, separate data from handler source |
| URL capable of executing code | URL policy and browser handling mechanism | Do not allow untrusted data to determine an executable URL |
| `application/json` data block in HTML | HTML parser then JSON parser when read by application | Serialize JSON and protect the HTML script element boundary |
| `data-*` attribute | HTML attribute then String value in DOM | Encode per HTML attribute; do not treat read-back values as JavaScript source |

The label "JavaScript encoding" does not make every row in the table the same problem. A JavaScript string encoder does not automatically protect HTML attributes. Syntactically valid JSON is also not automatically safe when embedded in every position of an HTML page.

## 3. HTML parser can terminate a script before the JavaScript parser

An HTML page with an inline script has its element boundaries determined by the HTML parser before the script content is executed as JavaScript. A string resembling a script closing tag has meaning at the HTML layer, even if the author thinks it sits merely inside a JavaScript string.

That creates two distinct responsibilities:

1. Keep values from breaking out of the data structure or string that JavaScript will interpret.
2. Keep content from terminating or altering the region being processed by the HTML parser.

Escaping only quotes for JavaScript does not prove the second responsibility. Conversely, HTML-encoding all JSON or source does not automatically produce a valid program or JSON value.

A script tag containing non-executing JSON still resides inside the HTML document. Setting `type="application/json"` changes how the content is used, but does not remove the responsibility of protecting element boundaries from data content.

```mermaid
flowchart TD
    A[Server serializes data] --> B[HTML page is returned]
    B --> C[HTML parser determines elements and script boundaries]
    C --> D[Fixed code reads data block text]
    D --> E[JSON parser creates application values]
    E --> F[DOM API receives data in proper role]
```

If data has already broken the boundary at the HTML parser step, a JSON parser running afterward cannot undo the fact that the document was parsed differently than intended.

## 4. Preferred design: fixed JavaScript and separate JSON API

An easily verifiable structure places code in application-managed JavaScript assets, while data is fetched through a JSON endpoint. The data response is not concatenated into programs.

For example, the server returns:

```http
Content-Type: application/json
```

with a body produced by a JSON serializer. Client-side JavaScript uses the JSON parser and validates the data contract before use:

```javascript
async function loadProfile() {
  const response = await fetch('/api/profile', {
    credentials: 'same-origin',
    headers: { Accept: 'application/json' }
  });

  if (!response.ok) {
    throw new Error('PROFILE_LOAD_FAILED');
  }

  const profile = await response.json();
  if (profile === null || typeof profile !== 'object' ||
      typeof profile.displayName !== 'string' ||
      profile.displayName.length > 256) {
    throw new Error('PROFILE_CONTRACT_INVALID');
  }

  const target = document.getElementById('display-name');
  if (target === null) {
    throw new Error('DISPLAY_TARGET_MISSING');
  }

  target.textContent = profile.displayName;
}
```

The code does not use `eval()`, does not build functions from strings, and does not pass the username into an HTML-parsing call. A name containing quotes or code-like strings remains a String assigned to the element's text.

The `length` limit in the example is the number of JavaScript UTF-16 code units, not user-perceived characters. Full name policies and server-side response limits must be specified separately; client-side checks do not replace server-side controls.

The JSON parser handles only data syntax. If subsequent code takes a JSON field and passes it to `innerHTML`, `eval()`, or another sensitive API, the risk reappears at that usage site. A separate JSON channel does not make every String in the response safe for every sink.

## 5. When initialization data is needed directly in HTML

Some pages need data alongside the HTML response to initialize the UI. You can use a data block with a fixed ID, then have fixed code read and parse the data.

```html
<script type="application/json" id="profile-data">
{"displayName":"Minh","notice":"A \u003C B"}
</script>
<script src="/assets/profile.js" defer></script>
```

Code in the asset can read:

```javascript
const dataBlock = document.getElementById('profile-data');
if (dataBlock === null) {
  throw new Error('PROFILE_DATA_MISSING');
}

const profile = JSON.parse(dataBlock.textContent);
if (profile === null || typeof profile !== 'object' ||
    typeof profile.displayName !== 'string') {
  throw new Error('PROFILE_CONTRACT_INVALID');
}

const target = document.getElementById('display-name');
if (target === null) {
  throw new Error('DISPLAY_TARGET_MISSING');
}
target.textContent = profile.displayName;
```

In the HTML sample, `\u003C` is a JSON escape. After `JSON.parse()`, the value of `notice` is `A < B`. This escape preserves the data value while keeping a literal `<` character out of the data block content.

To use this pattern, the serializer contract for the data block must ensure no literal `<` character originating from data appears inside the embedded JSON. That prevents data from forming the opening of a script closing tag or related HTML structures in this region.

Do not HTML-encode JSON into strings like `&quot;` and assume the JSON parser will treat them as quotes. Script content does not follow the same entity decoding rules as ordinary HTML text. Produce the right JSON artifact for the data block rather than adding an HTML entity decoding step to fix a wrong-context artifact.

If the template engine enables autoescape by default, a clearly scoped integration point is needed to insert the exact artifact produced by the data block serializer. Do not grant "raw HTML" permission to every String in the model just to solve this case.

## 6. Java illustration: two output types with separate contracts

The following example uses Jackson's common JSON serializer API for illustration; it assumes the project already provides and configures an appropriate `ObjectMapper`. The lesson does not require changing project dependencies.

The DTO contains only String data. The serializer must generate standard JSON from the DTO, without using raw serializers or user-controlled source insertion mechanisms.

```java
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.Objects;

public final class ProfileJsonOutput {
    private final ObjectMapper json;

    public ProfileJsonOutput(ObjectMapper json) {
        this.json = Objects.requireNonNull(json);
    }

    public String forJsonResponse(ProfileView view)
            throws JsonProcessingException {
        return json.writeValueAsString(view);
    }

    public String forHtmlJsonDataBlock(ProfileView view)
            throws JsonProcessingException {
        String serialized = json.writeValueAsString(view);

        // Escape for JSON placed inside a script data block.
        // This output is not a generic encoder for all HTML/JS positions.
        return serialized.replace("<", "\\u003C");
    }

    public record ProfileView(String displayName, String notice) {
    }
}
```

The order here matters:

1. The JSON serializer handles object structure and proper escaping for Strings.
2. The replacement runs on already-serialized JSON, converting every literal `<` into the JSON escape `\u003C`.
3. That JSON is inserted solely into the data block content according to the published pattern.
4. The client reads text and runs `JSON.parse()` exactly once.

In standard JSON, a literal `<` character can only appear inside String content, never as a JSON structural token. Replacing it with an equivalent escape after serialization preserves the value upon re-parsing. This is a specifically scoped transformation, not a custom rewrite of an entire JSON serializer.

If an input String is transformed into the characters `\u003C` beforehand and then passed to the serializer, the serializer may escape the backslash to preserve it as literal text. In that case, the resulting data will differ from the original intent. Therefore, specify clearly which operation runs on values and which runs on the serialized artifact.

A real implementation also needs DTO limits, post-transform output size limits, error handling, and tests against the deployed serializer configuration. If changing serializers, adding custom serializers, or changing DTO types, re-verify the contract.

The output of `forHtmlJsonDataBlock()` must not be reused as an encoded HTML attribute, an event handler, or an arbitrary JavaScript source snippet. The method name is intentionally tied to the exact context protected.

## 7. Positions to avoid placing data into source

### 7.1. Inline event handlers

An attribute like `onclick` creates a nested context between an HTML attribute and JavaScript. Escaping quotes for HTML alone does not prove the inner data is safe as handler source.

A more verifiable design uses an element with a fixed ID or key, then registers the handler using application-managed code:

```javascript
const button = document.getElementById('show-profile');
button.addEventListener('click', () => {
  const target = document.getElementById('display-name');
  target.textContent = currentProfile.displayName;
});
```

The example assumes elements exist and `currentProfile` meets the data contract. Data is not concatenated into the handler body. If an ID is needed for a subsequent operation, keep it in application state or a contracted data attribute, and handle it as a value.

### 7.2. Template literals and interpolation

Template literals using backticks have expression interpolation syntax. A mechanism that escapes only single or double quotes does not automatically protect data inserted into this form of source.

The requirement should prohibit generating code by substituting data into program template literals. When only runtime text creation is needed, concatenating or interpolating Strings that are already values in fixed code is not the same as recompiling the result into a program.

### 7.3. `eval`, function constructors, and string-accepting timers

Do not use JSON or data fields as input to source execution mechanisms. JSON must be parsed with a JSON parser, never used as an excuse to call `eval()`.

Timers or callbacks should accept code-managed functions rather than strings containing code. When data must influence behavior, use choices explicitly mapped to defined operations rather than letting data dictate the source of the operation.

### 7.4. URLs can carry execution directives

Assigning a String to a URL attribute is not merely a quote-escaping problem. Appropriate scheme and destination policies are needed. A value can still be inappropriate even if it does not break out of HTML attribute quotes.

For data-supplied links, specify which URLs are permitted and how to construct, parse, and serialize them. Do not use the notion of "JavaScript-encoded" as proof of URL validity.

## 8. Data from databases, APIs, and third parties still needs the right sink

A stored string carries no built-in safety guarantee for JavaScript. That data may come from user profiles, legacy imports, CMS, or partners, and then be displayed on a higher-privileged admin page.

Input validation maintains a field's value domain, while output encoding protects how the field is interpreted at the output point. Do not ban all quotes in names solely to make inserting names into script source more convenient.

Responses from internal services are also not automatically executable source. An endpoint may return valid JSON while client-side code still uses the wrong sink. Track values through to the final DOM, URL, or execution operation.

If a UI library exposes APIs accepting HTML or templates, distinguish them from APIs accepting plain text. Method names like `render()` or `setContent()` are not enough to know whether data is parsed into active content.

## 9. Translating design into security requirements

A requirement set for the profile page can be written as follows:

```text
SEC-JS-01: User data must not be concatenated into JavaScript source.
SEC-JS-02: Client-side code retrieves data via a JSON parser and validates required schemas.
SEC-JS-03: Do not use eval or source-compilation mechanisms to process JSON data.
SEC-JS-04: Plain text is assigned via an appropriate text sink, not an HTML-parsing API.
SEC-JS-05: Script data blocks use a serializer contracted not to emit literal < from data into the block.
SEC-JS-06: Do not insert data into inline event handlers or template literal source.
SEC-JS-07: Encoders or serializers are selected matching the exact final context.
SEC-JS-08: Data serialized for one context must not be marked generically safe.
SEC-JS-09: URLs are validated against scheme and destination policy independently of escaping.
SEC-JS-10: Serialization or parsing failures do not fall back to executing source.
SEC-JS-11: Data and output limits are enforced using published units.
SEC-JS-12: Preview paths, admin paths, and stored data maintain the same data/code boundary.
```

Requirements must have owners: the server serializer protects data artifacts; the template integrates artifacts at exact positions; client code uses the right parser and sink; application services enforce read authorization; the platform provides supplementary layers per policy.

A field output to multiple places requires multiple context mappings. For instance, `displayName` used in HTML text, a data attribute, and a JSON file should not share a vaguely pre-encoded value.

## 10. Designing test evidence

This section describes criteria to verify requirements, not a content QA run or execution of a project test suite.

### 10.1. Serializer and round-trip tests

Cases are needed containing single quotes, double quotes, backslashes, newlines, accented characters, and non-BMP code points. For standalone JSON, parsing the output must recover the exact data value per contract.

For HTML data blocks, add strings resembling script boundaries and structures the HTML parser can recognize. Harmless sentinels such as a script closing tag string followed by a non-executing marker element can be used in a controlled test environment.

| Scenario | Expected property |
| --- | --- |
| Name containing quotes and backslashes | Syntactically valid JSON, recovers exact String |
| Data with newlines | Does not break JSON structure or fixed source |
| Data resembling interpolation syntax | Remains data, not compiled into an expression |
| Data containing script closing tag with mixed casing | Does not close the data block or create unintended elements |
| Data containing `<` and HTML comment-opening-like sequences | Emits no literal `<` from data into the block per contract |
| Stored data read onto admin page | Still passes through corresponding serializer and sink |
| Invalid JSON or schema | Controlled error, no fallback to `eval` or HTML insertion |

If code points that behave differently across JavaScript environments or source-processing tools are supported, test suites must reflect the environments supported by the product. Do not substitute a single assumption about all parsers for an actual compatibility matrix.

### 10.2. Browser testing for HTML contexts

A unit test calling only `JSON.parse()` on a String does not prove the HTML parser preserves data block boundaries. Inspect the complete HTML page in a browser to confirm DOM structure is not altered unexpectedly.

Properties to observe include expected count of script elements, absence of sentinel elements outside data, accurate displayed content, and no execution behavior originating from data fields.

Do not rely solely on "no alert popped up" or "no console errors." Data can corrupt document structure without producing an obvious visible effect. Tests must assert exact boundaries and sinks.

### 10.3. Testing real execution paths

Test standard pages, previews, admin interfaces, and shared components. One path using `textContent` properly does not prove another component avoided `innerHTML` for the same data.

If the template engine has a raw output mechanism, confirm only artifacts generated by contracted serializers pass through that integration point. A wrapper type or variable name like `safeJson` does not inherently prevent a developer from wrapping an arbitrary String into the same raw output path.

When changing libraries, custom serializers, or hydration mechanisms, re-verify context assumptions. Data from an API can be placed into template source by a downstream layer if not traced to the final sink.

## 11. Supplementary defense layers and their limits

Browser policies such as CSP can reduce certain unintended execution paths when properly designed and deployed. It does not replace keeping data out of source, choosing the right serializer, or avoiding dangerous sinks.

Similarly, a nonce or an allowed asset load does not make data concatenated into that asset's code safe. Controlling script sources and controlling data content are responsibilities that must work together.

Platform or framework sink-control mechanisms can help block certain sensitive operations, but require explicit policies and integration tests. Do not rely solely on names like "safe," "trusted," or "sanitized" while ignoring value provenance.

Authorization is also independent of JavaScript encoding. A perfectly serialized JSON response can still leak data if the endpoint returns profiles outside authorized access. Output encoding protects how data is interpreted, not who is permitted to read that data.

## 12. Operations and change review

During reviews, look for places inserting data into inline scripts, inline handlers, template literals, or execution API calls. Also trace points where JSON data is passed into DOM, URLs, or UI templates.

Seemingly simple presentation changes can alter context: moving a name from a text node to an attribute, moving data from a JSON API to an inline script, or swapping a text component for a rich HTML component. Each change requires updating the corresponding encoding requirement and evidence.

Serialization and parsing errors should have stable error codes and correlation IDs where appropriate. Do not log entire sensitive models or reflect unprocessed payloads into an HTML error page. Observability and error paths are also data output points requiring contracts.

A good JavaScript encoding design keeps code managed by the application and data in semantically clear channels. When data must be embedded into HTML, the design identifies both the HTML boundary and the associated JSON or JavaScript boundary, then verifies that the browser still receives data in its proper role at the final sink.
