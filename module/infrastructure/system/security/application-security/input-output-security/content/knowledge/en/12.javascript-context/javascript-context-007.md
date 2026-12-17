# Testing Quotes, Newlines, Slashes, and Closing Tags

When data enters JavaScript, characters with special meaning to the JavaScript parser can alter program structure. Quotes can terminate a string literal; backslashes can change how the next character is interpreted; newlines can terminate a line or alter comments; slashes can participate in comment syntax, regular expressions, or HTML closing tags. In particular, when JavaScript is inside an HTML `script` element, sequences resembling a closing tag can be processed by the HTML parser before the JavaScript parser sees the data.

Within the scope of `SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY`, this lesson belongs to the **JavaScript context** chapter and focuses on how to test these boundaries. The goal is to verify that data cannot break out of string or script contexts, does not introduce unintended executable syntax, and preserves its exact value after serialization/parsing. Tests must run through the actual deployed HTML parser and JavaScript runtime; inspecting output strings by eye or regex alone is insufficient.

## 1. JavaScript Inside HTML Has Two Parser Layers

When a document contains inline JavaScript, the browser processes HTML first to identify the `script` element and its contents. Only then does the JavaScript engine parse the content as JavaScript code. Therefore, data inserted into an inline script must be safe for both layers:

1. **HTML script-data context:** The HTML parser determines where the `script` element ends. A sequence resembling a `script` closing tag can terminate the element even if it appears inside JavaScript quotes.
2. **JavaScript context:** The JavaScript parser interprets string literals, quotes, backslashes, newlines, comments, regular expressions, template literals, and expressions.

The example below appears to place data inside a string:

~~~html
<script>
  const displayName = "dynamic value";
</script>
~~~

If the application concatenates untrusted data into that string position, adding quotes can break the JavaScript. Even if the application escapes properly for JavaScript syntax, the HTML parser can still recognize a closing tag sequence before the JavaScript parser processes the escapes. Escaping for one layer does not automatically protect the other.

**Prefer not embedding untrusted data directly into JavaScript code.** Fetch data via a JSON endpoint and handle it with safe DOM APIs. If the architecture requires embedding data in HTML, use a serializer designed for JavaScript/JSON inside the HTML script-data context and test it in a browser.

## 2. Characters That Must Be Tested

| Category | Test Data | Risk to Detect |
|---|---|---|
| Quote | Single and double quotes | Closes a string literal or alters data structure. |
| Backslash | One or multiple consecutive backslashes | Alters escape sequences, dropping or adding characters when parsed. |
| Newline | LF, CR, CRLF | Terminates strings, alters line comments, or breaks syntax. |
| Slash | Single slash, double slash, and comment delimiters | Alters comments or regular expressions if data is concatenated into source code. |
| Closing tag | Strings resembling a script closing tag, including case variants | HTML parser terminates the `script` element before the JavaScript parser runs. |
| Unicode separator | U+2028 and U+2029 | Line separator handling differences between serializers and JavaScript runtimes. |
| Character combinations | Quotes next to backslashes, newlines next to comments, slashes in closing tags | Detects bugs that appear only when multiple syntax layers interact. |

A good test suite needs both individual characters and combinations. For example, a quote following a backslash can be interpreted differently from a standalone quote; a newline following a line comment can terminate the comment; a closing tag can appear after other characters inside a value.

## 3. Quotes and Backslashes in String Literals

JavaScript supports string literals delimited by single or double quotes. Quotes matching the delimiter must be escaped when appearing in source values; backslashes must also be represented properly. Manual string concatenation easily misses cases where a quote follows one or more backslashes.

~~~js
// Examples of values to pass through a serializer, never concatenated into source.
const testValues = [
  "double quote: \"",
  "single quote: '",
  "backslash: \\",
  "quote after backslash: \\\"",
  "multiple backslashes: \\\\\\\\"
];
~~~

The strings above are JavaScript data already constructed in runtime. When serializing to embed into a document, let a library handle escaping; do not replace quotes with backslashes by guesswork. A common bug is escaping quotes first and backslashes afterward, causing the newly added backslashes to get escaped too and producing corrupted output.

JSON string syntax is largely compatible with JavaScript string literals, but plain JSON serialization is not enough for the HTML script context. A JSON serializer protects JSON structure; the HTML parser can still recognize the opening characters of a closing tag inside script content. Therefore, when JSON is embedded directly in HTML, use a serializer safe for the HTML script-data context, or avoid embedding and use a separate JSON endpoint.

## 4. Newlines and Line Terminators

Inside JavaScript string literals delimited by single or double quotes, line terminators cannot appear literally as raw line breaks. Data may contain newline characters LF (U+000A), CR (U+000D), or the CRLF pair. If an application concatenates them into source, the code can become invalid or the remainder can be parsed as a different construct.

~~~js
const newlineValues = [
  "LF:\nnext line",
  "CR:\rnext line",
  "CRLF:\r\nnext line"
];
~~~

A proper serializer represents newlines as escapes in source, and parsing restores the original newline values. Tests must compare the post-parse value against the original input, not merely check that the source lacks literal newline characters.

Newlines also affect comments:

- Line comments starting with two slashes end at a line terminator. An injected newline can turn the remainder into executable JavaScript code.
- Block comments end at a slash following an asterisk. If data can alter source code, comment delimiters can shift which regions are parsed.
- CRLF can be processed as a paired line ending; testing LF alone will not cover all cases.

Do not concatenate input into comments, strings, expressions, or source code thinking it is "in a safe spot." Use a data channel instead of code generation.

## 5. Slashes, Comments, and Regular Expressions

The slash character has multiple roles in JavaScript:

- A slash inside a string literal is ordinary data, yet must still be protected from delimiters and rules of the surrounding context.
- Two slashes can start a line comment.
- A slash and asterisk can open or close a block comment.
- A slash can open or close a regular expression literal; regex bodies have their own escaping rules.
- In the HTML script context, a sequence starting with a less-than sign followed by a slash and the `script` tag name can be interpreted as a closing tag by the HTML parser.

Therefore, testing slashes is not just testing a single `/` character. Test slashes adjacent to less-than signs, asterisks, other slashes, newlines, and tag-name strings. If an application needs regex-based search, do not concatenate input into regex source without escaping regex metacharacters; consider bounding pattern complexity to prevent Regular Expression Denial of Service (ReDoS).

## 6. Closing Script Tags: A Special HTML Boundary

The HTML parser recognizes a `script` closing tag inside a `script` element's content before the JavaScript parser parses string literals. Consequently, placing a closing-tag-like string inside JavaScript quotes does not guarantee that the `script` element remains intact.

Examples of test cases to include in the test suite:

~~~js
const closingTagCases = [
  "</script>",
  "</SCRIPT>",
  "</ScRiPt>",
  "</script >",
  "text before </script> text after"
];
~~~

Case variations must be tested because HTML tag names are case-insensitive. Whitespace after the tag name is also a necessary test case under HTML end-tag parsing rules. Do not rely on JavaScript quotes to stop the HTML parser from recognizing this sequence.

### 6.1. Why Plain JavaScript Escaping Is Not Enough

Suppose a serializer produces a JavaScript string literal containing a closing tag sequence. The JavaScript parser would interpret that literal correctly if it received the entire source. However, the HTML parser processes the document first and can terminate the `script` element at the closing tag. The JavaScript parser then receives only the portion of source before that boundary, resulting in syntax errors or creation of a new HTML element.

Some serializers built specifically for embedding JSON in HTML represent the less-than character as a Unicode escape, such as replacing `<` with the source sequence `\u003C`. The HTML parser then never sees the opening character of a closing tag in source; the JSON/JavaScript parser later restores the character upon parsing. This must be performed by a serializer verified for the script-data context, not ad-hoc string replacements scattered across the application.

Escaping a slash as `\/` in a JavaScript string eliminates the contiguous closing-tag character sequence in source, and JavaScript restores the slash when parsed. However, that is a context-dependent representation detail; do not build a security policy solely by replacing slashes. Prefer an HTML-safe serializer maintained and tested for your framework.

### 6.2. Script Data with `type="application/json"` Still Has an HTML Boundary

A `script` element using `type="application/json"` is commonly used as a non-executable data block:

~~~html
<script id="page-data" type="application/json">
  {"title":"Page data"}
</script>
~~~

The inner content is not executed as JavaScript, yet the HTML parser still applies `script` element rules to identify the closing tag. Therefore, embedded JSON data must still be serialized safely for the HTML script-data context. Setting `type="application/json"` does not automatically stop a closing tag sequence from terminating the element.

After reading the JSON content, call `JSON.parse` and insert values into the DOM using `textContent` or an appropriate API. Do not take parsed data and assign it directly to `innerHTML`.

## 7. Preferred Safe Data Transport Patterns

### 7.1. Fetching Data via a JSON Endpoint

The easiest-to-control approach is separating static JavaScript code from dynamic data:

~~~js
const response = await fetch("/api/page-data", {
  headers: { "Accept": "application/json" }
});

if (!response.ok) {
  throw new Error("Unable to load page data");
}

const pageData = await response.json();
document.querySelector("#page-title").textContent = pageData.title;
~~~

The server returns JSON via a standard serializer and `application/json` content type. The client keeps data as objects and uses appropriate DOM APIs. If a URL field is assigned to `href`, it must still be parsed/validated against an allowlist; JSON parsing does not replace validation or output handling.

### 7.2. If Embedding JSON into HTML Is Mandatory

Use only a purpose-built serializer for JSON inside the HTML script-data context. The serializer must:

- Serialize using a standard JSON library, rather than manually concatenating braces, quotes, and commas.
- Represent characters that can cause the HTML parser to recognize markup or closing tags in a safe form, handling at minimum `<` per the serializer's contract.
- Handle U+2028 and U+2029 according to target runtime compatibility.
- Preserve exact data types and round-trip integrity after parsing.
- Have regression tests on real browsers and the actual framework.

Do not use `JSON.stringify` alone as proof that data is safe to insert into HTML. `JSON.stringify` produces valid JSON, not necessarily HTML-safe script data. Do not pass HTML-encoded strings into `JSON.parse`; the two formats follow different rules.

## 8. Designing a Test Suite for Quotes, Newlines, Slashes, and Closing Tags

A test suite should have three layers:

1. **Unit tests for the serializer:** Verify the generated source has proper escaping and parses back to the exact original data.
2. **Integration tests for templates/rendering:** Verify templates do not inject raw input and HTML structure remains intact.
3. **Browser tests:** Load the document in a real browser to verify the HTML parser and JavaScript engine behave identically to the deployed environment.

### 8.1. Test Vector Set

Create intentional test data:

~~~js
const vectors = [
  "single quote: '",
  "double quote: \"",
  "backslash: \\",
  "LF:\n",
  "CR:\r",
  "CRLF:\r\n",
  "slash: /",
  "line comment marker: //",
  "block comment markers: /* */",
  "</script>",
  "</SCRIPT>",
  "</ScRiPt>",
  "</script >",
  "separator:\u2028\u2029",
  "combined: quote \" then newline\n then </script>"
];
~~~

These are test data values, not source code permitted to be concatenated into scripts. For each vector, verify that the serializer emits a valid representation, parsing returns the exact original string, and the HTML document structure is unaltered.

### 8.2. Round-Trip Unit Tests

If you have a serializer dedicated to the script-data context, test its round-trip contract:

~~~js
for (const value of vectors) {
  const serialized = serializeJsonForHtmlScript({ value });
  const parsed = JSON.parse(serialized);

  if (parsed.value !== value) {
    throw new Error("Round-trip did not preserve data");
  }
}
~~~

The name `serializeJsonForHtmlScript` here represents the chosen framework or library function. Do not substitute `JSON.stringify` if that serializer does not handle the HTML script-data context. This unit test verifies JSON round-trip; it does not yet prove the HTML parser will keep the `script` element intact.

### 8.3. Browser Integration Tests

Build a fixture page containing the data block rendered exactly as the application renders it. Then open the fixture using browser automation and verify:

- The `script` element containing the data remains fully intact.
- A sentinel element or script placed after the data block still parses and executes properly.
- The JSON content parses into the exact original values, including quotes, backslashes, and newlines.
- No unexpected nodes, attributes, or event handlers appear outside the intended template.
- No probe side effects are triggered by the data.
- The console has no syntax errors caused by data truncating a script.

Inspecting raw HTML source alone is insufficient because the HTML parser applies its own fix-up rules to build the DOM. Conversely, inspecting only the final DOM can miss subtle discrepancies if the fixture lacks a sentinel. Combining source checks, DOM inspection, parsed values, and sentinels validates the entire boundary.

### 8.4. Test Matrix

| Case | How to Feed into Tests | What to Verify |
|---|---|---|
| Single/double quotes | Standalone and adjacent to backslashes. | Does not terminate string or alter value. |
| Backslashes | One, two, and multiple consecutive backslashes before quotes. | Escape sequences parse properly; no characters dropped or added. |
| Newlines | LF, CR, CRLF in inputs. | Source remains valid; round-trip preserves line endings per contract. |
| Slashes/comments | `/`, `//`, `/*`, `*/`, and newline after `//`. | Does not turn data into comments or unintended syntax. |
| Regular expressions | Slashes and regex metacharacters in search inputs. | Data is not concatenated directly into regex source; patterns are bounded. |
| Closing tags | Lowercase, uppercase, mixed-case script closing tags and valid whitespace variants. | HTML parser does not terminate the script-data block prematurely. |
| Unicode separators | U+2028 and U+2029. | Serializer and target runtime parse consistently. |
| Combinations | Quotes + backslashes + newlines + closing tags in the same value. | No failures appear only when multiple characters interact. |
| Round-trip | Serialize, parse, and compare with input. | Values are not mutated outside contract. |
| DOM/sentinel | Place a verification node after the data block. | Document structure stays intact and the sentinel functions properly. |

## 9. Common Testing Mistakes

| Insufficient Testing Approach | Why It Misses Bugs | Necessary Addition |
|---|---|---|
| Testing only single and double quotes | Fails to check newlines, backslashes, or the HTML parser. | Add CR/LF, slashes, closing tags, and combinations. |
| Testing only with `JSON.parse` | Does not run the HTML parser; a closing tag may have already cut the script earlier. | Test the rendered document in a browser. |
| Using regex only to scan for dangerous strings | Can miss parser interpretation differences and encoding variants. | Verify DOM, script boundaries, and round-trip behavior. |
| Testing only lowercase closing tags | HTML tag names are case-insensitive. | Test uppercase and mixed-case variants. |
| Testing only LF | CR and CRLF can behave differently across processing layers. | Test LF, CR, and CRLF. |
| Checking only that source compiles | Data can alter the DOM or trigger side effects while source still parses. | Check sentinels, nodes, and side effects. |
| Using a static one-off payload | Misses bugs when characters combine or appear at boundary positions. | Test standalone and combined vectors at start/middle/end of strings. |

## 10. Logging and Error Handling When Tests Fail

When a serializer or browser test fails, record the vector category, context type, runtime/template engine version, and parse result. Do not log tokens, cookies, passwords, or full sensitive payloads. If test vectors must be saved, use synthetic data containing no real secrets.

Serialization or parsing errors must fail loudly. Never fall back to rendering raw input. Do not strip closing tags or delete quotes with regex and assume the issue is fixed; doing so corrupts data and misses other variants. Fix the issue at the serializer/context boundary, add a regression test, and deploy through the normal release process.

Content Security Policy (CSP), especially policies restricting inline scripts, can reduce the impact of certain XSS flaws. However, CSP is an additional defense layer; it does not make concatenating untrusted data into JavaScript safe and does not replace a context-appropriate serializer.

## 11. Review Checklist

1. Does the data genuinely need to be embedded into inline JavaScript, or can it be fetched via a JSON endpoint?
2. If embedded, is the serializer built specifically for the HTML script-data context?
3. Are single quotes, double quotes, and backslashes covered by round-trip tests?
4. Are LF, CR, and CRLF tested individually?
5. Are slashes in comments, regular expressions, and closing tag sequences covered?
6. Are closing tags tested in lowercase, uppercase, mixed case, and valid whitespace variants?
7. Are U+2028 and U+2029 handled according to the target runtime?
8. Is the script-data block tested in a browser, including the DOM and a trailing sentinel?
9. Does parsed data preserve original values without creating nodes or side effects?
10. Is there any fallback that renders raw input when serialization fails?
11. Is CSP used as defense-in-depth rather than a replacement for encoding?

Testing the JavaScript context must verify both the JavaScript parser and the HTML parser whenever code resides inside an HTML document. Quotes, newlines, slashes, and closing tags are critical boundaries because they can alter source structure or terminate a script-data block. Prefer separating data from code; when embedding is required, use an appropriate serializer and prove via round-trip and browser integration tests that data is preserved intact, document structure is unchanged, and no unintended execution occurs.
