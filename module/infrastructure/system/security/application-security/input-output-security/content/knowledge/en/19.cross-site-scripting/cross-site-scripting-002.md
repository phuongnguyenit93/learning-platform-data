# Stored XSS via persistently stored data

Stored cross-site scripting (stored XSS) occurs when an application receives untrusted data, persists it, and later renders or inserts it into an executable context in another user's browser. Because the data persists over time, the vulnerability can be triggered repeatedly and affect any user who opens the page, record, or report containing that content.

Within the scope of application input/output controls, stored XSS demonstrates that data does not become trusted simply because it has been written to a database, cache, queue, or file store. Validation on ingestion helps enforce the business contract; on display, the application must still keep data in a text role or handle active HTML with an appropriate sanitizer. Every sink must be protected according to its actual context.

## 1. Lifecycle of stored XSS

A stored XSS flow typically has four stages:

1. **Data source:** a user submits a comment, display name, product description, ticket, profile content, partner-imported content, or file.
2. **Storage:** the application writes the data into a database, search index, cache, message queue, object storage, or reporting system.
3. **Playback:** a web page, dashboard, email preview, admin page, widget, or internal tool reads the data and builds the interface.
4. **Context misinterpretation:** the data is passed into an HTML parser or a DOM sink as though it were markup/script rather than text.

For example, a user submits a display name containing a markup-like string. The API checks the length and saves it to the database. Days later, a support agent opens the admin page; the template concatenates the name into raw HTML. The browser parses the content into markup and may execute active content in the application's origin.

Importantly, the source and the sink may reside in two different features, two different services, or at two different times. The data creator may be a low-privileged user, while the user who triggers it is an administrator with higher privileges. Therefore, stored XSS is often a cross-role trust-boundary issue.

## 2. Commonly overlooked storage sources

Database comment fields are not the only source that can create stored XSS. Consider every place where the application persists content and later displays it:

- User profiles, organization names, filenames, and upload metadata.
- Comments, posts, product descriptions, support tickets, internal notes, and chat content.
- Data imported from CSV, XML, JSON, webhooks, or partner systems.
- Content synchronized across tenants, services, or environments.
- Search results, indexes, caches, drafts, and auto-saved versions.
- Logs, audit events, monitoring pages, operational dashboards, and reports.
- Email templates, notifications, document previews, and HTML exports.

An internal source or a long-existing record is not implicitly trusted. Data may have been created by an older application version, a compromised account, an import process, or another service with weaker controls. When one service receives data from another service, you still must identify who controlled the original value.

## 3. How does stored XSS differ from reflected and DOM-based XSS?

| XSS Type | How data reaches the sink | Example |
|---|---|---|
| Reflected XSS | Data from a request is reflected in the current response | Error page echoes back a query parameter |
| Stored XSS | Data is persisted and rendered in another request or session | A comment is saved and displayed to all viewers |
| DOM-based XSS | Client-side JavaScript reads data from URL, storage, API, or message and passes it into a DOM sink | Widget uses `innerHTML` with data fetched from an API |

These forms can combine. A value is stored in a database, returned to the frontend by an API, and JavaScript reads the JSON and assigns a field to `innerHTML`. Here the data is persistent, while the execution point is in the client-side DOM.

Do not classify a vulnerability solely by how the data was submitted. Trace the source-to-sink path from where data is created, through transformations and storage, to every final point of use.

## 4. Why input validation on ingestion is not enough

Input validation confirms whether data matches the expected type, structure, length, and business rules. For example, a display name might be allowed to contain Unicode letters, quotes, parentheses, and less-than signs. That string may be valid for a name field yet still unsafe if placed into raw HTML.

Do not try to strip characters like `<`, `>`, quotes, or slashes from every input. Blanket filtering can corrupt valid data while still failing to protect every parser. Validate according to the field's semantics, then handle output according to the context at display time.

Example of field contract validation in Node.js:

~~~js
function validateDisplayName(value) {
  if (typeof value !== 'string') {
    throw new Error('displayName must be a string');
  }

  const normalized = value.normalize('NFC').trim();
  const length = Array.from(normalized).length;

  if (length < 1 || length > 80) {
    throw new Error('displayName length is invalid');
  }

  return normalized;
}
~~~

This example illustrates only type checking, normalization, and code-point length limits. Real rules must fit business needs and may also require byte limits. The validated result is still data; it is not yet safe HTML.

## 5. Store data semantically, not HTML-escaped for everywhere

A common mistake is HTML-encoding data upon receipt and storing the escaped string in the database assuming it will be safe everywhere. This mixes business data with a specific output format.

The same value may be used in HTML text, an HTML attribute, a JSON API, an email, a URL, or a report. Each context has different rules. If HTML entities are pre-stored, a JSON API may return escaped strings, or another UI may display them incorrectly or encode them again, causing double-encoding.

In general, store values in their business semantics after necessary parsing, canonicalization, and validation. On output, choose the encoder or API appropriate for the sink. The exception is a feature that intentionally stores sanitized rich HTML; in that case, record the sanitizer policy state/version explicitly and use the value only in the intended HTML fragment sink.

## 6. Rendering stored data as text

If a feature only needs to display text, use an API that does not parse HTML. In the browser, `textContent` inserts the value as a text node:

~~~js
const comment = document.createElement('p');
comment.textContent = record.commentText;
commentList.append(comment);
~~~

Do not use:

~~~js
comment.innerHTML = record.commentText;
~~~

`innerHTML` instructs the browser to parse the string as markup. Stored data can still contain user-controlled content and can cause XSS when rendered.

With server-side templates, enable auto-escaping and pass the field as a data variable:

~~~html
<article class="comment">
  <p>{{ comment.text }}</p>
</article>
~~~

The template syntax is illustrative; confirm that the engine has auto-escaping enabled for HTML text. Do not use `safe`, `raw` helpers, or escape-disabling syntax for untrusted data.

When data is placed into an HTML attribute, use the template's attribute escaping mechanism, always quote the value, and avoid attributes with executable semantics such as `onclick`. For `href` or `src`, also validate the URL scheme/host against policy. HTML attribute encoding does not make a dangerous URL valid.

## 7. DOM sinks and frontends consuming API data

A frontend may receive stored data via a JSON API. JSON serialization only protects JSON syntax; it does not make every field safe to insert into HTML.

Example of a risky flow:

~~~js
const response = await fetch('/api/comments');
const comments = await response.json();

for (const item of comments) {
  const row = document.createElement('div');
  row.innerHTML = item.commentText;
  commentList.append(row);
}
~~~

Safe way to display text:

~~~js
const response = await fetch('/api/comments');
if (!response.ok) throw new Error('Could not load comments');

const comments = await response.json();
const fragment = document.createDocumentFragment();

for (const item of comments) {
  const row = document.createElement('div');
  row.textContent = item.commentText;
  fragment.append(row);
}

commentList.replaceChildren(fragment);
~~~

Sinks to audit include `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `Range.createContextualFragment`, event handler attributes, and library wrappers that may parse HTML. Use `textContent`, `createTextNode`, `value`, or structured DOM APIs when the feature only needs data.

If a UI library exposes an API accepting `dangerouslySetInnerHTML`, `html`, `raw`, or a similar name, treat it as an HTML sink. Do not assume the library cleans the data automatically unless documentation and configuration confirm it.

## 8. When a feature requires rich text HTML

Some products need to allow formatting such as paragraphs, lists, emphasis, or links. In such cases, rendering plain text breaks functionality; a parser-based HTML sanitizer with an allowlist is required.

The sanitizer policy must define:

- Allowed tags, e.g., `p`, `strong`, `em`, `ul`, `ol`, `li`, `blockquote`, and `a`.
- Allowed attributes per tag; strip event handlers like `onclick`, `onerror`.
- Allowed URL schemes in `href`; reject executable or out-of-policy schemes.
- Whether images, SVG, iframes, CSS, or embedded content are allowed.
- How malformed markup, entities, namespaces, and nested content are handled.
- Sanitizer library and policy version; how data is reprocessed when the policy changes.

Do not write a sanitizer with regex or by removing a few suspicious tags. HTML parsers have complex rules for entities, attributes, namespaces, and error recovery for malformed markup. Use a dedicated, maintained, and tested library.

Example with DOMPurify:

~~~js
import DOMPurify from 'dompurify';

const cleanHtml = DOMPurify.sanitize(record.richText, {
  ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
  ALLOWED_ATTR: ['href', 'title']
});

richTextContainer.innerHTML = cleanHtml;
~~~

This example illustrates only a minimal allowlist. Actual configuration must be verified against the library version in use, especially the URL policy in `href`. Only pass the output to the designed HTML fragment sink; do not reuse the sanitized string as JavaScript, CSS, URL, SQL, or shell input.

## 9. Legacy data and policy changes

Stored XSS can outlive the code version that originally created the data. An application may once have rendered safely and later introduced a new page using raw HTML; or a sanitizer previously had a broad allowlist and a bypass was later discovered in the library.

A strategy for persisted data is needed:

- Audit fields that may contain markup and list all current rendering points.
- If HTML-escaped or sanitized forms were stored previously, identify the exact version and context for which that data is valid.
- When a sanitizer vulnerability is found or policy changes, consider re-sanitizing from a trusted original source.
- If the original source is no longer available, handle legacy data conservatively; do not decode HTML entities yourself and pass them raw into the DOM.
- Use migrations or resource-bounded jobs, tracking progress and rollback capability.
- After migration, re-verify admin pages, dashboards, API consumers, and reports.

You cannot assume all stored records have passed through the current validator or sanitizer. The system may hold data from imports, backup restores, legacy APIs, or other services.

## 10. High-risk internal areas

Admin pages and internal tools often hold elevated privileges, so stored XSS there can have greater impact than on a public page. Commonly forgotten sources include:

- Filenames and metadata on upload review pages.
- User agents, request URLs, note fields, or error messages shown in log dashboards.
- Usernames, tenant names, and webhook payloads displayed in support consoles.
- Email contents or tickets previewed in operational systems.
- CSV import results and data from third-party systems.

Log data is also untrusted. A string may be written safely to structured logs, yet a dashboard later renders it as raw HTML. Controls must be applied at the dashboard UI, not only where logs are written.

## 11. Authorization and data isolation

Stored XSS can be created by one user and triggered in another user's session. Therefore, beyond encoding, verify who is permitted to create, edit, and view content:

- Enforce write and edit permissions per record, tenant, and role.
- Apply tenant isolation when querying and rendering; do not allow one tenant to write content into a display area for another tenant outside policy.
- For staff-only content, do not assume all staff have equal permissions; avoid rendering active content in admin pages.
- Restrict sensitive actions to require confirmation or CSRF checks; do not treat hiding UI buttons as authorization.

Authorization restricts who can create or view data, but it does not replace output encoding. A user authorized to create a valid comment should still never be able to execute scripts in another user's browser.

## 12. Defense-in-depth protections

The following layers help reduce impact if a rendering point is left unprotected:

- **Content Security Policy (CSP):** restricts script sources and permitted script behaviors; use nonces or hashes per architecture and avoid allowing arbitrary inline scripts.
- **Trusted Types:** in supported browsers, requires data entering certain DOM XSS sinks to pass through a defined policy, helping catch arbitrary HTML string assignments.
- **Cookie flags:** set appropriate `HttpOnly`, `Secure`, and `SameSite` flags to reduce cookie access or cookie transmission in certain scenarios. `HttpOnly` does not prevent scripts from performing actions on behalf of the user via an active session.
- **Origin isolation:** serve potentially active user content from a separate origin when the product must render risky files or rich content.
- **Dependency updates:** keep frameworks, template engines, sanitizers, and UI libraries updated; audit helpers that mark content as safe.

These layers are defense in depth. CSP does not make `innerHTML` safe; Trusted Types does not replace a sanitizer; an `HttpOnly` cookie does not stop every action a same-origin script can perform.

## 13. Source-to-sink testing for stored XSS

Testing must cover the full lifecycle: data creation, persistence, retrieval, rendering across multiple interfaces, and processing by background tasks. Checking only the response of the record-creation API is insufficient.

Useful test case groups:

- Data containing `<`, `>`, `&`, quotes, and markup-like strings must render literally in text fields.
- Data created by a regular user must render safely when a support agent or admin opens the page.
- Data from imports, webhooks, partner APIs, and legacy records must pass through the same controls at the sink.
- Verify `innerHTML`, `outerHTML`, `insertAdjacentHTML`, raw template outputs, and safe HTML helpers.
- For rich text, test tags, attributes, URL schemes, entities, and malformed markup against the sanitizer.
- Verify JSON API consumers do not turn text fields into raw HTML.
- Check log dashboards, email previews, exports/reports, and widgets that render the same record.
- Test tenant isolation and record access permissions.

In test environments, use harmless canary strings to confirm that data remains text or is properly handled by the sanitizer. You do not need to rely on executing payloads to prove the parser created unexpected markup; you can inspect the DOM tree, attributes, event handlers, and created node types.

When a record is updated or deleted, verify that caches, search indexes, replicas, and previews are also refreshed per policy. If malicious data remains in a copy, it can still be rendered after the primary source has been fixed.

## 14. Common design mistakes

| Mistake | Risk | Proper approach |
|---|---|---|
| Validating only at ingestion | Business-valid data can still contain markup | Encode per context at every sink |
| Assuming data in the database is trusted | User- or external-system-created content remains untrusted | Track provenance and protect on every render |
| Storing HTML-escaped text for all uses | Double-encoding and broken formatting in JSON/email/URL | Store semantically, encode on output |
| Using `innerHTML` for comments or names | Browser parses data as markup | Use `textContent` or template auto-escaping |
| Using regex to strip script tags | Misses HTML structures and dangerous attributes | Parser-based sanitizer with allowlist |
| Sanitizing once and using across contexts | Sanitizer output only suits an HTML fragment under its policy | Use only in designed HTML sinks; encode other contexts separately |
| Auditing only public interfaces | Admin pages, dashboards, and reports may render the same data unsafely | Audit every consumer of stored data |
| Using CSP as a vulnerability fix | CSP can be misconfigured or not cover every sink | Fix source-to-sink and use CSP as defense in depth |

## 15. Implementation checklist

- [ ] List data creation sources and every place data is stored, copied, or synchronized.
- [ ] Identify all rendering points: web pages, admin, dashboards, email previews, reports, widgets, and API consumers.
- [ ] Validate against business schemas; do not rely on character blacklists as a general XSS defense.
- [ ] Store data semantically; do not pre-HTML-encode for all purposes before saving.
- [ ] Use `textContent`, text nodes, or template auto-escaping for text fields.
- [ ] Avoid HTML-parsing DOM sinks with untrusted data; audit library wrappers and raw template helpers.
- [ ] If rich HTML is required, use a parser-based sanitizer, tag/attribute allowlists, and a URL policy.
- [ ] Use sanitized HTML only at HTML fragment sinks; manage sanitizer and policy versions.
- [ ] Have a review/migration plan for legacy data when bypasses are discovered or sanitizers change.
- [ ] Protect dashboards, log viewers, admin pages, and imported data the same as public interfaces.
- [ ] Enforce create/edit/view permissions and tenant boundaries independently of encoding.
- [ ] Consider CSP, Trusted Types, cookie flags, and origin isolation as additional layers.
- [ ] Test the store-retrieve-render lifecycle, caches/indexes, different roles, and all data consumers.
- [ ] Do not log sensitive payloads or unnecessary content during investigations.

Stored XSS does not live solely at data ingestion or data storage; it forms along the path from an untrusted source to a sink that misinterprets the context. Keep data as values in storage, render text with text APIs, and allow rich HTML only through a policy-backed sanitizer. When every interface—especially admin pages, dashboards, and reports—is inspected along its source-to-sink path, persistently stored data will not become unintended executable code.
