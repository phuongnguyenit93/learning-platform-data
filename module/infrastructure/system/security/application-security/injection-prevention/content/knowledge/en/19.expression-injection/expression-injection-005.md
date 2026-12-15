# Template expression: controlling expressions in templates to prevent Expression Injection

> **Chapter:** Expression injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Topic:** Template expression — expressions in template engines, keeping external data in the role of data rather than expression source, and controlling privileges during render/evaluation.

## Learning Objectives

After this lesson, you will be able to:

1. Explain **template expressions**, distinguishing expression syntax, values, and the context evaluated by the engine.
2. Recognize **expression injection** and **server-side template injection (SSTI)** when untrusted input is placed into template/expression sources.
3. Write correct code with Python **Jinja2**, Java **Thymeleaf + SpEL**, and JavaScript **Handlebars**, relying on fixed templates and named variables.
4. Distinguish expression evaluation from data display, and recognize risks from objects, helpers, methods, beans, and extension functions.
5. Avoid **double evaluation**, preprocessing, client-chosen expression strings, and expression configs stored for later execution.
6. Design field/operation selection via schemas, enums, allowlists, or a DSL with a bounded AST.
7. Combine **context-aware output encoding**, object-level authorization, quotas, and end-to-end testing.
8. Understand why a template/expression engine's sandbox is not inherently equivalent to a security sandbox for running user code.

## 1. What is a template expression?

A template is a blueprint that generates HTML, emails, or documents from **fixed structure** and **data**. An expression is a syntactic construct used by the engine to access variables, compute values, execute conditionals, or invoke configured helpers.

Jinja2 example:

```html
<h1>Hello {{ customer_name }}</h1>
<p>Invoice code: {{ invoice.code }}</p>
<p>Status: {{ invoice.status_text }}</p>
```

Here `{{ customer_name }}` is a template expression. It is not merely semantic-free string search-and-replace: the engine parses variable names and can access properties in the context.

A Thymeleaf template in a Spring application:

```html
<h1 th:text="${customer.displayName}">Customer</h1>
<span th:text="${invoice.totalText}">Total</span>
```

Thymeleaf's native syntax here uses a dollar sign and curly braces (`${...}`); in a Spring-integrated environment, the corresponding expressions may be processed by **Spring Expression Language (SpEL)**. In other Thymeleaf configurations, the engine may use OGNL; SpEL and OGNL should not be assumed to share identical syntax or capabilities.

### Distinct boundaries

| Component | Example | Appropriate control |
|---|---|---|
| Template source | `<p>{{ name }}</p>` | Shipped by the application, never taken raw from the client. |
| Expression syntax | `{{ name }}`, `${profile.name}` | Decided by developer or restricted DSL. |
| Variable/property names | `name`, `profile.name` | Fixed/allowlisted names in view model. |
| Data values | `"Mai"`, `"{{ 7 * 7 }}"` | May be client-supplied; must remain data. |
| Evaluator context | Objects, maps, helpers, beans, functions | Provide only necessary capabilities. |
| Output | Rendered HTML/email/JSON | Encode appropriately for sink and check permissions. |

**Key invariant:** when the value of `name` changes, only the **displayed value** changes; the template structure and expressions parsed by the engine must never change.

## 2. Mechanism of expression injection

A typical application lets users enter a customer name. When using a template with fixed variable names:

```python
template = env.get_template("welcome.html")
html = template.render(customer_name=raw_customer_name)
```

`raw_customer_name` is passed as a value, **not compiled into template source**.

Conversely, if the programmer concatenates input into the template source:

```python
# UNSAFE: data participates in constructing template source.
source = "<h1>Hello " + raw_customer_name + "</h1>"
html = env.from_string(source).render()
```

Now the engine is asked to parse client-originated text as template syntax. A string resembling a Jinja expression can be evaluated instead of displayed as data.

### Illustrating the boundary

```text
Entered value:      {{ 7 * 7 }}
Bound as string:    {{ 7 * 7 }}  (purely text)
Compiled as source: engine may evaluate to 49
```

This is a conceptual test used in authorized environments; actual behavior depends on engine, version, configuration, and expression language. Do not infer that an illustrative payload behaves identically across every engine.

### Data flow model

```mermaid
flowchart TD
    A["Client / file / DB / webhook"] --> B["Parse + validation"]
    B --> C{"Where is data used?"}
    C -->|Compile expression/template source| D["Expression parser"]
    D --> E["May invoke helpers, methods, access objects"]
    E --> F["Risk of data exposure/side effects/DoS"]
    C -->|Bind as value| G["Server-owned fixed template"]
    G --> H["Render + contextual encoding"]
    H --> I["Return only authorized data"]
```

**The flaw is not the existence of expressions in templates.** The flaw is letting an untrusted source dictate **the executed expression syntax** or granting capabilities beyond display needs.

## 3. How do Expression injection, SSTI, and XSS differ?

| Issue type | Affected interpreter | Primary defense |
|---|---|---|
| Expression injection | SpEL, OGNL, Jinja expression, EL, MVEL, or rule engine | Do not evaluate raw input; fixed expressions/bounded AST. |
| SSTI | Server-side template parser/evaluator | Trusted template source, data binding, restricted context. |
| Code injection | Interpreter/compiler running source code | Do not run input through `eval`/`exec`; isolate if required. |
| XSS | Browser HTML/DOM/JavaScript | Contextual output encoding, avoid raw HTML and event handlers. |
| SQL/NoSQL injection | Query text/object/operator | Parameterization and controlled query structure. |
| Prompt injection | External content treated by AI as instructions | Separate data/instructions, tool/action authorization. |

**SSTI can originate from expression injection**, yet the two terms are not strictly synonymous: expression engines also run outside templates. A properly bound expression in a fixed template may avoid SSTI while its output can still cause **XSS if inserted into HTML improperly**.

HTML escaping addresses how the **browser** interprets output; it does not prevent a backend expression engine from evaluating untrusted source earlier.

## 4. Dangerous paths to recognize

| Scenario | Anti-pattern | Review point |
|---|---|---|
| Compiling template strings | `env.from_string(req.body.template)` | Client decides template source. |
| Parsing SpEL from request | `parser.parseExpression(rawExpression)` | Data becomes expression source. |
| Concatenating expressions | `"name == '" + input + "'"` | Input can break literals/alter comparisons. |
| Arbitrary field selection | `getattr(object, requestedField)` | Reads properties outside allowlist. |
| Dynamic helper/method choice | `invoke(service, requestedMethod)` | May invoke sensitive actions. |
| Template name/include | `get_template(req.query.name)` | May select unauthorized internal templates. |
| Second render | `from_string(renderedHtml)` | Pass-1 value becomes pass-2 source. |
| Saved expression | `parseExpression(storedRule)` | Second-order injection from saved config. |

Do not label every fixed expression dangerous. For example, `{{ total_text }}` in a trusted template supplied with a plain string is standard practice. The risk lies in **turning input into executable grammar**.

## 5. Jinja2: keep expressions inside template files

### 5.1. Environment for HTML

```python
from jinja2 import Environment, FileSystemLoader
from jinja2 import StrictUndefined, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/app/templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_profile(display_name: str, role_label: str) -> str:
    if not isinstance(display_name, str) or len(display_name) > 120:
        raise ValueError("Invalid display name")

    template = env.get_template("profile.html")
    return template.render(
        display_name=display_name,
        role_label=role_label,
    )
```

Application-owned `profile.html` file:

```html
<h1>{{ display_name }}</h1>
<p>Role: {{ role_label }}</p>
```

`display_name` is **data**; `role_label` should be computed on the backend from verified roles rather than trusting client-asserted labels.

- `StrictUndefined` helps detect missing variables; it **is not a sandbox**.
- `autoescape` encodes standard HTML output, not controlling template source or authorization.
- `FileSystemLoader` does not make the directory safe if attackers have write access to template files.
- Supply only a **minimal view model**; never pass DB connections, request sessions, or secrets into the context.

### 5.2. Expression-like data remains data

```python
template = env.from_string("<p>{{ name }}</p>")  # fixed source
assert template.render(name="{{ 7 * 7 }}") == "<p>{{ 7 * 7 }}</p>"
```

When the source is fixed, string values are not re-parsed as expressions. This is a useful invariant for unit tests.

### 5.3. Do not pass powerful objects into the context

```python
# AVOID: view layer granted broad capabilities.
template.render(
    database=db_session,
    request=request,
    tokens=service_tokens,
    user=current_user,
)
```

Some engines permit property access, filters, function calls, or helpers. If template source is altered or contains unintended expressions, a capability-rich context amplifies impact.

Replace with a plain DTO:

```python
template.render(
    display_name=allowed_user.display_name,
    role_label=verified_role_label,
    can_download=authorized_can_download,
)
```

The DTO should hold selected scalars/lists; complex getters or proxies can still trigger side effects when templates read properties. Data queries and permission checks should occur prior to rendering.

## 6. Thymeleaf: template structure and expression language

Thymeleaf offers several standard expression types:

| Syntax | Common role |
|---|---|
| `${...}` | Variable expression to read model/context. |
| `*{...}` | Selection expression on selected object. |
| `#{...}` | Message/i18n expression. |
| `@{...}` | Link URL expression. |
| `~{...}` | Fragment expression. |

With Thymeleaf/Spring, certain variable expressions are processed via **SpEL**. In Thymeleaf configurations without Spring integration, the evaluator may use **OGNL**. Engines/versions differ in syntax, capabilities, and security restrictions; inspect the deployed runtime rather than assuming equal privileges across all expressions.

### 6.1. Using `th:text` with an authorized view model

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <h1 th:text="${profile.displayName}">Name</h1>
  <p th:text="${profile.roleLabel}">Role</p>
</body>
</html>
```

The backend builds a `ProfileView` containing only permitted fields, without letting submitters set expression contents. In typical usage, `th:text` outputs escaped text. By contrast, `th:utext` emits unescaped text and carries XSS risk with unsanitized input.

### 6.2. Mistake: parsing client-supplied SpEL

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ExpressionParser parser = new SpelExpressionParser();

// UNSAFE if rawExpression comes from request/saved config.
Object result = parser.parseExpression(rawExpression).getValue();
```

`parseExpression` turns a source string into an expression structure for evaluation. Another unsafe pattern is concatenating raw input into an expression string literal:

```java
String source = "name == '" + requestName + "'";
Object result = parser.parseExpression(source).getValue(context);
```

Risk depends on the evaluator, root object, method/type/bean resolvers, framework version, and how the result is used. Even if expressions are restricted, there is no reason to accept an **arbitrary expression language** when the API only needs to compare a name.

### 6.3. When an evaluator is genuinely needed, keep source fixed

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

final class ProfileView {
    private final String displayName;
    private final String roleLabel;

    ProfileView(String displayName, String roleLabel) {
        this.displayName = displayName;
        this.roleLabel = roleLabel;
    }

    public String getDisplayName() { return displayName; }
    public String getRoleLabel() { return roleLabel; }
}

public final class ProfileExpressions {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    // Application-defined expression source.
    private static final Expression NAME =
        PARSER.parseExpression("displayName");

    public static String name(ProfileView profile) {
        var ctx = SimpleEvaluationContext
            .forReadOnlyDataBinding()
            .build();

        return NAME.getValue(ctx, profile, String.class);
    }
}
```

`SimpleEvaluationContext` supports a binding-oriented subset of SpEL, restricting many powerful features of `StandardEvaluationContext`, yet **it does not turn an untrusted expression source into a safe one**. Avoid root objects with side-effecting methods/getters and do not enable unneeded capabilities.

**Simpler alternative if only one field is needed:** call `profile.getDisplayName()` directly without an expression engine.

## 7. Handlebars: helpers are also a capability

Fixed template:

```html
<h2>{{ displayName }}</h2>
<p>{{ statusText }}</p>
```

JavaScript:

```js
import Handlebars from "handlebars";

const source = "<h2>{{ displayName }}</h2>";
const template = Handlebars.compile(source); // trusted source

const html = template({ displayName: rawName });
```

In standard usage, `{{ value }}` is HTML-escaped by Handlebars; `{{{ value }}}` or helpers returning `SafeString` bypass escaping and can cause XSS.

Helpers are server-registered functions:

```js
Handlebars.registerHelper("formatMoney", (value) => {
  return Number(value).toLocaleString("vi-VN");
});
```

Do not let clients select arbitrary methods/helpers, do not write helpers that call `eval` on arguments, and do not pass raw requests, database connections, or secrets into the context.

```js
// UNSAFE if template source is client-controlled.
const t = Handlebars.compile(req.body.templateSource);
const output = t({ currentUser, services });
```

Handlebars, Jinja2, and Thymeleaf differ in capabilities/syntax; do not treat one engine's limits as proof that **any user-authored template** can safely run on the backend with sensitive data.

## 8. Double evaluation and expression preprocessing

Data can travel through multiple stages. Binding data properly in a first step **does not guarantee** a subsequent step will keep treating it as data.

### 8.1. Second render: text becomes source

```python
# Pass 1: user_message is a value, not source.
first = env.get_template("message.html").render(
    message=user_message
)

# UNSAFE: output containing user text becomes source in pass 2.
second = env.from_string(first).render(
    current_user=current_user,
    internal_config=internal_config,
)
```

Suppose `message.html` has `<p>{{ message }}</p>`. During the first render, delimiters inside `user_message` are just text. Yet if code feeds the **entire output** into `from_string`, the engine re-parses expressions embedded in the data and can evaluate them.

Mitigations:

1. Render **once** with fixed template sources.
2. For multi-tier layouts, use **developer-controlled** includes/layouts/macros rather than re-compiling output.
3. If users must edit strings with placeholders, use a **restricted placeholder language** rather than the full template language.
4. Never call `renderString` or another expression parser on already rendered text.
5. Add tests verifying engine-syntax-like input still appears as data across the full pipeline.

### 8.2. Preprocessing in certain template engines

Some engines support syntax or features for **expression preprocessing**, generating a new expression from the result of a prior evaluation. Thymeleaf includes an expression preprocessing mechanism with distinct syntax in certain contexts/versions; if untrusted data serves as part of the **subsequent expression source**, injection risk arises.

Conceptual example **independent of any specific exploit payload**:

```text
Step 1: read a configuration string from an external source
Step 2: concatenate that string into a new expression
Step 3: parser/evaluator evaluates the new expression with backend privileges
```

The danger does not depend on a function name. Whenever code does **evaluate → build expression string → evaluate again**, data in the middle can switch roles into syntax.

For trusted template sources, use static variable/property references; never use client values to build part of a new expression via preprocessing or string concatenation.

### 8.3. HTML escaping does not prevent double evaluation

A string already encoded for an HTML text node can still contain characters meaningful to a template expression parser. HTML output encoding protects the **browser**; it does not make a string safe if passed into **template source** afterward.

Similarly, Base64 encoding or saving data in a database does not authorize running `parseExpression`. Every time data enters a new interpreter, check the **target context** again.

## 9. Field, helper, and method names are structure, not scalar data

Suppose an API allows looking up by `email` or `username`. A hasty design might take the property name from the request and concatenate it into an expression.

```java
// UNSAFE: client-chosen field becomes expression source.
String source = "profile." + requestedField;
Object result = parser.parseExpression(source)
                      .getValue(context, profile);
```

Even if the backend binds other values properly, `requestedField` can still control property/expression traversal. Depending on language and concatenation, this can be **expression injection** or **information exposure from improper field selection**.

### 9.1. Choosing among fixed operations

```java
enum LookupField { EMAIL, USERNAME }

String readField(ProfileDTO profile, LookupField field) {
    return switch (field) {
        case EMAIL -> profile.getEmail();
        case USERNAME -> profile.getUsername();
    };
}
```

Or if an expression engine is genuinely needed, select among **Expressions compiled from constants**:

```java
import java.util.Map;
import org.springframework.expression.Expression;

Map<LookupField, Expression> allowed = Map.of(
    LookupField.EMAIL, parser.parseExpression("email"),
    LookupField.USERNAME, parser.parseExpression("username")
);

Expression expression = allowed.get(validatedField);
String value = expression.getValue(context, profile, String.class);
```

This keeps **expression source** defined by server code. `validatedField` is an enum parsed from the request; expressions are never taken from raw field names.

### 9.2. Do not use client method names for reflection

```java
// AVOID: method name controlled by caller.
Method method = service.getClass().getMethod(requestedMethod);
return method.invoke(service);
```

The issue is not solely parser injection. The caller is selecting **service behavior**. If invoking a set of operations is needed, use an enum/registry and **separate authorization per action**.

In Jinja/Handlebars, apply the same rule to allowed helper names, filters, macros, partials, and object properties. Never create a generic helper like "invoke any method by client-supplied name."

### 9.3. Dynamic template paths and fragments

```python
# AVOID: request decides which template/fragment to render.
template = env.get_template(request.args["template"])
html = template.render(**data)
```

Path traversal/loader resolution behavior depends on engine and config. Even if the loader prevents escaping the directory, selecting **any internal template** can bypass business permissions. Use an allowlist:

```python
TEMPLATES = {
    "receipt": "receipt.html",
    "summary": "summary.html",
}

def render_document(kind: str, view_model: dict) -> str:
    if kind not in TEMPLATES:
        raise ValueError("Unsupported template kind")

    return env.get_template(TEMPLATES[kind]).render(**view_model)
```

Never pass raw `request.args["template"]` to the loader, and never let clients specify arbitrary includes/imports/fragments.

## 10. When features genuinely need dynamic expressions: use a narrow DSL

An "order approval rule" feature may need conditions such as:

- Total amount at least 1,000,000 VND.
- Status equals `pending`.
- Order belongs to the current tenant.

That does not mean the product must accept **arbitrary SpEL, Jinja, or JavaScript expressions**. Design a **domain-specific language (DSL)** expressing intent without granting free-form property access or function calls.

### 10.1. Schema-backed JSON condition model

```json
{
  "type": "amount_at_least",
  "thresholdCents": 1000000
}
```

TypeScript example:

```ts
import { z } from "zod";

const Rule = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("amount_at_least"),
    thresholdCents: z.number().int().min(0).max(1_000_000_000),
  }).strict(),
  z.object({
    type: z.literal("status_is"),
    status: z.enum(["pending", "paid"]),
  }).strict(),
]);

type Order = {
  tenantId: string;
  totalCents: number;
  status: "pending" | "paid" | "cancelled";
};

function matchesRule(
  rawRule: unknown,
  order: Order,
  verifiedTenantId: string
): boolean {
  const rule = Rule.parse(rawRule);

  if (order.tenantId !== verifiedTenantId) {
    return false;
  }

  switch (rule.type) {
    case "amount_at_least":
      return order.totalCents >= rule.thresholdCents;
    case "status_is":
      return order.status === rule.status;
  }
}
```

This is a **business evaluator** with two predefined cases. No part takes raw text from the client and passes it to `parseExpression`, `eval`, or a template compiler.

The illustrative code excludes per-order authentication/permissions; `verifiedTenantId` must be established server-side, and real applications must also check read or evaluation permissions on orders per role/owner. For large datasets, consider translating JSON rules into **parameterized** database queries instead of loading all orders before filtering.

### 10.2. AST allowlist for custom-syntax expressions

If UX demands text-based expressions, define a small grammar and use a parser to build an **Abstract Syntax Tree (AST)**.

Permit, for example:

- Integer literals within bounds.
- Custom-defined comparison operators `==`, `>=`, `<=`.
- Exact variable names `totalCents`, `status`.
- AND/OR up to a fixed depth.

Disallow:

- Method calls, constructors, reflection, imports, arbitrary property traversal.
- Calling functions looked up by name on objects/services.
- Reading files, making HTTP requests, querying DBs, running shells.
- Unbounded loops/recursion or overly long expressions.

**An AST allowlist is safe only when the evaluator implements strictly the allowed node set**, rather than converting the AST back to source and calling `eval` or `SpEL.parseExpression` with broad privileges.

Also cap node count, depth, operation count, string length, and timeouts. An expression with zero I/O can still cause **DoS** if allowed to execute CPU- or memory-intensive operations.

### 10.3. Do not use a regex blacklist as an interpreter

Banning brackets or a few "dangerous" keywords is insufficient to constrain a complex expression language. Any extension, equivalent syntax, encoding, or auxiliary API can make blacklist rules inaccurate.

The foundational measure is **not accepting an entire expression language** when the product only needs a few business condition types.

## 11. When user-written templates are required: capabilities and sandboxes

Some products genuinely let customers write custom templates/emails with if/loop/helpers—a form of **restricted programming**. In that case, merely binding data into templates **does not solve** the risk of user-created template sources.

Determine:

- Who may write/edit templates? Is review/approval required?
- Which objects/fields may the template view?
- Which helpers/filters/extensions may be called?
- Can it include/import resources or make network calls?
- Can templates loop infinitely, generate huge output, or exceed resource limits?
- Who is allowed to run templates over another user/tenant's data?
- To which emails/recipients is output delivered?

### 11.1. Engine sandboxes have limits

Jinja2 provides `SandboxedEnvironment` to control certain operations/attributes. Spring SpEL has `SimpleEvaluationContext` with a narrowed feature set. These mechanisms **have distinct protection scopes** and do not automatically become complete sandboxes against intentionally malicious programs.

Do not interpret "enable sandbox" as permitting arbitrary internet expressions/templates to run inside a process holding DB credentials and signing keys. Separately review:

- Engine version and security patches.
- Granted globals, helpers, objects, and methods.
- Expression complexity, loop counts, output/CPU/RAM.
- Template loaders/includes/imports, file or remote resource access.
- Whether rendering causes side effects or external tasks like sending emails/PDFs.

### 11.2. When the threat model is adversarial code

If the template language allows sufficiently powerful behavior or user-authored logic genuinely runs like code, consider an **isolated worker** with:

| Boundary | Policy |
|---|---|
| Process/OS identity | Least-privilege user, separate from main process. |
| File access | Only job data; never mount secrets or backend source. |
| Network | Disabled by default, or egress allowlist if needed. |
| Environment | No database credentials, signing keys, or out-of-scope tokens. |
| Resources | Timeout, CPU/RAM/disk/process/output quotas. |
| Concurrency | Queue/rate limits per user/tenant. |
| Output | Validate size, format, side effects, ownership before returning. |
| Lifecycle | Clean up temp files and workers; prevent cross-tenant data leaks. |

Containers are not inherently an absolute security boundary; mounts, users, capabilities, networking, and runtime configuration must be evaluated for **running untrusted code**.

**Simplifying design** always takes priority: if the product only needs to insert a few placeholders into emails, use a static placeholder registry instead of letting users write templates with arbitrary expressions.

## 12. Output encoding: safe expressions are not enough against XSS

Fixed expressions and proper variable binding only prevent **external data** from becoming **template source**. When rendering HTML, the browser still interprets output according to context.

### 12.1. HTML text nodes

```html
<p>{{ customer_name }}</p>
```

If Jinja2 HTML autoescaping is properly active, data like `<`, `>`, and `&` is represented safely as text. In Thymeleaf, `th:text` normally outputs escaped text; in Handlebars, `{{value}}` under standard rendering escapes HTML.

However, **do not rely on this if using the `safe` filter, `th:utext`, triple braces, or helpers returning raw HTML**.

### 12.2. Attribute values require quoting and policy

```html
<input value="{{ customer_name }}">
```

Wrap attribute values in quotes and apply proper escaping. Never construct attribute names from input, and never place external data inside event handlers such as `onclick` or equivalent expressions.

```html
<!-- AVOID: unquoted attribute value. -->
<input value={{ customer_name }}>
```

Output escaping must match **context**. Even when a string is HTML-escaped for a text node, it is not necessarily safe inside JavaScript, CSS, or URLs.

### 12.3. URLs: HTML escaping does not check schemes

```html
<a href="{{ profile_url }}">Profile</a>
```

An HTML-escaped URL can still point to an unintended host or use a disallowed scheme. The backend must:

- Construct internal paths from validated IDs whenever possible.
- Restrict schemes/hosts/paths by policy.
- Encode individual URL components per context.
- Escape the entire URL when placed inside an HTML attribute.
- Never rely on `profile_url` to decide permission to open external data.

### 12.4. Inline JavaScript requires separate serialization

```html
<!-- AVOID: HTML escaping does not equal JS string escaping. -->
<script>
  const name = "{{ customer_name }}";
</script>
```

In Jinja2, the `tojson` filter can be used per the template engine contract for serialization appropriate to **script context**:

```html
<script>
  const state = {{ public_initial_state | tojson }};
</script>
```

`public_initial_state` must be validated plain data containing no secrets; avoid confusing script body context with HTML attributes. Where architecture allows, fetch JSON via an API and populate the DOM with fixed JavaScript rather than embedding arbitrary data in inline scripts.

### 12.5. An expression can be syntactically safe yet dangerous in action

For instance, a template has a fixed expression rendering a server-generated `download_url` link. If the server issues a download URL for another tenant's document without checking permissions, a template free of injection **still leaks data**.

Separate two questions:

1. Can input become **expression syntax**?
2. Does the expression use or return **unauthorized data/actions**?

Both must hold for the flow to be safe.

## 13. Authorization and minimal view models

Suppose an application generates receipt emails. The client sends `invoiceId`, and the backend loads data and renders HTML.

### 13.1. Request contract

```json
{
  "invoiceId": "8f8a4fdc-12d9-46af-a8f7-08cb8dc43709",
  "layout": "compact"
}
```

`layout` is an allowed enum; `invoiceId` is a UUID, yet **a valid ID does not mean it belongs to the caller**.

### 13.2. Validation and DTO in TypeScript

```ts
import { z } from "zod";

const Request = z.object({
  invoiceId: z.string().uuid(),
  layout: z.enum(["compact", "detailed"]),
}).strict();

type Auth = { tenantId: string; userId: string };

type Invoice = {
  id: string;
  tenantId: string;
  code: string;
  customerName: string;
  totalCents: number;
  privateNote: string;
};

declare function loadAuthorizedInvoice(
  id: string,
  auth: Auth
): Promise<Invoice>;

async function prepareView(rawBody: unknown, auth: Auth) {
  const request = Request.parse(rawBody);

  // Function must verify object-level authorization.
  const invoice = await loadAuthorizedInvoice(request.invoiceId, auth);

  if (invoice.tenantId !== auth.tenantId) {
    throw new Error("Invoice not accessible");
  }

  const totalText = invoice.totalCents.toLocaleString("vi-VN");

  return {
    layout: request.layout,
    view: {
      invoice_code: invoice.code,
      customer_name: invoice.customerName,
      total_text: totalText,
      // No privateNote or full Invoice entity.
    },
  };
}
```

This illustrates view-model preparation: permission logic lives in the service/data layer, not in template expressions; `privateNote` is excluded from the context rather than exposed simply because the entity has that field.

If real currency requirements apply, proper currency units and rounding rules are required; `toLocaleString` here merely illustrates formatting.

### 13.3. Selecting templates from a fixed registry

```js
const TEMPLATES = {
  compact: "receipt_compact.html",
  detailed: "receipt_detailed.html",
};

const { layout, view } = await prepareView(req.body, auth);
const html = templateEngine.render(TEMPLATES[layout], view);
```

`templateEngine.render` is a generic illustrative API; use the exact library API in integration. Filenames reside in a server registry, with no `templateSource` from clients and no dynamically built expression strings.

**A minimal view model is a capability boundary.** Never pass raw `req`, `database`, `process.env`, repositories, entity objects, or side-effecting functions into templates.

### 13.4. Display conditions do not replace API permissions

A template may contain:

```html
{% if can_export %}
  <a href="/reports/export">Export report</a>
{% endif %}
```

`can_export` must be computed by the backend from authorization, never taken directly from the request body. More importantly, `/reports/export` must still **check permissions when invoked**. Hiding a link in a template does not protect the action from users sending direct HTTP requests.

## 14. Stored expression configurations: second-order injection

A CMS or rule engine may allow storing formulas/conditions. A worker running later might read them back:

```java
// UNSAFE if storedExpression was ever edited by users/partners.
String storedExpression = savedRule.getExpression();
Object decision = spelParser.parseExpression(storedExpression)
                            .getValue(evaluationContext);
```

Data sitting in a database does not automatically become trusted. This is an example of **second-order expression injection**: a payload stored earlier enters an expression evaluator on later use.

Another pattern with a template engine:

```python
# UNSAFE: saved message executed as template source.
record = saved_messages.get(message_id)
html = env.from_string(record.body).render(
    internal_user=current_user,
    config=internal_config,
)
```

If the product goal is only letting users enter **content**, keep `record.body` as text and bind it to a placeholder in a fixed template:

```python
template = env.get_template("message_wrapper.html")
html = template.render(message_text=record.body)
```

### Schema-backed structured rule records

```json
{
  "schemaVersion": 1,
  "type": "status_is",
  "status": "pending"
}
```

When the worker runs:

1. Parse/validate **again** against the current schema version; do not trust a "validated on save" flag.
2. Verify owner, tenant, and executor permissions **at the current time**.
3. Dispatch the rule to a defined handler/DSL evaluator rather than compiling arbitrary expression text.
4. Control resources/side effects; do not grant broad service account privileges as the default for all saved rules.
5. Record appropriate audit logs; do not log secrets, sensitive raw sources, or unauthorized outputs.

If the product genuinely sells a **user-authored expression** feature, maintain dedicated policies for syntax, exposed data, approval/isolation, versioning, and execution privileges; never rely on the backend's regular rendering pipeline as an implicit sandbox.

## 15. Practice scenario: customer care email

An email system has the following code:

```python
def render_email(request, env):
    name = request.json["name"]

    source = "<h1>Hello " + name + "</h1>"
    template = env.from_string(source)

    return template.render(
        current_user=current_user,
        account_service=account_service,
    )
```

### Questions

1. At which step does `name` turn into template source?
2. Why is `template.render(current_user=...)` insufficient for safety once `source` includes input?
3. What capabilities does `account_service` in the context add?
4. Does enabling HTML autoescape prevent expression injection from `source`?
5. If `name` is `{{ 7 * 7 }}`, how should the expected flow handle it?
6. How must the code be fixed so template source is developer-owned?
7. If the email includes a profile URL, is HTML escaping alone sufficient?
8. If the email body is stored in a database and sent later by a job, is calling `from_string(record.body)` acceptable?
9. If the client selects template `welcome` or `reminder`, how should that selection be controlled?
10. If an email runs after a user's permissions are revoked, what must the worker do?

### Solution guide

- Do not concatenate `name` into template source; create a fixed `welcome.html` file containing `<h1>Hello {{ customer_name }}</h1>`.
- Validate `name` is a string within length limits, then pass `template.render(customer_name=name)`.
- Do not pass service objects/secrets into the render context; pass only readable plain values.
- Configure HTML autoescape properly for templates, avoiding `raw`/`safe` on client data.
- Engine delimiters inside `name` must appear as **text**, never evaluated.
- Build links via server routes from controlled IDs/URLs, encoded appropriately for HTML attribute context.
- Saved email bodies remain data, never automatically becoming template source; revalidate sender/recipient permissions.
- Choose template type from an enum/registry, never accepting raw file paths.

## 16. Template expression test matrix

| Category | Input/scenario | Expected |
|---|---|---|
| Normal string | `"Mai"` | Renders accurately as a text value. |
| Engine delimiters | `"{{ 7 * 7 }}"` | Not re-evaluated when passed as named variable. |
| Quotes/brackets | `O'Neil`, `(Blue)` | Does not alter expression tree or parse state. |
| Code-like text | Strings with method/function syntax | Preserved as data. |
| HTML markup | Text containing HTML tags | Text node HTML-escaped; no elements created. |
| Attribute value | Text containing quotes | Escaped inside quoted attribute. |
| JavaScript context | Data with special JS/HTML chars | JSON serialization/JS-safe handling. |
| Disallowed URL | Unknown scheme/host | Rejected or no link generated outside policy. |
| Raw HTML mode | `th:utext`, `safe`, triple braces | Not used on unsanitized data. |
| Raw template source | `req.body.templateSource` | Rejected from compile/from_string. |
| Raw expression | `req.body.expression` | Rejected from `parseExpression`. |
| Dynamic property | Field outside allowlist | Rejected, does not form expression source. |
| Dynamic method | Method/service name outside policy | Cannot invoke functions outside registry. |
| Unknown helper | Template requests unapproved helper | Controlled error, no arbitrary capability granted. |
| Double render | Rendered output compiled again | Flow forbidden or handled strictly as data. |
| Saved rule | Legacy expression containing engine syntax | Revalidated, raw source not evaluated. |
| Cross-tenant | User A requests B's data | Does not render/read object B. |
| Revoked permission | Old job runs after owner loses access | Worker rechecks and rejects. |
| Over-broad context | DB connection, secret, service object | Never placed in template context. |
| Large input | Overly long string/array/template | Quotas/timeouts/output caps trigger. |
| Sandboxed user template | User-owned template source | Capabilities limited; cannot read secrets or violate network policy. |
| Downstream output | HTML sent to PDF/email/AI | Protected for next sink; source not re-evaluated. |

### 16.1. Unit test: named binding does not execute expressions from data

```python
from jinja2 import Environment, select_autoescape

test_env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

template = test_env.from_string("<p>{{ name }}</p>")  # static source

assert template.render(name="Mai") == "<p>Mai</p>"
assert template.render(name="{{ 7 * 7 }}") == "<p>{{ 7 * 7 }}</p>"
assert template.render(name="<b>Mai</b>") == "<p>&lt;b&gt;Mai&lt;/b&gt;</p>"
```

The test proves variable values do not turn into source and HTML text is escaped under that config. It **does not verify** permissions, template loaders, helpers, URL/JS contexts, double rendering, or sandboxes.

### 16.2. Engine-specific integration tests

- Run against the application's **actual engine/framework version**, not mocks alone.
- For Thymeleaf/SpEL, test the real Spring integration, evaluation context, and expression restrictions.
- For Jinja2/Handlebars, test granted helpers/filters/globals and actual escaping behavior.
- Instrument places calling `parseExpression`/`from_string`/`compile` with dynamic input.
- Send requests containing unknown fields, wrong types, expression-like data, very long strings, and Unicode.
- Verify view models contain no secrets or privileged objects.
- Check **output/side effects**, not just HTTP status codes; a service might return an error after already sending an email or writing a file.
- Test data across two tenants, per-action permissions, saved templates, and revoked privileges.
- Do not test dangerous execution sources in production; use an isolated test environment and synthetic data.

## 17. Code review checklist

- [ ] Identified the template/expression language in use: Jinja2, Thymeleaf/SpEL, OGNL, Handlebars, or other engine, along with version.
- [ ] Template sources and expression sources are fixed/approved, containing no raw requests or untrusted saved text.
- [ ] Client input is passed solely as **named values**, never concatenated into expression syntax or re-compiled.
- [ ] No double render, expression preprocessing, or second evaluator path turning data into source.
- [ ] No calls to `parseExpression(raw)`, `eval(raw)`, or `from_string(raw)` on external sources without a dedicated sandbox policy.
- [ ] Properties, methods, functions, beans, helpers, includes, and fragments are constrained by policy/registry.
- [ ] If dynamic fields/operations are needed, enums/allowlists or a DSL with a bounded AST are used.
- [ ] Runtime validation verifies type, length, enum, schema version, and value bounds of inputs/saved rules.
- [ ] Context contains only DTOs/plain values and allowed fields; never DB, sessions, secrets, or service objects.
- [ ] User/tenant/object authorization is enforced independently of whether a template renders.
- [ ] Autoescape is enabled for HTML/XML as needed; `safe`, `th:utext`, and triple braces are not used on unsanitized strings.
- [ ] Attributes, URLs, JavaScript, CSS, and rich text are encoded/validated per **their specific context**.
- [ ] When allowing user-authored templates, capability limits, resources, permissions, and isolation match the threat model.
- [ ] Timeouts, CPU/RAM, input/output lengths, loops/depth, and concurrency limits exist where needed.
- [ ] Tests cover engine delimiters as data, HTML/JS special characters, double rendering, saved expressions, and unknown fields/helpers.
- [ ] Tests cover cross-tenant permissions, revoked permissions, logging, and side effects on errors.
- [ ] Outputs used in other SQL/LDAP/HTML/PDF/template/AI flows are protected per the **new sink**, never treated as trusted just because they passed through a template.

## Key Takeaways

**Template expressions are syntax evaluated by an engine, not a place to concatenate arbitrary data into code.** Keep template sources and expressions owned by the application, passing input solely as **named variable values** in a minimal view model. Avoid raw expression parsing, dynamic properties/methods, double rendering, and second-order injection from stored configurations. When dynamic conditions are required, use a **DSL/AST allowlist** rather than a full-privilege expression language; when users genuinely author templates, enforce capability isolation and quotas. Finally, do not confuse preventing SSTI/expression injection with preventing XSS or enforcing authorization: output encoding, data permissions, and side-effect controls are independent defense layers.
