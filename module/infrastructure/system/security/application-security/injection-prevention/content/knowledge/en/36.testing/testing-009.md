# Template test

## Learning objectives

After this lesson, you will be able to:

- Distinguish **template source** (syntax owned by developers) from **template data** (values from forms, APIs, databases, queues, partners, or AI models); explain why mixing these roles creates **server-side template injection (SSTI)** or client-side template injection risks.
- Design **template tests** verifying untrusted data renders strictly as text, never re-parsed as template expressions, helpers, partials, or commands.
- Test **autoescaping and contextual output encoding** across HTML text, quoted HTML attributes, URL-bearing attributes, and nested contexts like JavaScript/CSS; avoid assuming escaping prevents every form of template injection.
- Write illustrative unit/integration tests with **Python Jinja2/Flask**, **JavaScript Handlebars**, HTML/DOM, and explicitly configured template loaders.
- Detect bugs arising from **dynamic template compilation**, raw/unescaped blocks, client-chosen include/partial names, backend-calling helpers/filters, nested templates, and multi-pass rendering.
- Test harmless expressions, Unicode, markup-looking text, delimiter strings, unknown helper names, oversized inputs, and invalid cases **without needing exploit payloads**.
- Verify **rendered output, DOM structure, side effects, and permissions**: accurate display is insufficient if a template helper read files, queried a database, or made network calls.
- Separate template defenses from parameterized SQL/NoSQL, safe OS command APIs, authorization, CSP, and sandboxes/resource isolation.
- Build test matrices, data fixtures, error checks, and resource-bounded CI pipelines with a review checklist.

This lesson belongs to the **Testing** chapter in the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module examines injection when untrusted data is interpreted as commands, queries, or executable syntax—including SQL/NoSQL, OS command, LDAP, XPath, template, XSS, and prompt injection—covering parameterization, output encoding, testing, and contextual defenses. The scope here covers **data paths traversing template engines and renderers**, focusing on proving data is never elevated to syntax or execution privileges. There are no additional notes for this lesson.

## 1. What is a "Template test" checking?

A welcome page has an application-defined template:

~~~html
<h1>Hello, {{ display_name }}</h1>
~~~

In a system using Jinja2, a user-supplied value might be:

~~~text
New guest! {{ 7 * 7 }}
~~~

Two implementations produce very different outcomes:

- **Safe source boundary:** compile the **code-managed** template, then pass `display_name` as a value. The `{{ ... }}` characters inside the value remain plain text.
- **Risky:** pass the user-supplied string directly into **compile/render as template source**. The engine is now instructed to parse syntax embedded inside the input.

A template test must prove the application's execution path uses the first approach, not merely that "the render function finished and returned HTML."

## 2. Two classes of problems: SSTI and XSS

**SSTI** occurs when an untrusted source influences syntax interpreted by a **server-side template engine**. Depending on the engine, environment, helpers, and privileges, impact ranges from corrupted rendering to data exposure or unintended actions. Not every template bracket is dangerous in every engine.

**XSS/HTML injection** can still occur without SSTI: the template source is trusted, yet data inserted into HTML source **is not escaped in the right context**.

| Flaw class | Boundary broken | Example |
| --- | --- | --- |
| SSTI | Data → template source | Compiling a template from user text |
| Client template injection | Data → browser expression/template | Inserting raw text into a region re-scanned by a client compiler |
| HTML/XSS | Data → HTML/script syntax | Template uses raw/unescaped output |
| Unsafe helper/filter | Data → helper capability | Helper reads files/queries/HTTP from unvalidated arguments |
| Authorization failure | User → out-of-scope resource/action | Template renders another tenant's info |
| Second-order injection | Stored data → syntax in later pass | Text stored safely is fed into a dynamic template later |

**All of these can exist independently.** Enabling HTML autoescaping does not make compiling user text as template source safe.

## 3. Trust flow diagram

~~~mermaid
flowchart TD
  U["Untrusted source: form, DB, queue, AI"] --> P["Parse + validate schema"]
  P --> A["Authorize principal / resource / action"]
  T["Trusted template source + versioned loader"] --> C["Compile template"]
  C --> R["Render: pass untrusted values as data"]
  A --> R
  R --> X{"Output context?"}
  X --> H["HTML text: autoescape / text nodes"]
  X --> V["HTML attribute: quote + attribute escape"]
  X --> L["URL: parse + scheme/origin policy"]
  X --> O["Email/PDF/JSON: per-sink serializer"]
  R --> M["Assert output + side effects + logs"]
  U -. "Must never enter as template source" .-> C
  R -. "Never re-render output as template" .-> C
~~~

Real pipelines may span multiple template renderers and output sinks. **Whenever data crosses into a new parser**, re-verify data/syntax separation; an HTML-escaped string is not automatically safe in SQL, shells, LDAP, or another template compiler.

## 4. Tests need assertions, not just test data

An inadequate test name:

~~~text
should handle template injection
~~~

State the invariant clearly:

> When `display_name` contains template-syntax-looking strings, the renderer must emit the entire value inside a **text node**. It must never become an evaluated expression, a loaded partial, or executed code.

Three complementary assertion types:

1. **Output semantics:** literal text is preserved per business contract, or deliberately rejected per validation policy.
2. **Structure/side effects:** zero extra elements/scripts, zero unintended helper/query/HTTP calls, zero out-of-scope file reads.
3. **Security boundary:** template source comes strictly from a trusted registry, context holds least privilege, and error outputs disclose no internals.

A test asserting only "did not return HTTP 500" can miss bugs: the engine may evaluate an expression and render `200 OK`.

## 5. Multiple testing levels and distinct responsibilities

| Type | Component tested | Value | Limitations |
| --- | --- | --- | --- |
| Unit render test | Real template/engine, fake context | Escaping, literal delimiters, render shape | Bypasses routes/auth |
| Template loader test | Real registry/loader | Prevents arbitrary template selection | May miss helper side effects |
| Helper/filter integration | Engine + helpers + fake/real adapters | Permissions and side effects | Does not verify HTML/browser |
| Service integration | Service + template + test DB | Stored data, multi-tenancy, query scoping | May lack gateway |
| HTTP integration | Route/auth/render/error handler | Body, status, headers, cookies | May lack browser interpretation |
| Browser/DOM test | HTML parser, frontend framework | DOM nodes, event handlers, URLs | Does not model server capabilities |
| CI fuzz/property testing | Varied data/combinations | Discovers edge cases and regressions | Cannot prove all payloads safe |
| Static review/SAST | Source code and config | Spots compile-from-input/raw output | Requires runtime flow confirmation |

This lesson combines **fast unit tests** and **integration tests with real engines**, expanding to HTTP/browser checks matching your actual components.

## 6. Initial test dataset: harmless yet high-signal

Pick strings reflecting syntax across engines **without containing exploit commands**:

~~~text
Normal name
O'Reilly & Partners
Shirt <Classic> "2026"
{{ 7 * 7 }}
{% if true %}hello{% endif %}
${ displayName }
<%= displayName %>
{{unknownHelper}}
{{{displayName}}}
Café and combining Unicode characters
Strings with \, tab, or newline
~~~

Notes:

- Syntax meanings **differ across Jinja2, Handlebars, EJS, Nunjucks, Twig, FreeMarker, and Thymeleaf**. Test with the actual running engine.
- Some strings act as *markers to detect re-compilation*, not exploit payloads.
- If the contract bans control characters or oversized text, the validator may reject them; that is expected when designed.
- If text is stored in the DB, **read it back and render a second time**; stored data does not automatically become trusted.
- Never test payloads designed to read files, open network sockets, or run OS commands in unauthorized environments.

## 7. Jinja2: rendering trusted source with untrusted data

A `pytest` suite using Jinja2 with explicit HTML autoescaping:

~~~python
import pytest
from jinja2 import Environment, select_autoescape

@pytest.fixture
def env():
    return Environment(
        autoescape=select_autoescape(
            enabled_extensions=("html", "htm"),
            default_for_string=True,
        )
    )

def test_template_delimiters_remain_literal(env):
    template = env.from_string("<p>{{ name }}</p>")
    value = "Guest {{ 7 * 7 }}"

    result = template.render(name=value)

    assert "Guest {{ 7 * 7 }}" in result
    assert "Guest 49" not in result

def test_html_markup_is_escaped(env):
    template = env.from_string("<p>{{ name }}</p>")
    result = template.render(name="<strong>Example</strong>")

    assert "&lt;strong&gt;" in result
    assert "<strong>" not in result
~~~

**Why this example is reliable:** `env.from_string()` takes a **constant template written in source code**, never user-supplied `value`. The template has one `{{ name }}` placeholder; `name` is never re-parsed as template source.

Assertions apply specifically to the Jinja2 configuration above; never assume every template engine enables autoescaping by default.

## 8. Jinja2: illustrating the wrong boundary safely

So reviewers can see the contrast:

~~~python
# RIGHT: developer-managed source.
source = "<p>{{ user_text }}</p>"
html = env.from_string(source).render(user_text=raw_value)

# UNSAFE: user text is treated as template source.
html = env.from_string(raw_value).render()
~~~

In exercises, harmless `{{ 7 * 7 }}` in an isolated test environment flags role confusion. **Never compile arbitrary user content with this engine** merely because length/format validation ran.

To fix, repair data flow: pick templates from a **trusted registry** and pass input into context as **data**. Run template compilation only on sources authorized to author templates; if products allow customers to author templates, enforce a dedicated sandbox/isolation/capability model (see later sections).

## 9. Flask: testing the real route instead of only the template object

Suppose Flask uses an **app-managed template file**:

~~~python
from flask import Flask, render_template, request

app = Flask(__name__)

@app.get("/greeting")
def greeting():
    display_name = request.args.get("name", "")
    if len(display_name) > 120:
        return {"code": "INVALID_NAME"}, 400

    return render_template(
        "greeting.html",
        display_name=display_name,
    )
~~~

Contents of `greeting.html` (**reviewed/trusted** file; shown here as text rather than created by this lesson):

~~~html
<h1>Hello {{ display_name }}</h1>
~~~

Flask integration test:

~~~python
def test_http_greeting_keeps_delimiters_as_text():
    client = app.test_client()
    response = client.get(
        "/greeting",
        query_string={"name": "User {{ 7 * 7 }}"},
    )
    assert response.status_code == 200
    output = response.get_data(as_text=True)
    assert "User {{ 7 * 7 }}" in output
    assert "User 49" not in output

def test_http_greeting_escapes_markup():
    client = app.test_client()
    response = client.get(
        "/greeting",
        query_string={"name": "<em>Guest</em>"},
    )
    output = response.get_data(as_text=True)
    assert "&lt;em&gt;" in output
    assert "<em>Guest</em>" not in output
~~~

Run tests against the application's actual template-loader/autoescape setup; the example assumes `greeting.html` is an `.html` template autoescaped by Flask/Jinja. For string templates or other configs, verify actual autoescaping behavior.

## 10. Why HTML autoescaping is insufficient for every sink

A single template can send `display_name` to multiple sinks:

~~~html
<p>{{ display_name }}</p>
<input value="{{ display_name }}">
<a href="{{ return_url }}">Continue</a>
<script>const name = "{{ display_name }}";</script>
~~~

These positions **do not share the same grammar**:

- HTML text: autoescaping/text nodes fit.
- Quoted HTML attributes: must quote and escape for attribute context.
- `href`: beyond attribute escaping, requires a **URL scheme/origin allowlist**.
- Inline JavaScript: HTML autoescaping is generally **insufficient for JS literals and HTML script parsing**; avoid embedding user text directly.
- Inline CSS or event handlers: require typed/style/handler APIs; never insert raw values as code.

Template tests must verify **each specific sink**. Passing `<p>{{ name }}</p>` proves nothing about `href`, `onclick`, or `<script>`.

## 11. When only text is needed, prefer DOM text nodes

Frontends can render API data via:

~~~js
const node = document.createElement("p");
node.textContent = profile.displayName;
container.appendChild(node);
~~~

Do not switch to:

~~~js
// UNSAFE: turns text into HTML source.
container.innerHTML = "<p>" + profile.displayName + "</p>";
~~~

A test in a DOM environment like `jsdom`:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const {JSDOM} = require("jsdom");

test("literal markup spawns no DOM element", () => {
  const dom = new JSDOM("<div id='preview'></div>");
  const root = dom.window.document.getElementById("preview");
  const value = "<span>Example</span> {{ 7 * 7 }}";

  const p = dom.window.document.createElement("p");
  p.textContent = value;
  root.appendChild(p);

  assert.equal(root.querySelector("span"), null);
  assert.equal(p.textContent, value);
});
~~~

`jsdom` checks **DOM shape**, without fully reproducing browser CSP, script execution, or navigation semantics. Add browser E2E tests for URL policies, Trusted Types, and XSS-specific behavior.

## 12. HTML assertions should check both content and structure

A string check such as:

~~~python
assert "&lt;" in output
~~~

proves only partial escaping. Stronger checks:

- Verify output text nodes match the original value per business contract.
- Verify element counts and types match the reviewed template.
- No event-handler attributes generated from data.
- No `script`, `iframe`, or unexpected URLs created from input.
- Quoted attributes do not break out into a second attribute.
- For rich HTML, sanitizers retain only allowlisted tags/attrs/schemes.
- Use a real browser parser whenever HTML parsing semantics affect the outcome.

**Do not snapshot an entire HTML page and treat every diff as an attack.** Snapshots help with regressions, whereas **security invariants** need explicit, stable assertions.

## 13. Handlebars: testing trusted template compilation and escaping

Handlebars uses `{{value}}` for escaped data in normal HTML output. Template source must be managed by developers:

~~~js
const Handlebars = require("handlebars");

const compiled = Handlebars.compile(
  "<p class='title'>{{title}}</p>"
);

const output = compiled({
  title: "Guest {{helperName}} <strong>Test</strong>"
});
~~~

Unit test with the real engine:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const Handlebars = require("handlebars");

test("Handlebars does not recompile content inside data", () => {
  const template = Handlebars.compile("<p>{{ title }}</p>");
  const input = "One {{example}} and <strong>Markup</strong>";

  const output = template({title: input});

  assert.ok(output.includes("{{example}}"));
  assert.ok(output.includes("&lt;strong&gt;"));
  assert.ok(!output.includes("<strong>Markup</strong>"));
});
~~~

**Meaning:** a marker like `{{example}}` inside `title` **does not trigger a lookup/helper**; if it turns into markup/code, check whether template data is being re-rendered.

Do not assume Handlebars and Jinja2 evaluate the same syntax identically. Test against the **deployed engine version and extensions**.

## 14. Handlebars raw output and `SafeString` are distinct boundaries

Handlebars allows unescaped output with syntax like:

~~~html
<div>{{{description}}}</div>
~~~

This can be valid for **HTML verified as trusted under policy**, never for raw user text.

Comparative test:

~~~js
const escaped = Handlebars.compile("<div>{{description}}</div>");
const raw = Handlebars.compile("<div>{{{description}}}</div>");
const value = "<em>text</em>";

assert.ok(escaped({description: value}).includes("&lt;em&gt;"));
assert.ok(raw({description: value}).includes("<em>text</em>"));
~~~

The second line deliberately contrasts behavior, **not recommending raw user HTML display**. If rich HTML is required, use a dedicated HTML sanitizer, an explicit policy for tags/attributes/URL schemes, and post-render tests. `Handlebars.SafeString` or equivalents are application trust declarations; they **do not automatically sanitize** passed data.

Never treat passing input validation as sufficient reason to wrap a value in `SafeString`.

## 15. Handlebars helpers: risk stems from capabilities, not only syntax

Engines allow registering helpers in code:

~~~js
const Handlebars = require("handlebars");

Handlebars.registerHelper("displayCurrency", value => {
  const cents = Number(value);
  if (!Number.isSafeInteger(cents) || cents < 0) {
    return "Unknown";
  }
  return (cents / 100).toFixed(2);
});
~~~

A number-formatting helper has a very different surface from a helper empowered to:

- Access the filesystem.
- Read environment variables.
- Run queries or look up other users.
- Issue HTTP/webhook calls.
- Perform state-changing system actions.

Template tests must confirm **untrusted input never controls which helper is called**, and any helper with permitted side effects acts only after authorization.

Spy/counter test pattern:

~~~js
let dangerousHelperCalls = 0;
const engine = Handlebars.create();

engine.registerHelper("internalOperation", () => {
  dangerousHelperCalls++;
  return "disabled-in-test";
});

const render = engine.compile("<p>{{content}}</p>");
const output = render({
  content: "{{internalOperation}}"
});

assert.equal(dangerousHelperCalls, 0);
assert.ok(output.includes("{{internalOperation}}"));
~~~

This tests **no re-evaluation of template data**. It does not prove a privileged helper is safe when called by a trusted template; helper permission/capability tests are needed separately.

## 16. Nunjucks: autoescaping and compile-from-input

Nunjucks uses Jinja2-like syntax, yet must be configured and tested in its JavaScript environment:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");
const nunjucks = require("nunjucks");

const env = new nunjucks.Environment(null, {
  autoescape: true
});

test("data with template delimiters stays text", () => {
  const source = "<p>{{ name }}</p>";
  const value = "Guest {{ 7 * 7 }} <em>Test</em>";

  const html = env.renderString(source, {name: value});

  assert.ok(html.includes("{{ 7 * 7 }}"));
  assert.ok(html.includes("&lt;em&gt;"));
  assert.ok(!html.includes("<em>Test</em>"));
});
~~~

`renderString` here takes a **trusted constant template from code**. If `source` were replaced with user content via `renderString(rawContent, ...)`, tests must flag that path as **compile-from-untrusted-source**, not normal text rendering.

`autoescape: true` protects the engine's supported **HTML output context**; it does not fix URL schemes, SQL inside custom filters, or template loader permissions.

## 17. Template loaders: template paths are structure requiring control

A request letting clients choose:

~~~json
{
  "templateName": "../../internal/admin-page",
  "displayName": "User"
}
~~~

Even when a template loader has path-traversal checks, **never treat a client-supplied template name as permission to load arbitrary templates**.

Design with a server-managed registry:

~~~python
APPROVED_TEMPLATES = {
    "WELCOME": "emails/welcome.html",
    "RECEIPT": "emails/receipt.html",
}

def select_template(template_code: str) -> str:
    if template_code not in APPROVED_TEMPLATES:
        raise ValueError("Unsupported template")
    return APPROVED_TEMPLATES[template_code]
~~~

Test:

~~~python
import pytest

@pytest.mark.parametrize("value", [
    "", "../private", "admin/internal",
    "UNKNOWN", None, 123, [], {},
])
def test_rejects_unknown_template_ids(value):
    with pytest.raises((ValueError, TypeError)):
        select_template(value)

def test_approved_template_ids():
    assert select_template("WELCOME") == "emails/welcome.html"
~~~

Also test **authorization by template type**: payroll reports or admin emails may belong only to specific roles. A registry alone does not enforce permissions over the data a template accesses.

## 18. Includes, partials, layouts, and macro names

A trusted template may contain an include/layout/partial:

~~~html
{% include "partials/card.html" %}
~~~

If code substitutes the partial name from user-supplied values, risks include picking wrong templates, bypassing read access, loading files outside allowed roots, or altering render logic.

Critical tests:

1. Every template/include comes from **allowlisted IDs or server-owned config**.
2. No fallback "if unknown, use the raw string as a path."
3. Nested includes/extends/imports remain confined by the loader.
4. No file reads outside the trusted template root.
5. No external URLs as template source unless explicitly specified by the use case.
6. Per-role/per-tenant access policies per template type.
7. Raw template-loader errors never copied into HTTP responses.
8. Compiled template caches include tenant/permission keys whenever visibility is scoped.

You do not need to prove loader path traversal by reading secret files; unit/integration tests proving **unknown template IDs are rejected before the loader** provide stronger, safer assurance.

## 19. Double rendering: compiling output a second time

A frequent design flaw:

~~~python
# Pass 1: trusted template source, untrusted data.
first = env.from_string("<p>{{ comment }}</p>").render(
    comment="{{ 7 * 7 }}"
)

# Pass 2: output re-interpreted as template source.
second = env.from_string(first).render()
~~~

Depending on the engine and autoescaping settings, the second pass can evaluate delimiters embedded inside rendered content. **Never re-render HTML/text containing user data as template source.**

Testing focuses on **multi-stage dataflows**:

~~~python
def test_rendered_output_is_not_recompiled(env):
    original = "{{ 7 * 7 }}"
    first = env.from_string("<p>{{ value }}</p>").render(
        value=original
    )
    assert original in first

    # Real pipeline only stores/sends first as output,
    # never calling env.from_string(first) again.
    response_html = first
    assert original in response_html
~~~

This test illustrates the design invariant, though it cannot prove **absence of recompilation** if another workflow still calls the template compiler. Add spies/wrappers on entrypoints like `from_string`, `compile`, and `renderString` to verify inputs are trusted templates.

## 20. Stored/second-order template injection

User data can travel through:

~~~mermaid
flowchart TD
  A["User input"] --> B["API validation"]
  B --> C["Parameterized INSERT"]
  C --> D["Database"]
  D --> E["Background job / scheduled email"]
  E --> F{"Used as data or source?"}
  F -->|"Data"| G["Trusted template + values"]
  F -->|"Source"| H["Second-order template injection risk"]
  G --> I["HTML/email/PDF serializer"]
~~~

A useful integration test must:

- Seed a comment with template delimiters, markup-looking text, and Unicode.
- Store it via parameterized API/query.
- Read it back from DB via the real job/repository.
- Render with an **application-controlled template source**.
- Assert delimiters remain literal and HTML is contextually escaped.
- Verify no unintended helper/network/file/DB operations occurred.
- Verify email/export output matches the contract.
- Verify DB data preserves the original business value without double encoding.

**The database does not "clean" data.** Stored strings never automatically become trusted template sources.

## 21. Templates generating emails, notifications, and PDFs

Template output is not limited to web HTML. The same `displayName` can enter:

| Sink | Parser/format | Test conditions |
|---|---|---|
| HTML email body | Email client HTML parser | Escaped content, URL policy applied |
| Plain-text email body | Text + mail transport | Unicode/CRLF per serialization |
| Email subject/header | MIME/header grammar | Header builder preventing CRLF injection |
| HTML-to-PDF generator | Renderer HTML/CSS/assets | No out-of-policy URL/file loads |
| Markdown email | Markdown → HTML | Post-render sanitization if needed |
| JSON notification | JSON serializer | Safe data, never turned into HTML |
| CSV/XLSX attachment | Spreadsheet importer | CSV writer + formula/cell-type policy |
| SMS/push | Dedicated text/protocol | Bounded length, never fed to secondary HTML sink |

For example, subject headers must never be built via raw line concatenation even if the HTML body is escaped. Likewise, PDF renderers may fetch fonts, images, or CSS URLs depending on implementation; test network/filesystem access and loader policies whenever data influences URL/resource selection.

**Template tests must target the real output sink**, not just the template engine name.

## 22. Markdown and rich-text pipelines

A product letting users write Markdown:

~~~text
**Event Name**

Welcome <attendee>.
~~~

Workflow:

~~~text
Untrusted Markdown
      ↓
Parse Markdown with explicitly configured library
      ↓
Render HTML
      ↓
Sanitize HTML against tags/attributes/URLs allowlist
      ↓
Safe HTML sink
~~~

What to test:

- Does the Markdown parser allow raw HTML?
- Are link/image URL schemes checked?
- Does the sanitizer run **after the final HTML-generating step**?
- Is content decoded/mutated **after sanitization**?
- Does the client use a raw HTML sink bypassing the sanitizer?
- Are sanitizer/renderer versions pinned and regression-tested?
- Can template-delimiter-looking untrusted text be **re-compiled by a subsequent layer**?

If rich markup is unnecessary, render plain text and avoid opening HTML capabilities.

## 23. URLs inside templates: escaping differs from URL policy

Example:

~~~html
<a href="{{ next_url }}">Continue</a>
~~~

HTML escaping inside a quoted attribute does not guarantee the value is an allowed URL. Template tests must check **scheme, origin, redirect target, and resource access permissions**.

Illustrative JavaScript URL policy helper:

~~~js
function approvedDownloadUrl(raw) {
  const url = new URL(raw, "https://app.example.test");
  const approvedOrigins = new Set([
    "https://downloads.example.test"
  ]);

  if (
    url.protocol !== "https:" ||
    !approvedOrigins.has(url.origin) ||
    url.username || url.password
  ) {
    throw new Error("Unsupported download URL");
  }
  return url.href;
}
~~~

Tests need no dangerous payloads: use `http:`, an unknown host, relative paths, URL credentials, Unicode domains, and valid URLs. `URL()` parsing does not replace file access permissions; download APIs must still check principal/resource.

Alongside URL validation, embedding URLs into HTML source still requires **quoted attribute serialization** handled by the framework.

## 24. HTML script, CSS, and event-handler contexts

A source template might contain:

~~~html
<script>
  const greeting = "{{ greeting }}";
</script>
~~~

Even when `greeting` is HTML-escaped, this is a **nested context**: an outer HTML parser and an inner JavaScript parser. Never use HTML autoescaping as a general JS-literal serializer.

Recommended approach:

- Fetch data from a JSON endpoint, parse it, and bind via DOM `textContent`/component text expressions.
- When bootstrapping JSON inside HTML, use the **framework's dedicated HTML-safe `<script>` embedding helper**; test delimiters and HTML parser behavior.
- Never concatenate input into inline `on*` handlers, `javascript:` URLs, or JS source.
- For CSS values, use style/CSSOM APIs and typed values/allowlists, never raw CSS strings.
- CSP/Trusted Types mitigate browser XSS, **yet do not stop a server-side template engine from evaluating expressions when source is untrusted**.

Template tests must check **output contexts separately**, never relying on one encoder for every grammar.

## 25. Data-accessing templates: helpers/filters and authorization

A trusted template source might call a helper:

~~~text
renderInvoice(customerId):
    helper loadCustomer(customerId)
    print customer summary
~~~

If a caller supplies another tenant's `customerId`, trusting the template source **does not prove** permission to read that customer.

Check:

- Principal/tenant/resource/action are resolved before calling the helper.
- Helpers query data within a **trusted scope**, never a client-asserted `tenantId`.
- ORM/SQL uses parameter binding and row predicates.
- Helpers have zero arbitrary access to system credentials/files/network.
- Templates do not receive full `db`, `request`, `secrets`, `process`, or service containers unnecessarily.
- Field-level authorization blocks leaking internal fields even on valid rows.
- Helpers never log or render raw exceptions back to callers.
- Templates shared across admins and ordinary users enforce separate policies.

**Injection prevention and authorization are independent:** a value incapable of becoming a template expression can still be an unauthorized resource ID.

## 26. User-authored template sources: a completely different threat model

Some products intentionally allow customers to author email, report, or dashboard templates. Here users **are genuinely authorized to supply template source**, so checking only whether `{{ ... }}` evaluates is insufficient; this is an **execution language/capability** requiring a dedicated privilege model.

Risk-reduction options in priority order:

1. **Reduce expressiveness:** provide a DSL/structured layout with permitted fields, conditions, and helpers rather than a full engine exposing arbitrary objects.
2. **Never expose sensitive objects:** keep `request`, `app`, `db`, filesystem handles, secrets, environment, and service containers out of the render context.
3. **Restrict helpers/filters:** give each helper minimal data; remove dangerous side effects.
4. **Isolate runtime:** if untrusted sources must be rendered, consider process/container isolation matching your threat model with restricted file/network rights and time/memory budgets.
5. **Enforce template ownership/versioning:** principals can edit/view only authorized templates.
6. **Publishing/preview workflow:** separate draft, approval, preview, and production with versioning and auditing.
7. **Outputs still require sink safety:** HTML/URL/email/PDF outputs are not automatically safe merely because the template language is restricted.

A template engine sandbox **does not prove absolute safety for arbitrary untrusted content**. Evaluate engine version, extensions, allowlisted capabilities, and execution environment together.

## 27. Jinja2 sandbox: test within bounds without promising absolute isolation

Jinja2 provides `SandboxedEnvironment` to restrict certain template operations. It can be **one defense layer** when author-provided templates are required, yet a sandbox alone **does not replace** OS isolation, resource limits, and auditing exposed objects.

Illustrative test configuration:

~~~python
from jinja2 import StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

def make_preview_env():
    return SandboxedEnvironment(
        autoescape=select_autoescape(
            default_for_string=True
        ),
        undefined=StrictUndefined,
    )

def test_preview_does_not_get_sensitive_context():
    env = make_preview_env()
    tpl = env.from_string("<p>{{ greeting }}</p>")

    html = tpl.render(greeting="Hello")

    assert "Hello" in html
~~~

This test verifies rendering with a **minimal context**; it does not prove the sandbox stops every escape or DoS vector. Production testing must verify:

- Context contains only authorized JSON-like/immutable data fields.
- Helpers and attribute access are restricted.
- Zero unintended file/network/OS capabilities.
- Loaders cannot read another tenant's templates.
- Rendering enforces deadlines, output-size caps, and worker isolation.
- All extensions/upgrades are re-tested.
- Sandbox errors leak no internals.

Never try to build a "safe sandbox" merely by blocking a few characters or stripping strings like `import` from input.

## 28. Resource exhaustion: harmless expressions can still be expensive

A template engine can generate huge outputs or loop excessively without ever touching OS/files:

- Looping over massive record counts.
- Deep nesting or cyclic includes.
- Heavy helpers hitting the database repeatedly.
- Unusually large template outputs/rendered HTML.
- Rich-text/Markdown parsers handling giant inputs.
- Preview endpoints hammered concurrently.
- PDF renderers fetching many assets or stalling on networks.

Template tests should verify **budgets and behavior**:

| Limit | Assertion |
| --- | --- |
| Max template source size | Oversized rejected before compile |
| Max data fields/length | Unbounded objects/arrays rejected |
| Max render duration | Deadlines/timeouts handled cleanly |
| Max output bytes | Large output blocked and cleaned up |
| Max includes/partials | No infinite recursion |
| Max helper calls | Cannot hammer backend unboundedly |
| Concurrency quota | Worker pool not starved by one tenant |
| Network/file permissions | Zero out-of-allowlist access |

Never test patterns meant to hang production systems. Use **dedicated test renderers with tight bounds** and runner timeouts so suites never exhaust CI resources.

## 29. Testing helpers have no unexpected side effects

Even with trusted template sources, helpers can read files or call networks based on arguments. Tests must observe **behavior**, not just output strings.

Example catalog-reading helper using dependency injection:

~~~js
function makeHelpers(catalog) {
  return {
    async lookupProduct(productId, principal) {
      return catalog.findVisibleById({
        productId,
        tenantId: principal.tenantId,
        userId: principal.userId
      });
    }
  };
}
~~~

Tests can use a fake catalog spy to assert:

- Calling with tenant A's ID returns only tenant A products.
- Tenant B IDs are denied/not found.
- Zero raw filter/query operators created by input.
- Catalog is never called when the template only displays text.
- Call counts stay within budget (preventing N+1/DoS).
- On dependency error, public output uses a generic error without leaking SQL/URL/tokens.

If the engine does not support asynchronous helpers or return semantics like this, **build view models in a service layer first** and pass only pre-authorized plain data to the template. Separating data fetching from rendering simplifies both authorization and testing.

## 30. Template errors: never leak template source, file paths, or stacks

A template engine might raise:

~~~text
TemplateNotFound: ../../private/receipt.html
UndefinedError: 'internal_access_token' is undefined
TemplateSyntaxError: unexpected token at line 52
at /srv/app/templates/private/email.html:52
~~~

These messages must never reach clients. On public routes, uncategorized errors should return a **generic code**:

~~~json
{
  "code": "TEMPLATE_RENDER_ERROR",
  "message": "Unable to generate content right now.",
  "requestId": "req_5fa2"
}
~~~

`TEMPLATE_RENDER_ERROR` can serve as a stable public code if allowed by the API contract, omitting raw source, file paths, stacks, context values, and other tenants.

Test errors from:

- Missing/misconfigured templates.
- Unknown variables/strict undefined.
- Filter/helper exceptions.
- Invalid configs or render timeouts.
- Loader permission denials.
- Failures in post-render PDF/email export steps.
- Streaming pipelines after headers have been flushed.

Internal telemetry records only **operationId, allowlisted templateId/version, errorCategory, requestId**, and authorized metadata. Never log full render contexts by default.

## 31. HTML autoescaping ≠ SQL/NoSQL query safety inside helpers

A custom filter might query the database:

~~~python
# DO NOT: SQL built from string concatenation on data.
def unsafe_lookup(term, db):
    sql = "SELECT id FROM products WHERE name = '" + term + "'"
    return db.query(sql)
~~~

Even if output is later HTML-escaped, the database query received unsafe input. Better alternative:

~~~python
def safe_lookup(term, db, tenant_id):
    return db.execute(
        "SELECT id FROM products "
        "WHERE tenant_id = %s AND name = %s",
        (tenant_id, term),
    )
~~~

This assumes a DB-API driver using `%s` placeholders; syntax varies by driver. `tenant_id` must come from the trusted principal. In practice, **query at the service layer** and pass validated results to the template as plain data.

Integration tests must verify:

- Queries bind parameters rather than concatenating raw user text.
- Zero cross-tenant rows returned.
- Helpers are never invoked by **template delimiters inside data**.
- Errors leak no SQL or parameters.
- Results are emitted with context-appropriate HTML/JSON/email encoding.

**HTML safety and query safety are two separate invariants.**

## 32. Client-side template compilation and DOM insertion

A frontend framework may compile templates in the browser, or an app may use `innerHTML` followed by another library scanning the DOM for template expressions. API data placed inside a re-scanned region can create **client-side template injection**.

Tests:

1. Usernames containing client framework syntax delimiters render strictly as text.
2. UI uses text expressions/DOM text APIs, never feeding user strings as template source.
3. No `compile`, `eval`, or `new Function` called on input.
4. Never re-render user-controlled HTML fragments as component templates.
5. Where `v-html`, `dangerouslySetInnerHTML`, or equivalents are used, enforce dedicated sanitizer policies.
6. Client error UIs never display raw `templateError.stack` via an HTML sink.
7. Verify browser DOM structure, not just string snapshots.

Syntax markers vary across modern frameworks. Base tests on the **exact deployed runtime/framework version** rather than assuming every `{{ }}` behaves alike.

## 33. Template-based i18n and dynamic translations

Translations may contain placeholders, plural/select expressions, or HTML depending on the i18n library. A translation catalogue imported from an external CMS acts as **template source in a broad sense**.

Example:

~~~text
Translation key: order.confirmed
Vietnamese: Đơn hàng {orderId} đã được xác nhận.
English: Order {orderId} confirmed.
~~~

Verify:

- Are translators allowed to insert HTML, arbitrary helpers, or references to sensitive fields?
- Are client-selected translation keys/locales allowlisted?
- Are placeholder values serialized per output context?
- Is plural/select syntax parsed by a **trusted i18n parser**, never evaluating user strings?
- Do missing translations avoid exposing source paths or sensitive internal keys?
- Does switching locales preserve authz and keep template roots fixed?
- Are translation updates versioned and reviewed before publishing if they control markup?

When translator-authored content acts as code-like template source, apply **commensurate permission and review controls**, never treating it like ordinary user text.

## 34. Template caches and multi-tenant isolation

A renderer caches compiled templates:

~~~text
cache key: welcome-template
cache value: compiled template for tenant A
~~~

If tenant B has its own template yet cache keys omit tenant/version/permission scope, tenant B may receive the wrong template or data held in shared render state.

Tests:

- Tenants A and B share a logical template code with different versions → sources never mix.
- Updating A's template does not affect B's compiled template.
- Never cache **rendered HTML containing PII** under keys shared across principals.
- After revoking/unpublishing templates, cache invalidation matches the contract.
- Preview vs. published templates never collide in cache.
- Helpers retain no mutable principal/context state across requests.
- Concurrent rendering never mixes state between users.

Template safety is not just escaping. **Cache keys and lifetimes are also trust boundaries.**

## 35. Template renderer logging is an output sink

Renderers and template loaders may log:

~~~text
rendered context: {"email":"person@example.test", "token":"..."}
template error: value was "{{ 7 * 7 }}" at line 12
~~~

Risks:

- Logging full contexts leaks passwords, tokens, and customer data.
- Error logs or traces capture sensitive full template sources.
- Dynamic helpers log raw HTTP responses or SQL params.
- Logs exported to CSV and opened in spreadsheets introduce formula-injection risks.
- Support dashboards might render log lines via raw HTML sinks.

Events should use **code-managed identifiers**:

~~~json
{
  "event": "template.render.failure",
  "templateId": "WELCOME",
  "templateVersion": 3,
  "errorCategory": "TEMPLATE_RENDER_FAILURE",
  "requestId": "req_5fa2"
}
~~~

Never log raw `context` or raw exception messages by default. Enforce access controls, masking, retention, and test with **fake canary secrets**, never real data.

## 36. Property-based/fuzz tests for template data

Beyond ten static strings, generators can produce:

- Text with brackets, quotes, and HTML-tag-like strings.
- Unicode NFC/NFD, combining marks, emoji, RTL/bidi per policy.
- Empty/very long strings and boundary lengths.
- Numbers/booleans/null/arrays/objects if allowed by schema.
- Delimiter patterns of the **active engine**, passed as data.
- Quoted attributes, URL components, and Markdown links.
- Strings stored in the DB and rendered after multiple transformation steps.

Example property:

~~~text
Given: trusted source template, schema-valid data.
When: rendered by real engine.
Then:
  - data is never recompiled as template source;
  - output preserves semantic text;
  - DOM has no elements/attributes outside template policy;
  - zero unexpected helper/file/network calls;
  - output size/time stay within budget;
  - error responses contain no internal context.
~~~

When fuzzing finds a failure, **shrink/replay seeds** to reproduce. Cap case counts, output bytes, and render durations in CI. A green fuzz suite alone does not prove every syntax/extension was tested.

## 37. Testing source provenance with a registry test double

To prove the compiler receives only trusted source, place an adapter between the app and engine:

~~~js
const TRUSTED_TEMPLATES = Object.freeze({
  WELCOME: "<h1>Hello {{name}}</h1>",
  RECEIPT: "<p>Receipt: {{receiptId}}</p>"
});

function renderTrusted(engine, key, data) {
  if (!Object.hasOwn(TRUSTED_TEMPLATES, key)) {
    throw new Error("Unknown template code");
  }

  const compile = engine.compile(TRUSTED_TEMPLATES[key]);
  return compile(data);
}
~~~

Test:

~~~js
const Handlebars = require("handlebars");
const assert = require("node:assert/strict");

const testData = "{{internalOperation}}";
const actual = renderTrusted(
  Handlebars, "WELCOME", {name: testData}
);

assert.ok(actual.includes(testData));
assert.throws(() => renderTrusted(
  Handlebars, "../internal/private", {name: "A"}
));
~~~

This illustrates a **registry boundary** for small apps. For file loaders/partials or compiler caches in production, enforce the same policy at the actual loader. Avoid leaving an alternate "preview" or "admin override" path taking raw source without separate privileges and isolation.

## 38. Checking side effects with spies when data contains helper-like syntax

Clean output does not rule out hidden side effects. If the system exposes capability-bearing helpers, use spies to confirm **data values never trigger helpers**.

Jinja2 test-environment example:

~~~python
def test_user_data_never_calls_template_function(env):
    calls = []

    def internal_action():
        calls.append("called")
        return "INTERNAL"

    env.globals["internal_action"] = internal_action

    # Only code-owned template source is compiled.
    trusted_source = "<p>{{ user_text }}</p>"
    template = env.from_string(trusted_source)

    result = template.render(
        user_text="{{ internal_action() }}"
    )

    assert "{{ internal_action() }}" in result
    assert "INTERNAL" not in result
    assert calls == []
~~~

If a trusted template **intentionally** invokes `internal_action()`, the spy records it; that is a separate policy concern and not automatically an injection bug. Tests must distinguish **developer-intended calls** from **calls triggered by untrusted data**.

For helpers touching filesystems/DBs/networks, better to **omit them from the rendering context** whenever unnecessary. When needed, fake adapters and permissions verify no unauthorized side effects occur. Never test against production resources.

## 39. Test matrix by source, engine, and sink

| Source / scenario | Parser or sink | Evidence to collect |
| --- | --- | --- |
| Form `display_name` | Jinja2 HTML text | Template markers stay literal |
| HTML-looking data | Jinja2/Handlebars escaping | No markup spawned from data |
| Text inside HTML attribute | HTML parser | No new attributes created |
| URL inside link | URL parser/browser | Scheme/origin allowlisted |
| Data in inline script | HTML + JS parsers | Not embedded directly via HTML-escape |
| User-supplied Markdown | Markdown → HTML | Sanitizer enforces tags/attrs/URLs |
| Stored DB comment | Job + template | Stored text never recompiled |
| Email subject | MIME/header serializer | Header structure unaltered |
| HTML email body | HTML sanitizer/escaping | Matches text/markup policy |
| HTML-to-PDF | HTML/PDF renderer | No out-of-policy resource fetches |
| Client-side display | DOM/framework renderer | Data never becomes template source/elements |
| User-chosen template ID | Loader/registry | Unknown IDs rejected |
| Nested partial/include | Template loader | No access outside trusted root/scope |
| Authorized user template | Restricted renderer | Properly scoped, resource-limited |
| DB-accessing helper | DB/service | No cross-tenant/ACL queries |
| Network-accessing helper | Fake HTTP/egress policy | Zero out-of-allowlist requests |
| Template syntax error | Public error mapper | Leaks no file paths/source/context |
| Compiled template cache | Multi-tenant environment | Sources/contexts never mix |
| Long template input | Render budget | Safe timeout/size limits |
| Template engine upgrade | CI regression | No unintended escaping/loader shifts |
| Logging/tracing | Structured telemetry | Leaks no full context/secrets |

Each row needs at least a **test ID, fixture, expected behavior, and owner**. This is a starting matrix; adapt it to the exact engines and outputs used by your app.

## 40. Positive, negative, and regression assertions

A strong suite covers three groups:

**Positive:** valid data such as names with punctuation, Unicode, currency amounts, and permitted links render/format properly. Security controls must not break legitimate data.

**Negative:** syntax markers, raw HTML, unknown template IDs, wrong tenants, untrusted URLs, and oversized inputs **never trigger unintended syntax or privileges**. Depending on contract, they render literally as text or are deliberately rejected.

**Regression:** if code switches from `{{ name }}` to raw output, from a trusted template loader to dynamic source, or changes rendering engines, tests must fail when invariants break.

Sample assertions:

~~~text
Template source:
  selected solely from authorized registry.

Template data:
  `{{ ... }}` delimiters never re-evaluated.

HTML output:
  text never becomes elements or event handlers.

URL:
  scheme/origin obey policy.

Helper calls:
  zero side effects outside approved workflows.

Authorization:
  no cross-user/cross-tenant records or fields leaked.

Errors:
  leak no source, stacks, file paths, or tokens.

Resources:
  time/output/memory stay within budget.
~~~

A test throwing no exceptions or asserting only HTTP `200` cannot replace these checks.

## 41. Anti-patterns and how tests catch them

| Anti-pattern | What tests or reviews should do |
| --- | --- |
| Calling `env.from_string(userText)` | Audit sources of every `compile` entrypoint |
| Compiling first-pass rendered HTML | Test second render/spy compiler inputs |
| Using `{{{value}}}` on untrusted data | Assert literal markup is escaped |
| Passing user HTML straight to `SafeString` | Review sanitizer/allowed HTML provenance |
| Template loader accepting raw paths | Reject unknown/relative/path-like IDs |
| Partials/includes from raw input | Verify server-owned registry/loader |
| Enabling autoescape and trusting every context | Test URL/JS/CSS/attributes separately |
| Exposing `db`, `process`, `request` to engine | Inspect context/feature capabilities |
| Helpers building dynamic SQL/OS commands | Parameter binding/argv/authorization tests |
| Sandboxes lacking resource limits | Render budget and isolation tests |
| Unscoped compiled/rendered HTML caches | A/B multi-tenant cache tests |
| Storing HTML entities instead of business text | Double-encoding/round-trip tests |
| Rendering only once at HTTP ingress | Stored/second-order pipeline tests |
| Errors returning raw template exceptions | HTTP/GraphQL error canary tests |
| Logging full render contexts | Canary + telemetry field allowlists |
| Snapshotting output without side-effect checks | Spy backend calls and DB state |
| Preview policy differing from production | Test identical renderer/config or document gaps |
| Testing solely with fake engines | Integrate with real engine at pinned version |
| Frontend framework/parser compiling user DOM | DOM/client compiler boundary tests |
| Users creating templates without publish rights | Ownership/approval workflow tests |
| Running test probes against production | Use authorized isolated environments |

**Review rarely exercised paths** such as previews, exports, notification retries, scheduled reports, translations, and admin dashboards—these are prime spots for recompiling stored data.

## 42. CI for Template tests

Suggested pipeline:

~~~mermaid
flowchart TD
  A["Pull request"] --> B["Unit tests: registry, helpers, escaping"]
  B --> C["Install pinned template engine + dependencies"]
  C --> D["Integration render: trusted templates + synthetic data"]
  D --> E["HTTP/browser/error output tests"]
  E --> F["Security invariants: no extra helpers, no leaks"]
  F --> G["Review logs/artifacts + resource budgets"]
  G --> H["Cleanup isolated fixtures"]
~~~

Recommendations:

1. Run fast unit tests on every pull request.
2. Run integration renders with **production's exact engine/version/config**.
3. Run a dedicated browser E2E subset for HTML/browser-specific behavior.
4. For DB helpers/stored data, provision test databases from migrations, never production.
5. For author-provided templates, isolate inside a restricted renderer process with strict limits.
6. Pin dependency versions and test regressions on Jinja2/Handlebars/Nunjucks, parser, or sanitizer upgrades.
7. Use synthetic test values and redact logs/artifacts.
8. Add tests whenever introducing raw output helpers, custom filters, partial loaders, or new data paths.
9. Fail fast on security invariant changes; never blindly update tests to accept dangerous outputs.
10. Test staging configs matching production autoescaping/debug/caching and system privileges.

No pass rate or single suite guarantees all template sources are safe; CI provides **repeatable evidence**, paired with threat modeling and code review.

## 43. Case scenarios

**A — Jinja2 renders HTML safely, then a developer swaps `name` to `env.from_string(name)`.**

*Analysis:* Input becomes template source; literal-marker unit tests must catch it. Fix flow to use a trusted template and pass `name` as data.

**B — Handlebars switches `{{description}}` to `{{{description}}}` to keep HTML tags.**

*Analysis:* XSS risk if data is untrusted. Use a rich HTML sanitizer when markup is genuinely required; test DOM and allowlists.

**C — Email templates let clients send arbitrary `templateName`.**

*Analysis:* Use a server registry + authorization on template IDs; test unknown IDs never reach the loader.

**D — A template helper looks up an invoice by ID without checking the owner.**

*Analysis:* Not necessarily SSTI; this is BOLA/IDOR. Test cross-tenant/owner access against a real DB.

**E — Product lets users write templates using only the default sandbox.**

*Analysis:* Threat model must protect files/network/secrets, resource limits, helper capabilities, and publish workflows; a sandbox alone is not sufficient guarantee.

**F — A comment containing `{{...}}` is saved to the DB and later fed to an email job.**

*Analysis:* Test the second-order pipeline: comments must remain data, never recompiled as source.

**G — Previews render via Nunjucks while production uses another engine.**

*Analysis:* Never assume identical security behavior. Test both or unify renderers/configs, especially escaping and includes.

**H — An API error leaks a private template path.**

*Analysis:* Public error mapper must return safe codes/requestIds; internal diagnostics require ACLs/redaction.

**I — An email link is HTML-escaped yet points to an attacker-controlled host.**

*Analysis:* Attribute escaping does not replace URL scheme/origin policies. Test URL destinations independently.

**J — Renderer emits accurate output while a helper calls an API hundreds of times.**

*Analysis:* Test resource budgets, helper call counts, cache behavior, and isolation. Checking output strings alone is insufficient.

## 44. Design and testing checklist

- [ ] Documented template engine/version/config and all compile/render entrypoints.
- [ ] Trusted template sources separated from form/API/DB/queue/AI data.
- [ ] Zero paths compiling/rendering user text as source outside designed use cases.
- [ ] Template IDs and include/partial names chosen via registries/allowlists.
- [ ] Template ownership/permissions checked across tenants and roles.
- [ ] Context contains minimal fields, never exposing app/db/secrets/system objects.
- [ ] Helpers/filters reviewed for capabilities, side effects, and resource permissions.
- [ ] HTML text and quoted attributes use proper autoescaping/serialization.
- [ ] Raw/unescaped output or `SafeString` receives only strong-provenance content.
- [ ] URL-bearing attrs check schemes/origins, not only HTML escaping.
- [ ] User text never embedded directly inside inline JS/CSS/event handlers.
- [ ] Rich Markdown/HTML uses an appropriate tags/attributes/URLs sanitizer.
- [ ] Stored data rendered later is never re-parsed as template source.
- [ ] Email subjects/headers use MIME/header APIs, rejecting raw CRLF as structure.
- [ ] PDF renderers have file/network/resource access restricted per policy.
- [ ] If user templates are supported, dedicated isolation, resource budgets, and publish permissions exist.
- [ ] Source size, data size, output bytes, render duration, and concurrency are capped.
- [ ] Template errors leak no source, file paths, render contexts, stacks, or secrets.
- [ ] Renderer logs/traces capture only allowlisted metadata, never full contexts.
- [ ] Template caches are scoped by tenant/version/trust level where needed.
- [ ] Unit tests cover literal markers, escaping, and malformed/unknown inputs.
- [ ] Integration tests use the real engine, not solely fake renderers.
- [ ] Tests verify template-like data never invokes helpers.
- [ ] Tests verify authz/DB scoping when helpers query resources.
- [ ] Browser/DOM tests cover HTML/URL/attribute behaviors where relevant.
- [ ] Tests include Unicode, punctuation, markup-looking text, and delimiter sequences.
- [ ] Negative tests cover unknown template IDs, unauthorized templates, and resource budgets.
- [ ] HTTP/GraphQL/gateway error responses are tested for safety.
- [ ] Regression suite runs after engine/extension/sanitizer/framework upgrades.
- [ ] CI uses synthetic data, isolated environments, cleanup, and resource limits.
- [ ] Absence of errors is never used as sole proof of "no SSTI."

## 45. Key takeaways

- **Template tests guard the source/data boundary.** Template-syntax-like delimiters in data must stay data, never re-evaluated as expressions or helper calls.
- **SSTI differs from XSS.** Server template compilation and browser HTML/DOM parsing are separate parsers; autoescaping does not make compiling user-supplied template source safe.
- **Test both dataflows and output sinks.** HTML text, URLs, JavaScript, CSS, emails, PDFs, and Markdown each carry distinct rules.
- **Helpers and loaders are privilege surfaces.** Even trusted template sources can trigger unauthorized queries/OS/network calls if contexts and capabilities are overly broad.
- **DB-stored data can still cause second-order injection** when a worker/preview/notification recompiles it as source.
- **Sandboxes are defense in depth**, not permission to run arbitrary templates with application credentials/DB/filesystem/network access; isolation and budgets remain mandatory.
- **Assertions must measure output, DOM, side effects, permissions, and errors**, not merely "no crash" or HTML snapshots.
- **Test against the real engine at production-matching versions/configs**, combining fast unit tests, integration/E2E, negative tests, and repeatable CI checks.
- Durable designs pair **trusted template sources + validated data + contextual rendering + limited capabilities + authorization + resource isolation + regression tests**.
