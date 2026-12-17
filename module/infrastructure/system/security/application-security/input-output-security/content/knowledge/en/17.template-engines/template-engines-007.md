# Testing template escaping and bypasses

In the SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY module, template engines typically auto-escape data when rendering HTML. This mechanism is effective only when properly enabled, templates are recognized with the correct content type, data enters the right context, and content is not mistakenly marked as safe. A single branch using raw syntax, trusted helpers, HTML fragments, or unescaped DOM sinks can cause XSS even when most templates use auto-escaping.

Testing must prove that untrusted data renders strictly as text in its intended context and that the browser does not interpret data as unintended markup, attributes, or URLs. You must check engine configuration, actual templates, render branches, and the DOM after browser parsing. Checking merely whether output contains HTML entities is insufficient if the data enters another context or gets decoded at a later layer.

This lesson distinguishes XSS caused by improperly rendered data from server-side template injection (SSTI) where users control template source; builds an auto-escaping test suite and hunts for bypass paths; clarifies when a sanitizer is needed; and ensures every output sink is protected according to its context.

## 1. What auto-escaping does and does not do

Template engines combine application-controlled templates with runtime data to produce output. For HTML templates, auto-escaping typically encodes special characters so data is interpreted as text or an attribute value rather than markup. Exact behavior depends on the engine, configuration, template mode, and context.

Example:

```html
<p class="comment">{{ comment }}</p>
```

If the engine is in HTML mode and expressions are HTML-escaped, data containing a less-than sign is emitted as a character reference. When the browser parses the output, the content becomes a text node.

Auto-escaping generally reduces risk in HTML text and certain attribute contexts supported by the engine. It does not automatically solve every output context:

- JavaScript source inside script elements has different escaping rules than HTML text.
- CSS sources and style contexts require separate handling.
- URLs require parsing and scheme/host/destination validation; HTML escaping does not make a URL safe.
- HTML fragments marked safe/raw can bypass escaping.
- JSON serialization is not synonymous with JavaScript string encoding.
- Output encoded for one context and moved to another can lose protection or become double-encoded.

Therefore, tests must identify what document type the template renders, where data is inserted, and which encoder the engine applies at that position.

## 2. Distinguishing XSS and server-side template injection

**Template-based XSS** occurs when template source is controlled by the application, yet untrusted data enters the output without appropriate escaping or sanitization. The attacker controls the value, while template logic remains the application's.

**Server-side template injection (SSTI)** occurs when untrusted data is used as template source or evaluated as a template expression. Input can be interpreted by the engine as syntax, expressions, or server-side function calls. Impact varies by engine and sandbox and can be far more severe than HTML display flaws.

| Scenario | What untrusted data controls | Primary control |
|---|---|---|
| Fixed template rendering comments | Comment value | Context-aware auto-escaping, validation, and safe sinks |
| User selecting a template | Template selection key | Template ID allowlist mapped to fixed templates |
| User submitting content to template compiler | Template source | Never compile/execute untrusted source; if mandatory, strict sandboxing and limits |
| User submitting rich HTML | Permitted markup | Allowlist-based HTML sanitizer and dedicated sink |
| User submitting report expressions | Template expression | Constrained DSL, custom parser, function allowlist, and sandbox |

Do not confuse auto-escaping with a sandbox. Auto-escaping processes data in output; it does not stop untrusted template source from accessing objects, calling functions, or performing server-side actions.

## 3. Contexts required in the test matrix

A value safe in HTML body text is not necessarily safe in another context. The test suite must cover actual placement locations:

| Context | Example | What to verify |
|---|---|---|
| HTML body text | Variable inside a p tag | Data becomes a text node and creates no elements |
| HTML attribute | Variable inside a quoted title | Cannot break out of the attribute or add other attributes |
| URL attribute | Variable inside href | URL is parsed/allowlisted separately; HTML escaping does not replace URL validation |
| JavaScript | Variable inside a script element | No direct interpolation; use a JSON serializer/appropriate data channel |
| CSS | Variable inside a declaration | Never insert arbitrary strings into CSS; use tokens/typed CSSOM |
| HTML fragment | Variable through raw/safe filter | Only fragments sanitized under the exact policy render raw |
| JSON response | JSON serializer/filter | Use a JSON serializer; never substitute HTML escaping for JSON encoding |
| Email/text template | Non-HTML template | Do not apply mismatched HTML entity encoding |

For attributes, prefer enclosing values in quotes and letting the engine perform attribute escaping. For URLs, parse the value as a URL and restrict schemes and destinations per business policy before rendering. Never let a URL with an unsupported scheme pass merely because quotes were escaped.

Document the context in component/partial contracts so that when a field moves from a text node to an attribute or script, reviewers know to update controls and tests.

## 4. Baseline escaping test suite

Use a set of values capable of detecting parser misinterpretation, double encoding, and Unicode errors. Use only in test environments:

```text
<probe data-marker="t1">text</probe>
A & B
"quoted" and 'single-quoted'
&lt;probe&gt;
line 1
line 2
Tiếng Việt — café — 😀
```

When rendering a text field inside HTML body text:

- The probe string must display verbatim as text.
- The DOM must contain no probe element created from the data.
- The node's textContent must equal the input data per contract.
- Ampersands and literal entity strings must display accurately without unintended decoding.
- Quotes, Unicode, and newlines must be preserved per display rules.
- No encoding errors or unexpected replacement characters appear.

Browser-side test example:

```javascript
const input = "<probe data-marker=\"t1\">text</probe>";
const host = document.createElement("div");

renderComment(host, input);

assert.equal(host.querySelector("probe"), null);
assert.equal(host.textContent, input);
```

Tests verify the post-parse DOM rather than just inspecting source strings. If the engine renders server-side, use browser integration tests or a DOM parser in the test environment to inspect the resulting structure.

## 5. Verifying auto-escaping configuration

Do not assume an engine always enables auto-escaping. Check configuration where the application initializes the engine/environment and per template type.

- Is auto-escaping enabled for all HTML templates?
- Does configuration depend on file extensions or template names?
- Do templates rendered from strings use the proper environment?
- Are there separate render paths for email, text, XML, or JSON?
- Are any templates precompiled or cached with stale settings?
- Do custom helpers, filters, or extensions return safe markup types?
- Do template inheritance, macros, partials, or components disable escaping locally?
- On configuration error, does the engine fail closed or silently render raw?
- Is configuration consistent across development, staging, and production?

A unit test that simply initializes an engine with good settings does not prove every render path uses that same environment. Check controllers, email renderers, background workers, preview tools, and export features if they use the template engine.

## 6. Common auto-escaping bypass paths

Bypasses typically arise when code explicitly marks content as trusted or switches to raw output APIs.

| Pattern | Common examples | Risk and verification |
|---|---|---|
| Raw/unescaped syntax | safe filter, triple braces | Skips auto-escape; verify source and sanitizer |
| Trusted markup wrappers | Markup(value), SafeString(value) | Labels HTML safe without proving sanitization |
| Raw HTML directives | th:utext, dangerouslySetInnerHTML | Renders HTML instead of text; accept only sanitized fragments |
| Disabling auto-escape | autoescape false, config override | Variables in scope may no longer be escaped |
| Custom helpers | Filters returning safe HTML | May assemble markup from input or skip encoders |
| Decoding after escaping | HTML entity decode | May restore markup characters before hitting a sink |
| DOM raw sinks | innerHTML, insertAdjacentHTML | Browser parses string as HTML; use textContent when displaying text |
| Dynamic template source | Compiling templates from input | SSTI risk; auto-escape does not sandbox templates |
| Reusing output in wrong context | HTML-escaped string used in JS/CSS/URL | Encoder does not match the new sink |
| Caching output in wrong mode | Fragment rendered in text mode then used as HTML | Context and trust label no longer align |

Not every raw API is inherently wrong. Rich text may require rendering sanitized HTML. However, safe status must be tied to the content creation workflow, sanitizer, policy version, and permitted sink. Never mark every string from a user or database as safe merely because it was stored or passed a different validator.

## 7. Testing bypasses by engine

Each template engine has distinct syntax and trust mechanisms. Filter and directive names can vary by version and configuration, so consult the documentation for the runtime in use.

### Jinja

- Verify autoescape is enabled for HTML templates, including templates without standard file extensions.
- Search for the safe filter, Markup objects, and autoescape false blocks.
- Verify string-created templates use the proper environment.
- Confirm macros, includes, and inheritance preserve escaping.
- Render strings with less-than signs, ampersands, quotes, and literal entities; inspect the DOM.

### Twig

- Verify autoescape mode and strategy per template.
- Search for the raw filter and variables/fragments marked safe.
- Inspect includes, macros, and template inheritance.
- Confirm HTML templates use the HTML strategy; JS/CSS/URL templates use dedicated data-passing approaches.
- Confirm custom helpers do not return safe markup from unsanitized input.

### Thymeleaf

- Distinguish th:text (escaped text) from th:utext (unescaped text/markup).
- Audit all uses of th:utext with data from users, databases, or messages.
- Verify HTML/XML template modes and attribute handling.
- Confirm fragments/layouts and expressions do not turn data into template source.
- Run DOM tests confirming plain-text data creates no nodes.

### Handlebars

- Check double-brace and triple-brace syntax; triple braces produce unescaped output.
- Audit helpers using SafeString; verify all parts concatenated into safe output were properly handled.
- Check helpers accepting data from multiple sources that may return HTML.
- Never use generic escape helpers in place of a rich HTML sanitizer.

### React and JSX

- Text/attribute interpolation in JSX is escaped by React via framework mechanisms.
- Search for dangerouslySetInnerHTML and wrappers creating __html objects.
- Confirm data passed to dangerouslySetInnerHTML consists solely of sanitized fragments.
- Do not concatenate untrusted data into scripts, CSS, or URLs assuming JSX protects every context.
- Check component wrappers and HTML-rendering libraries to ensure escaping is not bypassed.

The test suite should record the engine, version, autoescape mode, and permitted raw APIs. Do not copy bypass syntax from one engine to another and assume identical semantics.

## 8. Testing HTML attributes and URLs

A template may escape quotes in an attribute while still accepting an unsafe URL.

```html
<a href="{{ profileUrl }}">Open profile</a>
```

Auto-escaping prevents strings from closing quotes and injecting attributes, yet it does not check whether the URL uses an allowed scheme/host. Before rendering, parse the URL with an appropriate library and enforce an allowlist for scheme, host, port, and path per functionality. For internal links, map resource IDs to server-generated URLs.

Test cases include valid relative URLs, HTTPS to allowed hosts, unsupported schemes, unusual credentials/ports, control characters, whitespace, ambiguous encodings, and redirects to disallowed targets if the server fetches them. Also test values containing quotes and HTML characters.

Do not assert merely that output contains quote entities. Parse the DOM, verify exactly one anchor is created, and confirm the parsed attribute value matches the validated URL.

## 9. JavaScript, CSS, and JSON inside templates

Do not embed user strings directly into JavaScript source just because the template engine auto-escapes HTML. HTML escaping and JavaScript string encoding follow different rules.

Avoid patterns like:

```html
<script>
  const displayName = "{{ displayName }}";
</script>
```

Pass data through a channel with an appropriate serializer, such as a JSON endpoint or framework-supported data binding. When embedding JSON in HTML, use a JSON serializer and handle the HTML script context boundary per framework guidance; valid JSON is not automatically safe when placed verbatim inside a script element.

For CSS, never interpolate data into stylesheet source. Use fixed classes/tokens or CSSOM with property/value allowlists. For JSON responses, use a JSON serializer rather than having an HTML template engine escape individual fields.

Tests should verify that data containing script-closing sequences, quotes, backslashes, newlines, and Unicode cannot terminate or alter script/template structure. Prefer keeping untrusted data out of script sources altogether.

## 10. Raw HTML and sanitizers

Some products require rich text, such as articles supporting bold formatting, lists, or links. In such cases, entity-encoding the entire string would display valid markup as plain text. You need an HTML sanitizer that understands document structure and preserves only the allowed subset of content.

A sanitizer policy should define:

- Permitted tags, such as paragraphs, emphasis, and lists.
- Permitted attributes per tag; strip event handlers.
- Permitted URL schemes/hosts for links and media.
- Handling of style, SVG, MathML, custom elements, and namespaces.
- Rules for malformed HTML, duplicate attributes, and parser repair.
- Library and policy versions; how stored data is re-sanitized when policies change.

Never use regex to strip tags or keywords. HTML parsers can repair malformed markup and have numerous special contexts. Sanitizers must use an appropriate, maintained parser with explicit configuration.

After sanitization, render fragments only through an HTML sink dedicated to rich text. Never use that fragment inside JavaScript, CSS, URLs, HTML attributes, or XML. If a sanitizer returns a trusted/safe object, never convert that object to a string and concatenate it into another context.

## 11. Double encoding and post-render decoding

Escaping too many times corrupts content; decoding after escaping removes protection.

For example, suppose a user enters a literal entity like &lt;probe&gt;. If the engine HTML-escapes exactly once, the ampersand is encoded so the browser displays that exact literal entity string. If the application decodes entities before rendering, the string can turn back into a tag and be parsed as markup if it later hits a raw sink.

- Store data in its original semantic form; do not HTML-encode on input merely for rendering.
- Auto-escape once at the appropriate output sink.
- Never call HTML entity decoding as a generic fix for double encoding.
- Never reuse encoded strings across different contexts.
- If legacy data was stored encoded, migrations must rely on provenance and legacy contracts rather than blanket decoding.
- Test literal entities, special characters, and repeatedly rendered data.

## 12. Testing template source and template selection

If users may select a template, accept an ID/key and map it to a fixed template:

```javascript
const templates = {
  receipt: "emails/receipt.html",
  notice: "emails/notice.html"
};

function renderNamedTemplate(templateKey, model) {
  const templatePath = templates[templateKey];
  if (!templatePath) {
    throw new Error("Unsupported template");
  }

  return templateEngine.render(templatePath, model);
}
```

Never build filenames, template paths, or template contents directly from input. Template source should be managed like code, with reviews, edit access controls, and dedicated deployment pipelines. If the product lets tenants customize templates, restrict syntax, sandbox objects/functions, forbid filesystem/network/secret access, limit time/memory, and isolate tenants. Auto-escaping is not an SSTI sandbox.

Selection tests should cover valid keys, nonexistent keys, path-like values, template aliases, and cache scenarios. Ensure template IDs cannot point to arbitrary files or templates belonging to another tenant.

## 13. End-to-end integration test suite from template to DOM

Encoder unit tests are useful but insufficient. Integration tests must exercise the actual rendering path:

1. Submit test data through the API or application service like a real user.
2. Confirm data is stored in the expected domain format without out-of-contract encoding/decoding.
3. Render the page using the template engine and production-like configuration.
4. Parse the output using a browser or DOM parser in the test environment.
5. Verify textContent, attribute values, element counts, and absence of unintended nodes.
6. Verify URLs are validated, CSS uses only permitted tokens/values, and script data is serialized properly.
7. Verify partials, layouts, emails, previews, and background jobs enforce the same policy.
8. Verify response headers and CSP match deployment configuration.

Assertions should inspect DOM structure, not solely HTML source snapshots. Snapshots help catch regressions, yet they do not prove the browser interprets the output safely.

## 14. Regression tests for bypass paths

Write dedicated tests for each mechanism capable of bypassing auto-escaping:

| Mechanism | Required tests |
|---|---|
| Raw filters/syntax | User data must not enter raw branches; if raw is allowed, accept only sanitized fragments |
| SafeString/Markup | Constructors/helpers never mark arbitrary input as safe |
| Disabling autoescape | Configuration test detects templates/routes rendering raw outside an allowlist |
| Template mode/extension | HTML files are never unintentionally rendered in text/XML mode |
| Partials/macros/includes | Escaping is preserved across every template layer |
| th:utext/dangerouslySetInnerHTML | Accepts only sanitized data; covered by DOM tests |
| Decoding after escaping | No HTML-decode step precedes a raw sink |
| Dynamic template source | Input cannot become template expressions/source |
| Caching | Output is never shared improperly across tenants/contexts or render modes |
| Custom helpers | Helpers handle special characters and never return safe output improperly |

Supplement code review/CI with static search to detect raw APIs such as safe, raw, SafeString, Markup, th:utext, dangerouslySetInnerHTML, innerHTML, autoescape false, and entity decoding functions. Static search generates a review queue; it does not by itself prove presence or absence of vulnerabilities.

## 15. Logging, errors, and operations

When template rendering errors or a sanitizer rejects content, logs should record route/template ID, engine version, correlation ID, context, and error code. Never log full sensitive payloads or tokens.

- Distinguish template parse errors, schema/model errors, and sanitizer errors.
- Never expose stack traces or internal template paths to clients.
- Track usage counts of raw helpers and the sources marked trusted.
- Monitor changes to autoescape configurations, template modes, and sanitizer libraries.
- Require review when adding templates, macros, helpers, or raw sinks.
- Update engines/sanitizers and re-run the regression suite prior to deployment.

If templates can be edited via an admin UI, restrict edit permissions, audit changes, and require review. Templates stored in a database remain executable code affecting viewers; storage location does not make them safe data.

## 16. End-to-end example: profile and comments page

Suppose an application renders a username, profile URL, and comment.

**API boundary:** parse the request, validate types and lengths; authenticate the actor and check permission to post comments. Do not HTML-encode before storing.

**Domain/storage:** store name/comment as textual data; parse and validate the profile URL against policy. Do not label data as HTML-safe merely because it passed validation.

**Template:** use an HTML template with verified auto-escaping. Place name and comment inside body text nodes. Validate the URL first, then render inside href using engine attribute escaping. Never use raw filters.

**Browser:** verify output with DOM tests. Name and comment become text; anchor holds a valid URL; no unexpected nodes exist.

**Rich text:** if comments support markup, use a separate sanitizer and render sanitized fragments only in a component dedicated to rich text.

**CSP and monitoring:** deploy an appropriate CSP, monitor violation reports, and log template ID/correlation ID without sensitive data.

## 17. Testing and review checklist

- [ ] Identify engine, version, template mode, and where auto-escaping is configured.
- [ ] Auto-escaping is enabled for all permitted HTML templates.
- [ ] Dedicated tests exist for HTML text, attribute, URL, JavaScript, CSS, and JSON sinks.
- [ ] Tests use strings with less-than/greater-than signs, ampersands, quotes, literal entities, Unicode, and newlines.
- [ ] DOM parsing tests confirm text data creates no unintended elements/attributes.
- [ ] Audit all raw/safe/unescaped syntax, trusted wrappers, and custom helpers.
- [ ] Audit innerHTML, th:utext, dangerouslySetInnerHTML, and equivalent raw APIs.
- [ ] No untrusted input is used as template source or template path.
- [ ] URLs are parsed/allowlisted separately; CSS/JavaScript never accept arbitrary template strings.
- [ ] Rich HTML uses a parser-based sanitizer with an explicit allowlist and policy version.
- [ ] No HTML-decoding after escaping; no pre-encoding before storage unless part of contract.
- [ ] Tests cover layouts, partials, macros, includes, emails, previews, workers, and caches.
- [ ] Regression tests exist for every known bypass path.
- [ ] CSP, logs, and alerts aid detection without replacing output encoding.
- [ ] Changes to engines, helpers, sanitizers, or template configurations trigger re-testing.

## 18. Design principles to uphold

Template source must be controlled by the application; untrusted data must be passed only through typed models. Auto-escaping must be enabled and tested on the exact engine, template mode, and context. Raw output is reserved strictly for fragments sanitized against an allowlist and only at appropriate sinks. URLs, JavaScript, CSS, and JSON require separate serializers/validators. Testing must span from input values through template rendering to the final DOM while covering helpers and APIs capable of bypassing escaping.

A strong escaping test proves that data displays exactly as entered and cannot alter document structure unexpectedly. A strong bypass test proves that raw, safe, decode, dynamic template, and cache paths are all controlled. Keep both test groups in your regression suite so template or engine configuration changes never silently weaken XSS defenses.
