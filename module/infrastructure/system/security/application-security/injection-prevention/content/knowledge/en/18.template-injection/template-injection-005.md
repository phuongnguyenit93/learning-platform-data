# Minimal render context — reducing data and privileges exposed to the template engine

> **Chapter:** Template injection  
> **Lesson:** Minimal render context  
> **Scope:** Application Security — Injection Prevention

## Learning objectives

After this lesson, you can:

1. Explain what a **render context** is and why a context containing excessive objects, methods, helpers, or secrets can escalate the consequences of **server-side template injection (SSTI)**.
2. Distinguish **template source** from **values passed into a template**, as well as distinguishing **context minimization** from **output encoding**, sandboxes, validation, and authorization.
3. Apply the **least privilege / least data** principle: construct view models/DTOs containing strictly the primitive fields used by the template, avoiding passing raw requests, sessions, ORM entities, services, database connections, or application configs.
4. Design **trusted templates + data-only contexts**, map template names via allowlists, restrict helpers/filters/globals, and enforce data authorization **before rendering**.
5. Build defensive examples with Jinja2, Django templates, Handlebars, and Java systems with expression languages; understand each engine's security limits.
6. Test context shape, sensitive fields, nested data, harmless SSTI probes, XSS encoding, multi-tenancy, template globals, caching, background jobs, and logs.
7. Identify when **user-written templates** require dedicated feature design; minimizing context **does not turn a full-featured template engine into a safe sandbox**.

## 1. What is a render context?

A **template engine** combines *template source* (content template containing variables and sometimes expressions) with a **render context** (the dataset accessible to the template) to generate HTML, emails, PDFs, documents, or notifications.

Example simple template:

```html
<h1>Hello {{ customer.display_name }}</h1>
<p>Status: {{ customer.status }}</p>
```

Data passed at render time might be:

```json
{
  "customer": {
    "display_name": "Lan Nguyen",
    "status": "active"
  }
}
```

In this design, the template needs only **two values**. If the server instead puts the entire application, user session, database objects, and dozens of other attributes into the context, it creates a **data/privilege surface far larger than required for display**.

Conceptual example of an overly broad context:

```python
context = {
    "customer": full_orm_customer,
    "request": request,
    "session": session,
    "settings": app_config,
    "db": database_session,
    "service": privileged_service,
}
```

Even if the current template only uses `customer.display_name`, other elements can become reachable from template expressions depending on the engine/configuration, or leak information upon SSTI errors, template debugging, logs, or an unreviewed template.

**Minimal render context** means: *Pass to the renderer only the data and execution capabilities that an approved template genuinely needs — nothing more.*

## 2. Why can context become a security boundary?

Template engines typically provide variables, attributes, item access, operators, loops, filters, helper functions, or expression syntax. Engine privilege levels vary by product, version, and configuration.

If **template source** can be controlled by an untrusted party, expression sections can access items in the render context, and sometimes reach other capabilities provided by the engine/environment. Impacts can include:

- Reading sensitive fields of passed objects.
- Accessing user/session info or configuration.
- Calling methods on objects with side effects, if permitted by the engine.
- Using helpers to read resources, call services, or execute unintended features.
- Rendering another tenant's data because the service failed to check permissions beforehand.
- Causing CPU/memory consumption via loops, nesting, or expensive helpers.
- Producing dangerous output when autoescaping is disabled or bypassed.

**Not every template engine allows all these behaviors.** Some engines restrict expressions, some resemble full programming languages, and some autoescape HTML. Therefore, one must evaluate **the specific engine, template provenance, exposed objects, and actual policy**.

### Two dimensions of trust

| Component | Typical source | Risk | Control direction |
| --- | --- | --- | --- |
| Template source | File in deployment | May contain privileged expressions | Code review, managed template loader |
| Template source | Users, email, CMS, DB | May contain attacker-chosen syntax | Do not compile with full-power engine; use restricted DSL/isolation |
| Context value | Validated DTO | Primarily data | Restrict fields, types, contextual output encoding |
| Context object | ORM model, request, service | Carries many fields/methods/capabilities | Convert into minimal view model |
| Template globals | Engine configuration | May contain broad-privilege functions/helpers | Audit and remove unneeded capabilities |
| Filters/helpers | Plugins, developer-defined code | May read files, network, database | Allowlist, pure helpers, policies |
| Loader/include | Template name, partial path | May open unintended templates | Trusted loader, template name allowlist |

**A small context does not automatically make untrusted template source safe.** Engines may have built-in globals, include/import paths, or access capabilities outside the context.

## 3. Data injection, template injection, and XSS differ

Consider a user value:

```text
{{ 7 * 7 }}
```

When it is a **data value** in a trusted template:

```python
template = env.get_template("customer_detail.html")
html = template.render({"customer_note": "{{ 7 * 7 }}"})
```

and inside the template there is only:

```html
<p>{{ customer_note }}</p>
```

then the note content **is not interpreted a second time as an expression**. It is output as data and may be HTML-escaped per configuration. Curly braces do not magically turn into code just because they appear in a value.

Conversely, if the application takes **client-submitted content as template source**:

```python
# UNSAFE if caller lacks template authoring authorization.
source = request_json["template"]
html = env.from_string(source).render(context)
```

then `{{ 7 * 7 }}` lies inside **template grammar** and can be evaluated by the engine. This is the critical boundary of **SSTI**.

**XSS** is a separate issue in the **browser**: HTML output containing untrusted data is not encoded for its position. Even with completely trusted template source and a tiny context, disabling autoescape or inserting unsanitized HTML directly can still create XSS.

### Comparison table

| Issue | Interpreter/failure point | Primary mitigation |
| --- | --- | --- |
| SSTI | Server template engine interprets untrusted template source | Use only trusted templates; do not recompile data |
| Overprivileged context | Template sees more data/methods than needed | DTO allowlist, do not pass privileged objects |
| XSS | Browser interprets unsafe HTML/JS/CSS/URL | Contextual output encoding, sanitization when needed |
| Authorization | Returning unauthorized data or invoking side effects | Check principal, object/tenant, field before rendering |
| Resource exhaustion | Overly expensive loops/expressions/helpers | Quotas, timeouts, data and template limits |

A single feature can suffer from **multiple flaw types simultaneously**, so do not treat a single mechanism like autoescape as complete protection.

## 4. Secure data flow model

```mermaid
flowchart TD
    A[HTTP / queue / DB / CMS] --> B[Schema validation]
    B --> C[AuthN + tenant, object, field AuthZ]
    C --> D[Service returns authorized data]
    D --> E[View model: field allowlist and narrow types]
    E --> F[Trusted template chosen via allowlist]
    F --> G[Render with reviewed globals / helpers]
    G --> H[Encoding for HTML / email / JSON / PDF]
    H --> I[Response and safe audit]
    J[Client-supplied raw template / expression] --> K[Do not compile in full-privilege engine]
```

The recommended model places **authorization before projection and rendering**. Do not pass an entire entity hoping the template will hide fields the caller is not allowed to see.

Four boundaries to uphold:

1. **Template source** is managed by developers/reviewed deployments.
2. **Render context** is a data-only projection containing strictly display fields.
3. **Execution capability** via globals/helpers/filters is controlled separately, not pulled automatically from a service container.
4. **Output** is encoded for its exact position and contains only authorized information.

If a system lets someone edit templates, classify them as **an actor authorized to create render logic**, not merely someone editing plain text.

## 5. Minimal context means minimal both in data and in capabilities

A context can be small in field count yet still very powerful:

```python
# Only one key, yet holds a service with permission to read the entire database.
context = {"service": admin_service}
```

Conversely, a context with three small tables containing only strings/numbers/booleans can be far less privileged:

```python
context = {
    "customer": {
        "display_name": "Lan Nguyen",
        "status_label": "Active",
    },
    "can_download_invoice": False,
}
```

Therefore, do not measure safety by key count alone. Evaluate along two axes:

- **Data:** Does this key carry tokens, private attributes, multi-tenant data, PII, or fields not permitted to be disclosed?
- **Capability:** Is the value a function, object with methods, database handle, request, HTTP client, filesystem, module, or callable helper?

### Four levels of context exposure

| Level | Example | Recommendation |
| --- | --- | --- |
| Primitive | Bounded string, bool, integer | Preferred |
| Narrow DTO/collection | Dict/list of primitives and approved DTOs | Preferred when needed |
| Domain object/ORM model | Entity with lazy-loading and sensitive fields | Avoid passing directly |
| Infrastructure object | Request, app config, DB session, service, module, logger, command runner | Never pass into user template contexts |

**A DTO is not a silver bullet.** If a DTO itself has methods accessing the network, holds secrets in hidden fields, or has getters querying the database, it is not genuinely data-only. Projections should be built **explicitly** into simple values.

## 6. Anti-pattern: passing raw models, requests, and services

Common web framework example:

```python
# DO NOT when render context needs minimal info.
return render_template(
    "customer_detail.html",
    customer=customer_orm_entity,
    request=request,
    app_config=current_app.config,
    db=db_session,
    billing_service=billing_service,
)
```

Risks:

- The ORM entity may contain `password_hash`, `internal_notes`, `payment_token`, or unintended relationships.
- The template may read unexpected attributes or trigger **lazy loading**, causing uncontrolled database queries.
- Request/session may carry cookies, headers, authorization contexts, or private data.
- Application config may contain keys, internal endpoints, and secrets.
- Service/DB handles carry read/write capabilities, not just data.
- Logging/debugging the context can expose the entire object structure.

**Do not conclude every framework exposes objects identically.** Attribute/method access depends on the engine, wrappers, sandbox, framework, and version. However, **there is no need to pass those objects into context** if the template only displays name and status.

### What not to do

```python
# Do not create projections by copying all model attributes.
context = {"customer": customer.__dict__}

# Do not automatically serialize all ORM fields.
context = {"customer": serialize_all_fields(customer)}

# Do not spread entire request/context into the template.
context = {**request_data, **internal_objects}
```

These patterns cause the context to change silently whenever fields are added to models or request schemas. A new sensitive field can automatically slip into the template without security review.

## 7. Designing allowlisted view models/DTOs

A **view model** is a data structure dedicated solely to one screen or report type. Each screen picks the exact fields needed for display.

For example, a customer detail screen only needs:

```json
{
  "customer": {
    "display_name": "Lan Nguyen",
    "status_label": "Active"
  },
  "note": "Customer prefers email contact"
}
```

Whereas the domain model might contain:

```text
Customer
  id
  tenant_id
  email
  display_name
  status
  password_hash
  internal_risk_score
  payment_token
  private_notes
  billing_relationship
  audit_history
```

The screen does not need all of those fields. The view model should be **constructed explicitly**, not copied automatically from objects.

### Principles during projection

1. Use a **field allowlist** tailored to the specific template and viewer role.
2. Put **authorized results** into the projection; do not merely hide fields inside the template.
3. Use **primitives or data-only mappings/lists**; avoid methods, descriptors, and lazy loaders.
4. Select **approved display labels** instead of passing business policies/services into context for the template to decide.
5. Limit nesting depth, element count, string size, and row count.
6. Restrict **internal identifiers** if the template does not need them.
7. Do not pass secrets hoping the template author "won't use them."
8. Write tests asserting that **new fields on ORM models do not automatically appear in the context**.

In systems with strict permission constraints, querying only required columns directly from the repository can be better than loading full entities and projecting afterward. Nevertheless, owner/tenant checks must still be enforced and side channels avoided.

## 8. Python/Jinja2: fixed templates, narrow data context

Jinja2 example illustrating separation of **template code** from **customer data**. Templates are deployed with the application, not taken from requests.

### 8.1. Configuring the template engine

```python
from jinja2 import DictLoader, Environment, StrictUndefined, select_autoescape

TRUSTED_TEMPLATES = {
    "customer_detail.html": """
        <h1>{{ customer.display_name }}</h1>
        <p>Status: {{ customer.status_label }}</p>
        <p>Note: {{ note }}</p>
    """,
    "invoice_summary.html": """
        <h1>Invoice Summary</h1>
        <p>{{ invoice.total_label }}</p>
    """,
}

TEMPLATE_BY_PAGE = {
    "customer-detail": "customer_detail.html",
    "invoice-summary": "invoice_summary.html",
}

env = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)
```

Points to distinguish:

- `DictLoader` is simply an **example loader holding trusted templates**. Real applications can use template files in deployment, with managed write permissions and include/import paths.
- `select_autoescape` helps HTML-escape data in configured templates/extensions; **it is not an SSTI sandbox**.
- `StrictUndefined` helps catch missing variables caused by integration bugs instead of silently leaving blanks; **it is not an authorization mechanism**.
- `env` has built-in default globals/filters/tests and possibly extensions; a small context **does not erase these capabilities**. The actual environment and plugins must be audited.

### 8.2. Building a typed and scoped context

```python
ALLOWED_STATUS_LABELS = {
    "active": "Active",
    "disabled": "Suspended",
}

def build_customer_context(record, note: object) -> dict:
    # record comes from a repository that already checked tenant and read permission.
    name = record.display_name
    status = record.status

    if not isinstance(name, str) or not 1 <= len(name) <= 120:
        raise ValueError("Invalid customer name")
    if not isinstance(status, str) or status not in ALLOWED_STATUS_LABELS:
        raise ValueError("Invalid status")
    if not isinstance(note, str) or len(note) > 500:
        raise ValueError("Invalid note")

    return {
        "customer": {
            "display_name": name,
            "status_label": ALLOWED_STATUS_LABELS[status],
        },
        "note": note,
    }
```

There is no `record.__dict__`, ORM session, request, service, secret, or config in the context. If `payment_token` is added to the model in the future, it **does not automatically appear** in the projection.

### 8.3. Rendering after authorization checks

```python
def render_customer_page(customer_id: str, principal, repository, note: str):
    if not isinstance(customer_id, str) or not 1 <= len(customer_id) <= 64:
        raise ValueError("Invalid customerId")

    # Repository must enforce tenant/owner based on trusted principal.
    record = repository.get_customer_for_viewer(customer_id, principal)
    if record is None:
        raise LookupError("Authorized resource not found")

    context = build_customer_context(record, note)
    # Template name is a server-side constant.
    template = env.get_template(TEMPLATE_BY_PAGE["customer-detail"])
    return template.render(context)
```

**This is a rendering-layer defense example, not a complete web app.** The repository must verify object authorization and return data only for the principal; the HTTP handler also needs error boundaries, authentication, request limits, valid caching, and appropriate response headers.

In particular: if the application has **template globals, context processors, or extensions** that automatically inject objects, checking only the `context` dict in this function **does not confirm the entire rendering environment is minimal**.

## 9. Unsafe pattern: turning data into template source a second time

An application sometimes lets users customize notes:

```python
note = "{{ 7 * 7 }}"
context = {"note": note}

# Right: note is strictly data in a server-managed template.
html = env.get_template("customer_detail.html").render(context)
```

Do not attempt to "re-render" user content:

```python
# UNSAFE when note is user-controlled.
html = env.from_string(note).render(context)
```

Similarly, do not construct template source via string concatenation:

```python
# UNSAFE: user_note can become template syntax.
source = "<p>" + user_note + "</p>"
html = env.from_string(source).render(context)
```

The root issue is not how many fields are in the context, but that **the user gets to decide the syntax of the template program**. A small context can reduce certain consequences yet **does not prove the engine has no other ways to reach sensitive capabilities**.

### Data invariant

With a note containing `{{ 7 * 7 }}`, after rendering through a fixed template, it must appear as **text**, not turn into the arithmetic result `49`. This is a test **separating data and template source**, not a destructive exploitation testing method.

## 10. Jinja2: globals, filters, tests, and extensions live outside the context dict

An application can pass a small context while the environment still provides broad capabilities:

- **Globals:** values and callables referenceable by templates.
- **Filters:** data transformations, possibly custom-installed by the application.
- **Tests:** conditional checks, potentially invoking complex logic.
- **Extensions:** adding syntax or behaviors.
- **Loader:** choosing files/templates, supporting includes and inheritance.
- **Object attribute access:** engine mechanism for fetching attributes on exposed values.

Example helper added to the environment:

```python
# DO NOT put a broad-privilege helper into ordinary templates.
env.globals["admin_service"] = privileged_admin_service
```

Even if each render's context only has `{"name": "Lan"}`, that global remains present in the engine. Therefore **auditing context must cover environment configuration**, not solely the `render(context)` argument.

### Configuration principles

1. Do not register database sessions, command runners, request objects, or privileged services as shared globals.
2. Only register helpers with **clear purpose, narrow input types, and no side effects** when truly needed.
3. Do not open helpers like `getattr(object, name)`, `call(method, args)`, or `eval(expression)` to templates.
4. Separate engines used for standard templates from high-privilege special engines, if any exist.
5. Manage template sources, loader search paths, filesystem permissions, and included files.
6. Test the list of application-installed helpers/globals and review changes after every upgrade.

**Do not assume deleting all globals is a sufficient security strategy**: a template engine may have its own expression language, built-ins, and object model. When template source is untrusted, the preferred option is **not using a full-powered engine to compile it**.

## 11. Helpers and filters: allow data transformation, do not grant new privileges

A reasonable helper might only format currency:

```python
from decimal import Decimal

def format_amount(amount: Decimal) -> str:
    if not isinstance(amount, Decimal):
        raise ValueError("Invalid amount type")
    return f"{amount:,.2f}"
```

However, if a helper can read arbitrary files, fetch URLs, query databases, or execute commands, the template gains a **capability** beyond the passed data.

| Helper | Nature | Recommended approach |
| --- | --- | --- |
| Format numbers/dates from validated values | Content transformation | Allow when needed; control locale |
| Map enum to label | Closed logic, minimal data | Can be computed in service prior to rendering |
| Render an approved partial | Depends on template loader | Allowlist partials, audit includes |
| Query database directly | I/O, data privileges | Avoid inside templates; fetch in service |
| HTTP fetch to arbitrary URL | Network/SSRF | Do not expose as arbitrary helper |
| Read filesystem | Filesystem | Do not expose to user templates |
| Invoke shell/script | Execution capability | Do not expose |
| Call arbitrary method by name | Dynamic dispatch | Do not expose; dedicated operation registry |

The strongest principle is that **templates should describe presentation**, not fetch data themselves, check permissions themselves, or trigger side effects.

## 12. Django templates: explicit data and context processors

With Django, a narrow view model can be built:

```python
# Service helper example, excluding URL routing.
def make_customer_view_model(customer, principal):
    if not principal.can_read_customer(customer.id):
        raise PermissionError("Unauthorized")

    return {
        "display_name": customer.display_name,
        "status_label": (
            "Active"
            if customer.status == "active"
            else "Suspended"
        ),
    }
```

When rendering:

```python
from django.shortcuts import render

def customer_detail(request, customer_id):
    customer = get_customer_for_viewer(customer_id, request.user)

    view_model = make_customer_view_model(customer, request.user)
    return render(
        request,
        "customers/detail.html",
        {"customer": view_model},
    )
```

Key point: with `render(request, ...)`, **context processors** configured in the template backend can supply extra data beyond the explicitly passed dict. A project might enable processors for `request`, authentication, messages, or shared data.

Hence when applying "minimal render context":

- Inspect the list of enabled **context processors**.
- Avoid processors that automatically inject full services, settings, sessions, or broad-privilege models into every template.
- Keep templates and inclusion tags scoped to necessary data access.
- Do not assume the dict in the `render` call is **the entire** final context.
- Do not thoughtlessly drop other framework protections, such as form CSRF tokens, just to eliminate one context variable.

**Django template engine and Jinja2 have different grammars and access mechanisms.** Do not generalize security conclusions from one engine to the other; verify the project's backend configuration, custom tags/filters, and context processors.

## 13. JavaScript/Handlebars: plain object data and restricted helpers

Handlebars is commonly used to render templates with `{{variable}}` syntax. For developed and reviewed templates, supply a small **plain data object**:

```javascript
import Handlebars from "handlebars";

const TRUSTED_TEMPLATE = [
  "<h1>{{customer.displayName}}</h1>",
  "<p>{{customer.statusLabel}}</p>",
  "<p>{{note}}</p>"
].join("");

const compiled = Handlebars.compile(TRUSTED_TEMPLATE);

function renderCustomer(customer, note, principal) {
  if (!principal.canReadCustomer(customer.id)) {
    throw new Error("Unauthorized");
  }
  if (
    typeof customer.displayName !== "string" ||
    typeof note !== "string" ||
    note.length > 500
  ) {
    throw new Error("Invalid data");
  }

  const context = {
    customer: {
      displayName: customer.displayName,
      statusLabel:
        customer.status === "active" ? "Active" : "Suspended"
    },
    note
  };

  return compiled(context);
}
```

Here:

- `TRUSTED_TEMPLATE` is fixed source; user data is not compiled.
- Context contains only plain objects and strings, no DB handles or services.
- Standard Handlebars `{{...}}` syntax **HTML-escapes** output by default in supported contexts.
- Do not use `{{{...}}}` (triple braces) or helpers returning `SafeString` with untrusted data without a strict sanitization policy.

### What to review separately

- **Custom helpers** can do far more than formatting.
- **Partials** and dynamically chosen template names must be allowlisted.
- Prototype access or runtime options vary across versions; do not rely on runtime flags to compensate for contexts containing overprivileged objects.
- Use object literals/projections rather than passing raw request/service class instances.
- If letting clients submit template source and calling `Handlebars.compile`, treat that as a feature with a **different** trust boundary; do not assume it is safe simply because Handlebars is more limited than some other engines.

**Context minimization remains valuable** even with less expressive template engines, because it reduces exposed information when templates are modified, helpers are abused, or logs/debugging leak context.

## 14. EJS, Pug, and template engines with strong execution capabilities

Some server-side engines allow templates to contain syntax close to or equivalent to program code. With such engines, **template source** must be treated as **application code**.

Example in EJS:

```ejs
<h1><%= customer.displayName %></h1>
```

`<%= ... %>` typically outputs HTML-escaped data, while `<%- ... %>` outputs unescaped content. This is an XSS-related distinction. However, **no form of output escaping turns user-edited template source into safe executable code**.

Principles:

1. Compile only template files approved by developers/deployment.
2. Do not pass raw `req`, `res`, session, database handles, or Node modules as locals.
3. Do not use `include` or path resolution based on raw user input.
4. For templates allowing code execution, **untrusted template source** must be handled like a code-execution feature, requiring proper isolation or replacement with a restricted DSL.
5. When applications want "customizable" emails, usually provide an editor with **approved data placeholders**, rather than letting users enter arbitrary template code.

**Context minimization is not a sandbox**: when a template engine itself offers powerful code execution, merely hiding a few locals is not an adequate security boundary for running attacker-controlled templates.

## 15. Java/Thymeleaf and expression languages: avoid exposing domain services

In Java, some template engines feature expression languages and can interact with objects via getters/methods, depending on configuration and engine.

A simple pattern:

```java
import java.util.Map;
import org.thymeleaf.context.Context;

public Context makeCustomerContext(
        CustomerRecord customer, Principal principal) {

    if (!principal.canReadCustomer(customer.id())) {
        throw new SecurityException("Unauthorized");
    }

    Map<String, Object> customerView = Map.of(
        "displayName", customer.displayName(),
        "statusLabel", customer.status().equals("active")
            ? "Active" : "Suspended"
    );

    Context ctx = new Context();
    ctx.setVariable("customer", customerView);
    return ctx;
}
```

This is an example of constructing a **context**, not a complete Thymeleaf application; template resolvers, dialects, and engines must be configured separately.

Prefer **Maps/DTOs with explicitly typed fields** over supplying `ApplicationContext`, privileged Spring beans, `DataSource`, `EntityManager`, or config objects holding secrets.

**Especially with Spring integration**, expressions/dialects may have mechanisms to access beans and other capabilities **outside variables in `Context`**. Reducing context variables alone is insufficient to sandbox a user-written template. Control **template source, resolvers, expression evaluators, bean access, and enabled extensions**.

Similarly in FreeMarker, Velocity, or other Java template engines, review **object wrappers, exposure levels, and method calls**. Do not assume from an engine's name that all getters are blocked or that all methods are callable: behavior depends on version and configuration.

## 16. Do not let clients arbitrarily choose template names or partials

An endpoint might use a safe template engine yet accept **the template name from the request**:

```python
# DO NOT: let caller pick any template inside the loader.
template = env.get_template(request_json["templateName"])
return template.render(context)
```

In environments where loaders point to multiple directories or internal templates, this can let callers select unpublished templates. Some engines support includes/inheritance that expand access to other templates.

Better:

```python
PAGES = {
    "customer-detail": "customer_detail.html",
    "invoice-summary": "invoice_summary.html",
}

page_key = request_json.get("page")
if not isinstance(page_key, str) or page_key not in PAGES:
    raise ValueError("Unsupported page")

template = env.get_template(PAGES[page_key])
```

**A loader having path traversal protections** does not mean clients are permitted to render every template visible to the loader. Choosing the right **published set of pages/partials** is a separate business policy.

When template inheritance/partials are used, review **the entire include/import graph** of allowed templates. A partial might require broader globals or context, or be editable by actors with different permissions than the main source.

## 17. User-editable templates: require a dedicated design

Many products genuinely need users to customize emails, invoices, or reports. Two very different requirements may exist:

1. **Content customization**: users edit titles, paragraphs, colors, and choose placeholders.
2. **Template program customization**: users write expressions, loops, includes, helper calls, or access arbitrary fields.

If only content customization is needed, **do not use a full-powered template engine** to execute user source. Design options include:

- Rich-content editor with an allowed set of tags/attributes.
- Placeholder enums like `customer_name`, `invoice_total`.
- Fixed block types (text/image/table) validated against a schema.
- A DSL with bounded AST, node types, depth, and operations.
- Component-based document builder disallowing arbitrary function calls.

### Example placeholder contract

```json
{
  "title": "Invoice for {{customer_name}}",
  "body": "Total: {{invoice_total}}",
  "placeholders": ["customer_name", "invoice_total"]
}
```

This is merely **data describing a template**. The backend can substitute verified placeholders with authorized values using a dedicated substitutor, **without passing this raw text into a template engine capable of executing expressions**.

If business needs genuinely require users to write template code, enforce a trust/isolation model appropriate for code execution:

- Authorize template authors/owners.
- Use a capability-restricted engine/DSL, not the main service's full-power engine.
- Data-only context without privileged secrets/helpers.
- Limits on CPU, RAM, loop counts, depth, time, and output.
- Isolation at the process/container/security-domain level where appropriate.
- No file/network/DB access unless explicitly designed.
- Test for bypasses and track library updates.
- Do not claim "completely safe sandbox" merely because a sandbox option was enabled.

## 18. Jinja2 SandboxedEnvironment: useful yet does not replace design

Jinja2 provides `SandboxedEnvironment` to restrict certain forms of attribute access and calls within templates. This can be part of defense-in-depth when advanced template control is needed.

However, avoid three misconceptions:

- **Sandboxes do not replace authorization**: If context holds tenant B's data, the template itself should not decide whether to return that data.
- **Sandboxes do not replace context minimization**: Do not pass DB sessions, admin services, requests, or secrets and rely solely on a blocked-attribute list.
- **Sandboxes do not make arbitrary code completely safe**: Engine updates, testing, resource limits, and execution boundaries suited to the threat model are still required.

Prefer this priority order: **do not accept untrusted template source → use less-privileged engines/templates → expose only DTOs → control globals/filters → sandbox/isolation when user-written templates must be supported**.

## 19. Multi-tenant data: authorize before rendering, do not hide in templates

Suppose a service loads an ORM customer entity belonging to tenant B while the principal belongs to tenant A. Even if the template only displays `customer.display_name`, it is still **a data leak** if read permissions were not checked.

Mistake:

```python
# Insufficient: displaying few fields yet fetching object without authorization.
customer = repository.get_by_id(customer_id_from_request)
context = {"customer": {"display_name": customer.display_name}}
```

Correct in principle:

```python
customer = repository.get_by_id_for_tenant(
    customer_id,
    principal.tenant_id,
)
if customer is None:
    raise LookupError("No authorized resource found")

context = {
    "customer": {
        "display_name": customer.display_name,
    }
}
```

**Why not check permissions inside the template?** Templates may be reused in email jobs, PDF exports, other APIs, or a second renderer. Showing/hiding info in a template is purely a presentation decision, not a trustworthy authorization boundary.

### Field-level authorization

A user may be allowed to see a customer's name yet not `internal_risk_score` or `private_notes`. Context must be projected according to **field permissions**, not only entity-view permissions.

That today's template lacks a statement displaying `private_notes` is no reason to put that field into the context. A new template/partial tomorrow could accidentally use it.

## 20. Nested objects, lists, and lazy loading are wide-context traps

A context can look small because it contains only one key:

```python
context = {"order": order_orm_entity}
```

However, `order` can link to `customer`, `payments`, `owner`, `audit_events`, and many lazy-loaded collections. A template looping over relationships can:

- Trigger N+1 queries or slow queries.
- Read unauthorized data.
- Accidentally expose sensitive fields on related entities.
- Generate oversized output or exceed quotas.
- Execute code via properties/getters with side effects.

### Better: depth- and count-bounded projections

```python
MAX_LINES = 20

def build_invoice_context(invoice, lines):
    if not isinstance(lines, list) or len(lines) > MAX_LINES:
        raise ValueError("Invalid invoice line count")

    line_views = []
    for line in lines:
        if not isinstance(line.description, str):
            raise ValueError("Invalid description type")
        if len(line.description) > 200:
            raise ValueError("Description too long")

        line_views.append({
            "description": line.description,
            "quantity": int(line.quantity),
            "amount_label": format_amount(line.amount),
        })

    return {
        "invoice": {
            "number": invoice.public_number,
            "total_label": format_amount(invoice.total),
        },
        "lines": line_views,
    }
```

`format_amount` in this example is a formatting function whose inputs are validated at the service layer, not necessarily a privileged helper inside the engine.

**Do not use `int(...)` as generic validation** if input is unvalidated; here it is assumed quantity is already an integer from a trusted model and must have been range-checked beforehand. In real systems, check min/max bounds and currency rounding rules as well.

## 21. Autoescaping: necessary for HTML, not an SSTI defense

HTML templates should automatically escape data by default. For example:

```html
<p>{{ customer.display_name }}</p>
```

With user-entered text `<script>alert(1)</script>`, a renderer with HTML autoescape outputs special characters as data:

```html
<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>
```

However, **HTML autoescape must not be mistaken for a mechanism preventing template injection**. If input has already become template source, the engine can evaluate expressions **before** outputting escaped HTML.

### Contexts requiring separate inspection

| Output location | Why separate protection is needed? |
| --- | --- |
| HTML text node | Encode `<`, `>`, `&` for HTML text |
| HTML attribute | Quote and escape properly for attributes; do not interpolate raw attribute names |
| URL attribute | Check scheme/host/destination; HTML escaping does not block `javascript:` |
| Inline JavaScript | Do not put text directly into JS source; use proper JSON serialization |
| CSS/style | Avoid interpolating raw CSS expressions; choose styles from allowlists |
| Raw HTML/Markdown | Sanitization if markup is permitted, under an explicit policy |
| Plain-text email | Does not need HTML escaping yet still requires trusted template source |
| PDF/CSV/XML | Format-specific serializer/escaping; CSV formula injection may be a separate risk |

Do not use `|safe`, `Markup`, Handlebars triple braces, EJS unescaped output, or equivalents on untrusted data merely to "preserve formatting." If rich text is needed, sanitize for **allowed HTML contexts** and manage the lifecycle/provenance of the result.

## 22. URLs, file paths, and resource names in context

A small context can still carry a **dangerous URL** if semantics are unchecked:

```python
context = {
    "link_label": "View invoice",
    "link_url": user_supplied_url,
}
```

Even when the template properly escapes HTML attributes, the URL might point to a spoofed endpoint, an unauthorized host, or a disallowed scheme.

Prefer:

- Generating URLs via the application's **route/reverse URL builder**.
- Letting users choose a **resource ID** instead of an arbitrary URL.
- For permitted external URLs, parsing and enforcing scheme/host/redirect/authorization policies.
- Avoiding turning the context into a file/network capability by passing loader objects, root filesystem paths, or HTTP clients.
- When templates include images/assets, allowing only approved asset keys or verified URLs.

Similarly, a user-entered file path string can become an issue if used by a helper to open files, even if that string is HTML-escaped when displayed.

## 23. Template caching and cross-tenant data leaks

A template engine may cache **compiled templates**, and an application may cache **rendered HTML**. These are two distinct cache types:

1. **Compiled template cache:** usually stores only compiled code/templates; requires managing template provenance, version, and loader.
2. **Rendered-output cache:** holds populated content, which can contain customer/tenant information.

If HTML is cached solely by `template_name` without distinguishing principal, tenant, or resource, user A can receive a page rendered for user B.

Anti-pattern example:

```python
# UNSAFE if HTML varies by customer/tenant.
cached_html = cache.get("customer_detail.html")
if cached_html is not None:
    return cached_html
```

Design cache keys, `Cache-Control` policies, TTLs, and invalidation mechanisms matching **access permissions**. For private data or rapidly changing permissions, it is generally best to avoid caching shared rendered HTML or ensure accurate cache scoping and per-request permission checks.

A minimal context reduces data leaked on cache misconfigurations, yet **does not fix cross-tenant caching bugs**. Likewise, do not share context objects or mutable globals across requests, which could mix data during concurrent rendering.

## 24. Logging, exceptions, and debug context can leak secrets

When template rendering fails, errors may contain variable names, expressions, template paths, portions of input, or stack traces. If debug views/logs record the entire context, secrets will appear even when unused by the template.

Channels to inspect:

- HTTP error responses and debug pages.
- Application logs or exception trackers.
- Trace/APM attributes.
- Preview/test emails sent to admin addresses.
- Job statuses when asynchronously rendering PDFs/emails.
- Temporary export files, snapshots, and support notifications.
- Screenshots from QA tools if real data is used in previews.

### Minimal logging policy

Log the **approved template key**, request/job ID, error code, duration, and output type; avoid logging entire contexts or secrets. When diagnostics are needed, use dummy data, redaction, controlled access, and clear retention policies.

Example public response:

```json
{
  "error": {
    "code": "RENDER_FAILED",
    "message": "Unable to generate display content.",
    "requestId": "req-6d27"
  }
}
```

Do not return raw expressions or template engine traces to clients. Hiding errors is a separate layer; **template injection can still occur without displaying stack traces**.

## 25. Layered testing for minimal render context

### 25.1. Unit tests for projection

Verify:

- Context contains strictly **approved keys**.
- Nested objects contain only allowed fields.
- No ORM instances, requests, sessions, DB handles, services, callables, or secrets.
- When a domain model gains a sensitive field, context **shape does not change**.
- Strings, numbers, booleans, and lists match expected types/ranges; no `**record.__dict__`.
- Lists have bounded element counts, depth, and string lengths.
- Permissions are checked **before accessing sensitive data and before rendering**.

### 25.2. Unit tests for template source/data separation

Verify:

- Input containing `{{ 7 * 7 }}` appears as **text**, not re-interpreted.
- HTML data such as `<script>` is encoded in text-node positions.
- Users cannot choose raw template sources or template paths.
- Template keys outside the allowlist are rejected.
- Undefined variables cause explicit test failures instead of silently producing incomplete output.
- Engine globals/helpers are audited against policy.

### 25.3. Integration tests

Run with actual engine/framework configurations to check:

- Context processors, globals, filters, partials, layouts, includes, and extensions.
- Hidden queries/side effects via getters, properties, or ORM lazy-loading.
- Cross-tenant data and field-level authorization.
- Render errors, logs, APM, and debug pages do not leak context/secrets.
- Output encoding for HTML attributes, URLs, JS, and emails/PDFs if applicable.
- Compiled-template and rendered-output caches do not mix permissions/data.
- Timeouts, output sizes, loops, and list item counts.

**Do not treat tests on another engine as sufficient evidence**: Jinja2, DjangoTemplates, Handlebars, EJS, Thymeleaf, and different versions have different privileges/semantics.

## 26. Pytest: proving projection holds no privileged objects

The following example can be placed in tests for the Jinja2 component in Section 8.

```python
from dataclasses import dataclass

@dataclass
class FakeCustomer:
    id: str
    display_name: str
    status: str
    password_hash: str
    payment_token: str
    internal_notes: str

def test_context_contains_only_approved_fields():
    record = FakeCustomer(
        id="customer-1",
        display_name="Lan",
        status="active",
        password_hash="hash-secret",
        payment_token="payment-secret",
        internal_notes="internal only",
    )

    ctx = build_customer_context(record, "Hello")

    assert set(ctx) == {"customer", "note"}
    assert set(ctx["customer"]) == {"display_name", "status_label"}
    assert ctx["customer"]["display_name"] == "Lan"

    serialized = repr(ctx)
    assert "hash-secret" not in serialized
    assert "payment-secret" not in serialized
    assert "internal only" not in serialized
```

This test deliberately adds sensitive fields to the domain object to verify they are **not automatically copied** into the projection. It does not prove the database and API verified viewer permissions; integration tests are needed for that.

### Testing that template-expression-like data is not evaluated

```python
def test_user_text_remains_literal_not_template_source():
    record = FakeCustomer(
        id="customer-1",
        display_name="Lan",
        status="active",
        password_hash="secret",
        payment_token="secret",
        internal_notes="secret",
    )

    html = env.get_template("customer_detail.html").render(
        build_customer_context(record, "{{ 7 * 7 }}")
    )

    assert "{{ 7 * 7 }}" in html
    # No step compiles/re-renders note content.
```

### Testing HTML encoding for data

```python
def test_html_text_is_escaped():
    record = FakeCustomer(
        id="customer-1",
        display_name="<script>alert(1)</script>",
        status="active",
        password_hash="secret",
        payment_token="secret",
        internal_notes="secret",
    )

    html = env.get_template("customer_detail.html").render(
        build_customer_context(record, "Normal note")
    )

    assert "&lt;script&gt;" in html
    assert "<script>alert(1)</script>" not in html
```

The tests above use **harmless test data**. Command-execution or file-reading payloads are not required to verify the principle "data does not become template source."

## 27. Risk testing matrix

| Scenario | Expected result |
| --- | --- |
| Valid template key | Selects the right trusted template |
| Template key outside allowlist | Rejected before loader |
| Raw template text from client | Not compiled in privileged engine |
| Context only needs display name | Contains no entity, request, DB, config |
| Entity gains `payment_token` | Projection does not auto-expose field |
| Template references undeclared variable | Error handled safely |
| Input contains `{{ 7 * 7 }}` | Output as data, not evaluated as expression |
| Text contains HTML markup | Encoded per output position |
| URL has out-of-policy scheme | Does not become an accepted link |
| Raw HTML via `safe` or triple braces | Stripped or sanitized per policy |
| Helper requires file/HTTP privileges | Not registered in standard environment |
| Framework auto-injects `request` | Audited and restricted per requirements |
| Partial/include from user name | Selected only from approved template set |
| Context holds ORM lazy relationship | Not exposed; data pre-fetched with authorization |
| Tenant A requests tenant B entity | Tenant B data not fetched/rendered |
| Role can only view public fields | Context contains no private fields |
| Invoice has 100,000 lines | Rejected/bounded and paginated |
| Rendered HTML cache shared across tenants | Prevents cross-tenant cache hits |
| Template error in email job | Does not log raw context and secrets |
| Stored template or saved notification | Source and permissions validated at render time |
| Template engine version upgrade | Run regression for globals, helpers, and output |
| AI tool requests rendering arbitrary template | Accepts only approved template keys and data schemas |

The test matrix must align with **actual engines, configurations, and templates**; a result only speaks to the tested surface, not proving all template systems are safe.

## 28. Saved templates and second-order template injection

A system might save user-entered content and feed it into a renderer hours later:

```text
User edits notification email
    ↓
Database saves text
    ↓
Worker loads saved template
    ↓
Template engine compiles text as template source
    ↓
User-chosen expressions are interpreted
```

This is a form of **second-order template injection**: the danger lies at **the point of later use**, not necessarily when data is written to the database.

Defenses:

1. Classify stored content as **text data**, **sanitized rich text**, or **privileged template source**.
2. For regular users, prefer allowing only placeholders/blocks in a **closed DSL**, rather than letting a full-privilege template engine compile arbitrarily.
3. If business requires advanced templates, enforce author authorization, source control, isolated rendering, and data-only contexts.
4. Workers must validate **schema, permissions, template version, resource limits, and tenant** at runtime.
5. Do not let saved contexts hold overprivileged objects or client-specified template/plugin paths.
6. Audit and regression-test the entire create → save → render → export/send → cleanup flow.

The same applies to templates retrieved from CMS, webhooks, uploaded files, articles, OCR results, or AI-generated content. **Storage does not automatically make template syntax trustworthy**.

## 29. AI tools and prompt injection at the rendering boundary

An AI assistant may draft email content or propose a preview. If a tool permits:

```json
{
  "templateSource": "arbitrary template source",
  "context": "full application objects"
}
```

then the model or low-trust documents can indirectly dictate content interpreted by the template engine while accessing a broad context.

A better contract:

```json
{
  "templateKey": "invoice-summary",
  "invoiceId": "invoice-481",
  "language": "vi"
}
```

The server is responsible for:

- Mapping `templateKey` to an approved template.
- Checking view permission for `invoiceId` by principal and tenant.
- Building only the display DTO.
- Preventing AI from choosing helpers, engine globals, template expressions, or template paths.
- For outbound emails, confirming action/destination under dedicated policy rather than relying on prompts.
- Setting limits on output size and content, with appropriate logging/auditing.

**SSTI and prompt injection are two distinct boundaries.** Safe rendering config does not replace AI tool authorization, and a safe tool schema does not justify compiling template source supplied by unauthorized users.

## 30. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "A context with only one key is definitely safe." | That one key could be an admin service, request, or DB connection. |
| "HTML autoescape is enabled so SSTI is impossible." | Autoescape handles output; SSTI happens when the engine evaluates source. |
| "Using `StrictUndefined` is a sandbox." | It helps detect missing variables, not an authorization boundary. |
| "Removing a few fields in the template hides secrets." | If secrets stay in context, they can be accessed by other templates or leaked in debug output. |
| "Every DTO is data-only." | DTOs can have methods, lazy getters, or nested objects carrying capabilities. |
| "Jinja sandbox guarantees any template is safe." | Requires threat model, updates, isolation, quotas, and context minimization. |
| "Django render uses only the passed dict." | Context processors can inject additional data. |
| "Handlebars cannot cause issues with arbitrary helpers." | Helpers/partials and runtime options have their own capabilities and must be audited. |
| "Template source and template value are both just strings." | Their role at the interpreter determines whether they execute as expressions. |
| "No template injection if only accepting template name." | Client-supplied template names can still pick sources/templates outside policy. |
| "Field-level hiding in UI is enough." | Authorization and projection must happen in the service/backend. |
| "If an ORM model field isn't rendered, it can't leak." | Getters/debug/cache/partials/later template edits can use it. |
| "HTML-escaped URLs are definitely safe." | Scheme, host, and target policy still matter. |
| "Compiled template cache and rendered HTML cache are the same." | Rendered HTML holds user data and needs its own permission scoping. |
| "Templates from the database are trusted." | They may have been saved earlier by users, creating second-order injection. |
| "Every template may use all helpers." | Helpers can carry unneeded file/network/DB capabilities. |
| "Restricting context is enough to run attacker template source." | Engines still have built-ins/filters/loaders; do not treat a small context as a sandbox. |

## 31. Comprehensive scenario: rendering invoices for multiple tenants

A service can generate invoice detail pages, send emails, and export PDFs.

### Defensive design

1. **API:** Client sends `invoiceId` and an enum `templateKey`; never sends raw template source.
2. **Authorization:** Service checks whether principal has permission to view the invoice, data fields, and tenant.
3. **Data fetch:** Repository fetches only required data or projects the entity before rendering.
4. **View model:** Passes only `invoice_number`, `customer_display_name`, `total_label`, and at most N validated line items.
5. **Template source:** Backend picks template files from a trusted registry/loader; does not accept arbitrary paths or include sources.
6. **Execution capabilities:** Do not supply databases, requests, configs, command runners, or HTTP clients to templates; helpers only format data.
7. **Output:** Autoescape appropriate for HTML/email; URLs built from permitted routes; no raw HTML outside policy.
8. **Jobs:** Saved notifications use template keys and validated data; workers verify permissions/resources at runtime.
9. **Caching:** Compiled template caches are versioned; rendered output caches are properly tenant/resource-scoped or private data is uncached.
10. **Observability:** Log event codes, request/job IDs, duration; never log full contexts, secrets, or raw stack traces.
11. **Tests:** Data-only context, harmless SSTI probes, XSS encoding, field/tenant authorization, line-item limits, errors, and engine versions.

```mermaid
flowchart LR
    A[API invoiceId + templateKey] --> B[Schema + AuthZ]
    B --> C[Tenant-scoped repository]
    C --> D[Minimal DTO]
    D --> E[Trusted template + audited helpers]
    E --> F[Render / output encoding]
    F --> G[Authorized Email / HTML / PDF]
    H[Raw template source from client] --> I[Reject]
```

A user authorized to view **invoice A** is not automatically authorized to view **invoice B** merely because both use the same template. The same template can serve multiple tenants, yet **context must be freshly built with proper authorization for each render**.

### Useful control metrics

- Number of fields in DTO outside the allowlist: must equal 0.
- Number of file/network/DB-privileged helpers in standard environments: aim for 0.
- Rate of renders from unauthorized raw template sources: must equal 0.
- Secret leak events in responses/logs/outputs: must equal 0.
- Renders exceeding page size/quota/time budgets: must be blocked or clearly categorized.

These numbers are meaningful only when measured within the exact scope of the system and access privileges; do not use them in place of testing template content and authorization.

## 32. Render context review checklist

- [ ] Is template source a reviewed file/code artifact, not text taken directly from the client?
- [ ] Are template/partial/include names selected through a server-side allowlist?
- [ ] Is context an explicit DTO projection containing only fields required for display?
- [ ] Are raw ORM entities, requests, sessions, application settings, DB/service/HTTP clients, or modules passed into context?
- [ ] Are there nested objects, getters, methods, lazy relationships, or callables capable of side effects?
- [ ] Are tenant, owner, role, and field permissions checked **before fetching data and rendering**?
- [ ] Does the view model enforce type, depth, element count, and string length limits?
- [ ] Have engine globals, filters, tests, extensions, context processors, and loaders been audited?
- [ ] Are there helpers accessing the filesystem/network/database or calling arbitrary methods?
- [ ] Is user-stored template source compiled by a full-privilege engine?
- [ ] For custom templates, are restricted DSLs, isolation, quotas, and permission reviews in place?
- [ ] Are values like `{{ 7 * 7 }}` kept as data rather than recompiled?
- [ ] Do HTML text/attributes/URLs/JS/CSS have contextual encoding and validation?
- [ ] Are `|safe`, triple braces, and raw HTML output avoided for untrusted external data?
- [ ] Is context in background jobs or caches ever reused across users/tenants?
- [ ] Does rendered HTML caching enforce permission scoping and invalidation?
- [ ] Are template errors, debug pages, logs, APM, email previews, and temp files scrubbed of sensitive data?
- [ ] Are there projection unit tests, real-engine tests, tenant/role tests, and regressions after adding fields/helpers?
- [ ] If the template feeds into SQL/LDAP/shell/XPath or AI tools, do those sinks have separate protections?

## 33. Key takeaways

**Minimal render context** means supplying strictly the **data and execution capabilities genuinely needed** by an approved template. Do not pass whole ORM entities, requests, sessions, settings, services, or databases into templates merely because they are handy. Build **allowlisted, data-only DTOs/view models** after verifying tenant/object/field permissions.

The most important protection against **server-side template injection** remains **never letting untrusted content become template source for an executable engine**. Small contexts, audited globals/helpers, sandboxes, and resource limits are supporting layers, **not a guarantee** that an attacker-controlled template can run safely inside a privileged process.

Ultimately, **contextual output encoding, authorization, template loader management, caching, and multi-layered testing** must work together. The invariant to uphold: **Users provide content and permitted business selections; the application controls template syntax, access permissions, and rendering system capabilities**.
