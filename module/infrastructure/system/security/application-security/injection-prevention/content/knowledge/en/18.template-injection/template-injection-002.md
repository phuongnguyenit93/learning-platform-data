# Template source vs. template data

## Learning objectives

Upon completing this lesson, you can:

- Precisely distinguish **template source** (a template containing syntax, expressions, and rendering control) from **template data** (values passed into the template for display), and define the trust boundary between them.
- Explain the mechanism of **server-side template injection (SSTI)** when untrusted data is fed into the **template source compilation/interpretation** step rather than passed purely as data to an approved template.
- Identify dangerous flows in Jinja2/Flask and Handlebars or similar engines, including database-stored content, admin/AI-entered templates, and **double rendering**.
- Distinguish **SSTI**, **cross-site scripting (XSS)**, **code injection**, and **unsafe dynamic template selection**; avoid mistaking **autoescape** for a mechanism that prevents template expression execution.
- Design a secure flow: **allowlisted template ID → reviewed source → schema-validated data → single-pass render → contextual output encoding**, with authorization and resource limits.
- Write tests for cases where data contains template-expression-like strings that must not be executed, while also reviewing access permissions, helpers, filters, partials, sandboxes, and outputs.

This lesson is in the **Template injection** chapter of the **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** module. The module focuses on situations where untrusted data is interpreted as commands, queries, or executable syntax, from SQL/NoSQL, OS commands, LDAP/XPath, templates, and XSS to prompt injection. In this lesson, the **template engine parser** is the main boundary: a string that is harmless as data can be dangerous when it becomes template source.

## 1. What is template source? What is template data?

A **template engine** takes a template with syntax and values, then produces output such as HTML, emails, documents, text, or configuration.

Example Jinja2 template in an application-managed file:

~~~html
<!-- templates/greeting.html: server-owned template source -->
<h1>Hello {{ display_name }}</h1>
<p>Order code: {{ order_code }}</p>
~~~

Data bound at render time:

~~~json
{
  "display_name": "An",
  "order_code": "ORD-102"
}
~~~

Expected output:

~~~html
<h1>Hello An</h1>
<p>Order code: ORD-102</p>
~~~

Distinction:

| Concept | Role | Who should control it? |
| --- | --- | --- |
| **Template source** | HTML/text structure, `{{ ... }}` expressions, engine-specific conditionals/loops | Developers or a content-approval workflow with appropriate permissions |
| **Template data** | Name, email, quantity, description, messages, and values from business records | Clients or data sources that may influence them, after validation/authorization |
| **Template context** | Map of names accessible during rendering | Built by the server using a field allowlist, without passing arbitrary privileged objects |
| **Template selection** | Choosing which template is used | Server maps a business ID to an approved template |
| **Rendered output** | Generated HTML/text/email | Must be handled according to the **downstream consumption context** |

**Security boundary:** Data is placed into **a placeholder of a pre-selected template**. Data must not be concatenated into source for the engine to re-parse as template instructions.

## 2. A single character can change meaning solely by changing position

Consider a user-entered string:

~~~text
{{ 7 * 7 }}
~~~

For template engines with matching expression syntax, this is an expression that can evaluate to `49` **if parsed as template source**. However, if the string is passed as the value of `display_name` in a trusted template source, it must be displayed as **user content**, not executed in another template pass.

~~~text
Server-controlled template source:
    Hello {{ display_name }}

Data from user:
    display_name = "{{ 7 * 7 }}"

Single-pass render:
    Hello {{ 7 * 7 }}       ← data is displayed, not re-parsed

Concatenating data into source:
    "Hello " + "{{ 7 * 7 }}"
              ↓
Template parser
    Hello 49                ← data has become an expression
~~~

This is a **harmless probe** to illustrate expression evaluation. In practical security testing, there is no need to supply expressions with side effects or system impact to prove the code/data boundary is broken.

### What to avoid over-concluding

- Not every template engine uses `{{ ... }}`; syntax depends on the engine.
- An expression-like string displaying as text **does not prove all authorization or XSS policies are correct**.
- A test expression evaluating shows that input reached the source parser; **further impact** depends on the engine, configuration, helpers, and context privileges.
- An engine allowing limited logic does not mean it allows arbitrary code execution. Risks can still include content tampering, unintended field reads, or render abuse.

## 3. Template trust boundary

~~~mermaid
flowchart TD
    U["User / file / DB / queue / AI"] --> D["Parse + validate template data"]
    A["Reviewed code / template repository"] --> T["Select template source from allowlist"]
    I["Business action + principal"] --> P["Authorize template and data"]
    P --> T
    D --> C["Context containing only required fields"]
    T --> R["Template engine: render once"]
    C --> R
    R --> O["Output context: HTML/email/text"]
    U -. "Do not turn raw data into template source" .-> X["from_string / compile(userText)"]
    X -. "Path to eliminate or isolate" .-> R
~~~

There are three distinct security decisions:

1. **Who is authorized to define syntax?** Template source carries engine logic and capabilities, much like executable code/config.
2. **Who is authorized to supply values?** Data may come from users, admins, DBs, files, or AI tools, thus requiring validation and record/field-level authorization.
3. **Where will the output be used?** HTML, attributes, URLs, JavaScript, emails, or another interpreter each have their own encoding/sanitization.

Do not collapse these three decisions into a single "sanitize input" step.

## 4. SSTI: when data is promoted to template source

**Server-side template injection** occurs when an application lets untrusted data directly influence the **template source** that the server parses and renders, allowing input to be interpreted under template grammar rather than merely as text.

Intentionally unsafe Jinja2 example:

~~~python
from jinja2 import Environment

env = Environment()

def unsafe_greeting(raw_name: str) -> str:
    # UNSAFE: raw_name becomes part of the template source.
    source = "Hello " + raw_name
    return env.from_string(source).render()
~~~

The problem lies in the **processing order**:

1. User supplies `raw_name`.
2. Backend concatenates data with source.
3. `from_string` parses **the entire string** as a template.
4. Any valid template syntax in the input can be processed by the engine.

A boundary-correct approach keeps source **fixed** and passes a value:

~~~python
from jinja2 import Environment, StrictUndefined, select_autoescape

env = Environment(
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined
)

template = env.from_string("Hello {{ display_name }}")

def safe_greeting(raw_name: str) -> str:
    # Fixed source built by the server, data is a value.
    return template.render(display_name=raw_name)
~~~

The second snippet uses `from_string` with **a server literal**, since the goal is to illustrate the boundary. In real applications, one should generally load reviewed template files via `get_template` rather than creating new sources per request.

## 5. Flask/Jinja2: from dangerous strings to approved templates

Flask has an API to render a template from a filename and an API to render a template from a string. **Risk does not lie in a single function name, but in where the source string comes from.**

### Unsafe usage

~~~python
from flask import request, render_template_string

@app.get("/welcome")
def welcome_bad():
    name = request.args.get("name", "")
    # UNSAFE: input is inserted into template source.
    return render_template_string(
        "<h1>Hello " + name + "</h1>"
    )
~~~

If the engine recognizes delimiters in the input as template syntax, the client can control the evaluated expression. **HTML autoescape does not fix a template source that already contains dynamic code.**

### Safer usage

Project-managed `templates/welcome.html` file:

~~~html
<h1>Hello {{ display_name }}</h1>
~~~

Route:

~~~python
from flask import request, render_template, abort

@app.get("/welcome")
def welcome():
    name = request.args.get("name", "")
    if len(name) > 120:
        abort(400)

    # Source is selected in code; name is strictly data.
    return render_template(
        "welcome.html",
        display_name=name
    )
~~~

Benefits:

- `welcome.html` is selected as a reviewed source resource.
- The username does not go through a new template parsing step.
- With proper Flask/Jinja HTML autoescape configuration, special HTML characters in text values are handled according to the HTML context.
- Type/Unicode checks, data-level authorization, and length limits can be added per business requirements.

**Do not confuse two things:** Displaying `{{ 7 * 7 }}` literally is a good indicator that data was not compiled as a template. However, if the output is fed into another HTML/JS sink, XSS still needs to be checked for that context.

## 6. Trusted source does not mean arbitrary path

An application might not concatenate data into source, yet let the client choose the **template name or file path**:

~~~python
# DO NOT let clients decide arbitrary template filenames.
template_name = request.args["template"]
return render_template(template_name, data=record)
~~~

Depending on the loader/framework, paths outside the allowlist can cause **template selection abuse**, information disclosure, misuse of internal templates by unauthorized actors, or unintended resource queries. Do not claim every loader is vulnerable to path traversal, as many libraries have built-in protections; the primary issue is **granting clients the ability to pick resources outside the contract**.

Appropriate direction:

~~~python
TEMPLATE_ALLOWLIST = {
    "receipt": "orders/receipt.html",
    "status": "orders/status.html"
}

def choose_template(public_key: str) -> str:
    if not isinstance(public_key, str) or public_key not in TEMPLATE_ALLOWLIST:
        raise ValueError("Unsupported template")
    return TEMPLATE_ALLOWLIST[public_key]
~~~

The client selects the business key `receipt` or `status`; the server maps it to **a template path approved by the development team**. Afterward, one must still verify permission to view the order, ability to invoke that template, and returned fields.

## 7. Handlebars: template source and data remain two roles

With a typical Handlebars library, code can compile a source and render data:

~~~js
const Handlebars = require("handlebars");

// Fixed reviewed source or retrieved from a trusted template registry.
const template = Handlebars.compile(
  "<p>Hello {{displayName}}</p>"
);

const html = template({
  displayName: userProvidedName
});
~~~

In this usage, `userProvidedName` is placed in **context data**. It is not a new template source. For ordinary HTML expressions, the engine's escaping mechanism represents potentially dangerous characters safely when outputting HTML text.

An anti-pattern:

~~~js
// UNSAFE when rawTemplate comes from the client.
const rawTemplate = req.body.template;
const compileFromClient = Handlebars.compile(rawTemplate);
const html = compileFromClient(serverContext);
~~~

One should not claim every Handlebars version/configuration grants arbitrary code execution solely via `compile`. However, a boundary shift has occurred: **the client is permitted to control the template program**, potentially calling registered helpers/partials, accessing context fields allowed by the template engine, abusing resources, or altering output. Concrete impact depends on helpers, version, and context privileges.

### Do helpers or partials increase risk?

Potentially. A backend-defined helper can:

- Look up other data.
- Call internal services.
- Access objects containing secrets.
- Produce HTML marked "safe".
- Invoke another template or renderer.

Do not expose helpers with side effects or privileged data to a template that an untrusted party can arbitrarily author. Even an engine called "logic-less" or supporting only restricted syntax does not automatically serve as a **security boundary** for all helpers, partials, and input sources.

## 8. Single-pass rendering differs from double rendering

A subtle bug is **double rendering** or **recursive template evaluation**: data is rendered into output, and the output is then parsed as **new template source**.

### Safe first pass

~~~python
from jinja2 import Environment

env = Environment()

trusted_source = env.from_string("Message: {{ user_text }}")

first_pass = trusted_source.render(
    user_text="{{ 7 * 7 }}"
)

assert first_pass == "Message: {{ 7 * 7 }}"
~~~

`user_text` in the first pass is **data**. Template delimiters inside the string **are not re-parsed within the same render pass**.

### Second pass can turn data into source

~~~python
# UNSAFE when first_pass contains user data.
second_pass = env.from_string(first_pass).render()
# With this example, the string "{{ 7 * 7 }}" is now parsed as template source.
~~~

The flaw does not lie in the first render, but in **feeding output containing data back into the template parser**.

### Places to look for

- Calls like `render(render(...))`.
- Email templates that "expand placeholders" a second time.
- Workers reading already-rendered HTML and calling `from_string`/`compile`.
- Engine A generating source for Engine B.
- Saving user content to a database and later building a template from that content.
- Multi-stage rendering of templates/Markdown with syntax that can be re-evaluated.

Safety rule: **Each piece of data must be placed only in the data position of the final engine**; if multi-step processing is truly needed, boundaries must be explicitly designed without passing raw user content into the source position of the next pass.

## 9. Stored data does not automatically become trusted source

A string may come from the database rather than directly from HTTP:

~~~text
Client enters message with template-expression-like characters
    ↓
Application stores message using SQL parameters
    ↓
Email job reads saved message
    ↓
Job uses message as template source
    ↓
Template engine evaluates expressions in message
~~~

This is potential **second-order template injection**. **Safe storage via SQL parameterization** does not protect when the string is interpreted as template source in a later step.

Sources that still must be treated as potentially untrusted:

- Input from users, admins, or content teams.
- Product descriptions, customer feedback, and user notes stored in DB.
- Template text entered via a CMS.
- Markdown, YAML/JSON, or files imported from partners.
- Queue payloads and values forwarded by workers.
- Data scraped from websites, repositories, or API responses.
- Outputs generated by AI models, even when conforming to a JSON schema.

What matters is **who has permission to modify the value and which sink it is used in**, not whether it passed through a database table or carries a label like "internal configuration."

## 10. Template source is a privileged asset, not an ordinary text input field

In product design, distinguish two roles:

| Role | Actions that may be permitted | Not implicitly permitted |
| --- | --- | --- |
| End user | Editing display name, comments, personal email content | Loading template source with logic accessing server context |
| Content admin | Editing messages, titles, layouts, or selecting approved templates | Running arbitrary template source with all helpers/secrets |
| Developer | Reviewing and deploying template source via CI/CD | Automatically granting high runtime privileges without checks |
| Worker/scheduler | Rendering approved templates with necessary data | Interpreting DB fields as source code |
| AI assistant | Suggesting content or choosing valid template IDs | Generating/running template code with backend privileges |

An authenticated admin **does not mean** they should be allowed to run template logic in the context of a service account with access to every tenant. If a product lets users or admins create custom templates, that must be **a separately designed privileged feature** with isolation mechanisms and capability limits.

## 11. Template context is part of the security policy

Suppose a template is permitted to read `order.number` and `customer.displayName`. If the backend puts entire domain objects into the context, the template may gain access to more attributes than intended, depending on the engine.

Do not pass the following wholesale to templates of untrusted origin:

- `request`/`response` with sessions, tokens, or headers.
- Database connections, ORM sessions, or repositories.
- Containers/service locators with administrative functions.
- Full user entities with password hashes, PII, or hidden attributes.
- Filesystem, shell, network clients, or helpers with side effects.
- Objects with methods/getters that automatically execute code when accessed by a template.

### Building a narrow DTO context

~~~python
def build_receipt_context(order, principal):
    authorize_order_read(principal, order)

    return {
        "order_number": str(order.public_number),
        "display_name": str(order.customer_display_name),
        "total_cents": int(order.total_cents),
        "currency": "VND"
    }
~~~

The context above contains only values needed for display, without repositories, credentials, or administrative privileges. Of course, `authorize_order_read` itself and the data sources must be implemented per real policy; this is an example of **separation of responsibilities**.

**Important:** A narrow context helps reduce impact if template source is unauthorizedly controlled; it does not make compiling raw templates from clients acceptable.

## 12. Autoescape addresses HTML output, not SSTI

In HTML-generating template engines, **autoescape** typically converts special characters in *data values* into safer representations for **HTML text** and certain corresponding positions.

Example data:

~~~text
<script>alert(1)</script>
~~~

When rendered as text inside an HTML template with proper autoescape, less-than/greater-than signs are encoded so the browser displays **text**, without creating script tags.

However, if the backend lets input become **template source** before rendering, autoescape does not stop the template engine from parsing expressions/logic in the source.

| Issue | Where input goes | Defense direction |
| --- | --- | --- |
| **SSTI** | Template source parsed on the server | Do not compile untrusted source; source allowlist/isolation |
| **Reflected/stored XSS** | Data inserted improperly into HTML/DOM | Contextual output encoding/sanitization |
| **Unsafe template selection** | Client-chosen template filename/partial | Template ID allowlist, permission/loader scoping |
| **Data exposure** | Template accesses unauthorized fields | Context DTO, authorization, and field projection |
| **Resource exhaustion** | Heavy template/loop/query | Complexity limits, output size cap, timeout/quota |

**Autoescape must not be treated as a sandbox.** An untrusted template source can produce valid engine expressions even when HTML output is escaped.

## 13. Contextual output encoding is not a single generic function

After separating template source and data, you still need to determine **which parser the output goes to**.

| Output context | Example | What to watch |
| --- | --- | --- |
| HTML text node | `<p>{{ message }}</p>` | HTML text encoding/autoescape |
| HTML attribute | `<div title="{{ title }}">` | Attribute encoding, full quoting, and attribute name checks |
| URL attribute | `href="{{ destination }}"` | Scheme/origin validation, URL construction **plus** attribute encoding |
| Inline JavaScript | Data inside `<script>` | Safe serialization for JS/HTML context; avoid raw string concatenation |
| CSS/style | Value inside style | Use only allowlisted values or appropriate CSS APIs |
| DOM runtime | `textContent` vs `innerHTML` | Prefer text APIs; HTML sinks need an appropriate sanitizer |
| Email HTML | Template with user text | HTML encoding and link/rich-content filtering |
| Text-only email | Not HTML | Keep data as text, avoid re-rendering as template code |
| Markdown → HTML | Content with Markdown/HTML | Renderer and sanitizer per policy, do not assume Markdown is safe |

**URL example:** HTML autoescape does not decide whether an `href` value has an allowed scheme. A URL with a dangerous scheme may contain no characters needing HTML escaping; hence a **URL policy** is needed in addition to escaping.

**JavaScript example:** Do not put arbitrary values into JavaScript literals via string concatenation. Use the framework/language's recommended serializer, or better yet pass data via DOM/data APIs or a controlled JSON endpoint.

## 14. Escape hatches that often cause confusion

Many template engines provide ways to **disable HTML escaping** or mark data as "already safe," such as Jinja2's `safe` filter or equivalent "raw HTML" mechanisms.

~~~html
<!-- Jinja2: do not use safe for arbitrary user input. -->
<div>{{ comment | safe }}</div>
~~~

This behavior can turn user-controlled HTML into active HTML, increasing XSS risk. However, that is **distinct** from SSTI: user content might not be parsed as template source in a single render pass, only interpreted by the browser as HTML after rendering.

How to handle:

- For normal text, use autoescaping and avoid raw-output escape hatches.
- For user-supplied rich HTML, use a vetted HTML sanitizer enforcing a tag/attribute/URL policy, not regex in place of a sanitizer.
- If the same string is also used as template source in another pass, **source injection** must be eliminated separately; an HTML sanitizer does not grant template authoring privileges.
- Inspect helpers returning strings marked as trusted/safe and verify where that label originates.

## 15. Why "escaping curly braces" is not the primary strategy

A development team might choose to strip or replace `{`, `}`, `%`, or engine delimiters from all input.

This approach has many limitations:

1. **Different engines have different syntaxes**; one blacklist cannot cover every template parser.
2. Users genuinely need to type those characters when writing documentation, code snippets, or formulas.
3. Decoding/normalization may occur after filtering, reintroducing delimiters.
4. Filters often check only one entry point, missing includes, template selection, helpers, and double rendering.
5. If input is promoted to source, the grammar can be richer than a few braces.
6. Contextual template syntax escaping may be needed for specialized features, yet **does not replace** separating data/source in the foundational design.

**Preferred design:** Do not feed raw data into the source parser. Put it into context values and render with a fixed template source. Only let users write template source when it is a **separately designed and authorized feature**, not an ordinary "message" field.

## 16. Dynamic content: solve with data and fixed logic

Suppose an order confirmation email changes its greeting by status:

~~~json
{
  "templateId": "order_status",
  "orderId": "ORD-102",
  "language": "vi"
}
~~~

There is no need to let the client send template text like:

~~~json
{
  "templateSource": "{% if status == 'PAID' %}...{% endif %}"
}
~~~

Instead, the server can have a reviewed template source:

~~~jinja2
{% if status == "PAID" %}
  <p>Order has been paid.</p>
{% elif status == "CANCELLED" %}
  <p>Order has been cancelled.</p>
{% else %}
  <p>Order is being processed.</p>
{% endif %}

<p>Order code: {{ order_number }}</p>
~~~

And pass in **validated enum values**:

~~~python
context = {
    "status": validated_status,
    "order_number": order.public_number
}
html = env.get_template("orders/status.html").render(**context)
~~~

The conditional logic is **developer-owned source**. `status` is type/value-controlled data, not a client-generated `if` syntax fragment.

## 17. Jinja2 implementation example with reviewed template files

An educational configuration:

~~~python
from pathlib import Path
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape
)

APP_TEMPLATE_DIR = Path("/srv/app/templates")

env = Environment(
    loader=FileSystemLoader(str(APP_TEMPLATE_DIR)),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined
)

TEMPLATE_BY_ID = {
    "order_receipt": "orders/receipt.html",
    "order_status": "orders/status.html"
}

def render_order_document(template_id, order, principal):
    if not isinstance(template_id, str):
        raise ValueError("Invalid template ID")

    template_name = TEMPLATE_BY_ID.get(template_id)
    if template_name is None:
        raise ValueError("Unsupported template ID")

    # Must be based on authenticated principal, action, and real order.
    authorize_order_read(principal, order)

    data = {
        "order_number": str(order.public_number),
        "status": str(order.status),
        "display_name": str(order.customer_display_name)
    }

    # Source resides in deployment directory, not from request.
    template = env.get_template(template_name)
    return template.render(**data)
~~~

Important notes:

- `TEMPLATE_BY_ID` resides in server code and contains only approved template names.
- The template directory is deployed from trusted artifacts, **not inside an upload directory** or a location where users have direct write access.
- `StrictUndefined` helps catch missing variables in certain cases; **it is not an SSTI prevention mechanism**.
- `select_autoescape` here supports HTML/XML per configuration; templates for text emails or other outputs require the appropriate context.
- Data is a narrow dict; do not pass `request`, repositories, or the full principal to the renderer.
- Authorization occurs **before rendering**, not relying on the template hiding sensitive fields.
- In practice, output size limits, timeouts/quotas for complex workloads, and error-handling policies that do not leak internal info are also needed.

## 18. Template ID allowlist vs. content allowlist

Two controls may share the name "allowlist," yet protect different boundaries:

| Control | Question answered | Example |
| --- | --- | --- |
| **Template ID allowlist** | Which template is used? | `order_receipt → orders/receipt.html` |
| **Data schema** | Which fields/values are valid? | `status` enum, properly typed `orderId` |
| **Context field allowlist** | What data can the template see? | `order_number`, `display_name` |
| **Helper/filter allowlist** | What capabilities can the template invoke? | Pure formatters, no network/admin actions |
| **Output policy** | How is rendered HTML/URL/JS encoded/checked? | Text autoescape + URL scheme allowlist |
| **Authorization** | Is caller allowed to use this template and record? | Tenant permission to view the order |
| **Resource budget** | How long and how much can be rendered? | Timeout, output cap, request quota |

An API that has a template ID allowlist yet passes full privileged objects into the context still needs review. Conversely, a narrow context does not permit arbitrarily compiling template source from users.

## 19. User-editable templates: different feature, different threat model

A CMS, email builder, or document system may **genuinely need** users to edit templates. Then the "only template source in the repository" model cannot be applied directly to every use case.

Instead, the product must explicitly declare **which parts of the source users are permitted to control**:

- Only editing **text content and placeholders chosen from a list**?
- Allowed to use loops/conditionals with a restricted set of fields?
- Allowed to pick which layouts/partials?
- Allowed to use which helpers, and do those helpers have side effects?
- Can they export another tenant's data or call internal services?
- Can they upload custom templates, preview, publish, and share them?

### Design choices by level of flexibility

| Need | Suitable design |
| --- | --- |
| Change title, greeting, image, color | UI builder storing a **data schema** |
| Choose layout | Template ID + component allowlist |
| Rich-formatted content | Rich-text schema/AST + HTML sanitizer |
| Simple conditionals | DSL with allowlisted nodes/fields/operators |
| Custom templates with logic | Restricted template subset, narrow context, and moderation workflow |
| General-purpose template language execution | Code execution feature with dedicated isolation, permissions, and budgets |

**Do not equate "authenticated admin" with "trusted template author."** Someone authorized to edit business content is not necessarily authorized to use server privileges to read secrets, call internal helpers, or access another tenant's records.

## 20. Is a template engine sandbox enough?

Some engines have a sandbox mode or restrictive policies, such as `jinja2.sandbox.SandboxedEnvironment`. They can prevent many out-of-scope attribute accesses or function calls, but **must not be assumed** to be a complete security boundary against intentionally malicious template authors.

Conceptual API example:

~~~python
from jinja2.sandbox import SandboxedEnvironment

# The API provides a sandbox mechanism, yet is insufficient to accept
# untrusted source inside a highly privileged process.
sandbox_env = SandboxedEnvironment(autoescape=True)
~~~

Additional factors that must be evaluated:

1. **Version and configuration:** Are there known bugs or sandbox escape paths in the engine/plugin/filters?
2. **Context capabilities:** Are objects with privileged methods/getters passed into render?
3. **Custom filters/helpers:** Do any have side effects, read files, or call networks/services?
4. **Resources:** Large loops, huge output strings, recursion, large data structures, nested includes.
5. **Process privileges:** Does the renderer hold overly broad secrets, DB credentials, filesystem, or network access?
6. **Isolation:** With untrusted template authors and powerful languages, are separate processes/containers/VMs, resource limits, and egress restrictions needed?
7. **Publishing actions:** Who can promote a preview to production use for others; is there version/approval control?

If users only need to edit content, a **UI schema or restricted DSL** is usually simpler and safer than allowing source authoring and trying to sandbox it.

## 21. Why not pass privileged context objects

A common source of risk is that a template engine does not need direct OS control to cause harm. If a template is given an object with powerful methods, it can exploit **capabilities the application itself handed over**.

Poorly designed context example:

~~~python
# Unsuitable for user-authored templates:
context = {
    "order": order_entity,
    "request": request,
    "service": service_container,
    "db": database_session
}
~~~

A template engine may allow referencing attributes/methods in various ways depending on the engine, so a user-authored template might discover or invoke capabilities outside the goal of "presenting an email."

Better design:

~~~python
context = {
    "order_number": order.public_number,
    "status_label": status_label,
    "amount_text": formatted_total,
    "customer_display_name": customer_display_name
}
~~~

The context set is mapped from verified data, with no functions calling internal APIs. If date or currency formatting is needed, provide **pure formatters** with explicit inputs and proper output types, rather than a service object with broad access.

## 22. Include, inheritance, partials, and template loaders

Template source often includes compositional capabilities:

- `include` another template.
- `extends` a layout.
- Call a macro/partial.
- Load templates by dynamically computed names.
- Use helpers with side effects.

If the include/partial name is decided by the client, **allowlists of names and permissions** are required. If the loader permits accessing files outside the template root or unapproved template content, resource selection issues or unreviewed logic execution can occur.

A good structure:

~~~text
Template ID: order_receipt
     ↓
Allowlist: orders/receipt.html
     ↓
Deployed template source, with fixed include/extends
     ↓
Context containing only required records/fields
     ↓
Render and output encode
~~~

Do not let a data field like `headerTemplateName` become a parameter to an `include`/template loader without checking allowed choices. Whether the loader blocks traversal is only one layer; **template selection policy** still belongs to the application.

## 23. Caching/template compilation and provenance

Template engines often compile and cache source. When implementing caching, you must protect the **provenance of the source**:

- Only cache source verified to belong to the authorized template registry/tenant.
- Cache keys should include **template ID, version, tenant, and policy** when these factors affect meaning or permissions.
- Do not let user A publish source that gets used as a trusted template for tenant B.
- When admins edit templates, establish clear review/preview/publish and invalidation flows.
- Do not use rendered output data as cached source for a subsequent compilation pass.
- Do not treat the mere fact that a template was in a cache or DB as proof that it was approved.

A multi-tenant system must distinguish **content isolation**, **source isolation**, and **template selection authorization**, not merely a `tenantId` clause in a query.

## 24. Data as HTML, Markdown, JSON, or AI output still should not become source

When users enter rich text or submit documents, strings that look like template syntax may appear:

~~~text
Please display the example: {{ customer_name }}
~~~

In a course-authoring tool, this is **article content**, not an expression to execute. Handling depends on the product:

- Store as text/Markdown data.
- Render Markdown with a renderer enforcing an appropriate HTML policy.
- Sanitize HTML if rich HTML is permitted by contract.
- When inserting into a trusted HTML template, use context-appropriate escaping.
- **Do not invoke the template engine again** on the result merely to "substitute remaining placeholders."

An AI system is similar: a model may return code examples, sentences containing `{{ ... }}`, or suggest "disabling escaping." AI output **does not become trusted template source** and must not autonomously alter helper/context permissions.

Connection to **prompt injection**: untrusted content can influence model behavior, causing it to propose a template with unintended capabilities. The final defensive boundary is that **the backend does not accept raw template code outside granted capabilities**.

## 25. Key test: expressions in data must remain intact

Suppose a greeting needs to be displayed and the user enters:

~~~text
{{ 7 * 7 }}
~~~

Jinja2 can be tested in an isolated environment:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(autoescape=select_autoescape(["html", "xml"]))

trusted = env.from_string("<p>{{ name }}</p>")
rendered = trusted.render(name="{{ 7 * 7 }}")

assert rendered == "<p>{{ 7 * 7 }}</p>"
assert "49" not in rendered
~~~

In the example, data **is not re-parsed into a template expression**. If another feature performs `env.from_string(rendered).render()`, that must be recognized as a **second sink** to eliminate.

### Test with special HTML characters

~~~python
trusted_html = env.from_string("<p>{{ name }}</p>")
rendered = trusted_html.render(name="<b>Admin</b>")

# With autoescape enabled in the illustrative config:
assert "&lt;b&gt;Admin&lt;/b&gt;" in rendered
~~~

This test targets **HTML output escaping**, which is a different property from not executing template expressions. Keep the two test groups separate; do not infer one from the other.

**Test environment note:** When templates are created with `from_string` and `select_autoescape`, autoescape configuration for string templates depends on the selector's default. In the example above, the test is only valid if autoescape configuration is confirmed enabled. To avoid confusion, `Environment(autoescape=True)` can be used for simple test cases or the environment's attributes can be inspected.

## 26. Test illustrating the difference between source and data

To demonstrate the vulnerability semantically in a test sandbox with no sensitive information, use an arithmetic expression with no side effects:

~~~python
from jinja2 import Environment

env = Environment(autoescape=True)
input_value = "{{ 7 * 7 }}"

# Right: data is passed into a fixed source.
safe_template = env.from_string("Hello {{ text }}")
safe_result = safe_template.render(text=input_value)
assert safe_result == "Hello {{ 7 * 7 }}"

# Wrong: data becomes source before parsing.
unsafe_template = env.from_string("Hello " + input_value)
unsafe_result = unsafe_template.render()
assert unsafe_result == "Hello 49"
~~~

**Test purpose:** Demonstrates that user-supplied delimiters were evaluated by the engine on the unsafe path. This is not instructions for attempting exploits against systems outside authorized scope.

Conclusions to keep distinct:

- The safe case keeps data in its proper role.
- The unsafe case has source injection; higher impact depends on engine configuration and context privileges.
- Even in the safe case, data rendered into HTML/URL/JS still requires an output policy.
- If a template source is intentionally pulled from a user-editable CMS, it must be evaluated under the **user-authored template feature** rather than labeling every expression evaluation a bug.

## 27. Testing with Flask routes and template files

An end-to-end test should send requests through the **real HTTP parser** and check responses from the route, not only call escaping functions directly.

Illustrative example using pytest and the Flask test client:

~~~python
def test_greeting_treats_template_syntax_as_text(client):
    response = client.get(
        "/welcome",
        query_string={"name": "{{ 7 * 7 }}"}
    )

    assert response.status_code == 200
    text = response.get_data(as_text=True)

    assert "{{ 7 * 7 }}" in text
    assert "Hello 49" not in text
~~~

If the route uses a fixed template source and context data as in Section 5, this test must preserve the delimiters as text. A complete test suite should also verify HTML escaping, length limits, and route authorization.

**Do not treat any single unevaluated string as sufficient.** Add tests for database-sourced data, template sources selected by ID, preview/publish, templates using includes, and multi-step rendering flows.

## 28. Testing matrix

| Group | Case | Expected |
| --- | --- | --- |
| **Template data** | Value containing `{{ 7 * 7 }}` | Not evaluated as a source expression |
| **HTML encoding** | Value containing HTML tags | Encoded or sanitized per output context |
| **Template selection** | Valid ID `order_receipt` | Renders the exact reviewed template |
| **Template selection** | ID not in allowlist | Rejected before loading source |
| **Source injection** | User text concatenated into `from_string`/`compile` | No such code path exists for data features |
| **Double render** | Pass 1 output contains template-like expression | Not passed to pass 2 source parser |
| **Stored content** | Description in DB contains delimiters | Rendered as data, not promoted to source |
| **CMS edit** | Admin enters raw template logic | Used only under a dedicated capability/policy |
| **Custom helper** | Template calls helper with side effects | Helper not provided or strictly restricted |
| **Data exposure** | User A views order B | Denied per authorization |
| **Context exposure** | Template attempts to access field absent from DTO | No secrets/privileged objects present |
| **Include/partial** | Unapproved template name/path | Not loaded |
| **Cross-tenant cache** | Same template ID across two tenants | Does not fetch wrong source/data from cache |
| **Resource budget** | Large template loop/large output | Appropriate timeout/quota/cap enforced |
| **URL output** | Unpermitted URL | Rejected per scheme/origin policy |
| **JS/DOM output** | Data sent to JS/DOM sink | Context-appropriate serialization/encoding |
| **AI output** | Model suggests raw template source | Not auto-compiled with backend privileges |
| **Regression** | Engine/helper/filter version upgrade | Source/data boundary tests exist |

Tests must verify **meaningful behavior**, not merely HTTP 200 status or that the renderer threw no exception.

## 29. Distinguishing SSTI, XSS, and authorization

Three issues often appear in the same template feature yet have distinct causes.

### SSTI

A user can author **template source** even though they should only be granted permission to enter data. The server template engine parses that source. Impact depends on engine capabilities, context, helpers, and process privileges.

### XSS

User data is improperly placed into HTML/DOM, causing the browser to interpret it as code or structure with impact. Can happen **even when the template source is trusted** if escaping is disabled or output enters the wrong context.

### Authorization failure

The backend returns order/tenant data without authorization, or lets a template author access out-of-scope objects/fields. Can happen even when data is properly encoded and the template has no injection.

| Review question | Primary defense |
| --- | --- |
| Can the user control the template parser/source? | Source provenance, template registry, sandbox if needed |
| Can the browser interpret data as script/HTML? | Contextual output encoding/sanitization |
| Is the user allowed to view this data or choose this template? | Authentication, authorization, context DTO |
| Can rendering exhaust resources? | Loop, output, timeout, and quota limits |
| Can output be parsed further as template/script? | Ban double rendering or explicitly design sink chains |

No single control replaces all the others.

## 30. Reference architecture for a multi-tenant template system

A flow can be designed as follows:

~~~mermaid
flowchart LR
    Q["Request: templateId + resourceId"] --> A["AuthN/AuthZ"]
    A --> K["Map template ID → approved source"]
    A --> L["Load resource in tenant scope"]
    L --> C["Build context DTO"]
    K --> R["Render once"]
    C --> R
    R --> E["Output policy for HTML/email/text"]
    E --> O["Response / enqueue delivery"]
    M["Privileged template editor"] --> V["Preview → review → publish"]
    V --> K
~~~

Mandatory points:

1. No "render any template string + server objects" endpoint for ordinary users.
2. Template source is controlled via a release pipeline and dedicated editor permissions.
3. The backend accesses data within **tenant scope** and constructs a DTO with minimal fields.
4. Templates are rendered for their intended purpose, without subsequently compiling output as source.
5. Output uses proper escaping/sanitization for the destination channel.
6. Preview, publish, and cache do not let one tenant or role affect another tenant.
7. Render quotas, logging, versioning, and the ability to revoke faulty templates are in place.

## 31. Code review: easily spotted patterns

| Code pattern | Question to ask |
| --- | --- |
| `render_template_string(request.args["text"])` | Is the user providing the template source? |
| `env.from_string(prefix + user_text)` | Is the value concatenated into source before parsing? |
| `Handlebars.compile(req.body.template)` | Is the caller authorized to write templates or only enter data? |
| `render(rendered_output)` | Is there double rendering? |
| `render_template(req.query.name)` | Does template selection have an allowlist and permissions? |
| `template.render(request=request, db=db)` | Does the context hold overly privileged objects? |
| `{{ comment \| safe }}` | Is HTML escaping bypassed on data, risking XSS? |
| `include dynamic_template_name` | Who controls selecting the partial/loader resource? |
| Source from `saved_templates` table | Who can edit, publish, and run it with which context? |
| CMS preview with service account | Does preview use unnecessary privileges/secrets? |
| AI output becomes template source | Is the model granted privilege to execute template logic? |
| Cache key uses only public ID | Can template/source be mixed across tenants/versions? |

When code has wrappers/helpers, you must trace from **input → source origin → compiler/renderer → output sink**. Searching solely for `from_string` or `compile` cannot cover every engine and indirect call path.

## 32. Common mistakes

1. **"Autoescape is enabled so SSTI is impossible."** Autoescape handles HTML output; the parser can still evaluate source.
2. **"Input is already HTML-escaped so it can be concatenated into templates."** HTML escaping is not template syntax escaping, and does not replace data/source separation.
3. **"Strings stored in the DB are trusted."** Data may have been entered earlier; second-order injection occurs when it later becomes source.
4. **"Only admins can edit templates."** Permission to edit content differs from permission to run server logic under a service account.
5. **"Handlebars or logic-less engines make all inputs harmless."** Must inspect helpers, partials, context, compiler source, and specific versions.
6. **"First render was safe, so re-rendering is safe too."** The second pass can promote output containing user data into source.
7. **"Enabling the sandbox is enough."** Template helpers, privileges, resources, versions, and runtime isolation still must be examined.
8. **"Choosing templates by filename from requests is more convenient."** Risks selecting sources outside the contract or authorization.
9. **"A fuller context makes development easier."** Overprivileged contexts increase consequences when template authors are untrusted.
10. **"SSTI and XSS are the same."** Parsers, execution timing, and defenses differ.
11. **"Not seeing 49 means it is safe."** A single probe does not prove anything about other engine syntaxes, paths, and sinks.
12. **"Valid JSON data is sufficient."** JSON parsing does not replace schemas, resource authorization, or source policies.
13. **"AI-generated template content looks right."** AI output remains an untrusted source for execution decisions.
14. **"Caching rendered output is faster so no policy is needed."** Caching can mix up sources across tenants or prolong the lifetime of revoked templates.

## 33. Practice scenarios

**Scenario A — Username contains `{{ 7 * 7 }}`.** Backend renders template `Hello {{ name }}` once with `name` set to that string. Is this SSTI?

**Analysis:** No, if data is passed as a value and not re-parsed. The engine must display the literal string; still check the output context.

**Scenario B — Concatenating name into source.** Backend constructs `"Hello " + name` then calls `from_string(...).render()`. Analyze the flaw?

**Analysis:** Data became template source; the parser can evaluate user-supplied syntax. Use an approved template with `{{ name }}` and `render(name=name)`.

**Scenario C — Autoescape enabled.** Dev thinks the autoescape config is enough to accept raw user-submitted templates.

**Analysis:** No. Autoescape protects HTML output in appropriate contexts; it does not prevent template expressions from executing on the server.

**Scenario D — Template stored in database.** Worker fetches a customer-entered `message` row and uses it as email template source.

**Analysis:** This is potential second-order SSTI. Store `message` as data and render inside a server-selected email template.

**Scenario E — Letting admins edit email content.** Admins can edit title/body, but must not access every tenant's data. Can full Jinja source editing with a context containing DB/session be opened?

**Analysis:** No. That grants execution privileges beyond need; use a schema builder or template subset, narrow context, separate editor/publish permissions, and isolation if source authoring must be allowed.

**Scenario F — Handlebars is used.** Client can send template source; the engine supports a custom helper querying internal reports.

**Analysis:** Helper capabilities and permissions must be evaluated. Risk is not necessarily arbitrary code execution, but the template author can influence helpers or access data outside the contract.

**Scenario G — Double rendering.** Pass 1 inserts user data safely; pass 2 compiles the entire output as source.

**Analysis:** Pass 2 is where data is promoted to source; redesign so output containing untrusted data is not compiled.

**Scenario H — No SSTI, yet XSS exists.** Reviewed template uses `{{ comment | safe }}` with raw user HTML.

**Analysis:** Browser XSS risk when HTML is not sanitized/escaped. This is not evidence of SSTI; a separate output policy is needed.

**Scenario I — Selecting template name via URL.** User A passes tenant B's template ID and the backend renders successfully.

**Analysis:** This is a template selection authorization/cross-tenant data exposure issue. ID allowlists and tenant authorization checks are mandatory.

**Scenario J — AI suggests report template.** Model returns a full Jinja template proposing to call internal helpers.

**Analysis:** AI output does not inherently gain execution privilege. Server should accept a restricted schema/AST or require review, without compiling untrusted source in a privileged process.

## 34. End-of-lesson checklist

- [ ] Identified the **template engine/parser** and actual source compilation APIs.
- [ ] **Template source** is managed by reviewed code/registry, or belongs to a user-authored template feature with clear policies.
- [ ] Input from users, DB, files, admins, and AI is not directly concatenated into source in data-only features.
- [ ] No **double rendering** or compiling output containing untrusted data.
- [ ] Templates are selected from a **business ID allowlist**, not accepting arbitrary raw files/paths/template names.
- [ ] Permissions to select templates, edit/publish source, and view resources are separated.
- [ ] Template context holds a **minimal DTO**, without passing requests, sessions, DBs, or privileged service objects.
- [ ] Helpers/filters/partials/macros and include/extends are reviewed for side effects and data access capabilities.
- [ ] Autoescape is enabled for the right output types when appropriate; **autoescape is not confused with SSTI protection**.
- [ ] HTML text, attribute, URL, JavaScript, CSS, Markdown, and DOM contexts have separate output policies.
- [ ] User HTML is not marked `safe` without an HTML sanitizer and appropriate rich-content policy.
- [ ] If users are allowed to write templates, grammar/capabilities, context, data sources, and publish flows are restricted.
- [ ] Engine sandboxes are not treated as the sole security boundary; runtime/process isolation is evaluated when needed.
- [ ] Limits exist on source size, loops, output, duration, CPU/memory, and render frequency.
- [ ] Template cache keys/invalidation properly bind tenant, version, and policy, preventing unapproved source usage.
- [ ] Unit tests verify expression-like strings in data **are not executed**.
- [ ] Integration tests cover HTTP input, DB/queue-stored data, and multi-step rendering.
- [ ] Separate tests exist for SSTI, XSS, template selection, authorization, and resource exhaustion.
- [ ] Error handling/logs do not leak source/template internals, tokens, secrets, or unnecessary PII.
- [ ] After engine/helper upgrades or configuration changes, regression tests for the source/data boundary have been run.

## 35. Key takeaways

- **Template source** is syntax/logic parsed by the template engine; **template data** is values passed via context. The security boundary is **never letting data be promoted to source**.
- A string like `{{ 7 * 7 }}` can be **harmless text when treated as data**, yet evaluated if parsed as source in an engine with matching syntax.
- **SSTI** differs from **XSS**: SSTI occurs in the server-side template parser; XSS occurs when the browser interprets unsafe output. Autoescape helps in specific HTML contexts but **does not by itself prevent SSTI**.
- **Single-pass rendering from reviewed sources**, with template ID allowlists, narrow data DTOs, and resource authorization checks, is the preferred choice.
- If the product genuinely allows **user-authored templates**, that is a separately privileged capability requiring an engine capability policy, minimal context, resource controls, review/publish, and appropriate isolation.
- Data arriving from databases, admins, queues, files, or AI can still cause **second-order template injection** when later used as source.
- Layered defense consists of **source provenance, validation, authorization, contextual output encoding, resource limits, and behavioral testing**.
