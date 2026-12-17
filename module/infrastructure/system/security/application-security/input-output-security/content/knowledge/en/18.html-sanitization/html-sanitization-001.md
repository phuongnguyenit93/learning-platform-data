# When Users Are Allowed to Input HTML

## Objectives

User-submitted HTML can produce rich content such as headings, paragraphs, lists, links, and images. However, HTML is also a structural language that browsers parse to construct the DOM, load resources, and interact with executable contexts. If an application stores or renders untrusted HTML verbatim, that content can alter the page, introduce XSS, load unintended resources, or affect other users.

Therefore, the question is not merely whether a user has permission to submit content. The application must decide which features truly require HTML, who is allowed to use those features, what markup is permitted, where the content will be displayed, and how to control the content before every render.

The default principle is to accept plain text or structured data. Allow HTML only when there is a specific product requirement that cannot be reasonably satisfied with plain text or a safer structured format. When HTML is allowed, the application should accept only a well-defined subset of HTML, use a maintained parser-based sanitizer, and continue enforcing context-aware protection at every output point.

After this lesson, learners will be able to:

1. Identify business cases that genuinely require users to submit HTML.
2. Distinguish between permission to create content and permission to inject arbitrary markup into a page.
3. Choose among plain text, Markdown, structured content models, and restricted HTML.
4. Design tag, attribute, and URL allowlists per feature.
5. Apply a sanitizer at the trust boundary and render controlled content in the appropriate context.
6. Handle user permissions, tenants, shared content, previews, and different output channels.
7. Test for XSS, HTML parser edge cases, pasted/imported content, and sanitizer library updates.

## 1. User-Submitted HTML Is a Product and Security Decision

### 1.1. Why Does HTML Need to Be Controlled?

When a browser receives HTML, it does not display the entire body as a plain text string. It parses tags, attributes, namespaces, URLs, and special content to build the DOM tree. Certain elements and attributes can:

- Create links or navigate users elsewhere.
- Load images, fonts, stylesheets, media, or resources from external servers.
- Create forms or alter how data is submitted.
- Embed documents or content that uses its own parser.
- Attach event behavior or inject data into JavaScript, CSS, or another execution context.
- Alter the UI, obscure content, spoof buttons, or trick users into unintended actions.

A comment stored in the database remains untrusted data. When support staff open an admin page, that content may be rendered inside a higher-privilege session. This is why stored XSS typically has a greater impact than a flaw that only triggers within the sender's own session.

### 1.2. Permission to Submit Content Does Not Mean Permission to Submit Arbitrary HTML

A user may be permitted to:

- Post comments.
- Write product descriptions.
- Submit help content or articles.
- Edit a profile.
- Publish documents for a group or tenant.

These business permissions do not automatically allow them to create arbitrary tags, attributes, scripts, stylesheets, or embedded content. The permission to create a record and the permission to use a high-risk capability are two separate decisions.

Even administrators or internal staff can accidentally paste unsafe content, have their accounts compromised, or create content that affects others. Do not treat privileged roles as a reason to bypass the sanitizer. If a group genuinely needs broader HTML capabilities, separately define the scope, approvers, display locations, and isolation controls.

### 1.3. Evaluate Based on Where Content Will Appear

The same content carries different levels of risk depending on where it is rendered:

| Display Location | Questions to Evaluate |
|---|---|
| Public page | Could the content affect all visitors or brand reputation? |
| Profile page | Could one user impact other users viewing the profile? |
| Admin page | Is the content viewed inside a privileged staff session? |
| Support inbox | Does the content appear in internal tools or customer data handling workflows? |
| HTML email | Email clients have their own parsers and policies; can the content be forwarded externally? |
| Preview or editor | Is the content rendered immediately during input, before saving or approval? |
| Export, PDF, or report | Does the content pass through a different template or renderer? |
| Mobile app/webview | Do the parser and rendering APIs differ from the primary browser? |

You cannot decide to allow HTML based solely on the editor. You must inventory every display point and every system that consumes the content.

## 2. When Should HTML Be Allowed?

### 2.1. Enable Only When There Is a Clear Need

Restricted HTML may be appropriate when a feature needs to preserve presentational semantics such as paragraphs, headings, lists, blockquotes, links, or certain images. For example:

- A knowledge management system allowing authors to format long guides.
- A support tool allowing agents to send replies with lists and links.
- A content platform allowing editors to create formatted articles.
- A collaboration app allowing rich text in descriptions or notes.

In these cases, define the exact feature set. If the product only needs bold, italic, and lists, there is no reason to accept forms, iframes, scripts, styles, or arbitrary resource-loading elements.

### 2.2. When Should Plain Text Be Used?

Plain text is usually appropriate for:

- Names, addresses, identifiers, and UI labels.
- Short comments, statuses, titles, notifications, and descriptions that do not require formatting.
- Search fields, API parameters, and metadata.
- Content used in logs, plain-text emails, or integration systems.
- Fields where markup brings no business value.

When displaying it, use `textContent` or a template engine with auto-escaping. There is no need to run an HTML sanitizer if the application does not allow markup; encoding for the HTML text context is simpler and less risky.

### 2.3. When Should Markdown or Structured Data Be Used?

If users need basic formatting, you can accept Markdown or a structured data model instead of raw HTML.

For example, an editor can store content as defined nodes:

    {
      "type": "document",
      "children": [
        {
          "type": "paragraph",
          "children": [
            { "type": "text", "value": "User guide" }
          ]
        },
        {
          "type": "list",
          "items": [
            { "type": "text", "value": "First step" }
          ]
        }
      ]
    }

The application validates the schema, node types, counts, depth, and values. When rendering, the renderer creates only supported components and elements. This gives the product tighter structural control.

Markdown also requires careful handling. Some parsers allow raw HTML inside Markdown or support extensions that can generate broader HTML than intended. Disable raw HTML if unnecessary, restrict extensions, and sanitize the output HTML if the parser can emit untrusted markup.

### 2.4. Decision Table

| Need | Preferred Option | Conditions |
|---|---|---|
| Short text, no formatting needed | Plain text | Render using textContent or auto-escaping |
| Basic formatting | Restricted Markdown or rich-text schema | Tightly configured parser/renderer; sanitize output HTML if needed |
| Editorial content with lists, links, images | Restricted HTML | Allowlist, parser-based sanitizer, and testing across all render points |
| Embedding widgets or interactive content | Application-managed components | Do not accept raw HTML/JavaScript; use a component registry and dedicated permissions |
| Users request to submit arbitrary HTML | Reject or move to a dedicated isolated environment | Consider only with a dedicated threat model, sandbox, origin, and governance process |

If the need cannot be justified by a specific function, do not enable HTML. Allowing HTML is a security capability that requires an owner, a policy, and a change management process.

## 3. Define Who Is Allowed to Use HTML and Within What Scope

### 3.1. Permissions Must Be Enforced Server-Side

If only certain roles are allowed to create rich content, the server must check permissions on every create, update, import, and publish request. Do not rely on the UI hiding buttons or the editor not exposing an HTML mode.

Permissions should be modeled by action and resource:

- Who can create rich-text content?
- Who can edit published content?
- Who can approve and publish?
- Who can add links or media?
- Who can modify policies or sanitizer configurations?
- Is the content shared within a tenant, a group, or system-wide?
- Can a user edit content belonging to someone else?

Check permissions per resource, not just broad roles. An author might be allowed to edit their own team's articles, but not articles belonging to another tenant.

### 3.2. Distinguish Creators, Approvers, and Viewers

For high-impact content, a workflow such as the following can be used:

1. The author submits content through the editor.
2. The server verifies permissions and validates the schema.
3. The sanitizer generates an HTML version according to the current policy.
4. The content is saved in a draft or pending review state.
5. An authorized reviewer views the preview in a safe environment.
6. After approval, the content is published.
7. When rendering for viewers, the application still uses the controlled output path.

Manual review does not replace a sanitizer. Reviewers may miss parser edge cases or dangerous content hidden inside complex structures.

### 3.3. Restrict by Feature, Tenant, and Audience

An HTML policy should be tied to the content type and usage scope. For example, knowledge base articles might allow lists and links, while comments only allow paragraphs and line breaks. One tenant's content must not use a broader policy to affect another tenant's pages.

Do not use an overly permissive sanitizer configuration across the entire application just because one feature needs rich text. Separate configurations by use case, while keeping the number of policies manageable and covered by tests for each policy.

## 4. Define the Permitted Subset of HTML

### 4.1. Functional Tag Allowlist

A basic rich-text policy might allow only simple semantic and presentational tags, for example:

- Paragraphs and line breaks: p, br.
- Headings within a chosen range: h2, h3, h4.
- Emphasis: strong, em, b, i.
- Lists: ul, ol, li.
- Blockquotes: blockquote.
- Code text: code, pre.
- Links: a, provided URLs pass a dedicated policy.
- Images: img, only when needed and image sources are controlled.

This is only an illustrative set. The application should select the minimum tags actually needed. If the content does not need images, omit img. If headings are not needed, do not allow h1 through h6. Do not expand the allowlist just because a default editor emits many tags.

### 4.2. Groups That Should Normally Be Excluded

Unless there is a dedicated, reviewed design, do not allow user-generated content to include the following groups:

| Group | Examples | Reason |
|---|---|---|
| Scripts and executable content | script, event handlers | Can execute or trigger JavaScript |
| Embedded documents and plugins | iframe, object, embed | Create nested contexts, load resources, and carry separate permissions |
| Forms and submission controls | form, input, button, textarea | Can spoof UI or submit data to different destinations |
| Metadata and document controls | base, meta, link | Can alter the base URL, navigation, or resources |
| Stylesheets | style, link rel=stylesheet | Can alter UI, selectors, and load resources |
| SVG and MathML | svg, math | Have complex parsers and capabilities; require dedicated policies |
| Templates and custom elements | template, custom tag names | Can create unexpected structures or behaviors |
| Media and embedded sources | video, audio, source, track | Can load resources and have distinct behaviors |

Do not assume a tag that is harmless on one page is harmless everywhere. Policies must be based on where HTML is rendered, supported browsers, and relevant parsers.

### 4.3. Per-Tag Attribute Allowlist

Do not allow every attribute on every tag. A policy may allow class or title in certain places, alt and bounded dimensions for images, and href for links after the URL is validated.

Always strip:

- Event attributes matching on*, such as onclick, onerror, or onload.
- Attributes containing executable content or nested HTML.
- style unless there is a CSS sanitizer and a separately evaluated use case.
- srcdoc, formaction, and attributes that can alter submission targets or behavior.
- Unnecessary attributes included merely because they exist in the HTML specification.

For class, map to an application-managed class list or design tokens if classes can affect page stylesheets. Do not allow arbitrary classes that alter components outside the content scope.

### 4.4. URLs Require a Separate Policy

If href or src is allowed, parse the URL using a standard library and validate the scheme. Typically, allow only HTTPS and relative URLs following defined rules. If mailto or tel is needed, handle them under a separate policy.

Do not blocklist a few schemes and accept everything else. Do not validate hostnames using substring matching. For images, prefer uploading through the application's system, storing a file ID, and generating server-managed URLs. External URLs can leak viewer information, track access, or point to content that changes after approval.

For links opening in a new tab, the application can automatically add appropriate rel attributes, such as noopener and noreferrer per policy. Do not trust user-supplied rel values.

## 5. Sanitization Must Be Parser-Based

### 5.1. Why Not Use Regex?

HTML has nested structures, attributes can be quoted in multiple ways, parsers have recovery rules for malformed markup, and certain content invokes nested parsers. Simple regex cannot accurately model browser behavior.

Do not use the following approaches as a sanitizer:

- Removing strings like script or onerror via replace.
- Blocking a list of characters or keywords.
- Using regex to find tags and strip unwanted tags.
- Manually parsing attributes by splitting on spaces or equals signs.
- Assuming valid HTML produced by an editor needs no server checks.

A requester can bypass the editor, tamper with requests, use another client, or supply data through imports/APIs. All HTML data must be processed server-side according to policy.

### 5.2. Use a Maintained Sanitizer Library

Choose an HTML sanitizer library with a proper parser, active maintenance, and explicit allowlist configuration. For example, DOMPurify exists in the JavaScript ecosystem; other platforms have dedicated libraries as well. Evaluate how the library runs in the server environment, its underlying DOM parser version, default configuration, and project security guidance.

The configuration must specify:

- Allowed tags.
- Allowed attributes per tag.
- Allowed URL schemes.
- Handling of link target and rel.
- Handling of class, id, and data-*.
- Whether SVG, MathML, style, or custom elements are allowed.
- Handling of comments, namespaces, templates, and malformed markup.
- Input size and depth limits.

Do not rely on default configurations without reviewing them. A library's default policy may be broad or change across versions. Lock down the configuration to application needs and add regression tests.

### 5.3. A Sanitizer Is Not a Business Validator

A sanitizer decides which markup is retained. It does not verify whether the user is authorized to create the content, whether the content belongs to the right target, whether the length is appropriate, or whether the content violates business rules.

For example, a sanitizer may keep a syntactically valid link, but the server still needs to check article publish permissions, link count limits, or allowed domain policies. Validation, authorization, and sanitization must be implemented as separate controls.

### 5.4. Do Not Arbitrarily Mark Strings as Safe HTML

After the sanitizer returns output, some frameworks require marking the string as trusted or safe to render raw HTML. Do this only immediately after the sanitizer with a defined policy, and do not pass that string through arbitrary transformations afterward.

Do not use generic variable names like safeHtml if it is unclear which sanitizer, version, and policy produced it. If the system needs to track state, use a type or internal wrapper clearly indicating that it came from a sanitizer with a specific configuration. Do not treat database data as trusted merely because it was previously stored.

## 6. Ingestion, Storage, and Display Workflow

### 6.1. Recommended Processing Flow

    User submits content
            |
            v
    Authenticate identity and check resource permissions
            |
            v
    Validate size, schema, and content type
            |
            v
    Determine policy by feature and scope
            |
            v
    Parse HTML and sanitize using allowlist
            |
            v
    Store content with policy/version metadata
            |
            v
    Check read permissions and identify render point
            |
            v
    Render HTML in a controlled HTML context
            |
            v
    Test/monitor and update policy when needed

No step here lets the data choose its own policy or permissions. The server selects the policy based on the endpoint, resource type, and verified permissions.

### 6.2. Where Should Sanitization Happen?

Sanitize on the server at the ingestion boundary before content is stored or distributed to other systems. This ensures all clients and consumers share the same policy. Client-side sanitization can aid previews or editor UX, but it is not a security boundary because requests can be sent directly.

For long-lived stored content, define a strategy for when the policy or sanitizer library changes:

- The original version may be stored in a data area that is never rendered directly, with tightly restricted access, if re-editing or auditing is required.
- Store the sanitized version or regenerate the sanitized version from the original source under the current policy.
- Record the applied policy ID and sanitizer version.
- When upgrading the sanitizer or changing the allowlist, run a re-sanitization and testing workflow before republishing.
- Never serve the original version as HTML under any circumstances.

If both original and sanitized versions are stored, control read access to the original, retention period, backups, exports, and logs. The original may contain dangerous markup and remains untrusted data.

### 6.3. Render According to Each Usage Point

HTML sanitized for an HTML fragment context is still not automatically safe inside JavaScript, CSS, URLs, XML, SQL, or shell commands. Do not insert that fragment into a script string, style, URL attribute, or other statement.

Render points that must be inventoried:

- Article pages and preview pages.
- Admin pages, dashboards, and support tools.
- HTML emails and notifications.
- Exports, PDFs, reports, and forwarded content.
- APIs returning HTML fragments.
- Mobile apps, webviews, or third-party clients.

If a consumer does not need HTML, convert the content into plain text or an appropriate data structure. Do not reuse sanitized HTML merely because it is already available.

### 6.4. Transformations After Sanitization

If the application modifies the string after sanitization—such as appending markup, replacing URLs, changing attributes, running plugins, or passing it through another parser—the result may no longer conform to the original policy. Sanitize after the final transformation step or rebuild through structured APIs and re-verify.

Do not HTML-decode sanitizer output to fix display issues. Do not concatenate raw HTML into sanitized output. Do not treat sanitizer output as permanently safe state.

## 7. Editors, Pasting, Importing, and External Content

### 7.1. The Editor Is Only a Content Authoring UI

A WYSIWYG editor may generate markup matching its UI configuration, but users can modify requests or submit content via another API. Do not rely on the editor to enforce policy. The server must sanitize all ingestion paths.

If the editor supports source mode or pasting HTML, configure it to expose only permitted features. Disable unnecessary plugins, extensions, or toolbars. Still, editor configuration is only a UX control; server-side sanitization remains mandatory.

### 7.2. Pasting from Other Applications

Content pasted from Word, browsers, email, or design tools can contain:

- Inline styles and application-specific classes from the source tool.
- Namespaces, metadata, or comments.
- External links and images.
- Nested or malformed markup.
- Attributes unnecessary for the product.

Convert pasted content into a restricted rich-text model, strip unnecessary metadata, and sanitize the HTML. If the product does not need to preserve complex formatting, convert it to plain text.

### 7.3. Imports and Integrations

HTML content from RSS feeds, CMS platforms, partners, export files, or legacy databases remains untrusted data. Tag its origin and apply the same policy at the import boundary. Do not bypass the sanitizer because a source is considered a partner or internal.

If partner-specific markup must be preserved, build an adapter that transforms it to the internal schema and allowlist. Do not let each consumer handle raw HTML in its own way.

## 8. Separating Content from Application Code

### 8.1. Disallow Scripts and Event Handlers

Disallow scripts, event handler attributes, javascript URLs, or constructs that can turn data into executable code. Do not allow users to create callbacks, handlers, or code blocks that the page can execute automatically.

If the product needs interactive widgets, use application-developed components and a constrained configuration schema. For example, the user selects a chart type and supplies data; the trusted component builds the DOM. Users do not submit JavaScript to drive the component.

### 8.2. CSS and Styles Are a Separate Capability

Do not allow the style attribute or style tags in rich HTML by default. CSS can alter the UI, hide information, or load off-policy resources. If presentation customization is needed, use application-managed classes/design tokens. Allow CSS only through a dedicated policy with a parser, property/value allowlist, and testing when there is a clear product requirement.

### 8.3. SVG, MathML, and Custom Elements

SVG and MathML have complex structures, namespaces, and capabilities. Do not add them to a normal HTML allowlist simply because an editor can produce them. If diagrams or formulas must be displayed, prefer dedicated renderers or components. If accepting those formats is unavoidable, use a sanitizer designed for that specific content type and thoroughly evaluate all attributes, URLs, animations, and parser behaviors.

Custom elements can trigger behaviors registered in the application. Do not allow arbitrary custom element names from user content if the application automatically upgrades components or attaches behaviors.

## 9. CSP, Sandboxing, and Defense in Depth

Sanitization is the primary control for permitted HTML fragments. Other layers can reduce impact if a flaw slips through:

- **Content Security Policy:** restrict sources for scripts, styles, images, fonts, frames, and other resources; avoid configurations that allow unnecessary inline scripts.
- **Trusted Types:** in supported applications, restrict arbitrary strings from reaching dangerous DOM sinks; issue TrustedHTML only through the sanitizer or a trusted module.
- **Iframe sandbox and origin isolation:** consider when displaying low-trust content with a separate permission boundary.
- **HttpOnly, Secure, and SameSite cookies:** reduce certain session-related risks, though they do not prevent UI spoofing or all XSS impacts.
- **Authorization and tenant isolation:** restrict who can create, read, approve, and publish content.
- **Resource limits:** cap HTML size, depth, node count, and processing time.

No single layer replaces the sanitizer. CSP can be misconfigured; Trusted Types does not itself decide what content is permitted; iframe sandboxes can have exceptions; session cookie protections do not prevent every consequence of malicious content.

## 10. Storage, Auditing, and Policy Operations

### 10.1. Metadata to Store

For rich content, consider storing:

- Content ID and owner.
- Tenant or sharing scope.
- Status: draft, pending review, published, or rejected.
- Content type and applied sanitizer policy.
- Sanitizer library version and processing timestamp.
- Creator, approver, and modification timestamps.
- Source version if auditing or re-sanitization is required.

Do not store tokens, cookies, or secrets in metadata. Do not log full HTML if the content may contain personal data or sensitive information.

### 10.2. Allowlist Changes Require Governance

The allowlist is part of the attack surface. Every change should:

1. State the specific product requirement.
2. Identify the new tags, attributes, and schemes required.
3. Evaluate all render points and audiences.
4. Verify the sanitizer library accurately enforces the policy.
5. Add tests for valid content and stripped cases.
6. Undergo security review and risk-based approval.
7. Deploy with versioning and rollback capability.
8. Consider re-sanitizing stored content if the policy changed.

Do not add a tag or attribute just to address a single rendering bug report without understanding its semantics and security impact.

### 10.3. Handling Legacy Content

When legacy content is discovered stored as raw HTML or sanitized under an overly permissive past policy:

- Stop rendering raw content as soon as possible.
- Identify the source, creator, audience, and render points.
- Re-sanitize under the current policy in a test environment.
- Compare before/after content and handle cases requiring re-editing.
- Publish the controlled version.
- Review logs, exports, emails, and backups according to data policy.
- Add regression tests for the discovered flaw.

Do not silently delete or alter business content if preservation requirements apply; use an appropriate migration workflow and notification process.

## 11. Design Examples: Comments and Rich-Text Articles

### 11.1. Short Comments

A comment feature only needs text, line breaks, and possibly an auto-linked URL generated by the application.

Design:

- Accept the comment field as a plain-text string.
- Enforce size limits and schema validation.
- Check permission to post a comment on the resource.
- Store the text in its business form.
- Render via textContent or template auto-escaping.
- If URL detection is needed, parse and create links using a trusted component after validating the URL.

There is no need to allow HTML. If a user submits markup, it is displayed as text or rejected per contract.

### 11.2. Knowledge Base Articles

A knowledge base system needs titles, paragraphs, subheadings, lists, blockquotes, links, and images.

Design:

1. Only author roles are allowed to create articles; the server verifies permissions on the knowledge space.
2. The editor submits a rich-text schema or HTML.
3. The server enforces size limits, parses, and sanitizes using a dedicated article policy.
4. The policy allows necessary formatting tags; URLs must pass the scheme policy; images use system asset IDs.
5. Content transitions to pending review if the audience is broad.
6. Reviewers preview on a page with CSP and a controlled output path.
7. Upon publishing, store the sanitized version along with the policy ID and audit metadata.
8. All other render points such as email, export, or admin pages use dedicated adapters, never passing raw source directly into a sink.
9. When the sanitizer is upgraded, run tests and a version-based re-sanitization workflow.

### 11.3. Partner Content

A partner submits product descriptions as HTML via API. Do not treat partners as an unconditionally trusted source.

- Authenticate the client and verify write permissions to the tenant.
- Validate schema, size, and content type.
- Sanitize according to the product description policy.
- Validate URLs and media references.
- Store origin and policy version.
- Render only inside the controlled product component.
- Monitor content changes and handle cases where the partner sends off-policy markup.

## 12. Testing and Acceptance Criteria

Testing must confirm that the policy is enforced on the server and that sanitizer output does not produce unintended structures. Do not just check whether the returned string contains or omits a specific keyword.

### 12.1. Required Test Groups

| Group | Cases | Expected Outcome |
|---|---|---|
| Allowed tags | Paragraphs, lists, headings per policy | Necessary structure is preserved |
| Forbidden tags | Script, iframe, form, object, embed | Stripped or rejected |
| Attributes | Event handlers, style, srcdoc | Absent from output |
| URLs | Disallowed schemes, malformed URLs, off-policy hosts | Stripped or converted to text |
| Malformed markup | Nested tags, missing quotes, broken entities | Parser/sanitizer handles safely and consistently |
| Namespaces | SVG, MathML, or unsupported namespaces | Stripped per policy |
| Size/scale | Large bodies, many nodes, deep nesting | Bounded before or during processing |
| Permissions | User without rich-content capability or wrong tenant | Request rejected |
| Multiple render points | Preview, admin, email, export, mobile | Each sink uses an appropriate adapter/context |
| Library upgrades | New sanitizer version | Regression suite detects policy changes |

### 12.2. Parser and Browser Testing

- Parse sanitizer output using a parser compatible with the actual environment.
- Inspect the final DOM tree, tags, attributes, and URLs.
- Test malformed markup variants that browsers might auto-repair.
- Test for mXSS and mutations after the browser parses or re-serializes.
- Test pasted editor content and imported data.
- Test across supported browsers and webviews if applicable.
- Verify no off-policy network requests are triggered by images, fonts, or CSS.
- Verify previews do not render raw HTML before server-side sanitization.

Use the sanitizer library's test suite and add tests for the application policy. Test data must run in a controlled environment; never test malicious payloads against real users.

### 12.3. Permission and Workflow Testing

- Users without HTML capability cannot enable source mode via the API.
- Users can edit only content within their permission scope.
- Reviewers cannot accidentally publish an unsanitized raw version.
- Policy changes have an audit trail and approver.
- Tenants cannot use another tenant's stylesheets, assets, or content.
- Legacy content is handled when policies change.
- Logs do not store full payloads or unnecessary secrets.

### 12.4. Acceptance Criteria

Restricted HTML may be allowed when:

- The product need is specifically documented and no simpler structured alternative fits.
- Usage permissions are enforced server-side by user, resource, and scope.
- A minimal allowlist policy for tags, attributes, and URLs is defined.
- A parser-based sanitizer is maintained, configured, and tested.
- No raw HTML path bypasses the sanitizer.
- All render points are inventoried and use the correct output context.
- Content enforces limits on size, depth, and node count.
- Processes exist for review, auditing, policy updates, and re-sanitization.
- Appropriate CSP or additional defense-in-depth layers are in place.
- Integration tests prove output and permissions work properly.

## 13. Common Pitfalls

- **Allowing HTML because the editor supports it:** UI is not a security boundary; requests can be crafted directly.
- **Letting everyone use arbitrary HTML:** permission to create content is not permission to control DOM or code.
- **Using HTML when only text is needed:** unnecessarily increases the attack surface.
- **Assuming Markdown is always safe:** parsers may support raw HTML or extensions generating broad markup.
- **Sanitizing only on the client:** the server must enforce policy because the client can be bypassed.
- **Using regex or blocklists:** cannot model HTML parsers and malformed edge cases.
- **Stripping only script tags:** many other tags, attributes, and URLs create risk.
- **Allowing all attributes on approved tags:** attributes can carry their own semantics and nested parsers.
- **Allowing URLs merely because they are HTML-escaped:** scheme and host must be parsed and checked against policy.
- **Using default sanitizer settings without review:** configurations and defaults can change across versions.
- **Trusting database content as safe:** stored data still originates from untrusted sources.
- **Sanitizing once and transforming arbitrarily afterward:** later steps can introduce off-policy markup.
- **Rendering sanitized HTML inside JavaScript or CSS:** safety applies only to the HTML context.
- **Overlooking admin pages and emails:** stored content can surface across many different sinks.
- **Letting admins bypass all controls:** privileged accounts can be compromised or paste unintended content.
- **Not managing policy versions:** legacy content can become unsafe after library or browser changes.

## 14. Decision and Review Checklist

Before enabling an HTML input feature, confirm:

- [ ] A specific product need requires markup; plain text or a schema cannot adequately satisfy it.
- [ ] User scope, resources, tenants, and audience are defined.
- [ ] Create, edit, approve, and publish permissions are enforced server-side.
- [ ] The editor is not treated as a security boundary.
- [ ] The tag allowlist is minimized to the use case.
- [ ] Attribute allowlists are defined per tag.
- [ ] Event handlers, scripts, forms, iframes, objects, embeds, styles, srcdoc, and unnecessary namespaces are stripped.
- [ ] URLs are parsed and checked for scheme/host; media uses asset IDs or managed sources.
- [ ] A parser-based sanitizer is maintained and explicitly configured.
- [ ] No regex or raw HTML path bypasses the sanitizer.
- [ ] Size, depth, and node counts are bounded.
- [ ] Content is sanitized on the server before storage or publishing.
- [ ] If originals are stored, they have separate permissions and retention, and are never rendered directly.
- [ ] Policy ID and sanitizer version are tracked.
- [ ] All render points including preview, admin, email, export, and mobile have been reviewed.
- [ ] HTML fragments are not reused inside JavaScript, CSS, URLs, XML, or shell contexts.
- [ ] Appropriate CSP/Trusted Types or supplemental controls are in place.
- [ ] Tests cover parser, DOM, URLs, permissions, tenant isolation, and regressions.
- [ ] Processes exist for allowlist changes, library updates, and re-sanitizing legacy content.

Users should only be allowed to submit HTML when a feature genuinely requires structured content, user scope and display locations are defined, and the application can restrict markup with a minimal server-enforced policy. That permission is always permission to use a defined subset of HTML, not permission to inject arbitrary markup into the page. When only text or basic formatting is needed, choose plain text, restricted Markdown, or a rich-text schema; when allowing HTML, use a parser-based sanitizer, verify permissions, and protect every render point in its exact context.
