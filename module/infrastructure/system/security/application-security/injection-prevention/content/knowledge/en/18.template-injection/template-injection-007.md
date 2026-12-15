# Engine sandbox: restricting template engine capabilities to prevent template injection

## Learning objectives

Upon completing this lesson, learners can:

1. Explain which boundary a **template engine sandbox** protects, and why having a sandbox **does not mean** every user-supplied template is safe.
2. Distinguish **template source** from **template data**, and distinguish server-side template injection (SSTI), expression injection, XSS, and template-based data leakage.
3. Evaluate the capabilities a sandbox must control: **expressions, tags, filters, functions, object attributes, method calls, file loaders, includes/imports, runtime state, and host capabilities**.
4. Configure a Jinja2 flow using `SandboxedEnvironment`, trusted template source, scalar data, and purpose-appropriate HTML autoescaping.
5. Understand review points across Twig Sandbox, FreeMarker, Thymeleaf/SpEL, Liquid, Mustache, and code-capable engines like EJS.
6. Propose an **isolated rendering worker** architecture when business requirements force accepting untrusted template sources, with OS/network/file restrictions and CPU/RAM/output limits.
7. Verify **authorization, tenant isolation, approval workflows, versioning, sandbox bypass regressions**, resource limits, and output encoding.
8. Create evidence-based test plans: templates rejected when requesting ungranted capabilities, user data not re-evaluated as source, and no secrets or unauthorized data leaked.

## 1. Template engines are interpreters, not mere text replacement

A **template engine** takes a *template* containing fixed text and special syntax sections, then generates output. Systems commonly use templates for HTML, emails, documents, reports, notifications, and CMS pages.

Example Jinja2 template:

```jinja2
<h1>Hello {{ display_name }}</h1>
<p>Order: {{ order_id }}</p>
```

In this template, `{{ display_name }}` is a **template expression**, while `display_name` must be a **value supplied via the render context**. Some engines also provide conditionals, loops, includes, macros, filters, method calls, property lookups, and complex expressions:

```jinja2
{% if paid %}
  <p>Paid</p>
{% endif %}
```

This means a template is a form of **program or expression interpreted by the engine**, even if its language is more restricted than Python, JavaScript, or PHP. If untrusted input enters **template source**, the sender can influence rendering logic rather than merely providing text.

An **engine sandbox** is a mechanism setting guardrails on capabilities that expressions/templates are permitted to use. However, it is only **one protective layer**; it does not automatically guarantee the engine lacks bugs, will not exhaust resources, will not leak data, or cannot reach unintended resources.

## 2. Two independent boundaries: source/data and engine/privileges

Separate two questions clearly:

1. **Who is authorized to decide template source?**
2. **If template source behaves unexpectedly, which capabilities can the engine reach?**

Example with a web backend using Jinja2:

```python
# UNSAFE if user_text originates from a request.
user_text = request_json["headline"]
source = "<h1>" + user_text + "</h1>"
html = environment.from_string(source).render()
```

If `user_text` contains syntax recognized by the engine, the user can affect the evaluated expression. That is a **data-to-template-source** flaw.

Better design:

```python
# Constant template structure; user_text goes strictly through context.
source = "<h1>{{ headline }}</h1>"
html = environment.from_string(source).render(headline=user_text)
```

In the second snippet, `headline` is a bound value. Representing it as HTML requires **autoescaping/output encoding**, yet it is never fed back into the template source parser.

**Sandboxing** addresses the second question: when template source genuinely contains expressions, are those expressions allowed to access attributes, call functions, load other templates, or receive privileged host objects?

| Control | Boundary it protects | What it does **not** protect by itself |
| --- | --- | --- |
| Fixed template + context binding | Data does not turn into template syntax | HTML/XSS if output escaping is wrong; authorization |
| Engine sandbox | Restricts expressions, object/function/tag/template access | Bugs/bypasses, DoS, OS/process privileges outside engine |
| HTML autoescape | Text values do not become HTML markup in matching contexts | SSTI when input becomes template source, URL/JS policies |
| Authorization | Who may view/edit/run templates, read data or results | Buggy template code or dangerous API usage |
| Isolated rendering worker | Limits impact when untrusted templates execute | Business correctness and output content security |
| Rate/resource limits | Limits CPU, RAM, render counts, output size | Small yet sensitive data leaks |

Therefore, the preferred option is generally **preventing users from controlling template source**, using context variables for data. A sandbox is defense in depth or part of an architecture allowing privilege-restricted template sources.

## 3. Threat model: where do templates come from and with what privileges do they run?

An application may use different template sources:

| Template source | Example | Trust model |
| --- | --- | --- |
| Developer-packaged source | `templates/invoice.html` in release artifact | Trusted via review/deploy process |
| CMS template approved by editors | Email authored by marketing team | Conditionally trusted by role, review, version |
| Tenant-admin-created template | Organization notification template | May be untrusted toward other tenants |
| Template received via API/webhook | `request.body.template` | Untrusted |
| Template fetched from DB/cache/object storage | Previously user-saved template | Must trace **provenance and write permissions**, never assume trusted |
| System-generated template | Text generated by workflows or AI | Does not become trusted code merely because generated by system |

Saving a template into a database using parameterized SQL **only prevents SQL injection during storage**. If that content is later loaded as template source and rendered, the application can suffer **second-order template injection**.

```mermaid
flowchart TD
    A["HTTP / CMS / DB / webhook"] --> B["Template source and data source"]
    B --> C{"Is template source approved?"}
    C -- "Trusted release" --> D["Loader selects only trusted templates"]
    C -- "Untrusted source" --> E["Reject or isolated renderer + policy"]
    D --> F["Minimal data context DTO"]
    E --> F
    F --> G["Template engine + sandbox if applicable"]
    G --> H["HTML/text output, contextual encoding"]
    H --> I["Authorized recipient / storage / log"]
```

Questions to answer before passing a template into an engine:

- Can users edit **data content** or write **template code**?
- Which operators, functions, methods, tags, or plugins does the template engine support?
- Does the context hold `request`, `session`, `user`, `database`, `app`, `config`, service objects, or secrets?
- Can the loader open files, read other template paths, follow symlinks, or make network calls?
- Can templates `include`/`import` other templates, call filters/extensions, trigger DB queries, or open excessive resources?
- Does the engine share state/bindings between tenant A and B?
- If a template intentionally runs loops or produces huge output, which layer stops it?
- Who can view output and logs, and could output be interpreted at a new sink such as HTML/JavaScript/PDF/SQL?

## 4. What should an engine sandbox actually restrict?

An effective sandbox needs an **explicit capability policy** rather than merely a label called "sandbox mode."

### 4.1. Expression language and tags

A template may need variables, conditionals, and simple loops; it typically **does not need** interpreter access, module imports, class manipulation, or OS command execution. For a custom email feature, minimal capabilities might be:

```text
Allowed:
  variables: customer_name, order_number, total_display
  tags: if, for (over bounded lists)
  filters: approved escape, upper, date_format

Denied:
  arbitrary attribute/method traversal
  runtime import/class/constructor
  file/network/process access
  custom template loaders/includes outside permitted library
  mutations and calling functions with side effects
```

These names are **illustrative policy concepts**, not config syntax accepted by every engine. Each product requires corresponding implementation APIs.

### 4.2. Object and method access

Templates may read object attributes using syntax akin to `user.name`, or call functions like `formatPrice(total)`. If a capability-rich object is bound to context, a sandbox may need to distinguish:

- Permitted to read harmless data fields;
- Forbidden from calling data-mutating/deleting methods;
- Forbidden from traversing attribute chains to reach class loaders, runtimes, request objects, or sensitive resources;
- Forbidden from dynamically fetching attributes/functions by unlisted names.

**Stronger principle:** do not grant privileged objects to templates. Construct DTOs/dictionaries **containing only authorized scalars, lists, and simple records**, instead of relying solely on a sandbox filtering attributes of a service object.

### 4.3. Filters, functions, and extensions

A sandbox might restrict standard expressions, yet a developer registers an omnipotent filter:

```python
# Risky example: template can invoke custom filter with side effects.
environment.filters["load_private_file"] = privileged_file_reader
```

If untrusted templates are allowed to call that filter, the sandbox has opened an **application-granted** privilege path, not one inherent to template syntax. Audit every added filter, function, test, tag, extension, and macro.

### 4.4. Loaders, includes, and imports

Templates can load other templates by name:

```jinja2
{% include "partials/header.html" %}
```

Depending on the engine/loader, this feature can let templates access other files or template sources. For untrusted templates, restrict **template namespaces**, include names, macro libraries, and file sources; do not let clients use paths or template names to open arbitrary resources.

### 4.5. Compute resources

A template using only loops and basic arithmetic can still consume excessive CPU, RAM, recursion depth, or output size. **Syntax restrictions do not replace resource quotas.** Bound input, loop counts, collection sizes, duration, memory, and output bytes using runtime-appropriate mechanisms.

## 5. Sandboxes are not equivalent to HTML autoescaping

Two controls are frequently confused:

- **Sandbox:** limits capabilities that **template code** is permitted to perform.
- **Autoescaping:** ensures **data values** are escaped when placed into a specific **output context**, usually HTML text/attributes.

Jinja2 example:

```jinja2
<p>Message: {{ message }}</p>
```

If `message` contains characters resembling HTML markup, HTML autoescaping helps browsers render it as text rather than DOM markup in supported contexts. However, autoescaping **does not block** an untrusted template source containing expressions that access objects or invoke functions.

Conversely, a sandboxed template engine whose template deliberately disables autoescaping for untrusted data can still produce **XSS** in HTML output.

Example to avoid:

```jinja2
{# RISK: forcing untrusted value into unescaped HTML. #}
<div>{{ user_supplied_html | safe }}</div>
```

**Do not** mark client-submitted data as "safe HTML" merely to preserve formatting unless an appropriate, verified HTML sanitization policy is enforced. For ordinary text data, keep autoescaping enabled and avoid `Markup`/`safe` indiscriminately.

Autoescape must also **match context**: HTML text, quoted attributes, URLs, JavaScript strings, CSS, or inline scripts have distinct requirements. Placing data into JavaScript source or URL schemes cannot rely solely on default HTML escaping. Whenever possible, pass data via safe JSON serialization/DOM APIs, validate URL protocols, and avoid inline JavaScript.

## 6. Jinja2: fixed template source, bound data, and bounded sandbox

A relatively auditable Jinja2 pattern has:

- Template sources packaged or approved by the server;
- Loaders accessing only **permitted template lists**;
- Context holding only data needed for rendering;
- Autoescape enabled per output type;
- Sandbox enabled when appropriate as defense in depth;
- No unneeded filters, globals, or objects with side effects registered.

Python example:

```python
from jinja2 import DictLoader, StrictUndefined, select_autoescape
from jinja2.sandbox import SandboxedEnvironment

TRUSTED_TEMPLATES = {
    "receipt.html": (
        "<h1>Hello {{ customer_name }}</h1>"
        "<p>Order code: {{ order_code }}</p>"
    )
}

environment = SandboxedEnvironment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_receipt(customer_name: str, order_code: str) -> str:
    if not isinstance(customer_name, str) or len(customer_name) > 80:
        raise ValueError("Invalid customer_name")
    if not isinstance(order_code, str) or len(order_code) > 64:
        raise ValueError("Invalid order_code")

    template = environment.get_template("receipt.html")
    return template.render(
        customer_name=customer_name,
        order_code=order_code,
    )
```

In this example:

1. `get_template("receipt.html")` selects a **server constant template**; clients do not decide source or template name.
2. `customer_name` and `order_code` are passed via context, not string concatenation into template source.
3. `DictLoader` makes template scope explicit; does not automatically open files from user-submitted paths.
4. `select_autoescape` helps escape data for `.html` templates. Specific configuration must be tested against actual output types.
5. `StrictUndefined` makes missing variable errors explicit; it is **not** a security sandbox feature.
6. `SandboxedEnvironment` restricts certain attribute accesses/calls inside the engine per Jinja2 policy, yet **does not** guarantee safe execution of every malicious template, especially against resource exhaustion or custom extensions.

**Note:** If you replace `TRUSTED_TEMPLATES` with arbitrary request strings and call `environment.from_string(untrusted_source)`, that does not automatically become safe solely because of `SandboxedEnvironment`. Policy, engine capabilities, context provenance, resources, and isolation requirements must be evaluated accordingly.

### Why not use a user-concatenated string?

Compare two approaches:

```python
# UNSAFE: data is put into template source.
source = "<h1>" + request_json["name"] + "</h1>"
html = environment.from_string(source).render()

# SAFER: constant source, username is strictly data.
source = "<h1>{{ name }}</h1>"
html = environment.from_string(source).render(
    name=request_json["name"]
)
```

Template expressions are evaluated during **the source parse pass**. Separately bound `name` data is normally not automatically re-parsed by the engine as another template. However, if code proceeds to do `environment.from_string(html).render()`, the rendered content passes through a **second evaluation pass**; "double rendering" can recreate the data-to-code boundary violation to avoid.

## 7. Jinja2 sandbox: points to understand and customize cautiously

Jinja2 provides `SandboxedEnvironment` and hooks to control operations like attribute access and object calls. This is useful when reducing capabilities in a template environment, yet does not replace threat modeling.

An extremely restrictive example solely to demonstrate policy:

```python
from jinja2.sandbox import SandboxedEnvironment

class NoHostObjectSandbox(SandboxedEnvironment):
    def is_safe_attribute(self, obj, attr, value):
        # Disallow templates from accessing object attributes.
        return False

    def is_safe_callable(self, obj):
        # Disallow calling callables passed into context via this path.
        return False
```

**Do not assume** this class is a complete sandbox: Jinja2 also has language constructs, filters, indexing, operators, and loaders. The snippet will not fit every template because it intentionally blocks many normal operations; it is used solely to illustrate establishing a **deny by default** policy at certain hooks.

Checks required:

- Which access paths invoke `is_safe_attribute` and `is_safe_callable` in the engine? Tested with actual filters/extensions and object types?
- Does context pass dictionaries/lists holding privileged objects or callables with indirect invocation paths?
- Did anyone use `environment.globals` or custom filters to add host functions?
- Are `attr`, dynamic property names, macros, imports/includes, or custom tags used? Does engine configuration restrict them accordingly?
- Is there separation between packaged templates and tenant-created templates?
- Are Jinja2/MarkupSafe and extension versions pinned/updated, and are regression tests run after upgrades?
- Are string sizes, loop counts, element counts, and render durations bounded outside the engine?

The sandbox restricts access at the **template language level**; it **does not automatically strip filesystem/network privileges from the process**. If an engine/filter or library provides a privileged access path, fix it there and use isolation when template sources are genuinely untrusted.

## 8. Twig Sandbox: policies by tag, filter, function, and attribute

In the PHP ecosystem, Twig has **SandboxExtension** and a **SecurityPolicy** mechanism specifying which template components are allowed. Rather than relying on "editor templates are probably harmless," an application can allow only a specific set:

- **Tags:** e.g., `if`, `for` if required by business logic.
- **Filters:** only filters that do not leak resources or perform privileged actions.
- **Functions:** no opening files, running commands, or calling internal services arbitrarily.
- **Object methods/properties:** reviewed per class and permitted property.
- **Template loader:** choose templates only within an approved namespace.

A design-level policy:

```text
Template type: email_notification

Allowed tags: if, for
Allowed filters: escape, upper, date
Allowed functions: none
Allowed object methods: none
Allowed object properties: none
Context: name (string), items (list of validated records)
Loader: trusted email partials only
Output: HTML autoescaping on
```

Filter/tag names are **illustrative business-scope examples**, not a claim they exist identically across all Twig versions or serve as direct deployment config. Real code must use APIs matching the exact Twig version, accounting for dependencies among extensions, environments, and sandbox mode.

**Common pitfall:** Creating `SecurityPolicy` without enabling the sandbox for untrusted templates; or enabling the sandbox while allowing a custom function that invokes a privileged service. Tests must verify the policy **actually applies** to tenant templates, including included or cached templates.

Twig's autoescaping and sandbox policies are **two independent layers**, just as in Jinja2.

## 9. FreeMarker, Thymeleaf, and expression engines: beware of host APIs

In Java/JVM, template engines often have access paths to Java objects, reflection, methods, or expression languages. Inspecting **the actual configuration** matters more than inferring from product names.

### FreeMarker

FreeMarker controls how templates view Java objects via an **object wrapper**, along with settings regarding API access and object instantiation. During audit:

- Can client-submitted templates use built-ins that instantiate objects or access Java APIs?
- How is a policy like **TemplateClassResolver** configured in the version in use?
- Are `?api` or similar features permitted in templates outside trusted scope?
- Does the wrapper expose methods/services with side effects?
- Do any custom directives/template method models open the filesystem, database, or network?
- Can the template loader fetch templates outside the permitted area?

Do not conclude "banning one built-in makes it safe": object wrappers, method models, and custom directives must also be evaluated. With untrusted template sources, DTO data design and execution isolation remain critical.

### Thymeleaf and Spring Expression Language

Thymeleaf has multiple modes and integrates expression evaluation; Spring integration may use **SpringEL (SpEL)**. If an application accepts raw expressions/template fragments and feeds them into the engine with a context containing Spring beans, services, or request objects, privileged access paths can emerge.

Distinguish:

- Templates managed by developers that only bind data via models;
- Template sources authored by users/tenants;
- Expressions allowed by the engine under current configuration;
- Exposed objects, bean resolvers, method/property access, and utility objects.

An HTML template containing expression symbols **does not automatically suffer injection** if user input is strictly bound text. Risk rises sharply when requests can modify **template source** or become re-parsed expression strings.

### SpringEL/OGNL/MVEL in custom "templates"

Some products skip full template engines and invoke an **expression engine** directly to evaluate conditions in emails, workflows, or reports. If the expression source is user-determined, it remains **an interpreted language**. Inspect evaluation context configuration, object types, method resolvers, class/type references, and functions.

Do not assume a name like "safe expression" or a reduced context is a complete sandbox. If only search/filtering is needed, a **schema-defined DSL with field/operator allowlists** is usually easier to protect.

## 10. Liquid, Mustache, Handlebars, and EJS: varying capability levels

Not all template engines offer the same level of capability:

| Engine/group | Characteristics to examine | Sandbox implications |
| --- | --- | --- |
| **Liquid-style** | Template language typically logic-limited, with filters/tags and drop objects | Limit custom tags/filters, drop objects, includes, resources |
| **Mustache** | Primarily logic-less templates, yet may have partials/lambdas depending on implementation | Control lambdas/partials and data exposure, do not treat "logic-less" as absolute |
| **Handlebars** | Has helpers/partials and extension mechanisms depending on implementation | Audit helpers, context, partial loaders, and callables |
| **EJS** | Templates can contain executable JavaScript | Unsuitable for treating untrusted template source as harmless data |
| **Jinja2/Twig** | Has expressions, filters, tags; dedicated sandbox policies | Configure policy properly and restrict host capabilities |
| **FreeMarker/Thymeleaf** | Tightly integrated with object/expression APIs | Control wrappers/context, extensions, and source provenance |

Common takeaway: **engines with fewer features do not automatically guarantee absolute safety**. A custom filter can make network calls, a partial can disclose cross-tenant data, and a template with massive loops can cause DoS. When allowing template sources from untrusted users, engine capabilities and real boundaries still must be assessed.

In particular, do not try to build an "EJS sandbox" merely by hiding a few JavaScript variables inside the same high-privilege process. If a product must execute user-created JavaScript-equivalent code, design **untrusted-code execution** in an isolated worker.

## 11. Template loaders, includes/imports, and path traversal

Template source is not the only point clients can influence. **Template names** or **include paths** must also be controlled.

Example:

```python
# RISK: client chooses template name/path freely.
template_name = request_json["template"]
html = environment.get_template(template_name).render(data=context)
```

Even when all templates are `.html` files, `template_name` can still:

- Accidentally select an internal template meant only for admins or another tenant;
- Exploit how the loader resolves paths, namespaces, or symlinks if misconfigured;
- Activate a template holding higher-privilege custom filters/extensions;
- Fetch templates outside the permitted directory via custom loaders or template storage backends;
- Leak template existence/names via errors or response timing.

The typical solution uses **server-controlled template IDs**, mapped from an enum or authorized registry:

```python
ALLOWED_VIEWS = {
    "receipt": "receipt.html",
    "status": "status.html",
}

view = request_json["view"]
template_name = ALLOWED_VIEWS.get(view)
if template_name is None:
    raise ValueError("Template not permitted")

html = environment.get_template(template_name).render(context)
```

In real systems, `context` must be an authorized DTO, not raw `request` or database models. Multi-tenant registries must check template owner/tenant/version, not merely a shared name allowlist.

**Do not rely solely on `basename()` or regex stripping `../`** assuming the loader will always stay inside the root. Inspect specific loader behavior, normalization, namespaces, symlinks, Windows paths, includes/imports, and resolver mechanics when template names come from config/DB.

A trusted template can also include an **untrusted** template if the loader merges multiple sources without namespace separation. Inspect the dependency graph and policy for **every loaded template**, not solely the entrypoint.

## 12. Context data: fewer objects make sandboxes easier to defend

An anti-pattern is passing raw domain objects and services into context:

```python
# DO NOT let untrusted template source see broad capabilities.
html = template.render(
    request=request,
    session=session,
    current_user=user_entity,
    db=db_session,
    billing_service=billing_service,
    config=application_config,
)
```

Those objects may contain tokens, data-mutating methods, lazy-loading relationships, secrets, another tenant's content, or access paths developers never intended to expose.

Instead, build a **view model** containing only data needed for rendering:

```python
def receipt_view_model(order, principal):
    # require_access must check real permissions, not a boolean from the request.
    require_access(principal, order, action="orders.read")
    return {
        "customer_name": str(order.customer_display_name),
        "order_code": str(order.public_code),
        "total_display": format_money(order.total_cents),
    }
```

Next:

```python
context = receipt_view_model(order, principal)
html = environment.get_template("receipt.html").render(**context)
```

DTO checks:

1. Contains no secrets, ORM sessions, request/session objects, file handles, loggers, services, or credentials.
2. Contains only values authorized for **the current principal and tenant**.
3. Bounds collection item counts and string lengths prior to rendering.
4. Contains no callables or objects capable of running complex methods, unless covered by a separately designed/reviewed policy.
5. If rich text exists, specify clearly whether HTML or only text is allowed, and handle output per context.

Flattening context to scalars/lists shrinks the capability surface and avoids unexpected DB queries during rendering. Nevertheless, **minimal data can still leak** if output is sent to the wrong recipient or cached under keys lacking tenant scope.

## 13. Custom filters, helpers, and globals are privilege gateways

A sandbox may control built-ins, yet the application accidentally adds a filter performing side effects:

```python
# Do not grant the following filters to untrusted template source.
environment.filters["fetch_url"] = network_fetcher
environment.globals["lookup_invoice"] = privileged_invoice_service
```

Risk is not limited to "file or network access"; even a **read-only** helper can leak data if it runs under a system-wide service account. For instance, `lookup_invoice(order_id)` could read another tenant's order without enforcing principal policy.

Every filter/helper must answer:

- Is it a pure function over authorized input data?
- Does it have side effects (DB updates, emails, file writes, network calls, cache invalidation)?
- Can it be called with arbitrary input or trigger out-of-scope resource queries?
- Does it have timeouts, size limits, rate limits, and safe logging?
- Can it take method/class/module/path names and dispatch dynamically?
- Can it return privileged objects for the template to traverse deeper?

**Minimization principle:** for editor/tenant-created emails/reports, prefer pure filters, define clear input/output types, and deny all unneeded capabilities. For untrusted template sources, allowlisting filters alone is insufficient to declare a sandbox safe if the engine, loader, and runtime retain out-of-policy capabilities.

## 14. CPU, RAM, recursion, and output: language sandboxes are not enough

A template making zero OS calls can still consume massive resources:

- Iterating over very large lists;
- Deeply nested loops or recursive macros;
- String/collection operations creating huge objects;
- Triggering repeated property accesses or lazy DB queries;
- Repeatedly including/importing or rendering partials;
- Generating enormous HTML/email/PDF outputs;
- Triggering excessive logging upon errors.

Hence explicit **resource budgets** are needed:

| Resource | Where to bound | Policy example |
| --- | --- | --- |
| Template source bytes | API/registry before compilation | Cap template size by feature |
| Template structure | Parser/AST/policy | Limit tags, depth, include count, macro recursion if supported by engine |
| Context data | Service before render | Cap record count, text length, exposed fields |
| Render wall time | Worker/process supervisor | Kill worker upon deadline expiration |
| CPU and RAM | OS container/cgroup/quota | Dedicated limits per rendering job |
| Output bytes | Streaming/output layer | Abort if result exceeds limit |
| Concurrency | Queue/rate limit | Bound concurrent jobs and tenant quotas |
| File/network | OS sandbox | Deny if business requirements do not need it |

**Avoid confusion:** an HTTP request `timeout` does not necessarily stop a CPU-bound engine running in the same process. Thread cancellation or future timeouts may merely stop awaiting the result without killing the thread or reclaiming resources. When running untrusted source, a separate worker process is easier to constrain and terminate.

If rendered output flows onward into a PDF converter, email sender, or browser, **each downstream layer** introduces its own resource limits and risks. For example, a PDF renderer may fetch URLs or file resources, so checking Jinja/Twig alone while ignoring the PDF export layer is insufficient.

## 15. Out-of-process sandboxing: solution when untrusted template source must be accepted

For platforms letting customers create templates, the threat model may demand running untrusted source. Here, **an in-engine sandbox inside an API process holding broad credentials is insufficient**.

Reference architecture:

```mermaid
flowchart LR
    A["API: auth + permissions + validation"] --> B["Template registry / approved version"]
    B --> C["Job queue: source + minimal DTO"]
    C --> D["Isolated renderer worker"]
    D --> E["No app secrets, limited file/network"]
    E --> F["Bounded output + validation"]
    F --> G["Authorized storage / recipient"]
```

**Key controls**:

1. **Separate process identity:** worker does not run under an identity with system-wide database access or API secrets.
2. **Separate filesystem:** mount only template artifacts, required input data, and output directories; prefer read-only inputs, isolated temp directories, and never mount sensitive host filesystems.
3. **Default-deny network:** if email templates do not need outbound connections, workers should have no Internet or internal network access; prevent SSRF from helpers/resource loading.
4. **Minimal credentials:** do not pass API tokens, database URLs, cloud credentials, or the application server's full environment to workers.
5. **Engine policy:** disable/restrict unsafe attributes, functions, filters, loaders, and template includes per engine capability.
6. **Quotas:** CPU, RAM, duration, process count, output bytes, concurrent jobs, tenant limits.
7. **Lifecycle:** worker context and temporary files are isolated; never retain global state from tenant A while processing tenant B.
8. **Artifact integrity:** jobs reference **the approved runnable template version**, not merely a mutable template name.
9. **Output boundary:** only authorized owners/tenants can view rendered outputs; validate output before sending emails, displaying HTML, or generating PDFs.
10. **Monitoring:** log event IDs, template versions, outcomes, resource usage, and reason codes without recording secrets.

Containers are not automatically complete security sandboxes. Inspect user settings, privileged mode, capabilities, mounts, namespaces, seccomp/AppArmor/SELinux, networking, and kernel exposure. For strong isolation needs, VM/microVM workers may be warranted; the choice depends on attacker capability and data sensitivity.

**An important architectural exception:** If the tool only needs a few placeholders and simple formatting, building a system with a **restricted template grammar** is far better than running a powerful engine inside a complex sandbox. Do not add flexibility beyond business requirements.

## 16. Template registry, approval, and multi-tenant authorization

An application may follow a workflow:

```text
Draft → Review → Approved → Published → Revoked
```

Each state permits different actors and actions. Protect:

| Action | Policy to check |
| --- | --- |
| Create draft | `templates.create` within tenant |
| Edit source | `templates.update` with owner/tenant |
| View draft | Read permission for draft and preview data |
| Approve/publish | Dedicated role; never self-approved from request |
| Run render | `templates.render` on valid version |
| Read data to bind | Object-level/tenant read policy |
| View output/email preview | Job and recipient permissions |
| Revoke | Administrative permission; jobs/caches stop running revoked versions |

Do not trust a JSON field like `"approved": true` or a client-sent `X-Tenant-Id` header as proof of authorization. The template registry must record owner, tenant, version, status, and approval source in controlled storage.

**Race and cache issues:** If preview uses version 5 while a background job loads the "latest template" which is version 6 edited by another editor, executed content may differ from the approved version. Use immutable content hashes/versions in jobs, check publish status at dispatch per policy, and define handling when a version is revoked.

With multiple tenants, compiled template and output cache keys must include **tenant, template ID, version, and engine/policy version** to prevent mixing templates or data. All sensitive info in logs/previews must also check permissions, not only the template creation page.

## 17. Second-order injection, double rendering, and indirect data sources

An often-missed bug because initial code used parameterized SQL:

```text
Step 1:
  POST /cms/content saves string "welcomeText" into database as data.
  SQL uses prepared statement → no SQL injection at storage time.

Step 2:
  Email job fetches welcomeText from database.

Step 3:
  Job executes: from_string("Hello " + welcomeText).render(context)
  → welcomeText is now inside template source, potentially becoming SSTI.
```

This is **second-order template injection**: data harmless at storage time becomes dangerous when **later usage** turns it into a template program.

Another flaw is **double rendering**:

```python
# Pass 1: user content is data.
first_pass = trusted_template.render(message=user_text)

# Pass 2: data is already inside output and gets re-parsed as template source.
final = environment.from_string(first_pass).render(other_context)
```

Do not use a second render pass to "resolve remaining placeholders" if the prior output contains untrusted data. If two composition layers are needed, use **includes/macros/template inheritance from trusted sources** or an explicit data model, rather than re-parsing HTML already holding user data.

Sources to audit:

- "title", "description", "email body" fields in databases;
- User-generated rich text or comments;
- Partner APIs sending HTML/text;
- Marketing configs/imports from spreadsheets;
- Report templates stored in object storage;
- Templates generated by AI or automation;
- Output of another template;
- Translation/i18n strings containing placeholders;
- Template partials fetched by ID from tenant-managed registries.

Do not label data "trusted" solely because it **already resides in a database or configuration file**.

## 18. Auditing and logging: do not let sandboxes become secret-leak channels

A render event can log:

```json
{
  "event": "template.render",
  "templateId": "mail-014",
  "templateVersion": 7,
  "tenantId": "tenant-a",
  "renderJobId": "render-981",
  "outcome": "denied",
  "reasonCode": "DISALLOWED_TEMPLATE_CAPABILITY"
}
```

These fields must be **verified by the service**. Do not let clients supply outcome, scope, or template ownership as trusted facts.

Logging guidance:

- Log event type, template ID/version, verified tenant, engine/policy version, duration, resource usage, and error codes.
- Do not log full contexts (often holding personal data), secrets, session tokens, database credentials, or host objects.
- Do not return stack traces, internal file paths, sensitive class names, privileged source code, or template loader locations in responses.
- If storing template sources for investigation, enforce read permissions, retention, versioning, and secret checks; ordinary logs can use hashes/version references.
- Distinguish policy denials, syntax errors, missing templates, timeouts, oversized output, and engine unavailability in monitoring.
- Never "fail open" by re-running templates with **the sandbox disabled** when rendering errors occur.
- Never automatically fall back to a less restrictive template engine when the sandbox rejects an expression.

User error messages should be clear about **permissions or template validity** without disclosing info helpful for probing internal runtimes. Approval workflows can surface filtered lint/validation reports to authorized editors, separate from public responses.

## 19. Matrix of misconceptions to avoid

| Misconception | Why it is wrong | Appropriate defense |
| --- | --- | --- |
| "Sandbox is enabled so any template is safe" | Engine/version/extensions may have out-of-policy capabilities and DoS | Threat model, updates, tests, isolated workers when needed |
| "HTML escaping blocks SSTI" | Source is still interpreted by engine before output escaping | Never concatenate data into source; binding |
| "Sandbox automatically prevents XSS" | Templates can output unescaped HTML | Autoescape and contextual output encoding |
| "Input inside DB is trusted" | May have been saved by users and later loaded as source | Provenance checks, versioning/approval |
| "Disallowing the `import` keyword is enough" | Language, methods, extensions, filters retain many capabilities | Comprehensive policy, AST/grammar, host access controls |
| "Binding a dictionary removes all risk" | Dictionary may hold objects/services or cross-tenant data | Minimal DTO, authorization |
| "Jinja2 sandbox is an OS container" | Sandbox operates inside interpreter/process | Worker identity, filesystem/network/quotas |
| "Only a few filters enabled means data cannot leak" | Filters/helpers can have side effects or read DB | Audit each callable and permission |
| "Template loader only reads .html files so it's safe" | Paths, namespaces, symlinks, includes, and permissions still matter | ID allowlist, loader scope, versioning |
| "An HTTP timeout stops looping templates" | May only cancel awaiting; engine keeps running | Process-level timeout/kill and quotas |
| "Tenant A preview needs no permissions" | Previews may use real data, get cached and shared | Owner/tenant scoping, DTO, isolation |
| "Liquid/Mustache have low logic so they can't be abused" | Custom helpers/partials and resource exhaustion still exist | Check implementation, capabilities, quotas |
| "Sandbox error -> retry without sandbox" | That is failing open into higher privileges | Fail closed, audit/alert |

## 20. Engine sandbox and template injection test suite

Execute inside an **authorized test environment**, using dummy fixtures and excluding real secrets from context. For user-created template sources, run tests inside isolated workers. Tests must prove **source integrity**, **policy enforcement**, and **isolation**.

| Test case | Data or behavior | Expected result |
| --- | --- | --- |
| Trusted template + normal data | `name="Alice"` | Renders properly, source unchanged |
| Data with template symbols | `name="{{ 7 * 7 }}"` | Displayed as data, not executed in second pass |
| Data with HTML | Markup-like string | HTML-autoescaped in appropriate context |
| `safe`/raw HTML filter | User-controlled rich text | Does not bypass output policy |
| Template source from request | Unauthorized `templateSource` field sent | Rejected prior to compile/render |
| Disallowed expression | Template tries out-of-policy attribute/method | Sandbox denies |
| Privileged custom function | Calls helper outside allowlist | Unregistered/uninvocable |
| Host object leakage | Context accidentally holds DB/service object | Contract tests catch it, capability unexposed |
| Out-of-library include | Selects cross-tenant internal partial | Denied |
| Abnormal template path | Relative path, traversal-like name | Does not open resources outside namespace |
| Cross-tenant | User A uses B's template/preview | Authorization denies |
| Revoked version | Job calls revoked template version | Does not run against policy |
| Cache scoping | Alternating A/B with same template name | Does not mix templates/contexts |
| Extremely long string | Render data exceeds limit | Input/output limits engage |
| Many loop iterations | Large collection or deep template loops | Job constrained by CPU/time limits |
| Deeply nested macros/includes | Recursive dependencies or include cycles | Blocked by engine/policy/resource limits |
| Oversized output | Template generates megabytes of text | Streaming/output quota blocks |
| Worker with dummy secret | Inject fake env var on API worker | Rendering worker sees no out-of-allowlist secrets |
| Network/file access | Template/helper probes disallowed capability | OS/engine policy blocks |
| Error handling | Sandbox policy violation | Fail closed, no fallback engine executed |
| Logs and stack traces | Exception from filter or render | Does not leak secrets/paths/host objects |
| Double render | Pass-1 output contains template symbols | Output not fed to pass-2 parser |
| Engine upgrade | Upgrade Jinja/Twig/extensions | Policy regression tests still PASS |
| Output to browser | HTML placed in DOM | Application XSS controls and CSP |
| Output to PDF/email | Renderer loads URLs or resources | Independent protocol/network/file restrictions |

### Testing that data is not re-parsed into templates

For the Jinja2 example in Section 6, an essential test:

```python
def test_input_is_data_not_template_source():
    html = render_receipt(
        customer_name="{{ 7 * 7 }}",
        order_code="ord-123"
    )
    # Template symbols stay inside rendered data, not turned into 49.
    assert "{{ 7 * 7 }}" in html
    assert "<p>Order code: ord-123</p>" in html
```

This tests the **source/data boundary** with illustrative data, not general proof that the sandbox cannot be bypassed. Additional tests are needed for method-call policies, includes/loaders, custom filters, authorization, and worker isolation.

### What should capability tests observe?

For features letting editors configure templates, include a test template requesting a **forbidden dummy capability** (such as a function registered in tests that policy disallows). Confirm compilation/rendering **is denied** and the capability **was never called**. That is better than checking only HTTP error status, since a renderer could trigger side effects before throwing an exception.

For isolated workers, tests should not check only template output. Verify the process actually runs as a low-privilege user, cannot see app secrets, cannot access network/files outside allowed areas, and terminates when exceeding quotas. Do not infer isolation solely from a configuration flag in code.

## 21. Practice scenario: tenant-authored email template

A SaaS platform allows tenants to create notification emails. Current API:

```python
# UNSAFE: illustrates a design with multiple broken boundaries.
template_text = request_json["template"]
tenant_id = request_json["tenantId"]

html = jinja_environment.from_string(template_text).render(
    customer=full_customer_entity,
    invoice=invoice_entity,
    request=request,
    database=database_session,
    config=app_config,
)
send_email(html, recipient=request_json["recipient"])
```

The system runs the renderer inside the same web process holding database credentials for all tenants. Templates are stored in the DB via parameterized SQL, and the frontend has a regex blocking the `import` keyword. Developers believe it is safe because Jinja2 has autoescape.

**Task:** analyze the flaws and propose designs at two tiers: (A) editors edit only text/placeholders; (B) the product genuinely needs flexible template source.

### Solution hints

**Current issues:**

1. `template_text` comes directly from the request and becomes **template source**. A regex blocking one keyword is not a complete sandbox.
2. Autoescape protects certain **HTML output** contexts, not preventing template source from evaluating expressions or invoking capabilities.
3. `full_customer_entity`, `invoice_entity`, `request`, `database_session`, and `app_config` expose excessive unneeded data/capabilities in render context.
4. Client-sent `tenant_id` proves no authorization. Risk of reading tenant B's data and sending to cross-tenant recipients.
5. Client-chosen `recipient` can become a channel sending data to unauthorized targets. Recipient policy and email-sending authorization are needed.
6. Rendering in the same high-privilege web process raises impact if the engine has bugs or unsafe custom helpers.
7. Saving via prepared statements prevents SQL injection at DB write time, not solving **SSTI at render time**.
8. No CPU/memory/output limits or clear template version/approval policy.

**Tier A — restricted text + placeholders:**

```text
POST /tenant-email-template { templateId, subjectText, bodyParts }
  -> authenticate + authorize templates.update
  -> parse schema with allowlisted placeholder IDs
  -> store structured data, do not accept arbitrary template expressions
  -> when sending: load trusted template + authorized DTO context
  -> bind text into placeholders, autoescape HTML
  -> verify recipient falls within permitted scope
  -> bounded output + audit
```

Examples of permitted placeholders: `customer_name`, `order_code`, `total_display`. If editors want another "dynamic field," they must choose from a server-approved field registry. Do not accept free-form expressions like `object.method(...)`.

**Tier B — tenant-authored template source:**

```text
Template upload/edit
  -> owner/tenant validation
  -> lint, policy check, versioning, and approval
  -> engine-specific sandbox policy (tags/filters/functions/host API)
  -> render job carrying immutable source/version + minimal DTO
  -> isolated worker: no app secrets, file/network deny, CPU/RAM/time quotas
  -> output size/HTML policy + recipient authorization
  -> audit + store output by tenant + revocation path
```

At Tier B, keep engine versions updated/pinned and test policies, avoiding host-object exposure, out-of-scope loaders, and custom filters with side effects. An in-engine sandbox is one layer; it **does not replace** worker isolation and OS/network restrictions for untrusted templates.

**Minimal test cases**: `{{ 7 * 7 }}` symbols in **data text** are not executed; templates invoking forbidden capabilities are denied; includes of tenant B templates are blocked; context holds no secrets; renders terminate when exceeding quotas; revoked template versions are not executed; emails do not go to unauthorized recipients; HTML data is encoded properly; A cannot access B's previews.

## Key takeaways

**An engine sandbox is a mechanism to restrict template language capabilities, not a license to feed arbitrary untrusted template sources into a privileged process.** The best defense is keeping **template source trusted and fixed**, passing input through **render context/binding**, using minimal DTOs, and **context-appropriate HTML autoescaping**. If business requirements allow creating template source, govern tags/filters/functions/host objects/loaders under a **deny-by-default policy**, bind to approval/version/tenant rights, cap CPU/RAM/output, and when needed render inside a **low-privilege isolated worker without secrets or unneeded network/file access**. Test SSTI, XSS, second-order/double rendering, capability bypasses, resource exhaustion, cache leaks, and authorization to preserve boundaries from **data → template source → engine → output → recipient**.
