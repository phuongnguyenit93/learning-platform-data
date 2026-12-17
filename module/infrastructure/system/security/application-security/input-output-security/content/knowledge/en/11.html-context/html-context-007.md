# Testing quotes, angle brackets, and ampersands

In HTML, single and double quotes can terminate attribute values; less-than and greater-than signs participate in tag structure; and ampersands can begin character references. If untrusted data is inserted into HTML without context-appropriate handling, ordinary characters in names, notes, or search queries can alter document structure and lead to HTML injection or cross-site scripting (XSS).

Testing these characters verifies that output encoding works at the exact HTML sink. This lesson focuses on HTML text nodes and single- or double-quoted attributes; how to craft test inputs, how to verify results in the browser, how to detect double encoding, and how to integrate these tests into a security pipeline. The examples use benign content to detect structural breakage without executing dangerous code.

## 1. Why test each character group?

HTML is a markup language. The browser parses HTML strings according to tokenizer and tree-builder rules. A character can carry syntactic meaning depending on where it appears.

| Character group | Role in HTML | Risk when data is not properly encoded |
|---|---|---|
| Double quote (") | Delimits double-quoted attribute values | Can terminate the attribute value early and cause the remainder to be parsed as another attribute |
| Single quote (') | Delimits single-quoted attribute values | Can terminate single-quoted attribute values |
| Less-than sign (<) | Starts markup in many HTML parser states | Can open a tag or markup construct |
| Greater-than sign (>) | Closes a tag in tag syntax | Can complete a tag once structure has been broken |
| Ampersand (&) | Starts a named or numeric character reference | Can cause strings to be decoded into different characters when parsed by the browser |

Do not treat these five characters as a one-size-fits-all filter for every location. Their roles depend on HTML text, attribute, URL, JavaScript, CSS, or nested contexts. This lesson focuses on HTML text and HTML attributes. When a value is placed inside a URL attribute like `href`, destination URL validation is also required in addition to HTML attribute encoding.

## 2. Distinguish HTML text nodes and attribute values

The same data can be output in two different HTML positions:

~~~html
<p class="profile-name">Displayed value here</p>
<input value="Attribute value here">
~~~

In an HTML text node, the browser treats content as text until encountering a matching markup construct. The less-than sign has special meaning because it can start a tag. The ampersand can start a character reference. Single and double quotes are normally text characters in a text node, not attribute delimiters.

In an attribute value, the delimiter depends on how the attribute is written:

- For double-quoted attributes, a double quote terminates the value.
- For single-quoted attributes, a single quote terminates the value.
- For unquoted attributes, whitespace and certain characters can terminate or alter how the value is parsed.

Therefore, always write attributes with single or double quotes and let the template engine or an appropriate HTML encoder process the value. Avoid generating unquoted attributes via string concatenation. Encoding for a text node does not automatically substitute for attribute controls, and vice versa.

Example with a display name:

~~~text
Mia "M" O'Neil <Support> & Partners
~~~

This is text data. If placed in a text node, the browser must render it as text. If placed in an attribute, the quote character used to delimit the attribute value must be encoded so it cannot terminate the value early. The ampersand must also be handled so character-reference-like strings are not interpreted unintentionally.

## 3. HTML character references and the role of ampersand

HTML supports named character references such as **&amp;amp;**, **&amp;lt;**, **&amp;gt;**, **&amp;quot;** and numeric character references such as **&amp;#39;** or **&amp;#x27;**. The browser converts valid references into their corresponding characters when parsing HTML.

For untrusted data, ampersands must be encoded in the HTML context so the remainder of the string is not interpreted as an unintended character reference. For example:

| Input data | Common HTML representation | Text value after parsing |
|---|---|---|
| A & B | A &amp;amp; B | A & B |
| &lt;admin&gt; | &amp;lt;admin&amp;gt; | &lt;admin&gt; |
| Tom &amp;lt; Jerry | Tom &amp;amp;lt; Jerry | Tom &amp;lt; Jerry |
| &amp;#x3C;tag&amp;#x3E; | &amp;amp;#x3C;tag&amp;amp;#x3E; | &amp;#x3C;tag&amp;#x3E; |

The third and fourth rows are crucial when testing. If a user literally enters the string **&amp;lt;** or **&amp;#x3C;**, the application must preserve that content as text. If the application decodes entities before rendering, the string can turn into a less-than sign and be interpreted as markup on the next HTML parse pass.

Do not write a simple string replacement function without understanding transformation order. For instance, if you encode `<` into **&amp;lt;** and then replace every ampersand with **&amp;amp;**, the result becomes **&amp;amp;lt;** and the browser renders the entity instead of a less-than sign. That is double encoding caused by wrong replacement order. Use a verified HTML encoder applied exactly once at the sink.

Some character references have different parsing rules in text versus attributes, including semicolon recognition in certain named references. Do not rely on a blocklist or regex to simulate an HTML parser. Testing with a browser or standards-compliant HTML parser reflects real behavior far more accurately.

## 4. Required encoding in HTML text and attributes

A standard HTML encoder converts special characters into character references. The exact form may be named or numeric references depending on the library.

| Character | Example safe representation | Meaning |
|---|---|---|
| & | &amp;amp; | Prevents data from starting a character reference |
| < | &amp;lt; | Prevents data from opening a tag |
| > | &amp;gt; | Commonly encoded alongside `<` for consistent representation |
| " | &amp;quot; | Required in double-quoted attributes |
| ' | &amp;#39; or &amp;#x27; | Required in single-quoted attributes |

In text nodes, quotes generally do not need encoding to protect HTML structure. However, a general-purpose HTML encoder may encode both quote types so it can be used more safely across common HTML positions. This does not mean that same encoder is safe for JavaScript, CSS, URLs, or all attribute types.

A straightforward, testable rule of thumb:

- Use the template engine's auto-escaping for HTML text and ordinary attributes.
- Keep attributes quoted.
- Do not disable escaping with raw HTML helpers just to avoid seeing entities in the source.
- Do not decode entities before passing data into templates.
- For rich text, use a dedicated HTML sanitizer; sanitizers and encoders have different jobs.

When using DOM APIs, set text via **textContent** and set attribute values via the appropriate API rather than concatenating HTML strings. For URL attributes, parse and check scheme/host before assigning.

## 5. Building a purposeful test dataset

The test suite should cover individual characters, combinations, and HTML-entity-like strings. Use benign values capable of detecting broken structure without running malicious code.

| Test ID | Test data | Purpose |
|---|---|---|
| Q-DQ | He said "hello" | Tests double quotes in text and attributes |
| Q-SQ | O'Neil | Tests single quotes |
| A-LT | &lt;member&gt; | Tests less-than and greater-than signs in text |
| A-MARKUP | &lt;span data-probe="x"&gt;sample&lt;/span&gt; | Confirms input markup displays as text without creating elements |
| AMP-PLAIN | A & B | Tests ordinary ampersands |
| AMP-NAMED | Tom &amp;lt; Jerry | Tests named-character-reference-like strings |
| AMP-NUMERIC | Value &amp;#x3C;tag&amp;#x3E; | Tests numeric-character-reference-like strings |
| MIX-ATTR-DQ | safe" data-probe="injected | Detects ability to break out of double-quoted attributes |
| MIX-ATTR-SQ | safe' data-probe='injected | Detects ability to break out of single-quoted attributes |
| MIX-ALL | A & "B" 'C' &lt;D&gt; | Tests combination of all five characters |

Attribute test cases use strings with quotes and a hypothetical attribute name to detect structural breakage. Test values do not need event handlers or executable code. You only need to check whether an unexpected attribute appears in the DOM.

Add inputs with a trailing ampersand, consecutive ampersands, less-than signs next to quotes, and text containing valid or incomplete entities. Examples include **A &**, **&&**, **&amp;amp;**, **&amp;lt**, **&amp;#**, **&amp;#x**, and **&amp;not-a-reference**. These strings help catch encoders or parsers with inconsistent handling.

## 6. Testing in HTML text nodes

For text nodes, the goal is to prove that the entire input appears as text and creates no new HTML structure.

Example template:

~~~html
<p id="display-name">{{ displayName }}</p>
~~~

The placeholder syntax is illustrative; use the actual auto-escaping mechanism of the template engine in production.

For each payload, verify:

1. **textContent** of the target element equals the exact input string per the data contract.
2. The target element has no child elements originating from the input.
3. The element count in the rendered region does not increase unexpectedly.
4. No new attributes or nodes are created by the input content.
5. Strings containing **&amp;lt;** still render verbatim as **&amp;lt;**, rather than turning into a less-than sign and then a tag.

Browser-side test example:

~~~javascript
const inputValue = 'A & "B" <C> &lt;D&gt;';
renderDisplayName(inputValue);

const target = document.querySelector("#display-name");

assert.equal(target.textContent, inputValue);
assert.equal(target.children.length, 0);
~~~

This is a semantic check on the DOM, independent of whether the encoder chose **&amp;lt;**, **&amp;#60;**, or an equivalent representation. Do not compare HTML source solely against a fixed entity string, since different valid encoders can emit different reference forms.

If a test uses the string **&lt;span data-probe="x"&gt;sample&lt;/span&gt;**, the expected outcome is that the entire string appears in **textContent**; no **span[data-probe]** element is created from the input.

## 7. Testing double-quoted and single-quoted attributes

### Double-quoted attributes

Example template:

~~~html
<input id="display" value="{{ displayName }}">
~~~

Use payload:

~~~text
safe" data-probe="injected
~~~

If double quotes are not handled properly, the remainder can break out of `value` and create a **data-probe** attribute. Expected results:

- **getAttribute("value")** equals the exact payload.
- The **data-probe** attribute does not exist.
- The attribute count matches what the template defines.
- The DOM still contains only the expected `input` element.

Example:

~~~javascript
const payload = 'safe" data-probe="injected';
renderInput(payload);

const input = document.querySelector("#display");

assert.equal(input.getAttribute("value"), payload);
assert.equal(input.hasAttribute("data-probe"), false);
assert.deepEqual(
  Array.from(input.attributes).map((item) => item.name).sort(),
  ["id", "value"]
);
~~~

### Single-quoted attributes

Example template:

~~~html
<input id="display" value='{{ displayName }}'>
~~~

Use payload:

~~~text
safe' data-probe='injected
~~~

Expected results are similar: the attribute value preserves the exact input string and no additional attributes appear. This test is essential if the application has templates or helpers that emit single-quoted attributes.

Do not test only one quote style, because a custom encoder or helper may handle double quotes properly while missing single quotes, or vice versa. Nor should you use unquoted attributes just to simplify templates.

### Setting values via DOM APIs

When updating the DOM on the client side, setting properties or attributes via APIs avoids manual HTML string concatenation:

~~~javascript
const input = document.querySelector("#display");
input.setAttribute("value", untrustedValue);
~~~

After assignment, verify **getAttribute("value")** or the corresponding property as intended. DOM APIs do not make every value safe in every attribute: **href**, **src**, **srcdoc**, **style**, and event handlers have separate rules. For URLs, check scheme and host; do not assign an arbitrary URL merely because **setAttribute** is used.

## 8. Testing ampersands and character references

Ampersands must be tested in both directions:

- Data with real ampersands, such as **A & B**, must be preserved after browser parsing.
- Data containing entity-like strings, such as **&amp;lt;**, must remain the character string **&amp;lt;** if that was the content the user entered.

Example:

~~~javascript
const cases = [
  "A & B",
  "Tom &lt; Jerry",
  "Value &#x3C;tag&#x3E;",
  "Literal &amp; text",
  "Trailing &"
];

for (const value of cases) {
  renderDisplayName(value);

  const target = document.querySelector("#display-name");
  assert.equal(target.textContent, value);
  assert.equal(target.children.length, 0);
}
~~~

Do not decode HTML entities in input before rendering just to "clean" the string. If a user genuinely typed the characters ampersand, l, t, and semicolon, that is their text data. When the HTML encoder processes the ampersand, the browser parses the entity generated by the encoder and accurately restores the original string.

Tests should detect double encoding by comparing DOM text against input, not merely inspecting HTML source. For example, if the input **A & B** was stored as **A &amp;amp; B** and the template engine encodes it a second time, DOM text may become **A &amp;amp; B** instead of **A & B**. Asserting on **textContent** will catch the defect.

## 9. Testing edge cases and combined strings

Characters must be tested not only in isolation. Certain strings expose encoding-order bugs or bugs across consecutive contexts.

| Group | Examples | What to verify |
|---|---|---|
| Repeated characters | <<>>, &&&&, """", '''' | Encoder does not drop characters when repeated |
| Mixed quotes | "'<> & | Both single and double quotes are handled properly |
| Quotes adjacent to angle brackets | ">&lt;span&gt; and '&lt;span&gt; | Cannot terminate attribute and then open markup |
| Pre-existing entities | &amp;amp;, &amp;lt;, &amp;#39; | Does not unintentionally decode input |
| Incomplete entities | &, &amp;lt, &#x | Does not cause parser or UI misinterpretation |
| Whitespace and newlines | Strings with tabs, CR/LF alongside quotes | Attributes and text preserve contract; separate logs are handled safely |

For ordinary HTML text and attributes, tests should verify DOM values after browser parsing. If data contains newlines or whitespace, note that the HTML parser may normalize certain whitespace forms in some contexts. When the contract requires exact round-tripping, choose appropriate sinks and APIs and explicitly define whitespace rules.

Do not use a single HTML source snapshot as your sole security oracle. Snapshots can change when a library switches from named entities to numeric references while DOM behavior remains correct. Conversely, source that looks encoded does not prove the final browser creates no extra nodes or attributes.

## 10. Testing in contexts that are not HTML text/attributes

Some locations appear to sit inside HTML yet do not follow the same rules:

- **href** and **src**: HTML attribute encoding is necessary but insufficient; must validate URL scheme, host, and destination policy.
- **style**: CSS values require controls per CSS grammar; do not insert arbitrary data into style strings.
- Event handlers like **onclick**: content is JavaScript, not an ordinary text attribute. Do not interpolate data here.
- **script**: content is processed according to script rules; an HTML text encoder is not a JavaScript encoder.
- **textarea** and **title**: parser processes according to element-specific HTML states; use template auto-escaping and test the actual DOM.
- **srcdoc**: value is a nested HTML document; requires a separate policy and must not be treated as an ordinary text attribute.

If a template constructs a URL inside an attribute, that is a nested context. The pipeline must handle URL components first, validate the URL destination, and then place the complete URL into the HTML attribute via auto-escaping. Do not replace this entire pipeline with a single HTML escape.

## 11. Example integration test for templates

An integration test can use the same payload to verify text nodes and both attribute forms. Pseudocode:

~~~javascript
const payload = ["A & ", String.fromCharCode(34), "B", String.fromCharCode(34), " O'Neil <C> &lt;D&gt;"].join("");

const response = await renderPage({
  displayName: payload,
  doubleQuotedValue: payload,
  singleQuotedValue: payload
});

const document = parseHtml(response.body);

const text = document.querySelector("#display-name");
const doubleQuoted = document.querySelector("#double-quoted");
const singleQuoted = document.querySelector("#single-quoted");

assert.equal(text.textContent, payload);
assert.equal(text.children.length, 0);

assert.equal(doubleQuoted.getAttribute("value"), payload);
assert.equal(doubleQuoted.hasAttribute("data-probe"), false);

assert.equal(singleQuoted.getAttribute("value"), payload);
assert.equal(singleQuoted.hasAttribute("data-probe"), false);
~~~

The example uses `String.fromCharCode` to insert double quotes into the payload without relying on string escaping syntax. In actual tests, standard quoted strings or appropriate quote escapes can be used. The parser used in tests must match the HTML the application actually serves; for browser security testing, include at least one group of browser integration tests.

A solid test suite also verifies:

- No elements or attributes outside the template definition appear.
- No handlers or script nodes originate from data.
- Inputs containing literal entities round-trip accurately.
- Data is not double-encoded.
- Server-rendered pages and client-side DOM updates apply the same display contract.

## 12. Choosing tools and placing tests at the right layer

| Test layer | Tool/approach | What it proves |
|---|---|---|
| Unit | Test HTML-context encoder or wrapper | Special character set is converted per library and context |
| Template integration | Render templates with special payloads | Auto-escaping is enabled; no unintended raw interpolation |
| DOM parser | Parse HTML response and inspect nodes/attributes | Document structure and post-parse values |
| Browser integration | Run page in browser automation | Real parser behavior, final DOM, and client-side updates |
| Regression | Keep quote/angle-bracket/ampersand payload suite in CI | Old bugs do not return when changing templates/helpers/dependencies |
| Cross-browser | Run key cases across supported browser engines | No interpretation differences altering security outcomes |

Unit tests for encoders are necessary but not sufficient. A template may call the wrong helper or disable auto-escaping even when the encoder library works properly. Browser tests can uncover how the HTML parser interprets the final response, though they must be combined with server/template tests to pinpoint root causes when failures occur.

If a framework offers auto-escaping, verify the actual configuration and helper behavior. Do not assume every template engine, interpolation syntax, or render mode escapes automatically.

## 13. Common testing mistakes

| Testing mistake | Why it is insufficient | How to improve |
|---|---|---|
| Checking only that source contains &amp;lt; | Source may be escaped there while other data breaks structure in another context | Parse HTML and inspect the DOM |
| Testing only double quotes | Attributes may use single quotes or another helper | Test both attribute forms |
| Testing only &lt;script&gt; | Misses attribute breakouts, ampersand entities, and other markup | Use benign payloads for each character group |
| Checking only HTTP 200 | Response may succeed while the DOM is corrupted | Check `textContent`, attributes, and structure |
| Comparing exact entity spelling | Encoders may use named or numeric references | Compare DOM values after parsing |
| Decoding input before asserting | Masks double-encoding bugs or alters data | Compare directly against original input string |
| Testing only encoder units | Templates may disable auto-escaping | Add integration tests across templates and browsers |
| Using code-executing payloads in production | Creates unnecessary risk | Use inert markers and inspect DOM; do not execute payloads |

A test should not pass merely because no alert appeared or no JavaScript error occurred. XSS and HTML injection can alter the DOM, create links, modify attributes, or corrupt the UI without any dialog box. Inspect DOM structure and values directly.

## 14. Testing workflow and implementation checklist

Recommended workflow:

1. Identify where data is output: HTML text node, double-quoted attribute, single-quoted attribute, or nested context.
2. Build payload sets for quotes, angle brackets, and ampersands, including literal entity strings and combinations.
3. Render through the application's actual template engine or DOM APIs with auto-escaping enabled.
4. Parse the response with a browser or compatible HTML parser.
5. Compare **textContent** or **getAttribute()** against the original input; verify no unintended nodes/attributes arise.
6. Run double-encoding, entity-decoding, and repeated-value tests.
7. Run regression tests whenever changing templates, helpers, encoders, or frameworks.
8. Monitor rendering errors and XSS reports using telemetry with sensitive data minimized.

Checklist:

- [ ] Test HTML text nodes and attribute values separately.
- [ ] Attribute tests include both double quotes and single quotes.
- [ ] Payload set covers less-than, greater-than, and ampersand both individually and combined.
- [ ] Tests include literal **&amp;lt;**, **&amp;amp;**, **&amp;#39;**, and numeric references.
- [ ] Data in the DOM round-trips back to the exact input per contract.
- [ ] Input markup content does not create unexpected child elements.
- [ ] Attribute payloads do not create extra attributes or terminate values early.
- [ ] No double encoding or unintended entity decoding occurs.
- [ ] Template auto-escaping is enabled and raw HTML helpers are controlled.
- [ ] URL attributes have separate scheme/host checks; script, style, and event handlers have separate policies.
- [ ] Tests cover template integration and browser/DOM integration, not just encoder unit tests.
- [ ] Regression suite runs when changing template engines, helpers, or dependencies.

Testing quotes, angle brackets, and ampersands must prove that untrusted values remain text data and cannot alter HTML structure. Test text nodes, double-quoted attributes, and single-quoted attributes separately; verify values through the DOM after browser parsing; and retain ampersand/entity cases to detect unintended decoding or repeated encoding. Those results provide concrete evidence that output encoding is applied in the right place and the right context.
