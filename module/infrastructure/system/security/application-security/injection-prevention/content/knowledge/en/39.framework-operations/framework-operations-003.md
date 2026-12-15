# Framework template config: configuring template engines and frameworks safely against injection

## Learning Objectives

After completing this lesson, learners will be able to:

1. Identify the **boundary between template source and template data** in web applications, APIs, emails, reports, and server-side rendering systems.
2. Explain why configurations for **template loader, autoescaping, helper/filter registry, sandbox, error handling, debug, and filesystem access** directly affect Server-Side Template Injection (SSTI) and XSS risks.
3. Distinguish **template injection** from **HTML/JavaScript injection**, **SQL injection**, and **prompt injection**, along with their corresponding defense principles.
4. Configure and evaluate secure settings in **Jinja2/Flask, Django Templates, Twig, Handlebars, EJS, and Thymeleaf**, while recognizing raw output APIs in Blade/React.
5. Verify that template filenames/selectors come from a **server-defined allowlist**, rather than raw client paths, URLs, or template bodies.
6. Understand the limits of **autoescaping**, especially for HTML attributes, URLs, JavaScript, CSS, rich HTML content, and non-HTML output formats.
7. Control **template helpers, filters, macros, includes, partials, reflection, dynamic expression evaluation**, and capabilities accessible to templates.
8. Design differences between **development** and **production** without losing injection protections during build/release.
9. Write **unit/integration tests** proving untrusted values are treated strictly as data, template source/loaders cannot be altered, and outputs match their contexts.
10. Build checklists for code review, monitoring, release gates, and incident response for template configurations in multi-tenant systems.

## 1. What is framework template config?

**Framework template config** is the set of settings and conventions determining:

- Where the framework fetches **template source** from.
- How the engine compiles and evaluates **template expressions**.
- In what form data is passed into the template.
- In which contexts output is **escaped or rendered raw**.
- Which **helpers, functions, object properties, filters, and includes** the template can access.
- Whether template/bytecode caching is enabled and how invalidation works.
- To whom logs, exceptions, debug tracebacks, and rendered outputs are exposed.
- Which files, networks, secrets, environments, and databases the render process can touch.

Profile page example:

```text
Trusted source file: templates/profile.html
Application data:   displayName = "<img src=x onerror=...>"
Output destination: browser HTML
```

A secure configuration aims to render the user's name **as text**, without turning the value into HTML markup or executed template code.

At the same time, if the client is allowed to submit **template source** for the engine to run, the risk shifts from output encoding to **SSTI / template-as-code execution**. Autoescaping does not govern all capabilities of template source.

## 2. Connection to Injection Prevention

The common root of the injection vulnerability family is **untrusted data being interpreted as syntax**:

```text
Untrusted input
  -> string interpolation / render API
  -> parser / template engine
  -> template expressions, functions, includes
  -> HTML/text/email/document output
```

Depending on where data flows, the risk differs:

| Where input enters | Typical risk category |
| --- | --- |
| **Template source** | SSTI: template expressions may be evaluated |
| **Template filename/path** | Dynamic template selection, traversal, unauthorized template disclosure |
| **Expression/helper identifier** | Invoking unauthorized capabilities |
| **HTML text/attribute output** | XSS if contextual encoding is omitted |
| **URL output** | `javascript:`/untrusted redirects/URL misuse without a scheme policy |
| **JavaScript/CSS output** | Script/style context injection if inserted improperly |
| **Email/CSV/Markdown output** | Context-specific content injection during export/render |
| **Logs/errors** | Leakage of template source, environment variables, sessions, or tenant data |

**No single autoescape configuration solves every sink.** For instance, Jinja2 autoescape for HTML reduces XSS risk in HTML text, but does not block code that compiles a user's template string with a high-capability engine.

## 3. Template source is code; template values are data

A sensible view:

```python
# Flask/Jinja2: template file is owned by the application.
return render_template(
    "profile.html",
    display_name=profile.display_name
)
```

Fixed template contents:

```jinja2
<h1>{{ display_name }}</h1>
```

Here `display_name` comes from data and is used strictly as a **value**. Conversely:

```python
# UNSAFE if raw_template comes from the client.
template = request.form["template"]
return render_template_string(template, user=user)
```

There is nothing wrong with `render_template_string` when the template literal is developer-owned; the bug is **template source crossing from an untrusted boundary**.

**Review rule:** label every render point with two independent questions:

- **Who is permitted to determine the template source?**
- **Who is permitted to determine the values and capabilities in the render context?**

If template source is controlled by a tenant admin, that is not “just data input”. You must design an **authoring code/DSL feature with dedicated permissions** or replace it with a safe document template language with narrow semantics.

## 4. Mapping trust boundaries

```mermaid
flowchart TD
    A["HTTP, DB, queue, uploaded data"] --> B["Type validation + authorization"]
    B --> C["Context DTO: approved fields only"]
    D["Reviewed template files in app package"] --> E["Trusted loader / template ID registry"]
    F["Admin/tenant-supplied template source"] --> G["Reject or restricted template capability"]
    E --> H["Configured template engine"]
    C --> H
    G --> H
    H --> I{"Output context"}
    I --> J["HTML text / attribute: contextual encoding"]
    I --> K["URL / JS / CSS: specialized policy"]
    I --> L["Email / PDF / CSV: destination controls"]
    H --> M["Safe errors + restricted telemetry"]
```

A **tenant-supplied template source** path must not be wired directly into the same engine that has access to all application objects/secrets. If business requirements mandate custom templates, use a **restricted language**, expose only typed permitted data, and isolate execution.

## 5. Classifying three template types in a product

| Category | Example | Typically appropriate policy |
| --- | --- | --- |
| **Trusted application template** | `templates/orders/detail.html` in deployment | Files/assets from reviewed build; render data |
| **Admin-configured selection** | Admin chooses “invoice-default” or “invoice-compact” | Enum/template ID allowlist + authorization |
| **User-authored template** | Tenant inputs markup/logic for email or report | Dedicated capability; avoid general-purpose engine, restrict DSL and isolate |

Allowing a user to edit an email template **does not imply** allowing them to invoke arbitrary engine functions/filters or read any application object.

**In multi-tenancy**, a template may belong to tenant A, yet the render context must never automatically expose tenant B's data just because a service account has access.

## 6. Framework settings with security impact

Checklist of setting groups:

1. **Template directory/loader:** root, search order, filesystem, package loader, follow symlinks, remote lookup.
2. **Extension/output format:** HTML, XML, plain text, Markdown, JSON, email.
3. **Autoescape default:** enabled properly for the output format?
4. **Raw output helpers:** `safe`, `raw`, triple braces, unescaped variants.
5. **Expression capabilities:** object access, methods, reflection, constructors, custom functions.
6. **Sandbox policy:** supported, allowed attributes/calls, resource limits, and assurance boundaries?
7. **Include/extends/partial:** can an arbitrary template path/name be chosen?
8. **Undefined variable behavior:** silent empty, warning, or strict failure?
9. **Error/debug:** traces, source excerpts, locals/context, developer tooling.
10. **Caching/reload:** template compilation, stale cache, and tenant boundaries.
11. **Runtime privileges:** filesystem, network, environment, secrets, process identity.
12. **Telemetry:** are raw templates/data/credentials logged?

**Distinguish “a configuration exists” from “a configuration takes effect”.** An autoescape setting on engine A does not necessarily apply to engine B used by the framework on another route.

## 7. Autoescaping: what does it protect?

In HTML rendering, **autoescaping** converts characters with markup meaning into appropriate representations when outputting data into HTML text/attribute contexts.

Example data:

```text
Value: <em>untrusted</em>
```

In an HTML text context, output should render as literal characters, e.g.:

```html
&lt;em&gt;untrusted&lt;/em&gt;
```

Instead of becoming an `<em>` element in the DOM.

**However:**

- HTML escaping is insufficient to validate URL schemes.
- HTML escaping does not make data safe if inserted into raw `<script>` JavaScript code or CSS.
- Autoescape can be bypassed by `safe`/`raw` helpers.
- A rich-text sanitizer library has a different policy from HTML escaping.
- A template engine may autoescape certain extensions but not others.
- Autoescaping does not prevent SSTI when the **template source** is chosen by an attacker.

**Goal:** combine **parser/context-appropriate output encoding** with a **template-source trust boundary**.

## 8. Unsafe example: disabling autoescape to “preserve formatting”

A developer sees HTML in data rendered as text and “fixes” it by disabling escaping:

```jinja2
{# UNSAFE if bio_html has not passed through a trusted sanitizer. #}
<div class="bio">{{ bio_html | safe }}</div>
```

In Jinja2, the `safe` filter marks content as **trusted** in HTML output without checking whether the markup is safe.

If business logic only needs text, it is better to write:

```jinja2
<div class="bio">{{ bio_text }}</div>
```

If business logic allows user-entered rich-text HTML, use an **HTML sanitizer with an allowlist of tags/attributes/schemes**, then mark the sanitized output as safe HTML in the right context. Never write custom regexes to “strip script tags” as a sanitizer.

**Do not assume from the name `safe` that it is a sanitization function.** It is normally a **trust marker** disabling escaping in that context.

## 9. Jinja2: configuring Environment by output format

Python/Jinja2 example for **application-managed template files**:

```python
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)

HTML_TEMPLATE_ROOT = "/opt/app/templates"

html_env = Environment(
    loader=FileSystemLoader(
        HTML_TEMPLATE_ROOT,
        followlinks=False,
    ),
    autoescape=select_autoescape(
        enabled_extensions=("html", "htm", "xml"),
        default_for_string=True,
        default=False,
    ),
    undefined=StrictUndefined,
    auto_reload=False,  # Suitable when files are immutable in deployment.
)

def render_profile(data: dict) -> str:
    template = html_env.get_template("profiles/detail.html")
    return template.render(display_name=data["display_name"])
```

**Why this configuration?**

- `FileSystemLoader` restricts template sources to the supplied root.
- `followlinks=False` prevents the loader from following symlinks during template lookup per supported config, though it does not replace filesystem permissions/authorization.
- `select_autoescape` enables escaping for the listed HTML/XML extensions; `default_for_string=True` applies to string templates if used.
- `StrictUndefined` raises an error on undefined variable references instead of silently dropping data, helping contract correctness.
- `auto_reload=False` fits immutable deployments and requires a rollout/invalidation process; development environments may enable reload separately.
- Template files still require **code review and tight write permissions**, because template source is code.

**Warning:** `StrictUndefined` is not an SSTI prevention mechanism. It only changes undefined-variable behavior. Nor does `autoescape` replace blocking untrusted template source.

## 10. Jinja2: separating HTML and plain-text render policies

An email may have both an HTML body and a plain-text body. Do not assume they share the same escaping behavior:

```python
from jinja2 import Environment, FileSystemLoader

text_env = Environment(
    loader=FileSystemLoader("/opt/app/text-templates"),
    autoescape=False,
)

html_env = Environment(
    loader=FileSystemLoader("/opt/app/html-templates"),
    autoescape=True,
)
```

This example illustrates only **two application-owned output contexts**:

- The plain-text engine disables HTML escaping because it emits plain text, yet still requires protection against **header injection**, log injection, or command/Markdown parser injection if results flow to other sinks.
- The HTML engine enables autoescape, yet values in JS/CSS/URL/attribute contexts still need specialized handling.
- Never choose the environment from a raw user parameter `type=html|text` if that bypasses validation/template whitelists.
- When sending multipart emails, MIME headers, filenames, and HTML bodies are **different grammars**.

**Plain text does not mean input became trusted.** It simply is not interpreted as HTML at the current stage.

## 11. Flask: `render_template` and `render_template_string`

In Flask using Jinja2, points to review:

```python
from flask import render_template, render_template_string, request

def safe_profile():
    display_name = request.args.get("name", "")
    return render_template(
        "profile.html",
        display_name=display_name,
    )

def unsafe_dynamic_template():
    # UNSAFE if the client controls template source:
    source = request.args["template"]
    return render_template_string(source)
```

The issue is not that an API name is **always** safe or dangerous; `render_template_string` can render a **trusted literal template**. However, it is a short path allowing untrusted source to be compiled/evaluated.

Review further:

- Do Flask extensions/custom filters register broad-privilege helpers?
- Can error handlers and debug mode leak tracebacks/template source/context?
- Are the template loader root and search order secure?
- Do static pages, email templates, and background jobs use a different engine?
- Can callers choose a dynamic template filename?
- Is `Markup(user_data)`, `|safe`, or raw HTML concatenation used anywhere?
- Can autoescape settings be overridden?

**Takeaway:** prefer fixed templates and pass data through context. Never build a “template preview” feature by feeding raw client strings into the trusted application Jinja environment.

## 12. Django Templates: autoescape does not replace permissions

Example Django view using application-owned template source:

```python
from django.shortcuts import render
from django.http import HttpResponseBadRequest

def profile_view(request):
    name = request.GET.get("name", "")
    if len(name) > 120:
        return HttpResponseBadRequest("Invalid name")
    return render(request, "profiles/detail.html", {
        "display_name": name,
    })
```

Template:

```django
<h2>{{ display_name }}</h2>
```

Django Templates enables **HTML autoescaping by default** in ordinary template contexts. Yet review:

- `{% autoescape off %}`.
- `|safe` and `mark_safe`.
- Do custom template filters return output marked safe?
- Are `format_html`/contextual output handling used according to contract?
- Do template loaders point to writable or out-of-scope directories?
- Is `DEBUG=True` exposing internals on deployment?
- Can users choose an arbitrary `template_name` or include path?

**Do not assume every Django deployment uses only Django Template Language.** A project may configure a **Jinja2 backend** or custom renderer, requiring separate checks of safety semantics/settings.

## 13. Twig (PHP): automatic escaping and `raw`

Twig example with application-owned template files:

```php
<?php
use Twig\Environment;
use Twig\Loader\FilesystemLoader;

$loader = new FilesystemLoader(__DIR__ . "/templates");
$twig = new Environment($loader, [
    "autoescape" => "html",
    "debug" => false,
    "strict_variables" => true,
    "cache" => "/var/cache/app/twig",
]);

echo $twig->render("profiles/detail.html", [
    "displayName" => $profileDisplayName,
]);
?>
```

Template:

```twig
<h2>{{ displayName }}</h2>
```

Review points:

- Does the autoescape strategy match HTML/XML/JS use cases?
- Is `|raw` used to bypass escaping on untrusted data?
- Do custom Twig functions/filters access the filesystem, network, app services, or secrets?
- Can untrusted principals write to or alter contents of loader/cache directories?
- Are template names taken directly from the request?
- If the Twig sandbox is enabled, does it truly restrict allowed tags/filters/functions/methods, and is it updated across framework version changes?
- Do cache paths and environment isolation separate tenants/trusted template sources?

**`Autoescape=true` does not make template source safe.** A client-supplied template can still call functions/filters permitted by the environment, not just emit HTML output.

## 14. Handlebars: escaped interpolation and raw output

In Handlebars, **double braces** are escaped interpolation in ordinary HTML contexts:

```handlebars
<h2>{{displayName}}</h2>
```

Whereas **triple braces** emit unescaped markup:

```handlebars
{{{htmlBody}}}
```

Review:

1. Are templates compiled from trusted source, or does anything compile raw input?
2. Are triple braces used to render user data?
3. Do custom helpers return `Handlebars.SafeString` from untrusted input?
4. Do custom helpers call filesystem/network/process APIs or render additional templates?
5. Are partial names/registered partials controllable by the client?
6. Is prototype/object property access affected by version/config or data objects?
7. Is a helper/templating library other than the standard Handlebars runtime in use?
8. Are template/data lengths, depth, and result sizes bounded?

**Do not equate escaped HTML interpolation with a safe sandbox for arbitrary user-authored templates.** Expression languages, helpers, and data objects must still be checked for permissions.

## 15. EJS (Node.js): templates capable of executing expressions/code

EJS (Embedded JavaScript Templates) allows embedding JavaScript into template source. Application-owned EJS template example:

```ejs
<h2><%= displayName %></h2>
```

By typical EJS conventions:

- `<%= value %>` outputs a value using the escape function (typically HTML escaping).
- `<%- value %>` outputs unescaped.
- `<% ... %>` runs JavaScript snippets inside the template.

Unsafe example if data comes from users:

```ejs
<!-- UNSAFE for raw user-controlled markup. -->
<div><%- biographyHtml %></div>
```

And far more dangerous regarding **source trust**:

```javascript
import ejs from "ejs";

// UNSAFE if rawTemplate comes from a client/tenant.
const output = ejs.render(rawTemplate, context);
```

**EJS template source is code with JavaScript capability**, not a safe mini-language for untrusted authors. Even with escaped output tags, compiling untrusted template source inside the application process has consequences far beyond XSS.

Review: `ejs.render`, `ejs.compile`, `renderFile`, custom escape functions, includes, template path controls, context objects, caching, and error logs. If the product needs editable email templates, **never give a full-capability EJS render engine to tenant text**; design a limited DSL/markup/merge-field alternative instead.

## 16. Laravel Blade: escaped versus raw HTML

In Blade, interpolation typically uses:

```blade
<h2>{{ $displayName }}</h2>
```

And the unescaped form:

```blade
{{-- UNSAFE unless $bioHtml is trusted sanitized HTML. --}}
<div>{!! $bioHtml !!}</div>
```

Review points:

- Use `{{ ... }}` for text instead of raw HTML.
- Where do `{!! ... !!}`, direct echo, or HTML string concatenation appear?
- Do custom components/directives mark output raw?
- Can view names/paths be chosen by the client?
- Is there any feature compiling/rendering Blade source from a database or request?
- Blade template source can contain expressions/PHP logic; users must never edit it as “data”.
- Where are template caches/compiled views stored, and who has write permission?
- Can production debug/errors expose view internals?

**HTML escaping protects HTML output** without automatically making every script/URL/CSS context safe. An escaped value placed into JavaScript source still requires separate context and serialization checks.

## 17. React/Next.js and SSR: templates are not only HTML files

In React, child text rendered via JSX is normally escaped:

```jsx
export function Profile({ displayName }) {
  return <h2>{displayName}</h2>;
}
```

Dangerous surfaces typically involve:

```jsx
// UNSAFE for raw user HTML.
export function Bio({ html }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: html }} />
  );
}
```

Review:

- `dangerouslySetInnerHTML` and raw DOM APIs.
- Server-side rendering and hydration: is data serialized into inline scripts?
- Do link URL values enforce a scheme/origin policy, not just escaping?
- Custom Markdown/rich-text renderers using raw HTML mode.
- Third-party components calling `innerHTML` or dynamic template compilation.
- Are strings converted into JS code, JSX source, or evaluated by bundlers/runtime?
- Do Server Components/SSR routes pass secrets/server-only values into props/client bundles?
- Does dynamic route/template selection enforce authorization before data fetch/render?

**React text-node escaping is not a sanitizer** and does not solve SSTI in other server-side engines. Nor may user-supplied JavaScript/JSX source be compiled as data.

## 18. Thymeleaf/Spring: `th:text` and `th:utext`

In Thymeleaf, the safer way to render text:

```html
<h2 th:text="${displayName}">Placeholder</h2>
```

The unescaped form carries risk if values are not cleaned:

```html
<!-- UNSAFE for raw untrusted markup -->
<div th:utext="${biographyHtml}"></div>
```

**Understand two layers**:

1. **Trusted template source** containing Thymeleaf/Spring expressions.
2. **Untrusted values** supplied via the model/context.

Any code path letting a user control the template name, expression source, or resolver path can cause template injection/traversal, not only XSS.

Review:

- Template resolver prefixes/suffixes and allowed resource locations.
- Text vs unescaped output processors.
- Spring Expression Language (SpEL) and dynamic expressions influenced by user input.
- Custom dialects, expression objects, and broad-privilege helpers.
- Template caches, template modes (HTML/TEXT/JAVASCRIPT/CSS), and error rendering.
- Actual Thymeleaf/Spring versions and effective expression restriction settings.

**Do not use value escaping to protect expression source.** If a user can alter the expression itself, switch to a typed DSL/allowlist and authorization.

## 19. FreeMarker and template engines with strong object access

FreeMarker is commonly used in Java web apps, emails, and report generation. Templates have expressions, directives, and data access through an object wrapper.

In an appropriately configured HTML output format, autoescaping can be enabled:

```ftl
<#ftl output_format="HTML" auto_esc=true>
<h2>${displayName}</h2>
```

Key review lessons:

- Ensure the effective output format is HTML when relying on HTML escaping.
- Never let user-provided template source run in a trusted environment.
- Restrict object wrappers, exposed methods, custom directives, and utility objects.
- Supply only DTOs with approved fields, never full services/HTTP requests/ORM entities.
- Disallow dynamic include/import beyond loader policy.
- Watch out for object construction/method exposure mechanisms and settings whose behavior changes across versions.
- Separate plain-text/HTML/XML/JSON handling by output format.
- Do not disable template error handling in production to silently emit corrupted output, nor leak stacks/context publicly.

**There is no single setting name applicable across every FreeMarker version.** Confirm the object wrapper, configuration version, and output format on the specific runtime before concluding a sandbox is safe.

## 20. Comparison table of critical configuration points

| Engine/framework | Default or safe path to verify | Items to audit |
| --- | --- | --- |
| **Jinja2/Flask** | Trusted template files; autoescape by extension/output | `from_string`/`render_template_string` on raw input, `safe`, loaders |
| **Django Templates** | HTML autoescape default in ordinary cases | `mark_safe`, `autoescape off`, custom filters, loaders |
| **Twig** | Explicitly configured HTML autoescape strategy | `raw`, custom functions/filters, sandbox policy |
| **Handlebars** | `{{value}}` escaped output | Triple braces, `SafeString`, helpers/partials, raw compile |
| **EJS** | `<%= value %>` escaped output | `<%- ... %>`, template-as-JavaScript, includes, `ejs.render` source |
| **Blade** | `{{ value }}` escaped | `{!! value !!}`, source compiler, custom directives |
| **Thymeleaf** | `th:text` for text output | `th:utext`, expression evaluation, resolvers |
| **FreeMarker** | Output format autoescape + DTO | Object wrapper, exposed methods, dynamic templates |
| **React SSR** | JSX child text escaping | `dangerouslySetInnerHTML`, SSR inline scripts, URL props |

**These rows are review guidance, not vendor guarantees.** Framework versions, adapters, plugins, and application-specific helpers can alter reality. When auditing, verify behavior with tests in the project.

## 21. Template selectors from requests: use an ID registry, not raw filenames

A valid use case is letting clients choose an invoice style:

```json
{
  "invoiceTemplate": "compact"
}
```

Avoid:

```python
# UNSAFE: path/template name chosen by the client.
template = env.get_template(request.json["template"])
return template.render(invoice=data)
```

Instead:

```python
TEMPLATE_IDS = {
    "standard": "invoices/standard.html",
    "compact": "invoices/compact.html",
}

def select_invoice_template(template_id: str):
    if not isinstance(template_id, str):
        raise ValueError("Invalid template ID")
    filename = TEMPLATE_IDS.get(template_id)
    if filename is None:
        raise ValueError("Unknown template ID")
    return html_env.get_template(filename)
```

Also verify:

- Is the user authorized to use the chosen template ID?
- Does the template belong to the permitted **tenant**, product tier, or transaction type?
- Every file path is a **server-controlled constant**.
- Do not fall back to raw template names when the map misses.
- Do not concatenate client path segments even after normalization.
- If template selection is stored in a DB/queue, the worker must still recheck policy before rendering.

**An ID allowlist restricts source selection**, yet template files must still be managed as trusted code assets.

## 22. Template loaders and paths: avoiding unintended traversal/includes

Loaders typically fetch templates from directories, packages, classpaths, or databases. Risks arise when input influences:

- Root directory or absolute filename.
- `../` traversal or path separators.
- Symlinks to other files.
- Remote includes or network lookups.
- Dynamic partial names/`extends`/`include` targets.
- Tenant-specific loaders falling back to a global template root.
- Search orders allowing an uploaded file to **shadow** an application template.
- URL/path normalization differences across Windows, POSIX, or Unicode.

Operational policy:

1. The root template directory is a server-owned path.
2. Filesystem permissions allow the runtime to **read**, never allowing users to upload into the same root.
3. Template IDs map to approved files; never parse raw client paths.
4. Never use a tenant-writable directory as source for a general-purpose engine.
5. Check symlink behavior and path races per loader/runtime.
6. Network loaders, if any, require destination allowlists, auth, and resource limits.
7. Cache keys must include template identity and tenant/version context where applicable.
8. Never disclose filename lists, root directories, or stack traces in errors.

**`path.resolve` or `normalize` is not authorization.** A path string under a root prefix can still resolve to a different filesystem object when symlinks/hardlinks/races exist.

## 23. Template include/extends and partials can widen permissions

Trusted template example:

```jinja2
{% extends "layout.html" %}
{% include "components/header.html" %}
```

If an include target comes from the user and the engine allows it, risks can include:

- Rendering a different template the user is not allowed to choose.
- Leaking source/data via debug output or include side effects.
- Reaching a template context containing more fields than expected.
- Accessing another tenant's template through the loader.
- Invoking an internal helper not intended for public rendering.

Right approach:

- Choose layouts/partials via a server-defined **enum registry**.
- Disallow raw paths/URLs.
- Isolate template loader scopes across privilege groups.
- Add negative tenant access tests.
- Ensure data passed to included templates is filtered/DTO-minimized.
- Audit custom include functions capable of reading arbitrary resources.

**An include path is not an ordinary data variable.** It is part of the **code/resource selection policy**.

## 24. Rendering context: do not pass full application objects

An anti-pattern:

```python
# DO NOT expose broadly when the template does not need it:
return render_template("mail.html",
    request=request,
    config=app.config,
    db=db,
    service=admin_service,
    user=user_orm_object,
)
```

If template source becomes controlled or an overly powerful helper exists, these objects can expose methods/secrets/capabilities. Even when template source is trusted, passing wide contexts complicates code review and increases error information leakage.

Better:

```python
mail_context = {
    "recipient_name": recipient.public_name,
    "action_title": approved_title,
    "action_url": safe_action_url,
    "expires_at_label": formatted_expiry,
}

template = html_env.get_template("mail/action.html")
html_body = template.render(**mail_context)
```

**Supply only required fields**; never pass request/session/config/secret store/database handles unless genuinely needed.

In multi-tenant systems, DTO construction must enforce **field-level authorization** and source ownership. A properly escaped template can still disclose data if the DTO supplies the wrong tenant.

## 25. Helper/filter registries are an execution surface

Template helpers can be as simple as currency formatting, or they can read files, make HTTP requests, or access application services.

A narrow registry:

```python
def format_amount_cents(value: int) -> str:
    if not isinstance(value, int):
        raise TypeError("Expected cents as integer")
    return f"{value / 100:.2f}"

html_env.filters["format_amount"] = format_amount_cents
```

Yet avoid helpers with overly broad capabilities, such as:

```text
dangerous helper examples:
  run_shell(command)
  read_file(path)
  fetch_url(url)
  query_database(sql)
  get_secret(name)
  render_arbitrary_template(source)
  evaluate_expression(code)
```

A developer may accidentally **expose a helper** in global context; if template source is untrusted, calling that helper creates an execution/sensitive-data boundary.

Checklist:

- Register minimal helpers per template family.
- Helpers must not accept arbitrary executables, SQL/LDAP filters, URLs, or paths unnecessarily.
- Do not automatically expose all methods on service objects.
- Validate arguments, authorize actions/objects, and enforce resource limits.
- Never let clients substitute helper names/operators via raw strings.
- Evaluate helpers as **capabilities**, not mere formatting utilities.
- Test helpers invoked indirectly from includes/partials.

## 26. Custom filters returning “safe HTML” must have their own policy

A filter may mark output as trusted HTML:

```python
# Caution: marking a raw value safe DOES NOT sanitize.
from markupsafe import Markup

def unsafe_mark_html(value: str):
    return Markup(value)
```

If rich text must be supported, the right design is:

1. Choose a maintained **HTML sanitizer** with tag/attribute allowlists.
2. Validate URL schemes, `src`/`href`, event handlers, embedded content, and CSS.
3. Define canonicalization/encoding before the sanitizer.
4. Avoid double-decoding or downstream transforms that undo safety.
5. Only after the sanitizer passes policy, construct the trusted HTML value/marker.
6. When output goes to a context other than HTML body, re-encode/validate for that context.
7. Maintain tests on inputs with markup/control characters and DOM semantics.
8. Assign an owner and regression tests for the sanitizer library/policy version.

**Never write custom regexes to “strip dangerous HTML”.** HTML parsers, DOM, URL, and CSS grammars have edge cases that blacklists easily miss.

## 27. HTML text differs from HTML attributes and URLs

A template may insert data in several positions:

```html
<div class="profile">{{ displayName }}</div>
<a href="{{ profileUrl }}">View profile</a>
<div data-label="{{ label }}">...</div>
```

Even if the engine autoescapes HTML, reviewers must also check:

- Are attributes always **quoted**?
- Do `href`/`src` have a scheme allowlist (`https:` or product-approved schemes) and origin policy where needed?
- Are `data-*` attributes read by browser/JavaScript code and passed into another HTML/URL/JS sink?
- Are values excessively long or containing control characters?
- Could URLs point to internal endpoints or untrusted uploaded content?
- Do target-blank links apply an appropriate `rel` policy?
- Is there a custom attribute builder concatenating strings outside the template engine?

**HTML escaping prevents certain ways of breaking HTML structure**, yet does not forbid a URL with a dangerous scheme or an unauthorized business redirect. URL validation and destination policy are a separate step.

## 28. JavaScript and JSON inside HTML: do not concatenate raw data into script source

Anti-pattern example:

```html
<script>
  // UNSAFE if userName is inserted raw into a JS literal.
  const userName = "{{ userName }}";
</script>
```

Do not assume HTML escaping automatically produces a safe JavaScript string literal. HTML and JavaScript parsers have different context/escaping rules.

Better direction:

- Pass values via a framework-provided JSON serializer safe for **HTML script embedding**.
- Or render text/data attributes escaped for their context and read them with DOM APIs.
- Never use raw string concatenation to build JavaScript source.
- Use `textContent` and safe DOM APIs in the browser, not `innerHTML` with user data.
- When embedding JSON in `<script>`, handle HTML end-tag sequences and proper serialization policies rather than calling `JSON.stringify` and inserting raw arbitrarily.
- Never use `eval`, `new Function`, or dynamic script compilation from template output.
- CSP helps as defense in depth, yet does not replace contextual encoding.

**Each framework has its own serialization helper**; verify behavior in the real deployment rather than copying an HTML escape filter into a script context and assuming safety.

## 29. CSS/style contexts and URL schemes

Templates sometimes generate CSS:

```html
<div style="color: {{ userColor }}">...</div>
```

Even if `userColor` is HTML-escaped, a business policy for CSS property values is still needed. If users do not need arbitrary CSS, use **enum-to-class**:

```python
COLOR_CLASS = {
    "blue": "theme-blue",
    "green": "theme-green",
    "gray": "theme-gray",
}

def choose_color_class(color: str) -> str:
    return COLOR_CLASS.get(color, "theme-gray")
```

In the template:

```html
<div class="{{ colorClass }}">...</div>
```

Notes:

- Class names must be server-owned allowed tokens.
- Never let users supply arbitrary CSS source.
- CSS URL values can trigger network requests and content exposure; enforce URL/style policies.
- CSS sanitizers differ from HTML sanitizers; never use `Markup` to bless CSS.
- CSP `style-src` reduces some risks yet does not completely solve semantic injection.

**Context-appropriate output encoding** determines safety; “HTML autoescaped” is insufficient when data becomes style source.

## 30. Template sandboxes: a restricting mechanism, not an absolute guarantee

Some engines provide a sandbox mode, such as Jinja2's sandboxed environment or Twig's sandbox policy. A sandbox can restrict what template source is permitted to do:

- Allowed tags, filters, functions.
- Attribute/property access restrictions.
- Invocation restrictions.
- Template loader boundaries.
- Object visibility.
- Resource/time/size limits where supported.

However:

1. Sandboxes are usually **mechanisms tied to engine semantics** and can have per-version bypass bugs.
2. Sandboxes **do not automatically provide OS process isolation**, CPU/timeouts, memory caps, or network egress controls.
3. Custom helpers or object wrappers can unintentionally expose capabilities beyond expectations.
4. A user-authored template can produce huge output or render very slowly even without reading secrets.
5. Never silently fall back from a sandbox to a full-feature engine on unsupported syntax.
6. Pin/update dependency versions and regression-test the policy.

**If business requirements do not require accepting user-authored template source, the safest choice is not compiling it.** If required, use a restricted DSL/isolated render service instead of treating a sandbox as the sole boundary.

## 31. Jinja2 sandbox: tested capability-limiting configuration

Illustrative Jinja2 sandbox example for a **managed set of templates**, without exposing arbitrary Python/application objects:

```python
from jinja2 import DictLoader, StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

approved_templates = {
    "notice.html": "<p>{{ message }}</p>",
    "title.html": "<h1>{{ title }}</h1>",
}

sandbox_env = SandboxedEnvironment(
    loader=DictLoader(approved_templates),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_approved_notice(template_id: str, data: dict) -> str:
    if template_id not in approved_templates:
        raise ValueError("Unsupported template ID")
    return sandbox_env.get_template(template_id).render(
        message=str(data.get("message", "")),
        title=str(data.get("title", "")),
    )
```

Note:

- `DictLoader` holds only application-supplied source, so **safety comes primarily from the source allowlist**, not assuming the sandbox is infallible.
- Context parameters are simple text only, not application service objects.
- The sandbox does not impose deadlines/CPU quotas or prevent another process from reading resources.
- `sandbox_env.is_safe_attribute` and callable policies are application-specific, yet improper overrides can reopen dangerous attributes/functions.
- Template resource costs (loops, output size) must be constrained if complex templates are allowed.
- If tenants can edit source, that is a **different design from this trust model** and requires separate isolation/capability review.

**Never use a sandbox to rationalize passing `db`, `request`, `config`, or a secret store into template data.**

## 32. Dev/prod: do not let debug settings become a vulnerability

Environments commonly differ:

| Setting | Development | Production |
| --- | --- | --- |
| Template auto-reload | Can be enabled for fast iteration | Consider disabling for immutable artifacts |
| Debug traceback | Shown in authorized development | Never expose details to clients |
| Template caching | May be low/disabled | Enabled with versioning & invalidation |
| Error display | Detailed for authorized developers | Public code, correlation ID |
| Template source | Controlled local files | Trusted build/package artifact |
| Secrets in context | Still minimize | Strictly minimize |
| Sandbox/escaping | **Must not be relaxed arbitrarily** | Enforced and tested |
| Telemetry | Synthetic fixtures | Structured, redacted, scoped |

**Enabling autoescape only in production is the wrong direction.** Security configurations must be tested whenever developers run locally/in CI. If dev/CI disables escaping, tests can give misleading results or developers can inadvertently rely on raw output.

Variables such as `DEBUG`, `ENV`, template loader directories, or secret/feature flags are **configuration inputs**. Use explicit typed settings, production assertions, and fail-fast checks if deployed in an unsafe state.

## 33. Compile cache, template cache, and source invalidation

Caching has two-sided effects:

**Operational benefits:**

- Reduces compilation cost of trusted templates.
- Stabilizes render-path latency.
- Avoids rebuilding ASTs on every request.
- Makes pinning template versions per release easier.

**Risks if misconfigured:**

- Cache keys fail to separate template ID/tenant/version.
- Template source from tenant A is reused when rendering tenant B.
- A revoked template remains live in cache.
- A deployment updates source while the runtime keeps stale bytecode.
- Cache directory is writable by untrusted principals.
- Dynamic user source creates unbounded cache keys, filling RAM/disk.
- Admin preview and production renderer share a cache namespace despite differing trust policies.

Controls:

1. Key caches by **trusted template identity**, version, tenant/scope, and engine configuration as needed.
2. Never use raw user-provided template text as an unbounded cache key.
3. Only trusted deployment pipelines may modify cache files/source packages.
4. Invalidate caches when permissions, template policies, or versions change.
5. Do not share caches between sandboxed and privileged environments without isolation.
6. Enforce size/retention/resource budgets and monitor cache misses.
7. Test that deleting/revoking a template prevents rendering via stale cache.

**Caching does not make untrusted code source trusted.** If a cached template was compiled with improper permissions, every hit repeats the flaw.

## 34. Production startup assertions and fail-closed configuration

An HTML rendering service can check configuration at startup:

```python
def verify_html_environment(env):
    # Pseudocode-level policy assertions; verify exact API/version
    # of the actual engine in the application.
    if env.autoescape is False:
        raise RuntimeError("HTML autoescaping must not be disabled")

    if not env.loader:
        raise RuntimeError("Trusted template loader is required")
```

However, in Jinja2, `env.autoescape` can be a **callable** from `select_autoescape`, so checking `env.autoescape is False` **does not prove** HTML files are properly escaped.

Add a **behavioral test**:

```python
from jinja2 import DictLoader, Environment, select_autoescape

def assert_html_escaping_behavior():
    env = Environment(
        loader=DictLoader({
            "probe.html": "<p>{{ value }}</p>",
        }),
        autoescape=select_autoescape(
            enabled_extensions=("html",),
        ),
    )
    rendered = env.get_template("probe.html").render(
        value="<em>untrusted</em>",
    )
    assert "<em>untrusted</em>" not in rendered
    assert "&lt;em&gt;untrusted&lt;/em&gt;" in rendered
```

For production, test the **actual environment the app uses**, rather than creating a standalone test environment and concluding the app config is correct. Use dependency injection or an application fixture to retrieve the real engine instance.

**Fail-closed** means a config violating the security contract must cause startup/deployment rejection or disable the feature, never silently falling back to an unescaped renderer.

## 35. Error handling: do not leak template source/context in exceptions

Template rendering can fail due to:

- Missing file/template.
- Undefined variable.
- Invalid include/extends target.
- Syntax error in a trusted template.
- Custom helper throwing an exception.
- Cache/loader permission errors.
- Render timeout or oversized output.
- Data encoding/serialization failure.

An anti-pattern:

```python
try:
    html = template.render(**context)
except Exception as error:
    # UNSAFE: may expose source/context/internal paths.
    return {"error": str(error), "template": source}
```

Proper direction:

```python
try:
    html = template.render(**context)
except Exception:
    # Public API receives no raw traceback/source/locals.
    raise PublicRenderError("TEMPLATE_RENDER_FAILED") from None
```

`PublicRenderError` is an application-defined exception in this example.

Also verify:

- Does global exception middleware log `error.__dict__`/`stack`/`locals`?
- Does APM automatically capture the full request body/template context?
- Are dev exception pages accidentally enabled in production?
- Do error messages expose loader paths, internal template filenames, or secrets?
- Do job status/preview APIs pass raw engine diagnostics to other users?
- Do log retention/access controls match tenant data sensitivity?

**Confidentiality cannot be preserved merely by sanitizing the HTTP response** if logs/APM/artifacts already stored raw context.

## 36. Resource limits for template rendering

Even without SSTI or XSS, a valid template can cause **resource exhaustion**:

- Nested loops over huge collections.
- Recursion across macros/partials/included templates.
- Filters/helpers invoking external APIs or databases repeatedly.
- Rendering repeated items producing tens of MB of HTML/email output.
- Compiling too many dynamic templates in one request.
- Cache key explosion.
- Regex/backtracking inside template filters.
- Spikes in render job volume.

Measures:

1. Validate input size and collection length before rendering.
2. Context DTOs impose limits on records, depth, and fields.
3. Pagination/batch limits.
4. Disallow arbitrary template loops/helpers when unnecessary.
5. Use isolated worker threads/subprocesses when rendering untrusted inputs, with real CPU/RAM/time limits.
6. Cap max output bytes and enforce stream backpressure.
7. Per-tenant request/job concurrency quotas.
8. End-to-end deadlines and cancellation from API to background workers.
9. Cache/pipeline budgets and latency/output-size metrics.
10. Test the largest permitted cases without running hanging payloads in production.

**An HTTP timeout is not guaranteed to halt a synchronous template render**, much like regexes or blocking JavaScript in the same process. For powerful arbitrary template source, **block untrusted source first** and isolate execution rather than simply increasing timeouts.

## 37. Template compilation and code-generation sinks

Some engines compile source into bytecode/JavaScript/PHP/Java-like execution artifacts. Behaviors to review:

- `compile(templateSource)` on raw input.
- Templates from a database treated as source.
- Dynamic expression parsers or runtime evaluation.
- Plugins allowing functions/filters/directives to be added via config.
- Macro/include import paths taken from input.
- User-writable compile caches.
- Build tools pulling template source from uploads.
- Template preview endpoints running in a process holding secrets.

Bad dataflow example:

```text
Client POST /preview { template: "..."}
  -> server templateEngine.compile(request.template)
  -> app service objects exposed to template
  -> template eval / helper invocation
  -> output or side effects
```

**If a user chooses the source, treat it as a language execution feature**, rather than calling it an “HTML preview” and applying an HTML escape filter. Some engines have a smaller subset, yet you must still verify actual capabilities per implementation.

## 38. User-authored email/report templates: safer design alternatives

A product wants tenants to customize email subjects/bodies. Instead of granting full Jinja2/EJS/Blade source, define a **placeholder DSL**:

```text
Hello {{recipient_name}},
Your invoice {{invoice_number}} is ready.

Allowed fields:
  recipient_name
  invoice_number
  expiry_date
```

The rendering mechanism should:

1. Use a dedicated parser for **placeholder identifiers**.
2. Allow only field names from an allowlist.
3. Disallow arbitrary expressions, loops, filters, or object methods.
4. Render placeholders with destination-appropriate text escaping.
5. Enforce length/depth/output size caps.
6. Check tenant authorization before fetching data.
7. Prevent recipient/subject/header text from expanding outside policy.
8. HTML email bodies use channel-appropriate HTML encoders/sanitizers.
9. Plain-text emails handle line breaks and header injection separately.
10. Store versions, ownership, approval/review, and audit logs for template changes.

**A properly restricted DSL is easier to audit than a sandbox over a general-purpose template engine.** Yet the DSL still needs parser, output-context, and resource-budget tests; not every custom DSL is safe automatically.

## 39. Email HTML, subject, and headers are three different grammars

A notification may contain:

- Email subject and RFC-style header values.
- HTML body.
- Plain-text body.
- Attachments/filenames.
- Tracked URLs and unsubscribe links.
- Template variables from customer/tenant data.

Never reuse a single `safeHtml` flag for all of them.

Example policy:

| Sink | Defense |
| --- | --- |
| Subject | Email header API, validate CR/LF/control chars, limits |
| Recipient addresses | Address parser/allowlist/authorization |
| HTML body text | HTML autoescape + safe template source |
| Rich HTML body | Policy-driven sanitizer, trusted HTML value in context |
| Plain text body | Typed text output; check downstream mail parser |
| Links | URL builder, scheme/origin/redirect policy |
| Attachment name | Filename sanitization/encoding per mail library |
| Logs | Do not record full body/PII/secret tokens |

**Injection prevention depends on the next parser**, not solely on the renderer. A properly escaped HTML body does not protect a subject/header field subjected to CRLF injection.

## 40. PDF, Markdown, CSV, and JSON render outputs

Framework template operations do not always emit HTML.

**PDF/report generators:** an HTML-to-PDF renderer may process remote URLs, CSS, files, and scripts depending on the tool. Enforce sandbox/network/file policies, URL allowlists, resource limits, and output artifact authorization.

**Markdown:** if the pipeline permits raw HTML or dangerous link schemes, enforce a Markdown parser/sanitizer policy. A template emitting Markdown text does not mean HTML is protected when Markdown is later converted to HTML.

**CSV/spreadsheets:** CSV-style output escaping does not prevent **formula injection** in spreadsheet cells; enforce spreadsheet-specific cell policies. Nor should HTML escaping be applied blindly to CSV.

**JSON:** use a JSON serializer and typed schema; never build JSON via string concatenation inside templates. Embedding JSON inside HTML `<script>` is its own distinct context.

**XML:** XML escaping/serialization differs from HTML; if a downstream XML parser allows external entities, inspect XXE separately.

**SQL/OS commands:** never use a template engine to construct queries/commands containing raw input; use parameterized SQL or safe argv APIs.

## 41. Data minimization and authorization in render contexts

In multi-tenant apps, enabling autoescaping alone can still leak data. For example:

```text
Template: invoices/detail.html
Caller: tenant A
Context:
  customer_name = tenant B customer name
  total = tenant B amount
```

The renderer escapes flawlessly yet still **discloses unauthorized data**.

Verify:

- Do data source queries enforce tenant/owner/action filters?
- Does the template context builder include unnecessary/sensitive fields?
- Is object/field-level authorization enforced before rendering?
- Are only approved invoice/report/job IDs rendered?
- Do caches, CDNs, and template results partition cache keys by tenant/user?
- Can a database-calling helper bypass application authorization?
- Does template preview use synthetic test data or real production data?
- Do event/log/error contexts leak tenant information?

**SSTI, XSS, and BOLA/IDOR are distinct issues.** A secure system requires source protection, contextual output handling, and object authorization together.

## 42. Multi-tenant template namespaces and ownership

When each tenant has themes, layouts, or email template variants:

```text
Tenant A:
  templateId = invoice-compact
  version = 12

Tenant B:
  templateId = invoice-standard
  version = 7
```

The template selector must verify:

1. Which templates is the caller authorized to manage/view?
2. Is template source application-owned or tenant-editable?
3. Does the template ID/version belong to the authorized tenant?
4. Do resource loaders/caches resolve within the right namespace?
5. Can included partials cross tenant namespaces?
6. Does the render context contain another tenant's data/secrets?
7. Does revoking template permissions invalidate caches/jobs?
8. Do queued jobs revalidate template version/ownership?
9. Do preview and production renders have different permissions?
10. Are output emails/reports/artifacts written to the proper tenant storage?

**Never treat an unguessable template ID as a permission check.** Tenant isolation must be enforced across database, loader, cache, job, and artifact layers.

## 43. Template configuration from database, queues, or feature flags

A setting such as `template_source` may be entered in an admin UI, stored in a database, and passed to a render worker. That is a **second-order template injection candidate**:

```text
Tenant admin / API / webhook
  -> save template source or selector
  -> database / feature flag / queue
  -> scheduled worker reads stored value
  -> render engine compiles template
  -> email/PDF/API output or side effects
```

**Storage in the DB does not make input trusted.** Preserve provenance:

- Is the field an **approved template ID** or raw template source?
- Who can create, edit, publish, and revoke?
- Does the render worker reauthorize at execution time?
- Could a config migration turn a trusted ID into raw source?
- Can stale template source linger in caches or job queues?
- Is the user authorized to view the rendered result/data passed to the template?
- Are there versioning, approval flows, rollback, and auditing for published templates?
- Are there limits on version count, source size, output size, and rendering time?

Never let a flag like `enableCustomTemplates=true` silently bypass loader/sandbox/helper restrictions. Flags can alter **execution authority**, requiring deployment gating and testing.

## 44. Jinja2 unit test: template-expression-like data is not evaluated

A strong test confirms **values do not become source expressions**:

```python
from jinja2 import Environment, DictLoader, select_autoescape

def make_test_env():
    return Environment(
        loader=DictLoader({
            "profile.html": "<h1>{{ display_name }}</h1>",
        }),
        autoescape=select_autoescape(
            enabled_extensions=("html",),
        ),
    )

def test_data_is_not_a_template_expression():
    env = make_test_env()
    user_value = "{{ 7 * 7 }}"

    rendered = env.get_template("profile.html").render(
        display_name=user_value,
    )

    assert "{{ 7 * 7 }}" in rendered
    assert "<h1>49</h1>" not in rendered

def test_html_markup_is_escaped():
    env = make_test_env()
    user_value = "<img src=x onerror=alert(1)>"

    rendered = env.get_template("profile.html").render(
        display_name=user_value,
    )

    assert "<img " not in rendered
    assert "&lt;img" in rendered

def test_template_name_is_application_owned():
    allowed = {"profile": "profile.html"}
    assert "profile" in allowed
    assert "../admin/secret.html" not in allowed
```

The third test checks only the **allowlist mapping**, not whether the real route goes through it. Integration tests must assert that raw source from requests never reaches `get_template` or `from_string` on a privileged environment.

**Expression-as-data tests do not attempt dangerous actions.** They use harmless arithmetic strings solely to prove dataflow.

## 45. Handlebars unit test: escaped vs raw output

Node.js example with `handlebars`:

```javascript
import test from "node:test";
import assert from "node:assert/strict";
import Handlebars from "handlebars";

test("double braces escape untrusted HTML", () => {
  const template = Handlebars.compile(
    "<p>{{displayName}}</p>"
  );
  const output = template({
    displayName: "<em>Hello</em>",
  });

  assert.equal(
    output,
    "<p>&lt;em&gt;Hello&lt;/em&gt;</p>"
  );
});

test("template expression inside value is data", () => {
  const template = Handlebars.compile(
    "<p>{{displayName}}</p>"
  );
  const output = template({
    displayName: "{{someHelper}}",
  });

  assert.ok(output.includes("{{someHelper}}"));
});
```

**Limitation:** this test checks the behavior of a **trusted template**. It does not prove custom helpers and the compile API are safe with untrusted template source. Write a separate test failing if raw input reaches `Handlebars.compile` in a live request path.

For rich HTML output, maintain separate sanitizer/DOM tests; never swap `{{...}}` for triple braces merely because the UI wants markup.

## 46. Testing template selectors and per-tenant permissions

Suppose an API exposes:

```http
POST /api/invoices/preview
Content-Type: application/json

{
  "invoiceId": "inv-123",
  "templateId": "compact"
}
```

Assertion set:

1. `templateId` is a validated string enum.
2. Unknown template IDs are rejected **before rendering**.
3. Raw paths like `../internal/secrets.html` cannot be selected.
4. Clients cannot pass arbitrary template source.
5. Preview authorizes `invoiceId` for the current principal/tenant.
6. Template ID belongs to the operation's and tenant's allowlist.
7. Cache keys do not mix templates of tenant A and tenant B.
8. Revoked template versions do not re-render via queues/caches.
9. HTML results are escaped/typed properly for the context.
10. The API does not return raw template source or diagnostics.

A **negative authorization test** should create a tenant B invoice and request it as principal A. **No data from B may appear in the output**, even though the template source is fixed and autoescape works flawlessly.

## 47. Integration testing: check the environment actually used by the framework

A test creating a fresh Jinja2 Environment may PASS while the Flask app runs with a different engine configuration.

Integration tests should exercise:

```text
Test client / job runner
  -> actual route/service
  -> actual template engine instance
  -> actual loader/configured template
  -> actual output serializer
  -> assert response HTML, errors, logs
```

Observe:

- Does the app use the right engine backend/loader?
- Does autoescape actually work for `.html` templates?
- Are `safe`/`raw` used in unauthorized places?
- Does the error handler send raw source, template paths, or context over HTTP?
- Do custom helpers leak full ORM entities/config objects?
- Are template IDs mapped before rendering?
- Do tenant A/B avoid sharing cache/loader scopes improperly?
- Do email/PDF render workers use different settings from web routes?
- Do dev/staging/production feature flags leave the security contract intact?

**Security assertions must run against the real code path**, not rely on a config file the framework never loads.

## 48. Framework template config test matrix

| ID | Scenario | Expected |
| --- | --- | --- |
| T01 | Trusted HTML template + plain text | Text renders accurately |
| T02 | User input resembling template expression | Not evaluated |
| T03 | HTML-looking input | Escaped text, no DOM markup |
| T04 | Quotes/angle brackets | Proper HTML text/attribute context |
| T05 | Raw `safe`/`raw`/triple braces | Not used on untrusted user values |
| T06 | Rich HTML feature | Sanitizer policy and valid output |
| T07 | Unknown template ID | Rejected before rendering |
| T08 | Template path traversal | Does not read files outside loader scope |
| T09 | Symlink/loader fallback | Filesystem policy remains enforced |
| T10 | User supplies raw source | Rejected or authorized restricted capability |
| T11 | Template source from DB/queue | Revalidate source policy in worker |
| T12 | Trusted include/extends | Approved targets only |
| T13 | Dynamic include name | Allowlist/tenant scope |
| T14 | Custom helper `read_file` | Not exposed to untrusted templates |
| T15 | Dynamic object/method access | Restricted per engine policy |
| T16 | Context containing secret store | Not exposed |
| T17 | Context containing tenant B ORM entity | Blocked by field/tenant authorization |
| T18 | HTML link `href` | Scheme/origin/destination policy |
| T19 | Inline JS value | Safe serialization, no raw source concat |
| T20 | Inline CSS value | Enum/sanitizer/context policy |
| T21 | Email subject CR/LF | Header API and validation |
| T22 | Email HTML body | Autoescape/sanitizer |
| T23 | Plain-text email | Text semantics, no HTML-only assumptions |
| T24 | Markdown → HTML renderer | Raw HTML/link policy |
| T25 | JSON output | Typed serializer, no JSON string concat |
| T26 | PDF converter network access | Sandbox/egress/file permissions |
| T27 | Custom template large loops | Time/CPU/output cap |
| T28 | Recursive partial/include | Controlled depth/cost |
| T29 | Oversized render context | Rejected/limited before render |
| T30 | Missing variable | Controlled error, not raw traceback |
| T31 | Production DEBUG setting | Disabled/restricted |
| T32 | Autoescape config drift | Startup/integration test fails |
| T33 | HTML template extension mismatch | Proper output-format policy |
| T34 | Tenant A/B template selection | No cross-tenant source mixing |
| T35 | Cache key collision | Tenant/version isolation |
| T36 | Revoked template cached | Invalidation enforced |
| T37 | User-writable cache directory | Permissions prevent tampering |
| T38 | Preview mode vs production | Same security invariants |
| T39 | Error middleware | No raw source, context, stack |
| T40 | APM/logging | No secrets/PII/raw templates by default |
| T41 | Dependency update | Regression on renderer semantics |
| T42 | New helper/plugin | Least-capability/authorization review |
| T43 | Unsupported sandbox expression | Reject, no unsafe fallback |
| T44 | Template engine unavailable | Fail safe, no raw HTML bypass |
| T45 | New translation/localization string | Value vs template-source distinction |
| T46 | Async render job after permission revoke | Worker reauthorization |
| T47 | User-selected URL/theme | Typed enums/destination control |
| T48 | Security header policy | CSP and content type aligned |
| T49 | Output size/timeout | Worker/resource limits operate |
| T50 | Client data in cache/CDN | Privacy/tenant cache policy |

**No single “HTML escaped” assertion proves SSTI is gone.** Test template-source provenance, available helpers, loader scope, output contexts, resource limits, and permissions together.

## 49. Static analysis and code review search patterns

Reviewers can search for these APIs and indicators in authorized repositories:

```text
Jinja2/Flask:
  from_string
  render_template_string
  Environment
  autoescape=False
  |safe
  Markup(

Django:
  mark_safe
  autoescape off
  safe filter
  template loaders
  DEBUG

Twig:
  raw filter
  addFunction/addFilter
  autoescape option
  sandbox configuration

Handlebars:
  compile
  triple braces
  SafeString
  registerHelper/registerPartial

EJS:
  render/compile
  unescaped output tag
  include paths

Blade:
  unescaped echo syntax
  dynamic Blade compile/render
  custom directives

React SSR:
  dangerouslySetInnerHTML
  innerHTML
  direct script interpolation

Thymeleaf/FreeMarker:
  unescaped text processors
  dynamic expression/template sources
  object exposure and resolvers
```

**Search results are only candidates.** `render_template_string` with a literal trusted source differs from a raw user template. Text containing `|safe` in docs/tests does not prove production XSS.

To reduce false negatives:

- Trace aliases/wrappers, custom render services, and background workers.
- Use AST/taint analysis when available.
- Verify the actual framework backend, not just the package name.
- Inspect config files, deployment environment, feature flags, and CI substitutions.
- Read custom helper/filter implementations.
- Inventory third-party email/Markdown/PDF/preview renderers.
- Use integration tests and app startup inspection to confirm settings.
- Document gaps where dependency source/behavior could not be inspected.

## 50. CI/CD and deployment guardrails

Suggested pipeline:

```text
Pull request
  -> static scan: raw render / safe markers / dynamic loaders
  -> unit tests: data vs template source
  -> integration: real engine autoescaping
  -> tenant authz + template selector tests
  -> sanitizer/URL/CSS/JS context tests
  -> dependency/config review
  -> build immutable template assets
  -> deploy gate: debug/cache/loader permissions
  -> monitor render errors, output budgets and anomalies
```

Operational rules:

1. Template files are reviewed alongside source code, never silently overwritten from an upload directory.
2. CI runs with minimal privileges; never expose production secrets to untrusted PR jobs.
3. Security tests run against configurations matching production on critical security controls.
4. Build artifacts carry provenance/integrity and restrict writable directories.
5. New templates record metadata: owner, output format, fields, permissions, and test cases.
6. When dependency/framework versions change, re-run output semantics and sandbox regressions.
7. Never turn on production debug consoles merely to investigate errors.
8. Cache/invalidation policies are versioned alongside deployments.
9. Have a rollback plan if a feature flag enabling custom templates misbehaves.
10. Fail closed if the environment is missing autoescape/loader authorization config.

**Never copy-paste sample configs into production without verifying the actual engine/version.** A security setting overridden by the framework can create false confidence.

## 51. Monitoring: observing behavior without logging sensitive source

Safe operation-level event:

```json
{
  "event": "template.render.completed",
  "operationId": "invoice.preview",
  "templateId": "invoice-compact",
  "templateVersion": 7,
  "outputFormat": "HTML",
  "renderDurationMs": 12,
  "outputBytes": 2384,
  "result": "success",
  "requestId": "req-6a3"
}
```

Avoid logs like:

```json
{
  "templateSource": "raw customer-admin template",
  "renderContext": "entire user/customer object",
  "sessionSecret": "DO_NOT_LOG",
  "htmlOutput": "contains user data",
  "stack": "internal traceback"
}
```

Useful signals:

- Template IDs/versions outside the registry.
- Render attempts rejected by source/tenant policy.
- Sudden spikes in missing template or loader errors.
- Raw output modes added or used outside baseline.
- Large output bytes, render latency, and worker timeouts.
- Helper/plugin invocations outside the allowlist.
- High cache churn by tenant/template.
- Errors following releases/framework upgrades.
- Data exposure incident indicators from support/audit.

**Never use raw template source or customer IDs as metric labels**, due to privacy and high cardinality. Monitoring helps triage, while security policy must **block unauthorized template evaluation beforehand**.

## 52. Case study: SaaS letting tenants customize notification emails

A SaaS platform lets tenants manage billing reminder emails. Initially, the system allowed admins to input an HTML string and passed it directly into EJS to render.

### 52.1. Risky design

```javascript
import ejs from "ejs";

async function previewEmail(rawTemplate, context) {
  // UNSAFE if rawTemplate is tenant-editable
  // and context holds broad-privilege objects/services.
  return ejs.render(rawTemplate, context);
}
```

Issues to separate:

1. **Template-source injection:** tenant input becomes executed EJS source.
2. **Capability exposure:** context may expose unintended objects/methods to tenants.
3. **XSS/HTML injection:** HTML preview may render raw markup.
4. **Cross-tenant data exposure:** context builder might fetch out-of-scope customer records.
5. **SSRF/external fetch:** helpers or PDF/email renderers might fetch arbitrary URLs.
6. **Resource exhaustion:** large loops/outputs or compiling too many templates.
7. **Error leakage:** stacks/sources/context stored in preview status/logs.
8. **Lifecycle:** template changes lack approval/versioning/revocation.

### 52.2. New contract

Replace free-form source with a template ID and merge fields:

```json
{
  "templateId": "payment-reminder-standard",
  "subject": "Your invoice is ready",
  "body": "Hello {{recipient_name}}, invoice {{invoice_number}} is due."
}
```

If `body` is user-editable, the system **does not pass it into a full-language EJS/Jinja compiler**. A limited placeholder renderer substitutes only approved merge fields, forbidding arbitrary expressions, includes, or helpers.

```text
Tenant admin -> authorize editTemplate
  -> validate template ID, length, allowed tokens
  -> store versioned template with tenant owner
  -> preview using synthetic/authorized recipient DTO
  -> restricted placeholder renderer + output-context encoding
  -> output size/time limits
  -> approval/publish
  -> worker reauthorizes before actual send
  -> email subject/body/URL-specific policies
```

**Do not grant visibility into every customer simply because a user may edit a notification.** Template editing and data/recipient authorization are separate capabilities.

### 52.3. How to test

- The string `{{ 7 * 7 }}` in an editable body does not become a code expression.
- Unknown placeholders are rejected or rendered per documented policy, never dynamically evaluated.
- `recipient_name` with HTML-looking text is properly encoded in the HTML body.
- Subject with CR/LF is handled per email header contract.
- User A cannot preview/send using tenant B's recipients/invoices.
- Rich HTML text, if allowed, passes through a sanitizer; no arbitrary raw `safe` markers.
- Revoked template IDs/versions cannot be reused from queues/caches.
- Output bytes/time and per-tenant send quotas are enforced.
- Logs/APM do not retain raw bodies/sources or PII.
- Upgrading the EJS dependency does not switch rendering back to a raw-source compile path.

### 52.4. What constitutes done?

Consider the fix complete only when:

1. Raw tenant templates are no longer compiled by a trusted EJS/Jinja engine.
2. The rendering layer enforces token allowlists, typed context, and resource limits.
3. Output contexts have proper encoding/validation.
4. Tenant/field/resource authorization is verified.
5. Exception/log/cache/job paths cannot bypass the policy.
6. CI includes regression tests and deployment guardrails.

**Changing `<%- ... %>` to `<%= ... %>` only reduces one HTML injection surface**; it does not fix **template-source execution capability** if users can still submit EJS source.

## 53. Investigation workflow when template injection is detected

When an alert or bug report involves template rendering:

**Step 1 — Scope the operation.** Identify which web route, email job, report/PDF preview, background worker, or administrative tool is rendering.

**Step 2 — Verify the framework.** Is the runtime using Jinja2, Django Templates, Twig, EJS, Handlebars, Blade, Thymeleaf, FreeMarker, React SSR, or a custom renderer? What are the version, plugins, and configuration?

**Step 3 — Distinguish the issue.** Does data become template **source/expression** or merely emit as raw HTML? It could be SSTI, XSS, path traversal, data exposure, or DoS.

**Step 4 — Trace provenance.** Did the template source/name come from source code, an approved registry, database, queue, user, tenant admin, or feature flag? Were any transformations applied before engine parsing?

**Step 5 — Inspect loader/context.** Do search roots, include/extends, caches, globals, helpers, and context contain database/service handles, secrets, or another tenant's data?

**Step 6 — Check output context.** HTML text/attribute, URL, JS, CSS, plain text, email header, PDF, JSON/CSV? Where are raw markers used or autoescape disabled?

**Step 7 — Assess impact.** Is there file/network/secret access, data exposure, or cross-tenant artifacts? Base conclusions on authorized logs/audits and response evidence, rather than guessing from a template-like string.

**Step 8 — Mitigate.** Disable unsafe preview/custom template paths, enforce allowlists, trim context privileges, isolate workers, block untrusted source, and invalidate caches if affected.

**Step 9 — Fix the root cause.** Convert client input to data, use trusted template IDs, limited DSLs, context-specific escaping/sanitizers, and authorization.

**Step 10 — Regression test.** Unit tests for expression-as-data, real-engine integration, negative tenant A/B cases, error privacy, cache/queue invalidation, and resource caps.

**Step 11 — Verify deployment.** Debug disabled, trusted loaders, immutable template assets, and appropriate helper registry and cache permissions.

**Step 12 — Record evidence.** Retain only operation/template IDs, source categories, request IDs, result types, owners, and corrective actions; avoid putting raw templates containing customer data into tickets.

If exposure of sensitive data or credentials is confirmed, execute incident response and revocation/rotation per policy. **Never test-exploit production merely to prove secret-read capability.**

## 54. Common misconceptions

| Misconception | Why is it wrong? |
| --- | --- |
| “Autoescape is on, so SSTI is impossible” | Autoescape governs output encoding, not compiling raw template source |
| “Template source from the DB is trusted” | Tenants/users may have written it earlier |
| “Just strip `{{` and `}}` from input” | Template grammars vary; blacklists can be bypassed and break business data |
| “`safe`/`raw` are HTML sanitizers” | They are typically markers disabling escaping |
| “Rendering a string with EJS is like rendering text” | EJS source contains JavaScript/template code |
| “Using a template sandbox is completely safe” | Helper exposures, engine bugs, CPU/RAM/file/network still matter |
| “Only HTML has template injection” | Email, PDF, Markdown, XML, reports, and config generation can all render |
| “HTML escaping suffices for inline JavaScript” | JavaScript and HTML have different parser contexts |
| “HTML escaping suffices for URLs” | Scheme/origin/destination policies are still required |
| “Raw HTML can be sanitized with a simple regex” | HTML/DOM/CSS/URL grammars are complex |
| “Trusted template name means all context data is safe” | The DTO may contain unauthorized data |
| “Template ID is an unguessable UUID, so authz is enough” | Object-level authorization is still required |
| “Loader root string starts with the right prefix so traversal is impossible” | Symlinks/races/permissions and loader behavior remain risks |
| “Caching makes it safe since it doesn't recompile” | Cache can hold wrong source/permissions |
| “Disabling production debug solves everything” | Does not fix source injection/escaping/helper capabilities |
| “`StrictUndefined` prevents SSTI” | It only alters undefined-variable behavior |
| “Compiling templates at build time means runtime data needs no review” | Render context/selection/output sinks can still be flawed |
| “Tenant admin editors can safely run full template code” | Needs an explicit capability model; admins do not implicitly get OS/app permissions |
| “Plain text never needs injection handling” | Data may flow onward to email headers, logs, Markdown, or shell |
| “CSP replaces escaping” | CSP is defense in depth, not an encoder/sanitizer |
| “Switching to React makes all HTML safe” | `dangerouslySetInnerHTML` and third-party components can bypass escaping |
| “Template bugs are only UI bugs” | SSTI can reach far beyond UI to data/system access |
| “A unit test on a toy Jinja2 environment proves the Flask app is safe” | The real app's engine instance/config may differ |
| “No exception means no injection” | Template expressions can evaluate silently or emit wrong data |
| “One WAF rule suffices to protect the template engine” | Does not replace source allowlists, helper minimization, or authorization |
| “Not logging template source means no data leakage” | Outputs, caches, APM, and artifacts can still disclose data |
| “Autoescaping works the same for all output types” | HTML, XML, JSON, CSS, and email headers need different policies |
| “Dependency upgrades do not affect safety” | Escaping, sandbox, and helper behaviors can change |
| “Checking web routes alone is enough” | Queue workers, scheduled reports, and email previews are also render sinks |
| “Enabling custom templates behind a feature flag is low risk” | A flag can grant permission to execute a language |

## 55. Code review checklist for Framework template config

1. Have all actually running template engines, backends, and versions been inventoried?
2. Does every render path have a clear owner, template ID, and output format?
3. Is template source a trusted application asset?
4. Are there any code paths accepting raw template source from HTTP, DB, queues, or tenant config?
5. Are template files/selectors mapped from an approved enum/registry?
6. Are arbitrary paths, URLs, or include/partial names accepted from clients?
7. Are template loader roots, search orders, and symlink/file permissions controlled?
8. Is any file upload or tenant-writable folder located inside a trusted source root?
9. Do HTML templates have appropriate autoescaping and behavioral tests?
10. Are there unintended differences across `.html`/`.txt`/`.xml` or render-from-string?
11. Does any code use `safe`, `raw`, triple braces, `mark_safe`, `Markup`, `th:utext`, `<%-`, or `dangerouslySetInnerHTML`?
12. When emitting rich HTML, is there a sanitizer enforcing allowed tags/attributes/schemes?
13. Do HTML URL attributes enforce a scheme/origin/destination policy?
14. Does inline JavaScript/JSON embedding use an appropriate serializer?
15. Do CSS/style/class values use enums or specialized policies?
16. Are email subjects/headers/attachments handled per mail grammar?
17. Are Markdown/PDF/CSV/XML outputs reviewed for downstream parsers?
18. Do context DTOs include only approved fields?
19. Are `request`, `config`, database handles, service objects, or secret stores exposed unnecessarily?
20. Do helpers/filters/functions have capability allowlists per template family?
21. Can any custom helper read files/network/process/SQL or compile arbitrary templates?
22. Are sandbox policy limits and version dependencies understood accurately?
23. Is there any fallback from a restricted template mode to a privileged engine?
24. Are custom templates restricted on source, syntax, size, loops, output, and runtime?
25. Do tenant template editing/viewing/rendering have dedicated authorization?
26. Does a render job reauthorize when permissions/ownership change?
27. Do template loaders and caches isolate tenants/template versions and trust modes?
28. Does the cache directory have proper immutable/writable permissions?
29. Are revoked template versions invalidated in caches and queued jobs?
30. Do auto-reload/debug/strict behaviors have explicit contracts across dev/prod?
31. Does production disable debug traces/public exception pages?
32. Do error middleware/APM avoid raw source/context/locals/PII?
33. Do render operations enforce reasonable time/CPU/memory/output size limits?
34. Can a request trigger unbounded loops, nested includes, or external helper calls?
35. Are there per-tenant and per-resource rate/concurrency limits?
36. Does the runtime renderer run with least privilege and minimal network/file/secret access?
37. Do HTML escaping/security settings have behavioral integration tests on the real app?
38. Are there unit tests confirming expression-looking input outputs as data?
39. Are there negative tests for unknown template IDs/path traversal/cross-tenant source?
40. Are there regression tests for markup, quotes, Unicode, URLs, and serialized JSON?
41. Are cache invalidation, background jobs, and feature-flag transitions tested?
42. Are static analyzers and unresolved render sinks inventoried?
43. Do dependency/plugin upgrades trigger the security regression suite?
44. Does CI build template assets with provenance/integrity and without reading prod secrets?
45. Are template IDs, render errors, timeouts, and output sizes monitored?
46. Do logs/metrics avoid raw templates, raw PII, and unbounded labels?
47. Is there a runbook to isolate unsafe preview/custom template modes upon discovering an issue?
48. Are there tests ensuring no side effects/secret access when template-source capability is denied?
49. Are **SSTI, XSS, authorization, and resource exhaustion** explicitly documented as independent properties?
50. Does an owner approve the security policy of each template environment?

**A passing checklist means only that those assertions executed within the verified scope**, not an absolute guarantee that the entire template execution runtime is immune to future bugs.

## 56. Self-assessment exercise

A Flask application lets users submit email notification templates via an API:

```python
from flask import request, render_template_string

def preview_notification():
    text = request.json["template"]
    account = get_current_account()
    return render_template_string(
        text,
        account=account,
        settings=app.config,
        admin_service=admin_service,
    )
```

### Questions

1. Where is the untrusted **source** and where is the **template execution sink**?
2. Why is HTML autoescaping insufficient to allow raw template source?
3. Which objects should not be exposed in the template context?
4. How can the email editing requirement be turned into a **restricted feature**?
5. What authorization is needed before retrieving recipient/account data?
6. Why should an arbitrary `templateId` not be used as a file path?
7. Can second-order injection occur if the source is stored in the DB?
8. How should `{{ 7 * 7 }}` in the body be tested to prove it behaves as data?
9. Where do HTML body and subject/email headers require different policies?
10. What protections do debug, cache, error middleware, and logs need?
11. How could one tenant impact another through cache/context/jobs?
12. After refactoring, what minimum regression tests are needed?

### Suggested solutions

- `text` comes from the request and flows directly into the **template source** of `render_template_string`.
- `account`, `settings`, and `admin_service` expose broad context/capabilities; replace them with a narrow authorized DTO.
- Do not use general-purpose Jinja source for tenant templates; use approved template IDs or a limited placeholder DSL.
- Email HTML bodies need escaping/sanitization, subjects need header APIs/CRLF validation, and links need URL scheme/origin policies.
- When a user enters `{{ 7 * 7 }}` as **text message body**, it must render as literal data rather than evaluating to `49`.
- Workers must revalidate template version/tenant authorization before actual sending.
- Caches/results/artifacts must be stored per tenant without sharing keys based on raw template names.
- Tests verify data-as-data, autoescape behavior, restricted helper registry, unknown template rejection, no context secrets, negative A/B authz, output budgets, and safe errors.

**You do not need to run expressions capable of accessing files/commands/secrets on production** to know that raw client-controlled template source is a dangerous trust boundary.

## 57. Separating conclusions when completing a review

A clear code review should report **separate** conclusions rather than a vague “template safe”:

| Property | Evidence required |
| --- | --- |
| **Source separation** | Template ID/source from trusted registry; data not compiled |
| **Output encoding** | HTML/JS/CSS/URL/email/CSV contexts handled properly |
| **Capability restriction** | Helpers/objects/sandbox/privileges minimized |
| **Tenant authorization** | Data/context/template version/results properly scoped |
| **Availability** | Input/output/time/concurrency/cache quotas, cancellation |
| **Operational safety** | Debug/errors/logs/APM/cache/deployment integrity |
| **Regression coverage** | Unit, integration, negative cases, and version checks |

For example, a change might score:

- **PASS** XSS HTML text escaping.
- **FAIL** source separation because tenant source is still compiled.
- **PASS** loader allowlist.
- **FAIL** tenant authorization due to shared object context.
- **UNKNOWN** helper sandbox bypass risk due to missing integration tests.

**Do not collapse these items into one vague score.** Findings should clearly state source, sink, affected operation, evidence, permissions, and remediation plan.

## 58. Key Takeaways

**Framework template config** is part of the application's execution surface, not merely a UI setting. A renderer can parse **template source**, invoke **helpers/functions**, resolve **files/resources**, encode data into HTML or other contexts, and run under server privileges.

A secure architecture aims for:

```text
Trusted code/templates + versioned loader registry
  -> authenticated/authorized operation
  -> tenant/object/field-scoped data DTO
  -> approved template ID, output format and helper policy
  -> configured engine with contextual autoescaping
  -> no raw untrusted template-source compilation
  -> bounded render time/output/caching/concurrency
  -> safe HTML/URL/JS/CSS/email/document handling
  -> minimal runtime privileges and error telemetry
  -> tested CI/release/deployment invariants
```

**Four essential distinctions:**

1. **SSTI** occurs when untrusted input becomes **template source/expression**; autoescape does not govern expression evaluation rights.
2. **XSS/output injection** occurs when output data is interpreted as HTML/JS/CSS/URL or another grammar; handle each context properly at its sink.
3. **Authorization/data exposure** occurs when templates or contexts carry unauthorized data, even with perfect escaping.
4. **Resource exhaustion** can result from loops/includes, helpers, compilation/caching, or large outputs even without an injection payload.

Prefer **application-managed template files**, **template ID allowlists**, **minimal authorized DTOs**, **format-aware autoescape**, **narrow helper registries**, **sandboxes only as defense in depth**, and **runtime/test/deployment controls**.

If business logic requires user-authored templates, treat it as a **dedicated capability requiring explicit design**, never implicitly handing full Jinja2/EJS/Twig/FreeMarker or framework container privileges to users. A trustworthy rendering system ensures **data never becomes template code**, output never becomes dangerous syntax in a downstream parser, and renderer privileges never exceed business needs.
