# Template injection surface: inventorying and protecting the template injection surface

**Template injection** occurs when untrusted data is placed into a position where a template engine interprets it as template code or expressions. Instead of merely rendering user-submitted content, the application parses and evaluates that content in a context with access to application data, objects, or functions. Depending on the engine, configuration, and process privileges, consequences can include data exposure, unintended content reads, altered output, access to internal objects, or execution of dangerous actions.

In attack surface management, the **template injection surface** is the set of points that receive, store, select, compile, or render templates along with the data passed into that process. This surface is not limited to web pages. It can appear in emails, PDF reports, invoices, notifications, CMS platforms, preview pages, customer support systems, themes, automation tools, or browser-side applications.

Inventorying must answer: where do templates originate, who can edit their content, which engine processes them, what data is passed into the context, which helpers/filters are enabled, where does the output go, and what resources can the rendering process access. Clearly distinguish data rendered as a value from content used as template source; this is the most critical boundary when assessing risk.

## 1. What is template injection?

Template engines separate presentation structure from data. A fixed template may contain variable placeholders, conditionals, loops, or reusable components. During rendering, the engine substitutes variables with data to produce HTML, text, emails, documents, or other formats.

Example of a pre-defined email template:

```text
Hello {{ customer_name }},
Order {{ order_number }} has been received.
```

The application expects to pass `customer_name` and `order_number` as data. If users control the value of `customer_name`, that value must be treated strictly as data content. Risk arises when the application concatenates user data into a template string and asks the engine to compile that new string, causing the data to be interpreted as template syntax.

### 1.1. Server-side template injection (SSTI)

**SSTI** occurs when untrusted data influences template source processed on the server. The engine can evaluate expressions inside the application process. Impact severity depends on the engine, sandbox, context access rights, registered helpers, and OS privileges of the rendering process.

SSTI can lead to:

- Disclosing data placed in the template context or reachable objects.
- Accessing configuration details, internal data, or content not intended for the user.
- Invoking unintended helpers or functions.
- Producing falsified outputs, forged email content, or manipulated reports.
- In dangerous configurations, executing operations with the rendering process's privileges.

Not every SSTI leads to OS command execution. Assess actual capabilities based on the engine and its privileges rather than inferring severity solely from the fact that an expression was evaluated.

### 1.2. Client-side template injection

**Client-side template injection** occurs when untrusted data is placed into template source and compiled inside a browser or client environment. Some legacy frameworks or template libraries can evaluate expressions embedded in template strings. Depending on the technology and context, this can lead to reading page data, DOM manipulation, or script execution.

This differs from displaying a string containing special characters in the UI. If data is assigned as a text node via safe DOM APIs, it is generally treated as plain text. If data is passed to a compile/template parser function or an HTML-interpreting API, it can become executable syntax.

### 1.3. Distinguishing template injection from XSS and HTML injection

The three concepts are related but not synonymous:

| Type | Violated boundary | Example impact |
|---|---|---|
| Template injection | Untrusted data is interpreted as template syntax | Engine evaluates expressions or accesses unintended context |
| Cross-site scripting (XSS) | Untrusted content is interpreted by the browser as script | Script executes in the application's origin |
| HTML injection | Untrusted content alters HTML structure | Injects unexpected UI elements or content |

Template injection can enable XSS on the client or data leakage/execution on the server, yet not every case follows the same impact chain. HTML autoescape reduces certain XSS risks when rendering values, but cannot fix SSTI if data has already become template source.

## 2. Why inventory the template surface?

Templates are often created and edited by multiple teams. Developers maintain templates in repositories; marketing edits email content; administrators customize pages; tenants may author custom notification templates; support systems let staff insert text snippets. These capabilities expand the number of sources influencing templates.

Inventorying helps organizations:

- Locate where templates are created, stored, selected, compiled, and rendered.
- Distinguish developer-managed templates from user- or tenant-editable templates.
- Identify data and objects passed into the context.
- Detect engines, plugins, helpers, or extensions with privileges exceeding operational needs.
- Verify autoescaping, contextual encoding, and sandboxing mechanisms.
- Link template outputs to recipients, browsers, email systems, or downstream processors.
- Prioritize templates capable of accessing sensitive data or generating content sent to many recipients.
- Track changes to engines, configurations, editing permissions, and template sources.

Even templates edited solely by internal staff require controls. Editor accounts can be compromised, privileges may be overly broad, or content may be synced from external systems. Classify by actual source and effective permissions rather than relying on an "internal" label.

## 3. Common entry points

The template injection surface can reside in product features, operational tools, or content pipelines.

| Entry point | Example | What to inspect |
|---|---|---|
| Preview pages | Previewing emails, invoices, or CMS content | Is preview data concatenated into template source? |
| Custom templates | Users creating email, report, or notification templates | Who may edit, and what syntax does the engine permit? |
| CMS and themes | Themes, layouts, snippets, or widgets | Publishing rights, includes, and resource access permissions |
| Email notifications | Usernames, notes, order details | Is template source fixed or built from data? |
| PDF/report generators | Reports, invoices, shipping labels | HTML/PDF engine and enabled helpers |
| Helpdesk/support | Reply templates, macros, ticket content | Can staff insert expressions or dynamic content? |
| Localization | Language files with placeholders or markup | Who can edit, and how are placeholders processed? |
| Automation/workflow | Notification templates or script-like expressions | Context variables and worker privileges |
| Client-side frameworks | Templates compiled dynamically in the browser | Is data used as template source? |
| File-based templates | Templates loaded from object storage or shared folders | Paths, write permissions, symlinks, and change control |
| Tenant customization | Per-tenant custom templates | Isolation of tenants, permissions, and contexts |

Not all customizable content constitutes template injection. A field storing plain text and rendered strictly as text may never pass through a template parser. Trace dataflow to the compile/render point to determine the real boundary.

## 4. Inventorying engines, versions, and configurations

Every rendering system needs a record of its running engine and configuration. The same template source can behave differently across engines or versions.

Common technologies include:

- **Server-side:** Jinja/Jinja2, Django Templates, Twig, FreeMarker, Velocity, Thymeleaf, Pebble, server-side Handlebars, EJS, Pug, and proprietary platform engines.
- **Client-side:** Handlebars, Mustache, AngularJS template compiler, Vue/React rendering patterns, and browser-side template libraries.
- **Documents/emails:** CMS engines, marketing platforms, reporting systems, PDF renderers, and automation tools.

This list is illustrative; never infer the engine solely from file extensions or syntax visible in a template. Some platforms wrap engines or use similar syntax with different execution mechanics.

### 4.1. Fields to record

| Group | Inventory field | Questions to answer |
|---|---|---|
| Engine | Name, version, package, runtime | Which engine actually renders the template? |
| Configuration | Autoescape, loader, sandbox, extensions, strict mode | How is the engine configured? |
| Template source | Repository, database, CMS, object storage, user | Who can alter the source? |
| Render point | Service, route, job, worker, client code | Where is the template processed? |
| Context | Objects, variables, helpers, filters, globals | What data can the template access? |
| Privileges | Process identity, filesystem, network, secrets | What can the render worker do? |
| Output | HTML, email, PDF, text, JSON, client DOM | Who or what system consumes the output? |
| Controls | Encoding, sandbox, allowlists, isolation, limits | How is impact reduced for untrusted templates? |
| Ownership | Owner team, editor, approver, operator | Who is accountable? |
| Lifecycle | Status, review schedule, version | Is the template still in use? |

### 4.2. Configurations to watch

Review settings enabling templates to access objects, call helpers, include files, import modules, access global variables, or extend syntax. Check whether autoescape is enabled for the output type; some engines do not enable it by default or enable it only on certain loaders.

Record custom extensions/plugins, global functions, filters, tests, and helpers. A helper may access databases, filesystems, HTTP clients, or internal services; if untrusted templates can call it, blast radius expands sharply.

Do not rely on an engine's sandbox as the sole security boundary. Sandboxes can have limitations or behavioral differences across versions; combine process isolation, least privilege, resource limits, and minimal contexts.

## 5. Tracing template sources and dataflows

To assess accurately, map the flow from input sources to template source, context, engine, and output consumers.

A basic flow:

```mermaid
flowchart LR
    USER[User / CMS editor] --> INPUT[Form or API]
    INPUT --> STORE[Template source or data]
    STORE --> ENGINE[Template engine]
    CONTEXT[Render context] --> ENGINE
    CONFIG[Engine config / helpers] --> ENGINE
    ENGINE --> OUTPUT[HTML / Email / PDF / Text]
    OUTPUT --> CONSUMER[Browser / Mailbox / Downstream]
    ENGINE --> LOG[Logs and telemetry]
```

The diagram must distinguish two flows:

1. **Template source:** syntax parsed and evaluated by the engine.
2. **Template data/context:** values passed into defined placeholders or variables.

SSTI risk typically arises when untrusted data enters the first flow. Data in the second flow still requires output-context encoding to prevent XSS, HTML injection, or formatting bugs, yet should never be recompiled into template source.

### 5.1. Controllable data sources

Determine whether template source or template selection can be influenced by:

- Query parameters, request bodies, headers, or cookies.
- Usernames, descriptions, notes, comments, or ticket content.
- Custom fields, tenant names, or customer-entered configurations.
- CMS content, translations, themes, macros, or email templates.
- Uploaded files, items synced from object storage, or fetched from external repositories.
- Webhook events, message queues, or partner system data.

A source may appear trusted initially yet be altered by another workflow. For example, staff-approved data might still contain customer-submitted content. Record provenance and who can modify it prior to rendering.

### 5.2. Template selection and paths

Even when template source is not directly user-entered, a parameter may decide which template is loaded. If template names or paths are concatenated from input, restrict them using allowlisted identifiers rather than arbitrary paths. Examine directory traversal, template includes, loader precedence, and whether one tenant can select another tenant's template.

Never allow clients to pass absolute filenames or filesystem paths as template identifiers. Use server-mapped template IDs pointing to registered sources, checking per-template and per-tenant permissions.

## 6. Template context and privilege scope

The template context is the set of data and objects the engine exposes during rendering. The broader the context, the larger the consequences if template source is compromised.

Examples of overly broad contexts include:

- Entire request or session objects.
- User objects carrying methods or broad data relationships.
- Database clients, ORM sessions, or repositories.
- Configuration objects, environment variables, or secret stores.
- File handles, filesystem helpers, or HTTP clients.
- Service containers, dependency injection containers, or application objects.
- Objects capable of invoking admin functions or mutating state.

Create a small view model containing only fields needed by the template. For example, an order notification email needs only display name, order reference, and confirmed status; there is no need to place the full customer object, session, or database connection into the context.

### 6.1. Minimization principles

- Pass only data values needed for rendering; never pass services or privileged objects.
- Prefer simple, immutable data types.
- Never place secrets, tokens, cookies, passwords, or private keys into the context.
- Do not expose helpers capable of reading files, making network calls, running arbitrary queries, or mutating data unless required.
- Restrict global variables, includes, and property traversal.
- Separate contexts across tenants and template types.
- Isolate rendering workers from the main application process when handling untrusted templates.

Using obscure variable names or hiding attributes is not a security control. Control actual reachability and permissions of passed objects.

## 7. Measures to prevent SSTI

The core defense is keeping template source fixed or allowing only authorized personnel to manage reviewed sources; user data must be passed as variables and never recompiled.

### 7.1. Never concatenate input into template source

Dangerous design pattern:

```python
# Unsafe: input data is concatenated into template source.
template_source = "Hello " + user_supplied_name
template = environment.from_string(template_source)
output = template.render()
```

Safer pattern using a fixed template and passing input as data:

```python
from jinja2 import Environment, FileSystemLoader, select_autoescape

environment = Environment(
    loader=FileSystemLoader("templates"),
    autoescape=select_autoescape(["html", "htm", "xml"]),
)

template = environment.get_template("welcome.html")
output = template.render(display_name=user_supplied_name)
```

The `welcome.html` template is an application-managed asset; `display_name` is data. Autoescape encodes values rendered into HTML contexts according to the engine's capabilities. It does not substitute for encoding in JavaScript, CSS, URL, or special attribute contexts, and cannot fix cases where input became template source.

### 7.2. Never recompile rendered output or user data

Avoid pipelines where rendered output is fed back into the engine as a new template. Never use user content as template names, include directives, expressions, helper names, or engine code snippets. If the product offers dynamic template authoring, treat it as a code-execution feature with its own risk profile and apply an isolated architecture.

### 7.3. Control template loaders

Loaders should read from managed locations with read-only permissions for the rendering process. Restrict paths to a registered set of templates; never let input control file paths, include URLs, or arbitrary template sources. For database-stored templates, enforce edit permissions, version history, approvals, and auditing.

### 7.4. Configure autoescape and output encoding

Enable autoescape for HTML/XML outputs wherever the engine supports it. Inspect filters or helpers that disable escaping such as `safe`, `raw`, `noescape`, or equivalents. Mark content as safe HTML only when produced by a trusted source or passed through a policy-compliant sanitizer.

Autoescape often does not protect every context. For example, inserting data into inline JavaScript, CSS, URLs, or HTML attributes follows distinct rules. Prefer avoiding embedding dynamic data in hard-to-encode contexts; use JSON serialization and safe DOM APIs when passing data to the client.

### 7.5. Reduce privileges and isolate render workers

If customer- or user-editable templates are a mandatory feature:

- Select an engine designed for untrusted templates with a restricted expression language.
- Enable appropriate sandbox/strict modes, without relying on sandboxing alone.
- Pass only a minimal view model; omit services, secrets, and privileged objects.
- Run rendering inside dedicated workers or containers as an unprivileged user.
- Limit CPU, memory, time, output size, and concurrent renders.
- Restrict or disable unnecessary network egress and filesystem access.
- Use read-only filesystems and isolated, short-lived temporary directories.
- Separate tenants and never share contexts or caches across customers.
- Monitor timeouts, errors, helper invocations, and resource usage.
- Maintain moderation, versioning, rollback, and template kill-switch workflows.

## 8. Protecting client-side templates

In the browser, avoid compiling templates from strings containing untrusted data. Prefer templates bundled with application code and pass data via framework bindings or text nodes.

Measures to consider:

- Never invoke template compile/evaluate functions on user-controlled strings.
- Avoid raw HTML insertion APIs such as `innerHTML` when displaying plain text.
- Use `textContent`, safe framework bindings, or appropriate DOM APIs.
- Never apply escape-disabling filters/helpers to untrusted content.
- Review plugins, directives, and custom components capable of interpreting expressions.
- Strip unnecessary dynamic template compilers in production builds.
- Use CSP as a supplementary mitigation, not a replacement for eliminating unsafe template compilation.
- Keep frameworks and template libraries updated and review legacy configurations.

If users are allowed to author rich text, use a maintained sanitizer with an allowlist of elements and attributes. HTML sanitization and template injection prevention are distinct responsibilities; sanitizers should not be relied upon to make arbitrary template source safe.

## 9. Third-party templates, CMS, and editorial workflows

Templates may reside in a CMS, marketing platform, or SaaS service. In such cases, the attack surface includes editor accounts, template management APIs, publish permissions, sync connectors, and preview mechanisms.

Verify:

- Who is authorized to create, edit, preview, publish, and roll back templates.
- Whether author and approver roles are separated for sensitive templates.
- Which variables and helpers templates can access.
- Whether the platform enforces sandboxing or language restrictions.
- Whether edit histories and publisher identities are audited.
- Whether template content is synced over APIs or webhooks.
- Whether a tenant can access another tenant's templates or data.
- Whether template management API keys and tokens are revoked upon offboarding integrations.

Email or notification templates can be sent to massive recipient lists. A bad change can expose personal data, spoof content, or inject unintended links. Require previews with mock data, recipient scope checks, and approvals prior to publishing critical templates.

## 10. Scoped detection and testing of template injection

Discovery should begin with reviews of source code, configurations, and template modification rights. Runtime testing must be performed strictly on approved applications, tenants, and environments.

### 10.1. Static review

Locate dynamic template creation or compilation points, such as:

- Calls to `from_string`, `compile`, `render_template_string`, or equivalent APIs.
- Client-side template compile/evaluate functions.
- Places concatenating request data, CMS fields, or database content into template source.
- Dynamic template names, includes, imports, or loader paths.
- Escape-disabling filters, custom helpers, and objects added to context.
- Upload paths or database records used as templates.

Function names vary across engines. Reviews must follow dataflows and actual interpretation points rather than relying solely on a keyword list.

### 10.2. Configuration and privilege review

Check engine version, autoescape, sandbox, extensions, loader, process identity, filesystem, network egress, secret access, and template edit permissions. Reconcile deployed configurations against documented baselines; staging and production environments may diverge.

### 10.3. Safe runtime checks

In approved test environments, a harmless expression marker—such as simple arithmetic—can verify whether data is evaluated by the engine or displayed strictly as text. Markers must not access objects, files, networks, or system capabilities. Never use payloads aimed at reading secrets, accessing filesystems, or executing commands against production.

A scoped testing workflow:

1. Confirm application, endpoint, tenant, engine, and environment.
2. Identify input sources, template sources, and contexts from code/configs.
3. Verify template edit rights and publish workflows.
4. Confirm autoescape, loaders, helpers, sandboxes, and process permissions.
5. If runtime testing is needed, use harmless markers in staging with mock data.
6. Compare outputs to determine whether data is rendered or interpreted as syntax.
7. Check whether logs, errors, and outputs disclose contexts or configurations.
8. Record sanitized evidence, testing boundaries, and remediation owners.

Never test on templates sent to real customers, never inject test content into bulk emails, and never test expressions capable of accessing system resources. If signs of SSTI appear in production, halt active testing and escalate through incident response.

## 11. Risk prioritization and remediation direction

Risk severity depends on controllability of template source, engine capabilities, context, process privileges, output recipients, and deployment scope.

| Finding | Potential impact | Initial remediation direction |
|---|---|---|
| Request input concatenated into template source | SSTI or client-side template injection | Use fixed templates and pass input as data variables |
| Users can choose arbitrary template paths | Loading out-of-scope or cross-tenant templates | Use template ID allowlists and enforce authorization |
| Context contains services, configs, or secrets | Template can access unnecessary data/privileges | Use minimal view models and remove privileged objects |
| Sandbox disabled or broadly configured | Untrusted templates access unintended functions | Restrict engine and isolate workers across layers |
| Autoescape disabled or bypassed arbitrarily | HTML output can enable XSS | Enable contextual escaping and audit `raw`/`safe` filters |
| Tenant templates share context/cache | Cross-tenant data leakage | Isolate contexts, cache keys, storage, and permissions per tenant |
| Template editors hold unchecked publish rights | Malicious content sent to broad audiences | Separate privileges, add approvals, auditing, and rollback |
| Render worker holds broad filesystem/network rights | Template incidents pivot to other resources | Least privilege, network restrictions, and process isolation |
| Outdated engine/plugins | Known flaws or unsupported behavior | Update, test compatibility, and manage dependencies |
| Logs/previews contain sensitive context data | Exposure of personal info or secrets | Redact, minimize data, and restrict access |

Prioritize highly when external parties can control template source, the engine can reach sensitive objects, or workers run with broad privileges. User-editable templates using a restricted expression language, minimal context, and isolated workers carry lower risk; confirm via configuration and testing.

## 12. Sample template injection surface record

The example below describes an email template using Jinja2. Values are solely for illustrating inventory structure.

```yaml
template_surface:
  id: TPL-EMAIL-001
  name: Order confirmation email
  service: notification-service
  environment: production
  engine:
    name: Jinja2
    version: managed-dependency-version
    output_type: html
    autoescape: enabled-for-html
    sandbox: not-used-for-trusted-static-template
  source:
    type: application-repository
    editable_by: approved-developers
    dynamic_source_from_request: false
    template_id: order-confirmation.html
  render:
    entrypoint: notification-worker
    context_fields:
      - display_name
      - order_reference
      - order_status
    privileged_objects: prohibited
    custom_helpers: none
  output:
    consumer: email-recipient
    sensitive_fields: minimized
    preview_uses_test_data: true
  controls:
    template_path_allowlist: enabled
    output_encoding: html-autoescape
    process_identity: restricted-worker
    network_access: limited-to-required-services
    logging_redaction: enabled
  ownership:
    owner_team: customer-notifications
    security_contact: application-security
  lifecycle:
    state: active
    last_reviewed: "2026-11-28"
  evidence:
    source: repository-config-and-render-flow-review
    validation_status: owner-confirmed
```

During verification, confirm that template source actually loads from the managed repository, request inputs pass strictly as variables, context excludes privileged objects, and the worker reaches only needed services. `autoescape: enabled-for-html` alone does not prove every output position is safe; examine specific contexts and applied filters.

## 13. Lifecycle control and change monitoring

Template sources, engines, and editing permissions evolve over development and operations. Tie inventorying into template creation, editing, preview, publishing, and retirement workflows.

A reference lifecycle:

1. **Register:** identify purpose, owner, engine, template source, and output.
2. **Design:** define context, helpers, permissions, encoding, and editor trust level.
3. **Review:** inspect source, loader, autoescape, sandbox, and dependencies.
4. **Approve:** sign off on critical template changes and recipient scope.
5. **Release:** store version, checksum, or revision and deploy via pipeline.
6. **Operate:** monitor render errors, timeouts, permission changes, and anomalous outputs.
7. **Periodic review:** confirm the template is still needed, along with owner and editor rights.
8. **Retire:** disable template, revoke rights, remove source per policy, and update dependencies.

Changes to monitor include new engines or plugins, version upgrades, disabling autoescape, adding helpers, expanding contexts, changing loaders, storing template sources in databases, adding editors, changing worker privileges, or opening network egress.

Tracking metrics can include:

- Percentage of templates with verified owners and sources.
- Count of render points accepting potentially user-controlled template source.
- Percentage of engines with managed versions and configurations.
- Count of templates with contexts exposing privileged objects or helpers.
- Percentage of HTML templates with autoescape enabled and context-checked.
- Count of tenant-editable templates with sandboxing/isolation and resource limits.
- Count of production template changes backed by approvals and audits.
- Time to handle newly discovered uninventoried templates or engines.

Metrics require explicit scope and denominators. If the catalog omits emails, PDFs, CMS, and client-side renderers, the percentage of reviewed templates does not represent the whole system.

## 14. Template injection surface inventory checklist

- [ ] Located templates across web, email, PDF, CMS, reports, workflows, and client-side.
- [ ] Each template lists engine, version, source, owner, and render point.
- [ ] Separated template source from data passed into context.
- [ ] Request input or tenant content is never concatenated directly into template source.
- [ ] Template selection and loader paths are restricted by IDs/allowlists.
- [ ] Context holds only necessary data, excluding secrets and privileged objects.
- [ ] Helpers, filters, extensions, globals, and includes have been reviewed.
- [ ] Autoescape and output encoding match HTML/XML or target output contexts.
- [ ] Escape-disabling filters and custom HTML content have dedicated controls.
- [ ] Untrusted templates are isolated via sandboxes and process-level controls.
- [ ] Render workers run with least privilege, resource limits, and restricted networking.
- [ ] Tenant templates isolate storage, contexts, caches, and permissions.
- [ ] Editor, preview, publish, and rollback rights are separated and audited.
- [ ] Engines, plugins, and dependencies are updated and version-tracked.
- [ ] Runtime tests use only harmless markers in approved environments.
- [ ] Logs, previews, and outputs do not leak unnecessary secrets or context data.
- [ ] Changes to engines, contexts, helpers, loaders, and permissions are periodically reviewed.

## Conclusion

The template injection surface encompasses everywhere templates are authored, stored, selected, compiled, and rendered, plus the data and privileges accessible to the engine. The critical boundary separates template source from input data: keeping sources fixed, passing data via variables, and applying contextual output encoding prevent data from being interpreted as syntax. For user- or tenant-editable templates, restrict language capabilities, contexts, and helpers while isolating workers with least privilege and resource limits. When the inventory captures engine, source, render point, context, output, and owner, organizations can prioritize hardening template paths affecting critical data or systems.
