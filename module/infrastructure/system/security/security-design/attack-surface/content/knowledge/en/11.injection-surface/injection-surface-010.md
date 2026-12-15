# Server-side template surface

## Learning objectives

After this lesson, you can:

- Explain the role of server-side template engines and identify where templates are compiled, loaded, and rendered.
- Distinguish server-side template injection (SSTI) from cross-site scripting (XSS) and other injection flaws.
- Recognize template sources, input data, trust boundaries, loaders, helpers, and plugins that expand the attack surface.
- Analyze root causes that allow untrusted data to be interpreted as template syntax or expressions.
- Design safe rendering using fixed templates, separated data, auto-escaping, and least privilege.
- Mitigate risks from sandbox escapes, template loaders, includes, side-effecting helpers, and overly permissive engine configurations.
- Control resources, caching, errors, and logging across the template lifecycle.
- Test the server-side template surface within approved scope and track changes.

## 1. What is the server-side template surface?

A **server-side template engine** is a component that uses templates to generate content on the server. Applications commonly combine templates with data to produce HTML, emails, documents, reports, notification content, or configurations.

For example, an application maintains a fixed email template with variables such as recipient name, order code, and support URL. When sending an email, the backend supplies data to the template and renders the final message.

The **server-side template surface** is the set of points through which templates, data, expressions, helpers, plugins, or template configurations can be created, modified, loaded, and executed. This surface includes template admin endpoints, content customization features, file loaders, template directories, caches, compilation pipelines, and components invoking functions during rendering.

A prominent risk is **Server-Side Template Injection (SSTI)**: data controlled by users or untrusted sources is placed where the template engine interprets it as template syntax. Depending on the engine, configuration, and process privileges, SSTI can expose data, access unintended objects, read files, call services, or lead to code execution.

Not every use of data inside a template constitutes SSTI. When a template is a fixed asset and data is passed as values, the engine can handle it in a data context. Risk arises when data becomes template source, expressions, template names, or control directives without an appropriate trust boundary.

### 1.1. Why can template engines be sensitive?

Template engines may support numerous capabilities for presentation needs:

- Variable substitution and property access.
- Conditionals, loops, and arithmetic/logical operations.
- Includes, imports, template inheritance, and macros.
- Filters, helpers, functions, or extensions.
- Accessing portions of contexts or objects passed by the application.
- Loading templates from filesystems, databases, packages, or remote services.
- Compiling and caching templates for performance.

Some engines support only limited expressions; others permit method calls, object access, or code extensions. If untrusted templates can leverage these powerful capabilities, consequences can extend far beyond distorted rendering.

### 1.2. Where templates commonly appear

- Server-rendered web pages.
- Transactional and marketing emails.
- PDF reports, invoices, labels, or documents.
- Admin pages allowing template editing.
- CMS systems, portals, and low-code platforms.
- Notification, webhook, or message templates.
- Dynamically generated configuration files.
- Templates supplied by customers, partners, or tenants.
- Plugin, extension, and theme systems.

HTML templates are not the only ones requiring protection. Email, PDF, or report templates can also access sensitive data or invoke high-privilege helpers.

## 2. Components and trust boundaries

A rendering flow typically passes through several components:

~~~text
Request / Admin / Content source
              |
              v
       Template selection
              |
              v
        Template loader
              |
              v
       Template source
              |
              v
        Compile / cache
              |
              v
       Render + context data
              |
              v
       Helpers / filters
              |
              v
       Output encoding
              |
              v
       HTML / email / document
~~~

Boundaries to identify:

1. Users or tenants submit content to the application.
2. Backend selects the template or template version.
3. Loader reads the template from filesystem, database, object storage, or package.
4. Engine compiles the template into an executable structure.
5. Engine renders using a context containing data and objects.
6. Helpers or plugins perform auxiliary operations.
7. Output is delivered to browsers, email providers, document renderers, or other services.

At each boundary, determine who can write templates, who can select templates, what data enters the context, and which helpers can be invoked. A template stored in a database is not automatically trusted if users or tenants have permission to edit it.

### 2.1. Actors and template sources

| Actor / source | Example | What to verify |
|---|---|---|
| Developer / release pipeline | Templates shipped with source code | Review, code ownership, and release workflow |
| Administrator | Editing emails or content pages | Roles, approvals, audits, and rollback |
| Tenant / customer | Customizing branding or notifications | Tenant isolation, template capabilities, and helper limits |
| Content editor | CMS or marketing tools | Edit permissions and publishing authorization |
| External integration | Partner-supplied templates or themes | Provenance, signatures, versions, and sandboxing |
| Runtime data | User-entered names, descriptions, comments, or fields | Always treated as data, never as template source |

### 2.2. Assets to protect

- Template source and compiled versions.
- Data inside the render context.
- Application secrets, credentials, and configuration details.
- Filesystems, databases, object storage, and networks reachable by the process.
- Helpers, plugins, extensions, and template libraries.
- Output content and recipient identities.
- Template administration and publishing privileges.
- Caches, logs, audit trails, and change evidence.

## 3. Distinguishing SSTI from XSS

SSTI and XSS can appear in the same rendering pipeline yet occur at different stages.

| Concept | Where does it occur? | Core issue | Potential impact |
|---|---|---|---|
| SSTI | Server-side, when template source or expressions are controlled by untrusted input | Input interpreted by the template engine as directives | Server data leakage, object access, helper calls, or RCE depending on engine |
| XSS | Browser, when output is interpreted as script or active content | Output not contextually encoded/sanitized | Script execution inside application origin |
| HTML injection | HTML output altered unexpectedly | Content interpreted as markup | UI defacement, phishing, or enabling XSS |
| Command injection | Server-side, at a shell or command interpreter | Input becomes command syntax | Command execution with process privileges |

An application may avoid SSTI yet remain vulnerable to XSS if rendered data is not encoded properly. Conversely, a template engine may evaluate unsafe template source before producing HTML, even if the final output is encoded.

Auto-escaping generally helps mitigate XSS in supported contexts. It does not prevent SSTI if input has already entered template source and been evaluated as an expression.

## 4. Common causes leading to SSTI

### 4.1. Concatenating input into template source

A common design flaw is constructing a new template by concatenating user-submitted strings and instructing the engine to compile or render that string. Input is then no longer ordinary data; it can be parsed as template syntax.

The safe pattern uses fixed templates and passes data through context. Never recompile user content as a template unless the product genuinely requires that feature and implements a dedicated sandboxed architecture that has been designed, reviewed, and operated accordingly.

### 4.2. Allowing user-supplied expressions

Some features allow users to write expressions, formulas, or display conditions. If expressions pass directly into an expression evaluator with access to application objects or methods, users can exceed the original calculation intent.

When customizable expressions are needed, use an expression language with a small grammar, dedicated parser, operator allowlists, and pure functions. Never use a full template engine or general-purpose programming language just to evaluate a few conditions.

### 4.3. Selecting templates via client-controlled names

A request may send a template name, theme, or locale. If the backend concatenates that name into a loader path or allows picking arbitrary templates, out-of-scope template access, path traversal, or execution of administrative templates can occur.

Use server-mapped template IDs backed by an allowlist. Verify access permissions by tenant and feature; never take filesystem paths directly from requests.

### 4.4. Overprivileged helpers and objects

Templates can access objects placed in context or invoke helpers. If the context exposes service containers, request objects, filesystems, database sessions, process environments, or admin objects, templates can exercise unnecessary privileges.

Pass only curated data and pure presentation helpers. Never pass broadly privileged objects or secret-bearing objects into template contexts.

### 4.5. Templates edited by multiple roles

An admin panel enabling email editing may be used by marketing, support, or tenant admins. If every role can edit templates with identical execution capabilities, content-editing rights effectively grant server-influencing capabilities.

Separate content-editing permissions from permissions to publish templates containing dynamic logic. For customizable content, prefer text fields, themes, and predefined components.

## 5. Template engines and capability levels

Engines differ in syntax, sandboxing, loaders, object access, and helpers. Never infer a safe configuration solely from the engine's name.

| Engine / ecosystem | Common use cases | Areas to review |
|---|---|---|
| Jinja2 | Python web, emails, and reports | Autoescape, sandbox, globals, filters, loaders, and context objects |
| Twig | PHP web applications | Sandbox policies, functions, filters, extensions, and template loaders |
| FreeMarker | Java applications | Object wrappers, exposed methods, template configuration, and trusted template sources |
| Velocity | Java applications | Context objects, tools, directives, and resource loaders |
| Thymeleaf | Java/Spring web | Expression evaluation, dialects, preprocessing, and object contexts |
| Handlebars | JavaScript server rendering | Helpers, partials, context lookups, and HTML escaping |
| Liquid | CMS, commerce, and themes | Filters, tags, custom extensions, and implementation-specific sandbox limits |

This table guides review focus. Actual versions, extensions, and configurations dictate capabilities and risk. Read the security documentation for the engine in use and inspect live application configs.

### 5.1. Inventorying engine capabilities

Record:

- Engine and version.
- Autoescape configuration and escaping strategy.
- Enabled loaders and readable directories/sources.
- Globals, filters, functions, helpers, extensions, and custom tags.
- Object and method access permissions.
- Sandbox or restricted execution mode.
- Compilation and caching behavior.
- Filesystem, network, and environment privileges of the rendering process.

## 6. Fixed template design and data separation

The primary defense is keeping template source in controlled locations and passing inputs as data.

### 6.1. Safe pattern

Pseudocode example:

~~~python
# Template is packaged and reviewed alongside the application.
template = environment.get_template("account-notice.html")

# User values are passed strictly as data.
output = template.render(
    display_name=validated_display_name,
    account_reference=account_reference
)
~~~

The template is selected from a fixed source; data passes through context. The engine can encode values per output context when autoescape is properly configured.

### 6.2. Pattern to avoid

~~~python
# Do not use user content as template source.
output = environment.from_string(user_supplied_content).render()
~~~

This example illustrates an unsafe boundary: user-controlled data is compiled as a template. If a feature requires user-authored templates, use a dedicated design with restricted expressiveness and strong isolation rather than inheriting application privileges.

### 6.3. Data transfer objects for templates

Build a view model or DTO containing only presentation fields:

- Validated display names.
- Non-sensitive reference codes.
- Formatted dates.
- Statuses mapped to display enums.
- Internal URLs generated and validated by the server.

Never pass full domain entities, request objects, database sessions, service locators, filesystem handles, secrets, or objects with side-effecting methods.

### 6.4. Separating data from logic

If users need to customize content, allow editing text segments or selecting predefined components. Keep conditionals, authorization, queries, and system operations in reviewed server code.

A template can be customized for colors, logos, headings, or text paragraphs without needing permission to invoke functions or traverse objects. Product design should minimize the need for arbitrary template source modifications.

## 7. Output encoding and auto-escaping

Template engines typically support auto-escaping, though behavior depends on template type and context.

### 7.1. HTML text and attributes

When rendering data inside HTML text or attributes, apply appropriate escaping. Never disable autoescape globally just to render one special field. If rich text is required, sanitize using a dedicated library with tag and attribute allowlists.

### 7.2. JavaScript and CSS contexts

HTML escaping does not protect every context. Data inserted into JavaScript, CSS, or URLs requires context-specific handling. Ideally, avoid embedding dynamic data in inline scripts or styles; use safe JSON serialization and proper DOM properties.

### 7.3. URL contexts

If templates generate links, validate URL scheme, host, and destination. URL encoding does not block dangerous schemes or redirects to unexpected hosts. Use server-generated URLs or destination allowlists.

### 7.4. Emails and documents

HTML emails can also suffer from HTML injection or spoofed content. PDF renderers or document engines may support links, images, or remote resource fetching. Control URLs, remote resources, and renderer privileges.

### 7.5. Autoescape does not stop SSTI

Autoescape generally governs how data is serialized into output. If input has already become template source, the engine can evaluate expressions before output encoding runs. Prevent compiling untrusted input and configure engines securely from the outset.

## 8. Sandboxing and restricting execution capabilities

Some engines offer a sandbox or restricted environment allowing untrusted templates to perform a bounded set of operations.

Sandboxes can restrict objects, attributes, methods, filters, or functions. However, a sandbox is not an absolute security boundary.

### 8.1. Limitations of sandboxes

- Sandboxes may contain bugs or bypasses in specific versions.
- Custom helpers or extensions may inadvertently expose privileges.
- Passed objects may provide indirect traversal paths.
- Parsers or compilers may carry their own vulnerabilities.
- Unbounded resources can still be abused for DoS.
- Sandboxes may not govern every behavior of external libraries or the host process.

### 8.2. Safe sandboxing principles

If rendering user-controlled templates is mandatory:

- Use a vendor-supported and actively maintained sandbox mode.
- Maintain explicit allowlists for variables, filters, helpers, and operations.
- Omit objects carrying methods or system privileges.
- Run rendering inside separate processes/containers with least privilege.
- Limit CPU, memory, execution time, loop iterations, and output size.
- Block network egress and unnecessary filesystem access.
- Keep application secrets and credentials out of the rendering environment.
- Isolate templates per tenant and prevent cross-tenant access.
- Review sandbox policy changes and re-test after every upgrade.

### 8.3. When a sandbox is unsuitable

If a feature requires only placeholders, simple conditionals, or text formatting, use a restricted data format instead of a full template engine. For instance, define fixed placeholder tokens and substitute validated data; if conditionals are required, use a small grammar and bounded parser.

## 9. Template loaders, includes, and path handling

Template loaders dictate where the engine fetches templates. Loaders may read from packages, filesystems, databases, object storage, or custom sources.

### 9.1. Filesystem loaders

If template names are built from input, path traversal or loading out-of-scope templates can occur. Never concatenate request data into filesystem paths.

- Map template IDs via a server-managed registry.
- Use a fixed root directory and verify canonical paths.
- Reject absolute paths, separators, and traversal components.
- Prevent tenants from reading another tenant's templates.
- Restrict loader directories to reviewed templates only.
- Grant the rendering process read access only to required files.

### 9.2. Includes, imports, and inheritance

Templates can include or inherit from other templates. If child template names are controllable, users can force the engine to load unintended resources or cross tenant partitions.

Use lists of permitted templates, check namespace permissions, and cap include depth. Never allow including arbitrary URLs or templates from user-upload directories.

### 9.3. Database or object storage loaders

A template stored in a database still requires write permissions and a review workflow. Define who can modify records, how versions are published, and how rollbacks occur. For object storage, use dedicated buckets, tight ACLs, versioning, and auditing.

Never allow general users to write into buckets trusted by the runtime loader. Separate user-editable draft zones from published zones readable by the renderer.

### 9.4. Template names and tenant isolation

Template IDs should be scoped per tenant. On retrieval, the server verifies tenant context and owner. Never rely solely on hard-to-guess IDs. Avoid global loaders capable of looking up templates by name without tenant verification.

## 10. Helpers, filters, functions, and plugins

Helpers enable templates to format dates, currencies, URLs, or content. Yet each helper expands the capabilities available to templates.

### 10.1. Prefer pure helpers

Safe helpers take data and return formatted results without side effects—for example, formatting a date or localizing a number string.

Avoid exposing helpers capable of:

- Reading or writing files.
- Running arbitrary database queries.
- Sending HTTP requests.
- Reading environment variables or secrets.
- Executing commands or scripts.
- Modifying permissions or business state.
- Accessing service containers or admin objects.

### 10.2. Allowlisting and review

- Register only helpers required for each template group.
- Validate argument types and bounds.
- Separate helpers for trusted templates from those for user-customized templates.
- Review extensions/plugins like application code.
- Record versions and owners.
- Never allow templates to dynamically download plugins or packages from the Internet.
- Re-check helper side effects and permissions whenever modified.

### 10.3. Context objects

Never place the entire application context into a template. Create view models containing strictly needed data. If the template engine permits accessing object attributes or methods, verify exact reachability and exclude broadly privileged objects.

## 11. Compilation, caching, and template lifecycle

Many engines compile templates into intermediate representations or cache them to lower rendering overhead. Compilation and caching pipelines are also part of the attack surface.

### 11.1. Template compilation

Compile templates only from verified, reviewed sources. If templates are editable, enforce a draft → review → publish pipeline. Never compile arbitrary request content inside a high-privilege production process.

### 11.2. Cache isolation

Cache keys should distinguish template ID, tenant, version, and engine configuration as appropriate. Never share caches in ways that render one tenant's template within another tenant's context.

If caches store compiled templates or serialized objects, control write access and data sources. Caches are not inherently trusted stores.

### 11.3. Invalidation and rollback

When a template is updated or revoked, invalidate caches by version. Maintain the ability to roll back to a previously reviewed revision. Keep audits recording editor, reviewer, version, timestamp, and reason for change.

### 11.4. Dependency and engine upgrades

Upgrading engines, extensions, or parsers can alter syntax, escaping, sandboxing, and object handling. Run template regression, policy, and limit tests after upgrades. Track vendor and dependency security advisories.

## 12. Resource limits and preventing template DoS

Templates can generate massive outputs or consume heavy CPU via loops, recursion, nested includes, complex expressions, or expensive helpers.

Enforce limits:

- Maximum render time.
- Per-job CPU and memory limits.
- Maximum output size.
- Include and inheritance nesting depth.
- Maximum loop iterations or processed items.
- Helper invocation counts and cumulative helper time.
- Context size and object counts.
- Concurrent renders per tenant.
- Timeouts for remote resources if fetching content is supported.

Prevent templates from creating unbounded loops or deep recursion. If an engine lacks execution caps, run rendering inside an isolated worker with hard timeouts and OS/container resource limits.

### 12.1. Queues and workers

PDF rendering, bulk emails, or large reports should execute asynchronously. Workers need explicit concurrency caps, retry limits, and deadlines. A failing template must never trigger infinite retry loops or starve other tenants' queues.

### 12.2. Remote resources

Some renderers fetch images, CSS, fonts, or URLs referenced in templates. This can introduce SSRF or leak data through outbound requests.

Disable network access from renderers if unneeded. If needed, use proxies/host allowlists, block internal IP ranges, and bound response sizes, redirects, and timeouts.

## 13. Governing user-customized templates

A product may allow tenants to customize emails, themes, or page content. Distinguish presentation customization from logic execution.

### 13.1. Safer customization levels

- Editing text strings and labels.
- Choosing logos, colors, and layouts from curated lists.
- Filling predefined placeholders.
- Selecting pre-built components.
- Arranging blocks according to a supported schema.

These operations can be expressed via JSON schemas or constrained content structures, after which the renderer uses fixed templates to produce output.

### 13.2. When arbitrary template source is required

If the product truly requires users to author template source:

- Define the use case and minimum necessary capability level.
- Use an engine/sandbox built specifically for untrusted content.
- Expose only allowlisted variables and helpers.
- Never share processes, secrets, or filesystems with the main application.
- Isolate tenants and versions.
- Cap execution time, memory, output, and concurrency.
- Enforce review, preview, publish, rollback, and auditing.
- Maintain a process to disable templates upon anomalous behavior.

Never let one tenant edit templates shared across other tenants or system-wide templates.

### 13.3. Review and approval

Templates can affect customer emails, security notifications, or legal documents. Control content, recipients, links, displayed data, and publish permissions. Content authors should not automatically hold immediate publishing authority.

## 14. Logging, monitoring, and incident response

### 14.1. Events to log

- Template ID, tenant, version, and engine.
- Template source and loader.
- Actor creating, editing, reviewing, or publishing.
- Compilation and rendering timestamps.
- Context schema or allowed field list at an appropriate level.
- Helpers/extensions invoked per policy.
- Render outcomes, errors, and correlation IDs.
- Duration, CPU, memory, and output size.
- Changes to sandbox, loader, autoescape, or engine configurations.

Do not log full template contexts if they may contain passwords, tokens, PII, or secrets. Do not log rendered emails/documents containing customer data in operational logs without justification and access controls.

### 14.2. Signals worth alerting on

- New or modified template sources outside the publish workflow.
- Tenants attempting to access template IDs belonging to other tenants.
- Sudden spikes in compile errors or render failures.
- Render time, memory, or output size exceeding baselines.
- Helper invocations outside allowlists.
- Loaders accessing unexpected paths or namespaces.
- Renderers attempting outbound network connections against policy.
- Changes to sandbox policies, autoescape, or extensions.
- Templates sending content or URLs to unexpected recipients.

### 14.3. Incident response

1. Identify template ID, version, tenant, actor, and timestamp.
2. Preserve audit logs, source version, engine version, and render configuration.
3. Disable or roll back the suspect template.
4. Halt related render jobs and isolate workers if compromise is suspected.
5. Determine which helpers, files, networks, or secrets the process could reach.
6. Audit sent outputs, recipients, and potentially exposed data.
7. Rotate credentials if renderers could have accessed secrets.
8. Patch engines, extensions, loaders, or contexts; deploy required sandboxes and limits.
9. Re-test with harmless test templates and verify stale versions are no longer active.

If signs of code execution or system access appear, handle as a workload compromise incident, including assessing credentials, filesystems, networks, and connected services.

## 15. Scoped server-side template surface testing

Testing must clearly specify applications, endpoints, template groups, engines, tenants, roles, and environments. Use only harmless test templates, mock data, and side-effect-free helpers. Never attempt sandbox escapes or command execution on out-of-scope systems.

| Category | Verification case | Expected outcome |
|---|---|---|
| Source separation | Is user input passed to the template as data or source? | Input is never compiled as template |
| Template selection | Client requests a template ID outside its tenant | Rejected |
| Expressions | Can user-controlled templates access non-allowlisted objects/methods? | Restricted per policy |
| Autoescape | Data rendered inside HTML contexts | Contextually encoded |
| URL handling | Templates generate links or resource references | Schemes/hosts match allowlist |
| Loaders | Can template names access external files or namespaces? | Loads only permitted templates |
| Include/import | Can templates include out-of-scope resources? | Restricted |
| Helpers | Can templates call side-effecting or broad-privilege helpers? | No non-allowlisted helpers |
| Sandbox | Does restricted environment enforce policy? | Prohibited objects or capabilities unreachable |
| Tenant isolation | Can one tenant read or render another tenant's template? | Rejected |
| Caching | Are compiled templates reused across tenants/versions? | Cache keys and invalidation are accurate |
| Resource limits | Template generates huge output or runs slowly | Bounded; worker recovers cleanly |
| Remote resources | Renderer fetches disallowed URLs | Blocked by egress policy |
| Error handling | Malformed or failing templates | No stack traces, paths, or secrets leaked |
| Logging | Templates/contexts hold PII or secrets | Raw sensitive data excluded from logs |
| Change control | Template publishes or engine configs change | Tracked with owner, review, and audit |

### 15.1. Post-change testing

Re-evaluate when:

- Adding template engines, loaders, or extensions.
- Enabling tenant or user template editing.
- Adding helpers, filters, functions, or objects to contexts.
- Changing autoescape, sandbox, or expression policies.
- Changing filesystems, storage, or template namespaces.
- Changing caches, compilation pipelines, or engine versions.
- Adding preview, PDF, email, or remote resource features.
- Changing editor, reviewer, or publisher privileges.

Each finding must link the template, engine/version, tenant, source, helper/loader, evidence, owner, and re-verification result.

## 16. Example: multi-tenant email templates

Suppose a SaaS platform allows each tenant to customize order notification emails. The platform provides variables such as recipient name, order code, and shipping status.

### 16.1. Design

- Base templates ship with the application and undergo release reviews.
- Tenants modify only text, logos, colors, and ordering of supported blocks.
- Order data passes into a view model holding only display fields.
- Database sessions, request objects, secrets, and service containers are excluded from templates.
- Support URLs and tracking links are generated server-side.
- HTML output is contextually escaped.
- Draft templates are stored separately; only reviewed versions publish.

### 16.2. Rendering flow

1. Backend derives tenant from verified identity and object context.
2. Fetches the tenant's published template version.
3. Verifies the template belongs to that tenant's namespace.
4. Builds a view model from authoritative business data.
5. Renders using the engine and helper allowlist.
6. Enforces render timeout and output size caps.
7. Checks content and recipients against policy.
8. Sends email via provider.
9. Logs audit event with template version and correlation ID.

### 16.3. Risks to prevent

- Tenants modifying template source to access internal objects or helpers.
- Tenants selecting another tenant's template ID.
- Templates injecting links to untrusted hosts.
- Template outputs containing unescaped HTML.
- Renderers fetching remote images from internal addresses.
- Caches mixing compiled templates across two tenants.
- Failing templates causing infinite worker retries or oversized outputs.

### 16.4. Layered controls

| Layer | Control |
|---|---|
| Template authoring | Constrained components/schemas, draft/review/publish |
| Tenant boundary | Per-tenant template IDs and cache namespaces |
| Context | Minimal view models, zero high-privilege objects |
| Engine | Maintained version, autoescape, and helper allowlists |
| Loader | Reads only published templates in permitted namespaces |
| Runtime | Timeouts, memory, output limits, and egress restrictions |
| Delivery | Validated recipients and URLs |
| Operations | Audits, alerts, rollback, and incident response |

## 17. Common mistakes

- **Concatenating input into template source:** turns data into syntax evaluated by the engine.
- **Assuming autoescape stops SSTI:** autoescape governs output, not source injection.
- **Trusting database-stored templates:** database write privileges could alter templates trusted at runtime.
- **Passing full application objects into context:** exposes services, files, databases, or secrets.
- **Trusting sandboxes unconditionally:** sandboxes can have bugs, overly broad helpers, or missing resource limits.
- **Letting clients pick template paths:** creates path traversal and out-of-scope template access.
- **Uncontrolled includes/imports:** templates can load unauthorized content.
- **Registering side-effecting helpers:** templates can trigger actions beyond presentation.
- **Sharing caches without tenant/version keys:** causes leakage or wrong template execution.
- **Omitting render limits:** templates can exhaust CPU, memory, or queues.
- **Letting renderers access the Internet freely:** creates SSRF or data leakage via remote resources.
- **Testing only HTML:** overlooks emails, PDFs, reports, and tenant-customized content.
- **Not auditing publishes:** makes it hard to identify who altered a template and what content was sent.

## 18. Server-side template surface review checklist

- [ ] Engines, versions, owners, and use cases are inventoried.
- [ ] Template source is separated from user-supplied data.
- [ ] Untrusted input is never compiled as template source by default.
- [ ] Template IDs and namespaces are verified per tenant and authorization.
- [ ] Loaders read only approved template sources.
- [ ] Includes/imports and template inheritance are restricted by policy.
- [ ] Context contains only minimal view models, without secrets or high-privilege objects.
- [ ] Helpers, filters, functions, and extensions are allowlisted and reviewed.
- [ ] Autoescape is enabled and configured for the output context.
- [ ] Rich text is sanitized via allowlists if supported.
- [ ] URLs and remote resources are validated; egress is restricted.
- [ ] Sandboxes are configured and tested when processing untrusted templates.
- [ ] Rendering runs with least privilege and no unnecessary secret access.
- [ ] Limits bound time, CPU, memory, output size, include depth, and concurrency.
- [ ] Caches partition by tenant/template version with invalidation/rollback.
- [ ] Templates follow draft, review, publish, and auditing workflows.
- [ ] Render errors never expose stack traces, paths, or secrets.
- [ ] Logs exclude raw contexts or unnecessary personal data.
- [ ] Alerts detect template drift, anomalous helpers, render spikes, and out-of-policy egress.
- [ ] Tests execute within approved scope and after changes.

## Conclusion

The server-side template surface spans template sources, render data, loaders, helpers, plugins, caches, and execution process privileges. SSTI arises when untrusted data is interpreted as template source or expressions; impact depends on the engine, configuration, and runtime rights. Safe design prioritizes fixed templates, separate data binding, minimal contexts, contextual output encoding, loader and helper allowlists, bounded sandboxes, and resource isolation. When templates are governed by tenant, version, owner, and publish workflows, organizations reduce the risk of data leakage, out-of-scope access, and unintended execution from templates.
