# Auto-escaping does not prevent SSTI: distinguishing output safety from template compilation safety

## 1. Core thesis: HTML escaping does not stop a template engine from executing expressions

**Server-Side Template Injection (SSTI)** occurs when untrusted data is placed into **template source code** so the template engine parses it as expressions, directives, or commands. Template engines may provide arithmetic, property access, function calls, includes, macros, and other capabilities depending on the language/template environment. If user input dictates template structure, data can cross the trust boundary into **server-side executable syntax**.

**Auto-escaping** is a different feature: it automatically encodes **output when displayed** for a context, typically HTML, so characters like `<`, `>`, and `&` are not interpreted by browsers as unintended markup. It primarily aims to reduce **Cross-Site Scripting (XSS)** risk when data enters HTML pages.

Therefore, these two statements are completely consistent:

- *Auto-escaping is enabled*: untrusted HTML string results can be converted into safer entities when output to HTML.
- *SSTI still exists*: prior to the HTML output step, the template engine may already have parsed and executed expressions inserted into **template source**.

Minimal example in Jinja2, assuming a template is compiled from a user-constructed string:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

# UNSAFE if template_source comes from an untrusted user.
template_source = "Hello " + "{{ 7 * 7 }}"
result = env.from_string(template_source).render()
print(result)  # Hello 49
```

**Auto-escaping does not turn the `{{ 7 * 7 }}` expression into plain text**. The engine parses and computes it, and only then applies escaping to the corresponding output value. The `49` example is simply harmless arithmetic illustrating the boundary: **the user was able to make the server evaluate an expression**, even though the browser received no JavaScript.

### Learning objectives

After this lesson, learners can:

1. Explain the difference between **SSTI** and **XSS**, along with where auto-escaping actually operates.
2. Trace data paths flowing from requests/DB/queues to `from_string`, `render_template_string`, or dynamic template sources.
3. Convert unsafe rendering into **fixed template + data passed via context**.
4. Distinguish HTML escaping, contextual output encoding, sandboxes, helper controls, and runtime privileges.
5. Test that template symbols in input are displayed solely as data, not executed by the engine.
6. Evaluate requirements for **user-authored templates** as an untrusted-code execution feature rather than merely enabling autoescape.

## 2. Two distinct trust boundaries in the same web page

Suppose an endpoint generates a greeting:

```text
GET /hello?name=Alice
```

At least two boundaries must be separated:

1. **Template compilation/evaluation**: where does the engine get **template source**? Does source contain user data concatenated before parsing? Which expressions, filters, or helpers can the engine use?
2. **HTML rendering/browser interpretation**: is the resulting string encoded for its context when sent into HTML text, attributes, URLs, JavaScript, or CSS?

```mermaid
flowchart TD
    A["Untrusted user input"] --> B{"Where is input placed?"}
    B -->|"Concatenated into template source"| C["Template parser sees input as syntax"]
    C --> D["Engine evaluates expressions / directives"]
    D --> E["Autoescape output result"]
    B -->|"Passed as context value"| F["Fixed template source"]
    F --> G["Engine looks up variable, input remains data"]
    G --> E
    E --> H["HTML response"]
    H --> I["Browser parses HTML and related contexts"]
```

**Key point:** If the engine has already performed an action at step `D`, encoding the output string at `E` cannot undo that action. For instance, an expression capable of accessing data or triggering side effects may already have executed **on the server** before the page was rendered. Actual impact depends on the engine, exposed objects/helpers, sandbox configuration, and process privileges.

This is the universal lesson of *Injection Prevention*: untrusted data must be kept **outside the interpreter's syntax**, not merely processed as output after the interpreter has run.

## 3. Distinguishing SSTI, XSS, and HTML escaping with an example

In Jinja2, `{{ expression }}` syntax represents an expression evaluated for display; `{% ... %}` delimiters normally denote statements/control structures. A data snippet containing these symbols **does not by itself cause SSTI** when passed as a context value.

| Situation | How does the engine process the data? | Primary risk |
| --- | --- | --- |
| Fixed source: `<p>{{ name }}</p>`, `name` is data | Engine only evaluates variable `name`; inner strings are not parsed further as template | Requires proper auto-escaping/output encoding to prevent XSS |
| Concatenating `name` into source before `from_string` | Engine treats entire new string as template source, may parse syntax inside `name` | **SSTI** |
| Fixed source yet using `{{ name\|safe }}` with HTML input | Engine does not parse input as template expression, yet skips HTML escaping | **XSS** can arise |
| User-supplied source with autoescape enabled | Engine can still parse expressions/statements; output is subsequently HTML-escaped | **SSTI can still exist** |
| Context holds text `{{ 7 * 7 }}` | Without second-pass rendering, it is a data string | Does not auto-become SSTI; still needs encoding in HTML |

Safer example (regarding **not letting input become template source**):

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>Hello {{ name }}</p>")

untrusted_name = "{{ 7 * 7 }}"
html = template.render(name=untrusted_name)

assert html == "<p>Hello {{ 7 * 7 }}</p>"
```

The template is built from a **fixed developer-controlled source**. The `name` value is not parsed an extra time as an expression. Enabling autoescape remains useful for HTML: if `name` holds special HTML characters, the engine encodes the string upon rendering per configuration. Yet keeping `name` as a value is what stops input from becoming **template syntax**.

Compare with the exact same value **concatenated into source**:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
untrusted_name = "{{ 7 * 7 }}"

# UNSAFE: new template source depends on untrusted_name.
template = env.from_string("<p>Hello " + untrusted_name + "</p>")
assert template.render() == "<p>Hello 49</p>"
```

Both examples enable `autoescape=True`. Only the second turns data into template syntax, so whether the engine evaluates the expression is independent of whether autoescape is enabled.

## 4. Common SSTI entry points in applications

Points to inspect go beyond main HTML views. SSTI can appear anywhere an application builds template-driven content:

| Entry point | Anti-pattern | Alternative design |
| --- | --- | --- |
| Flask/Jinja2 | `render_template_string("Hello " + input)` | `render_template("hello.html", name=input)` or fixed source with context |
| Direct Jinja2 | `Environment().from_string(userText)` | Compile code-managed template, pass `userText` as context |
| Email templates | Concatenating user subject/body into **template source** then rendering | Reviewed templates; subject/body are data |
| PDF/HTML reports | Using user-created descriptions as new template fragments | Fixed layout templates; description is a data field |
| CMS/themes | Letting editors modify raw high-privilege templates | Separate trust boundary, editor limits, and sandbox/isolation when needed |
| I18n and message formatting | Treating unapproved translation strings as template expressions | Managed trusted translation catalogs, explicit value placeholders |
| Queue workers | Receiving `template` field from message and compiling | Queues hold allowed template IDs/enums, not raw source |
| DB-stored templates | Trusting `template_text` because it resides in DB | Trace write permissions and provenance; never compile raw user input |
| LLM workflows | AI generates "template code" and backend renders it | AI proposes only typed data or format enums; code/templates must be approved |

Data stored with prepared statements **does not automatically gain higher trust**. When a worker reads `template_text` back from the DB and passes it to `from_string`, that can be **second-order SSTI**: injection occurs at later use, not at storage time.

## 5. Jinja2/Flask: dynamic source and context values are two different paths

An error-prone Flask example:

```python
from flask import Flask, request, render_template_string

app = Flask(__name__)

@app.get("/hello-unsafe")
def hello_unsafe():
    name = request.args.get("name", "")
    # UNSAFE: name participates in building template source.
    return render_template_string("<p>Hello " + name + "</p>")
```

Flask typically auto-enables autoescape for templates rendered via `render_template_string`, yet that **does not alter the order**: the source string was already built from `name`, and only then did the engine parse it. Saying "Flask autoescapes so it's safe" confuses HTML escaping with SSTI prevention.

More correct design:

```python
from flask import Flask, request, render_template_string

app = Flask(__name__)

@app.get("/hello-safe")
def hello_safe():
    name = request.args.get("name", "")
    if len(name) > 120:
        return {"error": "INVALID_INPUT"}, 400

    # Fixed template source; name goes into context.
    return render_template_string("<p>Hello {{ name }}</p>", name=name)
```

In real applications, use template files managed through a template loader such as `render_template("hello.html", name=name)`. This makes it easier to organize reviews, inspect contexts, and prevent strings of unknown origin from serving as template source.

**Note:** The `hello_safe` example prevents **SSTI via `name`**. It does not verify user permissions to view other data, nor can it protect every HTML/JavaScript context if a developer later adds `|safe` or places data into an unsuitable context. Defense must align with **how the output is consumed**.

## 6. At which step in the template lifecycle does auto-escaping occur?

Consider a simplified rendering pipeline:

1. The application selects **template source** and configures the engine.
2. The engine **parses/compiles** source syntax into an evaluable structure.
3. The engine **evaluates** permitted expressions, helpers, filters, conditionals, loops, or calls.
4. For values inserted into output slots, **auto-escaping** can HTML-encode them.
5. The final result is sent to a browser, email client, PDF renderer, or other consumer.

Auto-escaping acts primarily at step **4**, not as an authorization filter at steps **2–3**. If a helper runs a query, reads environment variables, or mutates state during evaluation, converting `<` to `&lt;` in output **does not undo that side effect**.

```mermaid
flowchart LR
    A["Template source"] --> B["Parse / compile"]
    B --> C["Evaluate logic / helpers"]
    C --> D["Escape values on render"]
    D --> E["HTML / email / output"]
    U["User data concatenated into source"] -.-> B
    V["User data as context value"] -.-> C
    D -.-> X["Protects primarily at output context"]
```

Execution order may be optimized or implemented differently across engines; this diagram is a conceptual model to **identify the right trust boundary**, not a claim every engine shares an identical internal pipeline.

### Arithmetic is not HTML

The `{{ 7 * 7 }}` example produces no HTML characters needing escaping. If the engine receives it in source, `49` appears regardless of whether HTML escaping is enabled. Therefore **testing payloads based solely on `<script>` tags is insufficient to assess SSTI**: that primarily tests HTML/XSS.

### Template characters in values are not automatically re-parsed

When source contains `{{ message }}` and `message` is `"{{ 7 * 7 }}"`, standard Jinja2 outputs that exact string as data; engines **do not recursively parse** every string value as template source. However, if a developer introduces a **second render pass** by calling `from_string` on the previous pass's output, data can become source again. This is a dangerous design:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

user_value = "{{ 7 * 7 }}"
first = env.from_string("{{ value }}").render(value=user_value)
assert first == "{{ 7 * 7 }}"

# UNSAFE: turning output containing user data into template source.
second = env.from_string(first).render()
assert second == "49"
```

A rendered template should usually be treated as **output content**, not a new template source. If a product requires multi-stage rendering, determine **where each stage receives its source** and never feed untrusted content into a compilation step.

## 7. Enabling autoescape still must be done right to reduce XSS

The direct thesis of this lesson is **auto-escaping does not prevent SSTI**, yet one must not draw the opposite conclusion that autoescape is useless. It is a valuable control at the **output encoding** layer when configured properly and used in the right context.

Example:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ note }}</p>")

html = template.render(note="<strong>Hello</strong>")
assert html == "<p>&lt;strong&gt;Hello&lt;/strong&gt;</p>"
```

The engine encodes the input string for the HTML context so browsers do not treat `<strong>` as developer-written markup. This feature should stay enabled when output is HTML, unless the application has another safe handling mechanism.

### Things autoescape does not guarantee by itself

| Output or operation | Why HTML autoescape is insufficient | Corresponding protection |
| --- | --- | --- |
| Template source containing user data | Engine parses expressions before output | Do not compile template source from input |
| JavaScript strings or embedded script code | Different context from HTML text; different encoding rules | Serialize data via safe JSON/JS context, avoid concatenating script source |
| URLs in `href` or `src` | Escaping HTML chars does not check scheme/host | Validate protocol/host/redirects, URL policy, proper output encoding |
| Unquoted HTML attributes | Browser parsing can alter meaning | Always quote attributes and use matching escaping |
| CSS/style contexts | CSS has its own syntax | Restrict values via allowlists, avoid inserting raw CSS |
| Content entering shell, SQL, LDAP, XPath | Those interpreters do not use HTML escaping | Context-appropriate parameterization/escaping, structured APIs |
| Strings entering LLM prompts/tools | HTML escaping does not establish instruction hierarchy | Restrict tools, enforce backend authorization, separate data from instructions |

### `safe`, Markup, and disabling escaping

In Jinja2, the `safe` filter or markup objects marked safe can **bypass HTML escaping** for data. Example:

```jinja2
{# UNSAFE if note is HTML without trusted sanitization. #}
<p>{{ note | safe }}</p>

{# For ordinary notes: let autoescape handle it. #}
<p>{{ note }}</p>
```

If the application must accept rich-text HTML, use an **HTML sanitizer configured with an allowed tag/attribute/URL policy** before marking the output as trusted HTML. A sanitizer must match HTML display requirements, not act as a way to "clean template syntax" so data can be compiled as template source.

**Important:** `safe`, `Markup`, and disabling autoescape primarily relate to **XSS**. Removing `safe` does not fix an SSTI flaw where the app calls `from_string(userInput)`. Conversely, fixing SSTI by passing context values yet adding `|safe` afterward can leave the page vulnerable to XSS.

## 8. Preventing at the sink: fixed template + context value

An easy-to-enforce review rule:

> Strings entering **template loaders, source compilers, or expression parsers** must originate from a trusted set of sources; untrusted data must be supplied strictly as **validated values** inside the context.

Example using a template file in Flask:

```python
from flask import Flask, render_template, request

app = Flask(__name__)

@app.get("/report")
def report():
    title = request.args.get("title", "")
    if len(title) > 120:
        return {"error": "INVALID_TITLE"}, 400

    # report.html is an application-managed/deployed template file.
    return render_template("report.html", title=title)
```

Developer-managed `report.html` content (illustrative, no file creation required in lesson):

```jinja2
<!doctype html>
<html lang="vi">
  <body>
    <h1>{{ title }}</h1>
  </body>
</html>
```

In this design, the request affects only **`title`**, never dictating the full template source, filter names, expressions, include directives, or template loading location. The template file set must be controlled during build/deploy.

### If clients want to choose layouts

Let clients choose an enum **business key** like `"compact"` or `"detailed"`, then map to a **literal template name**:

```python
from flask import render_template

ALLOWED_LAYOUTS = {
    "compact": "reports/compact.html",
    "detailed": "reports/detailed.html",
}

def render_report(layout_key: str, report_data: dict):
    template_name = ALLOWED_LAYOUTS.get(layout_key)
    if template_name is None:
        raise ValueError("UNSUPPORTED_LAYOUT")

    # report_data is validated and authorized data.
    return render_template(template_name, report=report_data)
```

Do not write `render_template(request.args["template"])` without restricting filenames, because it can expose **out-of-contract template selection**, information leakage, or accessing templates unintended for the caller. Loaders may have path safeguards, yet **business template selection permissions** still must be enforced in the application.

### Limiting context data

Do not pass whole objects containing credentials, DB connections, request internals, or administrative services into templates merely because "it's the context." If template source is later compromised, available objects determine blast radius. Build a **view model/DTO holding only fields needed for rendering** such as titles, figures, and approved formats.

## 9. A special requirement: users genuinely write templates

Some products have **custom email templates, themes, report designers, or CMS** features letting editors manage template source. Here, one cannot simply say "never render user-written templates," because **rendering custom templates is the feature's purpose**.

This must be treated as **a capability to execute a user-controlled language**, not merely ordinary text input. You must define:

1. Who is authorized to **create/edit/approve** template source?
2. Which expressions, filters, functions, includes, and helpers does the engine support?
3. Can templates access object graphs, the filesystem, network, metadata, environment, or secrets?
4. Under which identity/credentials do templates run and what side effects can they produce?
5. Can CPU, memory, recursion, output size, and duration be bounded?
6. Are templates **tenant-isolated**, versioned, and moderated prior to publishing?
7. When engines or sandboxes are updated, are tests in place to detect new behaviors?

### Choosing the right capability tier

| Business need | Design to consider |
| --- | --- |
| Change only names, titles, colors, logos | Form/JSON schema and fixed templates |
| Choose layout from several templates | Template ID from allowlist |
| Add basic formatted text areas | Markdown/HTML sanitizer with restricted syntax |
| Write bounded template expressions | Minimalist engine/DSL, narrow data model, tests and quotas |
| Render untrusted template source | Requires strict sandbox/isolation analysis or reject if uncontrollable |
| Run real code/scripts | Untrusted-code execution model inside a dedicated isolated environment |

Do not turn a "change greeting" form into full arbitrary template source authoring. Granted capabilities must be **the minimum sufficient for the requirement**, never expanded simply because the engine supports it.

## 10. What role does SandboxedEnvironment play, and where are its limits?

Jinja2 has `SandboxedEnvironment` providing controls to restrict unauthorized operations/attributes when evaluating templates. This helps if a product must process lower-trust templates. However:

- **Sandboxes do not turn input into plain text.** Templates are still parsed and evaluated within the permitted language scope.
- **Does not guarantee OS/process isolation.** Templates can consume resources or cause impacts through provided helpers/globals if misdesigned.
- **Not a guarantee every version lacks sandbox bypasses.** Must track security patches for engines, dependencies, and configurations.
- **Does not replace data minimization.** If you expose sensitive objects or functions with side effects into context, verify whether the sandbox genuinely blocks calling/accessing them.
- **Does not replace timeouts/quotas.** Templates can produce huge output or perform costly work within valid syntax.

Illustrative example configuring a restricted environment, **not to be viewed as a complete sandbox for adversarial code**:

```python
from jinja2.sandbox import SandboxedEnvironment

env = SandboxedEnvironment(autoescape=True)

# Pass only simple data; do not expose DB connections, requests,
# filesystem handles, service objects, or helpers with side effects.
source = "Hello {{ nickname }}"
html = env.from_string(source).render(nickname="Lan")
assert html == "Hello Lan"
```

If `source` genuinely comes from untrusted users, the example above **still executes template code** supplied by the user, albeit in a restricted engine. Evaluate permitted expressions, quotas, and isolation prior to deployment. For templates potentially supplied by adversarial users, **process/container/VM isolation and least privilege** must usually be considered; never run alongside sensitive production secrets or credentials.

### Do not grant powerful helpers via globals/filters

If the engine is configured with helpers like `sendEmail()`, `queryDatabase()`, or `readFile()` callable freely by templates, the sandbox might not stop **actions intentionally exposed by the application**. The solution is exposing only pure, read-only, permission-checked helpers, or excluding helpers from user template environments. Letting templates invoke even "the right helper" still requires contracts, quotas, and object authorization.

## 11. Distinguish template engines: one payload does not prove all systems are alike

SSTI does not share identical syntax or severity across every engine. Symbols like `{{ ... }}`, `{% ... %}`, `${...}`, or `<% ... %>` carry different meanings depending on the engine and where content is used. Some engines support complex expressions and object introspection; others target restricted syntax; some also allow registering powerful application helpers.

| Ecosystem | Characteristics to watch during review | What not to assume |
| --- | --- | --- |
| **Jinja2 / Flask** | Expression and statement syntax; `Environment.from_string`, `render_template_string`, filters/globals | Autoescape does not block expressions in source |
| **Django Templates** | Dedicated template language, tags/filters/context, and loaders | Do not assume all Jinja2 syntax is valid; do not assume user-written templates are safe by default |
| **Twig (PHP)** | Expressions, tags, filters, functions; escaping and sandbox configs | HTML escaping does not restrict template source behavior |
| **FreeMarker / Velocity (Java)** | Template expressions and configurable object/model interaction | Do not assume identical semantics or object access as Jinja2 |
| **Thymeleaf (Java)** | Dialect- and config-driven template attributes/expressions | Autoescape does not replace source and expression control policies |
| **Handlebars / Mustache** | Template placeholders/helpers; logic and privilege depend on implementation | "Logic-less" or default escaping does not mean custom helpers/extensions are harmless |
| **Liquid and restricted template DSLs** | More limited language, often used for customization | Does not mean CPU/memory isolation, zero side effects, or guaranteed authorization |

If a system uses Django Templates, Jinja2's `{{ 7 * 7 }}` example **is not a verbatim transferable test** to conclude SSTI. You must know the exact engine, version, syntax, filters/helpers, and configuration. A payload valid in one tool may simply be plain text in another.

**Do not equate SSTI with RCE.** When an expression can be evaluated, impact might be limited to content alteration, disclosing context data, or causing side effects per engine capabilities. Higher-severity cases require separate analysis of object exposure, sandboxes, extensions, and runtime privileges; do not immediately assume the engine can run shells.

### A question more important than the engine name

Regardless of technology, ask: **Who decides template source, and what is the engine allowed to do when evaluating that source?** If the answer is "user requests" and "the engine has access to sensitive objects/helpers," the boundary must be redesigned. If source is application-managed and input is strictly context data, SSTI from that input is generally prevented at the root, while HTML output still requires encoding.

## 12. Classifying defenses to match the right risks

Several controls are often mentioned together yet act on different layers:

| Control | Where does it protect best? | What it does not solve by itself |
| --- | --- | --- |
| **Fixed template + context value** | Prevents user data from becoming template syntax | XSS if output is improperly encoded; authorization |
| **HTML auto-escaping** | Reduces XSS when displaying matching text/HTML | SSTI from dynamic source; incorrect JS/URL contexts |
| **HTML sanitizer** | Retains an allowed set of HTML tags/attributes | SSTI when input is compiled as template source |
| **Business-key allowlist for templates** | Prevents clients from picking out-of-contract files/templates | Bugs inside allowed templates or data exposure |
| **Minimal view model/DTO** | Limits data and helpers visible to templates | Does not fix a sink compiling untrusted source |
| **Engine sandbox** | Restricts certain expressions/attributes/functions | Does not guarantee OS isolation or total DoS defense |
| **Isolated process + least privilege** | Reduces blast radius when untrusted templates execute | Does not turn source into data; does not check permissions |
| **Timeouts/output quotas** | Limits templates hogging CPU/memory/output | Does not prevent all data leaks/side effects |
| **CSP** | Mitigates certain browser XSS forms | Server-side SSTI |
| **WAF or symbol blacklists** | Can detect/block some attack patterns | Cannot guarantee templates won't parse input; context-blind |

During code review, avoid marking "SSTI fixed" merely because `autoescape=True`, an `escape` filter, or CSP exists. The direct defense is **never compiling untrusted input into source**. Autoescape should remain **an output protection layer**, not a substitute for template provenance decisions.

### Input validation remains necessary, with a clear role

Validation ensures strings stay within length bounds, have valid email/ID formats, and contain no out-of-contract data types. However, characters like `{`, `}`, `%`, or `<` can appear completely legitimately in user text or code samples.

If input is handled by stripping all Jinja2-like characters and then concatenating into template source, the system retains a **flawed boundary design** and can miss alternative variants. A user writing an article about template injection may legitimately need to display `{{ 7 * 7 }}` literally; the application must support that without executing the content.

## 13. Designing multi-tenant email, report, and CMS templates

### Scenario: payment reminder email

An email-sending job receives `customerName` and `invoiceAmount`. A developer plans to concatenate them into a template and render:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

def email_body_unsafe(customer_name: str, amount: str) -> str:
    # UNSAFE: customer_name has become template source.
    source = (
        "<p>Hello " + customer_name + "</p>" +
        "<p>Amount: " + amount + "</p>"
    )
    return env.from_string(source).render()
```

Replace with an application-owned template and context:

```python
from jinja2 import Environment

env = Environment(autoescape=True)

INVOICE_EMAIL_TEMPLATE = (
    "<p>Hello {{ customer_name }}</p>"
    "<p>Amount: {{ formatted_amount }}</p>"
)

def email_body_safe(customer_name: str, amount: str) -> str:
    template = env.from_string(INVOICE_EMAIL_TEMPLATE)
    return template.render(
        customer_name=customer_name,
        formatted_amount=amount,
    )
```

The example uses HTML email, so HTML escaping helps prevent customer names from becoming markup. For **plain-text** emails, HTML escaping may be visually inappropriate for display, yet there is still zero reason to put customer names into template source. Fixed template source is the anti-SSTI layer, whereas encoding must match **the consumption target**.

### Scenario: tenant-customizable reports

If each tenant can only choose from an existing set of layouts, store a `layout_key` like `"monthly_simple"` or `"monthly_detailed"`, verify permission to use the layout, and map to an approved template artifact. Never let tenants submit raw paths/template sources and render them in a backend with data access across all tenants.

If tenants have permission to **design custom templates**, establish a trust and isolation model: template source must be stored bound to owner/tenant, language-restricted, expose no other tenant's objects, enforce quotas on preview and batch runs, and never share system-wide data-access privileges. Having template engine autoescape resolves only part of XSS in HTML output of **authorized templates**, not governing permissions to invoke helpers or access information.

### Scenario: AI/LLM-proposed content

If a system uses an LLM to draft emails, product descriptions, or report text, model-generated text can be influenced by prompt injection from source data. Do not pass that text to `from_string` as template source merely because it "looks like a template." AI should return **typed data or pick a layout key**; the backend validates schema, tenant, and permissions, then renders via a fixed template.

## 14. Second-order SSTI and less visible render passes

An application can store user-entered strings very safely via parameterized SQL yet introduce a vulnerability when a worker reads that string back:

```mermaid
flowchart TD
    A["User stores content in DB via prepared statement"] --> B[("DB holding untrusted string")]
    B --> C["Batch job / report worker"]
    C --> D{"Where does worker use the string?"}
    D -->|"Context value"| E["Fixed template renders data"]
    D -->|"Template source"| F["Compile and evaluate user content"]
    F --> G["Second-order SSTI"]
```

Often-missed fields include `email_layout`, `customFooter`, `reportTitle`, `translationString`, `notificationTemplate`, and `printLabel`. The original data writer may differ from the worker caller; message queues, webhooks, and automations can amplify impact. Trace data flow **from creation source to template compilation sink**, not merely direct rendering controllers.

### Template ID differs from template source

A DB column holding `template_id = "invoice_v2"` is not necessarily dangerous if the backend maps it to a reviewed artifact with permission checks. Conversely, a `template_id` concatenated straight into a loader path or treated as source can introduce **template selection** flaws, out-of-scope document access, or SSTI depending on implementation.

Do not skip data-flow tracing simply because a variable is named `templateId`; inspect **what that value is actually used for**.

## 15. Error handling and observability: do not leak engine internals

SSTI can trigger syntax errors, undefined variables, attribute access errors, sandbox errors, or exceptions from a helper. On errors, systems must not return raw stack traces or template source, as they may contain:

- Class names, methods, template file paths, packages, or framework versions.
- Attribute names and internal object/model structures.
- Context content such as emails, tokens, tenant identifiers, or business data.
- Names of helpers/filters/globals exposed to templates.
- Filesystem paths, template loader configs, and deployment details.

Depending on the framework, a template error may manifest as different exception types. In Jinja2, common examples are `TemplateSyntaxError`, `UndefinedError`, or errors raised inside helper calls. With sandboxes, invalid access exceptions may occur. **Never turn every error into a fallback that compiles raw input** just to "render at any cost."

### Classifying responses

| Event | Recommended behavior |
| --- | --- |
| Invalid input type/length or unknown layout key | Reject before rendering with stable validation error |
| Caller lacks permission for layout or data | Reject authorization before accessing content |
| Deployed template artifact has syntax error | Internal error, alert developers; never try concatenating user input into another source |
| User-written template fails policy | Reject or show filtered error to authorized editor, without returning server internals |
| Render timeout/over quota | Abort task per deadline and isolation policy |
| Helper errors or accesses unauthorized resource | Do not escalate privileges and do not switch to higher-privilege helper |
| Output contains unescaped data in HTML | Fix output context/escaping/sanitizer; do not assume SSTI is fixed |

Handlers should distinguish **invalid input**, **forbidden**, **configuration error**, and **render failure**. Returning `200 OK` with a fallback page for every exception does not mean the result is safe; check whether the failed render already executed side effects beforehand.

### Safe logging

Log fields such as:

```json
{
  "event": "template.render.failure",
  "correlationId": "req-7c91",
  "templateKey": "invoice_v2",
  "sourceTrust": "application_owned",
  "failureClass": "TEMPLATE_RENDER_ERROR",
  "durationMs": 48,
  "sideEffectsExpected": false
}
```

Avoid logging raw **untrusted template source**, raw contexts, secrets, or entire HTML responses; both source and context can hold PII or log-injection control characters. `templateKey` should be a normalized, permitted ID, not a raw path or unbounded user string. If additional diagnostic logging is needed, restrict view access, retention, and size.

Useful metrics can include counts of **rejected template keys**, dynamic source compilations across the system, parser error rates, render timeouts, and sandbox policy denial events. An abnormal spike in dynamic source renders after a code change can signal a need for review; metrics do not replace controls at the sink.

## 16. Testing matrix: proving input does not become template source

Test suites should simultaneously verify **render output**, **template provenance**, **helper invocations**, and **side effects**. Do not rely solely on HTTP status or checking whether the browser ran scripts.

| Test case | Data / context | Expected result |
| --- | --- | --- |
| Normal text | `name = "Lan"` | Renders exact text, no expressions outside fixed source |
| Data with template delimiters | `name = "{{ 7 * 7 }}"` | Displays literally, does not become `49` |
| Data with block syntax | `name = "{% if true %}..."` | Remains data, does not alter template control flow |
| Data with HTML markup | `name = "<b>Lan</b>"` | Encodes markup in HTML text when contract is plain text |
| Data with quotes/ampersands | `name = "A&B 'test'"` | Encodes per output context, does not break markup |
| Input with `${...}`, `<% ... %>` | Strings mimicking other engines | Does not turn into syntax of other engines |
| Oversized input | Exceeds defined limit | Rejected before rendering |
| Template key outside enum | `layout = "../private"` | Does not select internal template outside allowlist |
| Template key of another tenant | Valid layout yet unauthorized | Rejected by authorization |
| Double-render | Output with `{{ 7 * 7 }}` fed to `from_string` second time | Test detects and blocks template source at second render |
| Template engine autoescape enabled | Dynamic source contains harmless expression | Unit/integration test proves autoescape is not SSTI defense |
| `|safe` used with untrusted text | Value contains HTML | Does not render directly as HTML without policy-compliant sanitization |
| Unauthorized helper call | User template attempts calling out-of-policy helper | Sensitive helper uncalled; zero side effects |
| User template exceeds quota | Engine-supported large loops/outputs | Deadlines/quotas/isolation engage, no service overload |
| Cross-tenant context swap | User A requests tenant B data | B's data never supplied to view model or helpers |
| Syntax error in template | Compiled input/template has invalid syntax | Error classified, no stack trace/secrets leaked |
| Template from DB/queue | Previously saved value holds syntax | Raw input never compiled at later consumption step |
| Data from LLM | AI output contains template fragment | Used solely as context data or approved layout enum |

### Minimal unit test with Jinja2

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ message }}</p>")

# Right: template marker resides in data and is not evaluated.
input_value = "{{ 7 * 7 }}"
assert template.render(message=input_value) == "<p>{{ 7 * 7 }}</p>"

# Right: markup inside data is escaped per HTML text context.
assert (
    template.render(message="<script>demo</script>")
    == "<p>&lt;script&gt;demo&lt;/script&gt;</p>"
)

# Demonstrates autoescape does not prevent engine evaluating SOURCE expressions.
unsafe_source = "<p>" + input_value + "</p>"
assert env.from_string(unsafe_source).render() == "<p>49</p>"
```

The unit test above has two clear purposes:

1. **Verifying safe design**: input with Jinja2 syntax remains a context value and renders strictly as text.
2. **Demonstrating the pitfall to avoid**: if the application builds template source from that same input, autoescape does not block expression evaluation.

The example uses harmless arithmetic; payloads accessing the filesystem, environment, or network are unnecessary to demonstrate the boundary difference.

### Integration tests for real applications

With Flask/Jinja2 or another engine:

1. Prepare fixed template artifacts in the test environment and configure the loader identically to production.
2. Send requests containing template delimiters, HTML, special characters, empty strings, and oversized inputs.
3. Confirm handlers pick **the exact template key** and pass data into context, never calling `from_string`/`render_template_string` with user-originating source.
4. Verify HTML responses are escaped for their exact context; if JavaScript/URL/attributes exist, test each context separately.
5. Verify callers cannot pick another tenant's templates or documents.
6. Monitor fake/spy helpers, DB, filesystem, and queues to prove rejected requests **perform zero actions**.
7. If legitimate template editors exist, test sandboxes, object contexts, quotas, timeouts, isolation, and behavior when the engine raises errors.

Tests seeing only `{{ 7 * 7 }}` in a response are insufficient if another path (e.g., an email worker) still compiles that data. Trace **every sink** and every render step, including batch jobs and persisted outputs.

## 17. Misconceptions about SSTI and auto-escaping

| Misconception | Accurate understanding |
| --- | --- |
| "Autoescape is on so there is no SSTI." | Autoescape handles output; SSTI happens when input is parsed as template source |
| "Seeing no XSS means the template is safe." | Browser not running scripts does not prove server did not evaluate expressions |
| "Blocking `<script>` blocks template injection." | SSTI can use expression syntax containing zero HTML |
| "HTML-escaped data can be concatenated into templates." | HTML encoding is not a boundary for template parsers |
| "Just strip `{{` and `}}`." | Engine syntax has many forms, variants, and extensions; blacklists do not fix design |
| "`{{ message }}` will re-render if message has `{{ ... }}`." | Normally context strings are not parsed recursively; only dangerous if app passes them into a new compile step |
| "Disable autoescape to avoid SSTI." | Does not fix SSTI and raises XSS risk |
| "`|safe` makes template content safe." | It skips HTML escaping, not controlling template expressions |
| "Sandboxes guarantee no harm can occur." | Sandboxes restrict some operations, not replacing isolation, quotas, or data minimization |
| "Templates in DB are internal." | DB write permissions/request provenance dictate trust; can cause second-order SSTI |
| "Every template engine shares Jinja2 payloads." | Syntax, capabilities, and impact depend on engine/configuration |
| "SSTI always means server RCE." | Consequences depend on engine/context privileges and real capabilities, ranging from minor to severe |

### Why "filtering dangerous characters" is still insufficient

An API might need to display programming tutorials containing examples like `{{ user.name }}` or `{% for x in xs %}`. Banning curly braces, percent signs, and other characters breaks product functionality while still failing to prove all template engine syntax forms are blocked.

The right change is **keeping this string in its role as data** inside context. When intending to offer a user template language, provide an **intentionally restricted DSL/engine** with corresponding policy and runtime isolation, rather than relying on blacklists.

## 18. Code review checklist and self-assessment exercises

### Checklist

1. Does anything take HTTP, queue, DB, file, or AI output directly as **template source**?
2. Is untrusted string concatenation happening before `from_string`, `render_template_string`, or equivalent compile APIs?
3. Are template sources loaded from approved artifacts/deployments/registries rather than client-chosen keys/paths?
4. If clients can pick layouts, is there mapping from **enum/business key** to fixed file/template with permission checks?
5. Is output from an earlier render pass ever re-rendered as template source?
6. Is autoescape enabled in matching HTML contexts; are `|safe`/trusted markup avoided for unsanitized values?
7. Is any output inside JavaScript, HTML attributes, URLs, or CSS handled specifically rather than relying solely on HTML text escaping?
8. Does context hold only needed view models, without exposing DB connections, service objects, credentials, or powerful helpers?
9. If user-written templates are allowed, are language policies, sandboxes/isolation, quotas, and tenant permissions enforced?
10. Are exposed classes/modules/helpers/plugins treated as **capabilities** with dedicated permissions, not ordinary display data?
11. Are versions and security updates tracked for template engines, sanitizers, frameworks, and dependencies?
12. Are there tests for inputs containing template syntax, HTML, and double-render/second-order scenarios?
13. Upon rejection, is it guaranteed the template was not compiled and helpers triggered no side effects?
14. Do error responses/logs avoid leaking template source, object graphs, file paths, stack traces, and context data?
15. Is post-render data flowing onward to email, PDF, shell, SQL, LLM, or browser handled per **the next interpreter's context**?

### Scenario A — Autoescape enabled yet expressions still evaluate

Backend uses `Environment(autoescape=True).from_string("Welcome " + userInput)`. User enters `{{ 7 * 7 }}`; response contains `49`.

**Analysis:** This is simple evidence that input was parsed as template source. Having autoescape enabled is unrelated to expression evaluation. Fix with fixed source and context, not by adding an `escape` filter to output strings.

### Scenario B — No SSTI yet XSS exists

Backend uses fixed template `<div>{{ comment | safe }}</div>`, with `comment` from user.

**Analysis:** `comment` is not compiled as template source, so the example does not demonstrate SSTI; however, `|safe` bypasses HTML escaping and can create XSS. Remove `|safe` to display text or sanitize HTML when the product permits rich text.

### Scenario C — Template chosen via request

API takes `templateName` and loads any template file matching that name. All template files are application-owned.

**Analysis:** Data does not necessarily become arbitrary template source, yet callers can select out-of-scope files or leak content. Map from valid keys to permitted files, enforce authorization, and restrict loaders. Never treat client filenames as automatic access authorization.

### Scenario D — CMS with custom templates

Product lets a tenant's editor write template source while the backend renders in a process holding data access to all tenants.

**Analysis:** This is an insufficiently trusted template-code execution feature inside an overly broad privilege environment. Autoescape handles only some HTML output; language/context limits, data authorization, sandboxing and isolation, resource quotas, and helper provenance checks are required.

### Scenario E — Second render inside worker

API saves `footer` using SQL parameters; the initial page renders `{{ footer }}` as a string. A PDF-generating worker calls `from_string` on the output HTML.

**Analysis:** Saving and first render may be safe, yet the second render feeds text containing template delimiters back into **source**. This is a second-order SSTI path. Use a fixed PDF template and pass `footer` as data, never recompiling HTML of user origin.

## 19. Takeaways to remember

**Auto-escaping does not prevent SSTI because it operates on output values, without governing which sources may become template source.** A user-injected expression in source can already be evaluated by the engine before any HTML string is escaped.

To defend:

- **Never concatenate untrusted data into template source**; pass it strictly via context values of fixed templates.
- **Maintain contextual auto-escaping** to reduce XSS, while separately handling HTML attributes, URLs, JavaScript, and other output contexts.
- **Never let clients choose templates/helpers arbitrarily**; use business-key allowlists and minimal view models.
- If **user-written templates** must be supported, treat that as an execution-capable feature; restrict language, helpers, data, and runtime privileges, combined with isolation/quotas/tests.
- **Test every compilation and render step**, including data from databases, queues, emails, or AI, not solely direct HTML pages.

**Remember:** *Autoescape reduces XSS risk at display time; SSTI prevention must begin before template parsing/compilation.* Only when untrusted data cannot turn into syntax or an unauthorized capability is the injection-prevention boundary truly upheld.
