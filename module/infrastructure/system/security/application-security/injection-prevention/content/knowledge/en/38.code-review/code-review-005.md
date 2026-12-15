# Find unsafe template: how to detect unsafe templates in code review

## 1. The problem to solve

**Find unsafe template** is the practice of reviewing data paths and how an application **selects, compiles, renders, or inserts templates** to determine whether untrusted data is interpreted as **template source, expressions, HTML/JavaScript, or other syntax**. This is a core topic of the *Code review* chapter in the **Injection Prevention** module, where an innocuous-looking template call can still create a vulnerability if the boundary between **trusted template source code** and **data values** is broken.

Example of a service sending a confirmation email:

```python
# Right direction: template source is a resource managed by the application.
html = templates.get_template("confirmation.html").render({
    "customer_name": customer_name,
    "order_id": authorized_order_id,
})
```

And a different path:

```python
# Anti-pattern: user input selects the entire template source.
html = template_engine.from_string(request_json["template"]).render(context)
```

In the second case, the template engine's parser may treat the submitted content as **template syntax**. Depending on the engine, policy, configuration, and process privileges, this can become **server-side template injection (SSTI)**. At the same time, an application using a trusted template source can still cause **cross-site scripting (XSS)** if it passes data into HTML/DOM by disabling autoescaping or using a context-inappropriate sink.

**Goal of code review:** locate the exact **source → transform → interpreter → sink**, prove that authoritative structure belongs to trusted code, and verify the mechanism preventing data from becoming syntax at each sink. Never search for strings like `render`, `template`, or `{{ }}` and immediately conclude there is a bug.

### Learning outcomes

After this lesson, you can:

1. Distinguish **SSTI**, **HTML injection/XSS**, **template path manipulation**, and **client-side template injection**.
2. Trace untrusted data through controllers, databases, message queues, CMSs, template loaders, filters/helpers, and browser DOMs.
3. Identify risky APIs such as **compile-from-string**, raw output, escape bypasses, dynamic partials/includes, HTML-safe wrappers, and sandbox escape assumptions.
4. Review typical scenarios in **Jinja2/Flask, Django, Twig, Handlebars, Thymeleaf, FreeMarker, Go, React, Vue, Angular, and Svelte**.
5. Distinguish **valid autoescaping** from cases where autoescaping does not protect the context or does not prevent SSTI.
6. Write unit/integration/browser tests measuring **output, DOM, tool/file/network side effects, and permissions**, without using destructive payloads.
7. Turn findings into review comments, regression tests, and verifiable remediation.

## 2. A template is an interpreter: source differs from data

A template engine is a language processor: it reads source such as `Hello {{ name }}`, parses delimiters, and decides which values to render. Some engines support **expressions, loops, filters, function helpers, object property access, or include/import**.

```text
Trusted template source          Untrusted value
     │                                  │
     ▼                                  ▼
 Compile / parse once          Bind as model data
     │                                  │
     └────────── render ────────────────┘
                       │
                       ▼
              Escaped output/context
```

**Safe boundary:** source is managed by the application; data is passed into clearly scoped variables or context; encoding/sanitization is performed according to the final output context.

**Unsafe boundary:** a user-controlled string is concatenated into template source before parsing/compilation, or marked “HTML-safe” without a verified source. Input can then become **instructions**, rather than merely values.

### Two questions that must be answered separately

| Question | If wrong, the risk |
| --- | --- |
| **Who decides the template source?** | SSTI/template expression execution, dynamic template file selection |
| **Which final parser receives the output data?** | XSS/HTML injection, unsafe URLs, CSS/JS context, or header injection |

A completely trusted template source can still place a variable inside `<script>` dangerously. Conversely, a variable containing `{{` remains ordinary text if **bound into a template compiled from a trusted source**, without being re-parsed.

## 3. Distinguishing SSTI, XSS, and related risks

| Kind | Interpreter/sink | Typical flaw | Control mechanism |
| --- | --- | --- | --- |
| **SSTI** | Server template parser/evaluator | Raw user string compiled as template | Trusted template source, no arbitrary template compilation, sandbox policy when truly needed |
| **HTML injection/XSS** | Browser HTML/JS parser | Untrusted value rendered as markup/script | Context-appropriate autoescaping, safe DOM APIs, HTML sanitizer for rich text |
| **Client-side template injection** | Browser-side expression/template compiler | User data passed into template expression source | Precompiled templates, data binding, forbid dynamic expression sources |
| **Template path manipulation** | Template loader/filesystem | User decides path/name outside allowlist | Fixed IDs → trusted template name mapping, loader root restrictions |
| **Unsafe helper/filter** | Template engine extension code | Helper returns raw HTML, runs command/SQL, or trusts input as source | Helper allowlist/typed data, no privileged side effects, reviews |
| **Second-order template injection** | Background renderer reading stored data | CMS/DB record later compiled as template | Source provenance across DB/queue, trust boundary at consumer |
| **Prompt/tool instruction injection** | LLM/tool pipeline | User content promoted to tool instruction | Role separation, tool authorization, strict action contracts |

Not every engine has enough features for a simple expression to yield server-side code execution. SSTI impact depends on **engine, exposed context, helper capabilities, sandbox, and process privileges**. In code review, record the **data-to-template-source flow** even without proof of command execution.

### A distinguishing example

```text
Input: "{{ 2 + 3 }}"

A. Fixed template: <p>{{ value }}</p>, value=input
   → Output is the literal string "{{ 2 + 3 }}" (encoded for HTML context).

B. from_string(input).render(...)
   → The engine may evaluate the expression inside input.

C. Frontend receives input then innerHTML=input
   → Browser treats input as HTML; this is HTML injection, not necessarily SSTI.
```

## 4. Mapping trust boundaries before searching

In a multi-service system, template data can arrive from more sources than an HTTP form:

```mermaid
flowchart TD
    U["HTTP / GraphQL / user input"] --> C["Controller / DTO"]
    Q["Queue / webhook / imported CSV"] --> S["Service / worker"]
    D["Database / CMS stored text"] --> S
    C --> S
    S --> A{"Where does the data go?"}
    A -->|"template source"| P["Compile / parse template engine"]
    A -->|"template ID"| L["Loader selects trusted template"]
    A -->|"model value"| V["Render variable"]
    L --> V
    P --> O["HTML / email / PDF / page output"]
    V --> O
    O --> B["Browser / email client / downstream parser"]
    P -.-> R["Evaluate SSTI and process privileges"]
    V -.-> X["Evaluate escaping per output context"]
    B -.-> T["DOM / navigation / side effects"]
```

An input that passed through a **database** does not become trusted merely by being stored. If an email worker reads a `message_body` column from the DB and passes it to `render_template_string`, that is a **stored/second-order SSTI risk**. If that same column is rendered as plain text via template autoescape, it can be safe for an HTML text context.

### What must be clearly determined?

1. **Source:** who controls the actual value, directly or indirectly?
2. **Transform:** concat, format, decode, sanitize, escape, mark-safe, normalize, deserialization?
3. **Authority:** is the source authorized to define template source, routes, include names, or helper functions?
4. **Interpreter:** one or multiple parsers (template engine first, HTML parser/JS parser later)?
5. **Sink:** HTML body, email header, PDF renderer, JavaScript bootstrap, DOM, URL, CSS?
6. **Side effects:** do template helpers have DB/file/network access or call privileged services?
7. **Fallback:** does a render error cause code to retry with a raw template or disable escaping?

## 5. Source catalog: user input is not just `request.body`

| Source | Looks trusted because | Needs verification |
| --- | --- | --- |
| HTTP form/query/header | Passed frontend validation | Server-side DTO/authorization, field meaning |
| CMS rich text | Saved by a logged-in editor | Does editor role have rights to define HTML or template source? |
| Database record | Is stored data | Who wrote the record and is there second-order rendering? |
| Webhook/partner response | Signed or over HTTPS | Signature verifies origin, does not grant permission to define template code |
| Queue event | Emitted by internal service | Producer may forward user text |
| Localized translation | Resides in translation service | Are translators permitted to edit markup/helper calls? |
| Email template configuration | Lives in admin UI | Does admin share the same trust level as application process? |
| AI-generated summary | Schema-valid JSON output | Model output is still data, not trusted template source |
| File upload | Has `.html`/`.md` extension | File content and path are user-controlled |
| Log/error message | From internal server | May contain untrusted input and HTML/terminal controls |

**Trust is a property of provenance and granted permissions**, not of format. A validly parsed HTML/Markdown/JSON string may still be unauthorized to enter template source or tool invocation.

### Beware of “source-washing” transformations

```text
User input
  → JSON-encoded
  → saved to database
  → worker decodes
  → passed to from_string(...)
```

JSON serialization does not strip template syntax. Data remains user-controlled text after parsing. Reviewers must trace **field provenance**, not just the function immediately preceding the sink.

## 6. Sink catalog worth reviewing

A reviewer should look for both **server template sinks** and **browser/UI sinks**, avoiding searching only one framework:

| Sink group | Common examples | Questions to ask |
| --- | --- | --- |
| Runtime compilation | `from_string`, `render_template_string`, `Template(raw)` | Does `raw` come from an untrusted source? |
| Dynamic template names | `render(request.template)`, `get_template(name)` | Does name have allowlist, loader root, and role policy? |
| Raw HTML output | `|safe`, `mark_safe`, `raw`, `SafeString` | Who guarantees the content is truly safe, and for which context? |
| Escaping bypass | Disable autoescape, triple braces, `th:utext` | Why bypass escaping? Is there a sanitizer? |
| String interpolation | Concatenating user text into template source | Is the source compiled after concatenation? |
| Custom helpers | Helpers reading files, calling shell/DB, fetching URLs | Can engine/helper privileges be abused? |
| Client DOM | `innerHTML`, `insertAdjacentHTML` | Plain text data or sanitized HTML? |
| JavaScript bootstrap | JSON embedded inside `<script>` | Is HTML-script-safe serialization used? |
| CSS/URL | `style`, `href`, `src` | Are there dedicated scheme, origin, and CSS policies? |
| Markdown pipeline | Markdown → HTML → DOM | Sanitizer after render and no subsequent mutation? |

### Find all aliases

In a monorepo, rendering may sit behind wrappers such as `EmailComposer.render`, `WidgetRenderer.compile`, `htmlSafe`, or `formatTemplate`. Find **wrapper definitions and call sites**, rather than stopping when the framework API does not appear directly.

## 7. Code review process: tracing backwards from sink to source

**Sink-first** code review is often effective because you have a concrete list of interpreter APIs to prove safe.

1. Identify framework/template engine, version, and how autoescaping/sandboxing/loaders are configured.
2. Locate **privileged sinks**: compile, render-from-string, raw output, unsafe DOM.
3. Trace arguments backward: which variables carry source, template name, context data, helper maps?
4. Continue tracing upstream: HTTP, DB, CMS, queue, admin config, translations, or third parties?
5. Classify **who controls** that source; never assume “internal” means trusted.
6. Inspect **transformations**: decode, format, normalize, sanitize, mark safe, custom filters.
7. Identify the final output parser and contextual encoding mechanism.
8. Check **process privileges and accessible helpers**, assessing conditional impact.
9. Write tests proving the invariant before/after the fix; never rely solely on regex search hits.
10. Create comments or issues with **source path, sink path, evidence, recommended fix, and test**.

### A result can be “safe” even if the API looks alarming

```python
# Template string is a literal inside source code; variable is data.
TEMPLATE = "<p>{{ display_name }}</p>"
rendered = env.from_string(TEMPLATE).render(
    display_name=validated_plain_text
)
```

Calling `from_string` is not a vulnerability when the argument is **hardcoded/trusted**. Still, the code needs **proper HTML-context autoescaping** and must prevent future changes from concatenating user text into `TEMPLATE`.

## 8. Finding risky source code: search patterns produce candidates only

In large codebases, quickly search for **high-risk APIs and behaviors** to narrow focus. These are **review heuristics**, not rules sufficient to conclude a vulnerability:

```text
Server/template:
  render_template_string, from_string, Template(
  Environment(, autoescape=False, select_autoescape
  mark_safe, SafeString, |safe, |raw
  render_to_string, get_template, loadTemplate
  th:utext, ?no_esc, ?interpret, ?eval

Client/DOM:
  innerHTML, outerHTML, insertAdjacentHTML
  dangerouslySetInnerHTML, v-html, [innerHTML], bypassSecurityTrustHtml
  {{{, {@html, [@html], $.html(

Supporting:
  templateLoader, partial, include, helper, filter, escape
  eval, Function, new URL, shell, exec, fetch
```

**Do not treat every search hit as a bug.** A `mark_safe` may wrap a code-owned HTML literal; a `from_string` may be used only in a test fixture; an `innerHTML` may receive HTML sanitized under an approved policy. Conversely, a custom wrapper named `renderSafeHtml` might behave unsafely without matching common keywords.

### Filtering results during review

| Filter | Question |
| --- | --- |
| Runtime source compile | Is the source argument completely code-owned? |
| Escape bypass | Has data passed through a sanitizer for **the exact context**? |
| Dynamic template selection | Can the caller choose files/partials/helpers outside an allowlist? |
| Template environment | Is autoescape enabled for the right extensions/outputs? |
| Model/context | Are privileged objects or dangerous functions/helpers passed to the template? |
| Call chain | Has a variable traveled through DB/queue before appearing as source? |
| Client re-render | Is data escaped by the DOM framework initially but fed to a raw HTML sink later? |

### Searches also have false negatives

Codegen, reflection, aliases, macro DSLs, framework wrappers, and runtime configuration can hide sinks. When a codebase has extension modules, route imports, or plugin boundaries, review **extension API definitions** and code paths constructing template source instead of searching only for literal keywords.

## 9. Pragmatic taint analysis: tracing from source to parser

**Taint** here means a value originating from an **untrusted zone**. It can still be safe if used strictly in a **data** role. Ask whether taint flows to a **template source position**, a **template name position**, or a **raw HTML output position**.

```text
request.body.note ───────────────────┐
                                    ├──► render(template, { note })
trusted template file ──────────────┘    └─ data position; check autoescape

request.body.note ─► string concat ─► Template(source)
                                       └─ source position; suspect SSTI

database.note (user-authored) ─► mark_safe ─► HTML browser
                                       └─ bypass encoding; suspect XSS
```

### Transformations that do not strip taint in general

- `JSON.stringify` and `JSON.parse` only change JSON representation.
- URL decoding can alter representation, without granting template-source authority.
- HTML escaping protects an **HTML output context**, without turning a value into trusted Jinja/Twig/FreeMarker template source.
- SQL parameterization protects SQL grammar, without making a string safe for HTML.
- Length/type validation protects contracts, yet a valid `string` can still contain template delimiters.
- An HTML sanitizer can produce **SanitizedHtml** for a specific policy; it does not protect every context, such as JavaScript code or CSS.

### Reviewer pseudocode

```text
for each template-related sink:
  argument provenance ← trace callers and storages
  if argument is source to be parsed:
     require trusted authoring boundary / strict sandbox policy
  if argument is template name:
     require enum→trusted path mapping and loader restrictions
  if argument is data:
     require contextual output safety at final parser
  if output is marked safe/raw:
     require sanitizer provenance + context + no post-sanitize mutation
  inspect delegated helpers and privileges
  verify using non-destructive tests
```

## 10. Dynamic template compilation: prefer disallowing user-written source

One of the clearest SSTI signals is **compiling from a string received via request or database**:

```python
# Unsafe when template_source is user-controlled:
rendered = engine.from_string(template_source).render(data)
```

### Best defense: fixed templates + data bindings

```python
TEMPLATE_BY_CHANNEL = {
    "EMAIL_CONFIRMATION": "emails/confirmation.html",
    "EMAIL_RECEIPT": "emails/receipt.html",
}

def render_notification(env, channel: str, context: dict) -> str:
    if channel not in TEMPLATE_BY_CHANNEL:
        raise ValueError("TEMPLATE_NOT_ALLOWED")
    trusted_name = TEMPLATE_BY_CHANNEL[channel]
    return env.get_template(trusted_name).render(**context)
```

In this example, the caller selects a **business key**, not a file path or template expression. `context` must still contain data values/validated DTOs; the template source can still produce XSS if output encoding is bypassed.

### When the product truly requires user-defined templates

This is a **feature allowing users to write a syntactic language**, not a case of “no defense needed because the user consented”. You need:

1. Choose a template language with a restricted feature set.
2. Parse/validate an allowed grammar/AST; avoid exposing arbitrary objects/callables.
3. True sandboxing (process/container, filesystem/network isolation, CPU/memory/time budgets) if required by the threat model.
4. Restrict includes/imports, helper sets, file loaders, and output destinations.
5. Clearly authorize who can author/publish templates, requiring review/approval for privileged templates.
6. Test resource exhaustion, nested loops, recursion, and template inheritance.
7. Never use a web app process holding DB admin/cloud credentials to compile user source.

**A `sandbox=true` flag does not establish a complete security boundary on its own**, especially when templates can call helpers or access object internals. Sandboxes must be designed and tested for the specific engine/version.

## 11. Jinja2/Flask: locating `render_template_string` and the source/data distinction

In Flask, `render_template` with a trusted filename is usually the right approach for UI pages. `render_template_string` takes template source from a string; **whether it is safe depends on the string's source**.

### High-severity indicator

```python
from flask import request, render_template_string

# Anti-pattern: client dictates template source.
@app.post("/preview")
def preview():
    return render_template_string(request.json["body"])
```

A reviewer does not need to attempt file reads or command execution to recognize **taint → compile sink**. The key issue is that the client holds authority to design template source; assess impact based on environment objects/helpers and process privileges.

### Safer path

```python
from flask import render_template, request

@app.post("/preview")
def preview():
    body = request.json.get("body")
    if not isinstance(body, str) or len(body) > 1000:
        raise ValueError("INVALID_PREVIEW_TEXT")
    return render_template(
        "preview.html",
        preview_text=body,
    )
```

```jinja2
<!-- templates/preview.html: trusted source -->
<div class="preview">{{ preview_text }}</div>
```

When rendered under **appropriate HTML autoescaping**, `preview_text` is text data. Flask/Jinja autoescape behavior depends on API, extension, environment configuration, and template context. **Do not assume every Jinja2 `Environment` has autoescape enabled by default**: when instantiating manually, configure it explicitly.

### Jinja2 configuration pattern when rendering HTML

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("trusted_templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True,
    ),
)
```

**Note:** autoescape protects the **HTML output markup context** when used properly; it **does not prevent SSTI** if an untrusted string is compiled as source. Choosing loader paths also requires root/source permission restrictions.

## 12. Jinja2: `|safe`, Markup, and custom filters

Jinja2 has mechanisms for marking content as trusted HTML, typically involving `|safe` or `Markup` objects from MarkupSafe. Code review must ask **who generated that HTML, what sanitizer policy was applied, and what data was embedded**.

### Anti-pattern

```jinja2
<!-- user_bio is plain text, not sanitized HTML. -->
<section>{{ user_bio | safe }}</section>
```

When `user_bio` is user-entered, `|safe` can bypass necessary escaping and feed text into the HTML parser as markup.

### Remediation by content kind

**If plain text:**

```jinja2
<section>{{ user_bio }}</section>
```

**If business requires rich HTML:** establish a sanitizer pipeline with an explicit policy for tags/attributes/URLs, ensure output is not mutated after sanitization, and use only a **reviewed safe HTML sink**. Not all rich text requires storing raw HTML; a structured rich-text AST can be safer and easier to govern.

### Custom filter returning `Markup`

```python
# Anti-pattern: wrapping untrusted data as trusted HTML.
from markupsafe import Markup

def unsafe_html(value: str):
    return Markup(value)
```

`Markup` is a **type signal** telling the engine the output is already HTML-safe; it does not sanitize content itself. If a wrapper accepts raw user text, that is a bypass. Prefer building HTML from **trusted literals + escaped values** using appropriate APIs, or a maintained sanitizer.

### Do not overlook macros and template inheritance

A macro might take a value and render `|safe`; callers in the controller see a safe main template while the macro/partial drops escaping. Reviewers must trace the **call graph template → macro → filter/helper → output**.

## 13. Django Templates: `mark_safe`, `safe`, and `autoescape off`

The Django template system normally provides **autoescaping for HTML output**, yet code can turn it off or mark strings safe. Those sites require direct review.

### Indicators

```django
{# Anti-pattern if bio is plain user text. #}
<div>{{ bio|safe }}</div>

{% autoescape off %}
  <p>{{ description }}</p>
{% endautoescape %}
```

### Python helpers must distinguish escaping from formatting

```python
from django.utils.html import format_html

def render_badge(label: str):
    # Trusted HTML source; label is escaped by format_html for context.
    return format_html("<span class='badge'>{}</span>", label)
```

`format_html` is useful when building **HTML fragments** from literal sources and data, yet you must still watch URL attributes, CSS, and JavaScript contexts; do not put raw HTML/script source into a variable and treat the formatted string as universally safe.

### Anti-pattern with `mark_safe`

```python
from django.utils.safestring import mark_safe

def unsafe_badge(label: str):
    return mark_safe("<span class='badge'>" + label + "</span>")
```

If `label` is untrusted text, marking the entire concatenated string safe can deliver unintended markup to the browser. Reviewers should locate where **SafeString** is created and inspect all callers of the helper, including admin list display methods.

### Inspecting Django admin, filters, and tags

Custom template tags, inclusion tags, admin display fields, error pages, and “rich previews” are frequent sites of escape bypasses. Check whether return values are **auto-escaped**, marked `is_safe`, or wrapped in `mark_safe` under any annotation/config.

## 14. PHP/Twig: `|raw`, autoescape, and template-from-string

Twig provides autoescaping and the `raw` filter. When reviewing PHP/Twig code, distinguish **passing data into a trusted template** from **compiling a user-chosen template source**.

### Disabling HTML escaping on plain text

```twig
{# Unsafe if customer_note is plain text from a user. #}
<div>{{ customer_note|raw }}</div>
```

### Safe output

```twig
<div>{{ customer_note }}</div>
```

Default behavior must be verified against Twig/environment/context configuration. A template using `autoescape false` at block or global scope can alter the guarantee.

### Dynamic template source

An extension/loader might allow creating templates from strings at runtime. If source comes from a request/CMS, this is an **untrusted text → template compiler** path requiring SSTI assessment regardless of `autoescape` being enabled. Autoescape handles **HTML output** only; it does not prevent the template engine from evaluating expressions beforehand.

### Searching for dangerous helpers/extensions

Custom extensions, functions registered into Twig, or access to privileged services/objects can increase impact. Review **allowed functions/filters, object exposure, sandbox policies, and engine version**, not just a single `.twig` file.

## 15. Handlebars/Mustache: triple braces, `SafeString`, and helpers

Systems using Handlebars typically use **double braces** for escaped output and **triple braces** for raw HTML output:

```handlebars
{{! For plain text fields: }}
<p>{{displayName}}</p>

{{! Needs review if displayName holds untrusted data: }}
<p>{{{displayName}}}</p>
```

Triple braces can insert content as HTML markup. However, **triple braces are not SSTI by themselves**: if input enters a value slot, the issue is primarily HTML injection/XSS. SSTI or client/server template injection occurs when users **control the compiled template source**.

### JavaScript compile-from-string

```js
import Handlebars from "handlebars";

// Anti-pattern: request body dictates template source.
const template = Handlebars.compile(rawUserTemplate);
const html = template(serverContext);
```

Assess impact based on **engine capabilities and registered helpers**; do not assume Handlebars can run arbitrary JavaScript expressions. If the product requires user templates, design a dedicated grammar/permission model and restrict helpers; avoid helper maps exposing arbitrary filesystem, secrets, or network capabilities.

### `SafeString` is a developer promise

```js
// Anti-pattern when rawUserHtml has not passed an assured sanitizer.
new Handlebars.SafeString(rawUserHtml);
```

`SafeString` tells the engine not to escape the string normally; it does not parse/sanitize HTML. For helpers constructing HTML from data, use trusted tags/literals and escape values properly before building output. Reviewers should search for **helper registrations** and calls to `SafeString`, not just template files.

### Mustache is not always identical to Handlebars

Some Mustache implementations use similar raw/unescaped delimiters, yet APIs, helpers, partials, and escaping behavior depend on the language/framework. Do not apply an exact Handlebars API checklist blindly to every Mustache implementation; verify the runtime in use.

## 16. EJS, Pug, and server-rendered JavaScript templates

A Node.js app might use EJS or Pug. Key review points are **escaped vs. unescaped output**, **template compilation source**, and **trusted locals**.

### EJS: escaped and unescaped output

```ejs
<!-- Escaped output per EJS mechanism: -->
<p><%= customerName %></p>

<!-- Raw/unescaped output: needs review if customerName is untrusted. -->
<p><%- customerName %></p>
```

In EJS, `<%=` generally produces escaped output and `<%-` produces unescaped output. Still, **HTML escaping is insufficient for every nested context**, such as data placed inside JavaScript source or dangerous URL schemes.

### Compile source and file includes

```js
// Anti-pattern when rawUserBody is API input:
const html = ejs.render(rawUserBody, internalData);
```

When a raw string is compiled as an EJS template, review it as **untrusted code/template source**. For `include`, template names and loader roots must belong to an allowlist; do not let query strings pick arbitrary paths.

### Pug: context-dependent interpolation/raw HTML

```pug
p= displayName
//- Inspect raw HTML rendering lines closely:
p!= displayName
```

Pug has escaped/unescaped interpolation syntaxes. Reviewers should check not only the marker, but also **source taint and output context**. A code-owned Pug template file does not inherently suffer SSTI if it only renders untrusted data in properly escaped slots; however, a source string compiled from a request is a different dangerous path.

## 17. Java/Thymeleaf: `th:text` and `th:utext`

In Spring MVC/Thymeleaf applications, how a model value is interpreted is a direct review point:

```html
<!-- Plain text content; Thymeleaf escapes for HTML. -->
<span th:text="${customerName}">Placeholder</span>

<!-- Unescaped content: review if customerName is user-supplied. -->
<span th:utext="${customerName}">Placeholder</span>
```

`th:text` and `th:utext` illustrate the **escaped text vs. unescaped text** distinction. Expressions in attributes belong to **trusted template source**. Do not let users directly configure template expressions or choose arbitrary fragments/paths.

### Questions to ask

1. Do model fields taken from requests or DB contain **plain user text**?
2. Is `th:utext` used for plain text without a sanitizer?
3. Is there dynamic template/fragment selection from a raw client string?
4. Is there Thymeleaf inlining/expression preprocessing causing a value to be re-parsed as an expression?
5. Does the template resolver restrict prefixes/suffixes, namespaces, file access, and template IDs?
6. Does rendered HTML place input-derived URLs/JS/CSS into nested contexts?

### Do not confuse template attributes with untrusted data

A trusted template using `th:if` or `th:each` is not expression injection just because it contains expressions. Bugs occur when **the expression/template source is controlled by an untrusted source** or values are output in the wrong context.

## 18. FreeMarker/Velocity: expression evaluation and trusted loaders

FreeMarker and Velocity commonly appear in Java email templates, CMSs, or reporting. Both support expression access/helper integration; actual privileges depend on configuration.

### FreeMarker: escaping and explicit bypass

A FreeMarker template can be configured with an HTML output format + autoescaping; in that context, operations like `?no_esc` can send raw markup to output:

```ftl
<#-- Use when source/output format fits and value is plain text. -->
${customerName}

<#-- Needs review if value is untrusted/unsanitized. -->
${customerName?no_esc}
```

**Do not assume every `.ftl` is HTML-escaped by default across all apps.** Verify the FreeMarker version, output format, and `auto_escaping_policy`. Dynamic evaluation features, expressions, or `interpret` on untrusted data require separate review; output escaping does not stop source execution.

### Template loaders and object wrappers

When the engine can read class/object methods or invoke custom functions, reviewers must:

- Identify which object model is exposed to the template.
- Restrict template sources and include/import resolution.
- Avoid exposing arbitrary methods or privileged service clients when user-authored templates are supported.
- Use an appropriate engine version, object wrapper, and sandbox/secure resolver; also test resource exhaustion.
- Do not rely on an expression-token blacklist for isolation.

### Velocity

When reviewing Velocity, inspect dynamic `evaluate` on untrusted content, introspection/property access, tools placed in the context, and loader configuration. You do not need an OS/file read payload to conclude it warrants attention: **user-controlled source → privileged evaluator** is a security-relevant event.

## 19. Go: `html/template` differs from `text/template`

Go has two packages sharing template syntax but serving different purposes:

- `html/template` provides **contextual autoescaping** for HTML output, with specific rules and boundaries.
- `text/template` renders text using template syntax but **provides no HTML contextual autoescaping**.

### Code-owned HTML template source

```go
package example

import (
    "html/template"
    "io"
)

var profileTemplate = template.Must(
    template.New("profile").Parse("<p>{{.Name}}</p>"),
)

func RenderProfile(w io.Writer, name string) error {
    return profileTemplate.Execute(w, struct{
        Name string
    }{Name: name})
}
```

`html/template` is used with a **trusted literal** template, while `Name` is passed as text. For raw user HTML, a separate data contract and sanitizer are required.

### Escape bypass indicators

Go `html/template` has **typed safe-content wrappers** such as `template.HTML`, `template.JS`, `template.CSS`, and `template.URL`. Placing untrusted values into these types bypasses or alters context-specific protections.

```go
// Anti-pattern if htmlFromUser has not passed a trusted policy:
content := template.HTML(htmlFromUser)
```

Do not treat casting to `template.HTML` as a sanitizer. Use typed wrappers only when **source and content policies are guaranteed**; review helpers returning these types. For URL attributes, scheme/destination policy remains a separate step.

### Dynamic template compilation risk

```go
// Anti-pattern when rawUserTemplate is content from a request:
t, err := template.New("user").Parse(rawUserTemplate)
_ = t
_ = err
```

Even if `html/template` autoescapes final HTML, parsing untrusted template source grants users the ability to use the template language. Impact depends on template funcs, data objects, and sandbox/process permissions.

## 20. React and Vue: escaped binding does not make every sink safe

Frontend frameworks usually render variables in text interpolation as escaped text. However, many apps also include **raw HTML insertion** paths for rich text/editors.

### React: text binding and raw HTML

```jsx
function Profile({ displayName }) {
  return <p>{displayName}</p>;
}
```

In a **text context**, React treats input as text. However:

```jsx
function UnsafeProfile({ displayName }) {
  return <p dangerouslySetInnerHTML={{ __html: displayName }} />;
}
```

`dangerouslySetInnerHTML` lets HTML source enter the DOM; if `displayName` is plain user text, this is an escape bypass. For permitted rich HTML, a proper sanitizer policy is needed and data must not be mutated after sanitization.

### Vue: interpolation and `v-html`

```vue
<template>
  <p>{{ displayName }}</p>
  <!-- Review closely if displayName is untrusted text. -->
  <p v-html="displayName"></p>
</template>
```

Vue text interpolation differs from `v-html` raw HTML. Do not rely on “Vue escapes by default” to declare `v-html` safe. Even if a component takes a prop named `trustedHtml`, the reviewer must still verify **who supplies the prop and its sanitization**.

### Many frameworks have separate nested sinks

Text binding can be safe while `href={userProvidedUrl}` or `:href="userProvidedUrl"` still needs a **URL policy**. Do not check only HTML escaping when an attacker can choose schemes/destinations; on server-side fetches, SSRF/egress policies are also needed.

## 21. Angular and Svelte: sanitizer bypasses and raw HTML directives

### Angular

Angular templates have escaping/sanitization for many bindings, yet APIs like `DomSanitizer.bypassSecurityTrustHtml` must be treated as **switches promoting data into a trusted context**, not sanitizers.

```ts
// Anti-pattern: trusting a raw user string without a safe policy.
this.preview = this.sanitizer.bypassSecurityTrustHtml(userHtml);
```

When binding to `[innerHTML]`, Angular may sanitize HTML values depending on framework version/context. Still, reviewers must check:

1. Was the value **trust-bypassed** earlier?
2. Does sanitization match rich HTML needs, URL schemes, and custom elements?
3. Is there a custom renderer or native DOM `innerHTML` bypassing the framework?
4. Is there dynamic template/expression compilation outside standard data bindings?

**Do not treat `bypassSecurityTrustHtml` as an HTML cleaning function.** The method name indicates the application is **declaring the data trusted** for an HTML context.

### Svelte

Svelte text interpolation normally escapes data; raw HTML directives require review:

```svelte
<p>{displayName}</p>

<!-- Needs a sanitizer if richHtml has an untrusted source. -->
<div>{@html richHtml}</div>
```

`{@html}` inserts HTML into the DOM; if the field is plain text, avoid it. If the HTML is sanitized, verify **the policy and integrity across transformations**.

### Client-side template injection

Letting users author arbitrary component templates/expressions for runtime compilation is a different issue from ordinary text rendering. Do not use eval/codegen or runtime template compilers on CMS content without explicit sandbox, capability, and content policies.

## 22. Autoescaping has limits: the template parser runs before HTML output encoding

A common misconception is **“autoescape is enabled, so SSTI is impossible.”** In reality:

```text
Template source
   ↓ parser/compile
Template expressions/helpers evaluated
   ↓ result values
HTML contextual escaping
   ↓
HTML source to browser
```

If input is used as **template source**, syntax evaluation happens **before** HTML output is escaped. Autoescape may stop some markup from appearing in the browser, but **does not undo server-side side effects or expression evaluation**.

### Conversely: not every template source near user input is SSTI

```python
env.from_string("<p>{{ name }}</p>").render(name=user_value)
```

With a literal template source owned by code, `user_value` is in a data position. In contrast:

```python
env.from_string("<p>" + user_value + "</p>").render()
```

User value becomes part of the source before parsing; even with autoescaping on, the source/data boundary is broken.

### Dedicated autoescape checklist

1. Is it enabled for the right **template extensions and output formats**?
2. Does the template nest JavaScript, URLs, CSS, HTML attributes, or raw HTML directives?
3. Are there `safe`/`raw`/`no_esc`/`utext`/`SafeString` bypasses?
4. Do custom filters return values marked safe without a sanitizer?
5. Is an already-escaped DB value serialized, causing **double encoding**?
6. Do post-sanitizer transformations cause **mutated XSS (mXSS)** or introduce new markup?

## 23. HTML context differs from JavaScript, CSS, and URL contexts

A template can escape text properly yet fail when data is used in **another context**.

### HTML text

```jinja2
<p>{{ customer_name }}</p>
```

### HTML attribute

```jinja2
<input value="{{ customer_name }}">
```

Use **quoted attributes** and appropriate escaping. Do not put untrusted values into unquoted attributes assuming text-escaping suffices.

### JavaScript source inside `<script>`

```html
<script>
  // Anti-pattern if userName is raw-interpolated into JavaScript source.
  // const userName = '...raw user text...';
</script>
```

An HTML encoder is not a JS string encoder, and `JSON.stringify` embedded directly inside HTML `<script>` still has HTML parser boundaries (such as closing script delimiters). **Prefer JSON APIs, data attributes read as text, or client-side DOM-safe APIs** over source string interpolation.

### URLs inside `href`/`src`

```jsx
<a href={profileUrl}>Profile</a>
```

Even when the framework handles attribute syntax, user-controlled `profileUrl` still needs **protocol, host/origin, navigation, and redirect policies** per requirements. HTML escaping does not turn a dangerous scheme into an allowed destination.

### CSS

Values placed into `style` or CSS source have their own CSS grammar. For a user-selected color/state, prefer an enum like `NORMAL/WARNING/SUCCESS` mapped to **trusted CSS literals**, rather than accepting arbitrary CSS declaration strings.

## 24. Rich HTML: sanitizers must have clear provenance and bounds

A CMS may let users edit rich text with `<p>`, `<strong>`, and links. Thus “escape all HTML” breaks the feature, while “render raw HTML” creates XSS.

### Content classification

| Content kind | Contract | Rendering |
| --- | --- | --- |
| PlainText | Every character is data | HTML text escape or DOM `textContent` |
| Markdown | Controlled Markdown syntax | Markdown parser → HTML sanitizer → safe HTML sink |
| SanitizedHtml | HTML fragments per allowlist/version | Reviewed safe HTML sink, no post-sanitizer mutation |
| TrustedTemplateSource | Source authored by code/appropriately privileged admin | Compile/render in configured environment |
| UntrustedTemplateText | Text containing template-looking symbols | Render as **data**; never compile |

### Markdown pipeline

```text
Untrusted Markdown
    → Markdown renderer
    → HTML sanitizer with tag/attribute/URL policy
    → HTML sink
```

If you sanitize **raw Markdown text before the renderer generates HTML**, the sanitizer never sees the final markup. If the sanitizer runs properly yet a subsequent plugin creates new raw HTML/links, the guarantee can be broken again.

### The risk of treating “safe” as a portable label

`SanitizedHtml` is meaningful only for a **specific sanitizer policy, output context, and point in time**. It must not be treated as `SafeJs`, `SafeCss`, or a safe URL. A value sanitized into an HTML fragment grants no permission to invoke a template engine or tool helper.

## 25. Dynamic includes, extends, partials, and template names

Raw template source is not the only thing to check. Template engines commonly support:

```text
include "header.html"
extends "layout.html"
partial "accountCard"
loadTemplate(templateName)
```

If `templateName` or a fragment name comes from user input, **arbitrary template selection**, path traversal, or selecting another privileged template can occur. Impact also depends on loader implementation, namespaces, and permissions.

### Anti-pattern

```python
# Do not use raw query arguments as template filenames.
name = request.args["view"]
return env.get_template(name).render(context)
```

### Safe pattern: map business keys

```python
TEMPLATE_NAMES = {
    "SUMMARY": "reports/summary.html",
    "DETAIL": "reports/detail.html",
}

def render_report(env, requested_key: str, data: dict) -> str:
    template_name = TEMPLATE_NAMES.get(requested_key)
    if template_name is None:
        raise ValueError("TEMPLATE_NOT_ALLOWED")
    return env.get_template(template_name).render(**data)
```

### Additional checks the reviewer must verify

1. Can the loader open paths outside the trusted template directory?
2. Can symlinks, path canonicalization, relative/absolute paths, or Unicode normalization bypass the mapping?
3. Is the template name decoded once before validation and again afterward?
4. Which templates can invoke **privileged helpers or access sensitive context**?
5. Can users create/write files inside the loader root?
6. Are dynamic includes built from database/imported values?
7. Is there a fallback “if template name does not exist, compile raw input”?

**Do not treat `get_template` as unconditionally safe**: if callers can place new templates into the loader root or choose arbitrary file paths, the trust boundary can still break. Review **write permissions on template files** as well.

## 26. Translation strings and localization can also become template source

A multi-language system might fetch strings from a translation service:

```json
{
  "subject": "Your order",
  "body": "Hello {name}, your order has been confirmed."
}
```

With a safe formatter, translators only edit **message templates in a constrained grammar**, and variables are passed as data. However, if the application feeds `body` into a full-featured template engine with privileged helpers/objects, translators or anyone controlling translation data effectively receive template-source execution rights.

### When reviewing i18n

- Are translation strings in a code-reviewed repository or in a database/CMS with many editors?
- Is ICU MessageFormat/placeholder grammar allowed, or a **full engine expression language**?
- Can raw HTML, links, or scripts be injected via translations?
- Are placeholder values **escaped for the final output context**?
- Is there a fallback language path using an unescaped/raw template?
- If the same translation string is used for an email subject and an HTML body, are **header encoding and HTML encoding** distinguished?
- Do logs/traces record raw strings causing spoofing or leaked values?

**Valid case:** an authorized translator edits text/placeholders in a restricted formatter. **Dangerous case:** a low-provenance string becomes template code in a high-privilege process without policy/sandboxing.

## 27. Context objects and helpers: reducing template environment privileges

Even when only a few templates are customizable, **objects and helpers exposed in context** determine the blast radius if template expressions are evaluated.

### Context anti-pattern

```python
# No need to pass entire service containers/ORMs/sessions into render context.
context = {
    "current_user": current_user,
    "db_session": db_session,
    "filesystem": filesystem_service,
    "admin_client": admin_service_client,
}
```

Many template engines allow property/method access. If template source is untrusted, a context containing privileged objects raises risk substantially. Even with trusted sources, passing broad objects makes code reviews harder to reason about regarding data exposure.

### Minimal context DTO

```python
context = {
    "display_name": authorized_user.display_name,
    "order_total_text": formatted_total,
    "support_url": approved_support_url,
}
```

Where:

- `authorized_user` has been looked up for the authorized principal/tenant.
- `display_name` remains plain text and must be escaped when rendered to HTML.
- `formatted_total` is text produced by a trusted-source formatter.
- `approved_support_url` has passed URL scheme/origin policy.

### Helpers should genuinely be “low-privilege”

A helper formatting dates or currency can be reasonable. A helper taking arbitrary template input and querying DBs, reading files, or fetching URLs must be reviewed for **operation authorization and network/file privileges**. Sandboxing template source can fail if helpers expose capabilities escaping the sandbox.

## 28. Error handling, previews, and “fallback to unsafe”

Many dangerous paths sit inside **error or preview** branches, rather than the main page:

```text
Normal render fails
    → fallback renderer
    → disable autoescape / compile raw text
    → user content becomes template source or HTML
```

### Common warning signs

- “If the template errors, call `render_template_string(rawMessage)` to display it.”
- Preview mode disables the sanitizer to preserve layout.
- Fallback email template calls `|safe` on user HTML.
- Debug endpoint lets callers pick template source/methods.
- Error page renders raw exceptions or query text via `innerHTML`.
- Migration from engine A to B includes a compatibility path with weaker escaping policy.

### Fail-closed principle

When template compilation/rendering or sanitization fails, the system should **return a safe error or fall back to a trusted literal template**, never re-parse user text as source or disable escaping. With job queues, failures must not drop authorization/tenant policies on retry.

### Do not test only HTTP status

A preview endpoint might return `500` after having **already sent an email, read a file, invoked a helper, or published an event** before failing. Negative tests must inspect **side effects, process permissions, and logs**, not just the response code.

## 29. Example analysis: a PR with bugs at three boundaries

Consider a pseudo-application accepting a `displayName` and a `layout` key:

```python
# Anti-pattern: for analysis only, do not deploy.
def render_profile(request_data, env):
    layout = request_data["layout"]
    name = request_data["displayName"]
    template_name = "profiles/" + layout + ".html"
    template = env.get_template(template_name)
    return template.render(name=Markup(name))
```

### First risk: template path selection

`layout` is caller-controlled and concatenated into the template name. Even if the Jinja loader restricts traversal, the user can still select **another template within the loader namespace** they are not authorized to pick. This is an **authorization/template selection policy** issue, not just path traversal.

**Fix:** use a `layout` enum mapped to a trusted list of files.

### Second risk: Markup bypass

`Markup(name)` declares `name` to be trusted HTML, even though it originated from the request. If the template puts `name` into HTML text, output can become markup. This is primarily **HTML injection/XSS**.

**Fix:** pass plain text `name`; let the template autoescape at render time, or use a proper sanitizer policy if rich HTML is required.

### Third risk: bypassed business authorization

Even after both fixes, `layout` or the user profile may still belong to another tenant if the object lookup is not tied to principal/tenant. **Template safety does not replace object-level authorization.**

### Authorization-aware fix

```python
TEMPLATE_BY_LAYOUT = {
    "COMPACT": "profiles/compact.html",
    "FULL": "profiles/full.html",
}

def render_profile_safe(request_data, env, principal, repository):
    layout = request_data.get("layout")
    if layout not in TEMPLATE_BY_LAYOUT:
        raise ValueError("INVALID_LAYOUT")
    profile = repository.find_profile_for_principal(principal)
    if profile is None:
        raise PermissionError("PROFILE_NOT_ALLOWED")
    template = env.get_template(TEMPLATE_BY_LAYOUT[layout])
    return template.render(name=profile.display_name)
```

This is **service-layer pseudocode**: real `principal` and repository authorization must be implemented. `profile.display_name` may still hold user-entered data, yet it stays in a **data position**.

## 30. Good review comments: state the data path and invariant

A quality comment does not just say “XSS on this line” or “SSTI is dangerous”. Specify **proven conditions and impact**.

### Sample review comment for template-source injection

> `request.body.previewTemplate` is passed directly to `env.from_string(...)`. This is an untrusted data path entering the **template source parser**, not data binding. Post-render autoescaping does not prevent the engine from evaluating expressions. Replace with an allowlisted template ID and pass user content via the `preview_text` variable. Add a test proving the literal string `{{ 2 + 3 }}` is not evaluated, and verify helper/process privileges.

### Sample review comment for HTML escape bypass

> `customerNote` is plain text from the order, yet the template uses `|safe`. This can create **unintended HTML markup** when rendered in a browser/email preview. Remove `|safe` for plain text, or define a `SanitizedHtml` field with an explicit sanitizer policy if rich HTML is required. Add an E2E test checking DOM text and that no tags are created from input.

### Sample review comment when evidence is insufficient

> There is a call to `get_template(name)` with a non-literal argument. It is not yet established whether `name` comes from a trusted enum or raw request data. Trace call sites and inspect the loader namespace before assessing out-of-scope template selection risk.

**Do not inflate severity from a search hit alone.** Base conclusions on source-to-sink evidence, controllability, engine privileges, whether the product supports user-authored templates, and existing controls.

## 31. Testing SSTI with benign expressions: proving data is not evaluated

You do not need to attempt reading system files or running commands to test the **data vs. template source** boundary. A string resembling template syntax that performs only a harmless computation suffices to prove output behavior on a data-binding path.

### Python/Jinja2 unit test

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ user_text }}</p>")  # Trusted source.

def render_user_text(text: str) -> str:
    return template.render(user_text=text)

def test_template_looking_text_remains_data():
    value = "{{ 2 + 3 }}"
    html = render_user_text(value)
    assert "<p>{{ 2 + 3 }}</p>" == html
    assert "<p>5</p>" != html

def test_markup_is_escaped():
    value = "A&B <strong>Lan</strong>"
    html = render_user_text(value)
    assert "&amp;" in html
    assert "&lt;strong&gt;" in html
    assert "<strong>" not in html
```

**What the test proves:** data is bound into a literal template source, and Jinja2 autoescapes HTML text in this fixture.

**What it does not prove:** that all templates in use are safe, no other component renders raw HTML, the service exposes no privileged helpers, and final browser DOM is unmutated after rendering. Integration/E2E tests are needed for remaining paths.

### Do not run “probe expressions” in production

Expression evaluation testing must run in an **authorized lab/staging environment**. On an unfamiliar engine/loader, even seemingly harmless expressions can trigger unexpected behavior. Prefer **code review + tests on fixed trusted template paths**.

## 32. Testing output escaping with Handlebars and the DOM

A renderer test can prove double vs. triple braces differ, yet **the final DOM** determines whether unintended markup exists.

### Node.js test

```js
import assert from "node:assert/strict";
import test from "node:test";
import Handlebars from "handlebars";

test("double braces keep input as escaped HTML text", () => {
  const trustedTemplate = Handlebars.compile("<p>{{name}}</p>");
  const name = 'A&B <strong>Lan</strong>';
  const html = trustedTemplate({ name });

  assert.equal(
    html,
    "<p>A&amp;B &lt;strong&gt;Lan&lt;/strong&gt;</p>"
  );
});

test("triple braces create raw markup: needs review", () => {
  const template = Handlebars.compile("<p>{{{name}}}</p>");
  const html = template({ name: "<strong>Lan</strong>" });

  assert.ok(html.includes("<strong>Lan</strong>"));
  // Do not treat this as a PASSING security test for plain text.
});
```

The second test **exposes bypass behavior** and must not be interpreted as a guardrail. A real CI security test should **fail** when plain-text fields reach triple-brace source, or use a fixture proving the sanitizer policy is satisfied.

### Check custom helpers as well

A helper might return `SafeString` or concatenate HTML fragments and get called from a template. Add tests for **helper output from untrusted values**, not just template files; compare HTML source with the final rendered DOM.

## 33. Browser E2E: catching stored XSS after template render

A value can be saved in the DB, passed via JSON API, rendered in a server template, and then hydrated/re-rendered by the frontend. Server unit tests cannot see **DOM mutation after hydration**.

### Illustrative Playwright test

```ts
import { test, expect } from "@playwright/test";

test("plain text remains text after reload", async ({ page }) => {
  await page.goto("http://127.0.0.1:4173/profile-test");
  const text = "A&B <strong>Lan</strong>";

  await page.locator("#display-name").fill(text);
  await page.locator("#save").click();
  await expect(page.locator("#save-status")).toHaveText("Saved");

  await page.reload();
  const profile = page.locator("#profile-name");
  await expect(profile).toHaveText(text);
  await expect(profile.locator("strong")).toHaveCount(0);
});
```

This is a **fixture-based illustration**: URLs and element IDs must exist in the test application. If the official content is rich HTML, the expected DOM differs: the sanitizer must keep allowed tags while stripping elements/attributes outside policy. Do not use payloads that exfiltrate tokens or send data externally to prove XSS.

### Additional assertions based on threat model

- No new DOM elements/event handlers created by plain text.
- No network/tool/file side effects beyond test baseline.
- HTML from Markdown/rich editors still complies with sanitizer after rendering.
- Content renders safely across SSR and post-client hydration.
- Final `href`/`src` attributes belong to approved URL schemes/origins.
- Values in JSON/DB remain **plain logical data**, not prematurely HTML-escaped.

## 34. Negative tests: compile sinks, unknown template IDs, and fail closed

Some tests only need a fake engine/repository to prove code **does not call compile** with untrusted source:

```js
import assert from "node:assert/strict";
import test from "node:test";

const TEMPLATE_MAP = Object.freeze({
  CONFIRMATION: "emails/confirmation.html",
  RECEIPT: "emails/receipt.html",
});

function renderNotification(engine, key, data) {
  if (!Object.hasOwn(TEMPLATE_MAP, key)) {
    throw new Error("TEMPLATE_NOT_ALLOWED");
  }
  return engine.renderTrustedFile(TEMPLATE_MAP[key], data);
}

test("reject out-of-list keys without calling template engine", () => {
  const calls = [];
  const engine = {
    renderTrustedFile: (...args) => calls.push(args),
  };
  for (const key of [
    "admin-console", "../other.html", "unknown", "",
  ]) {
    assert.throws(
      () => renderNotification(engine, key, { name: "Lan" }),
      /TEMPLATE_NOT_ALLOWED/
    );
  }
  assert.equal(calls.length, 0);
});

test("valid key picks only trusted file", () => {
  const calls = [];
  const engine = {
    renderTrustedFile: (name, data) => calls.push({ name, data }),
  };
  renderNotification(engine, "CONFIRMATION", { name: "Lan" });
  assert.deepEqual(calls, [{
    name: "emails/confirmation.html",
    data: { name: "Lan" },
  }]);
});
```

### Do not stop at unit spies

A fake engine does not prove the real template loader enforces root containment or proper filesystem permissions. You need integration tests **with the real loader against a fixture directory**, verifying no file/template outside the allowlist/loader root is opened.

### Fail-closed test

```text
Given: template loader reports a missing template.
When: renderNotification is called.
Then: do not compile raw user data as fallback,
      do not disable escaping for a "temporary" render,
      do not send partial emails or publish events,
      return a stable error code and log redacted metadata.
```

An HTTP `500` result may validly be an availability failure, yet there must be no **privileged side effects** from fallbacks or retries.

## 35. Static analysis and automated rules: finding paths to review

**SAST/taint analysis** helps locate untrusted data reaching compile/raw HTML sinks. However, a simple grep or rule rarely understands **provenance, permissions, and output context**; it is a tool for producing a candidate list for human confirmation.

### Valuable rule categories

| Rule type | Source | Sink/behavior |
| --- | --- | --- |
| SSTI | HTTP/queue/CMS user-authored text | Runtime template source compile |
| Stored SSTI | User-writable DB field | Worker/notification template compiler |
| Template selection | Raw request/CMS field | get/load template path/name |
| XSS | Untrusted plain text | Raw HTML/DOM sink, escaping bypass |
| Untrusted content marked safe | User/third-party input | `SafeString`/`Markup`/`mark_safe`/`template.HTML` |
| Dangerous helpers | User-authored source | Template environment with file/DB/network helpers |
| Fallback path | Parser/sanitizer error | Lenient render/disable escape/compile raw text |

### Example of a very narrow Semgrep-style rule

```yaml
rules:
  - id: flask-request-into-render-template-string-direct
    languages: [python]
    severity: WARNING
    message: "Review template source tainted by request."
    patterns:
      - pattern: render_template_string(request.args[$KEY])
```

This is only an **illustrative rule for a direct one-hop source**, missing intermediate variables, aliases, request JSON, database fields, wrappers, or calls to `Environment.from_string`. Before using in CI, validate rules against the **real Semgrep version and syntax**, add proper **taint-mode**, test fixtures, and manage false positives.

### Why not use regex to scan all inputs as “SQL/template dangerous”?

A string containing `{{` or `<` might just be article content. Calling a sanitizer helper does not prove output is safe; a `from_string` on a trusted constant is not SSTI. **You must trace both source trust and sink semantics.**

### Sensible steps for integrating SAST

1. Inventory template engines, versions, wrappers, and loader configurations.
2. Author high-confidence rules for **direct taint-to-compile** and raw HTML bypasses.
3. Add important codebase-specific wrappers/indirect flows.
4. Attach rule owners, CWEs where appropriate, remediation guidance, and tests.
5. Have triagers confirm **reachability, data provenance, and permissions**.
6. Never treat “0 SAST findings” as proof of no SSTI/XSS.
7. When a new issue is discovered, add a rule or regression test targeting the **root cause**.

## 36. Code review/test matrix for detecting unsafe templates

Each row is a **path to evaluate**, not a “payload that must crash the server”. Expectations depend on content kind, caller, and output sink.

| Data path/behavior | Signal to look for | Expected invariant |
| --- | --- | --- |
| HTTP body → template source | `from_string(rawBody)` | User text not compiled as source |
| Query parameter → template source | `render_template_string(...)` | Fixed template source or engineered sandbox policy |
| CMS text → background renderer | Dynamic compile from DB | Stored plain text never promoted to template code |
| Queue event → template renderer | Internal message carries template | Explicit producer authority, source not inherently trusted |
| Translation string → expression engine | Uses full template language | Grammar/authoring permissions restricted |
| User input → template name | `get_template(input)` | Enum → trusted filename mapping |
| User input → partial/include | Dynamic partial selection | Selects trusted fragments only |
| User-writable template directory | Loader can read user-created files | Loader root and write permissions isolated |
| Template inheritance | User can choose extends target | Target allowlisted |
| Jinja2 plain text | `{{ value }}` | Context-appropriate escaping |
| Jinja2 safe filter | `{{ value|safe }}` | No bypass for untrusted plain text |
| Jinja2 custom Markup | `Markup(raw)` | Only trusted/sanitized HTML per policy |
| Django safe filter | `{{ value|safe }}` | No raw untrusted markup |
| Django `mark_safe` | Markup from raw concat | Use proper escaping/sanitizer |
| Django autoescape off | Disabled block | Justified, data still safe at sink |
| Twig raw | `{{ value|raw }}` | SanitizedHtml provenance if raw |
| Twig autoescape disabled | Config/block | Not expanded onto untrusted data |
| Handlebars double braces | `{{value}}` | Appropriate HTML output escaping |
| Handlebars triple braces | `{{{value}}}` | Not used for plain text |
| Handlebars SafeString | Helper marks safe | Does not wrap raw user input |
| EJS escaped | `<%= value %>` | Keeps text as data |
| EJS raw | `<%- value %>` | Rich HTML sanitizer policy present |
| Pug raw interpolation | `!= value` | Justified and sanitized |
| Thymeleaf escaped | `th:text` | Plain text escaped |
| Thymeleaf unescaped | `th:utext` | Does not accept plain user HTML |
| FreeMarker output | Output format/autoescape | Config compatible with HTML context |
| FreeMarker no-escape | `?no_esc` | Does not bypass untrusted text |
| Velocity dynamic eval | Evaluate string from data | Untrusted data does not become source |
| Go html/template | `Execute(data)` | Trusted source, contextual escape |
| Go text/template → HTML | No HTML escaping | Choose `html/template` or encode properly |
| Go safe typed wrapper | `template.HTML(raw)` | Do not cast raw input as trusted |
| React JSX text | `{value}` | Does not create markup |
| React raw HTML | `dangerouslySetInnerHTML` | Policy-backed SanitizedHtml |
| Vue interpolation | `{{ value }}` | Text interpolation |
| Vue v-html | `v-html` | Not raw plain text |
| Angular bypass | `bypassSecurityTrustHtml` | Do not treat this API as a sanitizer |
| Angular [innerHTML] | Raw rich HTML binding | Inspect framework sanitizer/bypass |
| Svelte text | `{value}` | Proper text binding |
| Svelte raw HTML | `{@html value}` | Sanitizer policy |
| HTML script context | JSON bootstrapped in script | HTML-script-safe serializer or JSON API |
| URL attribute | User-supplied `href` | Scheme/origin policy beyond HTML escaping |
| CSS style | Raw `style` string | Property/value allowlists |
| Markdown → HTML | Sanitizer before renderer | Sanitize final HTML before sink |
| Rich HTML transform | Plugin adds markup after sanitizer | No out-of-policy mutation |
| Template helper | Helper has DB/file/network access | Capability/operation authorization |
| Error fallback | Compile raw on exception | Fail closed, do not escalate privileges |
| Template preview | Admin-only helper exposed publicly | Function-level authorization |
| Cross-tenant render | Template name and object ID both valid | Object/tenant authorization still holds |
| Debug output | Raw exception/log message in HTML | Text binding, redaction |
| CSP enabled | Team skips escaping due to CSP | CSP is defense in depth, does not replace encoding |
| Dependency upgrade | Escape behavior differs by version | Regression tests on real runtime |
| URL/path decoding | Template name normalized after check | Check canonical target before use |
| Async workflow | Render retried event/from DLQ | Consumer schema/authz and idempotency |

### Three distinct measurements

**Source/data separation:** template source is code-owned, values are not compiled; test with harmless canary expressions and call graphs.

**Output sink safety:** HTML/DOM has no out-of-policy markup; test browser DOM, sanitizer output, and actual URL destinations.

**Authorization/resource scope:** template helpers and loaders do not read/write unauthorized resources; test object/tenant fixtures and side effects.

**Do not use a single shared expected status.** A note containing `{{ 2 + 3 }}` may be completely valid text that must render literally as data; an out-of-enum template ID should be rejected. The core bug is **wrong interpreter role**, not that specific characters are inherently dangerous.

## 37. Review scenarios: from signal to evidence-backed conclusion

### Scenario A — Flask preview compiles request string

A controller receives `body.template` from a customer and calls `render_template_string` to build a preview. HTML autoescape is enabled.

**Analysis:** This is a **user-controlled template source → server-side evaluator** path, even though output is escaped. Fix with a trusted preview template taking a `preview_text` variable; if user-defined templates are a core feature, dedicated policy/sandboxing is needed. Unit test with a harmless canary expression and inspect helper capabilities.

### Scenario B — Fixed Jinja2 template, value contains `{{ }}`

`env.from_string("<p>{{ name }}</p>")` receives a code-owned literal source; `name` is an API string containing `{{ 2 + 3 }}`.

**Analysis:** Do not conclude SSTI just because `{{ }}` appears in data. Test that the engine **does not evaluate `name`'s content**, and that HTML escaping matches the output context. In this example, template source is hardcoded.

### Scenario C — User bio marked `|safe`

A Jinja2 app has autoescape enabled; a developer added `|safe` because usernames containing `&` displayed incorrectly.

**Analysis:** Root cause may be **premature encoding/double encoding** or misunderstood data representation, not a need to disable autoescape. For plain bios, remove `|safe`, store logical values, and escape on render. Test browser DOM after reload.

### Scenario D — Django admin uses `mark_safe` on a label

An admin list display helper concatenates a user-supplied name into HTML and calls `mark_safe`.

**Analysis:** `mark_safe` is a promise of safe HTML, not a string sanitizer. Use `format_html` with a trusted markup literal and escaped values; test the admin page with fake data containing markup-looking text.

### Scenario E — Handlebars uses triple braces

A template renders `{{{comment}}}` because the UI wanted to preserve line breaks in comments.

**Analysis:** Preserving line breaks in plain text does not require raw HTML. Use double braces with CSS `white-space: pre-wrap` or an appropriate text-node renderer. Triple braces enable HTML injection; test the DOM to verify no elements are created from comments.

### Scenario F — Angular calls bypass to stop the sanitizer stripping tags

A component passes CMS HTML into `bypassSecurityTrustHtml` and binds `[innerHTML]`, yet the CMS has a contributor role who is not a trusted source administrator.

**Analysis:** Bypass promoted the data into trusted HTML. Identify content ownership, sanitizer policy, and DOM sinks. Never use bypass APIs as a “sanitizer bug fix”.

### Scenario G — React text binding yet arbitrary link

`<p>{displayName}</p>` is safe in a text context, yet the component also renders `<a href={profileUrl}>` with user-controlled `profileUrl`.

**Analysis:** No SSTI/XSS in text binding, yet URLs have distinct **scheme/destination semantics**. Use a URL parser and allowlist policy; HTML escaping does not replace URL authorization.

### Scenario H — Twig `|raw` in email

An email service renders `customer_note|raw`; the source event comes from an internal service over mTLS.

**Analysis:** mTLS authenticates the peer, not end-user text as trusted HTML. Keep the note as plain text, remove raw, or use a sanitizer if rich HTML is required. Test the email HTML preview.

### Scenario I — Loader selects template by `?view=...`

A controller concatenates a raw query parameter into `reports/{view}.html` and invokes the loader. No compile-from-string is present.

**Analysis:** This is a **template selection/path policy risk** that can pick unauthorized templates even when the loader blocks traversal. Use an enum→trusted mapping; test out-of-allowlist names and loader permissions.

### Scenario J — Template helper holds a DB admin client

A system allows editors to write limited templates, yet the context supplies the entire service container containing DB admin and filesystem clients.

**Analysis:** Template source can evaluate helpers or object methods with overly broad privileges. Pass a **plain DTO**, shrink the helper set, enforce real sandboxing, isolate a low-privilege worker, and test for no out-of-policy file/network/DB side effects.

### Scenario K — Markdown sanitized before rendering

A CMS runs a regex/sanitizer on raw Markdown text, and then a Markdown renderer produces HTML inserted via `innerHTML`.

**Analysis:** The sanitizer never saw the final HTML. You need **Markdown parse → HTML sanitizer → safe HTML sink** with no post-sanitize markup mutation; test the final DOM.

### Scenario L — AI-generated template

An LLM generates HTML/template code for an email; a worker compiles the output in a template engine with custom helpers.

**Analysis:** Model output is data of untrusted provenance, even if schema-valid JSON. Never auto-compile unrestricted source; prefer trusted templates + structured content fields. If user-generated templates are required, apply authoring permissions/sandboxing and policies.

### Scenario M — User-supplied string via database

A user saves `messageBody` in the DB; a day later, a worker reads the record and runs `Template(messageBody)`.

**Analysis:** This is a **second-order template injection surface**. Initial input may be valid while downstream elevates content into source. Fix at the **worker sink** and data contract; do not “SQL-sanitize” on save.

### Scenario N — Test checks only that `alert()` does not fire

An HTML injection test checks that no popup appears and concludes safety.

**Analysis:** Scripts do not need popups to cause side effects. Use browser DOM/event spies in fixtures, test markup policies, navigation, and network calls; avoid payloads that exfiltrate real data.

### Scenario O — Localized string becomes template code

Translations are edited on an internal dashboard; the app passes translation text into a full template evaluator to support `{name}` variables.

**Analysis:** Translation edit permissions became template coding permissions. Use a narrow message-formatter grammar, placeholders as data, and separate publish/review rights. Test that translators cannot invoke unintended helpers.

### Scenario P — Autoescape enabled only for `.html` files

A service uses custom `.email` extensions; the Jinja environment enables autoescaping by suffix without including that extension, while outputting HTML emails.

**Analysis:** The feature renders HTML yet the autoescape policy may not apply. Configure explicit template output formats/autoescaping and test with **actual template filenames**, not just unit tests on `.html` templates.

### Scenario Q — Fallback compiles raw text when template is missing

When a template ID is missing from the loader, code tries `from_string(request.body)` so preview stays working.

**Analysis:** A resource lookup failure opened a path to untrusted source compilation. Return an error code or a trusted fallback literal; test fail-closed and no side effects on loader errors.

### Scenario R — Security filter declared as “safe HTML”

A helper builds HTML via string concatenation and returns `SafeString`. Unit tests only assert the string contains `<span>`.

**Analysis:** Values interpolated into markup might not be encoded. Test raw user text as data, use trusted markup + escaped values, and run browser DOM integration tests. `SafeString` is not a sanitizer.

### Scenario S — Template renderer has no bugs yet reads wrong tenant

A service renders a PDF using a trusted template, yet the data model is fetched by a raw client `orderId` without checking principal/tenant.

**Analysis:** This is an **object authorization failure**, not SSTI/XSS. Security reviews must assess **data context impact** before template rendering. Test two tenants with existing records and check DB/outbox state.

### Scenario T — Switching from Go `html/template` to `text/template`

A developer switches packages for convenience in HTML emails without updating tests.

**Analysis:** `text/template` provides no contextual HTML autoescaping. Review all data outputs, switch back to `html/template` for HTML or apply sink-appropriate encoders. Add HTML output regression tests.

### Scenario U — Runtime template engine upgraded

After an engine upgrade, helper resolution/escaping/sandbox defaults changed, yet the team only ran business-logic unit tests.

**Analysis:** Version changes call for **template security regressions**, checking loader permissions, safe wrappers, output encodings, rich HTML policy, and exposed helpers. Never infer security simply because layouts still render correctly.

### Scenario V — Reviewer searched only for the keyword `eval`

A static analyzer found no `eval` and reported no template execution. In reality there is a wrapper `mailComposer.compileSource(userText)`.

**Analysis:** Locate **runtime template engine sink APIs and wrappers**, building the source-to-sink flow. Never treat a clean scanner run as proof of no issues.

## 38. Prioritizing findings: reachability, privileges, and impact

Severity should not be based solely on a token like `|safe` or `from_string`. Analyze **how input reaches the sink** and **what the engine/helpers are privileged to do**.

| Question | Why it matters |
| --- | --- |
| Who controls the source? | Public user, contributor, admin, or deployed code only? |
| Is the source actually compiled? | It might only be stored and displayed as text |
| What capabilities does the engine have? | Expression/property/helper access; network/file/DB? |
| Is the sandbox genuinely isolated? | “Sandbox mode” does not replace process/container permission policy |
| Does output reach another user's browser? | Stored XSS differs from reflected display in a sandbox |
| Is there authentication/authorization? | Can ordinary users reach admin templates? |
| Is sensitive data in context? | Secrets/internal service objects must not be exposed |
| Are side effects proven? | Actual file/network/DB effects vs. theoretical possibility |
| What defense-in-depth exists? | How do CSP, Trusted Types, least privilege, monitoring, and sandboxing reduce/fail to reduce impact? |

### A finding documentation frame

```text
Finding ID: TEMPLATE-REVIEW-001
Source: request.body.preview
Transform: trim + DB save + queue read
Sink: EmailWorker.compileTemplateFromString
Trust: end-user-controlled plain text
Output: HTML email + browser preview
Security issue: data controls template source
Actual impact: unverified; engine helper access under review
Recommended change: template ID allowlist + data binding
Test: canary expression as literal data; no helper/DB side effect
Owner: email-rendering team
```

Do not claim **remote code execution** merely from SSTI-looking syntax. If users are permitted to write template code with contracted privileges, the issue may pertain to **isolation, delegated permissions, or resource limits** rather than simply “remove the editor”. Classify according to actual privileges and threat model.

### Assessing confidence

**Confirmed:** proven path from untrusted source to parser/raw sink lacking required guards, or tests prove unauthorized behavior.

**Suspected:** risky API with unknown argument source, unverified dynamic template name, or safe HTML wrapper of unclear provenance.

**False positive/accepted by design:** source is purely a reviewed trusted literal, or user-defined templates operate inside a sandbox/approval/capability contract meeting requirements.

Record **unverified assumptions** clearly for the next reviewer to verify, never inflating severity by guessing framework internals.

## 39. Code review checklist — Find unsafe template

### A. Source, provenance, and template authorship

1. Do you know **who creates template source** and who has permission to modify it?
2. Have all untrusted text sources been identified: HTTP, queues, webhooks, DB, CMS, translations, and AI outputs?
3. Have you traced across **stored data, jobs, and services** for second-order template injection?
4. Are there dynamic `from_string`/`Template(raw)`/`render_template_string` calls or equivalent wrappers?
5. For every runtime compile sink, does the source belong to **trusted literals/repository/approved templates**?
6. If user-authored templates are an official feature, are there **threat model, sandbox, resource budgets, and author permissions**?
7. Is input prevented from selecting arbitrary parsers/expressions/helper languages?
8. Do you avoid confusing “data passed through JSON/DB/internal API” with “trusted template source”?
9. Have you verified whether source compilation/re-rendering occurs before or after sanitization?

### B. Template names, loaders, and file resolution

10. Can callers select `get_template`/`render`/`include`/`extends` paths via raw strings?
11. Is there an enum → **trusted template name mapping** instead of string concatenation?
12. Are loader roots, symlinks, relative paths, and directory write permissions controlled?
13. Do “privileged” templates sit in the same loader namespace as public templates?
14. Is the **decoded/canonical template name** checked before use?
15. Are fragments/partials and inheritance targets restricted by business operation?
16. If the loader reports a missing template, does it reject rather than compiling raw input as a fallback?

### C. Output escaping, rich text, and DOM

17. Do HTML templates enable **autoescaping for the right extensions/output contexts**?
18. Does code disable autoescape or use `|safe`, `|raw`, `?no_esc`, `mark_safe`, `th:utext`?
19. For each escape bypass, is there proof that **content is SanitizedHtml for a specific policy/context**?
20. Have custom helpers/filters returning `Markup`/`SafeString`/`template.HTML` been reviewed?
21. Is plain-text data stored in logical form rather than prematurely HTML-encoded?
22. Is rich-text Markdown processed via render → HTML sanitize → HTML sink?
23. Do any transformations/plugins generate HTML **after the sanitizer**?
24. Does browser DOM use `innerHTML`, `outerHTML`, `insertAdjacentHTML` with untrusted text?
25. Do React `dangerouslySetInnerHTML`, Vue `v-html`, Svelte `{@html}`, and Angular bypass calls have valid guards?
26. Are HTML attribute values quoted/escaped for context, avoiding unquoted interpolation?
27. Do `href`/`src` URLs enforce scheme/origin/host policies beyond HTML escaping?
28. Does JavaScript inside `<script>` use a JSON API or HTML-script-safe serialization instead of raw interpolation?
29. Do CSS values use typed properties/allowlists rather than arbitrary `style` source?
30. Do email bodies, subjects/headers, CSVs, and log outputs have separate encoding/quoting policies?
31. Are Content Security Policy/Trusted Types used as **defense in depth**, not replacements for safe sinks?

### D. Framework and extension capabilities

32. For Jinja2/Flask, have `render_template_string`, `Environment.from_string`, and `autoescape` settings been reviewed?
33. For Django, have `mark_safe`, `safe` filter, and custom tags/admin displays been reviewed?
34. For Twig, have `raw`, autoescape config, and dynamic loaders/extensions been reviewed?
35. For Handlebars, have triple braces, `SafeString`, and helper registrations been reviewed?
36. For EJS/Pug, have escaped vs. unescaped outputs and runtime source compilation been checked?
37. For Thymeleaf/FreeMarker/Velocity, have raw output and expression-source APIs been checked?
38. For Go, is `html/template` used for HTML, and are casts to safe typed values constrained?
39. Does the template context avoid exposing ORM sessions, service containers, filesystems, and admin clients?
40. Are there explicit policies for custom functions, object property access, recursion/imports, and includes?
41. If the engine has a sandbox, has it been tested on the exact engine/version and with process/file/network isolation?

### E. Authorization and error handling

42. Are users restricted to selecting templates only within **authorized operations**?
43. Is the data model loaded according to **principal, tenant, and object authority** before rendering?
44. Do admin/editor/translator roles have distinct permissions for template source and rich HTML content?
45. Do render helpers enforce business authorization at **DB/network/file/tool boundaries**?
46. Do error/preview/debug paths follow the same security contract without silently disabling escaping?
47. Do queue retries, DLQ replays, and webhook consumers validate provenance/version and avoid compiling raw event content?
48. Can a failed template render already have sent email, written DB state, or called an external service before rollback?
49. Do logs/traces avoid recording raw template sources/secret contexts, and do log viewers use output encoding?

### F. Testing and release

50. Are there unit tests proving `{{ 2 + 3 }}` in plain text **is not evaluated**?
51. Are there tests for unknown template IDs, dynamic partials, and loader root/path policy?
52. Are there tests for escape bypasses with untrusted HTML-looking text at output?
53. Are there browser E2E tests checking **DOM after hydration**, not just HTML source?
54. Are there tests for custom filters/helpers, especially `SafeString`/`Markup` wrappers?
55. Are there negative tests checking **no filesystem, DB, network, or tool side effects**?
56. Are there two-tenant tests verifying the data model leaks no cross-tenant information?
57. Are there fallback tests for missing templates, sanitizer failures, or engine exceptions?
58. Are rich HTML/Markdown outputs tested after all transformations and with URL policies?
59. Are regressions re-run when upgrading template engines, sanitizers, ORMs, or browser runtimes?
60. Do SAST/search rules have fixtures, owners, and follow-up traces instead of assuming zero findings equals clean?
61. Does the test harness use sandboxes/synthetic fixtures without production secrets or destructive payloads?
62. Are **PASS, FAIL, INCONCLUSIVE, SKIPPED** distinguished and test discovery verified?
63. Do issues/reports record source, sink, trust, severity confidence, fix, and regression test?
64. Are all call sites of helpers/wrappers re-reviewed after a fix, not just the initial endpoint?

### Self-check before approving a PR

```text
[ ] I know which arguments are template source, template name, and model data.
[ ] Template source/loader choices have explicit permissions and allowlists.
[ ] Plain text is never compiled or marked raw/safe.
[ ] Autoescape is right for HTML context; nested JS/URL/CSS are handled separately.
[ ] Rich HTML has a sanitizer policy without dangerous post-sanitize mutation.
[ ] Helpers/context grant no privileges beyond need.
[ ] No fallback disables escaping on errors.
[ ] Regression tests inspect real sinks and side effects.
[ ] I did not conclude SSTI solely from a keyword or {{ }} delimiters.
```

## 40. Process for fixing and verifying an unsafe template finding

### Step 1 — Lock down data contracts and authorized actors

Classify the field as **PlainText, Markdown, SanitizedHtml, template ID, or TrustedTemplateSource**. There must be a business justification for a user/contributor to **define source**; permission to enter plain text does not imply permission to write template code.

### Step 2 — Convert dynamic compilation to trusted selection

If the application only needs a few email/report templates, replace `render(rawTemplate)` with:

```text
client choice: "RECEIPT"
    → validated enum
    → code map: "emails/receipt.html"
    → trusted loader
    → render variables as plain data
```

If users truly need to design templates, use a **restricted grammar, validator/sandbox, permissions, and quotas** rather than running an unrestricted template language inside the main app process.

### Step 3 — Remove unnecessary output escape bypasses

Replace `|safe`/`mark_safe`/triple braces/raw HTML directives on **plain text fields** with autoescaping or text bindings. Do not “fix double encoding” by disabling autoescaping globally; trace why the database holds pre-encoded HTML entities.

### Step 4 — Define a separate pipeline for rich content

```text
Untrusted Markdown/structured rich text
    ↓ format-specific renderer/parser
HTML sanitizer per allowed tags/attributes/URL schemes
    ↓ content tagged with provenance/policy version
Reviewed HTML sink
    ↓ no unsafe post-sanitizer transform
Final DOM verified via E2E
```

Do not treat an HTML sanitizer as “safe for JavaScript source, CSS, URLs, SQL, or template compilers”.

### Step 5 — Narrow engine context/permissions

Pass DTOs containing displayable data rather than exposing repositories/sessions/service containers. For user-authored templates, prefer a low-privilege renderer process, network/filesystem/CPU/memory limits, helper allowlists, and constrained output destinations.

### Step 6 — Add boundary-specific tests

```text
Unit:
  trusted template ID selection
  plain text canary expression remains literal
  unsafe raw wrappers do not receive user values

Integration:
  real template loader/environment settings
  render with proper output format/autoescape
  no privileged helper/DB/file side effect

Browser E2E:
  DOM after reload/hydration
  no unintended elements/events
  URL destination policy and rich HTML sanitizer

Negative:
  unknown template ID
  template missing / sanitizer failure
  stored user-authored text / queue replay
  cross-tenant resource access
```

### Step 7 — Roll out with monitoring

Before rollout, inspect legacy code paths, batch workers, scheduled notifications, caching, and template migrations. Monitor render failures, rejected template IDs, authorization denials, and error volume **without logging raw template source or secrets**. Evaluate UI/format regressions for permitted rich text; never disable guards simply because layout changed.

### Step 8 — Close findings with evidence

An issue should be closed only with:

- **New source-to-sink flow:** untrusted text is strictly data; template sources and names belong to a trusted contract.
- **Output safety:** context-appropriate autoescape/sanitizer, DOM tests passing.
- **Authorization:** user/tenant/resource and helper capabilities within scope.
- **Negative regressions:** canaries, unknown IDs, error fallbacks, stored data, and side effects measured.
- **Review evidence:** code changes, test references, engine/config versions, and remaining assumptions.

If a raw HTML exception must remain, document **why, owner, policy version, sanitizer boundary, and regression test**, preventing exceptions from becoming routine across fields.

## 41. Summary

**Find unsafe template** in code review is not just searching for `render_template_string` or `{{{value}}}`. It is the process of ensuring **template source, template selection, and model data have clear trust boundaries**, while all outputs are safely interpreted by **the final parser**.

Key principles to remember:

1. **Distinguish SSTI from XSS:** SSTI is untrusted data compiled/evaluated as template source; XSS/HTML injection usually arises when plain text is emitted as markup in a browser or email preview.
2. **Autoescape does not stop SSTI:** template expressions can run before the HTML output encoding step. Protect the source/data boundary at compilation.
3. **Never let users choose arbitrary source/paths:** use fixed templates, business enums, and trusted loader mappings; control write permissions on templates.
4. **Eliminate “safe” wrappers on plain text:** `|safe`, `mark_safe`, `SafeString`, `template.HTML`, `v-html`, `{@html}`, and similar mechanisms belong only where **content provenance and sanitizer policies** are explicit.
5. **Each output context needs its own mechanism:** HTML text/attributes, JavaScript, URLs, CSS, JSON, headers, and CSV do not share a single encoder.
6. **Review stored/async paths too:** user data in DBs, CMSs, translation services, queues, or AI output can still cause SSTI/XSS if a worker parses it as source.
7. **Limit template capabilities:** context objects, helpers, file/network/DB privileges, and sandboxes must match who is authorized to author templates.
8. **Evaluate from evidence:** source control, sink reachability, actual privileges, outputs/side effects, errors, and fallbacks; never judge from a single token search.
9. **Fix at the boundary and test at the sink:** code-owned template IDs, data binding, contextual escaping, sanitizers for rich HTML, browser E2E, and negative authorization tests.

**Remember:** *A value containing template-like syntax remains merely data if passed through data binding; a value with no special characters can still be dangerous if granted permission to pick template sources, helpers, or out-of-scope resources.* Reviewers must trace **who controls the source, which parser reads it, and what side effects can occur** to detect and remediate unsafe templates reliably.
