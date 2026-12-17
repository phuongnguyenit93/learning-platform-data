# Server-side template injection and expression evaluation

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module, in the **Template engines** chapter. It explains how server-side template engines compile templates, evaluate expressions, and produce output; from there, how to identify server-side template injection (SSTI), distinguish template source from data passed into templates, and design safe trust boundaries. Key controls include keeping template sources static, passing data through bounded models, restricting expression engine privileges, and isolating rendering of user-defined templates.

A template engine is an interpreter for its own language. If untrusted data enters the template source position, the engine can interpret it as directives, expressions, helper calls, or control structures. This is a server-side risk that can lead to reading data, accessing internal objects, leaking secrets, accessing files/networks, or executing unintended actions. Output auto-escaping helps reduce XSS in certain contexts; it does not prevent SSTI when the template source itself is controlled.

## 1. What does a template engine do?

Applications commonly use templates to combine presentation structure with dynamic data. A template may contain:

- Static text and markup.
- Placeholders to display variables.
- Expressions to compute values or access attributes.
- Filters/helpers to format data.
- Conditional statements and loops.
- Includes, imports, macros, or components for reuse.
- Escaping and output formatting rules.

Jinja-like template example:

~~~html
<h1>Hello, {{ display_name }}</h1>
<p>Order: {{ order_number }}</p>
~~~

The template source contains expressions; during rendering, the engine reads values from the data model and produces the result. In normal design, developers control the template source while user data enters only through variables.

SSTI occurs when an attacker can alter the template source or part of the structure interpreted by the engine. For example, an application concatenates input into a template string and then compiles/renders that string. The engine no longer treats the input as plain data; it processes the input under template grammar.

## 2. Distinguishing template source from template data

This is the most important boundary when preventing SSTI.

| Component | Meaning | Required trust level |
|---|---|---|
| Template source | Content containing markup, placeholders, expressions, directives, and control structures. | Must come only from source code or a governed, reviewed template repository with write-access control. |
| Template data/model | Values such as names, descriptions, order numbers, dates, and user content. | Untrusted by default; validate against a schema and pass as data. |
| Template name/path | Template name or path used by the engine to load source. | Must be selected from an allowlist or controlled namespace. |
| Helper/filter/function | Code that expressions can call during rendering. | Provide only minimal functions with controlled side effects. |
| Render configuration | Autoescape, loader, sandbox, resolver, and access permissions. | Managed by the application; never allow requests to alter it arbitrarily. |

Incorrect example: concatenating a user's name into the source before rendering.

~~~python
from flask import request, render_template_string

name = request.args.get("name", "")
page = render_template_string("<h1>Hello " + name + "</h1>")
~~~

If the name contains template engine syntax, it can be evaluated as an expression. Length validation or stripping a few special characters is not a reliable way to make a dynamic source string safe.

The correct approach is to keep the template static and pass data separately:

~~~python
from flask import request, render_template

name = request.args.get("name", "")
return render_template("hello.html", display_name=name)
~~~

Template file managed by the application:

~~~html
<h1>Hello {{ display_name }}</h1>
~~~

The `display_name` value is passed into the context as data. The engine handles it at the placeholder according to the configured escaping mechanism. If the content contains characters with significance in HTML, it is rendered as data rather than being recompiled as a new template.

## 3. How does SSTI differ from XSS and output encoding?

SSTI and XSS may be related, but they occur at different stages:

| Issue | Interpretation point | Typical impact |
|---|---|---|
| SSTI | Server-side template engine interprets template source or expressions. | Reading server data, accessing objects/helpers, leaking secrets, file/network access, or unintended server-side actions. |
| XSS | Browser interprets output as HTML, JavaScript, URLs, or active markup. | Code runs in the application's origin and acts within the user's session. |
| Expression injection | Expression evaluator interprets input as an expression rather than a value. | Altering calculations, accessing properties, or invoking unexpected capabilities. |
| Incorrect output encoding | Data is emitted into a context without proper encoding. | Breaks syntax boundaries and can create XSS or other injections. |

An application can suffer from both SSTI and XSS simultaneously. For instance, controlled template source may cause the server to read sensitive data and place it into HTML; if the output is also unencoded, the browser can interpret unintended markup.

Autoescape is not a sandbox. Autoescape primarily governs how values are emitted into certain contexts, typically HTML. It does not stop expressions in the template source from being evaluated, does not restrict the privileges of exposed objects, and does not block helpers with side effects.

## 4. Paths that put untrusted data into template source

Form inputs are not the only vector for SSTI. Audit every place where the application may accept or store content and later use it as a template:

- Query strings, path parameters, headers, cookies, and request bodies.
- Display names, descriptions, comments, or CMS content stored in a database.
- User-authored email templates, notifications, reports, or custom pages.
- Content fetched from external APIs, webhooks, message queues, or imported files.
- Template names, template paths, or include names constructed from input.
- Tenant settings allowing layout or expression customization.
- Cached data later passed into another compile/render function.

Data may have already been validated, stored, or encoded earlier and still remain unsafe when placed into template source. Controls must sit at the sink that actually compiles source. Trace flows from source to compile/render APIs rather than checking only the request entry point.

A common design flaw is a "custom greeting" or "custom email" feature that lets users enter text and then calls a template render function on the entire string. If the requirement is merely placeholder substitution, use a variable substitution system with a constrained grammar or pass a data model into a static template.

## 5. Expression evaluation and the privilege surface

Expression engines can support far more than reading a simple variable. Depending on the engine and configuration, expressions may:

- Access nested object properties.
- Invoke exposed methods or functions.
- Use filters, tests, formatters, or helpers.
- Iterate collections and invoke operations on elements.
- Reference global variables, context, request, or environment.
- Include other templates or load macros/libraries.
- Access classes, reflection, modules, or runtime APIs if permitted by the engine.
- Trigger getters with side effects in certain frameworks/object models.

Consequently, the data model is part of the attack surface. Passing entire request objects, ORM entities, service containers, sessions, application contexts, or method-rich objects into templates expands what expressions can reach.

Construct a minimal view model containing only the data needed for display:

~~~python
view_model = {
    "display_name": user.display_name,
    "order_number": order.public_number,
    "total_label": format_currency(order.total, locale),
}
return render_template("receipt.html", **view_model)
~~~

The template receives only the selected values. Do not pass the user object if the template only needs a name; do not pass the request, database session, filesystem service, cloud client, or application config without an explicit requirement.

If helpers are needed, provide pure, low-privilege functions with bounded inputs and outputs. For example, date or currency formatters should only transform validated values without accessing networks, files, databases, or the environment. Avoid exposing generic helpers capable of running commands, arbitrary queries, or resolving objects by name.

## 6. Autoescape is necessary but does not prevent SSTI

Autoescape automatically encodes certain characters when values are emitted into HTML. It is an essential XSS defense layer, but it is only effective when:

- The template engine is configured with autoescape for the right template type.
- Values are emitted via normal placeholders.
- The template does not use filters or directives marking content as safe/raw.
- Values are not placed into JavaScript, CSS, URLs, or special attributes without an appropriate encoder.
- The template source itself remains trusted.

Jinja2 example configuring autoescape for HTML:

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "htm", "xml"]),
)
~~~

Autoescape in this example encodes values emitted into templates with the selected extensions. Verify configuration for every actual template type—especially email, text, XML, and custom formats. Never assume all engines enable autoescape automatically or apply it uniformly across all extensions.

Do not use the safe filter, raw output, or equivalents on untrusted data without sanitizing under a proper HTML policy. However, even if all outputs autoescape, a malicious expression embedded in template source can still be evaluated before output is generated.

## 7. Implementation patterns prone to SSTI

| Pattern | Why it is dangerous | Alternative design |
|---|---|---|
| Concatenating input into a string then compiling/rendering | Input becomes template syntax. | Static templates and a separate data model. |
| Loading user-editable template source from a database | Stored content becomes code executed at render time. | Restrict template write access to controlled administrators; review/versioning. |
| Using input as template name or include path | Can select templates outside allowed namespaces or traverse paths. | Map business keys to fixed template names. |
| Allowing users to enter arbitrary expressions | Expressions can access unintended objects/functions. | Constrained DSL or allowlisted expression set. |
| Exposing rich runtime objects | Templates can traverse properties/methods to reach other data or capabilities. | Minimal view models and pure helpers. |
| Using autoescape as an SSTI defense | Autoescape does not stop expression compilation. | Keep source trusted and restrict expression evaluation. |
| Catching render errors and returning stack traces | Leaks class names, paths, variables, versions, and internal structure. | Generic messages; internal logs with redaction and access control. |

SSTI cannot be fixed merely by blacklisting a few tokens such as braces, dots, or function names. Syntaxes and capabilities differ across engines; encoding, whitespace, filters, or alternate syntax can defeat filters. The reliable control is never placing untrusted input into template source.

## 8. Selecting templates via allowlist

Template names and include paths are also control data. If an application lets clients choose a template with an arbitrary value, users may attempt to pick administrative templates, internal templates, or out-of-scope paths.

Use a business key mapped to a static template name:

~~~python
TEMPLATES = {
    "receipt": "mail/receipt.html",
    "welcome": "mail/welcome.html",
    "password_notice": "mail/password_notice.html",
}

def render_notification(kind, model):
    template_name = TEMPLATES.get(kind)
    if template_name is None:
        raise ValueError("Unsupported template")
    return render_template(template_name, **model)
~~~

Do not concatenate paths from input and do not rely on stripping ../ to prevent traversal. Loaders must be restricted to governed template directories. When supporting per-tenant templates, map the authenticated tenant ID to a fixed namespace; a tenant must never be able to pick another tenant's files arbitrarily.

For dynamic includes/imports, resource names must come from controlled configuration or an allowlist. Verify ownership and template usage permissions on the server before rendering.

## 9. When the product requires user-defined templates

Some products genuinely need to let customers write email templates, reports, or custom content. Because this is a feature that runs code in a template language, it must be architected as a separate execution boundary.

Prefer options in decreasing order of capability:

1. Use simple placeholder substitution, such as predefined name and order number fields.
2. Use a small-grammar DSL supporting only allowlisted variables, simple conditionals, and pure formatting operations.
3. If a full template engine is required, use an engine with proper sandboxing, a minimal data model, and a dedicated isolated worker.
4. Never run untrusted templates in the same process holding main application secrets, filesystem permissions, or network access.

A library-level sandbox can restrict property or callable access, yet it should not be treated as a complete isolation boundary. Bugs in the engine, filters, exposed objects, or resource bounds can undermine the sandbox. Add an OS/container-level isolation layer or separate service to limit blast radius if a template bypasses in-engine controls.

### Principles for untrusted template rendering environments

- Do not mount source code, secrets, credentials, or internal data directories into the worker.
- Disable network egress if templates do not need network access.
- Run under a low-privilege user, a read-only filesystem, and a dedicated temporary directory with quotas.
- Do not expose shell, process execution, reflection, class loading, or arbitrary module imports.
- Pass only JSON or filtered view models; never pass runtime objects.
- Cap CPU, RAM, wall-clock time, output bytes, recursion, loops, and helper invocation counts.
- Cap concurrent jobs and queue length.
- Terminate workers on timeout; clean up temporary files and resources after each job.
- Isolate tenants and enforce per-tenant template access checks.
- Record template ID/version and render outcome while avoiding logging sensitive content.

## 10. Expression and rendering resource limits

Even privilege-restricted expressions can cause resource exhaustion if large loops, recursion, CPU-heavy computations, or huge outputs are permitted.

Resources to limit:

| Resource | Control |
|---|---|
| Render duration | Wall-clock timeout and true job cancellation capability. |
| CPU | CPU quota or CPU time limit for the worker. |
| Memory | Process/container memory limit; context size limit. |
| Depth | Limit recursion, include depth, and expression nesting. |
| Loops | Limit iteration count or number of elements traversed. |
| Output | Limit result bytes/characters before storing or sending. |
| Helper calls | Limit call count and cost per helper. |
| Concurrency | Limit active rendering workers and queued jobs. |

Do not rely solely on thread-level timeouts if the engine or underlying calls cannot be safely cancelled. When guaranteed termination is required, run rendering in a terminable process/worker or quota-enforced container. Never keep wedged workers inside a shared pool, as they can exhaust resources for the entire service.

Output size should also be checked during generation if the engine supports streaming. If checked only after building the entire string, memory may already be exhausted. For large emails or reports, consider bounded output streams that abort as soon as the budget is exceeded.

## 11. Expression evaluation is not general-purpose eval

Some applications need to evaluate user-supplied expressions, such as visibility conditions or report formulas. Never pass input strings directly to eval, exec, JavaScript Function, a script engine, or a full template engine when the business logic needs only a few operations.

Build a constrained DSL instead:

- Lexer/parser accepts only required tokens.
- Grammar supports only defined operators, literals, variables, and functions.
- AST consists exclusively of allowlisted node types.
- No arbitrary property access, reflection, imports, files, network, or process execution.
- Exposed functions are pure, type-checked, and bounded in argument count.
- Cap AST depth, node count, and evaluation cost.
- Reject out-of-grammar syntax; never fall back to a more powerful interpreter.

Example of a permitted business expression:

~~~text
total >= minimum AND country == "VN"
~~~

If only conditions like this are needed, parse them into an AST with comparison nodes, permitted variables, and logical operators. Do not use a general-purpose template language merely to perform comparisons.

A blocklist of forbidden keywords is insufficient to protect an expression engine. Define allowed capabilities (allowlist capabilities) and reject every other construct.

## 12. Distinguishing engines and their configurations

Template engines differ in syntax, access models, and sandboxing mechanisms. Do not copy a secure configuration from one engine to another without verifying documentation and runtime behavior.

| Engine/group | Points to review |
|---|---|
| Jinja2/Flask | Never compile source from requests; check loader, autoescape, globals, filters, tests, and sandbox policy. |
| Django Templates | Use application-managed template files; avoid creating template source from input; control custom tags/filters and context. |
| Twig | Check loader, autoescape, sandbox extension, functions/filters, and include permissions. |
| FreeMarker | Control template loader, object wrapper, exposed methods, shared variables, and class resolution. |
| Thymeleaf/Spring EL | Control expression context, bean exposure, utility objects, and method/bean access capabilities. |
| Handlebars/Mustache | Control helpers, partials, dynamic lookup, and raw/unescaped output mechanisms. |

Some engines are designed primarily for developer-written templates; they are not secure sandboxes for user-supplied source. Some engines provide sandboxes or restricted modes yet still require restricting object models, helpers, and resources. Test on the exact deployed version rather than relying solely on feature names.

## 13. Error handling and protecting internal information

Parse or render errors can expose template paths, expressions, class names, stack traces, context variables, or runtime details. Returning raw errors to users helps enumerate application structure and exposed capabilities.

Design errors in two layers:

- **External response:** stable error code and generic message, e.g., invalid template or unable to generate content.
- **Internal logs:** request ID, template ID/version, engine/version, error code, render duration, and exceeded limits; redact personal data and secrets.

Do not log full contexts or user-submitted template contents by default. If storing templates for investigation is necessary, use storage with access control, retention, and audit logging. Never include stack traces in emails, reports, or error pages.

For user-editable templates, validate and compile during a separate save workflow where appropriate; return syntax errors without revealing internals. However, successful compilation does not mean a template is safe to run. Permission checks and sandboxing remain mandatory at render time.

## 14. Testing SSTI and expression evaluation

Testing must verify the source/data boundary, expression privileges, and resource limits. Use non-destructive probes in authorized test environments; there is no need to execute system commands, read real files, or access internal endpoints to confirm SSTI.

### Source vs. data boundary tests

- Submit ordinary text strings with brackets and special characters; verify they render as data.
- Pass a benign arithmetic expression such as `{{ 7 * 7 }}` in a data field; verify the output renders verbatim per policy rather than being evaluated a second time.
- Place the same expression inside an application-owned static template; verify the engine evaluates it according to expected syntax and context.
- Verify data from queries, databases, CMS, queues, and file imports all flow into the model rather than becoming source.
- Confirm no code path invokes compile/render-string on untrusted input.

### Expression privilege tests

- Templates can access only fields placed into the view model.
- No access to request, session, config, environment, service container, or ORM session unless permitted.
- Cannot invoke methods/helpers outside the allowlist.
- Cannot include templates outside the authorized namespace.
- Cannot access files, network, processes, or runtime modules from the template worker.
- One tenant's templates cannot read or include another tenant's templates.

### Output and resource limit tests

- Autoescape is properly enabled for HTML/XML templates; raw output is controlled.
- URLs, JavaScript, CSS, and HTML attributes have dedicated encoders/policies.
- Templates with large loops, deep recursion, or long output are halted at thresholds.
- Timeouts genuinely terminate the worker or job; resources are released.
- Queue/concurrency limits hold under concurrent rendering load.
- Errors never return stack traces, internal paths, secrets, or full contexts.

A test confirming the absence of SSTI must inspect behavior at the actual sink. Searching solely for render_template_string or eval strings can miss custom wrappers; conversely, the presence of a compile API does not by itself prove a vulnerability if the source is a trusted constant. Review source, data flow, template loaders, and object model permissions together.

## 15. Incident workflow when untrusted template source is discovered

If a flow is found passing untrusted data into template source:

1. Identify endpoints, tenants, templates, and data sources capable of controlling the source.
2. Stop compiling/rendering that source; replace with a static template and data model.
3. If the feature requires custom templates, migrate to a constrained DSL or isolated worker.
4. Audit template write permissions, template loaders, include paths, and exposed helpers.
5. Inspect logs, caches, and stored content to determine whether any templates were altered.
6. Rotate secrets if there is evidence a template executed with access to sensitive data.
7. Add regression tests for the source/data boundary and resource limits.
8. Monitor render errors, timeouts, and rejections after deploying the fix.

Do not simply delete a suspicious template and consider the incident resolved. Check persistence, write permissions, cached copies, and every place sharing that template or data model.

## 16. Implementation checklist

- [ ] Template sources originate from source code or a template repository with controlled write permissions.
- [ ] Untrusted input enters only the template data/model and is never concatenated into source.
- [ ] Request-, CMS-, or tenant-controlled template strings are never compiled/rendered in standard flows.
- [ ] Template names, includes, and loader paths are selected via an allowlist.
- [ ] Data models are minimal view models; unnecessary request, session, service container, ORM, or runtime objects are not exposed.
- [ ] Helpers/filters are restricted, favoring pure functions with no side effects.
- [ ] Autoescape is enabled by template type and not bypassed by arbitrary raw/safe output.
- [ ] Autoescape is not treated as an SSTI defense or sandbox.
- [ ] Custom templates (if any) use a constrained DSL or an isolated worker with least OS privilege.
- [ ] Sandboxes are combined with network/file/process restrictions and resource quotas.
- [ ] Limits are enforced on CPU, RAM, timeout, recursion, iterations, output size, helper calls, and concurrency.
- [ ] Render errors do not expose stack traces, template paths, context, or secrets.
- [ ] Tests use benign expressions in data and template source to verify boundaries.
- [ ] Tests cover object access, helper allowlists, include isolation, tenant isolation, and resource exhaustion.
- [ ] Template changes, versioning, dependency updates, and regression tests are audited.

## 17. Conclusion

SSTI occurs when untrusted content enters template source or expressions are evaluated as code. Keeping templates static, passing input through bounded data models, and selecting templates via allowlists are the core controls. Autoescape protects certain output contexts but does not stop expression evaluation. When user-defined templates are necessary, use a small DSL or an isolated worker, reduce exposed capabilities, and cap CPU, memory, time, recursion, output, and concurrency. Testing must verify the source/data boundary, expression privileges, and threshold-exceeding behavior on the exact engine/runtime deployed.
