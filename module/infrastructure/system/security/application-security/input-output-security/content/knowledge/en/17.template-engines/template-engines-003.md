# Never put input into template source

## Purpose and scope

A template engine turns a view template into content by combining template source with data. Template source can contain control syntax such as variables, conditionals, loops, includes, or expressions. User input should only be passed into variables declared by the template. If input is concatenated into the source and then compiled or rendered as a template, the engine may interpret the data as syntax and execute unintended expressions.

On the server side, this flaw is commonly called Server-Side Template Injection (SSTI). Depending on the engine and configuration, consequences can range from altering rendered content, reading data in the render context, and accessing internal objects to executing operations with the application process's privileges. On the browser side, placing data into dynamic template sources or APIs that interpret HTML can also cause XSS.

This lesson belongs to the **Template engines** chapter of the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** domain. This domain focuses on designing controls for untrusted data entering and leaving an application; distinguishing input validation, canonicalization, sanitization, and output encoding across HTML, JavaScript, URL, or JSON contexts. The focus is preserving the boundary between fixed template code and untrusted data while choosing output encoding and rendering APIs suited to the sink.

Core principles:

- Template source must come from code or a managed, reviewed template repository.
- Client input is passed as data variables to a selected template; never concatenate input into source, template names, expressions, include paths, or compile calls.
- Auto-escaping encodes data when rendering in certain contexts; it does not protect against input being interpreted as template source.
- If the product allows users to author templates, treat them as an untrusted execution language and design a dedicated sandbox, permissions, and resource limits.

## 1. Template source differs from input data

A template typically consists of two parts:

- **Source**: structure and directives managed by the application, e.g., `<p>{{ displayName }}</p>`.
- **Data/context**: an object containing values substituted into defined placeholders, e.g., `{ displayName: userInput }`.

Safe example respecting the source/data boundary:

```ts
const template = templateEngine.getTemplate("profile.html");
const html = template.render({
  displayName: request.body.displayName
});
```

Template `profile.html` is a managed static asset. `displayName` is data. The engine only substitutes variables according to syntax already present in the source; input is never re-parsed as a template.

Conversely, concatenating input into source and compiling it is dangerous:

```ts
// Do not do this: input becomes part of the template source.
const source = `<p>${request.body.displayName}</p>`;
const template = templateEngine.compile(source);
const html = template.render({});
```

If the input contains delimiters or expressions recognized by the template engine, the engine can evaluate them as syntax. Auto-escaping during rendering cannot undo the fact that data was fed into the compilation stage.

### 1.1. Distinguishing stages

| Stage | Activity | Boundary to maintain |
| --- | --- | --- |
| Select template | Application decides which page/template to use | Template name is mapped server-side from a route or allowlist enum. |
| Load source | Read managed template file/source | Do not take file paths directly from client input. |
| Compile | Parse source into engine execution structure | Compile only trusted sources or a sandboxed template language. |
| Render | Combine compiled template with context data | Client data goes only into allowed variables and is never re-parsed as source. |
| Output | Produce HTML, email, text, or another format | Encode according to the exact target context and media type. |

Not every engine exposes separate compile and render APIs, yet the security responsibility remains identical. A function named `render()` may accept both source and data; read the library contract to determine which parameter is source and which is values.

## 2. Template injection and SSTI

Template injection occurs when untrusted data is interpreted by the engine as part of the template language. For example, an ordinary display string might contain engine syntax such as `{{ ... }}`, `${ ... }`, `<% ... %>`, or similar delimiters. If that string is placed into source, the engine can evaluate it.

Illustrated with a benign expression:

```text
User input: Hello {{ 7 * 7 }}
```

If the string above is passed solely as a data variable and properly auto-escaped/rendered as text, viewers will see `{{ 7 * 7 }}` verbatim. If the application concatenates that string into source and compiles it, some engines will evaluate the expression and display `49`. The difference lies in whether the string is treated as data or source.

### 2.1. Consequences depend on engine and context

Depending on the engine, the privileges of objects placed into the context, and sandbox configuration, SSTI can lead to:

- Altering rendered content or leaking unexpected variable values.
- Accessing properties/methods of objects exposed to the template.
- Reading configuration data, user information, or secrets if present in the context or reachable from the runtime.
- Calling helpers or internal capabilities beyond presentation needs.
- Performing operations with the privileges of the application process if the engine permits access to dangerous functionality.
- Consuming CPU/memory via complex expressions or loops.

Do not assess risk solely by whether a template engine claims to have a sandbox. Broad context objects, privileged helpers, file loaders, extensions, and operating system permissions all influence exploitability.

### 2.2. SSTI vs. XSS

| Issue | Where input is interpreted | Typical impact |
| --- | --- | --- |
| SSTI | Server-side template engine | Actions in the render/server context, data leakage, or operations with process privileges. |
| XSS | Browser interprets output as HTML/JavaScript | Unwanted script or markup executes in the application's origin. |
| Client-side template injection | Browser-side template engine interprets data as template | Client expressions are evaluated, potentially leading to data access or XSS depending on the framework. |

These three categories can be related but are not identical. HTML auto-escaping helps mitigate XSS at supported locations; it does not prevent SSTI if input has already become template source. Conversely, using static template source alone does not protect you if the output is later passed to `innerHTML` or a dangerous JavaScript sink.

## 3. Passing input as data variables

### 3.1. Use static templates and a context allowlist

Select templates from a fixed server-side list. Pass only necessary fields into the context:

```ts
const pageTemplates = {
  profile: "profile.html",
  receipt: "receipt.html"
} as const;

function renderPage(kind: keyof typeof pageTemplates, model: PageModel) {
  const templateName = pageTemplates[kind];
  const template = templateEngine.getTemplate(templateName);

  return template.render({
    displayName: model.displayName,
    orderNumber: model.orderNumber
  });
}
```

In this example, `kind` must be determined from a route or a validated enum. If the client sends a view name, map it through an allowlist; do not concatenate it into a path or pass it directly to the template loader. The context should also contain only the fields the template needs, avoiding exposing the entire request, session, database connection, filesystem object, or high-privilege services.

### 3.2. Data must not become source in a second render pass

A subtle flaw is rendering one template safely and then feeding the output—or a field within the output—back into the engine as the source for another template. For example, an application builds an email body from user content and then compiles the email body a second time to substitute placeholders.

Never perform second-pass rendering on untrusted content. If multiple template regions are needed, use a static template with separate variables or an explicit pipeline where only application-managed source is compiled. Never use output from a previous render as source for a subsequent render.

### 3.3. Never use input as a template name or path

Avoid patterns like:

```ts
// Do not do this: client controls the template name/path.
const template = templateEngine.getTemplate(request.query.view);

// Do not do this: client controls the include path.
const source = `{% include '${request.body.partial}' %}`;
```

If choosing a layout or email variant is required, use a finite selection code:

```ts
const templateByKind = new Map([
  ["welcome", "emails/welcome.html"],
  ["receipt", "emails/receipt.html"]
]);

const templateName = templateByKind.get(request.body.kind);
if (!templateName) throw validationError("unsupported_template_kind");

const html = templateEngine.getTemplate(templateName).render(viewModel);
```

An allowlist prevents clients from picking arbitrary files, yet template files must still be managed and reviewed. Never allow `../`, absolute paths, URLs, or arbitrary schemes to enter the loader.

## 4. Auto-escaping: necessary, but does not solve source injection

Auto-escaping automatically encodes certain values when a template emits them into output. For HTML templates, engines typically escape characters like `<`, `>`, `&`, and quotes depending on position so data is interpreted as text or an attribute value.

Static template example:

```html
<p>Hello {{ displayName }}</p>
```

If the engine enables auto-escaping for HTML, `displayName` is encoded at render time. A user can enter brackets or HTML-tag-like strings without creating new elements.

However, auto-escaping has limits:

- It runs at the output stage, after source has already been parsed/compiled.
- It is typically designed for HTML contexts; it does not implicitly protect JavaScript, CSS, URLs, SQL, shell, or logs.
- Certain syntax such as raw blocks, triple braces, `safe`, `raw`, or `SafeString` can bypass escaping.
- If data is marked safe without passing through an appropriate sanitizer, XSS can still occur.
- A template may place a value into an unsafe attribute, script, or URL context even while HTML text auto-escaping is enabled.

Therefore, keep the source static first, and then use auto-escaping as an output protection layer.

### 4.1. Enable auto-escaping by template type

For engines that support auto-escape configuration, enable it by default for HTML templates and check how the library matches file extensions/loaders. Jinja example:

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "htm", "xml"]),
)

template = env.get_template("profile.html")
html = template.render(display_name=user_input)
```

This example assumes template files are managed application assets. Never use `Environment.from_string(user_input)` or concatenate input into template source. Auto-escape configuration must fit the output type; plain-text email, XML, and HTML may require different policies.

### 4.2. Avoid marking untrusted data as safe

Do not use APIs like `Markup(...)`, `SafeString`, `|safe`, triple braces, or `dangerouslySetInnerHTML` to force untrusted data through as safe HTML.

Use raw/safe output only for content governed by a dedicated contract, such as rich text processed by a maintained allowlist HTML sanitizer. Ensure no unsanitized input is concatenated after creating a safe value. If you only intend to display text, keep the value as an ordinary string and let the template auto-escape it.

## 5. Output encoding must still match the context

Static template source does not mean all output is automatically safe. Rendering a value into HTML text, attributes, URLs, JavaScript, or CSS follows distinct rules.

| Position in template | Appropriate practice | What to avoid |
| --- | --- | --- |
| HTML text | Auto-escaping or DOM `textContent` | Raw HTML for ordinary input. |
| HTML attribute | Quoted attribute, fixed attribute name, auto-escaping | Input in `onclick`, `onerror`, or dynamic attribute names. |
| URL in `href`/`src` | Parse URL, allowlist scheme/host where needed, encode components; then HTML attribute encoding | Allowing arbitrary schemes or only HTML-escaping an unvalidated URL. |
| JavaScript | Do not embed input into source; pass via JSON/API or a script-context-safe serializer | Concatenating input into string literals, inline handlers, or script source. |
| CSS | Use fixed classes/enum values; avoid letting input build CSS source | Concatenating input into selectors, properties, or style strings. |
| JSON | JSON serializer and accurate media type | String-concatenating JSON or HTML-escaping entire JSON payloads. |

For instance, a URL value must have its scheme and host checked against policy before being placed in `href`. HTML auto-escaping only protects attribute syntax; it does not block `javascript:` if the application permits that URL. Likewise, an HTML-escaped value is not automatically safe if placed inside a JavaScript string.

## 6. Client-side templates and the DOM

In the browser, frameworks usually offer ways to bind data into static templates. Use default escaped interpolation/text bindings and avoid APIs that interpret strings as markup or code.

Safe example with DOM APIs:

```js
const greeting = document.createElement("p");
greeting.textContent = userSuppliedName;
container.append(greeting);
```

Dangerous examples:

```js
// Do not do this: data is parsed as HTML.
container.innerHTML = userSuppliedName;

// Do not do this: data is interpreted as JavaScript source.
const run = new Function(userSuppliedExpression);
```

In frameworks, avoid escape hatches like `v-html`, `dangerouslySetInnerHTML`, raw HTML bindings, or compiling templates from runtime strings if data can be influenced by the client. These APIs may have legitimate uses for sanitized content or dedicated authoring apps, but they require clear trust boundaries and review.

Do not use client data to build a template string and then mount/compile it. If a feature needs previewing, render content as text or use a renderer with a restricted grammar and no arbitrary execution capability.

## 7. If the product allows users to write templates

Some products need to let customers create email templates, invoices, reports, or custom pages. In that case, user-authored template source is an intentional product feature; it must be treated as an untrusted program.

### 7.1. Restrict the template language

Prefer a constrained expression language allowing only required variables and presentation operations, for example:

- Reading fields from an allowlisted DTO.
- Simple conditionals on validated values.
- Bounded loops over a provided data list.
- Pure formatting filters such as dates, numbers, or text escaping.

Do not expose general runtime objects, reflection, file APIs, process APIs, network clients, database connections, or privileged services. Do not let templates call arbitrary methods on objects.

### 7.2. Isolate execution

If the engine can evaluate expressions or extensions, sandboxing needs multiple layers:

- Run rendering in a separate process/container under a low-privilege OS user.
- Do not mount secrets, credentials, administrative sockets, or unnecessary application directories.
- Restrict or block network egress; do not allow templates to fetch URLs directly.
- Cap CPU, memory, wall-clock time, loop iterations, nesting depth, and output size.
- Provide only allowlisted helpers with type and bound checks.
- Cap concurrency and queue depth for render jobs.
- Terminate jobs exceeding deadlines and clean up temporary resources.
- Monitor errors, duration, and resource usage without logging sensitive data.

A template engine sandbox should not be the sole boundary. Combine the sandbox with process/container-level isolation and least-privilege OS permissions. If an engine lacks reliable isolation mechanisms, do not use it to execute arbitrary customer-supplied sources.

### 7.3. Review and manage templates

For user-created templates:

- Store sources separately from system templates and bind explicit owner/tenant metadata.
- Limit source length, template count, version count, and storage size.
- Compile/validate before publishing; syntax errors must not return stack traces or internal paths.
- Enforce draft/published states, review, or approval workflows proportional to risk.
- Key compiled template caches by tenant, template ID, and version; avoid shared cache keys that could serve one tenant another tenant's compiled source.
- Invalidate caches when a template is revoked or policy changes.
- Prevent templates from reading other templates outside the authorized set.

Templates stored in a database or authored by internal users remain untrusted input without source and permission controls.

## 8. Template loaders, includes, and helpers

Risk does not lie solely in the main template body. Loaders, includes, imports, layouts, helpers, and filters can also expand template privileges.

### 8.1. Template loaders

- Load only from fixed directories or template registries managed by the application.
- Never allow clients to control absolute paths, `../`, URI schemes, or arbitrary filenames.
- Never use client-supplied URLs as template sources.
- If supporting multiple tenants/themes, map theme codes through an allowlist registry; verify ownership and restrict template scope.
- Enforce OS file permissions so the application process cannot overwrite production templates via uploads.

### 8.2. Includes, imports, and layouts

Includes should use fixed paths in reviewed source or names mapped from an allowlist. Avoid building include directives by concatenating input:

```text
Unsafe: include("partials/" + clientValue + ".html")
Safer: map clientValue -> a fixed approved partial name
```

Do not let users select system templates containing internal data or privileged helpers. Enforce server-side authorization before loading partials; do not rely on unguessable filenames.

### 8.3. Helpers and filters

Helpers invoked from templates can carry high privileges. Expose only pure functions required for formatting. Avoid exposing helpers that execute shells, read files, make HTTP calls, run arbitrary database queries, fetch secrets, or access full sessions.

Helpers should:

- Accept explicit data types and enforce bounds.
- Perform no unexpected side effects.
- Enforce timeouts if an operation can wait or perform heavy computation.
- Return explicitly typed data; never mark results as safe HTML without a dedicated sanitizer/contract.
- Never reveal stack traces, paths, or internal details on error.

## 9. Caching, errors, and operations

Template compilation and caching affect both security and consistency:

- Cache keys must include template ID, version, and appropriate tenant/scope.
- Do not use raw input as keys with unbounded cardinality; apply quotas and limits.
- Never reuse context objects across requests or tenants.
- When a template changes, invalidation must purge stale compiled versions across the exact scope.
- Do not cache personalized output at shared layers without proper cache partitioning and policy.

When rendering fails, return a stable message such as `template_render_failed` or an internal error code; do not return source, stack traces, internal filenames, or context objects. Logs should record template ID/version, request ID, and error type, without logging tokens, cookies, personal data, or the full context.

Template sources should be managed in version control or an audited registry. Restrict who can modify production templates; template changes can alter execution behavior and output, so review them like code changes.

## 10. Example of a safe processing flow

Suppose a user submits a display name and the application needs to render a profile page:

```ts
async function profilePage(request, response) {
  const actor = await requireAuthenticatedPrincipal(request);
  const input = validateProfileQuery(request.query);
  const profile = await loadProfile(input.profileId);
  await authorize(actor, "profile:read", profile);

  // Select a fixed source managed by the application.
  const template = templateEngine.getTemplate("profile.html");

  // Pass only required DTO fields; input remains data.
  const html = template.render({
    displayName: profile.displayName,
    biography: profile.biography
  });

  response.type("html").send(html);
}
```

Template `profile.html` uses interpolation with auto-escaping for HTML text and attributes. If biography permits rich text, a dedicated sanitizer pipeline and an intentional slot must be used; never mark every biography as safe.

This flow keeps the source in a registry, authenticates the actor, authorizes access to the profile, and passes only required fields. Whenever a value is placed into a URL, JavaScript, or JSON inside the template, an API/encoder suited to that context is required.

## 11. Testing template injection and output

Tests must prove that input remains data and is not compiled or evaluated. Use benign test strings containing the engine's delimiters:

| Input | Expectation when passed via a data variable |
| --- | --- |
| `{{ 7 * 7 }}` | Rendered verbatim or HTML-escaped by context; does not become `49`. |
| `${ 7 * 7 }` | Rendered as data; not evaluated by JavaScript/template interpolation. |
| `<% 7 * 7 %>` | Rendered as data; not compiled into a directive. |
| `</script>` | Does not close the script element when embedded via a script-safe mechanism. |
| `<b>hello</b>` | Rendered as text if the field is plain text; creates no unintended elements. |

Required test categories:

- Unit tests confirming template source is a fixed asset and input appears only in context data.
- Tests ensuring compile/from-string/eval are never invoked with client-controlled values.
- Tests confirming template name, include, import, and theme accept only allowlisted choices.
- Tests verifying auto-escaping in HTML text/attributes and confirming raw/safe APIs are not used with ordinary input.
- Tests for URL, JavaScript, CSS, and JSON contexts using their respective encoders/serializers.
- Sandbox tests for user-authored templates: CPU/memory/time/output limits, no file/network/secret access.
- Concurrency, queue limit, and cancellation tests for render jobs.
- Tests confirming syntax/runtime errors never return source, stack traces, or sensitive context.
- Cache isolation tests across tenants, template IDs, and versions.

There is no need to use OS execution payloads or read real data to verify the source/data boundary. Benign arithmetic expressions and dummy canaries suffice to confirm whether the engine evaluates input.

## 12. Common design mistakes

| Mistake | Impact | Remediation |
| --- | --- | --- |
| Concatenating input into template source then compiling | Input can become expressions or directives, leading to SSTI. | Keep template source static; pass input via context variables. |
| Relying on auto-escaping to protect compilation | Auto-escaping occurs after source is parsed. | Prevent input from entering source first; then auto-escape at output. |
| Using client input as template name/path | Can load out-of-scope templates or arbitrary files. | Map selection codes via a server-side allowlist. |
| Re-rendering output as template source | Rendered data can be re-interpreted. | Never second-pass render untrusted content. |
| Exposing full request/session/services to context | Templates can read data or invoke privileged functions. | Use minimal context DTOs and allowlisted helpers. |
| Using `safe`, `raw`, `Markup`, or raw HTML for normal input | Bypasses escaping and creates XSS. | Use only for policy-sanitized rich text. |
| Allowing dynamic include/import paths | Can read out-of-scope templates or leak content. | Fixed includes or allowlist registry. |
| Trusting the engine sandbox alone | Sandbox bugs or over-privileged helpers can still cause impact. | Isolate via process/container, least privilege, and resource limits. |
| Not bounding user-authored templates | Can exhaust CPU/RAM or generate massive output. | Cap source size, time, memory, output, queue, and concurrency. |
| Sharing compiled cache across tenants | Can leak templates or context across customers. | Include tenant/template/version in cache keys and test isolation. |

## 13. Review checklist

- [ ] Template sources come solely from managed code/registries; no client input is concatenated in.
- [ ] Client data is passed through context variables after parsing and validation.
- [ ] Dynamic sources from untrusted input are never compiled/from-string/rendered.
- [ ] Input is never used as template name, loader path, include/import, or helper name without an allowlist.
- [ ] Context exposes only minimal DTOs and helpers; request/session/secrets/privileged services are excluded.
- [ ] Auto-escaping is enabled for HTML templates and verified per engine/loader.
- [ ] `safe`, `raw`, `Markup`, triple braces, or raw HTML are never used with unsanitized data.
- [ ] URLs, JavaScript, CSS, JSON, and logs have sink-specific controls; HTML auto-escaping is not treated as universal protection.
- [ ] Client-side UI uses safe text bindings/DOM APIs; never compiles runtime templates or assigns ordinary input to `innerHTML`.
- [ ] Output containing untrusted data is never re-rendered as template source.
- [ ] User-authored templates (if any) use a restricted DSL, sandbox/isolation, and least-privilege OS permissions.
- [ ] CPU, memory, wall-clock, output, queue, and concurrency limits exist for render jobs.
- [ ] Template caches are partitioned by tenant/template/version; contexts are not reused across requests.
- [ ] Render errors do not leak source, stack traces, paths, or sensitive data.
- [ ] Tests cover benign delimiters, output encoding, template paths, includes, sandboxes, resource limits, and cache isolation.

## Conclusion

Template engines must receive application-managed source and user data through separate variables. Concatenating input into source, template names, include paths, or dynamically compiling strings can turn data into syntax and lead to SSTI or XSS. Auto-escaping only protects certain output contexts after the template is parsed; it does not prevent source injection and does not replace URL/JavaScript/CSS encoding. If users are permitted to write templates, treat those sources as untrusted programs and restrict the language, helpers, OS permissions, and resources within an isolated environment. Clear source/data boundaries, minimal DTOs, and delimiter testing keep templates focused strictly on presenting data according to contract.
