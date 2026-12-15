# Stored Content Displayed in the Browser (Stored Output)

Stored output is content saved by an application and later displayed to users in the browser. Content can originate from forms, comments, profiles, messages, filenames, product descriptions, CMSs, support tickets, operational logs, or data synchronized from other systems. Because data may be created by users, staff, partners, or automated jobs, the application must never assume stored content is safe to place into HTML or the DOM.

The quintessential risk is **stored cross-site scripting (stored XSS)**: unsafe content is persisted, then injected into a page where the browser interprets it as executable code or active markup. Unlike bugs confined to a single request, malicious content can persist long-term, be displayed to many people, and appear across multiple screens, including admin dashboards or support systems. Viewers may hold higher privileges than the content creator, amplifying blast radius.

Protecting stored output requires combining data source controls, storage rules, context-aware output encoding, HTML sanitization when business logic truly requires rich text, safe DOM APIs, browser policies, and testing every screen where content is rendered. This lesson covers how to inventory stored data flows, identify rendering points, choose appropriate controls, and monitor changes in the browser surface.

## 1. What Is Stored Output?

Stored output is data written to a store or intermediary system and subsequently read back to construct UI or documents for users. The store may be a database, object storage, search index, cache, message store, CMS, log platform, or vendor system.

Examples:

- Customer-submitted comments and reviews.
- Display names, addresses, profile bios, and about sections.
- Articles, help pages, and announcements in a CMS.
- Tickets, internal notes, and attachments in a support system.
- Filenames, image metadata, document descriptions, and OCR output.
- Data imported from CSV, webhooks, partner APIs, or directory sync.
- Logs, audit events, and error details rendered in dashboards.
- Markdown, HTML, or rich-text content saved for later editing.

The common thread is that data is not necessarily produced by a trusted application. A record sitting in a database only proves the data was saved; it does not prove the data is safe when interpreted by a browser.

## 2. Stored XSS and Related Flaws

Stored XSS occurs when an application persists untrusted data and later displays it in the browser without applying context-appropriate protections. The browser can interpret the content as HTML, attributes, URLs, or JavaScript instead of plain text.

High-level flow:

~~~mermaid
flowchart TD
    U[User, partner or imported data] --> I[Input endpoint]
    I --> V[Validation and storage]
    V --> DB[(Database or content store)]
    DB --> R[Read model / API]
    R --> T[Template or frontend component]
    T --> B[Browser interprets output]
    B --> X[Unexpected markup or script behavior]
~~~

Related categories:

- **Stored XSS:** data is stored and rendered later.
- **Reflected XSS:** data from a request is echoed immediately in the response.
- **DOM-based XSS:** client-side JavaScript passes untrusted data into a dangerous DOM sink.
- **HTML injection:** data alters HTML structure or layout; not all HTML injection executes scripts, yet it can still enable phishing or content alteration.
- **Template injection:** data is evaluated as template expressions or syntax rather than values.
- **Unsafe URL rendering:** links or URL attributes permit out-of-policy schemes or destinations.
- **Content spoofing:** rendered content misleads users about source, status, or action.
- **CSV / spreadsheet formula injection:** stored data exported to spreadsheets can be interpreted by spreadsheet apps as formulas.

A stored output flaw may not appear on the page seen by the creator. It may manifest only on an admin screen, search page, email preview, export, activity history, or support interface.

## 3. Identifying Data Sources and Trust Levels

Do not classify data solely by storage location. Data from an internal database can still originate from a client or partner; staff-entered data can also contain text copied from untrusted emails or websites.

| Source | Example | How to evaluate |
|---|---|---|
| End users | Comments, names, descriptions | Untrusted; constrain and validate per business rules |
| Staff | Support notes, moderation content | May contain copied data; do not assume safe by default |
| Partners | Webhooks, feeds, synced profiles | Authenticate source and schema; still enforce output controls |
| CMS | Articles, banners, rich text | Define editors, workflows, and publish permissions |
| Imports | CSV, XML, JSON, migrations | Validate schema, encoding, and provenance |
| Automated systems | Logs, alerts, OCR, reports | Error strings and metadata can contain untrusted input |
| Vendors | Names, statuses, URLs, descriptions | Record provenance and enforce controls on display |

Attach metadata regarding source, ingestion time, actor or integration, moderation status, and processing rule version. Metadata supports traceability, but does not replace encoding or sanitization at rendering time.

## 4. Mapping Stored Output

To uncover the entire surface, trace both write paths and read paths. Inspecting only input forms misses where data is re-rendered later.

### 4.1. Data Sources and Stores

List:

- Forms and APIs that create or update records.
- CMS and publish workflows.
- Import jobs, webhooks, and connectors.
- Database tables, document stores, and object metadata.
- Search indexes and caches.
- Log platforms, analytics, and ticketing systems.
- Replicas, backups, and historical archives.

### 4.2. Display Points

Find every place data reaches users:

- Detail and list pages.
- Admin dashboards and moderation screens.
- Search pages, autocomplete, and filter results.
- Tooltips, popovers, toasts, and notifications.
- Modals, previews, and rich-text editors.
- HTML emails and email preview views.
- Reports, exports, print views, and downloadable documents.
- Audit log pages, error consoles, and support tools.
- Mobile or desktop apps sharing the same APIs.

### 4.3. Flow Matrix

| Data field | Source | Store | Render points | Output context | Owner |
|---|---|---|---|---|---|
| displayName | Profile form | User DB | Header, member list | HTML text | Account team |
| commentBody | Comment API | Comment DB | Thread, moderation | Plain text or rich HTML | Community team |
| attachmentName | Upload | Object metadata | File list, download | HTML text, header | Document team |
| supportNote | Agent console | Ticket DB | Ticket detail, admin view | HTML text | Support platform |
| productDescription | CMS / partner feed | Catalog DB | Product page, search | Sanitized rich HTML | Commerce team |
| eventMessage | Worker / webhook | Event store | Operations dashboard | HTML text | Platform team |

The matrix should reflect actual rendering points, not just screen names. One field can be displayed across multiple applications with different frameworks and contexts.

## 5. Principle: Context-Aware Encoding on Output

Output encoding converts special characters into forms that the destination context's parser does not interpret as syntax. Encoding must match where the data is placed.

No single encoding function is safe everywhere. HTML text, HTML attributes, JavaScript strings, URL components, and CSS follow different rules. Using the wrong encoder can leave vulnerabilities or corrupt data.

Principles:

1. Keep data as values; do not concatenate it into source code.
2. Identify the exact rendering context.
3. Use template engines or frameworks with auto-escaping.
4. Avoid APIs that insert strings into raw HTML or scripts.
5. If rich HTML is required, use a tightly configured sanitizer.
6. Verify output after passing through all template, component, and DOM layers.
7. Do not pre-encode and persist long-term as if the data were safe for every context.

Validation and output encoding solve two different problems. Validation checks whether data conforms to business rules; encoding prevents data from altering the syntax of the rendering context.

## 6. HTML Text Context

When displaying text inside the content of an HTML element, use text bindings or the template's auto-escape mechanism. Characters significant in HTML such as less-than, greater-than, and ampersand must be encoded per HTML text context standards.

Safe DOM example:

~~~javascript
const label = document.createElement("span");
label.textContent = storedDisplayName;
container.appendChild(label);
~~~

textContent creates text content. The browser does not interpret the string as HTML markup.

Example to avoid:

~~~javascript
container.innerHTML = storedDisplayName;
~~~

innerHTML instructs the browser to parse the string as markup. If the data has an untrusted origin, it can generate unintended elements or attributes.

In server-side templates, use variable-display syntax with auto-escaping enabled. Avoid disabling escaping or marking data as safe just to fix display formatting.

## 7. HTML Attribute Context

Data placed inside HTML attributes must be encoded for the attribute context and always enclosed in quotes using safe template syntax.

For example, a username placed in a title attribute should be rendered via a binding or escaping template engine:

~~~html
<span title="{{ escapedDisplayName }}">Profile</span>
~~~

Do not concatenate strings to build attributes from arbitrary data. Avoid putting untrusted data into attributes with special behavior such as:

- `onerror`, `onclick`, and other event handlers.
- `style` if data can become CSS.
- `srcdoc` or attributes accepting HTML.
- Attributes controlling forms or navigation without an allowlist.

Even when attributes are quoted, using data in event handlers or special attributes still requires dedicated design. Do not use an HTML attribute encoder in place of URL validation or JavaScript encoding.

## 8. JavaScript Context and Configuration Data

Do not insert stored data directly into inline scripts or concatenate it into JavaScript snippets. Data can break out of strings, syntax, or script structure.

Pattern to avoid:

~~~html
<script>
  const profileName = "STORED_DATA";
</script>
~~~

Prefer passing data through safe serialization mechanisms supported by the framework, or fetching JSON via an API and parsing it as data. If embedding JSON into HTML is unavoidable, use a serializer designed for that location and safely handle characters capable of closing script elements according to framework rules.

Do not use `eval`, `Function`, or template compilers to turn stored data into executable code. Configuration data also requires a schema; never let database records define scripts or expressions running with application privileges.

## 9. URL Context and Links

Stored data may be used as `href`, `src`, `action`, or navigation URLs. HTML encoding does not ensure URL safety because schemes and destinations may be inappropriate.

Controls:

- Parse URLs with a standard library.
- Allow only needed schemes, typically HTTPS and defined relative routes.
- Block executable schemes or schemes unsupported by business logic.
- Use origin or hostname allowlists for external links.
- Do not validate URLs using simple string prefixes.
- Normalize hostnames and check ports per policy.
- Define explicitly whether protocol-relative URLs are allowed.
- Open external links with appropriate safe attributes, such as `rel="noopener noreferrer"` when using `target="_blank"`.
- Display the hostname or source so users understand where they are navigating.

For image or document URLs, also check content types, access rights, and loading policies. Do not let a database URL field become an arbitrary mechanism to fetch resources from internal networks.

## 10. CSS Context and Style Attributes

Stored data should not be concatenated directly into CSS, style blocks, or style attributes. CSS has its own syntax, and certain properties can generate content, load resources, or obscure UI elements.

Prefer:

- Selecting classes from an allowlist rather than accepting arbitrary CSS.
- Mapping colors or dimensions via enums or validated values.
- Never concatenating strings into style blocks.
- Never using stored data to construct selectors or stylesheets.
- If the product requires custom themes, defining a narrow schema and applying styles via safe APIs.
- Validating URLs inside CSS per resource policy.
- Limiting the size and number of style options.

No HTML-escaping transformation makes an arbitrary CSS string safe.

## 11. When Is HTML Sanitization Needed?

If the product only needs to display plain text, use text rendering and disallow markup. Use HTML sanitization only when business requirements genuinely demand that users or editors create rich text such as paragraphs, lists, links, or basic formatting.

A sanitizer strips or normalizes disallowed markup according to an allowlist. It differs from output encoding: a sanitizer produces an accepted subset of markup; encoding converts content into text within a context.

### 11.1. Allowlist Configuration

A rich-text configuration might permit only:

- Paragraphs and line breaks.
- Headings at supported levels.
- Ordered and unordered lists.
- Bold, italic, and emphasis.
- Links with permitted schemes and attributes.
- Images when explicitly required and source-controlled.
- Tables if the editor and renderer support them safely.

Do not permit by default:

- Scripts, iframes, or objects.
- Event handler attributes.
- SVG or MathML unless specifically required with specialized controls.
- Forms, embedded documents, or plugin content.
- Arbitrary styles.
- Unsafe URL schemes.
- Attributes unused by business logic.

### 11.2. Selecting and Operating a Sanitizer

- Use a maintained and actively updated sanitizer library.
- Configure a tight allowlist suited to product needs.
- Use the proper version and API for server or browser environments.
- Never write regex-based sanitizers.
- Never skip sanitization for staff- or CMS-created content.
- Test malformed HTML and encoding variants.
- Re-sanitize legacy data when updating libraries or policies if necessary.
- Record policy version and provenance when storing rich-text content.

Sanitizers do not replace authorization, output encoding in other contexts, or URL controls. HTML sanitized for display in the body is not automatically safe when placed inside JavaScript, CSS, or attributes.

## 12. Markdown, Editors, and Rich-Text Content

Markdown is often viewed as readable text, yet renderers can convert Markdown into HTML. Some parsers permit raw HTML, links, images, or extensions. Consequently, stored Markdown is also untrusted input at render time.

Requirements:

- Choose a parser with well-defined behavior that is actively maintained.
- Disable raw HTML if the product does not require it.
- Sanitize HTML after converting Markdown to HTML if raw HTML or extensions are enabled.
- Control link/image schemes and destinations.
- Restrict extensions, embeds, shortcodes, and custom components.
- Do not render Markdown content by concatenating it into templates or scripts.
- Audit preview views, edit views, published views, and notifications.
- Enforce the same policy on server and client, or clearly designate where the authoritative sanitizer runs.

A WYSIWYG editor does not guarantee output safety. Content can be submitted via manual requests or imported from another source, bypassing the editor UI.

## 13. Template Engines and Server-Side Rendering

Template engines help separate data from markup, yet can still introduce vulnerabilities if auto-escaping is disabled, raw syntax is used, or templates are compiled from stored data.

Principles:

- Templates are application-managed assets, not user content.
- Enable auto-escaping by default.
- Use vetted helpers for HTML, URL, and JavaScript contexts.
- Restrict raw HTML helpers and require explicit review.
- Do not let users edit templates with execution capabilities.
- Separate admin templates from user-generated content.
- Test partials, layouts, email templates, and SSR.
- Track template changes like source code changes.

Server-side rendering and hydration can cause content to be interpreted multiple times. A value escaped in initial HTML that is later passed by the frontend into `innerHTML` can still become a vulnerability.

## 14. DOM Sinks and Frontend Frameworks

Stored output can be fetched from APIs and placed into the DOM. Classify sinks by how they interpret data.

### 14.1. Sinks to Avoid with Untrusted Data

- `innerHTML` and `outerHTML`.
- `insertAdjacentHTML`.
- `document.write`.
- `srcdoc`.
- `eval` and `Function`.
- Framework escape bypasses such as raw HTML directives or equivalent attributes.

### 14.2. Preferred APIs

- `textContent` for text.
- `createTextNode` to create text nodes.
- `setAttribute` for allowlisted and context-validated attributes.
- Framework property bindings with auto-escaping.
- Components rendering rich text that has passed through a sanitizer.
- Framework routers and URL builders rather than concatenating URL strings.

Some frameworks auto-escape text interpolation while providing escape hatches for raw HTML. Every escape hatch location must have a justification, owner, sanitizer, and dedicated test.

## 15. Content Types, MIME Sniffing, and File Downloads

Stored content can be served directly from web servers or object storage. If a response has an inappropriate Content-Type, the browser may interpret content unexpectedly.

Controls:

- Set an accurate Content-Type based on verified content type.
- Use `X-Content-Type-Options: nosniff` where appropriate.
- Do not serve untrusted uploads from an origin holding application privileges when origins can be separated.
- Use `Content-Disposition: attachment` for files meant to be downloaded rather than rendered inline.
- Validate filenames and strip control characters from response headers.
- Restrict MIME types and extensions per business logic; never trust client-declared Content-Type.
- Store uploaded files in non-executable areas.
- Enforce access control and download URL checks.
- Use a separate domain for user content if the architecture supports it.

An HTML or SVG file stored and served from the primary origin can execute within the privilege context of that origin. For high-risk file types, consider serving as attachments or from an isolated origin without application cookies and privileges.

## 16. CSV and Spreadsheet Formula Injection

Stored data exported as CSV or spreadsheets can be interpreted by spreadsheet applications as formulas if a cell begins with characters carrying special meaning. This commonly affects names, notes, comments, CRM data, and search results.

Controls:

- Identify which fields can hold user-controlled data.
- Handle values starting with an equals sign or characters spreadsheets may treat as formulas.
- Apply safety rules appropriate to the format and target application.
- Quote and escape delimiters, quotes, and newlines per CSV standards.
- Do not assume quoting cells alone is sufficient to prevent formulas.
- Separate plain data exports from exports with approved formulas.
- Test in the spreadsheet applications users actually rely on.
- Document the format and warnings when data may be opened in spreadsheets.

Prepending prefix characters to force text interpretation can affect data or behave differently across applications. Choose handling intentionally and test with target tools.

## 17. Admin Views, Logs, and Content Displayed to High-Privilege Users

Admin pages frequently aggregate data from many sources and display it to high-privilege users. They are attractive targets if stored content can trigger stored XSS.

Sources to watch:

- Usernames and email addresses.
- Support notes and tickets.
- User-Agent, Referer, and request metadata.
- Filenames, paths, and error messages.
- Webhook payloads and event descriptions.
- Customer-submitted reports.
- Data imported from CRMs or partner systems.

Do not assume internal data or logs are trusted. An attacker can control portions of logged values through requests. When an admin opens the dashboard, those values can be rendered.

Apply the same output encoding and sanitization to admin views. Restrict access permissions, separate origins where appropriate, avoid raw HTML helpers, and test with simulated user-controlled data.

## 18. Caching, CDNs, and Multiple Copies of Content

Stored output can be cached at browsers, CDNs, reverse proxies, API gateways, or service caches. After editing content or updating a sanitizer, stale cached copies may continue to be served.

Determine:

- What content is cached and under which keys?
- Is caching isolated by tenant or user?
- When content is edited or deleted, how are caches purged?
- When sanitizer policy changes, how is legacy data reprocessed?
- Do snapshots, search indexes, and replicas retain old versions?
- Are private responses cached publicly?
- Do service workers or offline caches hold stale content?

Use explicit versioning or invalidation for content and policies. Do not cache responses containing private data in shared locations without controlled design. When remediating stored XSS, locate all copies and distribution paths of the content, not just the primary database record.

## 19. Content Security Policy and Trusted Types

Content Security Policy (CSP) is an additional defense layer restricting sources for scripts, objects, frames, and certain browser behaviors. CSP does not replace output encoding or sanitization.

A strong policy should:

- Prefer nonces or hashes for required scripts.
- Avoid `unsafe-inline` and `unsafe-eval` whenever possible.
- Restrict `script-src`, `object-src`, `base-uri`, and `frame-ancestors`.
- Use report-only mode to observe before enforcing when needed.
- Monitor violation reports and tune in a controlled manner.
- Avoid broad script-source wildcards.
- Audit all subdomains and third-party scripts in the allowlist.

Trusted Types can help control passing strings into certain dangerous DOM sinks in supporting browsers. When enabled, applications must create narrow policies and avoid policies converting every string into trusted HTML. Pair Trusted Types with a maintained sanitizer and framework testing.

CSP or Trusted Types can reduce the impact of certain flaws, but do not make passing untrusted data into `innerHTML` a good design.

## 20. Stored Output Testing Process

Testing must cover write paths, data stores, read APIs, and every rendering screen. Use authorized accounts, data, and environments; do not use real customer data.

### 20.1. Test Matrix

| Scenario | Check | Expected result |
|---|---|---|
| Plain text | Save string with special characters and view again | Displays verbatim as plain text |
| HTML-like text | Save string resembling markup | Creates no unintended elements |
| Rich text | Use markup on allowlist | Only permitted markup renders |
| Disallowed markup | Use out-of-policy tags or attributes | Stripped or encoded per design |
| URL field | Use out-of-allowlist scheme or host | Link rejected or displayed as text |
| Admin view | View user-created content | Content does not execute |
| Search results | Render snippets from stored content | Consistent encoding |
| Markdown | Inspect preview and published view | Raw HTML and links comply with policy |
| Attachments | Open or download file | Accurate Content-Type and disposition |
| CSV export | Open simulated data in spreadsheet | Values not interpreted as unintended formulas |
| Caching | Edit or delete content and reload | No out-of-policy stale content remains |
| Multi-render | Same field on web, email, and admin | Each context protected independently |

### 20.2. Code and Configuration Checks

- Locate `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and framework escape hatches.
- Audit templates with raw output or disabled auto-escaping.
- Audit sanitizers, allowlists, versions, and application points.
- Check response Content-Type, CSP, and `nosniff`.
- Audit places where logs or telemetry render client-controlled data.
- Check CSV exports and file previews.
- Check cache invalidation when content or policies change.
- Verify tests cover admin views and less-used screens.

### 20.3. Safety Boundaries

- Use harmless test strings in controlled environments.
- Never attempt code execution in real users' browsers.
- Never insert payloads into public content or production systems without approval.
- Never access out-of-scope data or accounts.
- Never use scripts collecting cookies or tokens to prove impact.
- Stop if out-of-scope content or user-impacting risk is discovered.
- Capture screenshots, request IDs, and evidence with sensitive data redacted.

## 21. Responding to Discovered Stored XSS

When stored content capable of executing in the browser is detected:

1. Identify affected fields, sources, records, and all rendering points.
2. Identify viewer roles and whether content was shown to admins or other users.
3. Temporarily suspend rendering risky content or switch to safe plain-text rendering per workflow.
4. Locate copies in caches, search indexes, email previews, exports, and replicas.
5. Collect necessary evidence without opening dangerous content in user environments.
6. Fix output encoding, sanitizers, or DOM sinks across all rendering points.
7. Clean or neutralize stored records according to data policy.
8. Purge caches and address distributed copies.
9. Review CSP, sessions, and indicators of anomalous activity if script execution was possible.
10. Notify owners and trigger the appropriate incident response workflow.
11. Add regression tests for the source and all rendering points.
12. Audit legacy data and dependencies to prevent recurrence.

If there is evidence that tokens or sessions were accessed, follow session and credential revocation procedures. Do not assume deleting a single record suffices, since content may have been cached or displayed in multiple places.

## 22. Common Pitfalls

**Trusting data already in the database.** The database does not prove the data source is trusted. Always encode or sanitize by context when rendering.

**Validating only at input forms.** Data can arrive from APIs, imports, webhooks, CMSs, or logs. Control every source and every display point.

**Using HTML escaping for every context.** JavaScript, URL, CSS, and attribute contexts have distinct rules. Use context-appropriate encoders or APIs.

**Sanitizing with regex.** HTML has complex parsers and syntax. Use a maintained dedicated sanitizer.

**Marking content safe to keep formatting.** Escape hatches can bypass default protections. Use only after configured, reviewed sanitization.

**Protecting only user-facing pages.** Admin dashboards, tickets, and logs can render the same data while viewers hold higher privileges. Test every view.

**Storing HTML-encoded data and reusing it everywhere.** The same data may be rendered in HTML, emails, or JSON. Store canonical data and encode at each output point.

**Allowing unrestricted raw HTML in Markdown.** Renderers can emit dangerous markup. Disable raw HTML or sanitize post-render output.

**Assuming HttpOnly or CSP completely solves XSS.** These are supplementary defense layers. Sources and sinks must still be handled properly.

**Forgetting files, CSVs, and logs.** Stored output is not limited to web pages. Inspect downloads, spreadsheets, previews, and operations dashboards.

**Skipping cache purges after fixes.** Stale content may continue to be served. Identify and clear all copies.

## 23. Stored Output Review Checklist

- [ ] Inventoried data sources and all rendering points.
- [ ] Recorded content provenance, owner, and moderation status.
- [ ] Stored data is treated as untrusted until properly processed.
- [ ] Templates enable auto-escaping.
- [ ] HTML text uses text bindings or appropriate encoders.
- [ ] Attributes are quoted and contextually encoded.
- [ ] Data is not concatenated directly into JavaScript or CSS.
- [ ] URLs are parsed and validated by scheme, host, and port against an allowlist.
- [ ] Dangerous DOM sinks are eliminated or strictly controlled.
- [ ] Rich HTML uses a maintained sanitizer with a tight allowlist.
- [ ] Markdown and WYSIWYG editors control raw HTML, links, and extensions.
- [ ] Admin views, search results, notifications, and previews are tested.
- [ ] File uploads are served with appropriate Content-Type and Content-Disposition.
- [ ] CSV exports enforce formula injection controls.
- [ ] CSP and Trusted Types are configured as defense in depth.
- [ ] Logs and dashboards do not render raw untrusted data.
- [ ] Caches, search indexes, and replicas have invalidation mechanisms.
- [ ] Regression tests exist for each source-to-render path.
- [ ] Procedures exist to handle risky records and revoke sessions if needed.
- [ ] Changes to frameworks, sanitizers, or templates trigger re-review.

## 24. Required Deliverables

A stored output review should produce:

1. **Stored data inventory:** sources, stores, owners, provenance, and content types.
2. **Source-to-render map:** which APIs, services, templates, and DOM sinks each data field passes through.
3. **Context matrix:** HTML text, attribute, JavaScript, URL, CSS, email, CSV, and file responses.
4. **Encoding policy:** encoders or safe APIs used for each context.
5. **Sanitization policy:** rich-text allowlists, sanitizer versions, and update workflows.
6. **DOM sink register:** locations of raw HTML or framework escape hatches, justifications, and controls.
7. **Browser security configuration:** CSP, Trusted Types, Content-Type, and `nosniff`.
8. **Cache and retention plan:** where copies exist, invalidation, and handling legacy content.
9. **Test evidence:** positive/negative cases for user views, admin views, exports, and previews.
10. **Incident procedure:** containment, data cleanup, cache purge, session review, and regression tests.
11. **Exception register:** required HTML content, legacy renderers, and remediation plans.

Deliverables must trace data to its source, store, rendering point, browser context, and accountable owner. Whenever a new field is added to a CMS, API, or dashboard, teams can identify where it is displayed and protect each context accurately.

Stored output is an attack surface spanning the entire data lifecycle. When stored content is treated as untrusted, output is contextually encoded, rich text is intentionally sanitized, DOM sinks are controlled, and every display point is tested, organizations can reduce stored XSS, content spoofing, and abuse of stored content in the browser.
