# Named variable binding: passing data to templates without turning data into template code

> **Chapter:** Template injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Named variable binding – separating application-trusted template sources from untrusted input values; defending against server-side template injection (SSTI) and controlling contextual output encoding.

## Learning objectives

After this lesson, you can:

1. Explain **named variable binding** in template engines, distinguishing fixed variable names in templates from values passed via the render context.
2. Recognize **template injection** risks when data from requests, databases, or other services is placed into *template source* instead of *template data*.
3. Write developer-controlled templates passing named data in Python **Jinja2** and JavaScript **Nunjucks/Handlebars**.
4. Distinguish preventing **SSTI** from preventing **XSS**: binding does not replace contextual output encoding.
5. Avoid mistakes such as compiling templates from input, double rendering, allowing arbitrary template name selection, marking data as safe/raw, or passing full capability-bearing objects.
6. Build schema validation, template allowlists, tenant-based access controls, and tests verifying behavior when data contains template delimiters.
7. Know when a separate sandbox/resource limits are needed if the product genuinely lets users write their own templates.

## 1. What is named variable binding?

A template engine generates an output document by combining a **template** and **context data**. The template contains predefined structure such as markup, conditionals, and display slots; the context contains the data filled into those slots.

Example application-written HTML template:

```html
<h1>Hello {{ customer_name }}</h1>
<p>Order code: {{ order_code }}</p>
```

The server passes **values under known names**:

```python
html = template.render(
    customer_name=validated_name,
    order_code=verified_order_code,
)
```

`customer_name` and `order_code` are variable names used by the template; `validated_name` and `verified_order_code` are **data values**. This approach is called *named variable binding*, though exact syntax and guarantee scope vary across engines.

The `{{ ... }}` delimiters belong to the **application-owned template source**. An input value such as `"{{ 7 * 7 }}"`, when passed **as a string into a variable** under the normal rendering model, is output as *content* and is not automatically re-parsed by the engine a second time for evaluation.

**Invariant to achieve:** changing `customer_name` must not alter the template source, the template statements/expressions permitted to execute, or the selected template file.

### Simply "having a variable" is not enough

There is a fundamental difference:

```python
# RIGHT DIRECTION: trusted template, value resides in context.
template = env.get_template("welcome.html")
html = template.render(customer_name=user_name)

# UNSAFE: raw input becomes the template source.
template = env.from_string(
    "<h1>Hello " + user_name + "</h1>"
)
html = template.render()
```

In the second approach, the engine **compiles or parses a string containing input**. If the string has expression/template directive syntax, the engine may treat it as part of the template language. This is where **server-side template injection (SSTI)** originates.

`env.from_string` is not inherently dangerous when passed a **fixed developer-written template string**; the risk lies in letting external data participate in building the parsed *source*. However, when an application has trusted template files, `get_template` generally separates structure and data more clearly.

## 2. Why is template injection a type of injection?

Template engines have their own language. Beyond placeholders, depending on the engine and configuration, they may support:

- Conditionals, loops, filters, and arithmetic/operations.
- Accessing properties/keys of objects in the context.
- Calling helpers or functions.
- Including, importing, or extending templates.
- Interacting with extensions, files, or APIs provided by the application.

When untrusted data enters **template source**, it gets an opportunity to be interpreted as **expressions/directives**, not merely text.

### Flawed data flow

```mermaid
flowchart TD
    A["Request / webhook / file / saved content"] --> B["Untrusted data"]
    B --> C{"Used in template"}
    C -->|Concatenated into template source| D["Compile / parse new template"]
    D --> E["Expressions or directives may be executed"]
    E --> F["Data disclosure / out-of-policy actions"]
    C -->|Bound into named context| G["Server-controlled template"]
    G --> H["Render with contextual output escaping"]
    H --> I["Privilege- and data-bounded result"]
```

Not all template engines have the same execution capabilities. Consequences range from display errors or content tampering to data reading, accessing internal objects, and potentially code execution, depending on the template language, helpers/extensions, and capabilities exposed by the application.

### SSTI differs from XSS

| Aspect | SSTI / template injection | XSS |
|---|---|---|
| Where data is misinterpreted | **Template parser/evaluator**, usually server-side | **HTML/DOM/JavaScript** in the browser |
| Control abused | Expressions, directives, helpers, or template source | HTML structure, scripts, event handlers, or dangerous URLs |
| Core protection | Trusted template source, named variable binding, allowlists, and capability limits | Output encoding matching HTML/attribute/JS/URL context, safe DOM APIs |
| Residual risk after binding? | Binding reduces risk of data becoming source | Yes: output can still cause XSS if inserted into the wrong context |

A string containing template syntax, such as `{{ 7 * 7 }}`, bound as text in a trusted template does not inherently trigger SSTI. Yet a string containing dangerous markup **can still cause XSS** if placed directly into unescaped HTML. These are two distinct control points.

## 3. Before binding, separate what is "structure" from what is "value"

| Component | Who controls it? | Proper handling |
|---|---|---|
| Template/file name to render | Server, or allowlisted enum | Select released templates, do not use raw paths from request |
| Template source content | Developer or trusted release process | Do not concatenate input into source; do not compile from body |
| Variable names in template | Developer | Predefined context fields, avoid arbitrary names |
| String/number/date values | May come from client | Runtime schema validation, authorization, named binding |
| Helpers/functions/filters in context | Server, reviewed | Do not let clients select objects/functions with out-of-policy privileges |
| Include/import/partial | Server per template registry | Do not use client-chosen paths or partial names |
| HTML escaping mode | Engine configuration and output context | Enable appropriate autoescape, avoid indiscriminate raw markers |
| Data read permissions | Authentication/authorization | Fetch and bind only fields permitted to be viewed |
| Write/email/file permissions | Service/business policy | Binding does not automatically prevent out-of-scope side effects |

For an invoice API, the client might only send `invoiceId`, while the backend selects `invoice.html`, verifies tenant/permissions, and constructs a view model containing strictly displayable fields. Callers **must not send raw `templateSource` or an arbitrary "pass everything" variable list**.

## 4. Jinja2: binding named variables into a server-managed template

### 4.1. Template released with the application

Suppose `templates/invoice_summary.html` is a template file controlled by the development team:

```html
<h1>Invoice {{ invoice_code }}</h1>
<p>Customer: {{ customer_name }}</p>
<p>Total: {{ total_text }}</p>
```

Python side:

```python
from jinja2 import Environment, FileSystemLoader, StrictUndefined, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/app/templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_invoice(
    invoice_code: str,
    customer_name: str,
    total_text: str,
) -> str:
    template = env.get_template("invoice_summary.html")

    return template.render(
        invoice_code=invoice_code,
        customer_name=customer_name,
        total_text=total_text,
    )
```

**Security significance:**

1. `FileSystemLoader` points to the location of released templates. Write permissions on the template directory must reside inside a trusted deployment process.
2. `get_template("invoice_summary.html")` selects a **fixed name**; it does not take raw paths from requests.
3. `template.render(...)` binds data to variable names present in the template.
4. `autoescape` is configured for HTML/XML templates. **Jinja2 does not enable autoescape by default for every way of instantiating Environment**; specific configuration must be verified.
5. `StrictUndefined` helps detect missing/misnamed variables; it **is not a sandbox** and does not replace escaping or authorization.
6. Input values still need validation and must come from sources verified for authorization prior to rendering.

### 4.2. Data with Jinja2 syntax remains data

```python
name = "{{ 7 * 7 }}"
html = render_invoice(
    invoice_code="INV-100",
    customer_name=name,
    total_text="100.000 VND",
)

# customer_name value is text.
# Engine does not automatically recompile it as template source.
```

With HTML autoescaping, special characters for the HTML context are escaped when needed. A string containing `{{ ... }}` delimiters does not cause the engine to re-evaluate it, **provided the application does not render/recompile the output or data a second time**.

### 4.3. What not to do: raw template from request

```python
# UNSAFE: template source is externally controlled.
source = request.json["template"]
rendered = env.from_string(source).render(user=current_user)
```

Even if `current_user` is supplied as a named variable, raw `source` remains a sender-controlled template. If the engine permits complex expressions or attribute/helper access, binding values **cannot compensate for losing control of the template source**.

**Do not confuse:** "using `render(user=...)`" is not enough if the template is fetched from a request, uploaded file, or unapproved record.

## 5. Node.js: Nunjucks with a fixed context

Nunjucks has Jinja-like template syntax and allows rendering a named template with a context object.

Trusted `templates/welcome.html` file:

```html
<main>
  <h1>Hello {{ customer_name }}</h1>
  <p>Customer code: {{ customer_code }}</p>
</main>
```

Server-side example:

```js
import nunjucks from "nunjucks";

const env = new nunjucks.Environment(
  new nunjucks.FileSystemLoader("/srv/app/templates"),
  { autoescape: true, throwOnUndefined: true }
);

function renderWelcome(customerName, customerCode) {
  return env.render("welcome.html", {
    customer_name: customerName,
    customer_code: customerCode,
  });
}
```

In this example, `customerName` is passed as a **value** into `customer_name`. It is not used to build a template string. `autoescape: true` supports default HTML escaping for ordinary interpolations, yet **does not guarantee all HTML/JS/URL contexts are safe**.

To avoid:

```js
// UNSAFE: input is concatenated into template source.
const templateSource =
  "<h1>Hello " + req.body.customerName + "</h1>";

const html = nunjucks.renderString(templateSource, {
  currentUser: req.user,
});
```

`renderString` is not inherently bad when the input is a fixed developer template literal; it becomes risky when the argument **contains raw untrusted data as source**.

## 6. Handlebars: placeholders and data in a view model

A server-owned Handlebars template:

```html
<h1>Hello {{displayName}}</h1>
<p>Order {{orderCode}}</p>
```

Node.js example:

```js
import Handlebars from "handlebars";
import { readFileSync } from "node:fs";

const source = readFileSync(
  "/srv/app/templates/receipt.hbs",
  "utf8"
);
const renderReceipt = Handlebars.compile(source);

function receiptHtml(displayName, orderCode) {
  return renderReceipt({
    displayName,
    orderCode,
  });
}
```

In standard usage, Handlebars HTML-escapes `{{value}}` expressions. However, `{{{value}}}` syntax or helpers implying "safe/raw" can **bypass escaping**. Therefore:

- Do not use `{{{displayName}}}` for untrusted data.
- Do not accept client-submitted template sources and call `Handlebars.compile`.
- Only provide a view model containing fields needed for display; avoid passing full requests or objects with functions/capabilities.
- Only register server-controlled and reviewed helpers/partials.
- Do not let API data pick arbitrary partial/template paths.

Named binding **keeps values separate from template code**, yet if a developer-written helper passes a string into `eval` or renders it as source, injection still occurs at the downstream layer.

## 7. Contextual output encoding: an independent protection step

An HTML response has multiple contexts: **text nodes, HTML attributes, URLs, JavaScript, CSS, JSON**. A template engine may autoescape standard HTML, but a single encoder should not be expected to fit every context.

### 7.1. HTML text nodes

```html
<p>{{ customer_name }}</p>
```

With HTML autoescape properly enabled, data like `<`, `>`, `&` are represented as text, avoiding unintended new HTML elements. This is appropriate for display names or notes where markup is disallowed.

### 7.2. HTML attributes must be quoted

```html
<input value="{{ customer_name }}">
```

Rule: place values inside quotes and use the engine's appropriate attribute escaping mechanism. Do not write:

```html
<!-- DO NOT: omit quotes around attribute values -->
<input value={{ customer_name }}>
```

For certain contexts like dynamic attribute names, event handlers, or styles, ordinary escaping is insufficient. Attribute names and markup structure must belong to application code.

### 7.3. URLs require both encoding and policy

```html
<a href="{{ profile_url }}">View profile</a>
```

Merely HTML-escaping a URL **does not decide** whether the URL scheme is permitted. If the client can choose `profile_url`, the backend must restrict allowed schemes (typically `https` when appropriate) and hosts/routes, rejecting URLs that trigger out-of-policy actions/access.

In internal applications, it is usually better to construct routes from **validated IDs** rather than binding arbitrary URLs. Each URL path/query component must be encoded according to its position; HTML escaping is a separate layer applied when placing the full URL into an HTML attribute.

### 7.4. JavaScript in inline scripts

```html
<!-- AVOID: placing raw strings directly into JavaScript source -->
<script>
  const customer = "{{ customer_name }}";
</script>
```

HTML autoescaping is not a general way to serialize/escape JavaScript strings. Use the JSON serialization mechanism recommended by the framework/template engine for **script contexts**, along with controlling script-element closing and CSP where appropriate.

For instance, Jinja2 often provides a `tojson` filter for serializing into HTML/script contexts per the engine contract:

```html
<script>
  const initialState = {{ initial_state | tojson }};
</script>
```

`initial_state` data must be validated plain data; do not use `tojson` as a substitute for access control. Pay attention to the difference between inserting data into a script body versus an **HTML attribute**, where quoting and escaping rules may differ.

If architecture permits, prefer **not using inline scripts for untrusted data**, instead returning JSON from an API and fetching it via fixed JavaScript code.

### 7.5. Do not disable autoescape indiscriminately

Jinja2 has the `safe` filter, Nunjucks has an equivalent mechanism, and Handlebars has triple braces or `SafeString`. These features are for when **the application intentionally outputs controlled/sanitized HTML**, not to avoid display issues when input contains angle brackets.

If a product genuinely allows rich HTML text from users, use an HTML sanitizer suited to the threat model, in the right context, alongside a tag/attribute/URL allowlist policy. **Do not mark every string from the database as safe merely because it was stored previously.**


## 8. Validation and view models before binding

Named variable binding **does not automatically validate data types, permissions, or object validity**. Passed values may be strings, numbers, arrays, or objects with sensitive attributes. Applications must build a **view model** from validated and authorized data.

### 8.1. TypeScript with fixed schemas and DTOs

Suppose a receipt preview API only accepts `invoiceId` and `locale`. The backend fetches the invoice, checks permissions, and builds template variables.

```ts
import { z } from "zod";

const PreviewRequest = z.object({
  invoiceId: z.string().uuid(),
  locale: z.enum(["vi", "en"]).default("vi"),
}).strict();

type AuthContext = {
  tenantId: string;
  userId: string;
};

type Invoice = {
  id: string;
  tenantId: string;
  customerName: string;
  code: string;
  totalCents: number;
};

// Service must verify object-level authorization.
declare function getAuthorizedInvoice(
  invoiceId: string,
  auth: AuthContext
): Promise<Invoice>;

async function prepareReceipt(rawBody: unknown, auth: AuthContext) {
  const request = PreviewRequest.parse(rawBody);
  const invoice = await getAuthorizedInvoice(request.invoiceId, auth);

  if (invoice.tenantId !== auth.tenantId) {
    throw new Error("Invoice is not accessible");
  }

  const totalText = new Intl.NumberFormat(request.locale).format(
    invoice.totalCents
  );

  // Pass only fields permitted to be displayed.
  return {
    invoice_code: invoice.code,
    customer_name: invoice.customerName,
    total_text: totalText,
  };
}
```

Then:

```js
const viewModel = await prepareReceipt(req.body, auth);
const html = env.render("receipt.html", viewModel);
```

`getAuthorizedInvoice` must genuinely check invoice access permissions, not merely load by ID. `Intl.NumberFormat` here illustrates formatting; financial systems must define currency units and handle numeric precision per business rules.

**Security property:** the client cannot choose the template, variable names, or raw context object; `customer_name` is string data rendered/escaped according to the template file's HTML context.

### 8.2. Do not pass raw input wholesale

```js
// DO NOT: allow client-created arbitrary variables in context.
env.render("receipt.html", {
  ...req.body,
  currentUser: req.user,
  database,
});
```

This pattern increases risk:

- Out-of-contract fields can collide with special variable names used by templates/helpers.
- Context may leak credentials, tokens, or sensitive attributes of `req.user`.
- `database` and service objects carry **capabilities** that do not belong in the view layer.
- Merging nested objects from input can introduce prototype pollution or getter/side-effect issues, depending on handling and libraries.

Construct a **plain DTO** with fixed keys after validation and authorization. There is no need to pass an entire repository/service into a template for the template to query data itself.

## 9. Template context is data, not a privileged API store

Not every engine limits templates to scalar strings. Some allow property access, calling helpers, filters, or extensions. Passing **overprivileged objects** into context enables a template change or untrusted template source to reach unneeded capabilities.

| Value passed to context | Risk | Appropriate approach |
|---|---|---|
| Whole `req` / session | Headers, tokens, and request data exposed | Pass only fields permitted for display |
| Database connection/repository | Template/helper may query or modify data | Query beforehand in service and build DTO |
| Functions with side effects | Template may invoke out-of-policy actions | Reviewed static helpers, tight permissions |
| Objects with complex getters | Property access may trigger side effects | Materialize scalar DTO before rendering |
| `process.env`, secrets | Exposes keys, tokens, or internal config | Exclude from context |
| Entities with many fields | Future templates may display unauthorized fields | Minimal projection/DTO |

If a template needs to display a "permitted to download PDF" notice, the backend should precompute a `can_download` boolean after checking permissions. **Do not pass an entire service capable of performing data downloads** for the template to call itself.

## 10. Dynamic template names are also a structural choice

An API may let clients pick receipt types `invoice`, `receipt`, or `summary`. However, template filenames are **render structure** controlled by the system, not scalar data.

```python
# DO NOT: raw template name from request.
template = env.get_template(request.args["template"])
html = template.render(customer_name=name)
```

Actual behavior depends on the loader/configuration; the issue is letting clients choose templates outside product requirements, potentially even unauthorized internal template files.

Map from an enum to fixed filenames:

```python
TEMPLATES = {
    "invoice": "invoice.html",
    "receipt": "receipt.html",
    "summary": "summary.html",
}

def render_document(kind: str, context: dict) -> str:
    if kind not in TEMPLATES:
        raise ValueError("Unsupported template type")

    return env.get_template(TEMPLATES[kind]).render(**context)
```

`kind` must be validated and checked for corresponding permissions. Apply similar allowlists to **layouts, includes, imports, partials, macros, or email template IDs** when client-selectable. Do not construct raw template paths by concatenating `kind` into a path.

**Dynamic variable names** also require a contract. If an API lets callers pass an object with arbitrary keys as context, those keys can overwrite variables expected by templates or helpers. Support only a defined field registry and explicit data types.

## 11. Double render: safe data on the first pass becomes source on the next

A common trap is rendering a trusted template and then **re-rendering the result** as a new template source.

```python
first = env.get_template("message.html").render(
    message=user_message
)

# UNSAFE: result containing user text is parsed as source.
second = env.from_string(first).render(
    current_user=current_user,
    internal_config=internal_config,
)
```

On the first pass, `user_message` is bound as data. On the second pass, all of `first` is fed into the template parser. If the data contains expression/template directive syntax, it can be re-interpreted as **template code**, creating **second-stage SSTI**.

How to handle:

- Render only **once** with a trusted template source.
- Use **developer-defined** layouts/includes/macros instead of compiling rendered HTML afterward.
- If multiple parts must be combined, keep components as **data** and use proper rendering/composition APIs, without turning user-entered text into template source.
- Do not let a post-processing step call `renderString` or `from_string` on output containing untrusted data.

**Note:** HTML output encoding on the first pass does not stop the template parser on the second pass. HTML and template expressions are **two different languages**.

## 12. Saved templates and second-order template injection

A user may store text, "saved searches," email bodies, or CMS content in the database. If a worker later reads it back and compiles it as a template, injection can occur **after the time of input entry**.

```python
# UNSAFE if record.template_text is written by a user/partner
# yet executed with sensitive backend privileges and context.
record = saved_templates.get(template_id)
template = env.from_string(record.template_text)

html = template.render(
    internal_user=current_user,
    report=report,
)
```

Stored data retains an **untrusted origin** when passed into a new sink. This is **second-order template injection**.

### Two feature models to distinguish

**A. Users only configure content:** allowing choice of layout, greeting text, and display fields; template source is released by the application. Data like:

```json
{
  "layout": "compact",
  "title": "November Invoice",
  "greeting": "Hello {{ customer_name }}"
}
```

If `greeting` is a string literal, the engine must display it as text, **without re-interpreting syntax**. If placeholders are genuinely supported inside user-written text, use a **very narrow** parser/grammar with an allowed placeholder list and substitute values as text, without compiling the entire string into a powerful template language.

**B. Users genuinely write template source:** this is a programming/dynamic execution feature. It requires authorization policies, capability limits, resource limits, and dedicated isolation. Do not run user templates inside a process holding DB credentials/secrets or a context rich with privileged objects.

Both models require **re-validating stored data against the current schema** and checking owner/tenant permissions at runtime. Do not assume a permission valid when saving the template remains valid when a worker renders it later.


## 13. When user-written templates are needed: bounded sandboxing

Some products let users design emails or reports with a real template language. In that case, **one cannot simply bind variables** and treat untrusted template source as safe. The template itself can contain expressions, helpers, and executable directives.

### 13.1. Restricting the template language

For user-authored templates, prefer:

- Allowing only a **defined set of placeholders**, e.g., `customer_name`, `invoice_code`, `total_text`.
- If conditional logic is needed, support only a small DSL with simple boolean conditions; avoid arbitrary method calls, module imports, or file reads.
- Do not supply functions with side effects, DB connections, HTTP clients, sessions, or secrets to the render context.
- Limit source length, placeholder count, include/loop depth, execution time, and output size.
- Permit only approved partials/helpers, disallowing arbitrary filesystem paths or URLs.
- Fix the data and fields that template authors are allowed to see.

If choosing an engine's sandbox (such as restrictions on attribute/method access in the template environment), understand **the exact protection scope and version**. A template-language-level sandbox can help restrict expressions, yet **does not replace an OS boundary** if the threat model involves intentionally malicious code.

### 13.2. Do not view Jinja2 sandbox as a panacea

Jinja2 has `SandboxedEnvironment` to control certain operations and attribute accesses in templates. This is useful for some scenarios, but one must not infer "enabling the sandbox lets any template from the internet run in the same process with secrets."

Remaining limits to evaluate:

- Overly complex templates can consume CPU/RAM or generate massive outputs.
- Extensions, filters, globals, and application-provided objects can expose unintended capabilities.
- Behavior and security patches depend on the **engine version**.
- Templates can still operate on unauthorized data if the backend provides an overly broad view model.
- An include/import feature or external resource resolver can change the access surface.

If letting users **write arbitrary template code**, consider a dedicated service/worker with a least-privilege identity, filesystem/network limits, CPU/RAM/time caps, output quotas, and no backend secrets.

### 13.3. Managing jobs and permissions

Even when template source is approved, rendering can send emails, generate PDFs, or issue reports. **Action permissions** must be checked independently of the template:

- Who can create/edit templates?
- Who can run templates against customer data?
- Is the template permitted to use another tenant's data?
- Who can view the output and to which email addresses can it be sent?
- When an owner's permissions are revoked, are old scheduled jobs still permitted to run?

A template without SSTI can still cause **data exposure** if given the wrong view model or if output is distributed to the wrong recipient.

## 14. Designing a secure end-to-end rendering flow

Suppose a service `POST /api/receipts/preview` is used to generate a receipt preview.

### 14.1. Request contract

```json
{
  "invoiceId": "8f8a4fdc-12d9-46af-a8f7-08cb8dc43709",
  "templateKind": "compact",
  "locale": "vi"
}
```

Backend design:

1. **Authentication:** verify active session/token and tenant.
2. **Validation:** `invoiceId` is UUID, `templateKind` ∈ {`compact`, `detailed`}, `locale` ∈ {`vi`, `en`}; reject fields outside the schema.
3. **Object authorization:** look up invoice by `id` and verified scope/permissions.
4. **Projection:** extract only fields needed for rendering, excluding tokens, internal notes, or out-of-scope data.
5. **Template selection:** map `templateKind` to a trusted filename from an allowlist.
6. **Named binding:** build a DTO with fixed keys; pass into render context.
7. **Contextual escaping:** engine configured with HTML autoescape; handle URL/JS contexts under separate policies, without indiscriminate raw/safe flags.
8. **Output control:** bound time and HTML/PDF size, log minimally, authorize storing/viewing the preview.
9. **No double render:** do not pass output back through a template parser or command interpreter.

### 14.2. Architecture diagram

```mermaid
flowchart TD
    A["POST preview: invoiceId, templateKind"] --> B["Validate schema"]
    B --> C["Authn + invoice/tenant authorization"]
    C --> D["Fetch minimal fields and build DTO"]
    D --> E["Select template from allowlist"]
    E --> F["Render once with named context"]
    F --> G["Escape per HTML/URL/JS context"]
    G --> H["Check output, quota, and response authorization"]
    X["Client-controlled template source"] -.-> Y["Do not pass to compile/render"]
```

### 14.3. Combined Python Jinja2 pattern

```python
ALLOWED_TEMPLATES = {
    "compact": "receipt_compact.html",
    "detailed": "receipt_detailed.html",
}

def render_receipt(kind: str, verified_invoice: dict) -> str:
    if kind not in ALLOWED_TEMPLATES:
        raise ValueError("Unsupported template")

    # verified_invoice must be read and authorized by the service.
    data = {
        "customer_name": verified_invoice["customer_name"],
        "invoice_code": verified_invoice["code"],
        "total_text": verified_invoice["total_text"],
    }

    template = env.get_template(ALLOWED_TEMPLATES[kind])
    return template.render(**data)
```

The pattern above only illustrates the rendering layer, excluding authentication, authorization, size limits, or transport. **The key point is that every template filename and context key is determined by the server.** User data resides only in the bound values.

## 15. Named variable binding testing matrix

Testing must not merely check that HTML "looks right," but prove **template source and capabilities do not change** when the sender alters data.

| Case | Input or situation | Expectation |
|---|---|---|
| Normal value | `customer_name = "Mai"` | Renders value properly inside fixed placeholder. |
| Template-like syntax | `"{{ 7 * 7 }}"` | Output as text, not evaluated to arithmetic result. |
| Directive-like text | String resembling engine block/if | Treated as data, does not alter template tree. |
| Quotes/Unicode | `O'Neil`, `Đặng`, emoji | Displayed per policy, no parser error. |
| HTML markup | String containing HTML tags | Escaped in text nodes, does not create unintended elements. |
| HTML attribute | Data containing quote characters | Properly escaped and kept inside quoted attribute. |
| Disallowed URL | URL scheme/host outside allowlist | Rejected or not used as action link. |
| Inline JavaScript | String with special JS/HTML characters | JSON serialization/JS-safe rendering, no raw text concatenation. |
| Raw/safe flag | User content entering triple braces or `safe` | Detected and removed in fields disallowing raw HTML. |
| Template from request | Body contains `templateSource` | Not passed to `from_string`/`compile`. |
| Unknown template name | `templateKind` outside enum | Rejected; arbitrary template files not loaded. |
| Unexpected context object | Extra fields/`database`/method objects | Absent from view model. |
| Missing variable | Template requires key not supplied | Controlled error, no secrets/stack trace leaked to client. |
| Double render | Output fed into template parser a second time | Path forbidden; data never returns to source. |
| Saved content | CMS record with engine delimiters | Bound as text, not self-executing after DB read. |
| Partial/include | Client tries choosing arbitrary partial | Partial name from allowlist or server-owned template. |
| Cross-tenant | User A knows invoice B | Unauthorized data not fetched/rendered. |
| Revoked permission | Saved job runs after owner loses permission | Worker re-checks permission and rejects if invalid. |
| Heavy loop template | Source with many loops/recursion | Depth, time, RAM/output bounded per threat model. |
| Oversized output | Very large string/array | Input/output quotas and rate limits engage. |
| Downstream output | HTML sent to PDF/email/AI | Passes only through safe sinks, not recompiled as another source. |

### 15.1. Unit test for binding invariants

```python
from jinja2 import Environment, select_autoescape

env_test = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

# Static template source controlled by the test author.
template = env_test.from_string("<p>{{ name }}</p>")

assert template.render(name="Mai") == "<p>Mai</p>"
assert template.render(name="{{ 7 * 7 }}") == "<p>{{ 7 * 7 }}</p>"
assert template.render(name="<b>Mai</b>") == "<p>&lt;b&gt;Mai&lt;/b&gt;</p>"
```

This test verifies three aspects:

- Named value is placed into the placeholder.
- Jinja2-like delimiters **are not re-parsed** from the string value.
- HTML text is escaped when autoescape is enabled.

It **does not prove every HTML/JS/URL context is safe**, nor does it test permissions, file loaders, or scenarios where helpers recompile text.

### 15.2. Integration testing along real paths

1. Send requests through the real HTTP parser, testing wrong types, extra fields, large bodies, and duplicate keys.
2. Instrument template selection paths: filenames must belong to allowlist; user text never enters `from_string`, `renderString`, or `compile` as source.
3. Test full HTML responses with quotes, tags, Unicode characters, and template-syntax-like values.
4. Inspect attribute, URL, script/JSON, rich-text positions, and raw/safe filters in real templates.
5. Test users with and without access to invoices/tenants, including when knowing another resource ID.
6. For previously saved CMS/jobs, change owner permissions, update schemas, and verify workers **re-validate** at runtime.
7. Monitor output size, latency, and side effects like sent emails or generated PDFs; check state on mid-flight errors.
8. Do not write session tokens, secrets, sensitive template content, or entire contexts to production logs merely for debugging.

**Do not rely solely on status codes.** A service can return an error yet have already sent an email, written a file, or leaked info via logs beforehand; check side effects and actual data.

## 16. Practice scenario: personalized email

A system generating welcome emails has the code:

```python
def send_welcome(request):
    name = request.json["name"]
    source = "<h1>Hello " + name + "</h1>"
    html = env.from_string(source).render(
        current_user=current_user,
        account_service=account_service,
    )
    send_email(html)
```

**Questions:**

1. At what point does `name` transition from data to template source?
2. Why does passing `current_user` and `account_service` into context increase risk?
3. Does enabling autoescape eliminate all SSTI risks?
4. Rewrite using a fixed template file and named variable binding.
5. If `name` contains `{{ 7 * 7 }}`, what is the expected result?
6. If `name` contains HTML tags, what mechanism ensures it is displayed as text?
7. If marketing wants to add an email layout, how should the client select it?
8. If users can save an "email body" in the DB and a worker sends it later, what must be done to prevent second-order SSTI?
9. If the output contains a profile link, is HTML escaping alone sufficient to protect the URL?

**Solution hint:** backend parses/validates `name` as a string and bounds length, verifies sender permissions; selects `welcome.html` from a template registry; renders `template.render(customer_name=name)` with HTML autoescape enabled. Do not put service objects or secrets into context. Data `{{ 7 * 7 }}` must display as text, not evaluate to a number. Links are built from server routes with URL scheme/host checks. If content is stored, keep it as data and do not call `from_string` on that text; re-check permissions when the job executes.

## 17. Code review checklist

- [ ] Template source resides in files/bundles controlled by developers or a trusted release process.
- [ ] External input is not concatenated into template source before `compile`, `from_string`, `renderString`, or equivalent APIs.
- [ ] Data is **bound by name** into a fixed template's context, not rendered/recompiled a second time.
- [ ] Runtime validation verifies input type, length, enum, and structure.
- [ ] View model is a DTO with minimal keys/fields, without spreading raw requests or sensitive entities.
- [ ] DB connections, services, filesystem/network APIs, sessions, or secrets are not passed into template context.
- [ ] Template IDs, layouts, partials/includes/macros are selected from allowlists with required permissions.
- [ ] Autoescape is enabled/configured for HTML/XML; tested on the actual engine version.
- [ ] HTML text, attribute, URL, JavaScript, CSS, and rich-text contexts have separate encodings/policies.
- [ ] Raw/safe/triple braces are not used for untrusted strings; rich HTML is sanitized if present.
- [ ] Named binding is not used as an excuse to skip object/tenant authorization.
- [ ] Saved content/templates are re-validated at runtime; they do not become trusted source merely by residing in the DB.
- [ ] If users are genuinely permitted to write template source, capability policies, sandbox/isolation, and quotas are in place.
- [ ] Limits exist for input/output, time, memory, loops, and email/job dispatch rates when needed.
- [ ] Tested values containing template syntax, HTML/JS special chars, dangerous URLs, Unicode, extra fields, and double rendering.
- [ ] Tested cross-tenant access, revoked permissions, output/error logs, and side effects when rendering fails.
- [ ] When template output goes to SQL/NoSQL, shell, LDAP, PDF, HTML, or AI tools, protection continues **according to the destination context**.

## Key takeaways

**Named variable binding keeps external values in the role of data, while template source is controlled by the application.** Choose released templates, bind view models with fixed keys, and avoid compiling/re-rendering user-supplied text. This is the primary defense against **server-side template injection** in standard rendering features. At the same time, **SSTI and XSS are two independent risks**: contextual autoescape/output encoding for HTML, attribute, URL, or JavaScript contexts is needed alongside validation, authorization, and resource limits. If the product allows user-authored templates, dedicated capability and isolation policies must be enforced, without treating variable binding or an in-engine sandbox alone as sufficient for granting arbitrary execution privileges.
