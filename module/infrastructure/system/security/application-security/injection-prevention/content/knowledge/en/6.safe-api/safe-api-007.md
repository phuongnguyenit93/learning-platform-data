# Template Variable Binding: Passing Data Safely into Fixed Templates

## 1. What Problem Does Template Variable Binding Solve?

**Template variable binding** is the practice of passing dynamic values into **variables of an application-controlled template**, rather than concatenating untrusted data into **template source code** and asking the template engine to parse and execute the whole string. It is a foundational principle under **Safe API** to prevent **server-side template injection (SSTI)**.

For example, an application needs to render a greeting with the user's name:

```text
Application-managed template:  <p>Hello {{ name }}</p>
User data:                     name = "An"
HTML result:                   <p>Hello An</p>
```

Here, `{{ name }}` is **syntax already present in the template**, whereas `"An"` is passed as a **value**. The template author decides where it renders; the user only supplies the name content.

Conversely, if the application builds template source via concatenation:

```python
from flask import render_template_string

# Unsafe: data is concatenated into template source.
html_source = "<p>Hello " + name + "</p>"
return render_template_string(html_source)
```

the value of `name` can contain engine syntax and be parsed as **template syntax**. In Jinja, a test string like `{{ 7 * 7 }}` entering template source can evaluate to `49` instead of rendering verbatim. This example shows data shifting roles into an expression; depending on engine and configuration, unintended execution capabilities can be far more severe.

This lesson belongs to the **Safe API** chapter of module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. The module studies cases where untrusted data is interpreted as queries or commands across SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and context-aware defense. This lesson focuses on **separating template source from template variables**, while explaining the limits of this technique when output flows to HTML, JavaScript, URLs, or another interpreter.

### Learning Objectives

After this lesson, readers can:

1. Distinguish **template source**, **template context**, **variable binding**, **rendered output**, and **output encoding**.
2. Recognize how untrusted sources enter template compile/render APIs to cause SSTI.
3. Use fixed templates and pass variables via framework APIs instead of compiling input as template source.
4. Understand why binding prevents SSTI yet does not automatically block all XSS, URL injection, or reparsing risks.
5. Design allowlists for template selection, data-type constraints, authorization, and tests against actual engine behavior.

## 2. Distinguishing Five Components in a Render Pass

| Component | Meaning | Who Should Control It? |
| --- | --- | --- |
| **Template source** | File/code containing tags, expressions, conditionals, loops of the engine | Application or authorized template author |
| **Template engine** | Component parsing syntax and executing template rules | Framework and deployment configuration |
| **Template context / variables** | Name–value pairs populating defined slots | Application controls names/types; values may come from untrusted sources |
| **Rendered output** | Resulting HTML, text, or other format after rendering | Combination of template + data; may be processed further by another parser |
| **Output context** | Position where content is placed: HTML text, attribute, JavaScript, URL, CSS... | Determines escaping, validation, or serialization rules |

Jinja example:

```html
<!-- templates/greeting.html: template source -->
<h1>Hello {{ display_name }}</h1>
```

```python
from flask import render_template

# Application-owned template; variable comes from user input.
return render_template("greeting.html", display_name=untrusted_name)
```

The engine parses `{{ display_name }}` from `greeting.html`, looks up the variable in context, and produces output. **The contents of `untrusted_name` are not fed back into the parser as a new template source** merely because it contains `{`, `}`, or Jinja-like expressions.

This differs from **escaping**: binding governs **where data enters and which structure slot it occupies**; escaping governs **how characters are represented in the target output language**. Both are usually needed together.

## 3. Where Does Data Turn Into Syntax?

SSTI happens when low-trust content reaches a place where the **template engine treats it as expression/control source code**. That data may come from query parameters, forms, JSON, email contents, an existing database record, or a third-party service output.

```mermaid
flowchart TD
    A["Untrusted data"] --> B{"How does the application handle data?"}
    B -->|"Concatenated into template source"| C["Source string contains client-controlled data"]
    C --> D["Engine parses entire string as template"]
    D --> E["SSTI: data can become expressions/directives"]
    B -->|"Passed as context variable"| F["Template source remains fixed"]
    F --> G["Engine renders value into defined slot"]
    G --> H["Output encoding per target context"]
```

These two code patterns carry very different security postures:

```python
# DANGEROUS: user contributes to rewriting template source.
source = "<p>" + user_text + "</p>"
return render_template_string(source)

# SAFER: template source is fixed, user only provides a value.
return render_template_string(
    "<p>{{ user_text }}</p>",
    user_text=user_text,
)
```

`render_template_string` **is not automatically dangerous in every case**. Risk arises when its argument contains **user-controlled template source**, including strings built by concatenation/interpolation. The second pattern keeps template source constant, though you must still verify autoescaping settings, output destination, and downstream steps. In production applications, repository-managed template files are usually easier to review and control than template strings scattered across code.

### 3.1. Illustrative Test Using a Benign Expression

Suppose a user enters:

```text
{{ 7 * 7 }}
```

With source concatenation, Jinja sees this expression inside the template and can produce `49`. With variable binding, text output renders `{{ 7 * 7 }}` literally as entered; **Jinja does not run a second parse pass over variable contents**.

This test demonstrates the **source/data** boundary, not that all risks are eliminated. If rendered output is later fed as **template source into a second render pass**, the boundary breaks at that later step.

### 3.2. Second-Order Template Injection

A bio string might be submitted via a form, stored safely in a database, and later concatenated into template source:

```python
# Step 1: user_bio is stored as data (e.g., using SQL binding).
# Step 2: vulnerability occurs when reusing the string as template source.
source = "<section class='bio'>" + user_bio_from_db + "</section>"
return render_template_string(source)
```

Passing through a database **does not make data trusted template code**. The right pattern passes `user_bio_from_db` into a fixed template such as `<section>{{ bio }}</section>`, while ensuring context-appropriate output encoding.

## 4. Flask/Jinja Example: Proper Variable Binding

Suppose an API reads `name` from query parameters and renders a greeting. A straightforward implementation with an explicit input contract:

```python
from flask import Flask, abort, render_template, request

app = Flask(__name__)


@app.get("/greeting")
def greeting():
    values = request.args.getlist("name")
    if len(values) != 1:
        abort(400, description="name must appear exactly once")

    display_name = values[0]
    if not (1 <= len(display_name) <= 80):
        abort(400, description="name length is invalid")

    return render_template(
        "greeting.html",
        display_name=display_name,
    )
```

File `templates/greeting.html`:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Greeting</title></head>
<body>
  <h1>Hello {{ display_name }}</h1>
</body>
</html>
```

Here:

- `request.args` receives client data, so it must be treated as **untrusted**.
- `getlist` and the count check prevent parameter-pollution mismatches where one layer interprets duplicate parameters differently from another.
- Length validation enforces business and resource constraints; it **is not the primary SSTI defense**.
- `render_template("greeting.html", display_name=...)` selects an application-owned template and passes content via a **context variable**.
- Under default Flask/Jinja settings for `.html` files, HTML autoescaping is enabled; special characters in values are encoded appropriately for HTML text output.

**Expected verification:** if `display_name` is `<b>An</b>`, the page must display that literal string in place of the name without inserting a `<b>` tag from input. If `display_name` is `{{ 7 * 7 }}`, the page must display that expression string rather than evaluating to `49`.

HTML on the wire may contain entities like `&lt;b&gt;An&lt;/b&gt;`; the browser displays the corresponding text. Exact original HTML bytes need not be preserved after escaping as long as **display semantics remain text** without generating unintended elements or actions.

## 5. Autoescaping and Variable Binding Are Two Distinct Layers

### 5.1. Binding Protects the Template Source Boundary

Once a template is compiled from application-controlled source, variables serve as data inputs to rendering. This stops users from adding Jinja expressions to the **template syntax tree** simply by sending expression-like strings.

However, variable output may enter the **browser's HTML parser**. If the engine does not escape HTML, or the developer disables escaping, data can still become HTML/JavaScript syntax and cause **XSS**.

### 5.2. Autoescaping Protects Appropriate HTML Contexts

Consider the template:

```html
<!-- Right approach for text data with HTML autoescaping enabled. -->
<p>{{ comment }}</p>

<!-- Dangerous if comment is fully user-controlled. -->
<p>{{ comment | safe }}</p>
```

In Jinja, the `safe` filter marks content as trusted markup and can **bypass HTML escaping**. When `comment` comes from an untrusted source, `|safe` can turn content into active HTML tags or attributes. That can cause **XSS** even when SSTI is prevented by variable binding.

Use "safe HTML" markers only when data has passed through an **HTML sanitizer matching application policy**, and only with a clear understanding of trust provenance. For names, titles, and plain comments, keeping default autoescaping intact is best.

### 5.3. Never Assume Every Engine Escapes HTML by Default

Default behavior varies across **template engines, frameworks, file extensions, and configurations**. Some engines require manually enabling HTML escaping or use different interpolation syntax for escaping. For example in Handlebars, `{{name}}` generally HTML-escapes by default, whereas `{{{name}}}` inserts unescaped content.

When reviewing a new technology, verify:

1. Does the engine separate template source from data context?
2. Which APIs accept **template files/names**, and which accept **arbitrary template source**?
3. Is autoescaping enabled for the output format being rendered?
4. Are there filters, triple-mustaches, markup objects, helpers, or features that **disable escaping**?
5. Is output placed into HTML text, attributes, URLs, CSS, JavaScript, or re-parsed by another engine?

Never conclude "having `{{ variable }}` guarantees safety" without answering these questions.

## 6. Escaping Must Match the Output Context

HTML autoescaping works well for **HTML text** and properly **quoted attribute values**. It **is not a universal mechanism** for placing untrusted strings anywhere inside HTML, CSS, or JavaScript.

| Output Target | Preferred Handling | Common Mistake |
| --- | --- | --- |
| **HTML text** | `{{ display_name }}` with HTML autoescape, or DOM `textContent` | Applying `safe` filter to user strings |
| **Regular HTML attributes** | Fixed attribute name, quoted value, HTML attribute escaping | Letting clients choose attribute names or inserting unquoted values |
| **`href` / `src`** | Validate allowed schemes/targets, build structured URLs, and HTML-escape on render | Assuming HTML escaping blocks `javascript:` or malicious URLs |
| **Inline JavaScript** | Use safe JSON serialization for HTML script context, or fetch data via JSON endpoints | Interpolating strings into JavaScript literals with HTML escaping |
| **CSS / `style`** | Select classes/tokens/styles from allowlists or use safe CSS APIs | Concatenating arbitrary user-supplied CSS |
| **Allowed rich HTML** | HTML sanitizer with tag/attribute/protocol allowlists plus render-time safeguards | Treating custom regex/replace as a sufficient sanitizer |
| **Tag names, attribute names, template expressions** | Allow only application-defined choices | Letting data directly write HTML/template structure |

### 6.1. Attribute Values and Attribute Names Are Different Problems

HTML template example:

```html
<!-- Attribute name decided by application; value escaped. -->
<input type="text" value="{{ display_name }}">

<!-- Never let input choose attribute names or event handler code. -->
<button {{ user_attribute }}="{{ user_value }}">Submit</button>
<button onclick="{{ user_action }}">Submit</button>
```

Even when `user_value` is escaped, letting clients choose attribute names or event handler bodies can cause data to be interpreted as JavaScript. The solution is **designing UIs around finite business choices** mapped to fixed attributes, classes, and behaviors.

### 6.2. URL Values Require Semantic Validation Beyond HTML Encoding

```html
<!-- HTML escaping alone does not validate URL schemes. -->
<a href="{{ destination_url }}">Open document</a>
```

If `destination_url` is client-controlled, the application must enforce which **schemes, hosts, paths, and link types** are valid. For instance, an internal page permitting navigation only to `/help` or `/profile` can use a mapping:

```python
DESTINATIONS = {
    "help": "/help",
    "profile": "/profile",
}

destination_key = request.args.get("destination", "help")
destination_url = DESTINATIONS.get(destination_key)
if destination_url is None:
    abort(400, description="Unsupported destination")

return render_template("menu.html", destination_url=destination_url)
```

Here, the final URL comes from **application-managed constants**. For external links, additionally validate schemes like HTTPS, hostnames, and business constraints; HTML escaping is only the presentation layer when placing the URL into an attribute.

### 6.3. Data for JavaScript: Use an Appropriate Serializer

Dangerous pattern:

```html
<!-- Do not use plain HTML interpolation to build JavaScript strings. -->
<script>
  const displayName = "{{ display_name }}";
</script>
```

This places HTML-escaped data inside a **JavaScript string literal**, which follows different escaping rules. In Flask/Jinja, if the application specifically needs data inside `<script>`, use `tojson`:

```html
<script>
  const profile = {{ profile_data | tojson }};
  // profile_data is a data object, serialized as a JSON literal.
</script>
```

Jinja's `tojson` is designed to emit safe JSON for supported HTML script contexts. Do not apply its output directly into **double-quoted HTML attributes**: those positions follow separate rules. Prefer **external JavaScript files** fetching JSON APIs or framework-supported data-passing mechanisms, which avoid mixing data into script code and simplify enforcing Content Security Policy (CSP).

## 7. Avoiding Dynamic Template Source and Dynamic Template Selection

### 7.1. Never Take Template Source from Requests

Pattern to eliminate:

```python
# DANGEROUS: template source supplied by client.
source = request.args.get("template", "")
return render_template_string(source)
```

Instead of letting users submit Jinja syntax, expose meaningful operations: "choose welcome email template", "choose summary report layout", or "choose locale".

### 7.2. Template Names Also Need Control

Even without letting users supply **source**, selecting template files directly from input can expose unintended behavior:

```python
# Do not let arbitrary client values act as template names/paths.
return render_template(request.args["view"], data=report_data)
```

Depending on engine, loader configuration, and file permissions, arbitrary template names can access unintended templates, leak data, or invoke templates executing different logic. Use an **application-managed template allowlist**:

```python
REPORT_TEMPLATES = {
    "summary": "reports/summary.html",
    "detail": "reports/detail.html",
}

view_key = request.args.get("view", "summary")
template_name = REPORT_TEMPLATES.get(view_key)
if template_name is None:
    abort(400, description="Unsupported view")

return render_template(template_name, report=report_data)
```

The user picks only **a business key**, while the server determines the actual template. Template selection does not replace **authorization**: if `detail` displays higher-privilege data, the application must verify data permissions before rendering.

### 7.3. `include`, `extends`, Macros, and Filters

Engines like Jinja offer `include`, `extends`, macros, and filters for template reuse. These mechanisms work well when **template paths and logic live in application-controlled source**. Never let input determine expressions/statements inside those constructs or arbitrarily pick privileged helpers.

For example, `{% include template_name %}` is valid syntax, yet if `template_name` comes from arbitrary input, template resource selection becomes a validation surface. Use allowlists or separate templates into fixed authorization-scoped branches.

## 8. Never Feed Rendered Output Back as Template Source

**Reparsing** can undo variable binding. The example below looks like proper variable usage at first glance, yet treats the **rendered result** as new template source:

```python
from flask import render_template_string

first_pass = render_template_string(
    "<p>{{ user_text }}</p>",
    user_text=user_text,
)

# BUG: re-rendering text that already contains user content.
return render_template_string(first_pass)
```

If `user_text` contains template syntax, the first pass may render it as data, while the second pass can parse that expression. Never use "two-pass rendering to fill remaining variables" once untrusted data has entered intermediate output.

A similar bug arises when HTML-escaped variables flow to another engine without context-appropriate protection. For example:

- Inserting rendered strings into browser `innerHTML` instead of `textContent` when plain text is intended.
- Using an HTML template to generate an SQL statement and sending it raw to a database.
- Rendering a template to produce shell commands, LDAP filters, or XPath expressions so content turns into syntax for **the next interpreter**.
- Using document text containing low-trust instructions as system instructions for an LLM task.

**The right boundary depends on the target interpreter.** Template variable binding guarantees data is not parsed as **source for that same template engine** during that render pass. It does not absolve downstream sinks from their own defenses.

## 9. Comparing Template Variable Binding with Prepared Statements

This technique parallels a principle of **parameterized SQL**: separating **application-defined structure** from **user-supplied values**. Still, security mechanisms differ across technologies and should not be conflated completely.

| Target | Application-Decided Structure | How Values Are Passed | Key Limitations |
| --- | --- | --- | --- |
| **Jinja/Flask template** | Fixed template file or source | Context arguments like `name=...` | Needs proper output-context escaping; never re-render output |
| **SQL** | Fixed SQL, proper placeholders | Driver binding, prepared statements | Placeholders apply to **values**, not identifiers/keywords |
| **NoSQL** | Server-built filter/pipeline from allowed schema | Typed data fields; never turn arbitrary objects into operators | Must verify types, operators, structure, and depth |
| **OS commands** | Server-selected executable and operations | Argument array, shell-free | Prevent option injection and restrict privileges/resources |
| **LDAP/XPath** | Predefined expressions/filters | Escaping or binding per target grammar | Never substitute HTML escaping for filter/query escaping |
| **LLM/agent** | Application-decided task and tool permissions | External content kept in data regions, bounded privileges | No hard syntax guarantee equivalent to prepared statements |

**Counterexample:** generating SQL via templates can still cause SQL injection:

```python
# Unsafe: the template merely builds SQL text, which the DB still parses.
sql_text = render_template_string(
    "SELECT id FROM users WHERE email = '{{ email }}'",
    email=user_email,
)
rows = conn.execute(sql_text).fetchall()
```

Even if `email` was HTML-escaped, **HTML escaping is not SQL escaping**, and this design fails to separate data from SQL syntax. The right approach:

```python
rows = conn.execute(
    "SELECT id FROM users WHERE email = ?",
    (user_email,),
).fetchall()
```

If an HTML report must be generated from query results, execute SQL with binding first, then pass **results** to the HTML template as context data. Each sink is protected by its own mechanism.

## 10. Data Passed to Templates Can Be Objects, Yet Still Untrusted

Context does not have to consist solely of strings:

```python
return render_template(
    "profile.html",
    profile={
        "display_name": untrusted_display_name,
        "city": untrusted_city,
    },
)
```

```html
<h2>{{ profile.display_name }}</h2>
<p>{{ profile.city }}</p>
```

Passing an object helps organize data. However:

- Never pass a raw object from a request expecting the engine to enforce schemas, permissions, and sensitive-field filtering.
- Never place secrets, tokens, internal sessions, or high-privilege objects into context if the template does not need them.
- Never let users control **variable names**, **helpers**, **filters**, **template paths**, or privileged **callables**.
- If an engine permits attribute access or method calls on objects, **who writes the template** and **what objects expose** become security decisions. Untrusted templates require far stricter isolation.

Binding values into **application-owned** templates suits data display use cases. If a product lets external users **author templates**, the problem shifts: authors can intentionally write template syntax. You must then design a feature-restricted authoring system without exposing sensitive objects/privileges, with process sandboxing/isolation and time/memory budgets. An engine sandbox, if available, should not be treated as the sole security boundary.

## 11. Workflow for Building a Safe Render API

### Step 1: Identify Data Source and Purpose

Sources may be query parameters, forms, JSON bodies, webhooks, database records, retrieved documents, or tool responses. Even stored data or data arriving from another service must be evaluated by its **actual trust level**.

For example, an API only needs `display_name` for a greeting. That is a text value, not a Jinja expression or permission to choose template files.

### Step 2: Validate the Input Contract

Enforce type, length, count, format, and business semantics. For `display_name`, quotes, curly braces, and valid Unicode characters may be legitimate. Never ban all template-like symbols as a band-aid for SSTI; fix **how data enters the engine**.

### Step 3: Select a Fixed or Allowlisted Template

The application uses `greeting.html`, `profile.html`, or a template mapped from an enum like `view=summary`. Users must never supply raw template source to compile APIs.

### Step 4: Build Minimal Context Data

Pass only variables the template needs, stripping unnecessary secrets from context. If the template renders tenant/user data, authenticate and authorize access before fetching and rendering.

### Step 5: Enable Context-Appropriate Escaping

In HTML text, enable HTML autoescaping. For URLs, validate schemes and destinations. For JavaScript, use serializers like `tojson` in supported contexts. For rich HTML, insert only markup cleared by a proper sanitizer; minimize `safe` markers.

### Step 6: Never Re-Render or Re-Evaluate Output

After rendering, send output to its intended target. If another parser consumes it, apply the corresponding defense at that sink. Avoid re-rendering HTML/templates already containing user data.

### Step 7: Set Resource Limits and Observe Errors

Cap string sizes, list element counts, nesting depth, and processing time per business rules. Never expose engine stack traces, source code, or sensitive variables in responses. Log template type, request ID, and error category appropriately while avoiding raw personal data or secrets.

## 12. Common Mistakes and Fixes

| Anti-Pattern | Why It Is Risky | Fix |
| --- | --- | --- |
| `render_template_string(prefix + user_text)` | Input becomes part of template source | Keep source fixed; pass `user_text` as a variable |
| `env.from_string(user_template)` | Client can supply syntax to the engine | Allow selecting from an allowlist; build dedicated isolation if user-authored templates are required |
| `render_template(request.args["view"])` | Template name/path influenced directly by client | Map an enum to fixed filenames |
| Untrusted `comment` marked `safe` | Bypasses HTML escaping, enabling XSS | Use autoescape; sanitize HTML if truly needed |
| `<a href="{{ url }}">` with arbitrary URL | HTML escaping does not block disallowed schemes/targets | Validate scheme/host/path or use mapping |
| `<script>const x = "{{ value }}";</script>` | Mixes HTML escaping with JavaScript grammar | Safe JSON serializer for script or JSON endpoint |
| Two-pass rendering on output with user input | Second pass can parse input as template source | Render once using a defined structure |
| Template generates SQL then `execute` | Template binding is not SQL parameterization | Prepared statements and driver binding |
| Disabling escaping app-wide to render markup | Every render slot becomes an XSS surface | Restore escaping; sanitize rich text |

### A Distinction Worth Keeping Clear

`render_template("hello.html", name=name)` where `name` contains `{{ 7 * 7 }}` is **safer against SSTI** as long as the template source is unchanged. Yet if the template uses `{{ name | safe }}`, users can still control generated HTML. These are **two risk layers across two different parsers**:

1. **Server-side template parser:** does data become Jinja syntax?
2. **Client-side HTML/JavaScript parser:** does rendered data become markup or executable code?

Defenses must answer both questions.

## 13. Testing Template Variable Binding

Tests should measure **behavior at the render API and actual output**, not merely assert that a function was called.

### 13.1. Test Case Matrix

| Input and Scenario | Expectation |
| --- | --- |
| `name=An` | HTML displays the greeting properly |
| `name={{ 7 * 7 }}` | Renders expression as text; does not evaluate to `49` |
| `name=<b>An</b>` | Displays literal tag characters; creates no HTML element from input |
| `name=O'Connor` | Name with quote renders accurately without template errors |
| `name` missing or duplicated | API handles per contract, e.g., returns 400 |
| `name` exceeds limit | Request rejected without excessive resource impact |
| `view=unknown` | Cannot access templates outside allowlist |
| `destination_url` with unsupported scheme | Not rendered into a link with unintended behavior |
| Rich text with disallowed tags/attributes | Sanitizer strips or neutralizes dangerous parts |
| Rendered output passed to template a second time | Architectural test catches and eliminates reparsing flow |
| Template source uses `safe` on untrusted field | Code review/test flags escaping bypass |
| Output inserted into JavaScript | Uses proper serializer rather than string-concatenated JS literal |

### 13.2. Example Tests with Flask Test Client

Suppose `/greeting` and `greeting.html` from Section 4 are configured in the same Flask app:

```python
from urllib.parse import urlencode


def test_template_expression_is_data(client):
    query = urlencode({"name": "{{ 7 * 7 }}"})
    response = client.get("/greeting?" + query)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "{{ 7 * 7 }}" in html


def test_html_is_escaped(client):
    query = urlencode({"name": "<b>An</b>"})
    response = client.get("/greeting?" + query)
    assert response.status_code == 200
    html = response.get_data(as_text=True)
    assert "&lt;b&gt;An&lt;/b&gt;" in html
    assert "<b>An</b>" not in html


def test_duplicate_name_is_rejected(client):
    response = client.get("/greeting?name=An&name=Binh")
    assert response.status_code == 400


def test_name_length_limit(client):
    response = client.get("/greeting?" + urlencode({"name": "A" * 81}))
    assert response.status_code == 400
```

Here, `client` is a fixture created from `app.test_client()`. Exact entity characters can depend on engine/version, so real-world tests may also inspect parsed DOM and rendering rules rather than solely matching HTML substrings. Tests for `400` responses and resource limits must follow the published API contract.

### 13.3. Testing Downstream Processing Layers

If template content contains `href`, `script`, rich HTML, or data passed to another API, additionally verify:

1. URL scheme/host/route checks against policy before rendering.
2. Content in HTML text or attributes creates no unintended nodes or event attributes.
3. For JSON in scripts, serializers do not let data prematurely close `<script>` or alter JavaScript structure.
4. For rich text, run a test suite against sanitizer policy rather than a single markup sample.
5. If output feeds SQL/commands/LDAP/XPath, verify sinks use corresponding binding or structured APIs.
6. Test that clients cannot select arbitrary template files, helpers, or out-of-scope sensitive variables.

You do not need destructive payloads or production data to prove data/source separation. Benign arithmetic expressions and text markup suffice to verify most principles in this lesson.

## 14. Applied Exercise: Report Page with Optional Layout Templates

A report page exposes the API:

```text
GET /reports/preview?view=summary&title=Revenue&destination=help
```

The application must render a title, authorized metrics, and a navigation link. Users may pick between `summary` and `detail` views, but must never supply template source or arbitrary filenames.

**An appropriate design:**

```python
from flask import abort, render_template, request

VIEWS = {
    "summary": "reports/summary.html",
    "detail": "reports/detail.html",
}

DESTINATIONS = {
    "help": "/help",
    "profile": "/profile",
}


def render_report_preview(current_user, report_service):
    view_key = request.args.get("view", "summary")
    destination_key = request.args.get("destination", "help")
    title = request.args.get("title", "Report")

    if view_key not in VIEWS or destination_key not in DESTINATIONS:
        abort(400, description="Unsupported option")
    if not (1 <= len(title) <= 100):
        abort(400, description="Invalid title")

    # Lookup service must enforce current_user's permissions.
    report_data = report_service.load_authorized_summary(current_user)

    return render_template(
        VIEWS[view_key],
        title=title,
        report=report_data,
        destination_url=DESTINATIONS[destination_key],
    )
```

In `reports/summary.html`:

```html
<h1>{{ title }}</h1>
<p>Record count: {{ report.item_count }}</p>
<a href="{{ destination_url }}">Go to related page</a>
```

Additional things to implement in a real application:

- Declare routes and dependencies per framework; validate duplicate parameters and formatting per API contract.
- `load_authorized_summary` must fetch only authorized data without automatically exposing sensitive fields simply because the user chose `detail`.
- `report.item_count` comes from a type- and provenance-checked object; the template receives **data**, not arbitrary privileged objects.
- `detail` template must be reviewed for escaping and display authorization on extra fields.
- Never pass rendered HTML through another template parse pass; if client-side JavaScript exists, continue using DOM APIs and safe JSON serialization.

### Self-Assessment Questions

1. If `title` is `{{ 7 * 7 }}`, should the engine evaluate it to `49`? Why or why not?
2. How does `render_template(VIEWS[view_key], ...)` differ in trust boundary from `render_template(request.args["view"], ...)`?
3. If the template uses `{{ title | safe }}`, what risk remains even though SSTI is blocked?
4. If a program uses a template to build an SQL statement sent to a database, what mechanism must replace string concatenation?
5. If users genuinely need to author and save **custom templates**, how must isolation and execution permissions change?

## 15. Key Takeaways

**Template variable binding keeps untrusted data strictly in the role of values**, by fixing template source and passing content via template context. It is an essential measure for preventing **SSTI**. The classic bug to eliminate is concatenating data from requests, databases, or external tools into template source and compiling or rendering it.

**The template boundary and HTML boundary are separate concerns.** Binding does not automatically solve XSS: HTML autoescaping, URL rules, safe JavaScript serializers, sanitizers for rich text, and avoiding escape-bypass filters are still necessary. When outputs flow into SQL, shells, LDAP, XPath, or LLM agents, continue applying data APIs, bindings, or corresponding access controls.

During code review, ask: **"Is data being passed into *a variable of an application-controlled template*, or concatenated into *source code that an interpreter will parse and execute*?"**
