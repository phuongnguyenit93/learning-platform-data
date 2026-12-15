# Do not pass secrets into context: Limiting template engine data and privileges

## 1. Why can template context become a place where secrets leak?

A **template engine** combines a **template** (a pattern with syntax like variables, loops, or conditionals) with a **render context** (a set of data and objects supplied to the rendering process) to produce HTML, emails, documents, or other text.

Example email template:

```jinja2
<p>Hello {{ customer_name }}!</p>
<p>Order {{ order_number }} has been confirmed.</p>
```

When the server supplies `customer_name="Lan"` and `order_number="D-1042"`, the template uses those values to generate content. However, if the server accidentally passes `database_password`, `api_key`, `session_secret`, or the entire application config object into the context, the template gains an **access path to secrets** unnecessary for display.

Risky design example:

```python
# UNSAFE if template source can be modified externally.
template_source = user_supplied_template

html = env.from_string(template_source).render(
    customer_name=customer.name,
    order_number=order.number,
    api_key=service_api_key,
    app_config=application_config,
)
```

In an engine supporting variable lookup via `{{ ... }}` syntax, a user-controlled template can simply reference **a passed variable name** to include that value in the rendered output. Neither a sandbox escape nor OS command execution is needed to cause a leak.

**Central principle: do not put secrets into template context if the rendering feature does not need and is not permitted to output those secrets.** Perform **data minimization before rendering**, rather than relying on post-render string masking or assuming the template will never mention the secret variable.

This lesson belongs to the **Template injection** chapter in the `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` module. The module studies injection vulnerabilities when untrusted data is interpreted as commands, queries, or executable syntax in SQL/NoSQL, OS commands, LDAP, XPath, templates, XSS, and prompt injection, along with parameterization, output encoding, testing, and contextual defenses. This lesson focuses on **secrets and privileges supplied via render context**, an important impact-reduction layer that **does not replace preventing template injection at the source**.

### Learning objectives

After this lesson, the learner can:

1. Distinguish **template source**, **render context**, **global variables**, **helpers/filters**, and **rendered output**.
2. Explain why an untrusted template can leak secrets without a sandbox escape.
3. Classify which data is **permitted to be displayed** and which data/objects **must never enter context**.
4. Build **allowlisted DTOs/view models** with only needed fields instead of passing entire domain objects, requests, or configs.
5. Handle secrets at the **trusted service layer outside the template**, controlling helper and runtime capabilities.
6. Test for leaks through output, errors, logs, cache, email, client hydration, includes/partials, and template globals.
7. Distinguish secret protection from SSTI prevention, authorization, HTML escaping, sandboxing, and resource management.

## 2. Render context is part of the trust boundary

A template engine can receive several types of input:

- **Template source:** developer-written HTML/email files, CMS files, customer-customized templates, or dynamically generated snippets.
- **Variables in context:** `name`, `order`, `invoice`, `recipient`, `settings`.
- **Globals:** objects/variables automatically present in the render environment without being passed each time.
- **Filters/helpers/functions:** functions that format values, look up resources, query DBs, or perform actions.
- **Loader/includes:** ability to load other templates, sometimes by dynamically computed paths or names.
- **Runtime:** privileges of the process, files, environment, network, secret manager, and services reachable by the engine.
- **Output sink:** HTML, email, PDF, log, JSON, HTML attribute, JavaScript, or another template.

When using externally controlled templates, you must answer: **which values is the template authorized to see and which operations can it invoke?**

```mermaid
flowchart TD
    A["User / partner / CMS content"] --> B["Untrusted template or data"]
    C["Application service"] --> D["Domain object, request, config, secret"]
    D --> E{"Select data for view"}
    E -->|"Pass raw object/config"| F["Overly broad render context"]
    E -->|"Allowlist public fields"| G["Minimal view DTO"]
    B --> H["Template engine"]
    F --> H
    G --> H
    I["Globals, helpers, loader, runtime"] --> H
    H --> J["HTML / email / artifact / log"]
    J --> K{"Who can read the output?"}
    K --> L["Recipient, external system, cache, client"]
```

**Do not treat context as "harmless local variables."** In many engines, templates can access object properties, certain methods, helpers, or nested structures. If context holds an overprivileged object, the surface of data the template can observe or affect can be far broader than the variables visible in the current template.

## 3. Two distinct threat scenarios

### 3.1. Trusted template source, untrusted data

For instance, developers control `receipt.html`, while customers only enter `displayName`. The normal design is:

```python
template = env.get_template("receipt.html")  # fixed filename
html = template.render(display_name=customer_input)
```

If `display_name` is plain data and the engine renders it **as a value**, a string containing syntax like `{{ something }}` does not inherently become a new template source. However, output still needs **contextual escaping** to prevent XSS if it is HTML.

Key point: **do not compile data as a template a second time**. If a `from_string` or equivalent step follows rendering on user content, the boundary shifts.

### 3.2. Externally controlled template source

For example, a system lets customers create custom email templates, or a CMS stores template fragments editable by users. Variables in context then become **data that the template author can attempt to access** using engine features.

```python
# Dangerous: template_source comes from a partner-editable source.
html = env.from_string(template_source).render(
    public_name=customer.public_name,
    internal_account=customer,
    mail_api_key=mail_api_key,
)
```

If the engine lets the template access `mail_api_key`, an untrusted template needs no "RCE exploit" to include the secret in email content. If the template can access additional methods/helpers or application objects, impact can be even greater.

| Scenario | Primary risk | Core control |
| --- | --- | --- |
| Developer-controlled template, user data | XSS/output injection if escaping is wrong | Fixed template, variable binding, contextual output encoding |
| User/partner-editable template source | SSTI or unintended context reads | Avoid free-form template compilation if possible; narrow schema, minimal context |
| Template loaded from database | Second-order template injection | Review template edit permissions and storage origin; do not treat DB records as trusted code |
| Template has privileged globals/helpers | Data leakage or unauthorized actions | Restrict/inspect helpers and globals |
| Render environment holds secrets | SSTI can pivot to runtime | Isolate renderer, remove unneeded secrets and privileges |
| Rendered output sent to browser/email | Direct exposure or XSS | Recipient authorization, output safety, and cache scoping |

**Two complementary layers:** excluding secrets from context reduces exposure if a template is controlled; **preventing untrusted data from becoming template source** is the core defense against SSTI at template creation.

## 4. Types of secrets and sensitive data that must not enter templates

### 4.1. Infrastructure secrets and machine accounts

Obvious examples:

- Database passwords and connection strings containing passwords.
- API keys, bearer tokens, OAuth refresh tokens, private keys, and signing keys.
- SMTP passwords, cloud access keys, service-account credentials.
- Session signing/encryption secrets, JWT signing keys, webhook secrets.
- Secret manager clients authorized to read multiple secrets.
- Runtime environments holding credentials and privileged configuration.
- Service-to-service tokens granting internal API access.
- Administrative accounts or keys for publishing, deleting, or billing.

**An invoice display template normally needs to know none of the secrets above.** If a feature must send an email, the mail-service call uses credentials in the **service layer** rather than passing SMTP/API keys into the template.

### 4.2. Sensitive user data

It is not only password-like "secrets" that need protection. Context can also hold:

- Identity or financial info outside the recipient's scope.
- Phone numbers, addresses, internal profiles, private notes.
- Info belonging to other tenants or customers.
- Risk check results/credit scores, moderation statuses.
- Session state, CSRF tokens, audit metadata, internal policies.

A value may **not be an infrastructure secret** yet still **must not be disclosed to the current recipient**. Therefore both **data minimization** and **viewer- and field-level authorization** are required.

### 4.3. High-privilege objects are riskier than strings

Even without directly containing passwords, the following objects can provide access paths to data or privileges:

```text
request / session / application / app_config
database_session / repository / orm_entity
secret_manager / http_client / cloud_sdk
service_container / dependency_injector
file_storage / admin_client / logger
```

Depending on the engine, objects can expose properties, nested relationships, or methods. **Avoid passing whole objects** when the template only needs 2–3 display fields.

Unsuitable example:

```python
html = env.get_template("profile.html").render(
    user=full_user_record,       # may include internal fields
    request=request,             # may contain headers/cookies
    app=application,             # may access config/services
    config=application_config,   # may contain secrets
)
```

A safer choice is passing a **data-only view model**, such as authorized `display_name` and `public_bio`.

## 5. Golden rule: allowlist fields, do not blacklist secret names

A flawed pattern:

```python
# Do not take the whole record and merely remove a few keys.
context = dict(user_record)
context.pop("password", None)
context.pop("api_key", None)
html = template.render(context)
```

Why is this insufficient?

1. The record may have `password_hash`, `refresh_token`, `secret_note`, or a newly introduced unknown field.
2. Nested attributes may hold secrets missed by a flat filter.
3. Fields added in the future can automatically pass into templates without security review.
4. A user may lack permission to view **a field that is not a system secret**.
5. Object references or helpers in context can provide access to data elsewhere.

**Allowlisting** works in reverse: include only the exact values predefined for the business task and recipient.

```python
view = {
    "display_name": user.public_display_name,
    "public_bio": user.public_bio,
}
html = template.render(view=view)
```

Two fields are easy to inspect during review, and adding sensitive fields to the database **does not automatically expand the context**.

### "Using a DTO" is not enough if the DTO holds live objects

A typed DTO should not retain references to entities/database sessions or arbitrary objects with dynamic properties/methods. For untrusted templates, prefer **pure and minimal** data structures: strings, numbers, booleans, lists, and field-bounded mappings. Avoid callables, service objects, lazy-loaded ORM relationships, requests/sessions, and objects with side effects on attribute reads.

If a DTO is nested, apply allowlisting **at every level**; do not simply do `dict(entity.__dict__)` or `vars(entity)` and pass it to render.

## 6. Python/Jinja2 example: context before and after fixing

### 6.1. Leak-prone design

```python
import os
from jinja2 import Environment

env = Environment()

def render_custom_receipt(untrusted_template: str, user, order) -> str:
    return env.from_string(untrusted_template).render(
        user=user,
        order=order,
        db_url=os.environ.get("DATABASE_URL"),
        mail_key=os.environ.get("MAIL_API_KEY"),
    )
```

In this design:

- `untrusted_template` becomes **template source**.
- `db_url` and `mail_key` are **secrets with no business reason to appear on a receipt**.
- The `user` and `order` objects may hold private fields or data relationships the template should not read.
- `Environment()` does not create a security boundary between template authors and passed variables.
- If the template output is sent to recipients or saved to cache/logs, secrets can leave the system.

Do not attempt to fix this by enabling HTML autoescaping while keeping the same context. **Escaping protects HTML syntax**; it neither masks secret values nor prevents templates from referencing secrets.

### 6.2. Design using a fixed template and view DTO

Suppose an invoice management app uses a developer-controlled template. The following example uses standalone Jinja2 and server-selected display fields.

```python
from dataclasses import dataclass
from decimal import Decimal
from jinja2 import (
    Environment,
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)

@dataclass(frozen=True)
class Invoice:
    id: str
    tenant_id: str
    owner_id: str
    customer_display_name: str
    total_amount: Decimal
    currency: str
    internal_note: str

@dataclass(frozen=True)
class Actor:
    user_id: str
    tenant_id: str

def build_public_invoice_view(invoice: Invoice, actor: Actor) -> dict:
    # Illustrative policy: only owner within the same tenant can view.
    if (
        invoice.tenant_id != actor.tenant_id
        or invoice.owner_id != actor.user_id
    ):
        raise PermissionError("Invoice not accessible")

    # Exposed fields all serve display purposes.
    return {
        "invoice_id": invoice.id,
        "customer_name": invoice.customer_display_name,
        "amount": format(invoice.total_amount, "f"),
        "currency": invoice.currency,
    }

env = Environment(
    loader=FileSystemLoader(
        "/srv/app/trusted-templates",
        followlinks=False,
    ),
    autoescape=select_autoescape(["html", "xml"]),
    undefined=StrictUndefined,
)

def render_invoice(invoice: Invoice, actor: Actor) -> str:
    view = build_public_invoice_view(invoice, actor)
    template = env.get_template("invoice.html")
    return template.render(invoice=view)
```

Assume `invoice.html` sits in a directory **editable solely by developers/trusted deploy pipelines**:

```jinja2
<h1>Invoice {{ invoice.invoice_id }}</h1>
<p>Customer: {{ invoice.customer_name }}</p>
<p>Amount: {{ invoice.amount }} {{ invoice.currency }}</p>
```

Notable points:

1. **Fixed template source:** the client cannot decide a Jinja2 snippet to be compiled.
2. **Minimal context:** only one `invoice` mapping holding four display-purpose values.
3. **Authorization before rendering:** checks tenant and owner before building the view. This is an illustrative policy; applications with invoice sharing or accounting roles require an appropriate ACL.
4. **No secrets in context:** `internal_note` and service credentials are absent from the mapping.
5. **HTML autoescape:** reduces risk of display data being treated as HTML in positions supported by autoescaping.
6. **StrictUndefined:** missing template variables raise errors, catching hidden template dependencies; **it is not an SSTI prevention or secret-protection mechanism**.
7. **No callables/service objects provided:** template receives display values, lacking rights to call repositories or secret managers via passed variables.

**Example limitations:** this is a standalone Jinja2 `Environment`. Frameworks may **inject global variables or context processors** by default, so one cannot conclude every Jinja2 application has only the variables in `render(...)`. The entire environment, globals, extensions, loaders, filters, and process privileges must be checked. Fixed template names must also be protected from external modification on the filesystem.

### 6.3. Do not build views by spreading or copying entire records

```python
# DO NOT: adding a new field automatically exposes it to the template.
view = invoice.__dict__
html = template.render(invoice=view)

# DO: explicitly specify the exact list of public fields.
view = {
    "invoice_id": invoice.id,
    "customer_name": invoice.customer_display_name,
}
html = template.render(invoice=view)
```

Even a domain entity type-checked by an ORM and safely stored can hold fields or methods unauthorized for template output. **Data having passed through a database does not automatically become public.**

## 7. Secrets do not come solely from `render(...)` arguments

A subtle mistake is inspecting only the code:

```python
template.render(name=display_name)
```

and concluding the template sees only `name`. In many ecosystems, templates have **implicit environments and variables**.

### 7.1. Globals and context processors

A framework may automatically provide `request`, `session`, `user` objects, `config`, localization helpers, or values via context processors.

For example, in Flask/Jinja2, depending on setup and version, globals like `config`, `request`, `session`, or `g` may exist inside the template environment. `config` can hold sensitive configuration keys if an organization stores secrets there. Thus, **merely omitting `config` from `render_template(...)` does not guarantee the template cannot see it**.

Required steps:

- Inventory all registered global variables/context processors/extensions.
- Do not register `secret_manager`, `app`, `db_session`, or privileged configs as globals for untrusted templates.
- Evaluate framework default variables for the actual version in use.
- If letting users author templates, prefer a **separate render environment** that does not inherit the web framework's privileged global context.
- Run realistic tests in a production-like environment, not just unit tests on a single `render` call.

### 7.2. Filters and helpers

Example helper capable of reading data:

```python
# PSEUDOCODE TO AVOID if templates are partner-authored.
env.globals["load_any_report"] = service.load_report
env.globals["get_setting"] = application_config.get
```

Functions may **not directly contain passwords** in context, yet still grant **the capability to retrieve data or secrets** to templates. Even if a user cannot read a secret via a `mail_key` variable, a `get_setting("MAIL_KEY")` helper can leak the same secret.

Safer design:
- Provide only **pure formatting** helpers like number/date formatting on authorized data.
- If a helper must read data, verify **principal, action, resource, and context** on every call.
- Do not provide generic APIs like `read_file(path)`, `query(sql)`, `fetch(url)`, or `get_secret(name)` to user-controlled templates.
- Bound call counts, latency, and returned data volume; prevent DoS through helpers.
- For reports, consider **preprocessing data at the service layer**, then rendering purely instead of letting templates query directly.

### 7.3. Includes, layouts, and partials

A trusted template may include layouts or partials. However, if the template filename or partial content is client-selectable without an allowlist, the trust boundary shifts again.

```jinja2
{# Example template source should use only fixed or allowlisted names. #}
{% include "partials/receipt-footer.html" %}
```

If a product allows theme selection, the server can map codes like `compact`/`detailed` to **pre-existing templates**. Do not let raw paths or template code from requests enter the loader. Also check whether templates can be loaded from DB/CMS, caches, or engine extensions.

## 8. How should secrets be used outside templates?

**Excluding secrets from render context** does not mean applications cannot use secrets for legitimate tasks. The right practice is keeping secrets in the **trusted service layer** for authorized operations, while templates receive only content needed for display.

### 8.1. Confirmation email sending example

Poor design:

```python
# Do not give templates mail credentials.
html = template.render(
    customer_name=customer.display_name,
    smtp_password=smtp_password,
    send_mail=mail_client.send,
)
```

More appropriate design:

```python
def send_order_confirmation(order, customer, mail_service, renderer):
    # Actor/action and transaction validity were verified beforehand.
    view = {
        "display_name": customer.public_display_name,
        "order_number": order.public_order_number,
        "total_text": order.formatted_total,
    }

    # Renderer receives only display data.
    html = renderer.render_trusted(
        template_name="order-confirmation.html",
        context={"order": view},
    )

    # Credentials are managed by mail_service, absent from context.
    mail_service.send_html(
        recipient=customer.verified_email,
        subject="Order confirmation",
        html=html,
    )
```

In this example, `renderer.render_trusted` and `mail_service.send_html` are illustrative application interfaces. Recipient email addresses, sending permissions, frequency, and content must be verified at the service layer. **Do not give templates a `send_mail(...)` helper capable of sending arbitrarily to any address**.

### 8.2. Signing data and generating signed URLs

If an application needs to sign a transaction, **private keys/HMAC signing keys do not enter the template**. An authorized service layer uses the key to produce an appropriate result, such as a signature or policy-compliant URL, and then decides whether to disclose that result to the recipient.

Note: **signatures, signed URLs, or short-lived tokens can themselves be bearer capabilities**. They must not be treated as "public" merely because they differ from private keys. If displaying them is unavoidable:
- Scope resources and privileges narrowly.
- Set reasonably short expirations, with replay protection when required by business rules.
- Control intended recipients, distribution, caching, and logging.
- Do not place high-privilege tokens into content/URLs collectible by third parties.
- Do not turn signing mechanisms into arbitrary helpers for user-controlled templates.

**Scoping privileges to the task** matters more than placing a token under a benign-sounding variable name.

## 9. Distinguishing "secrets that do not belong in context" from tokens designed for the browser

Not every token-like value must be banned from HTML output in all circumstances. For example, a **CSRF token** in some architectures is designed to be placed into forms of **that same browser session**. It remains contextually sensitive data, must be issued properly, and must not be disclosed to other sessions/users.

Comparison:

| Value | Can be output to recipient? | Conditions |
| --- | --- | --- |
| Database password | **No** | Internal use only via secret management |
| JWT/private signing key | **No** | Trusted signing/verification service only |
| Long-lived cloud access key | **No** | Never put in templates/emails/clients |
| Mailer SMTP/API secret | **No** | Send emails at service layer |
| Public display name | Possibly | Per permissions and output encoding |
| Buyer's order price | Conditionally | Correct subject, order, and field authorization |
| CSRF token for current form | Possibly per design | Bound to session and purpose; not leaked to other origins/users |
| Short-lived signed download URL | Possibly per policy | Right scope, expiry, recipient, and channel |
| Access token for another system | Usually no | If client strictly needs it, requires dedicated scope/capability design and review |
| Session cookie/refresh token | Do not output into arbitrary content | Control cookies, sessions, and auth mechanisms |

This table helps avoid overly simplistic rules: **"do not pass secrets" must be grounded in purpose, recipient, and permissions**, while the existence of a client-facing token never justifies putting **server master secrets** into context.

## 10. Template sandboxes do not make secrets in context safe

Some template engines offer a **sandbox mode** restricting how templates access properties, call functions, or use certain expressions. This is a useful layer when running externally authored templates is unavoidable, yet must not be seen as an **absolute boundary**.

Even when a sandbox works as designed, if an application passes `api_key` directly as a readable variable, the template can still display its value **without escaping the sandbox**.

```python
# Example to explain limitations, NOT a recommendation
# to allow running arbitrary templates.
from jinja2.sandbox import SandboxedEnvironment

sandbox = SandboxedEnvironment(autoescape=True)
html = sandbox.from_string(untrusted_template).render(
    public_name="Lan",
    internal_secret=secret_value,
)
```

In this example, the developer personally handed `internal_secret` to the template. `autoescape=True` will escape certain special characters in HTML, **without erasing the secret's content**.

Other dangers include:
- Risks from **sandbox version/configuration**, extensions, or custom helpers.
- Host objects having allowed properties/methods that carry excessive privileges.
- Side effects or data access via exposed callables.
- Heavy computations exhausting CPU/RAM or creating unbounded output.
- Templates using loaders or capabilities not yet restricted by policy.
- Secrets residing in the process environment even when absent from context, if SSTI escalates to code execution.

**Do not use "sandbox enabled" as an excuse to pass secrets into context.** Data unauthorized to be viewed must never enter the processing scope of untrusted code/templates.

## 11. Preventing SSTI at the source differs from reducing leak impact

Three defensive layers must be distinguished:

1. **Prevent injection:** do not compile untrusted input into template source; use fixed templates and data binding.
2. **Limit exposure scope:** allow only authorized fields in context; do not pass secrets or privileged objects/host APIs.
3. **Limit runtime scope:** isolated renderer with restricted OS identity, filesystem, network, secrets, and resources.

If only layer 2 is implemented, a severe SSTI flaw can still access the **runtime environment** depending on engine and host capabilities. For instance, if the rendering process holds environment variables containing credentials, removing credentials from `render(...)` lowers direct context reads, yet **does not prove code executed in the runtime cannot fetch credentials by another route**.

When untrusted templates genuinely must be processed, consider this architecture:

```mermaid
flowchart LR
    A["API authenticates, checks permissions"] --> B["Build allowlisted view DTO"]
    B --> C["Secret-free renderer"]
    D["Trusted template or narrow DSL"] --> C
    C --> E["Bounded HTML/email body"]
    E --> F["Output review / ACL-protected store"]
    F --> G["Mailer/trusted publisher"]
    H["Secret manager"] --> G
    I["Secrets + DB privileged service"] --> A
```

Here the mailer holds its own secrets and acts **after rendering**, without granting credentials or arbitrary email-sending capabilities to the renderer. Real architectures must clarify inter-service authentication, quotas, and output authorization; the diagram illustrates **separation of responsibilities**, not an automatic guarantee against every flaw.

## 12. Isolating the renderer into a low-privilege environment

When external templates must be supported, the **render process** should not by default run with the same privileges as the web backend holding credentials and full domain data.

An appropriate execution policy may include:

- **No secrets passed via environment variables or context** of the renderer.
- Supplying only **filtered view input** for the specific task/user.
- Low-privilege OS account, without mounting configuration directories or private keys.
- Separate/read-only filesystem as needed; disallow reading secrets or other jobs' data.
- Default-deny network if the renderer needs no egress.
- No direct database credentials, secret manager clients, or service tokens granted.
- Limits on CPU, RAM, process count, duration, output size, and concurrency.
- Sandbox/VM/container/namespaces suited to the threat model, alongside patching/runtime management.
- Template directories, extensions, and helpers modifiable solely via trusted deployment pipelines.
- Upon completion, clean up or revoke workspaces and granted capabilities.

**Sandboxes are not absolute.** Containers, VMs, engine sandboxes, AST restrictions, and network policies can all be misconfigured or contain bugs. The goal is to minimize incident impact via **multiple independent boundaries**.

If the renderer serves only developer-written templates, separating into an isolated service may be unnecessary for every app. Yet the policy of **excluding secrets from view contexts** remains helpful because it limits rendering bugs, logs, dumps, and future template edits.

## 13. Node.js: do not pass `process.env`, requests, or service containers into locals

In many Node.js template engines, the **locals/data object** is the set of variables a template can use. A risky call:

```javascript
// Unsuitable for untrusted template source.
const data = {
  customer: customerRecord,
  request: req,
  config: appConfig,
  secrets: process.env,
  services: serviceContainer
};

const html = renderTemplate(templateSource, data);
```

Besides secrets in `process.env`, `req` may hold headers/cookies; `customerRecord` has private fields; `services` may have backend-calling functions.

Example using Nunjucks with a fixed template:

```javascript
import nunjucks from "nunjucks";

const env = new nunjucks.Environment(
  new nunjucks.FileSystemLoader("/srv/app/trusted-templates", {
    noCache: false
  }),
  {
    autoescape: true,
    throwOnUndefined: true
  }
);

function renderReceipt(record, actor) {
  if (
    record.tenantId !== actor.tenantId ||
    record.ownerId !== actor.userId
  ) {
    throw new Error("Not authorized");
  }

  const view = {
    receiptNumber: String(record.publicNumber),
    customerName: String(record.customerDisplayName),
    totalText: String(record.formattedTotal)
  };

  return env.render("receipt.njk", { receipt: view });
}
```

Here it is assumed `record` and `actor` have been properly authenticated/looked up by the server; `receipt.njk` is controlled solely by developers/deployment. **Audit `env.addGlobal`, custom filters, extensions, loaders, and any other locals** in real applications. `autoescape` is an HTML defense, not data access authorization and not a guarantee against SSTI in externally editable template sources.

In Express or similar frameworks, inspect `res.locals` and middleware that inject default objects. Do not pass raw `req`/`res`, `process.env`, or DI containers to templates simply "for convenience."

## 14. Java/Thymeleaf and other template engines: the same principle

Whether using Java, Python, Node.js, Ruby, PHP, or a custom template engine, the security question stays similar: **which variables, objects, and methods are allowed inside rendering scope?**

Service-level Java/Thymeleaf example:

```java
import java.util.Locale;
import org.thymeleaf.context.Context;

Context context = new Context(Locale.forLanguageTag("vi"));
context.setVariable("customerName", customerPublicName);
context.setVariable("orderNumber", publicOrderNumber);
context.setVariable("totalText", formattedTotal);

// templateEngine is preconfigured with a trusted template resolver.
// Do not pass ApplicationContext, DataSource, request, secrets, or raw entities.
String html = templateEngine.process("order-receipt", context);
```

Points to verify outside the snippet:

- Where does the **template resolver** load source from, and who has write permission?
- Which methods/types/objects can the **expression language** access?
- What other variables does the framework or integration inject into context?
- Do any helpers/beans perform privileged operations or read secrets?
- Is there contextual autoescape/output encoding for HTML/attributes/JS/URLs?
- Are there limits on output, time, and loops/resources?
- Are recipients and fields authorized prior to rendering?

A "logic-less" or "sandboxed" engine may have a smaller surface in some cases, yet one cannot assume **none of its features/helpers can leak data**. If a secret value is provided as a valid variable and the template can display variables, the secret can still appear.

## 15. Letting users customize messages: use a narrow placeholder DSL

Many products only need users to customize email wording: inserting names, order codes, and times. That requirement **does not require letting them write Jinja2/XQuery/JavaScript or general-purpose template code**.

A simple solution is a **finite placeholder language**, such as Python's `string.Template`, with a mapping containing strictly allowed fields:

```python
from string import Template

MAX_TEMPLATE_CHARS = 4096

def render_custom_message(
    raw_template: object,
    public_name: str,
    public_order_number: str,
) -> str:
    if type(raw_template) is not str:
        raise ValueError("Template must be text")
    if not (1 <= len(raw_template) <= MAX_TEMPLATE_CHARS):
        raise ValueError("Template length outside policy")

    # Context contains no secrets and no objects/services.
    values = {
        "customer_name": public_name,
        "order_number": public_order_number,
    }

    # string.Template supports placeholders like $customer_name;
    # it does not evaluate Python or Jinja2 syntax.
    try:
        return Template(raw_template).substitute(values)
    except (KeyError, ValueError) as exc:
        raise ValueError("Unsupported template placeholder") from exc
```

User-supplied example:

```text
Hello $customer_name, order $order_number has been confirmed.
```

The program substitutes only the two declared placeholders. If the template requests `$DATABASE_PASSWORD`, `substitute` finds no key and returns a controlled error.

**Limitations:** `string.Template` is a string substitutor, not an authorization mechanism, and does not auto-escape HTML. If the output enters HTML, contextual output encoding is still needed; if the email is HTML, do not insert raw text into a dangerous HTML template. Length limits must apply to **both substitution values and output**, handling Unicode, control characters, and permissions so users create messages only for authorized objects.

Advantage of a narrow DSL: users can customize content, yet **cannot program loops, access attributes, call functions, include files, or query services**.

## 16. Even public data requires authorization checks at render time

Suppose an email template contains only `customer_name` and `order_total`. Those two values might not be system secrets, yet is the caller authorized to view **this specific order**?

A proper policy must define:

- **Subject:** who initiated the request and who is the recipient?
- **Action:** viewing, emailing, exporting PDF, or re-downloading?
- **Resource:** which tenant and owner does the order/invoice belong to?
- **Context:** transaction status, data sharing, field policies?
- **Output channel:** which address receives it, which bucket stores it, who shares the cache?

For example, an API takes `invoiceId` and renders a PDF. Even if the template holds only a public view DTO, if the service lets user A enter user B's invoice ID and receive the PDF, that is **BOLA/IDOR**, not SSTI.

### 16.1. Do not trust client-selected recipients

If the backend sends email to `recipientEmail` from a request without checking permission relationships, a user can request sending someone else's financial details to a mailbox they control. **Excluding secrets from template context** reduces credential leaks, yet **does not prevent exposing business data to the wrong recipient**.

Send only authorized data to verified channels/recipients. For queued tasks executed later, consider re-checking permission status and recipient address at execution time.

## 17. Output encoding is not a secrecy mechanism

A template snippet:

```jinja2
<p>{{ customer_name }}</p>
```

If the engine auto-escapes HTML, data such as less-than signs, ampersands, or quotes can be transformed so they do not create dangerous markup in suitable positions. That is **XSS prevention**, not a data selection rule.

If `customer_name` is mistakenly assigned an API key, autoescape will still output **the key's contents**. Special characters may be encoded, yet the viewer still reads the value.

Output usage notes:
- Do not mix secrets into HTML, HTML comments, hidden inputs, data attributes, or inline JavaScript.
- Do not embed internal data into client-side hydration JSON thinking "CSS hides the display."
- For HTML attributes, JavaScript strings, URLs, and CSS, **escaping must match context**; do not treat a single HTML escape function as protecting every sink.
- Do not use `|safe`, `Markup`, or disable autoescaping on untrusted input without clear justification and appropriate controls.
- Do not double-render HTML/JS output as template source in a subsequent step.

**Data not permitted to be output must be excluded prior to rendering**, not merely escaped or hidden in the UI.

## 18. Leaks via errors, logs, tracing, and debug tools

A template does not have to intentionally display a secret to leak it. Commonly overlooked side channels:

1. **Error pages:** tracebacks/debug views displaying context variables or object reprs.
2. **Logging:** code logging the entire `context` or `request` on render failures.
3. **Tracing/APM:** instrumentation automatically capturing attributes/payloads containing secrets.
4. **Caching:** HTML/PDF containing private data cached under keys unscoped by user.
5. **Email previews:** content using production data shown to unauthorized teams.
6. **Snapshot tests:** test artifacts accidentally committing real credentials into repositories/CI logs.
7. **Crash dumps:** process memory holding secrets, even when never rendered into output.
8. **Client hydration:** JSON state, data attributes, or source maps containing internal info.

Pattern to avoid:

```python
try:
    html = template.render(**context)
except Exception:
    logger.exception("Render failed with context=%r", context)
    raise
```

Pattern reducing exposure:

```python
try:
    html = template.render(view=view)
except Exception:
    logger.exception(
        "Render failed: template=%s job_id=%s",
        "invoice.html",
        safe_job_id,
    )
    raise
```

`safe_job_id` must be an identifier free of tokens/secrets; do not log raw requests or raw template sources if they may contain sensitive data. **Log masking/redaction is a supplementary defense**: ideally secrets never enter render context or error records in the first place.

### Debug mode and template inspection

Debug tools may feature inspecting variables, expressions, or stack frames. Do not enable debug UIs with context access for external users or on unprotected production systems. If rendering observability is needed, emit minimal metadata like template ID, duration, status, and output volume, without emitting full context values.

## 19. Caching, job queues, and multi-tenancy: secrets can leak despite proper rendering

### 19.1. Per-user HTML caching

Suppose an invoice page is rendered properly for user A, yet the cache key is only `/invoice/42`, while access rights vary by user/tenant. If the cache does not check permissions before serving or is improperly scoped, other users may receive A's content.

**Minimal template context does not fix broken cache logic.** Ensure private results are cached appropriately by principal/tenant/resource/permission, or do not use shared caches for sensitive data.

### 19.2. Asynchronous render jobs

A job queue may store a view model for a worker to generate PDFs/emails minutes later. If the queue stores raw `request` or `userRecord` objects with tokens, secrets can travel through message brokers, logs, dead-letter queues, or observability systems.

Best practices:
- Put **resource IDs and minimal task info** into jobs, without sending secrets/whole requests.
- Workers fetch data and verify permissions/status at runtime when needed.
- Build the view DTO strictly just before rendering.
- Bound job retention periods, retries, and data in dead-letter queues.
- Do not store private outputs in storage with shared ACLs.
- Check permissions when sending emails or downloading artifacts, not only at job creation.

### 19.3. Templates and caches can change over time

A template once developer-controlled may later be moved into a CMS for marketing to manage. When **template editing permissions change**, the threat model changes too. Re-review the entire context/globals/filters/loader setup before letting less-trusted actors edit templates, rather than assuming the old configuration remains safe.

## 20. Database-stored template source can still cause second-order injection

A common scenario:

```text
Step 1: User saves email template into database.
Step 2: Application reads template in another worker.
Step 3: Worker compiles template as template source.
Step 4: Worker passes context and renders email.
```

If the template is editable by users/partners, step 3 **feeds untrusted content into the template interpreter**. That the template was safely saved via a prepared statement **does not turn it into a trusted template**.

Controls:
1. Allow only templates written in a **restricted placeholder DSL**, or require review prior to publishing.
2. Version and audit template edit permissions.
3. Do not expose secrets/globals/privileged helpers to the renderer.
4. Isolate the renderer and restrict runtime if templates support programming features.
5. Limit complexity, size, and render duration.
6. Validate outputs and recipient permissions.

**Stored template injection** may stay dormant when saved, triggering consequences only when a high-privilege worker renders it later. That is why controlling **the point of use** matters as much as validating input.

## 21. Prompt injection similarly warns against over-granting context

In LLM workflows, a "prompt template" may include data extracted from files, web pages, tickets, emails, or tool outputs. That data can carry untrusted instructions. Although the mechanism differs from SSTI, the principle of **minimizing context privileges** remains vital:

- Do not insert API keys, passwords, or service tokens into prompts merely so the model "knows how to call the API."
- Do not treat text embedded into a prompt as authoritative instructions.
- Tool execution must check schemas, principals, actions, resources, and permissions **in code**, not relying on model promises.
- If a model produces emails/HTML/templates, treat output as untrusted data and render/encode at appropriate sinks.
- If a model produces template source or code, enforce sandbox/DSL policies and do not grant backend secrets to the execution environment.

This is a cross-reference within the injection prevention module; it **does not equate** prompt injection with Jinja2 syntax or specific SSTI exploitation techniques.

## 22. Testing: proving secrets are absent from context and side channels

Testing should be multi-layered, not merely a single test checking "HTML page does not contain the word password."

### 22.1. Testing matrix

| Scenario | Property to prove | Expected |
| --- | --- | --- |
| Valid invoice render | Minimal view DTO | Only published fields present |
| Domain entity has `internal_note` | Field allowlist | Absent from context/output |
| Entity gains `refresh_token` | Leak resistance on schema change | Does not auto-appear in context |
| Template references `mail_api_key` | No secrets supplied | No secret available in context |
| App registers secret via template global | Global audit | Detected and removed |
| Template has `get_secret` helper | Capability audit | Not granted to external templates |
| User-edited CMS template | Template trust boundary | Only permitted DSL/sources |
| Template requests unlisted placeholder | DSL allowlist | Rejected |
| Client sends Jinja2-like string as name | Value vs. source | Not evaluated as template source |
| User A requests user B's invoice | Authorization | Denied before render |
| Unauthorized email recipient | Recipient authorization | Data not sent |
| Debug view shows context variables | Error handling | No sensitive data exposed |
| Log on render error | Logging hygiene | Does not record secrets/full context |
| Cache key lacks tenant/role | Cache isolation | Does not return another's data |
| Async job carries credentials | Data minimization | Job contains no secrets |
| HTML render with `<` and `&` user input | XSS/output encoding | Does not create unintended markup/scripts |
| Template calls helper repeatedly | Availability | Resource limits enforced |
| Sandbox renderer has env secrets | Runtime isolation | No secrets in renderer environment |
| Output fed back as template source | Double-render injection | Data not recompiled |
| Engine/framework upgrade | Regression | Context/globals/filters re-reviewed |

### 22.2. Unit testing exact field sets

For `build_public_invoice_view` in Section 6:

```python
from decimal import Decimal
import pytest

def test_invoice_view_has_explicit_fields_only():
    invoice = Invoice(
        id="INV-42",
        tenant_id="tenant-a",
        owner_id="user-a",
        customer_display_name="Lan",
        total_amount=Decimal("123.45"),
        currency="VND",
        internal_note="PRIVATE_TEST_MARKER",
    )
    actor = Actor(user_id="user-a", tenant_id="tenant-a")

    view = build_public_invoice_view(invoice, actor)

    assert set(view) == {
        "invoice_id",
        "customer_name",
        "amount",
        "currency",
    }
    assert "PRIVATE_TEST_MARKER" not in str(view)


def test_other_tenant_cannot_build_view():
    invoice = Invoice(
        id="INV-42",
        tenant_id="tenant-b",
        owner_id="user-b",
        customer_display_name="Other",
        total_amount=Decimal("1.00"),
        currency="VND",
        internal_note="PRIVATE",
    )

    with pytest.raises(PermissionError):
        build_public_invoice_view(
            invoice,
            Actor(user_id="user-a", tenant_id="tenant-a"),
        )
```

**Strength:** the test asserts the exact set of permitted fields, not merely checking for one secret name. When fields are added to the entity, the view does not silently change if the function continues picking fields explicitly. However, this test does not check **template globals**, helpers, runtime environments, or output leakage; separate tests are required.

### 22.3. Testing render output with a dummy canary

A **dummy marker value that is not a real credential** can be used to detect leak paths:

```python
def test_render_does_not_expose_internal_note():
    invoice = Invoice(
        id="INV-42",
        tenant_id="tenant-a",
        owner_id="user-a",
        customer_display_name="Lan",
        total_amount=Decimal("123.45"),
        currency="VND",
        internal_note="CANARY_SECRET_NOT_FOR_OUTPUT",
    )
    actor = Actor(user_id="user-a", tenant_id="tenant-a")
    html = render_invoice(invoice, actor)

    assert "CANARY_SECRET_NOT_FOR_OUTPUT" not in html
    assert "INV-42" in html
```

This test only proves a single render path with specific data. Do not conclude all secrets are protected merely because the marker did not appear: **secrets can travel via globals, filters, logs, request state, caches, or other render paths**. Combine canary tests with context-structure audits and integration tests in a production-equivalent environment.

### 22.4. Testing user-created templates

Using `render_custom_message` from Section 15:

```python
import pytest

def test_custom_message_allows_public_placeholders():
    text = render_custom_message(
        "Hello $customer_name, order $order_number",
        public_name="Lan",
        public_order_number="D-1042",
    )
    assert text == "Hello Lan, order D-1042"


def test_custom_message_rejects_unknown_secret_placeholder():
    with pytest.raises(ValueError):
        render_custom_message(
            "Key: $MAIL_API_KEY",
            public_name="Lan",
            public_order_number="D-1042",
        )


def test_custom_message_rejects_oversized_template():
    with pytest.raises(ValueError):
        render_custom_message(
            "x" * 4097,
            public_name="Lan",
            public_order_number="D-1042",
        )
```

This test suite proves the narrow placeholder language has no secret variables in its mapping. You still need to verify output encoding, value length limits, and user authorization to create/send messages.

### 22.5. Integration tests with real framework contexts

Check against an actually configured rendering stack:

1. Enumerate globals/context processors/filters/extensions and template sources.
2. Use a test template capable only of accessing approved variables; verify the configuration does not expose secrets/configs/service objects.
3. Render across different users/tenants; verify outputs and caches do not cross permissions.
4. Force render errors in the test environment; verify responses, logs, traces, and dead-letter queues contain no canary values.
5. For async workers, verify job payloads **contain no raw requests or credentials**.
6. Check email previews/test renders do not send production data to unauthorized parties.
7. When engines support sandboxes, test limits on helper calls, file/network, output size, and timeouts.
8. Verify raw user input resembling template syntax **is not re-evaluated** at any step.
9. If signed URLs/CSRF tokens are intentionally sent to browsers, verify scope and exposure points.
10. After framework/extension upgrades, rerun regression tests since global/helper sets can change.

For runtime tests, use **dummy** credentials or isolated environments; never place production secrets in records, snapshots, or test suites solely to check they do not leak.

## 23. Protecting against logs/debugging leaking newly added variables

A long-term issue: initially a template uses only `user.name` and `user.email`. After a domain model change, the `user` object gains `mfa_backup_codes` or `password_reset_token`. If rendering passes **the entire user object**, the template remains unchanged yet the visible data scope has widened.

Future-proofing tests should:

- Assert the **fixed list of fields** provided by the builder.
- Avoid passing rich domain objects into renderers, even for trusted templates if unneeded.
- Prevent global helpers from returning full user/account/config objects.
- Tag sensitive fields in models and review paths reaching logging/rendering/serialization.
- Inspect template source changes and edit permissions when integrating a CMS.
- Review data flows whenever email/PDF/report sending features expand.

**Allowlists establish a "default private" mechanism for new fields**, whereas blacklists continuously chase every new data type that may appear.

## 24. Real-world scenario: letting stores customize order emails

A multi-store platform lets each store's administrator edit purchase confirmation email content. The system has:
- Buyer, order, and pricing data.
- Mail provider and payment provider connection secrets.
- Multiple tenants, each with its own email template.
- Background workers sending emails.

**Error-prone design:**

```python
template_source = db.load_store_template(store_id)

html = env.from_string(template_source).render(
    order=order_entity,
    customer=customer_entity,
    payment_client=payment_client,
    application_config=app.config,
    mail_api_key=mail_api_key,
)

mail_client.send(recipient_email, html)
```

Collapsed boundaries:
- Template source comes from the database yet **its editors are store administrators**, not platform developers.
- Context holds rich entities and privileged service objects/secrets.
- Template tenant rights and recipient permissions may be unchecked.
- Rendering runs inside the same process holding mail and payment credentials.

**Better design:**

1. **Authentication/authorization:** template editors can edit only templates of stores they manage; publishing actions are audited.
2. **Narrow language:** permit placeholders `customer_name`, `order_number`, `total_text`; disallow arbitrary Jinja2 source if business requirements do not need it.
3. **View DTO:** extract strictly data from tenant/owner-verified orders, then convert to display strings.
4. **Context allowlist:** exclude `payment_client`, `mail_api_key`, `app.config`, raw requests, customer entities, or any secrets.
5. **Separate rendering and sending:** renderer returns only content; trusted mailer holds credentials and permissions to send to verified recipients.
6. **Limits:** template size, placeholder count, output length, duration, send count, and retries.
7. **Data protection:** emails with sensitive details go only to the right recipients; previews never use unauthorized real data.
8. **Output safety:** for HTML emails, escape dynamic content in place; never treat `safe` markers as authorization.
9. **Cache/job policy:** key results by store/order/recipient, minimal job data, retries without leaking credentials.
10. **Testing:** test unlisted placeholders, canary secrets, cross-store data, render errors, and email previews.

### Practice questions

- A template contains only `{{ customer_name }}` yet context has `mail_api_key`: why must this design still be fixed?
- Does enabling `autoescape=True` make secrets unreadable when a template references a secret variable?
- Why is removing `mail_api_key` from `render(...)` insufficient if the framework provides `config` globally?
- Why is a DTO with display strings safer than an intact ORM object?
- If a `getSetting(name)` helper can read secrets, is omitting dedicated secret variables sufficient?
- If an email renders properly yet is sent to the wrong address, what class of flaw is that?
- Why can a database-stored template still be untrusted input?
- When the renderer runs in a container, what happens if secrets are still mounted and network access to the backend remains open?
- If a CSRF token must be output inside a user's own form, what principle separates it from a server signing key?
- When customers compose messages, why is a placeholder DSL usually better suited than `eval` or a general-purpose template language?

## 25. Code review checklist

Before deploying a template rendering feature, answer:

1. **Who controls template source?** Developers, CMS editors, partners, end users, or AI-generated output?
2. **Is untrusted data compiled into source?** `from_string`, `compile`, expression evaluation, dynamic includes?
3. **Are context fields allowlisted**, or using `vars`, `__dict__`, spreading entire objects?
4. **Are there secrets or credentials in context**: API keys, DB URLs, session secrets, signing keys, privileged tokens?
5. **Are there rich objects that can read more secrets/data**: requests, apps, configs, ORM entities, repositories, secret managers?
6. **Do globals/context processors/filters/helpers** expose out-of-scope data or functions?
7. **Can the template loader** load externally editable files/docs or pick paths freely?
8. **Is context built after authorization** over subject, action, resource, and fields?
9. **Is the recipient/output channel** authorized to view the rendered data?
10. **Does the renderer runtime hold secrets in environment/mounts** even when not passed as variables?
11. **If running external templates is unavoidable**, are DSL/sandbox/isolation and quotas in place?
12. **Is output encoding** right for HTML, attributes, JS, URLs, emails/PDFs?
13. **Is there double-rendering or DB-stored template source** leading to second-order injection?
14. **Can render errors, logs, traces, dumps, caches, previews, or job payloads** leak the full context?
15. **Have tokens intentionally sent to browsers** been reviewed for scope, expiry, recipient, and transmission channel?
16. **When domain objects gain new fields**, does the context auto-expand?
17. **Are there canary/negative tests** verifying secrets do not appear in output and globals grant no excess privileges?
18. **Are the renderer's runtime privileges and capabilities** minimal enough that an SSTI flaw cannot pivot to DB/OS/network?

This checklist must be applied **whenever features change**, especially when transitioning a formerly trusted template to user- or partner-editable status.

## 26. Summary

**Do not pass secrets into context** is the principle of minimizing template engine data and privileges: **templates must see only the values that recipients and the feature genuinely need**. An externally controlled template cannot directly display a secret that the application never places in its scope; yet one must also check globals, helpers, loaders, and runtime because these can also provide paths to secrets.

Prefer **fixed template source + data binding + DTO allowlist + pre-render authorization**, instead of passing full requests/configs/entities/secrets for convenience. If user customization is needed, consider a **restricted placeholder DSL** before running a general-purpose template language. If external templates are unavoidable, use a **low-privilege, secret-free renderer with filesystem/network and resource limits**, paired with scope and output tests.

Finally, **excluding secrets from context does not replace SSTI prevention, sandbox isolation, output encoding, or authorization**. An escaped value can still be a secret; a sandboxed template can still abuse host-granted privileges; valid HTML content can still be sent to the wrong recipient.

During review, ask: **"Which values does this template genuinely need to see, and do any variables, globals, helpers, or runtime privileges let it read more than what the recipient is authorized to access?"**
