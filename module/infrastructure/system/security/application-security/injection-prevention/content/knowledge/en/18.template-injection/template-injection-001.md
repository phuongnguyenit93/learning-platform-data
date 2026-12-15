# Server-side template injection: when data becomes server-side template code

## 1. What is server-side template injection?

**Server-side template injection (SSTI)** is a vulnerability that occurs when an application places untrusted data into **template source** or a template expression parsed and executed by a server-side engine. Instead of being displayed as an ordinary value, part of the sender-controlled content can be interpreted by the template engine as **syntax**, such as expressions, filter calls, property references, or directives for building content.

Template engines are used to generate HTML, emails, notifications, PDFs, reports, or documents. Engines may support variables, conditional expressions, loops, filters, template inheritance, and the ability to call certain objects/functions provided by the application. That very power creates risk if **an untrusted party gets to write content that the engine will compile/evaluate**.

For example, a Python application using Jinja2 to build a greeting:

~~~python
from jinja2 import Environment

env = Environment()

# Anti-pattern: client-supplied name is concatenated into TEMPLATE SOURCE.
def render_greeting_unsafe(user_name: str) -> str:
    template_source = "Hello " + user_name
    return env.from_string(template_source).render()
~~~

Suppose the client provides the character string:

~~~text
{{ 7 * 7 }}
~~~

In Jinja2, `{{ ... }}` is a template expression. When this string is placed directly into the **source** and then parsed by the engine, the result may contain `49` instead of the literal `{{ 7 * 7 }}`. This is a simple educational indicator of a broken data/syntax boundary; **it is not a claim that all template engines share the same syntax**.

A safer approach is to use a **fixed server-controlled template** and pass `user_name` as a **data variable**:

~~~python
from jinja2 import DictLoader, Environment, select_autoescape

env = Environment(
    loader=DictLoader({
        "greeting.html": "<p>Hello {{ user_name }}</p>"
    }),
    autoescape=select_autoescape(enabled_extensions=("html", "xml")),
)

def render_greeting(user_name: str) -> str:
    return env.get_template("greeting.html").render(user_name=user_name)
~~~

When `user_name="{{ 7 * 7 }}"` is passed into the safe function, the string is only displayed as data; the engine does not re-parse the variable's value as a new template. For HTML, autoescaping also handles a different risk class, **HTML injection/XSS**, but must not be considered the primary mechanism for preventing SSTI if input has already entered the template source.

This lesson belongs to the **Template injection** chapter of the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The overarching goal of the module is to prevent external data from becoming commands, queries, or executable syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection. **In SSTI, the critical sink is the server-side template compile/render step**.

### Learning objectives

After studying, you can:

1. Distinguish *template source*, *template context*, and *rendered output*.
2. Identify patterns where external data enters template syntax.
3. Distinguish SSTI from XSS and client-side template injection.
4. Use trusted templates with context variables and appropriate output encoding.
5. Handle scenarios involving dynamic template selection, email, PDF, CMS, and safe previews.
6. Understand the limits of autoescaping, sandboxes, allowlists, and render account privileges.
7. Design verifiable tests **without needing destructive payloads**.

## 2. How does a template engine work?

A template typically consists of **developer-defined syntax** and **data values filled in**. For example, a Jinja HTML template:

~~~html
<h1>Hello {{ display_name }}</h1>
{% if is_member %}
  <p>Thank you for becoming a member.</p>
{% endif %}
~~~

In the template above:

- `{{ display_name }}` is a template expression written by the developer.
- `{% if is_member %}` is a control structure written by the developer.
- The values of `display_name` and `is_member` are passed separately via the **render context**.
- The final HTML result is returned to the browser/email renderer/PDF converter.

~~~mermaid
flowchart TD
    A["Trusted template source<br/>managed by developer/approval process"] --> B["Template engine compile/parse"]
    C["External data<br/>form, DB, webhook, file"] --> D["Schema validation + authorization"]
    D --> E["Context variables"]
    B --> F["Render"]
    E --> F
    F --> G["Generated HTML/email/document"]
    H["External data concatenated into source"] --> I["Template parser evaluates<br/>externally controlled syntax"]
    I -. "SSTI" .-> F
~~~

**Boundary worth keeping:** a string with special characters or symbols resembling template syntax must remain **a value**, unless the user is using a separately designed and isolated *template creation* feature.

### 2.1. Three states to distinguish

| Component | Who should control it? | Risk if accepting raw input |
| --- | --- | --- |
| **Template source** | Developer or authorized and approved editor | SSTI: input becomes expressions/template code |
| **Render context** | Schema-conforming data, checked for source and permissions | Data disclosure if overly broad context is provided; XSS if displayed in wrong context |
| **Rendered output** | Generated by engine from template + context | XSS, HTML injection, unsafe PDF/Markdown consumption, injection at downstream sink |

In real applications, part of the context may contain order lists, account attributes, groups/roles, or URLs. These data items can be sensitive. If an untrusted template is granted access to the entire context or powerful objects, the consequences can increase significantly.

## 3. Where the vulnerability starts: putting data into template source

### 3.1. String concatenation before parsing

~~~python
from flask import request, render_template_string

# ANTI-PATTERN: do not use with external input.
@app.get("/welcome-unsafe")
def welcome_unsafe():
    name = request.args.get("name", "")
    return render_template_string("<h1>Hello " + name + "</h1>")
~~~

Here, the `name` value is concatenated into the source before being sent to the template engine. Even though the string is used in a simple-looking HTML snippet, the **render_template_string** step still parses template syntax. HTML autoescaping does not guarantee that a string concatenated into the source will be treated as data.

### 3.2. Passing variables into a fixed template

~~~python
from flask import request, render_template

@app.get("/welcome")
def welcome():
    name = request.args.get("name", "")
    if len(name) > 100:
        return {"error": "name too long"}, 400
    return render_template("welcome.html", display_name=name)
~~~

Contents of the application-owned `templates/welcome.html` file:

~~~html
<h1>Hello {{ display_name }}</h1>
~~~

Flask/Jinja renders context variables inside a server-selected template, without compiling the contents of `name` into a new template fragment. Note that proper contextual HTML encoding must still be selected and `|safe` must not be used indiscriminately.

### 3.3. Why escaping before concatenation is not the primary approach

There are three different contexts:

- **Template grammar**: the engine's expression delimiters, blocks, and filters.
- **HTML output**: text node, attribute, URL, JavaScript, CSS, or HTML fragment.
- **Application/business logic**: whether the data has the right type, permission, length, and intent.

HTML escaping handles the HTML output context; **it is not a general solution to make user-controlled template source safe**. Conversely, if you only filter `{` or `}`, you can corrupt valid data while still failing to cover all delimiters, features, and encodings across different template engines.

**Principle:** keep data in the role of a **render variable**; do not put data into template source hoping escaping/denylists will compensate.

## 4. Common environments where SSTI occurs

SSTI does not appear only in public HTML pages. The following flows are also worth reviewing:

| Feature | Sensitive step | External data example |
| --- | --- | --- |
| User greeting page | Building template source with strings | Display name from query string |
| Notification email | Building email template from customer values | Name, note, order number, webhook |
| CMS / landing page | Letting users edit content rendered by server engine | Post body, custom snippet |
| Report builder | Compiling client-submitted templates/expressions | Title, footnote, dynamic conditions |
| PDF from HTML | Using a template engine before generating PDF | Form content, description section |
| Support system | Generating preview of canned responses | Ticket content or macro |
| Multilingual documents | Fetching translations and re-rendering as templates | Localization strings from external sources |
| Real template-authoring feature | Users allowed to write template syntax | Template source and context access permissions |
| AI-generated output | Model generates HTML/templates "on demand" | Content generated by LLM |
| Background job | Reading content from DB, queue, CSV and rendering | Second-order input |

A data field may be **safely stored in SQL** but later read out and compiled as template source. This is the classic path of **second-order SSTI**: the bug does not trigger at storage time, but upon subsequent use.

## 5. Possible impacts of SSTI

Impact severity depends on **the engine, version, objects/functions exposed in context, sandbox, and process privileges**. Not every SSTI automatically leads to remote code execution, but letting input control template grammar is generally a serious issue.

### 5.1. Impact classes

1. **Altered rendered content.** User characters turn into expressions, altering the displayed data.
2. **Data disclosure via context.** The template may be supplied with user information, orders, configuration, or other objects not intended for the authoring actor.
3. **Unintended operations via template capabilities.** Some engines or extensions allow calling filters, helpers, methods, or accessing properties with side effects.
4. **File reading/process privilege abuse in weak configurations.** Depending on the engine and exposed objects, it may enable access to server-side resources.
5. **Code execution in cases capable of escaping template boundaries.** This depends on the engine/runtime and should not be assumed just because expression evaluation is observed.
6. **Denial of service.** Loops, recursive includes, heavy operations, or oversized output can consume CPU/RAM.
7. **Multi-tenant impact.** If the rendering worker has broad privileges and the context holds multi-tenant data, the impact can extend beyond the requesting account.

### 5.2. Assessing severity based on evidence

| Observation | Reasonable explanation | Cannot yet conclude |
| --- | --- | --- |
| String `{{ 7 * 7 }}` becomes `49` in an engine supporting that syntax | Indicates an expression from input was evaluated | RCE or file read is possible |
| Template returns context attributes that should not be visible | Risk of data disclosure | All server data is accessible |
| Template fails to parse with special strings | Possible source injection or format mismatch | Permissions/access were definitely altered |
| Preview processes slowly with complex templates | Potential overload/DoS vector | Data has been exfiltrated |
| Value containing `{{...}}` renders literally | Data may have passed properly through context variables | The entire system is free of SSTI |

Assessment must combine **the code path, the actual engine in use, test results, and deployment configuration** rather than relying on a single payload.

## 6. How does SSTI differ from XSS and client-side template injection?

Content entered from a form can cause different flaws depending on the **interpreter** it enters.

| Vulnerability | Where interpreted | Bad design example | Core mitigation |
| --- | --- | --- | --- |
| **SSTI** | Server-side template engine | Concatenating input into template source then rendering | Trusted template source, data variables, isolating untrusted templates |
| **XSS** | HTML/JavaScript in the browser | Rendering input into HTML/DOM with wrong context | Contextual output encoding, safe DOM APIs, appropriate sanitizer |
| **Client-side template injection** | Template compiler in the browser | User input becomes client template expression | Do not compile input as template; framework-safe binding |
| **SQL injection** | SQL parser/database | Concatenating input into query | Parameter binding, server-controlled SQL structure |
| **Prompt injection** | LLM/agent deciding actions from external text | RAG/tool output treated as authoritative instructions | Tool ACL, policy enforcement, provenance and permission checks |

SSTI can occur **before HTML reaches the browser**. A string might not cause XSS yet still be dangerous if it becomes a template expression on the server. Conversely, rendering data variables in a template safe from SSTI while misusing `|safe` or placing data improperly into a JavaScript context can still cause XSS.

### 6.1. Which layer does autoescaping address?

Autoescaping helps encode data characters when entering certain output contexts, especially HTML text/attributes under conditions supported by the engine. It **does not make compiling arbitrary template source safe**.

For example, in Jinja/Flask, if a server-managed template contains `{{ comment }}`, autoescaping can make HTML in `comment` appear as text. But if a developer calls `render_template_string(user_template)`, autoescaping does not prevent template expressions inside `user_template` from executing.

### 6.2. Do not use `safe`/raw output indiscriminately

Some engines provide filters or helpers to mark data as "safe" to skip escaping, such as `safe` in Jinja or similar APIs in other engines. Only use them for **content with trusted provenance and proper encoding/sanitization**, not to fix a display issue by granting an exemption to all user text.

**Fixing an SSTI spot does not mean XSS is fixed**; HTML output must be checked separately.

## 7. The most important defense: immutable templates, variable data

An architecture that is easy to evaluate for security has:

1. **A server-managed list of templates**, residing in the source repository or an access-controlled store.
2. **Template names chosen from an allowlist/enum**, not accepting arbitrary paths.
3. **Render context with simple data**, without accidentally exposing the whole application/session/config/DB connection.
4. **Input validation** by schema, length, enum, data relationships, and permissions.
5. **Contextual output encoding**: HTML, attribute, URL, JSON, plaintext email, PDF, etc.
6. **No step that re-compiles/re-renders results already containing user data**.
7. **Least execution privilege** and monitoring/limits.

~~~mermaid
flowchart LR
    A["Template ID from client<br/>restricted set of choices"] --> B["Allowlist mapping"]
    B --> C["Source-controlled template"]
    D["User data"] --> E["Validate + authorize"]
    E --> F["Minimal context object"]
    C --> G["Template engine"]
    F --> G
    G --> H["Output with proper encoding"]
    H --> I["Browser / email / PDF"]
~~~

### 7.1. Use an allowlist when the client selects a template

Wrong:

~~~python
# Unsafe if client picks an arbitrary template path/source.
template = env.get_template(request_data["template_path"])
~~~

Safer:

~~~python
TEMPLATE_CHOICES = {
    "welcome": "messages/welcome.html",
    "receipt": "messages/receipt.html",
    "reminder": "messages/reminder.html",
}

def select_template(template_key: str):
    if type(template_key) is not str:
        raise ValueError("Invalid template key")

    template_name = TEMPLATE_CHOICES.get(template_key)
    if template_name is None:
        raise ValueError("Unsupported template")
    return env.get_template(template_name)
~~~

This approach assumes **the template directory/loader has a trusted source**, preventing users from modifying template files. An allowlist prevents clients from specifying templates other than allowed ones; it does not by itself guarantee every template in the store is safe.

### 7.2. Do not use "ban curly braces" logic

If a user's input is a guide document containing `{{ name }}`, the application may need to display those characters literally. Blocking `{` or `}` breaks valid data and easily misses other syntaxes. **Placing data into a context variable** solves the root cause better.

## 8. Complete Python/Jinja2 example with trusted source

Assume an application sends an HTML email introducing a product. The template is managed by developers; `customer_name` and `product_title` are verified by the system and may contain special characters.

~~~python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape

TEMPLATES = {
    "welcome.html": """
        <h1>Hello {{ customer_name }}</h1>
        <p>Product of interest: {{ product_title }}</p>
    """,
}

env = Environment(
    loader=DictLoader(TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_welcome(customer_name: str, product_title: str) -> str:
    if type(customer_name) is not str or not 1 <= len(customer_name) <= 120:
        raise ValueError("Invalid customer name")
    if type(product_title) is not str or not 1 <= len(product_title) <= 240:
        raise ValueError("Invalid product title")

    template = env.get_template("welcome.html")
    return template.render(
        customer_name=customer_name,
        product_title=product_title,
    )
~~~

Points to understand:

- **Template source** consists solely of code-controlled literals (`TEMPLATES`).
- Data only passes through `template.render(...)` as variables.
- Autoescape is enabled for HTML, helping reduce the risk of data markup entering HTML output.
- `StrictUndefined` helps detect missing template variables; **it is not a sandbox or an anti-SSTI mechanism**.
- Length and type checks are *business input validation*, complementing the secure design.
- If rendering to **plaintext** or non-HTML output, choose the appropriate escaping/format for each case.

### 8.1. Testing that data is not re-parsed

~~~python
def test_user_input_stays_literal():
    value = "{{ 7 * 7 }}"
    output = render_welcome(value, "Notebook")

    # User string appears as data, not evaluated to 49.
    assert "{{ 7 * 7 }}" in output
    assert "Hello 49" not in output

def test_html_is_escaped_in_html_output():
    value = "<b>Customer</b>"
    output = render_welcome(value, "Notebook")

    assert "&lt;b&gt;" in output
    assert "<b>Customer</b>" not in output
~~~

These two tests verify **two different boundaries**: not compiling data into template expressions and not treating user HTML as markup. They do not yet cover other templates, other output contexts, or report/queue processing paths.

### 8.2. Do not render twice

A less obvious anti-pattern is:

~~~python
# Unsafe when result contains user text: re-rendering as template source.
first_output = env.get_template("welcome.html").render(customer_name=user_name)
second_output = env.from_string(first_output).render()
~~~

Even though the first render uses a context variable, the second render **promotes output already containing external data into source**. Strings like `{{ ... }}` in user input can be evaluated in the second pass. You must remove the re-compilation step, or replace the pipeline with template sections clearly designed from the outset.

## 9. Flask: comparing render_template and render_template_string

In Flask, `render_template("name.html", **context)` typically loads a template from a template loader. `render_template_string(source, **context)` compiles the **source string** passed in. **The render_template_string API itself is not wrong** if the source is developer-controlled; the danger lies in constructing the source from external data.

| Code pattern | Assessment |
| --- | --- |
| `render_template("hello.html", name=user_name)` | Good design direction if template file is trusted |
| `render_template_string("<p>{{ name }}</p>", name=user_name)` | Fixed template source: in principle still keeps data as a variable |
| `render_template_string("<p>" + user_name + "</p>")` | Wrong: data enters template source |
| `render_template_string(request.form["template"])` | Wrong if endpoint is not an isolated template-authoring system |
| `render_template(request.args["page"], ...)` | Needs allowlist and template source verification; can cause unintended template selection |

### 9.1. Data extracted from files/DB is still untrusted

If an email note is stored using a parameterized SQL query, saving to the DB may be safe against SQL injection. But when retrieving the note and passing it to `render_template_string(note)`, it has become **template source**. The prior SQL injection defense **does not protect** the Jinja sink.

Data must be classified by its **origin and current role** rather than marked "trusted" just because it passed through a database.

## 10. Other engines and general principles

Template engines differ in syntax, expression limits, and how permissions are set. Do not take a Jinja expression and conclude it will have the same effect in Twig, FreeMarker, Thymeleaf, Django templates, or Go templates.

| Engine / ecosystem | Situations needing review | Safe usage direction |
| --- | --- | --- |
| **Jinja2/Flask** | `from_string` or `render_template_string` receiving user input | Fixed template source; context variables; HTML autoescape |
| **Twig/PHP** | Source/dynamic template from request or uncontrolled CMS | Approved templates; variables; sandbox only in appropriate threat model |
| **FreeMarker/Java** | User-controlled template string being compiled | Templates from trusted store, minimal model; restrict object exposure |
| **Thymeleaf/Java** | Dynamic fragments, expressions/selections in template source | Server-controlled template locations/expressions, do not insert raw expressions |
| **Django Template Language** | Rendering a user-controlled template string | Do not treat restricted template syntax as a general-purpose sandbox |
| **Go html/template** | Parsing user text as template via `Parse` | Parse trusted templates; pass data via `Execute` |
| **Handlebars/Mustache** | User-controlled template source or powerful helpers | Fixed templates, restricted helpers, contextual output escaping |
| **EJS/Nunjucks** | Compiling/rendering source from user string | Do not let raw user text be source; control helpers and template loader |

**Risk level depends on the actual engine and extensions.** Some engines restrict expressions more than others; that helps reduce access to certain objects, but does not automatically make letting users compile arbitrary templates safe.

### 10.1. Go html/template example

~~~go
package example

import (
    "html/template"
    "io"
)

var greeting = template.Must(
    template.New("greeting").Parse("<p>Hello {{.Name}}</p>"),
)

func RenderGreeting(w io.Writer, name string) error {
    data := struct{ Name string }{Name: name}
    return greeting.Execute(w, data)
}
~~~

This snippet parses a **server-controlled template literal**, then passes the name as data. `html/template` has contextual escaping for HTML in supported contexts, but user strings must not be marked as `template.HTML` to skip escaping. Furthermore, if you do `template.New("x").Parse(userProvidedTemplate)`, external data again becomes **template source**, which must be evaluated under the authoring feature's threat model.

### 10.2. Design-level Java FreeMarker example

~~~java
// Conceptual pseudocode: template name is allowlisted, minimal data model.
String templateName = allowedTemplates.get(requestedTemplateKey);
if (templateName == null) {
    throw new IllegalArgumentException("Unsupported template");
}

Template template = freemarkerConfig.getTemplate(templateName);
Map<String, Object> model = Map.of(
    "customerName", validatedCustomerName,
    "orderNumber", authorizedOrderNumber
);

template.process(model, writer);
~~~

This is an API usage pattern; specific classes/imports/configurations depend on the **FreeMarker version**, template loader, object wrapper, output escaping approach, and Java framework. Do not supply the entire request/session/DB connection as the data model if the template does not need it.

## 11. Template sandbox: when is it needed and why is it not enough?

There are products where **customers actually get to write templates**, such as email marketing systems or document generation tools. In that case, "do not accept templates from users" no longer satisfies all requirements. This must be treated as a **restricted program execution feature**, not an ordinary text string.

Some engines provide a **sandbox mode** or mechanisms restricting access to attributes, methods, filters, tags, and helpers. A sandbox can reduce the capabilities of untrusted templates, but caution is required:

- A sandbox may have **limits/bypasses** depending on version or extensions.
- A context containing objects with sensitive methods or properties still creates a risk surface.
- Templates can cause **CPU/memory exhaustion** even without accessing privileged resources.
- Custom filters/helpers with side effects can still break boundaries.
- Including/importing templates from an uncontrolled loader can expand privileges.
- HTML escaping and sandboxing solve **two different problems**.

### 11.1. Recommended architecture for user-written templates

1. **Separate the authoring system** from trusted internal rendering paths.
2. **Use a restricted DSL/set of tags/variables** when the need is only placeholder substitution and simple loops.
3. **Only expose necessary data** to the template; do not pass framework objects, requests, configs, or secrets.
4. **Restrict template/include sources** using a controlled loader.
5. **Use maintained engines and sandboxes**, apply patches, and do not arbitrarily allow attributes/methods.
6. **Run an isolated worker** with minimal file/network privileges, timeouts, CPU/RAM/output limits, and concurrency caps.
7. **Enforce authorization checks** before supplying tenant data to the rendering worker.
8. **Validate rendered output** for the right context and enforce size limits.
9. **Audit and establish publishing workflows** for high-impact templates (bulk email, sensitive PDFs, public pages).

If sufficient isolation cannot be guaranteed, consider **not providing template programming** and instead using configuration fields or widgets/blocks chosen from a controlled set.

## 12. Do not put privileged objects into the render context

A template with an untrusted source becomes riskier if the context contains objects capable of performing actions:

~~~python
# Anti-pattern: untrusted template is given an overly broad data model.
context = {
    "request": request,
    "app": app,
    "db": database_session,
    "config": settings,
    "user": authenticated_user,
}
~~~

Even if the engine only allows a subset of expressions, exposing behavior-rich objects creates opportunities to reach attributes/methods beyond what is needed. A better approach is **schema-restricted primitive DTOs/dicts**:

~~~python
# Only data needed for display, with verified permissions.
context = {
    "customer": {
        "display_name": validated_display_name,
    },
    "order": {
        "reference": authorized_order_reference,
        "total_minor": authorized_total_minor,
    },
}
~~~

**Context minimization** is useful even for trusted templates: it reduces the chance of accidentally printing secrets via bugs in template files or custom helpers. However, for user-written templates, it is **not a complete sandbox**; execution and loader limits are still required.

### 12.1. Multi-tenant data

A worker rendering documents for tenant A must not receive tenant B's record list "for convenience." Regardless of whether the template source is trusted, resources must be authorized before building the context.

For example, rendering a receipt for an order requires looking it up using `tenant_id` from the authenticated session and an authorized `order_id`. Parameter binding prevents SQL injection at the query step, while **authorization** ensures another tenant's data is not placed into the context; finally, trusted template source prevents SSTI.

## 13. Dynamic template selection, includes, and template loaders

A common design lets users select `template_name`. This is a **render structure** choice, not a display value. One must distinguish:

- Client selects a **predefined template ID** in an allowlist.
- Client selects a **template filename/path** read directly by the loader.
- Client sends **the entire template source** for the engine to compile.

These three cases have different trust levels.

### 13.1. Defending selection and includes

- Map user-supplied IDs to fixed template paths.
- Do not let users pick admin templates, internal emails, or sensitive files outside their permissions.
- Loaders must only read trusted directories/bundles; protect symlinks, write permissions, and paths.
- If templates allow `include`/`extends`, restrict imported templates by feature.
- If there is a library of components/template partials, avoid accepting raw paths or URLs from clients.
- Block template rendering from fetching sources from remote servers unless strictly required; if required, evaluate SSRF and provenance.

**Do not use HTML escaping to protect a template name**, because it is a **path or identifier**, not HTML text.

## 14. Double rendering and second-order SSTI

A system can create SSTI even if on the first pass data is only passed through a context variable.

~~~python
# Anti-pattern: re-rendering output that already contains external data.
html = env.get_template("wrapper.html").render(note=user_note)
return env.from_string(html).render()
~~~

If `wrapper.html` contains `{{ note }}` and the user note has template syntax, the first render can put that string into the output; the second render can **interpret that output as source**.

Similar scenarios:

- Email pipelines: one service generates content, another service re-renders it with an engine.
- CMS stores a body and a background job later compiles it as a template.
- Localization systems pass external translation content through the engine again.
- PDF generation services render HTML once and then use another template engine.
- AI output is saved as a "template" to be executed again.

### 14.1. Design rule

**Once content containing untrusted data has been rendered, do not compile it again as template source.** If multiple stages are needed, design each stage with **trusted templates and separate data**, or use an intermediate data structure (JSON/restricted AST) instead of rendering text and re-parsing it.

### 14.2. Data stored in DB is not automatically trusted

Using parameterized SQL queries stores strings safely against SQL injection, but when retrieving that string to use as template source, a new boundary emerges. **Trust origin is not upgraded merely because data passed through a database, queue, or cache.**

## 15. Autoescape, contextual encoding, and post-render output

An application that prevents SSTI can still suffer from **XSS** if data is displayed improperly in HTML. Therefore, in addition to not compiling user input into template source, one must examine the **output context**.

| Output context | What to do |
| --- | --- |
| HTML text node | Enable HTML autoescape, avoid indiscriminate raw HTML |
| HTML attribute | Context-properly encode attribute, enclose in quotes, control attribute names |
| URL in HTML | Check scheme/destination; URL policy and attribute encoding |
| JavaScript data | Use dedicated JSON serialization, avoid text concatenation into JS code |
| CSS | Avoid injecting raw CSS/selectors from input without a sanitizer/allowlist |
| Plaintext email | Does not need HTML encoding like HTML; still needs header safety if values enter metadata |
| Markdown | Must know whether the Markdown renderer allows raw HTML |
| PDF/HTML conversion | Render data in the right context, control resource loading and external URLs |

### 15.1. When rendering HTML from data allowing rich text

If business requirements allow users to author rich text, **do not turn rich text into server-side template source**. Use a sanitizer with a clear tag/attribute/URL policy at the HTML display point, or store a restricted rich-text AST and render it with a trusted component. An HTML sanitizer does not replace a template sandbox, and a template sandbox does not replace an HTML sanitizer.

### 15.2. Do not fix SSTI with CSP

Content Security Policy (CSP) can help mitigate certain browser XSS paths when configured properly, but **SSTI happens on the server before CSP has any effect**. CSP is not a barrier preventing Jinja/FreeMarker/Thymeleaf engines from evaluating user-controlled source.

## 16. What role does input validation play?

Validation does not replace the source/data boundary, yet remains important:

- Correct type: name field must be a string, flag must be boolean, lists must have bounds.
- Length limits to prevent oversized output or unnecessary CPU/RAM usage.
- Allow an explicit set of template IDs, locales, presets, and formats.
- Reject variables not belonging to the feature's schema.
- Check authorization before placing sensitive data into the context.
- When user-created templates exist, restrict syntax/language, depth, loops, and AST size by design.

**Do not** turn validation into a denylist of symbols like `{{`, `{%`, or engine-significant keywords. That is both error-prone across engine versions and breaks legitimate text containing template-like syntax that needs to be displayed literally.

### 16.1. When is an allowlist truly effective?

- **Template selection**: `welcome`, `receipt`, `reminder`.
- **Format**: `html`, `plain`, or `pdf` if supported by the system.
- **Locale**: language codes published by the application.
- **Placeholder keys**: `customer_name`, `order_number`, `total` for a restricted "fill-in-the-blank" tool.
- **Operation**: creating previews, sending drafts, or exporting PDFs with different permissions.

An allowlist is a **structural** decision. Free-text values such as full names/notes still go through context variables without stripping braces to prevent SSTI.

## 17. Safely testing for SSTI

Payloads that execute commands, read files, or access secrets are not needed to prove that an input is parsed as a template expression. Use an **isolated environment**, dummy data, and harmless expressions supported by the engine.

### 17.1. Testing matrix

| Scenario | Input / condition | Invariant to verify |
| --- | --- | --- |
| Jinja expression-like string | `{{ 7 * 7 }}` | In a data variable: displayed literally, not turned into 49 |
| Block-like string | Text containing `{% if ... %}` | Does not create a new control branch from user text |
| Text with braces | `{{ customer_name }}` in a note | Not re-compiled |
| HTML from user | `<b>hello</b>` | Encoded/sanitized per the HTML output contract |
| Unicode | Vietnamese names, emoji, combining characters | Preserves data in proper encoding |
| Oversized input | String exceeding limit | Rejected before render |
| Template name outside enum | `unknown` or arbitrary path | Rejected |
| Content from DB | Saved note later used in email | Data only, not rendered a second time |
| Missing context | Template requires absent variable | Clear error without leaking stack trace |
| Context with tenant B data | Tenant A actor renders document | Does not receive/return unauthorized data |
| User-authored template | User-composed source | Runs in restricted feature/sandbox, no privileged objects |
| Oversized template loop | Large array data or complex template | Resource/time/output limits applied |
| Logs/exceptions | Parse or render error | Does not leak sensitive template source, tokens, or secrets |

### 17.2. Testing render context with Jinja

~~~python
from jinja2 import DictLoader, Environment, select_autoescape

env = Environment(
    loader=DictLoader({
        "message.html": "<p>Note: {{ note }}</p>"
    }),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
    ),
)

def render_note(note: str) -> str:
    return env.get_template("message.html").render(note=note)

def test_template_like_text_is_data():
    payload = "{{ 7 * 7 }}"
    output = render_note(payload)

    assert "{{ 7 * 7 }}" in output
    assert "Note: 49" not in output

def test_html_like_text_is_escaped():
    output = render_note("<b>Hello</b>")

    assert "&lt;b&gt;" in output
    assert "<b>Hello</b>" not in output
~~~

This test proves **specifically the `render_note` path** with Jinja configured as above. Do not use it to conclude that other endpoints or another engine are definitely safe. When the product uses custom template loaders, custom filters, or distinct autoescape settings, that exact configuration must be tested.

### 17.3. Checking code paths instead of only comparing outputs

A black-box test may fail to observe all processing paths. Code review should look for:

- `from_string`, `render_template_string`, `Template(source)`, `Parse(source)`, or equivalent compile methods.
- String concatenation, formatting/interpolation **before** the compiler receives the source.
- Second-pass rendering from output or from text already containing user data.
- Dynamic template/partial/include selection paths.
- Custom helpers accepting powerful objects or arbitrary paths.
- CMS/email/report jobs running with template sources editable by unauthorized parties.

Instead of mechanically blocking by API name, you must know **where the argument passed to the compiler originates**. `from_string` with a fixed literal may be valid; `get_template` with a client-writable loader remains dangerous.

## 18. Real-world scenario: multi-tenant email preview

Suppose a system allows support staff to generate an email preview before sending. The client sends:

~~~json
{
  "template_id": "receipt",
  "order_id": "ord_123",
  "note": "Thank you for your order"
}
~~~

### 18.1. Flawed design

The backend takes `note` and concatenates it into the template source before rendering:

~~~python
# UNSAFE: note becomes part of the template source.
source = "<h1>Receipt</h1><p>" + request_data["note"] + "</p>"
html = jinja_env.from_string(source).render(order=order_object)
~~~

If `note` contains template expression syntax, the engine can evaluate it in the context containing `order_object`. This creates a vulnerability even if `note` was validated as a string and stored in the DB beforehand.

### 18.2. Better design

The server maps `template_id` to an **approved template**, fetches the order per actor permissions, and passes `note` as a value:

~~~python
TEMPLATE_MAP = {
    "receipt": "emails/receipt.html",
    "reminder": "emails/reminder.html",
}

def preview_email(actor, request_data, order_repo, env):
    template_id = request_data.get("template_id")
    template_name = TEMPLATE_MAP.get(template_id)
    if template_name is None:
        raise ValueError("Unsupported template")

    note = request_data.get("note", "")
    if type(note) is not str or len(note) > 500:
        raise ValueError("Invalid note")

    # Implementation must verify tenant/owner and return a restricted DTO.
    order = order_repo.find_authorized_order(
        actor, request_data["order_id"]
    )

    template = env.get_template(template_name)
    return template.render(
        order_reference=order.reference,
        order_total_minor=order.total_minor,
        note=note,
    )
~~~

Developer-managed `emails/receipt.html` template:

~~~html
<h1>Receipt {{ order_reference }}</h1>
<p>Total: {{ order_total_minor }}</p>
<p>Note: {{ note }}</p>
~~~

HTML autoescaping must be enabled in the engine configuration. `order_repo.find_authorized_order` is an illustrative business API, not a built-in library; the implementation must enforce tenant, owner/role, and order state constraints. If `note` requires rich text, use a sanitizer/rich-text AST with its own policy, rather than compiling it into a template.

### 18.3. Things to test

1. `note="{{ 7 * 7 }}"` remains text, not becoming `49`.
2. `note` with HTML is handled according to the output contract.
3. `template_id` outside the enum is rejected.
4. An actor from tenant A cannot preview an order from tenant B.
5. Order data in context includes only the fields needed for the template.
6. Preview does not send emails, create payment side effects, or alter state.
7. HTML output is not rendered through a template engine a second time.
8. Full notes or data models containing customer information are not logged on error.

## 19. Architecture for a "user-written template" tool

If the product requirement is for customers to **define wording and placeholders**, risk can be reduced by **not letting them write a full template language**.

For example, a restricted template DSL:

~~~json
{
  "title": "Your order",
  "body_blocks": [
    {"type": "text", "value": "Hello"},
    {"type": "field", "name": "customer_name"},
    {"type": "field", "name": "order_reference"}
  ]
}
~~~

Server:

- Validates the schema of each block.
- Only allows `field.name` within the permitted enum.
- Checks corresponding data access permissions.
- Produces output using a dedicated renderer, without re-parsing raw text into Jinja/FreeMarker source.
- Applies contextual output encoding.
- Limits block count, depth, output size, and processing time.

This approach can fulfill many content personalization features without **handing a template programming language** to editors. If loops, conditionals, and powerful helpers still must be allowed, isolation and auditing requirements must increase accordingly.

## 20. Defense in depth

| Layer | Measure | Role |
| --- | --- | --- |
| **Template source** | Use only trusted sources or a restricted DSL | Prevents input from becoming template grammar |
| **Input schema** | Type, length, enum, null/empty semantics | Blocks malformed data, reduces render load |
| **Template selection** | Allowlist mapping, trusted loader | Prevents selecting unintended templates/paths |
| **Render context** | Minimal DTO, do not expose powerful objects | Reduces data/capabilities open to abuse |
| **Authorization** | Tenant/resource/role checks before context | Prevents reading unauthorized content |
| **Output encoding** | Autoescape and contextual encoding | Reduces XSS when displaying results |
| **Sandbox** | Restrict engine, helpers, files, network | Reduces impact if template writing is allowed |
| **Resource limits** | CPU, memory, timeout, output size, concurrency | Prevents DoS from complex templates |
| **Dependency hygiene** | Update engines, extensions, loaders | Reduces implementation vulnerability risk |
| **Observability** | Trace ID, template ID, duration, error category | Investigates issues without leaking secrets |

**CSP, WAFs, and character denylists do not replace these core layers.** A WAF may assist in detecting certain attack patterns, but cannot guarantee that untrusted data will not reach the server-side template compiler.

### 20.1. Limiting process privileges

If an engine can call helpers or access files, the privileges of the rendering process affect the severity. For user-authored templates, one must account for filesystem isolation, network restrictions, secrets exposure, CPU/RAM limits, and concurrent render counts. Do not render arbitrary templates in the same process holding all privileges and secrets of the main application merely because a sandbox flag was enabled.

## 21. Common misconceptions

**"The template engine automatically escapes HTML, so SSTI is impossible."** No. HTML escaping handles HTML output; SSTI occurs when data is compiled as **template source**.

**"SSTI and XSS are the same thing."** No. SSTI runs in the server-side engine; XSS runs in the browser context. A single flow can suffer from both.

**"Blocking `{{` and `{%` is enough."** No. Syntax varies across engines, encodings/normalizations exist, and legitimate strings need to display literally. The primary approach is not compiling data.

**"`render_template_string` is always dangerous."** No. Passing a trusted literal template source and user data via context can be valid; the flaw lies in **the source of the content the compiler receives**.

**"`get_template` is always safe."** Not if users can pick an arbitrary template path or the loader reads content editable by less-trusted parties.

**"With a sandbox, user templates can do no harm."** No. Sandboxes have version-dependent limits/weaknesses, and complex templates can still exhaust resources. Isolation, context limits, and runtime controls are needed.

**"Strict input validation alone is enough."** Length/type validation does not automatically prevent `{{...}}` from becoming a template expression if input continues to be concatenated into source.

**"The string was saved with prepared SQL so it can be freely re-rendered."** No. Data passes through SQL safely but becomes SSTI if used as the source of a template engine.

**"The engine evaluating an arithmetic expression definitely means RCE."** That cannot be concluded. It proves expression evaluation in a specific context; stronger impact must be verified via engine/runtime capabilities and actual privileges.

**"Disabling JavaScript in the browser will prevent SSTI."** No. Templates are interpreted on the server before sending the result.

## 22. Code review checklist

1. **Template source origin:** Is any data from HTTP, webhooks, DB, queues, files, CMS, or AI compiled/rendered as template source?
2. **Compiler sinks:** Are `from_string`, `render_template_string`, `Template(...)`, `Parse(...)`, expression eval, or equivalent APIs used?
3. **Entry point:** Is input passed as a context variable or concatenated/interpolated before calling the engine?
4. **Double rendering:** Is output already containing user data compiled into a new template?
5. **Template selection:** Do names/paths/partials/includes have an allowlist and trusted loader?
6. **Data model:** Are requests, configs, DB connections, sessions, privileged helpers, or secrets exposed?
7. **Authorization:** Are tenant/resource verified before loading data into context?
8. **Output:** Is autoescape right for the HTML context; are URL/JS/HTML attributes and rich text handled per contract?
9. **User-authored templates:** Is there a restricted DSL or an isolated sandbox/worker, least privilege, and limits?
10. **Limits:** Are source length, AST depth, loops, render duration, output size, and concurrency bounded?
11. **Errors/logs:** Do parse/render errors leak template source, stack traces, data models, or secrets?
12. **Versions:** Are template engines, sandboxes, and custom extensions managed/updated?
13. **Regression:** Are there tests showing harmless expressions appear literally in data, HTML escaping tests, and multi-tenant tests?
14. **Next sink:** Is output passed into SQL, shell, HTML, PDF, or LLM/agents without checking the new context?

## 23. Practice exercises

### Exercise 1 — Find the right trust boundary

~~~python
source = "<h2>Hello " + request.args["name"] + "</h2>"
html = env.from_string(source).render()
~~~

**Task:** Point out the exact moment data turns into template source. Rewrite using a trusted template and context variable; state the distinct role of HTML autoescaping.

### Exercise 2 — Testing without dangerous payloads

An application uses Jinja2 to generate notifications. Write a test using the string `{{ 7 * 7 }}` as user name data. Should the correct result keep the string intact or become `49`? Why does this test not by itself prove there is no SSTI on every endpoint?

### Exercise 3 — Double rendering

One service calls `template.render(note=user_note)` and another service calls `from_string(rendered_text).render()`.

**Task:** Explain why the first render may be safe while the second is dangerous. Redesign the pipeline using trusted templates at each stage or an intermediate data object.

### Exercise 4 — User-authored templates

A platform lets customers author emails with conditionals and loops. Customers must not view another tenant's data.

**Task:** Propose a DSL/allowlist or sandbox, minimal context DTO, CPU/RAM/output quotas, filesystem/network privileges, and tenant isolation tests.

### Exercise 5 — SSTI and XSS

A note field contains HTML and characters resembling template expressions. The application fixed the flaw by passing the note as a context variable, but the template still has `{{ note | safe }}`.

**Task:** Distinguish how SSTI risk has been reduced, what XSS risk remains, and how to use appropriate HTML output encoding/sanitization.

## 24. Summary

**Server-side template injection** occurs when an application **promotes untrusted data into template source** for a server-side engine to interpret as expressions or directives. The most important protective boundary is: **template structure is controlled by trusted code/sources, while external input only passes through the render context as data**.

Do not treat HTML escaping, character denylists, or a sandbox flag as substitutes. Use **fixed templates/trusted loaders, allowlist mappings for template selection, minimal contexts, tenant/resource authorization, contextual output encoding, and tests against double rendering**. If the product actually lets users write templates, treat that as a restricted language-execution feature, designing a DSL or an isolated low-privilege worker with resource limits.

This is also the overarching principle of injection prevention: data safe in SQL is not automatically safe when placed into a template; template output is not automatically safe when placed into HTML, shell, or an agent. **Every time data reaches a new interpreter/sink, the application must maintain the proper data–syntax boundary and check permissions for that context.**
