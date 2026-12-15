# Do not concatenate template strings: separating data from template syntax to prevent injection

## 1. Why should template strings not be concatenated?

Many applications use a **template engine** to generate HTML pages, emails, notifications, reports, or text. A template typically has a portion of **syntax executed by the engine** (variables, expressions, conditionals, loops, helpers, includes) and a portion of **data** inserted into the result.

Risk arises when a developer **concatenates data from an untrusted source directly into template source**, and then instructs the engine to parse/render the newly created source. Data meant only to be a customer name, title, or note content can be interpreted as **template expressions**. This is a form of **Server-Side Template Injection (SSTI)** when the process occurs on the server.

For example, in Jinja2 syntax, `{{ display_name }}` is a variable interpolation directive, whereas the string `"{{ display_name }}"` inside user data must be treated as a **text value**, not a new render instruction.

The topic **"Do not concatenate template strings"** belongs to the **Template injection** chapter of the **Injection Prevention** module. It illustrates the same security principle applied to SQL, NoSQL, OS commands, LDAP, XPath, XSS, and prompt injection: **do not let untrusted data cross the boundary and become syntax/instructions executed by the target system**. However, each sink has its own language; SQL parameterization, HTML output encoding, and template data binding **do not replace one another**.

### Learning objectives

After this lesson, the reader can:

1. Distinguish *template source* from *render context/data values*.
2. Identify SSTI paths when concatenating raw input into a template and calling `renderString`, `render_template_string`, or equivalent APIs.
3. Keep templates fixed and pass data via contexts with clear schemas, permissions, and scope.
4. Understand why autoescaping helps prevent certain forms of **XSS**, yet **does not by itself prevent SSTI** if source is user-controlled.
5. Control template selection, includes, helpers/filters, context objects, and template loaders.
6. Design tests proving that text resembling template expressions is not evaluated by the engine a second time.

## 2. Two boundaries: template source and data

Suppose an application sends a welcome email. It has a template released by the development team:

```jinja2
<h1>Hello {{ display_name }}</h1>
<p>Welcome to our service.</p>
```

The application supplies the context:

```json
{
  "display_name": "Nguyen An"
}
```

**Template source** is controlled by the server. **The `display_name` value** comes from business data, is validated, and is supplied to the engine as data. When rendering, the engine only evaluates the `{{ display_name }}` expression placed in the template by the developer; it **does not need to re-parse the contents of `display_name` as a new template**.

Boundary diagram:

```mermaid
flowchart LR
    A["Template file released by server"] --> C["Template engine: parse/compile"]
    B["Request / DB / API: untrusted data"] --> D["Schema + authorization"]
    D --> E["Minimal, properly typed context"]
    C --> F["Render with context"]
    E --> F
    F --> G["Contextual output encoding for target format"]
    G --> H["HTML / email / notification"]
    B -.->|"Do not concatenate data into template source"| C
```

An unsafe design reverses this boundary: taking client input, **inserting it directly into template text**, and only then parsing/compiling. At that point, the engine cannot tell which part is data and which part is intentional syntax.

| Component | Who is allowed to decide it? | Proper handling |
| --- | --- | --- |
| `if`/`for`/expression structures | Code, reviewed templates | Keep fixed or select trusted templates |
| Display variables like `display_name` | Server-defined variable names | Bind values via render context |
| User-entered text | Client/external DB/API | Validate, treat as data, encode at output |
| Template filename | Server/registry | Select from allowlist; do not take raw path |
| Helpers/filters/functions | Server and trusted engine config | Register only necessary APIs |
| User/tenant info | Authenticated source | Check permissions, pass minimal DTO |
| HTML/URL/JS output | Final sink | Escape/validate per exact context |

**Short rule:** variables in a template are **placeholders for data**. Do not "pour" data directly into **template code** before handing that code to the engine.

## 3. Anti-pattern: concatenating input into source then rendering

### 3.1. Unsafe Flask/Jinja2 example

Suppose an API accepts a display name and uses it to build an HTML page. The following pattern is **unsafe**:

```python
# UNSAFE: used only to recognize design flaws.
from flask import request, render_template_string

@app.get("/hello")
def unsafe_hello():
    raw_name = request.args.get("name", "")
    template_source = "<h1>Hello " + raw_name + "</h1>"
    return render_template_string(template_source)
```

`raw_name` from the HTTP query is concatenated into `template_source` **before Jinja2 parses the template**. If a value contains template syntax, the engine can interpret it as an expression instead of printing it as plain text.

A test example **with no side effects**:

```text
Input name:      {{ 7 * 7 }}
New source:      <h1>Hello {{ 7 * 7 }}</h1>
Expected output: <h1>Hello 49</h1>
```

That the arithmetic expression was calculated shows **data was parsed as template source**. In a real system, severity also depends on the engine, helpers, objects exposed in the context, and privileges of the rendering process. File-access or command-execution payloads are not needed to prove a boundary violation.

**Important note:** The `render_template_string` API **is not inherently a vulnerability**. Rendering **a constant, trusted source** with data passed separately via context can be SSTI-safe. The flaw in the example above is **concatenating untrusted input into source**.

### 3.2. Unsafe Node.js/Nunjucks example

```js
// UNSAFE: rawMessage enters template source.
const source = "<p>Notice: " + rawMessage + "</p>";
const html = env.renderString(source, {});
```

`env.renderString` parses/renders the entire `source`. If `source` contains user-supplied Nunjucks expressions, the engine can evaluate them.

Do not assume replacing concatenation with a JavaScript template literal automatically makes it safe:

```js
// STILL UNSAFE if output is passed to a template parser:
const source = `<p>Notice: ${rawMessage}</p>`;
const html = env.renderString(source, {});
```

The JavaScript template literal interpolates `${rawMessage}` **first**, and then Nunjucks parses the resulting string **as template source**. The issue is **re-rendering with a template language**, not merely the `+` operator or backticks.

### 3.3. Stored data causing injection later

Custom content may be entered and saved to a database in step A, and later a background job reads it back and concatenates it into template source in step B:

```text
HTTP/CSV/DB writes: "message" (untrusted data)
                   |
                   v
           notifications table
                   |
                   v
     Job builds template source = prefix + message + suffix
                   |
                   v
          Engine parses and renders source
                   |
                   v
       Data is interpreted as template code
```

This is **second-order template injection**: the payload shows no immediate effect upon entry, yet retrieving and using the data at a later sink triggers the flaw. Text having been stored in a DB, passed through a queue, or fetched from an internal API **does not make it trusted template source**.

## 4. Flask/Jinja2 solution: fixed template, separate context

Instead of concatenating `raw_name` into source, the application uses a **trusted template file** and passes input into a render variable.

Flask backend example:

```python
from flask import Flask, abort, render_template, request

app = Flask(__name__)

def validate_display_name(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("Name must be a string")
    value = value.strip()
    if not (1 <= len(value) <= 80):
        raise ValueError("Invalid name length")
    if any(ord(ch) < 32 for ch in value):
        raise ValueError("Control characters are not allowed")
    return value

@app.get("/hello")
def safe_hello():
    try:
        display_name = validate_display_name(
            request.args.get("name", "")
        )
    except ValueError:
        abort(400)
    return render_template("hello.html", display_name=display_name)
```

The development-team-managed template file `templates/hello.html` contains:

```jinja2
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Greeting</title></head>
  <body>
    <h1>Hello {{ display_name }}</h1>
  </body>
</html>
```

Here:

1. The template filename is the constant `"hello.html"`, not from the client.
2. `display_name` is checked for type and length, yet **the core SSTI defense is not concatenating it into source**.
3. The `{{ display_name }}` expression belongs to the trusted template; the value is bound via a keyword argument.
4. In typical Flask configuration, autoescape is enabled for `.html` templates. Characters with HTML significance in values are escaped when using ordinary output expressions, helping reduce XSS in HTML text.
5. If a user enters `{{ 7 * 7 }}`, that string is **a displayed value**, not a second round of template compilation. The output does not become `49` from Jinja2 arithmetic.
6. The template must still be reviewed: if the template itself contains expressions calling dangerous objects or unsafe filters, context binding cannot fix that template logic.

### If `render_template_string` must be used

A **constant** template can still be rendered with a separate context:

```python
from flask import render_template_string

TRUSTED_SOURCE = "<p>Hello {{ display_name }}</p>"

def safe_render_string(display_name: str) -> str:
    return render_template_string(
        TRUSTED_SOURCE,
        display_name=display_name,
    )
```

The decisive factor is not the function name, but that **`TRUSTED_SOURCE` is not modified by raw input**. If template files can be used, prefer managed and tested files; they clearly separate source from data and prevent accidentally opening a string concatenation path later.

## 5. Node.js/Nunjucks solution: rendering trusted templates

An equivalent example in Node.js with Nunjucks:

```ts
import nunjucks from "nunjucks";
import { z } from "zod";

// Application-managed template directory, not an upload directory.
const env = new nunjucks.Environment(
  new nunjucks.FileSystemLoader("/srv/app/views"),
  {
    autoescape: true,
    throwOnUndefined: true,
  },
);

const nameSchema = z.string().trim().min(1).max(80);

export function renderHello(rawName: unknown): string {
  const displayName = nameSchema.parse(rawName);

  return env.render("hello.njk", {
    displayName,
  });
}
```

Server-released `views/hello.njk` content:

```nunjucks
<!doctype html>
<html lang="vi">
  <head><meta charset="utf-8"><title>Greeting</title></head>
  <body>
    <h1>Hello {{ displayName }}</h1>
  </body>
</html>
```

Key points:

- `env.render("hello.njk", context)` reads template source **by fixed name**, while `context` holds data.
- `nameSchema.parse(rawName)` rejects objects/arrays when only strings are accepted; frontend types or HTML forms do not replace runtime validation.
- `autoescape: true` supports output escaping for values inserted into HTML text, yet **does not authorize compiling untrusted template sources**.
- `throwOnUndefined` helps catch wrong variable names instead of silently rendering blank. It is not the primary anti-SSTI control.
- The template directory must lie outside areas where users have upload/edit privileges. If users can replace source files, that becomes another way to control template code.
- Render context should contain only required fields; do not pass the full `request`, session, process, database client, or service objects into the engine.

**Do not re-render a second time.** If `displayName` contains `{{ ... }}`, do not take the first output and call `env.renderString(output, ...)` to "handle nested templates." Doing so can turn data that was safe in the first render into template source in the next pass.

## 6. Dynamic template selection via allowlists, not raw paths

Sometimes a product must choose among several email or UI templates. "Do not concatenate template strings" **does not mean having only a single template**; what must be preserved is **that callers cannot arbitrarily pick source content or paths**.

Risky pattern:

```ts
// UNSAFE regarding template/path selection permissions.
const html = env.render(rawTemplateNameFromRequest, context);
```

Even if `rawTemplateNameFromRequest` is not an SSTI expression, it can affect the template loader: reading internal templates, selecting unauthorized templates, using out-of-scope includes, or causing path traversal depending on the engine and loader config.

A good design uses a business enum and server-side registry:

```ts
const mailKindSchema = z.enum(["welcome", "reminder"]);

const TEMPLATE_BY_KIND = {
  welcome: "mail/welcome.njk",
  reminder: "mail/reminder.njk",
} as const;

type MailContext = {
  recipientName: string;
  actionUrl: string;
};

export function renderMail(
  rawKind: unknown,
  context: MailContext,
): string {
  const kind = mailKindSchema.parse(rawKind);
  const templateName = TEMPLATE_BY_KIND[kind];
  return env.render(templateName, context);
}
```

The snippet only illustrates **template selection**. In real implementations, `recipientName` and `actionUrl` must be validated per contract; `actionUrl` must be constructed from trusted routes/hosts or checked for scheme/host before placing into links. Permission to send each email type must also be verified — a valid enum does not by itself authorize using that template.

For `include`, `extends`, partials, or macros, permit only approved sources; do not pass raw template paths, module names, or expressions into include syntax. Template loaders, search paths, file permissions, and registered helpers are all part of the trust boundary.

## 7. JavaScript template strings differ from template engine source

Similar naming can cause confusion:

- **JavaScript template literal**: a JavaScript expression using backticks, with interpolations like `${name}` inside the string.
- **Template source**: a string/file containing syntax specific to Jinja2, Nunjucks, Twig, FreeMarker, Thymeleaf, EJS, or another engine.
- **Rendered output**: HTML, text, email, XML, or JSON produced after engine rendering.

A JavaScript template literal is not inherently SSTI:

```js
// This is ordinary JavaScript string interpolation.
const message = `Hello ${name}`;
```

If `name` is a string containing `{{ 7 * 7 }}`, JavaScript simply puts those characters into `message`; it does not evaluate Jinja2/Nunjucks. However, if `message` is subsequently passed into `renderString(message)`, then **the downstream template engine** can interpret that embedded syntax.

Conversely, a message inserted directly into HTML via `innerHTML` can cause **DOM XSS** if it contains untrusted HTML, even with no template engine involved:

```js
// UNSAFE with untrusted display data.
container.innerHTML = message;

// Safer when the goal is displaying text.
container.textContent = message;
```

Therefore one must inspect **the full data path**: engine source, context values, HTML output, and DOM sinks. Not every string concatenation causes SSTI; danger occurs when **strings containing untrusted input are parsed as template code or markup at a downstream sink**.

## 8. Autoescape helps prevent XSS, not SSTI

**SSTI** and **XSS** are two distinct flaws that can coexist in the same rendering path.

| Situation | Risk type | Primary defense |
| --- | --- | --- |
| Input concatenated into template source before compiling | SSTI | Do not concatenate input into source; trusted template + context binding |
| Input is context data, output into HTML text | XSS if output unencoded | Autoescape for HTML text or appropriate encoding |
| Input in HTML attribute | XSS/attribute injection | Quote attributes, context-correct autoescape, check URLs for links |
| Input becomes JavaScript source | Code/JS injection | Do not interpolate into JS code; serialize JSON via safe mechanism |
| Input assigned to `innerHTML` | DOM XSS | Use `textContent` or a dedicated HTML sanitizer when HTML is genuinely allowed |
| Client-supplied template name/path | Unauthorized template selection/path abuse | Enum/registry and loader permissions |

### 8.1. Why can SSTI still happen with autoescape enabled?

Autoescaping generally protects **the results of variables inserted into HTML output**. However, if input has entered **template source**, the engine parses syntax before knowing where a variable needing escaping sits. User characters like `{{ ... }}` can become **expressions** rather than being treated as data.

Consequently:

- `autoescape=true` **is not a source injection filter**.
- `|safe`, `Markup`, `autoescape false`, or triple-stash in some engines allow raw HTML and can cause XSS if data is untrusted.
- Do not let users choose filters/helpers like `safe` to "adjust display formatting."
- Template content authorized to call special functions/objects must be inspected separately, even when data is bound properly.

### 8.2. Different output contexts

Example username in HTML text:

```jinja2
<p>{{ display_name }}</p>
```

This is an HTML text context, usually well-handled by autoescaping. Yet if input enters paths, URLs, or JavaScript, additional controls are needed:

```jinja2
<!-- Links must use valid/trusted URLs, not only HTML escaping. -->
<a href="{{ action_url }}">Continue</a>
```

HTML escaping does not automatically forbid dangerous URL schemes. For JavaScript inside HTML, do not build JS code by concatenating raw variables; prefer producing safe JSON data and reading from DOM/data attributes per framework rules. For downstream CSS, shell, SQL, LDAP, or XPath, apply defenses specific to that context.

**Principle:** input validation protects the data contract; template context binding protects the template syntax boundary; output encoding/URL validation protects the final sink. All three layers serve distinct roles.

## 9. Overlooked surface: context objects, helpers, loaders, and dynamic includes

### 9.1. Minimal render context

Engines have expressions powerful enough to access properties, invoke methods, or use filters. Passing **overprivileged objects** into context can open exploitation paths if a template is hijacked.

Do not pass all of the following into context merely to display a username:

```text
raw request, raw session, database client,
service container, filesystem APIs, env with secrets,
administrator objects, tokens, or internal configs
```

Instead, build a **DTO/presentation model** containing only the fields needed for rendering:

```ts
const viewModel = {
  displayName: validatedDisplayName,
  isMember: verifiedUser.isMember === true,
};
const html = env.render("profile.njk", viewModel);
```

If a template is altered unintentionally, a minimal context can shrink the exposed data scope, yet does not replace controlling template sources and process privileges.

### 9.2. Helpers/filters can create new privileges

Seemingly convenient helpers — reading files, making HTTP calls, running commands, querying databases, loading modules — can turn a template engine into a privileged programming environment. Register only trusted helpers, ensure they accept strictly typed arguments, enforce authorization, and do not expose sensitive APIs unnecessarily.

Do not use regex blacklists of a few names like `__class__`, `constructor`, or `import` to claim an untrusted template is sandboxed. Access surfaces and paths depend on the language, engine version, extensions, object graph, and configuration.

### 9.3. Dynamic includes and template names

If an engine supports `include`, `extends`, partials, or custom loaders, control **both template names and where sources are fetched**. A user permitted only to view ordinary emails must not necessarily be able to choose internal admin templates or documents with sensitive data.

For multi-tenancy, segregate templates by permissions and verify tenant/template IDs server-side. Do not infer permissions solely from paths like `tenantA/foo.njk`. Treat customer-editable templates as **low-trust sources** rather than pure data.

## 10. When users genuinely need to edit notification templates

Some products intentionally allow customers to craft email/SMS templates or marketing copy. Here, "do not concatenate template strings" must evolve into a **controlled template language**.

### 10.1. Prefer data placeholders over a full template engine

If a feature only needs inserting `firstName` and `orderId`, there is no need to grant full Jinja2/Nunjucks capabilities. A structured data format can be defined:

```json
{
  "templateId": "order-update-v1",
  "parts": [
    { "type": "text", "value": "Order " },
    { "type": "field", "name": "orderId" },
    { "type": "text", "value": " is being processed." }
  ]
}
```

The server verifies:

1. `type` is strictly `text` or `field`.
2. `name` belongs solely to an allowlist like `orderId` or `firstName`.
3. Text `value` has length/size limits and is rendered as text.
4. No `RawTemplate`, `Eval`, `CallFunction` nodes, or raw HTML/script unless business requirements demand it.
5. Each field is fetched from authorized data; callers cannot arbitrarily specify database paths or objects.
6. The renderer produces HTML/text using safe APIs and encodes per output context, without assembling a source string to feed into an executable engine.

### 10.2. If using a template engine with user-authored source

If the product **genuinely** must let users write part of the template source, that feature carries substantially higher risk than plain text substitution. Evaluate carefully:

- What the template language supports: expressions, functions, filters, loops, includes, macros, object access, custom extensions.
- Can grammar be restricted/parsed to allow only placeholders, simple conditionals, or quota-bounded loops?
- Who stores and reviews templates? Is there role-based authorization for create, edit, approve, publish, and tenant-scoped audit?
- Under what privileges is source rendered, and can it access files, networks, databases, environment variables, or service objects?
- Can it run in an environment with restricted file/network/process access, CPU/RAM limits, recursion depth, and timeouts?
- How should output size, render rate, nested template counts, and looping/resource exhaustion risks be bounded?
- Could approved templates be overwritten by uploaded data or plugins outside the release pipeline?

An **engine-provided sandbox** can reduce some surface area yet **is not an absolute boundary** across all objects, extensions, or engine bugs. For untrusted template authors in multi-tenant environments, consider appropriate process/container/VM isolation, minimal context, low privileges, and threat-model testing. Do not solve this problem by "escaping a few characters" inside template source.

## 11. Testing "do not concatenate template strings"

Tests must prove two independent properties:

1. **No SSTI:** input is not treated as template source by the compiler/parser.
2. **No XSS:** after rendering, output is encoded/validated properly for the display position.

A test returning HTTP 200 or throwing no template exception **does not prove** either property.

### 11.1. Testing matrix

| Test case | Input / scenario | Expected result |
| --- | --- | --- |
| Normal name | `"Nguyen An"` | Displayed properly; template remains fixed. |
| Expression-like string | `"{{ 7 * 7 }}"` | Rendered as literal text; not evaluated to `49`. |
| Conditional syntax | String containing markers like `{% if ... %}` | Does not alter template control flow. |
| Braces/quotes | `{ }`, `'`, `"`, `\` | Does not break parser or alter source. |
| HTML text | `"<b>demo</b>"` | In HTML text, output is escaped; does not become a new tag. |
| Value with another engine's syntax | Text like `<%= ... %>` | Remains text, does not trigger downstream engines. |
| Client-supplied template name | `template=internal/admin` | Schema/allowlist rejects or does not affect template selection. |
| Parent directory path | `../private/page.njk` | Does not make loader access files outside registry. |
| Non-string value | Object/array instead of display name | Rejected by runtime schema. |
| Very long string | Text exceeding limit | Rejected or bounded per policy. |
| Overprivileged context | Attempting to pass request/session/service objects into template | Renderer receives only minimal DTO containing no secrets. |
| DB-stored template | Content previously edited by client | Not automatically treated as trusted source; separate approval/sandbox policy. |
| Nested rendering | Output contains `{{ ... }}` and passes to second render | No second-pass render on data; markers are not evaluated. |
| Link URL | `actionUrl` outside allowed hosts/schemes | Rejected by URL validation, even with HTML escaping enabled. |
| Cross-tenant field | Name/order of another tenant | Authorization blocks before building context. |
| Template helpers | Template uses only registered helpers | Does not expose out-of-scope I/O, DB, OS, or secrets. |
| Excessive rendering | Many requests / heavy templates | Deadlines, output quotas, concurrency, and rate limits engage. |

### 11.2. Unit test example with Nunjucks

```ts
import { expect, test } from "vitest";

test("template markers in data are not evaluated", () => {
  const input = "{{ 7 * 7 }}";
  const html = renderHello(input);

  expect(html).toContain("{{ 7 * 7 }}");
  expect(html).not.toContain("Hello 49");
});

test("HTML in data is escaped in HTML text", () => {
  const html = renderHello("<b>demo</b>");

  expect(html).toContain("&lt;b&gt;demo&lt;/b&gt;");
  expect(html).not.toContain("<b>demo</b>");
});
```

The test example assumes `renderHello` uses a fixed template, autoescape enabled, and displays the name as HTML text as in Section 5. In practice, import the function from the appropriate module. For special characters in URLs/attributes/scripts, test separately per sink rather than extrapolating from HTML text results.

### 11.3. Design testing and code review

Beyond output tests, inspect engine call sites:

- Does `render_template_string` receive a **constant** or a string concatenated from request/DB?
- Does `renderString` come from a trusted template or a client-influenced variable?
- Is `String.replace`/`format` used anywhere to construct template source before rendering?
- Is there a second render pass or "evaluate nested placeholders" on output/data?
- Are raw template names/paths or include paths passed from the client?
- Does the context hold overly privileged objects or unneeded secrets?
- Is autoescape disabled, or are `safe` filters, raw blocks, or unsanitized HTML strings used without proper contextual sanitization?
- Is the template directory protected against uploads, file replacement, and untrusted dependencies/plugins?

A static analyzer can locate calls to `render_template_string`, `renderString`, `Template(source)`, and `compile(source)`, yet **must not draw conclusions solely from API names**. You must trace the origin of `source` and where data is passed as context.

## 12. Common misconceptions

- **"The template engine has autoescape so SSTI cannot happen."** Autoescape handles output escaping, not preventing input from being parsed as source.
- **"`render_template_string` is always dangerous."** Constant source with a separate context can be safe; raw source concatenated with input is the bug.
- **"Using `{{ user }}` makes it definitely safe."** Ensure `user` is passed via context, not concatenated into source and rendered a second time.
- **"Blocking `{{` is enough."** Each engine has its own language, delimiters, helpers, and extensions; character blacklists are unreliable.
- **"JavaScript template literals mean SSTI."** They are JS interpolation; SSTI risk arises only if the resulting string enters a template parser, while XSS can arise at HTML sinks.
- **"Templates stored in the database are trusted."** If untrusted parties can edit them, the source remains low-trust (*second-order injection*).
- **"Template name is just a string so clients can pick freely."** Names/paths can dictate which file the loader reads and pick logic sources outside authorization.
- **"Context only holds data so passing full request/service is fine."** Objects with methods, tokens, and sensitive fields create a large exposure surface if a template is hijacked.
- **"Enabling the template sandbox is enough."** Security also depends on engine/extensions, privileges, context, I/O, and resources; a sandbox is not an absolute guarantee.
- **"HTML escaping protects URL schemes."** Links require URL validation and dedicated host/scheme policies beyond HTML attribute encoding.
- **"Only HTTP 200 needs to be checked."** Verify that text is not evaluated as an expression, output is encoded, and data authorization holds.
- **"Double rendering can be used to support complex placeholders."** Double rendering can turn untrusted text into template source; replace it with a restricted grammar/AST.

## 13. Implementation and code review checklist

1. Is template source kept fixed/released by the server or selected from an approved registry?
2. Is raw input from HTTP, APIs, files, databases, or queues ever concatenated into template source?
3. Are all display values passed via render context/DTO rather than inserted directly into template expressions?
4. Are there any second-pass renders, source compilations after `replace`, or nested templates receiving untrusted data?
5. Does runtime validation verify type, length, structure, and provenance of data prior to rendering?
6. Are template names, loader paths, includes/extends, and partials allowlisted and protected by filesystem permissions?
7. Does the context contain only necessary fields, free of secrets, raw requests, service objects, or out-of-scope I/O privileges?
8. Are helpers/filters/macros/extensions controlled, preventing users from registering executable functions?
9. Is autoescape enabled when generating HTML, avoiding `safe`/raw output on untrusted data and enforcing URL validation on links?
10. Do downstream sinks (HTML attributes, DOM, JS, JSON, SQL, logs, emails) have context-appropriate escaping/binding?
11. If users are allowed to author templates, are grammar/AST restrictions or appropriate isolation, low privileges, and quotas enforced?
12. Are RBAC/tenant checks enforced on data and template types, alongside limits on render rate, output size, and resources?
13. Do unit/integration tests prove markers like `{{ 7 * 7 }}` remain data and are not executed, including after retrieving stored data?
14. Do errors/logging avoid leaking source, internal paths, sensitive contexts, and unnecessary engine details?

**Core principle:** **template source is code, while user content is data**. Do not concatenate raw input into source and parse/render it; **keep templates trusted, pass values through schema-validated and authorized contexts**, restrict template/helper choices, and encode output per sink. This is the sustainable approach against SSTI and chained injection flaws when an application must generate dynamic content.
