# Disable dangerous helpers: disabling risky helpers to prevent Template Injection

A system that sends emails, builds reports, generates invoices, or renders web pages typically uses a **template engine**. A template contains an application-defined layout, while customer names, prices, and order statuses are supplied as **data**. To support reuse, many engines provide **helpers**, **filters**, **functions**, **globals**, **tags**, **extensions**, or mechanisms to invoke methods from templates.

These extension points are useful, yet also a major source of privilege escalation: a helper may access the filesystem, call network services, run commands, read configurations, query databases, interpret strings as new expressions, or return HTML marked "safe." If users can control **template source** or pick helpers arbitrarily, untrusted data can become **privileged syntax and invocations**.

**Disable dangerous helpers** means **not registering, removing, or blocking the ability to call unnecessary helpers that have side effects or exceed the use case's privileges**. This is an important defensive layer against **Server-Side Template Injection (SSTI)** and related flaws like expression injection, file disclosure, SSRF, command execution, data leaks, XSS, and denial of service.

However, **merely removing a helper with a dangerous name is insufficient to turn a template engine into a sandbox**. This lesson focuses on designing a **helper allowlist**, separating trusted templates from untrusted data, controlling evaluation contexts, protecting outputs, and testing unintended engine capabilities.

## 1. Learning objectives

After this lesson, you can:

- Explain what helpers/filters/globals/functions are and why they represent template **capabilities**.
- Distinguish **SSTI**, **expression-language injection**, **XSS**, **unsafe template selection**, and **second-order injection**.
- Identify dangerous helpers through their ability to access OS, network, database, secrets, evaluate code, and mark HTML as trusted.
- Design a registry containing strictly **pure, typed, resource-bounded, side-effect-free helpers**.
- Configure engines such as Jinja2 and Handlebars toward **trusted template source + minimal data context**.
- Understand limits of sandboxes, escaping, autoescape, helper removal, filesystem/network permissions, and relying solely on blacklists.
- Test that helpers outside the allowlist **cannot be invoked through any execution path** and produce no side effects on invalid input.
- Build a review checklist for changes to libraries, plugins, runtimes, templates, includes/partials, or stored data.

## 2. What actually is a template helper?

Templates typically have variable substitution slots:

~~~html
<p>Hello {{ customerName }}</p>
<p>Amount: {{ formatMoney(totalCents) }}</p>
~~~

This syntax is illustrative; actual syntax depends on the engine. **customerName** is data. **formatMoney** is a helper callable while the template is rendered.

A valid helper might:

- Format numbers and currency.
- Format dates according to a defined locale.
- Translate a status enum into a display label.
- Generate an internal URL from a validated ID.
- Pick a localized string from a fixed catalog.
- Perform pure calculations on typed inputs.

Yet template engines may also provide:

- Calling methods on objects in context.
- Reading global variables or application state.
- Accessing helpers registered by frameworks/plugins.
- Loading other includes/partials/templates by name.
- Turning a value into unescaped HTML.
- Using expressions or filters capable of data/I/O access.

**Not every engine uses the word "helper."** Jinja2 typically speaks of globals, filters, and tests; Handlebars has helpers and partials; Twig has functions/filters/tags; Java systems have expression objects, beans, and method invocations; some CMSs have shortcodes and plugins. During review, look for **every capability a template can trigger**, not only APIs named helper.

### 2.1. A helper is a capability

Suppose a helper performs:

~~~python
# Example of a helper that SHOULD NOT be exposed to templates.
def unsafe_read_file(path: str) -> str:
    return open(path, encoding="utf-8").read()
~~~

If a template can call this helper with a user-chosen path, the template gains the ability to read files with **the privileges of the rendering process**. The risk does not lie in the name **unsafe_read_file**, but in the **I/O capability** granted by the helper.

Similarly, a helper that queries a database or sends HTTP requests can cause data disclosure and SSRF even if its name is merely **lookup**, **fetch**, **resolve**, or **formatExtended**.

**Principle:** Every callable exposed in template context must be reviewed as a **privilege**. If that privilege is unneeded for displaying data, do not place the callable into the template engine.

### 2.2. Template source and template data differ

| Item | Who owns it? | Intended role |
| --- | --- | --- |
| Template source | Developer or trusted release system | Governs render structure |
| Placeholder/value | User, database, partner, API | Strictly display data |
| Helper registry | Controlled backend/engine config | Governs which functions templates may call |
| Render context | Backend-constructed from allowed data view | Holds only required values |
| Template name | Server-mapped from enum or authorized ID | Picks an approved template |
| Template output | Generated data | Must be encoded/validated for destination |

SSTI typically occurs when **template source** is controlled by an untrusted origin or when an application concatenates data into template source before compiling.

## 3. Path from data to dangerous helpers

~~~mermaid
flowchart TD
    A["HTTP, form, webhook, saved template,<br/>queue, or partner config"] --> B["Parse and validate data"]
    B --> C{"Where is input used?"}
    C --> D["Render data: bound into<br/>server-owned template"]
    C --> E["Template source/expression<br/>controlled by user"]
    E --> F["Template engine parses<br/>syntax and calls helper"]
    F --> G["Helper registry / context<br/>function, filter, object method"]
    G --> H["Filesystem / network / database<br/>secrets / commands / HTML"]
    D --> I["Contextual output encoding"]
    H --> I
    X["Defense: fixed source,<br/>helper allowlist, sandbox, and least privilege"] -.-> F
~~~

Components to inspect:

1. **Source:** content from users, CMS editors, partner templates, saved email bodies, or JSON fields concatenated into templates.
2. **Compiler/evaluator:** which engine compiles the template? Are strings recompiled in another step?
3. **Context:** which variables, objects, and callables can the template see?
4. **Registry:** what default helpers/filters/globals, app-registered helpers, plugins, or extensions exist?
5. **Privilege:** under which database/cloud/service credentials do those callables run?
6. **Output:** is content sent to HTML, email, PDF, JavaScript, shell, or another system?
7. **Resources:** are render time, helper call count, include depth, and output size bounded?

If template source is solely server-managed and values are bound properly, users do not automatically gain rights to invoke helpers by typing template-like characters. If the application **recompiles** user content as a template, the boundary can break.

## 4. Identifying Server-Side Template Injection

Example with Jinja2/Python:

~~~python
from jinja2 import Template

# UNSAFE if template_source comes from a request.
def unsafe_preview(template_source: str, context: dict):
    return Template(template_source).render(**context)
~~~

A user is supposed to enter personal info, yet the backend calls **Template(userText)** to compile the whole text as a template. If the engine allows expressions, helpers, or property access, this can be an SSTI sink.

Safer design when the template is application-owned:

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("/opt/app/templates"),
    autoescape=select_autoescape(["html", "xml"])
)

template = env.get_template("welcome.html")  # server-chosen name
html_output = template.render(customer_name=validated_display_name)
~~~

In the safer example, **customer_name** is passed as a variable; it is not compiled into new Jinja2 syntax.

**Distinction to make:** if a developer intentionally constructs dynamic templates from fragments containing data:

~~~python
# UNSAFE: concatenating userText into SOURCE before rendering.
template_source = "<p>Hello " + user_text + "</p>"
html_output = env.from_string(template_source).render()
~~~

then subsequent HTML escaping cannot undo the fact that input was already parsed by the **template engine**.

### 4.1. Simple trust boundary test

With data:

~~~text
User enters:
  Hello {{ name }}
~~~

An application meant to **save plain-text messages** should display the exact content entered by the user (with HTML encoding on render), without treating the braces as template syntax.

If the system replaces **{{ name }}** with a context variable, that signals the user controlled **template source** or a double-render step exists. This must be investigated, though **it does not by itself prove code execution**: actual risk depends on the engine, registry, context, and privileges.

## 5. Classifying dangerous helpers by capability

| Helper/capability class | Behavior example | Risk |
| --- | --- | --- |
| **OS/process execution** | Runs programs or shell commands | Command injection, system modification |
| **Filesystem I/O** | Reads/writes arbitrary file paths | Secret leaks, data overwriting |
| **Network/HTTP** | Sends requests to arbitrary URLs | SSRF, internal network access, exfiltration |
| **Database/query** | Executes queries from strings | SQL/NoSQL injection, unauthorized data access |
| **Dynamic evaluation** | Evals/compiles code or new templates | Code injection, sandbox bypass |
| **Reflection/object traversal** | Invokes arbitrary methods, classes, properties | Access to unpublished APIs |
| **Raw HTML/trust markers** | Marks output "safe", bypasses escaping | XSS, HTML injection |
| **Dynamic include/partial** | Chooses files/templates by arbitrary names | Reading sensitive templates, unauthorized info |
| **Secret/config access** | Accesses env, tokens, keys, or service containers | Credential exposure |
| **Heavy computation** | Regex, recursion, large loops, huge outputs | CPU/memory DoS |
| **Write/action helpers** | Sends emails, writes files, updates state | Unauthorized side effects |

**A helper is not dangerous solely because its name contains "file" or "fetch."** Decisions must be based on **actual behavior**, argument types, used objects, process privileges, and template source trustworthiness.

### 5.1. Data-reading helpers still need authorization checks

Suppose a helper named **loadCustomer(customerId)** exists. If it uses a service account able to read all tenants and accepts IDs from templates, an abnormal template can access customers outside its permissions. That can be an **authorization flaw**, even if the helper executes no OS code.

Protective layers include:

- Do not expose that helper if the template does not need it.
- If needed, instead have the backend load authorized data **before rendering**.
- Pass only a **minimal view/DTO** into context.
- Enforce authorization where data is retrieved, rather than inferring from IDs inside templates.

### 5.2. Helpers marking output "safe" can be dangerous without any I/O

A helper returning a string marked as **trusted HTML** can bypass autoescaping. If the string holds user data, output can become active markup/script in browsers.

This is **XSS**, not necessarily SSTI. A good anti-SSTI configuration must still avoid granting permission to disable HTML escaping for untrusted data.

### 5.3. Pure helpers also need resource bounds

A helper performing only calculations or formatting yet permitting massive inputs, recursion, or heavy regexes can cause DoS. Being **pure** is a good prerequisite, yet must pair with **bounded cost** and type controls.

## 6. Priority strategy: do not let users send template source

For confirmation emails, invoices, order detail pages, or notifications, the backend usually already knows which template to render. Then:

1. Templates are stored in a trusted directory or release artifact.
2. Clients send only **business IDs**, data, or allowlisted template choices.
3. Backend loads the template by a server-mapped fixed key.
4. Backend constructs a minimal context from authorized data.
5. Render once, without recompiling rendered content.
6. Encode/escape per output context and test.

An API like:

~~~json
{
  "template": "invoice",
  "invoiceId": "INV-1001"
}
~~~

should map **invoice** to a specific template ID:

~~~text
invoice -> billing/invoice.html
receipt -> billing/receipt.html
~~~

Do not let clients send paths like **../../secrets**, template names belonging to other groups, or raw template source content.

### 6.1. Do not turn user text into template source

Problem: a user enters a note for an email.

**Wrong:** Concatenating the note into template source and compiling the entire email.

**Right direction:** Keep the template:

~~~html
<p>Note:</p>
<div>{{ message }}</div>
~~~

and pass **message** as a string value. If the engine uses different syntax, use the corresponding binding API. Enable autoescape for HTML output and do not coerce values to safe markup without a proper rich-text handling policy.

### 6.2. Pick fixed templates instead of mutating the helper registry per request

Some systems let each user "toggle helpers" by adding/removing helpers on a global registry right as requests arrive. This risks **races** and privilege leaks across requests:

~~~text
Request A (admin) enables internal helper
        ├── render running
Request B (user) uses same engine environment
        └── unexpectedly sees newly enabled helper
~~~

Create **dedicated engine instances/policies** per trust level or use case, configure registries once before serving requests, and never let users mutate global registries.

## 7. Process for disabling dangerous helpers

### Step 1: Inventory all extension points

Look for:

- Application-registered helpers directly.
- Engine built-in helpers.
- Filters, tests, globals, tags, custom functions.
- Plugins, extensions, and middleware auto-registering capabilities.
- Helpers imported from shared libraries.
- Helpers created/declared at runtime by other modules.
- Context objects having callable methods/property getters.
- Includes/partials/template lookups and custom loaders.
- **Safe/escape bypass** mechanisms.

Do not search solely for functions named **registerHelper**; each engine has multiple ways to inject capabilities into templates.

### Step 2: Assign trust levels per use case

| Use case | Template source | Context | Required control level |
| --- | --- | --- | --- |
| Invoice from repo | Trusted | Customer/invoice data | Output escaping, minimal context |
| Server-owned notification email | Trusted | Business data | Pure helper allowlist |
| CMS editor preview UI | User-editable | Preview data | Separate trust level, restrict engine |
| Partner-supplied template | Untrusted | Partner/customer data | Do not run general-purpose evaluator on server |
| User DB-stored rule/template | Untrusted despite storage | Render-time context | Revalidate and versioned policy |

### Step 3: Classify helpers by capability

For each helper, determine:

- What parameters does it accept? Are type, range, and length checked?
- Does it invoke files, networks, databases, shells, eval, or reflection?
- Does it access objects in the application container?
- Does it return raw HTML or objects marked safe?
- Can it cause loops/recursive calls or read massive data volumes?
- Does it depend on identity, tenant, role, and transaction?
- Can it be invoked from a user-controlled template source?

### Step 4: Shift from "deny dangerous" to "allow necessary"

Do not maintain a short denylist of names like **exec**, **shell**, **readFile** while accepting every other helper by default. A new plugin might register a helper with equivalent privileges under a different name.

**Safer:** For a specific use case, build a fresh registry with strictly the 1–3 helpers actually needed, such as **formatMoney**, **localizeLabel**, **formatDate**. Unintentionally undeclared helpers simply will not exist in context.

### Step 5: Remove helpers from served engine instances

Depending on the engine, unregister, delete from globals/filters, or avoid registering from the start. Verify:

- Does the engine/plugin re-register the helper after initialization?
- Do pre-compiled/cached templates retain references to the callable?
- Does another shared instance still expose the helper?
- Do email, PDF, notification, and preview rendering branches share the same configuration?
- Can a context object invoke equivalent functionality even after the helper is removed?

Do not evaluate solely by checking a variable name is absent from a registry. **Zero remaining paths to the capability** is the real objective.

### Step 6: Limit context, privileges, and resources

Even without helpers, templates might traverse object graphs or dynamic includes. Reduce context and enforce engine, service account, filesystem/network, and resource quota policies.

### Step 7: Add tests running against production configuration

Verify helpers outside the allowlist are absent from registries and cannot trigger side effects. Use test fixtures/mocks rather than real files/secrets as test targets.

### Step 8: Lock policy and monitor changes

Review every plugin addition, engine version bump, new helper, new template, or new preview endpoint. The template engine's registry is part of **security-sensitive configuration**, not merely a display utility.

## 8. Jinja2 example: minimal registry for trusted templates

Suppose a Python backend needs to render an invoice page with user data and a currency formatting helper. Jinja2 template:

~~~html
<h2>Invoice</h2>
<p>Customer: {{ customer_name }}</p>
<p>Total: {{ format_cents(total_cents) }}</p>
~~~

Application builds a dedicated engine for invoices:

~~~python
from pathlib import Path
from jinja2 import (
    FileSystemLoader,
    StrictUndefined,
    select_autoescape,
)
from jinja2.sandbox import SandboxedEnvironment

TRUSTED_TEMPLATE_DIR = Path("/opt/app/templates")

def format_cents(value: int) -> str:
    if type(value) is not int:
        raise ValueError("total_cents must be integer")
    if value < 0 or value > 1_000_000_000:
        raise ValueError("total_cents out of range")
    return f"{value // 100}.{value % 100:02d}"

def build_invoice_environment() -> SandboxedEnvironment:
    env = SandboxedEnvironment(
        loader=FileSystemLoader(str(TRUSTED_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "xml"]),
        undefined=StrictUndefined,
    )

    # Clear default globals from this instance.
    # Re-add only the capability genuinely needed.
    env.globals.clear()
    env.globals["format_cents"] = format_cents

    return env

# Initialize once for the invoice use case.
invoice_env = build_invoice_environment()

def render_invoice(
    customer_name: str,
    total_cents: int
) -> str:
    if not isinstance(customer_name, str):
        raise ValueError("customer_name must be text")
    if len(customer_name) > 120:
        raise ValueError("customer_name too long")

    template = invoice_env.get_template("billing/invoice.html")
    return template.render(
        customer_name=customer_name,
        total_cents=total_cents,
    )
~~~

### 8.1. Security significance of each choice

**FileSystemLoader:** Loads templates from a trusted release directory. Do not pass filenames/paths directly from requests into **get_template()**.

**SandboxedEnvironment:** Provides some control over attribute access and callables per Jinja2's sandbox policy. It is **insufficient to execute untrusted templates with arbitrary privileges**, nor does it prevent all CPU/RAM exhaustion or custom helpers with side effects.

**env.globals.clear():** Clears default globals from **this engine instance**, then registers strictly **format_cents**. This is a policy on globals, not meaning all built-in filters/tests/tags/builtins or every Jinja2 capability path has been removed.

**format_cents:** Only formats in-range integers; makes no database, filesystem, network, eval, or service-object calls. Checks **type(value) is int** so Python booleans are not accepted as ints.

**autoescape:** Helps escape data entering HTML in contexts where Jinja2 autoescaping applies. Does not replace separating template source from data or preventing XSS in URL/JavaScript/CSS contexts if misapplied.

**StrictUndefined:** When a template accesses an undeclared variable, the engine errors rather than silently substituting empty values. This catches configuration bugs; it is not an independent anti-SSTI layer.

**Minimal context:** Passes strictly **customer_name** and **total_cents**, excluding **request**, **app**, **db**, **os**, **config**, or objects with sensitive methods.

### 8.2. What the example DOES NOT prove

- Does not prove the Jinja2 sandbox can safely run every user template source.
- Does not prove all built-in filters/tests are removed; **env.globals.clear()** affects globals only.
- Does not prove developer-written templates contain no other includes or dangerous expressions.
- Does not prove helpers cannot be re-registered by plugins.
- Does not prove HTML output is safe across all contexts, especially if templates use raw HTML, unsafe URLs, or inline JavaScript.
- Does not prove filesystem permissions or network access have been reduced.

**Appropriate usage:** This is a capability-narrowed engine instance for rendering **trusted template source** with untrusted data. If a product wants users writing full Jinja2 templates, a dedicated architecture for untrusted template execution is required.

### 8.3. When a specific global or filter must be disabled

A Jinja2 environment has registries such as **globals**, **filters**, and **tests**. On backend-owned engine instances, unauthorized registered entries can be inspected and removed:

~~~python
# Illustrative example for an application-managed instance.
env.globals.pop("internal_lookup", None)
env.filters.pop("unsafe_markup", None)
env.tests.pop("custom_sensitive_test", None)

assert "internal_lookup" not in env.globals
assert "unsafe_markup" not in env.filters
assert "custom_sensitive_test" not in env.tests
~~~

Do not rely solely on these three **pop()** calls when extensions, context callables, compiled templates, imports, or sandbox policies offer equivalent invocation paths.

**Important:** Registry configuration should finish **before compiling/loading templates and before handling concurrent requests**. Mutating registries dynamically after templates are cached can cause unpredictable behavior. Use fresh instances or planned deployment restarts when changing policies.

## 9. Handlebars example: registering only pure helpers

Handlebars is used in many Node.js apps for lightweight template logic. It has helpers, partials, and output escaping syntax. Creating a **dedicated instance** helps manage helpers per use case rather than registering globally across all screens.

Backend example managing its own template source:

~~~javascript
import Handlebars from "handlebars";

function createInvoiceRenderer() {
  const hbs = Handlebars.create();

  // Register only pure backend-controlled helpers.
  hbs.registerHelper("formatCents", (value) => {
    if (!Number.isSafeInteger(value) || value < 0
        || value > 1_000_000_000) {
      throw new Error("invalid_amount");
    }
    return String(Math.floor(value / 100))
      + "." + String(value % 100).padStart(2, "0");
  });

  // Fixed template source released by application.
  const invoiceTemplate = hbs.compile(
    "<h2>Invoice</h2>"
    + "<p>Customer: {{customerName}}</p>"
    + "<p>Total: {{formatCents totalCents}}</p>"
  );

  return (view) => {
    if (typeof view.customerName !== "string"
        || view.customerName.length > 120) {
      throw new Error("invalid_customer_name");
    }

    return invoiceTemplate({
      customerName: view.customerName,
      totalCents: view.totalCents
    });
  };
}

const renderInvoice = createInvoiceRenderer();
~~~

**Benefit of dedicated instances:** Custom helpers are scoped to one usage area; no need to add I/O or debug helpers into a shared registry.

**Output:** With **{{...}}** syntax, Handlebars normally HTML-escapes values. Do not turn user data into **SafeString** or use **triple-stash** without a safely handled rich-HTML policy.

**Limitations:** A fresh instance does not mean the engine lost all **built-in helpers**, property access, or partials. Review engine version, security advisories, runtime options, and extension mechanics. Do not disable prototype-access protections merely to "fix template errors" without assessing risk.

### 9.1. Do not treat helper names as security controls

Some code registers helpers like:

~~~javascript
// DO NOT: helper with side effects taking free-form parameters.
hbs.registerHelper("fetchRemote", async (url) => {
  return await networkClient.get(url);
});
~~~

Beyond SSRF/network privilege risks, synchronous template engines may not handle async helpers as expected. This signals **putting I/O business logic into the presentation layer**.

Better design: Backend performs authorized lookups beforehand, constructs a DTO holding display data, and templates merely format values.

### 9.2. Beware of partials and lookups

A template may use partials or property-lookup helpers. If callers choose partial names or property paths arbitrarily, that is a **structural choice** capable of breaching contracts. You should:

- Register only partials within a controlled set.
- Never compile user-submitted partials as template source unless it is an intentional, isolated feature.
- Never expose the full application object graph as context.
- Restrict lookup/property access per API and runtime version.
- Never assume deleting one custom helper controls all built-in syntax.

## 10. Differences by engine: there is no universal "disable helper" switch

| Engine / ecosystem | Common extension points | Inspection questions |
| --- | --- | --- |
| **Jinja2 / Python** | globals, filters, tests, extensions, loaders, sandbox policy | Is template source trusted? Does registry have I/O callables? |
| **Handlebars / Node.js** | helpers, partials, properties, SafeString, runtime options | Do custom helpers have side effects? Are triple-stashes used? |
| **Twig / PHP** | functions, filters, tags, extensions, sandbox policy | Which tags/filters/functions does sandbox permit? |
| **Nunjucks / JavaScript** | filters, globals, extensions, includes | Are out-of-scope globals/services/async functions registered? |
| **FreeMarker / Java** | object wrapper, built-ins, template models, APIs | Which methods/classes and object graphs can templates reach? |
| **Thymeleaf / Spring** | expression objects, dialects, utility objects, bean access | How are expressions and contexts restricted? |
| **Django template system** | filters, tags, custom libraries | Do custom tags call DB/file/network or mark safe? |
| **Template/CMS plugins** | shortcodes, component resolvers, plugin calls | Can plugins perform actions or I/O? |

**The table describes control surfaces, not uniform API instructions.** Versions of the same engine may change features, default escaping, sandboxes, and security recommendations. When implementing in practice, check documentation for the **exact running version and configuration**.

### 10.1. Twig sandbox

Twig provides a **Sandbox** mechanism and policies permitting tags, filters, functions, methods, or properties per engine support. When handling low-trust template sources, this is a helpful restriction layer, yet the policy must genuinely block unneeded capabilities.

If a function is allowlisted while internally reading files or accessing broad-privilege services, the sandbox does not make that function safe. **Allowlisting function names must pair with reviewing function behavior and privileges**.

### 10.2. FreeMarker and object exposure

In Java engines, template models or object wrappers can expose object methods/properties depending on policy. Do not pass raw beans capable of reaching services, sessions, or class metadata into context.

A safer design passes DTOs containing strictly strings, numbers, booleans, and bounded collections. Verify object wrapper, API exposure, and template loader options per version to prevent unintended capability expansion.

### 10.3. Thymeleaf and expression context

Templates using an expression language may access utility objects or permitted objects in the evaluation context. Letting clients control expression text is fundamentally different from the backend merely binding a display value.

Prefer keeping view templates server-managed, never compiling expressions from requests, and never exposing application/service objects beyond need.

### 10.4. Custom plugins can alter the threat model

A theme plugin or addon can add helpers unknown to the core application. Establish a process:

1. Review privileges of plugins and helpers.
2. Inspect how plugins register into engine instances.
3. Run regression tests after adding or upgrading plugins.
4. Document which use cases are allowed to call new helpers.
5. Update allowlists and security docs alongside code.

## 11. What properties should a safe helper have?

A helper permitted in templates need not be "utterly trivial," yet a minimal design should satisfy:

| Property | Meaning | How to verify |
| --- | --- | --- |
| **Pure** | Reads/writes nothing outside arguments, no side effects | Unit tests, code review |
| **Deterministic** | Same input/context yields same output per policy | Repeated tests, no hidden state dependency |
| **Typed** | Explicit argument types | Schema/type checks |
| **Bounded cost** | Bounded size and work | Limits and profiling |
| **No I/O** | No filesystem/network/DB/shell | Mocks and dependency review |
| **No dynamic eval** | Does not compile text into code/templates | Static review and tests |
| **Least exposure** | Does not take raw request/app/service objects | Context inspection |
| **Output-safe** | Result handled per output context | XSS tests |
| **No privilege bypass** | Does not self-decide roles or owners | Authorization tests |

### 11.1. Safe format helper example

~~~python
def status_label(status: str) -> str:
    labels = {
        "pending": "Pending",
        "paid": "Paid",
        "cancelled": "Cancelled",
    }

    if status not in labels:
        raise ValueError("unsupported status")

    return labels[status]
~~~

It calls neither database nor network, compiles no expressions, and simply maps an enum to a string. If applied inside HTML, output must still pass through appropriate escaping.

### 11.2. Why "read-only helper" is not necessarily enough

A read-only helper can fetch:

- API tokens, internal configurations, or passwords.
- Records belonging to another tenant.
- Files on the filesystem readable by the process.
- Internal endpoints over the network.
- Millions of records causing resource exhaustion.

**Read-only at the code layer does not mean "authorized to read everything."** It is better to prepare authorized data in the backend beforehand and render afterward.

### 11.3. Helpers can become secondary sinks

A **markdownToHtml** helper can convert Markdown with raw HTML/links into HTML; output can then cause XSS if unsanitized per policy. A **queryBuilder** or **runReport** helper can turn data into SQL/NoSQL queries. A **renderNested** helper can create second-order SSTI if it recompiles user text.

Every helper must be reviewed against **the target language** it produces, not solely the outer template syntax.

## 12. Restricting data passed into render context

A common anti-pattern:

~~~python
# DO NOT: context holds full app and request objects.
template.render(
    request=request,
    app=app,
    database=db,
    config=config,
    current_user=user_object,
)
~~~

Even if templates are trusted today, a template selection bug or SSTI tomorrow can turn those objects into an overly broad access surface.

More appropriate design:

~~~python
def make_invoice_view(invoice, customer):
    return {
        "invoice_id": str(invoice.public_id),
        "customer_name": str(customer.display_name),
        "total_cents": int(invoice.total_cents),
        "currency": "VND",
    }
~~~

**Requirement:** Before building the view, the backend must verify `invoice` and `customer` fall within the user's permitted scope. Do not use user-supplied IDs or tenants to infer permissions.

### 12.1. Avoid callables in context

An object with **delete()**, **save()**, **loadSecret()**, **fetch()** methods or property getters with side effects can grant action capabilities to templates if the engine permits method calls.

Even objects looking like plain properties may have dynamic getters. Build DTOs holding primitives and simple collections, holding no references to service layers, ORM sessions, request objects, or cloud clients.

### 12.2. Block prototype/object graph access when supported by engine

In JavaScript and Java, objects can carry prototypes, class metadata, or reflection. These mechanics vary across engines and versions, yet the design conclusion stays identical: **do not expose broad object graphs for templates to explore**.

When passing data into templates, use schema-validated, field-selected plain data objects retaining no sensitive methods. Creating plain objects does not replace template source trust and engine policy; it is a surface-reduction layer.

### 12.3. Context must not be shared across tenants

A compiled template can be cached, yet **render contexts holding tenant A's identity, data, and dynamic helpers** must not be reused for tenant B. Do not use global mutable state to set `currentUser` or `currentTenant` on engine instances.

If tenant-dependent helpers are permitted, you should:

- Pass authorized data into context per render.
- Avoid exposing helpers that read arbitrary tenant IDs directly.
- Avoid caching outputs not keyed by tenant/permission.
- Test concurrent requests across different tenants.

## 13. Autoescaping and dangerous helpers solve different problems

A template may contain user data needing HTML display. Engines often support **autoescape** for supported text/HTML output slots. However, a helper marking output safe can make the engine skip escaping.

### 13.1. Two distinct flaw classes

| Situation | Issue | Defense |
| --- | --- | --- |
| User text compiled as template | SSTI / expression injection | Do not compile user text; keep source trusted |
| Helper allowed file/network calls | Capability exposure | Do not register helper, reduce privileges |
| User text rendered as unescaped HTML | XSS | Contextual output encoding |
| Helper returns raw HTML from user input | XSS / sanitizer bypass | Never create SafeString/trusted HTML arbitrarily |
| Template has user-controlled URL | URL-based XSS or redirect | URL validation, scheme allowlist |
| User text inserted into JavaScript/CSS | Context-specific injection | Do not embed directly; appropriate encoding/API |
| Rendered output compiled further as template | Second-order SSTI | Never recompile untrusted output |

A system can be **free of SSTI** yet still suffer XSS via raw-HTML helpers; or free of XSS yet have SSTI executing on the backend. These controls must not be equated.

### 13.2. Beware of triple-stash and safe markers

In many template engines, syntax like **triple-stash** or filters marking content **safe** insert literal HTML. Use them only when data genuinely originates from trusted sources or has been sanitized by a library suitable for rich HTML.

Do not register a helper named **rawHtml** that merely takes input and returns content marked trusted. If a use case needs rich text:

1. Choose allowed tags/attributes.
2. Use a maintained, context-appropriate HTML sanitizer.
3. Validate URL schemes and dangerous attributes.
4. Keep a Content Security Policy as support without replacing the sanitizer.
5. Test both storage and subsequent rendering.

### 13.3. URL-building helpers also need bounds

A **linkTo(url)** helper may format validly yet be dangerous if accepting any scheme/host. In many use cases, it is better to accept a **resource ID** and have the backend construct the internal URL, or enforce URL scheme/origin validation before output.

## 14. Dynamic includes, partials, and template selection

Some engines permit including, extending, or rendering sub-templates. If clients determine **template paths**, this can cause:

- Accessing internal templates outside the feature.
- Reading wrong files if loader/config is unprotected.
- Rendering partials carrying broader helpers/capabilities than intended.
- Include loops or excessive nesting depth causing DoS.
- Mixing content across tenants if cache/loader uses wrong keys.

### 14.1. Map business IDs to fixed templates

~~~typescript
type NoticeKind = "welcome" | "payment_receipt";

const TEMPLATE_NAMES: Record<NoticeKind, string> = {
  welcome: "notices/welcome.html",
  payment_receipt: "notices/payment-receipt.html"
};

function resolveTemplateName(kind: NoticeKind): string {
  return TEMPLATE_NAMES[kind];
}
~~~

This TypeScript snippet illustrates only static mapping. **The `kind` value received from HTTP must be validated at runtime**, rather than relying on compile-time TypeScript types.

Do not accept arbitrary `templatePath` or `partialName` from requests. If users may choose from a published list of templates, check permissions on each template ID.

### 14.2. Loaders can become capabilities

Template loaders sometimes read the filesystem, databases, package resources, or fetch remotely. If templates can pick arbitrary loader/resource names, templates can reach out of scope. Pin loader roots, block remote includes unless needed, and review resolution/canonicalization per engine.

Do not rely on simple string path sanitization like stripping **../** as the sole defense. Instead use ID allowlists and loaders configured with clear boundaries.

## 15. Sandboxes and least privilege: useful yet insufficient

Some engines have sandbox policies restricting attributes, functions, filters, or tags. This is an important layer if a product genuinely accepts template source from users, yet one must distinguish **sandbox policy** from **complete isolation guarantee**.

### 15.1. Sandboxes depend on engine and version

Template engines differ in capabilities and flaws. A sandbox configuration once considered sound can change upon:

- Upgrading the engine or runtime.
- Adding extensions/plugins.
- Changing object wrappers/context resolvers.
- Adding new helpers with side effects.
- Changing loaders or include mechanics.
- Permitting dynamic evaluation or expression imports.

Track security advisories and run regression tests on the exact version.

### 15.2. Allowlisted helpers can still be dangerous

A sandbox can block strange method access, yet when the backend **intentionally allowlists a helper making HTTP calls**, templates can still use that capability per policy. If the helper lacks URL/tenant checks, the sandbox does not automatically add authorization.

Thus, **helper content and behavior** matter more than merely having its name on an allowlist.

### 15.3. Resource budgets

Even when helpers only format values, a template with large loops or recursion can consume excessive CPU/RAM. Consider:

- Maximum template size.
- Maximum nesting/include depth.
- Maximum number of nodes/tags/helpers invoked.
- Maximum input value/collection length.
- Maximum render duration.
- Maximum output bytes.
- Number of concurrent render jobs.

Not every engine supports all runtime limits; you may need separate worker processes and external CPU/memory/quotas. HTTP request timeouts **do not guarantee** cancelling an ongoing CPU-bound render.

### 15.4. Separate workers for untrusted templates

If a product must let tenants upload template source, a controlled architecture could be:

~~~text
API receives user template
  -> validate syntax/DSL, ownership, quota
  -> store version and policy
  -> render job in isolated worker
     -> context holds only minimal data view
     -> engine-appropriate helper allowlist / sandbox
     -> unprivileged UID, restricted filesystem
     -> network closed if unneeded
     -> pass no cloud/DB/admin secrets
     -> cap CPU, memory, time, output
  -> validate output before passing downstream
~~~

For executing powerful languages from untrusted multi-tenants, stronger isolation like microVMs or dedicated services may be needed per threat model. **A non-root container is not automatically a safe sandbox** if mounted with admin sockets, secrets, or broad networking.

### 15.5. Do not turn permission errors into reasons to re-enable helpers

If a legacy template relies on **readFile** or **fetchInternal** helpers, the fix is not re-registering those helpers for all templates. Move authorized data retrieval into the backend, then pass results via context.

## 16. Second-order Template Injection from saved templates and helpers

A CMS may store fields:

~~~json
{
  "subject": "Customer notice",
  "body": "Hello {{ customerName }}"
}
~~~

If users only have rights to enter **text content**, yet the backend later compiles **body** as a template, that can cause **second-order SSTI**: input stored as string initially becomes syntax when scheduled jobs or email workers read it back.

### 16.1. Separate rich text, placeholders, and template source

Clearly define one of these contracts:

- **Plain text:** every character treated as text, never compiled as template.
- **Controlled rich text:** formatting sanitized, no arbitrary helper calls.
- **Bounded placeholders:** support only fixed tokens like customerName, orderId; server-managed resolver.
- **Dedicated template source:** users authorized to design templates, requiring grammar/sandbox/quotas and isolation.

Never let an ordinary text field silently turn into **template source** after storage.

### 16.2. Small placeholder engines can fit better than full template engines

If users only need to substitute **{{ customerName }}** or **{{ orderId }}**, use a tiny application-owned token parser:

~~~text
Allowed tokens:
  customerName
  orderId
  deliveryDate

Disallowed:
  function calls
  property traversal
  include/partial
  loops
  condition expressions
  arbitrary helper name
~~~

The backend looks up tokens inside an authorized data view and applies contextual output encoding. Do not run full Jinja2/Handlebars grammars merely to substitute a few simple placeholders when unneeded.

### 16.3. Review stored data before changing engines

If a CMS previously allowed broad helpers and now transitions to a restricted engine:

1. Inventory existing saved templates.
2. Identify owner/tenant and versions.
3. Migrate valid templates to the new grammar.
4. Reject or isolate templates requiring overprivileged helpers.
5. Never auto-fallback to the old engine when new templates error.
6. Test against cross-tenant output/context caching.

This is a migration and security-policy problem, not merely swapping a render function.

## 17. Testing: are dangerous helpers actually disabled?

A good test needs an **oracle**: what is allowed, what is forbidden, and what evidence proves zero side effects occurred.

### 17.1. Test fixtures

Create two templates in the test environment:

~~~text
Valid template:
  Hi {{ customerName }}. Total: {{ formatCents totalCents }}

Out-of-policy template:
  {{ dangerousHelper "sample" }}
~~~

Syntax above is Handlebars-style illustrative. Out-of-policy templates must be rejected in an environment configured without **dangerousHelper**, and **no file/network/database action occurs**.

**Do not build real helpers running commands or reading secrets** for testing. Use mocks with side-effect counters or inspect registries/compiled templates inside an isolated test environment.

### 17.2. Testing matrix

| ID | Case | Expected result |
| --- | --- | --- |
| TH-01 | Server-chosen template, normal data | Renders properly |
| TH-02 | Data contains template-like syntax | Displays literally, not compiled a second time |
| TH-03 | User sends raw template source in text field | Not compiled into template |
| TH-04 | Pure helper **formatMoney** with valid number | Correct result |
| TH-05 | Pure helper receives string instead of number | Rejected by type |
| TH-06 | Pure helper receives out-of-range number | Rejected |
| TH-07 | Template tries calling unregistered helper | Cannot execute |
| TH-08 | Template tries calling banned helper via alias | No equivalent capability path exists |
| TH-09 | Plugin registers a new helper | Caught by CI/security review |
| TH-10 | Engine has built-in globals/filters | Inventoried and handled properly by policy |
| TH-11 | Template tries accessing app/service objects | Unexposed in context |
| TH-12 | Property getter has side effects | Dangerous object absent from context |
| TH-13 | Template selects partial outside allowlist | Rejected |
| TH-14 | Template specifies strange path/loader | Cannot open resources outside root/policy |
| TH-15 | User data marked as safe HTML | Cannot bypass escaping outside policy |
| TH-16 | Output contains special HTML | HTML context escaped/sanitized |
| TH-17 | User-entered URL | Scheme/host validated per contract |
| TH-18 | CMS user-edited template source | Does not run on trusted engine if out of policy |
| TH-19 | Saved template from old version | Revalidated before render |
| TH-20 | Template cached between tenant A and B | Context/permissions not mixed |
| TH-21 | Helper performs DB lookup | Unregistered, or replaced by backend data |
| TH-22 | Helper has HTTP access | Cannot be called by unauthorized templates |
| TH-23 | Raw expression/eval helper | Unexposed |
| TH-24 | Deep recursive include/loop template | Constrained by grammar/quotas/isolation |
| TH-25 | Massive output | Appropriate limit enforces |
| TH-26 | Many concurrent render jobs | Resource/concurrency quotas engage |
| TH-27 | Missing variable with StrictUndefined | Controlled error, no stack trace leaked |
| TH-28 | Helper error during rendering | Does not retry with broad-privilege environment |
| TH-29 | Engine/plugin version upgrade | Retest registry and capabilities |
| TH-30 | Output used as HTML/email/PDF | Verified safe for target sink |

### 17.3. Registry and render testing in Jinja2

Additional example for the environment created in Section 8:

~~~python
from jinja2 import UndefinedError, SecurityError

env = build_invoice_environment()

assert "format_cents" in env.globals
assert "internal_lookup" not in env.globals

# Allowed helper runs properly.
result = env.from_string("{{ format_cents(total_cents) }}").render(
    total_cents=12345
)
assert result == "123.45"

# These expressions are used strictly in isolated tests:
try:
    env.from_string("{{ internal_lookup('sample') }}").render()
except (UndefinedError, SecurityError):
    pass
else:
    raise AssertionError("unexpected helper access")
~~~

**Limitations of this unit test:** It confirms a specific global is absent and uninvoked in one case. It does not prove the entire engine is safe for untrusted template source; static review, other tests, and confirming no alternative path yields the same capability are still required.

In CI, maintain a dedicated **helper allowlist manifest** per renderer type and compare actual registries against expected lists, accounting for engine-version built-ins and intentionally retained extensions. Do not hardcode an incomplete denylist and assume unknown helpers are harmless.

### 17.4. Safely testing side effects

If a system previously had a **fetchProfile** helper, swap the dependency with a **fake repository** that merely increments a counter when called. Run the out-of-policy template and verify the call count equals 0. Do not use real databases holding PII as test subjects.

Similarly, for file/network helpers, use mocks or isolated sandboxes to confirm zero I/O. For engines with sandbox policies, verify sensitive methods/attributes are rejected on dummy objects holding no secrets.

### 17.5. Tenant authorization tests

Set up two tenants A and B:

- Tenant A renders invoice A.
- Tenant B renders invoice B.
- Both share identical customer names to avoid relying solely on names.

Verify the same template rendered in separate requests never leaks tenant A's data and permissions into B's output. Helpers or caches must not retain a global **currentTenant** from previous requests.

If template source is tenant-created, another tenant must not be able to select or render that template via predictable IDs.

## 18. Logging, errors, and monitoring

A rejected render can leak info through logs, error responses, or monitoring.

### 18.1. Information to collect

- Render request ID, template ID, and version.
- Authenticated principal/tenant per policy.
- Engine/version and policy ID.
- Permitted helper names used, if appropriate and PII-free.
- Rejection reason codes at **unsupported_helper**, **invalid_context**, **render_limit**, **unauthorized_template** granularity.
- Duration, input/output byte counts, and resource metrics.
- Rates of render failures, timeouts, or policy violations.

### 18.2. Information not to expose

- Full template expressions containing tokens or secrets.
- Engine stack traces and internal filesystem paths.
- Environment variables and application configurations.
- Customer content or other tenants' data.
- Internal helper registries, running service lists, or credentials.

"Helper not permitted" errors must be handled consistently, never falling back to a full-privilege environment just to "finish rendering."

### 18.3. Tracking registry changes

A plugin or dependency upgrade can auto-add helpers/filters. Use tests or policy reviews to detect registry diffs against approved versions, and monitor template engine advisories. Reconcile already compiled/cached templates during new deployments as well.

## 19. Common mistakes

### "Removing shell-running helpers eliminates SSTI"

Incorrect. Templates can still access object graphs, custom filters, dynamic includes, reflection, other helpers, or engine extensions. Inventory all capabilities and constrain template sources.

### "Just blacklist helpers with dangerous names"

Insufficient. A helper named **formatDetailed** can still call databases or networks. Review by behavior and design allowlists, not names.

### "Autoescape is enabled so template injection cannot happen"

Wrong. Autoescape handles HTML output; it does not prevent the engine from **evaluating template syntax** or calling helpers server-side prior to escaping.

### "Letting templates read data without running commands is completely safe"

No. A data-reading helper can leak secrets or cross tenants. A multi-loop template can cause DoS; read data might be unauthorized for the user.

### "SandboxedEnvironment allows running any user Jinja template"

Cannot conclude that. Sandboxes reduce some capabilities yet do not protect against all vectors, resource exhaustion, or exposed helpers. Accepting untrusted template source requires dedicated threat modeling and isolation.

### "Removing globals removes all filters and callables"

No. Globals, filters, tests, extensions, object methods, context callables, and compiled templates have separate mechanisms. Inspect the entire registry and engine configuration.

### "Not registering I/O helpers, yet passing database objects in context"

Still dangerous if the engine allows property/method traversal or reflection. Context requires minimal data views, free of service handles.

### "Templates stored in the database are trusted"

Previously stored data may still be user/partner-controlled. When workers recompile that string, second-order SSTI risk arises. Check provenance, owner, schema, and policy at render time.

### "If template rendering fails, retry with an unsandboxed engine"

This fallback breaks policy. Errors must be handled as configuration errors or unauthorized requests, without escalating render privileges.

### "Any pure mathematical helper is harmless"

A pure computation can consume huge resources if inputs/depth/call counts are unbounded. Pureness must pair with bounded cost.

### "Template output is always safe to insert into HTML"

Wrong. Template output may contain HTML, URLs, JavaScript, Markdown, or user text. Output must be handled per target sink, especially when helpers mark content safe or emit rich HTML.

### "Not running shells solves all template injection"

Avoiding shells reduces one impact class, yet SSTI can still cause data leaks, file reads, network access, XSS, unauthorized queries, and DoS. Boundaries must be controlled independently.

## 20. Pull request and configuration review checklist

- [ ] Distinguished trusted template source, user data, and user-written template source.
- [ ] Request text or saved plain text is never directly compiled as templates.
- [ ] Inventoried helpers, globals, filters, tests, tags, partials, extensions, and context callables.
- [ ] Per-use-case registries contain strictly necessary helpers; I/O/exec/eval helpers are unregistered by default.
- [ ] Allowlisted helpers enforce type/range checks, pure behavior, and resource budgets.
- [ ] Filesystem, network, database, process, secrets, or service containers are unexposed to templates.
- [ ] Raw request/app/session/ORM objects with sensitive methods are excluded from context.
- [ ] Template names, includes/partials, and loader sources are selected from allowlists with permission checks.
- [ ] Engine instances/policies are configured before serving requests; registries are never mutated concurrently per user.
- [ ] Sandboxes are configured for the exact engine/version and never treated as absolute isolation.
- [ ] User-written templates, if supported, run in architectures with appropriate privileges, quotas, and isolation.
- [ ] Autoescape and contextual output encoding are enabled where needed; SafeString/raw output is not abused.
- [ ] Helpers generating rich HTML/URLs are reviewed separately for XSS and scheme/HTML sanitization.
- [ ] Tenant/owner authorization is enforced in the backend before building context and before side-effect actions.
- [ ] Compiled template/context caches do not mix tenants or policies; saved templates are revalidated.
- [ ] Limits exist on input/template size, nesting, render time, memory, output bytes, and concurrency.
- [ ] No fallback to broad-privilege environments upon unsupported helpers.
- [ ] Tests prove banned helpers cannot be invoked and produce zero I/O/side effects.
- [ ] Tests verify special template syntax in user text displays literally, without second-pass compilation.
- [ ] Integration tests cover tenants, loaders/includes, plugin upgrades, errors, and HTML output.
- [ ] Engine/plugin security advisories are tracked, and registries re-verified after upgrades.
- [ ] Logs exclude unnecessary secrets/template internals; returned errors are safe.

## 21. Self-assessment questions

**Question 1.** Why do a currency-formatting helper and a file-reading helper not carry the same risk level?

**Hint:** A pure currency formatter can enforce type/range checks and perform zero I/O. A file-reading helper grants the template process-level filesystem access, risking disclosure of out-of-feature data.

**Question 2.** An application uses Jinja2 with autoescape enabled yet compiles raw user messages as templates. Is SSTI prevented?

**Hint:** No. Autoescape protects HTML output in matching contexts; it does not stop **the message from becoming template source** and being evaluated by the engine.

**Question 3.** Removed global **internal_lookup** from the Jinja environment. Can we conclude all database-reading paths are blocked?

**Hint:** No. Must inspect filters, tests, extensions, context callables, object graphs, imports, compiled templates, and other engine instances. Backend permissions also need review.

**Question 4.** Why are helper allowlists better than blacklisting names like **exec** or **readFile**?

**Hint:** Privilege depends on behavior, not names. A new plugin can provide identical capabilities under a different name. Allowlists limit strictly to features needed for the use case.

**Question 5.** If template source is trusted yet `customerName` contains **{{ helper() }}**, what should the output be?

**Hint:** `customerName` must display literally as data per output encoding, never compiled as a second template. Template source and data must not swap roles.

**Question 6.** A helper invokes no shell yet can make HTTP calls to arbitrary URLs. Why is it still dangerous?

**Hint:** It can cause SSRF, internal network access, or exfiltration, depending on worker network privileges. Remove it from templates or move controlled HTTP lookups to the backend.

**Question 7.** Why can a "read-only" helper returning customer info cause authorization flaws?

**Hint:** It can read another tenant's data via template-supplied IDs. Authorization must occur at data retrieval, ideally putting only pre-authorized DTOs into context.

**Question 8.** Why should global helpers not be toggled on/off per request?

**Hint:** Mutable global registries can cause races and privilege leaks across requests/tenants. It is better to build dedicated engine instances/policies configured before rendering.

**Question 9.** Is using a dedicated Handlebars instance with only one pure custom helper enough to protect arbitrary user-written templates?

**Hint:** Not yet. The engine still has built-in helpers, property access, partials, and escape/raw output syntax. Template source, context, runtime options, sandbox/engine semantics, resources, and permissions still must be controlled.

**Question 10.** A saved email body was stored using parameterized SQL queries. Why does an email job rendering it as a template still carry risk?

**Hint:** Parameter binding at storage protects only the SQL sink. When the job compiles the saved body as a template, input can become new syntax: second-order SSTI. Plain-text/placeholder contracts or dedicated template sandboxes are required.

**Question 11.** What flaw can a helper returning **SafeString** from user data lead to?

**Hint:** It can bypass HTML escaping and create XSS. If rich HTML is genuinely needed, policy-driven sanitization and output context controls are mandatory.

**Question 12.** Why should a purely computational helper with unbounded recursion still not be registered?

**Hint:** It can cause CPU/memory DoS. Pure helpers must bound complexity, input size, call counts, and resource budgets.

## Conclusion

**Disabling dangerous helpers means controlling the capabilities a template can trigger, not merely deleting a few scary-sounding function names.** For most applications, the safest choice is **server-owned template source**, bound data, minimal context, allowlisted pure helpers, and contextual autoescaping. Treat every helper/global/filter/extension as a capability needing review: do not expose I/O, eval, command execution, object graphs, or raw HTML beyond need. If users must design their own templates, explicitly define grammar, permissions, sandboxes, isolation, and resource limits for that feature. Testing registries, render behaviors, side effects, tenant permissions, and saved templates confirms dangerous helpers **truly have no remaining invocation paths**, rather than merely disappearing from one config list.
