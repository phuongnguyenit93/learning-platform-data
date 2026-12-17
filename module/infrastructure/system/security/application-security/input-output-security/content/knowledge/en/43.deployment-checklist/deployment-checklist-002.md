# Output Context and Matching Encoder Checklist

Validated data can still cause bugs or injection when placed into a destination with its own syntax. A valid string in JSON can become HTML when the frontend assigns it to `innerHTML`; an HTML-escaped value can still control a URL if the scheme is not checked; and a string sanitized for rich text cannot automatically be used as JavaScript, CSS, or a shell argument.

Therefore, output encoding must be selected according to the **exact context at the point of use**. You must determine whether the data will be interpreted as HTML text, an HTML attribute, a URL component, JavaScript data, JSON, CSS, SQL, a shell argument, or a log field, and then use a serializer, encoder, or structured API designed for that target. There is no single universal escape function that protects every context.

This guide provides a checklist to review output sinks in an application, select the corresponding handling mechanism, identify misuse, and write regression tests. The scope covers HTML, JavaScript/DOM, URL, JSON, CSS, SQL, shell, logs, file output, and API responses when controlling untrusted data entering and leaving the application.

## 1. Start by Identifying the Output Context

Before choosing an encoder, identify where the value is ultimately consumed. The same value can pass through multiple layers and change contexts multiple times.

| Context | Usage Examples | Appropriate Mechanism |
|---|---|---|
| HTML text node | Name, description, comment on a page | Template auto-escaping or HTML text encoding |
| HTML quoted attribute | `title`, `alt`, `value`, `data-*` | Attribute encoding and always quoting attributes |
| URL in HTML | `href`, `src`, `action` | Parse/validate scheme and destination; encode URL components; then attribute-encode |
| JavaScript data | Data needed inside scripts | Avoid inline; pass via JSON serializer or DOM API |
| DOM text | Messages, names, API data | `textContent`, `createTextNode`, or safe DOM APIs |
| Rich HTML | Formatted authored content | Allowlist-based HTML sanitizer; render in the appropriate HTML context |
| CSS | Dynamic style values | Typed style APIs/properties and value allowlist; avoid CSS concatenation |
| JSON | API responses or exchange configs | Platform JSON serializer |
| XML | XML documents or feeds | XML serializer and position-appropriate XML escaping |
| CSV/spreadsheet | Spreadsheet exports | CSV serializer and formula-injection prevention policy |
| SQL | Database queries | Prepared statements / parameter binding |
| Shell/process | Invoking external programs | Process creation API with separate argument list; avoid shell |
| Log/terminal | Application logs, audits, console | Structured logging, serializer, limits, and control-character handling |

A single sink can nest multiple contexts. For example, a URL placed inside an HTML `href` attribute requires URL validation first, URL component encoding for any dynamic parts, and then attribute-encoding the entire value when rendering HTML. URL encoding alone does not protect attribute syntax; HTML escaping alone does not prove a URL has a safe scheme or host.

## 2. Distinguish Validation, Canonicalization, Sanitization, and Output Encoding

These four techniques serve different roles and cannot substitute for one another.

| Technique | Question Answered | Typical Timing |
|---|---|---|
| Input validation | Does the value match the schema, type, domain, and business rules? | At the data ingestion boundary |
| Canonicalization | Are equivalent representations converted into a single standard form per protocol? | Before comparisons or validation requiring canonical form |
| Sanitization | Can content be stripped or transformed to allow a specific subset of features? | When business logic intentionally accepts structured content like rich text |
| Output encoding | How should the value be represented so the target context's parser treats it as data instead of syntax? | Directly at the output/usage point |

Example with a display name field:

- Validation constrains string type, length, and characters per business requirements.
- Canonicalization may normalize Unicode or whitespace if explicitly specified by the contract.
- Sanitization is unnecessary if the name is only displayed as text; characters should not be stripped arbitrarily.
- When rendered in HTML text, the template must HTML-encode the value.

A string that passes schema validation can still contain quotes, angle brackets, or special characters. Validation does not make a string automatically safe in HTML. Rich-text sanitization also does not replace output encoding in attributes or JavaScript. Keep data in its validated original form and encode at the point of use; avoid storing HTML-escaped strings in the database because they can get double-encoded or misused in another context.

## 3. HTML Text and HTML Attribute Checklist

### HTML text node

Example of data rendered between two tags:

~~~html
<p class="profile-name">DISPLAY_NAME_DATA</p>
~~~

Checks:

- Template engine has auto-escaping enabled by default for HTML.
- Do not use raw HTML, safe strings, or escape-disabling mechanisms with user data.
- Data is rendered as a text node without creating new elements or attributes.
- Templates are verified across list pages, detail pages, search results, error messages, and admin pages.
- Content retrieved from databases or messages is still treated as untrusted if its original source was a user.

Do not use manual character replacement in place of a framework-proven HTML encoder. If a framework's auto-escape mode depends on file extension or template mode, tests must verify the active mode.

### HTML attribute

Example:

~~~html
<input value="DISPLAY_NAME_DATA" title="DESCRIPTION">
~~~

Checks:

- Attributes are always enclosed in quotes.
- Use a template engine with proper attribute escaping.
- Do not interpolate data into attribute names, event handler names, or complete HTML snippets.
- Do not place untrusted data into attributes such as `onclick`, `onerror`, or `onload`.
- Attributes containing URLs require a dedicated URL validation step.
- Do not create unquoted attributes to save characters; unquoted attributes follow different parser rules.

HTML encoding does not prevent all risks in attributes with special semantics. For example, `href` can be properly HTML-encoded yet still contain an unapproved scheme. Classify attributes as text-like, URL-bearing, event/style, or special types before use.

## 4. URL and Navigation Checklist

A URL consists of scheme, authority, host, port, path, query, and fragment. Encoding one component does not validate the destination.

### When Constructing URLs from Dynamic Data

- Parse URLs with a standard library; do not split manually with regex.
- Define allowed schemes; accept only schemes required for functionality.
- Check host/origin against an allowlist when destinations must be constrained.
- Do not accept arbitrary userinfo or ports unless required by business logic.
- Encode individual URL components in their proper positions; do not blindly encode the entire URL.
- Avoid repeated percent-decoding or inconsistent normalization.
- Validate redirect URLs, callback URLs, image proxies, links in emails, and form actions.
- Prevent open redirects by selecting internal routes or allowlisting origins; do not rely solely on a URL starting with a slash if parsers can interpret it differently.

Test strings can include unusual schemes, non-allowlisted hosts, relative URLs, protocol-relative URLs, userinfo, ports, Unicode hosts, percent-encoded dots or slashes, and strings with leading/trailing whitespace. Expected results must be based on the application's parser and policy.

### URL component encoding

When placing data into a query parameter or path segment, use a URL builder API or encode the corresponding component. Do not manually concatenate queries with `&` or `=` from raw input. Verify that after parsing, the value remains inside its intended component and does not inject additional parameters or segments.

### URLs in HTML

The typical control sequence is:

1. Parse and validate the URL/scheme/host against policy.
2. Encode URL components when injecting dynamic data into the query or path.
3. Place the complete URL into the HTML attribute using a template with attribute escaping.

Do not use HTML entity encoding as a substitute for scheme validation. Do not use URL encoding to turn a dangerous destination into an allowed one.

## 5. JavaScript and DOM Checklist

JavaScript is a context with many interpretation rules. Prefer never embedding untrusted data into script code.

### Preferred Approaches

- Fetch data via APIs and update the DOM using `textContent` or `createTextNode`.
- Use typed DOM properties instead of building markup via string concatenation.
- If data must be embedded into the page, use the safe serialization mechanism provided by the framework; do not craft JavaScript literals manually.
- Do not place data into function names, expressions, event handlers, selectors, or dynamically evaluated code.
- Avoid `eval`, `Function`, and string-based `setTimeout`/`setInterval`.
- Do not use `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or `document.write` with data that has not been sanitized specifically for that purpose.
- Inspect both data loaded asynchronously after page load and data stored in browser storage.

Safe DOM text example:

~~~javascript
const label = apiResponse.displayName;
document.querySelector("#display-name").textContent = label;
~~~

Dangerous example:

~~~javascript
const label = apiResponse.displayName;
document.querySelector("#display-name").innerHTML = label;
~~~

If rich text must be rendered, create a dedicated pipeline with an allowlist-configured sanitizer and versioned tests. Do not pass HTML-sanitized strings into JavaScript strings or URLs without re-handling them for the new context.

### JSON Data Embedded in HTML

Some templates embed JSON data into the page for JavaScript to read. Use a framework helper that prevents closing the `<script>` element and handles special characters per its specification. Never concatenate JSON into `<script>` tags manually. Also do not assume safe JSON serialization makes every embedding position safe: the HTML parser processes `<script>` tags before the JavaScript parser receives the content.

## 6. JSON and API Response Checklist

The JSON serializer must handle string quoting and escaping double quotes, backslashes, and control characters. Never construct JSON via string concatenation.

Checks:

- Responses always use a proven framework or library serializer.
- `Content-Type` and `charset` match the contract.
- Data types, required fields, and extension fields conform to the schema.
- Large numbers do not lose precision between the runtime and the client.
- Exception messages, stack traces, raw input, and secrets are never included in error objects.
- Unknown fields are not unintentionally forwarded.
- Error responses use stable public codes, server-generated request IDs, and approved messages.
- JSON is rendered by the frontend as data; never pass strings from JSON into `innerHTML`.

Safe JSON creation example:

~~~javascript
const responseBody = {
  code: "INVALID_REQUEST",
  errors: [{ field: "email", code: "INVALID_FORMAT" }]
};

res.type("application/json").send(JSON.stringify(responseBody));
~~~

In web frameworks, it is usually best to use the framework's JSON response helper to set the content type and serializer properly. The example merely illustrates the principle; never concatenate input values into JSON strings.

## 7. CSS, SVG, and Rich Text Checklist

### CSS

Do not concatenate input into style blocks, selectors, or CSS strings. If dynamic values are needed, use style property APIs and typed allowlists:

- Colors: accept only approved color tokens or validated formats.
- Dimensions: parse numbers and units from an allowed set.
- Positioning: use enums or bounded design tokens.
- URLs in CSS: validate sources and schemes against a dedicated policy.

Do not treat HTML escaping as CSS escaping. Do not allow users to control selectors or complete CSS rules unless required by the feature.

### SVG

SVG can contain markup, links, and active features that pose risks when rendered. When accepting SVGs from users:

- Use a dedicated sanitizer with a strict allowlist.
- Strip scripts, event handlers, `foreignObject`, and unapproved URL schemes.
- Check external references, resource loading, and `data:` URLs.
- Consider rasterizing or serving as a download attachment rather than rendering inline.
- Serve files from an isolated origin if the application model requires it.

### Rich text

Only use a sanitizer when the product intentionally allows users to format content. Explicitly define allowed elements, attributes, protocols, and CSS. Test sanitized output in real browsers, inspecting both the DOM and secondary requests. Update the sanitizer and regression corpus when upgrading libraries.

## 8. SQL and Shell/Process Checklist

### SQL

There is no universal SQL escaping reliable across every dialect and every query position. Use prepared statements / parameterized queries for values:

~~~python
cursor.execute(
    "SELECT id, display_name FROM users WHERE email = ?",
    (email,),
)
~~~

Table names, column names, sort directions, or keywords cannot always be bound as values. If dynamic selection is required, map input through a fixed allowlist to known identifiers. Never concatenate user strings directly into SQL even after regex filtering or HTML encoding.

Checks:

- Data containing quotes and comment sequences is still treated strictly as values.
- Sort/filter fields are selected only from an allowlist.
- Data types and domains are validated before executing queries.
- Database errors never return queries, schemas, connection strings, or hosts.
- Tests use an isolated database and dummy fixtures.

### Shell/process

Prefer process execution APIs with a fixed executable and a separate argument list:

~~~python
import subprocess

subprocess.run(
    ["/usr/bin/file-inspector", "--", uploaded_path],
    check=True,
    shell=False,
    timeout=10,
)
~~~

The executable and options must be controlled by the application; input may only be placed into designated arguments. Depending on the platform, verify how the library handles option terminators, paths, and filenames starting with a hyphen. Avoid invoking a shell and concatenating commands. If a shell cannot be avoided, redesign or use shell-specific quoting alongside dedicated tests; quoting does not replace allowlists and least privilege.

Do not use HTML/URL encoders for SQL or shell commands. Each interpreter has its own syntax; the best defense is preventing data from influencing command structure.

## 9. Log, Terminal, and Telemetry Checklist

Logs are an output context. Untrusted data can forge log lines via CR/LF, corrupt terminals via escape sequences, create high metric cardinality, or leak secrets.

- Use structured logging instead of free-form string concatenation.
- Log known, typed fields; never use raw input as event names or metric labels.
- Limit field lengths and attribute counts.
- Escape or strip control characters per the log format.
- Redact `Authorization`, `Cookie`, passwords, API keys, session IDs, and personal data.
- Do not log full request/response bodies by default.
- Do not log raw exception messages if they could contain input or secrets.
- Configure APM/tracing to strip sensitive headers and bodies.
- Log dashboards must render data using text/auto-escaping; never insert logs into raw HTML.
- When exporting logs to CSV or spreadsheets, apply formula-injection prevention rules.

Structured log example:

~~~javascript
logger.warn({
  event: "request_rejected",
  requestId: trustedRequestId,
  route: "/api/accounts",
  errorCode: "INVALID_REQUEST",
  field: "email"
});
~~~

Do not log malformed email values unnecessarily. If an investigation requires partial data, clearly define the fields, masking, access controls, and retention duration.

## 10. Nested Contexts and Encoder Ordering

An output may require multiple layers of protection. Determine the exact order based on the parsers that will process it.

Example of a URL inside an HTML attribute:

~~~html
<a href="VALIDATED_AND_ATTRIBUTE_ENCODED_URL">Open page</a>
~~~

Workflow:

1. Parse the URL using a library.
2. Validate scheme, host, port, and destination against an allowlist.
3. Encode dynamic data in query/path using a URL component encoder.
4. Use the template engine to attribute-encode the complete URL.
5. Run a browser test verifying the final `href` resolves to the intended destination.

Example: JSON inside an HTML `<script>` element requires the framework's script-safe JSON embedding helper; a plain JSON serializer does not necessarily handle every case where the HTML parser can terminate the `<script>` element.

Do not encode too early and store the encoded version in the database. Doing so makes the same data hard to reuse across different contexts and can cause double encoding. Store the validated canonical value; encode at the final output point. If content is sanitized rich HTML, label and manage that data type separately, and still never reuse it in another context.

## 11. Quick Encoder Selection Reference

| Target Sink | Use | Do Not Substitute With |
|---|---|---|
| HTML text | Auto-escaping / HTML text encoder | URL encoder, SQL escaping |
| HTML attribute | Attribute encoding, quoted attribute | HTML text encoding alone or unquoted attributes |
| `href`/`src`/`action` | URL parser + scheme/host policy + URL component encoding + attribute encoding | URL encoding alone or HTML encoding alone |
| JavaScript data | Safe JSON serialization / avoid inline scripts | JavaScript string concatenation, HTML encoding |
| DOM text | `textContent`/`createTextNode` | `innerHTML` with input |
| Rich HTML | Dedicated allowlist sanitizer | Regex tag stripping or simple output encoder |
| CSS value | Typed style API + allowlist | HTML encoding or CSS concatenation |
| JSON | JSON serializer | Manual string concatenation |
| XML | XML serializer/encoder | Arbitrary HTML encoder |
| CSV | CSV writer + spreadsheet formula policy | CSV field quoting alone |
| SQL value | Prepared statement | HTML/URL encoder, string concatenation |
| Shell argument | Process API with separate `argv`, `shell=false` | HTML/SQL escaping, shell concatenation |
| Log | Structured logger + redaction/control handling | Printing raw input or exceptions |

## 12. Common Test Cases for Every Output Sink

Every sink should have a standardized test suite, supplemented by context-specific cases:

- Empty strings, null, very long strings, and Unicode.
- Single quotes, double quotes, backslashes, angle brackets, and delimiters.
- CR, LF, tab, NUL, and control characters.
- Strings with HTML tags, attributes, event-like text, and unusual URL schemes.
- Percent-encoding, double encoding, and lookalike Unicode characters.
- Data arriving from direct requests, legacy databases, messages, and third-party services.
- Values containing fake secret markers to verify no leakage through errors/logs.
- Valid boundary values to ensure encoders do not corrupt legitimate business content.

Inspect both the raw output and the result after target parsing. For HTML, inspect the DOM; for URLs, parse the final value; for JSON, parse the response and compare types; for SQL, verify parameter binding; for shells, inspect `argv` passed to a mock process; for logs, parse structured events and check control characters.

## 13. Multi-Context Test Examples

~~~python
def test_html_output_is_text(page, user_input):
    response = page.post("/profile", data={"displayName": user_input})
    assert response.status_code == 200

    # Browser test should verify content renders as text
    # without creating unexpected elements.
    rendered = page.locator("#display-name")
    assert rendered.count() == 1
    assert rendered.inner_text() == user_input
    assert rendered.locator("*").count() == 0


def test_url_rejects_unapproved_scheme(client):
    response = client.post(
        "/api/redirect-preview",
        json={"next": "javascript:alert(1)"},
    )
    assert response.status_code == 422
    assert response.json["code"] == "INVALID_URL"


def test_json_serializer_preserves_value(client):
    marker = 'quote " slash \\ newline\n unicode é'
    response = client.post("/api/echo", json={"value": marker})

    assert response.status_code == 200
    assert response.json["value"] == marker


def test_error_does_not_echo_secret(client):
    marker = "FAKE_SECRET_MARKER_2b8d"
    response = client.post("/api/operation", json={"value": marker})

    assert response.status_code >= 400
    assert marker not in response.get_data(as_text=True)
~~~

These are conceptual examples; fixtures, APIs, and browser automation must be adapted to the application. HTML tests should run through a browser or proper DOM parser rather than just searching strings in the response source. URL tests must inspect the destination value after parsing. JSON tests should verify both types and values. Error tests should check headers and logs in addition to the body.

## 14. Per-Sink Code Review Checklist

When reviewing changes, search for APIs that can interpret data as syntax:

| Group | Sinks/APIs to Review |
|---|---|
| HTML/DOM | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, raw templates, `dangerouslySetInnerHTML` |
| JavaScript | `eval`, `Function`, string timers, inline event handlers, script concatenation |
| URL | `href`, `src`, `action`, `Location`, redirects, callbacks, fetch targets |
| CSS | style strings, selector concatenation, dynamic stylesheets |
| SQL | query string concatenation, dynamic identifiers, raw queries |
| Shell | shell commands, command strings, process spawn options |
| Log | string interpolation, raw exceptions, request dumps, terminal output |
| File | path joining with client names, archive extraction, content disposition |
| API | raw exceptions, validation input, debug fields, internal object serialization |

For each sink, the review must answer:

1. What is the data source and where was it validated?
2. What is the final parser context?
3. Does the chosen encoder/serializer/API match that context?
4. Is there any post-encoding parse or decode step that alters interpretation?
5. Does sensitive data or raw input enter errors or logs?
6. Are there tests proving the final result at the sink?

If the final context cannot be determined, an encoder cannot be chosen yet. Trace the data flow to the point of use rather than adding escape functions by guesswork.

## 15. Regressions When Changing Frameworks or Encoders

The following changes require re-running corresponding context tests:

- Upgrading template engines or changing auto-escaping modes.
- Changing frontend frameworks, DOM utilities, or rich-text rendering components.
- Upgrading JSON/XML serializers.
- Changing URL parsers, routers, reverse proxies, or redirect middleware.
- Changing sanitizers or tag/attribute/protocol allowlists.
- Changing database drivers, query builders, or ORMs.
- Changing process APIs, runtimes, or argument-passing mechanisms.
- Changing loggers, APM, tracing, or log export pipelines.
- Changing CSP, nonces, asset hosts, or third-party integrations.

Maintain a regression corpus with synthetic markers, previously discovered cases, expected output contexts, and fixed versions. Do not delete old cases just because the implementation changed. If a test fails, identify whether the change occurred in the parser, encoder, sanitizer, template, or sink; do not relax allowlists or remove assertions just to make the pipeline green.

## 16. Pre-Release Checklist

### Inventory and Design

- [ ] Inventoried input sources and output sinks for routes, jobs, consumers, and UI.
- [ ] Every sink has a defined context and owner.
- [ ] Validation, canonicalization, sanitization, and output encoding are clearly separated.
- [ ] Data is stored in canonical form; encoding occurs at the point of output.
- [ ] No single generic encoder is used across all contexts.

### HTML, JavaScript, and URL

- [ ] HTML text uses auto-escaping; attributes are quoted and encoded.
- [ ] No input is placed into raw HTML or event handlers.
- [ ] URLs are parsed, validated for scheme/host/port, and component-encoded.
- [ ] Redirects/callbacks only target approved destinations.
- [ ] DOM uses `textContent` or typed APIs; `innerHTML` is not used with untrusted data.
- [ ] JavaScript data is not built by string concatenation.
- [ ] Rich text/SVG uses a dedicated allowlist sanitizer with regression tests.
- [ ] Dynamic CSS values are typed and allowlisted.

### JSON, SQL, Shell, and Logs

- [ ] JSON/XML use platform serializers.
- [ ] Error responses do not reflect input or exceptions.
- [ ] SQL uses prepared statements; dynamic identifiers use allowlists.
- [ ] Processes use separate `argv` and application-controlled executables; shells are avoided.
- [ ] Logs use structured logging, bounds, and redaction.
- [ ] CR/LF and control characters cannot forge log lines.
- [ ] APM/tracing/dashboards do not capture or render raw secrets.

### Testing and Regression

- [ ] Tests cover special characters, Unicode, control characters, and boundary inputs.
- [ ] Browser tests inspect the final DOM and resolved URLs.
- [ ] API tests parse responses and verify schemas/types.
- [ ] SQL/shell tests use fixtures, mocks, or sandboxes.
- [ ] File tests cover path traversal, MIME mismatches, and archive boundaries.
- [ ] Error/log tests use synthetic markers to detect leaks.
- [ ] Regression corpus runs after framework, serializer, sanitizer, or gateway changes.
- [ ] CI does not print sensitive payloads when tests fail.

An output sink can only be considered safe when data is handled according to its exact final context, tests verify the outcome after the target parser, and regressions are retained across changes. This checklist helps teams select the right encoder for each context, avoid confusing validation with encoding, and maintain consistent controls from input to HTML, JavaScript, URL, JSON, databases, shells, and logs.
