# Escaping When Log Viewers Render HTML

Log viewers typically display data produced by many system components: requests, responses, headers, user agents, exceptions, filenames, message contents, events, and metadata from external services. Part of this data can be user-controlled. If a log viewer inserts that content into HTML without encoding for the exact context, a log line can become stored XSS: the payload is written to logs first, and then executes code when staff open the log viewer page.

Logs are data for observation and investigation, not trusted HTML. The fact that data has been written into a logging system, parsed as JSON, or retrieved from a database does not make it safe to render. Keep data as text, use auto-escaping templates or safe DOM APIs, and allow HTML sanitized via an allowlist only when the product genuinely needs rich text.

This lesson falls within output protection for logs. The focus is context-appropriate escaping when a log viewer renders HTML, preventing stored XSS via log data, keeping search/highlight features safe, and testing the entire flow from logging to browser rendering.

## Learning Outcomes

After this lesson, developers will be able to:

- Explain stored XSS in log viewers and why logs are an untrusted data source.
- Distinguish HTML text, HTML attribute, URL, JavaScript, and JSON contexts.
- Use `textContent`, text nodes, and template auto-escaping to display logs.
- Avoid `innerHTML`, `document.write`, and raw HTML for log contents.
- Design log highlighting, filtering, and expansion without constructing HTML from strings.
- Understand why JSON serialization or HTML escaping at ingest time does not replace render-time encoding.
- Use an allowlist-based HTML sanitizer when rich text is necessary.
- Isolate log viewers using appropriate origins, cookies, CSP, and access permissions.
- Test malicious logs across ingestion, storage, API, and browser pipelines.

## 1. Log Viewers Are an XSS Surface

Log viewers are commonly used by operations, support, security, or administrative staff. These pages can display data from thousands of sources and sometimes run on the same origin as internal applications. If a log viewer renders a field as HTML, that data can manipulate the DOM and execute actions in the viewer's browser session.

A typical scenario:

1. A user sends a request with a value containing markup or special content.
2. The application writes that value into access logs, audit logs, or application logs.
3. The log pipeline stores the record and exposes it through an API.
4. The log viewer receives the data and passes the string into the HTML parser.
5. When staff open the page, the browser interprets the content as markup instead of text.

This is stored XSS because the malicious data is persisted first and triggered on a later view. The payload creator might have no access to the log viewer; they only need to get the system to write their data into logs that authorized staff will view.

### 1.1 Why Logs Are Untrusted Even When Coming from Internal Systems

Logs can contain:

- Client-sent URL paths, query strings, and fragments.
- Headers such as `User-Agent`, `Referer`, and custom headers.
- Uploaded filenames or resource names.
- Form contents, comments, or search terms.
- Error messages from external services.
- Webhook payloads and message queue data.
- User, tenant, device, or integration names.
- Strings logged verbatim by another service without validation.
- Metadata from libraries, proxies, or infrastructure.

An internal service may record Internet-sourced data verbatim. Therefore, trust boundaries must be based on origin and policy, not storage location.

### 1.2 Log Viewers Can Have High Privileges

Staff opening a log viewer may be signed into internal systems with broad permissions. If a payload executes in that origin, it can affect the user's session or access data the viewer is authorized to read, depending on other defensive layers.

Do not rely on the log viewer being internal-staff-only. Externally controlled content can still enter via requests, uploads, webhooks, or resource names.

## 2. Escaping at Render Time

Output encoding must happen at the final sink, where data enters a specific context. One value might be placed in HTML text on one page, an HTML attribute on another, or a URL in a link. Each context has different rules.

For example, a string HTML-escaped before being stored in logs might display fine on one HTML page, yet appear as literal entities in JSON exports or get double-encoded in another interface. If a layer decodes it to fix display issues, the data can become dangerous in another sink.

Rules:

- Store logs as data, preferring structured fields.
- Do not turn log messages into HTML during ingestion.
- At render time, identify the exact context and encode at the sink.
- Use framework auto-escaping or DOM APIs that keep data as text.
- Never use raw HTML just because data was escaped at an earlier step.
- Do not arbitrarily decode entities before rendering.

### 2.1 HTML Text Context

If the goal is displaying log contents as text, use text nodes or `textContent`:

~~~js
const message = logEntry.message;
const target = document.querySelector("#log-message");

target.textContent = message;
~~~

The browser renders less-than signs, quotes, and special characters as text content. The string is never parsed into elements or attributes.

In frameworks, use normal interpolation or text bindings with auto-escaping. Do not use raw-HTML insertion APIs for log fields.

### 2.2 HTML Attribute Context

If a log viewer needs to put data into `title`, `aria-label`, or `data-*` attributes, use bindings with fixed attribute names:

~~~js
const row = document.createElement("div");
row.setAttribute("title", logEntry.message);
row.textContent = logEntry.message;
~~~

Attribute names are controlled by the application. Never let log data determine attribute names, especially event handlers such as attributes starting with `on`.

Attribute encoding only protects HTML syntax; it does not validate the semantic meaning of the attribute. When assigning `href` or `src` from log data, separate URL validation is required; ideally, avoid creating navigable links from arbitrary log data.

### 2.3 URL Context

Log viewers sometimes turn URLs in logs into links for investigative convenience. Never put raw untrusted URLs into `href`.

If linking is necessary:

- Parse the URL using a URL parser.
- Allow only appropriate schemes, typically `https` and `http` per policy.
- Consider allowing only allowlisted hosts or domains.
- Reject `javascript:`, `data:`, `file:`, and unnecessary custom schemes.
- Do not automatically navigate to or fetch resources when rendering logs.
- Use appropriate `rel` attributes when opening new tabs.
- Display the original URL as encoded text.

URL validation and HTML attribute encoding are two separate controls. A properly attribute-encoded URL can still point to a disallowed scheme or host.

### 2.4 JavaScript and JSON Context

Never embed log messages directly into JavaScript code via string concatenation. To supply data to the client, return JSON via an API with an appropriate `Content-Type` and a standard JSON serializer.

JSON serialization is not HTML encoding. If embedding JSON inside an HTML script block, use your framework's script-safe helper to prevent the HTML parser from recognizing closing script tags. Prefer loading logs via a dedicated JSON API rather than embedding log bodies inside executable scripts.

Never use `eval` to parse log data or configuration. Use `JSON.parse` followed by runtime validation.

## 3. Sinks to Avoid in Log Viewers

The following APIs can pass strings into the HTML parser or JavaScript engine:

| Sink | Why it is dangerous | Safer alternative |
|---|---|---|
| `innerHTML` | Parses string as HTML | `textContent`, `createTextNode`, `createElement` |
| `outerHTML` | Parses string to replace element | Structured DOM APIs |
| `insertAdjacentHTML` | Parses string and inserts markup | `append`, `appendChild`, text nodes |
| `document.write` | Writes data into HTML parser stream | Create nodes and append |
| `eval` | Evaluates string as JavaScript | `JSON.parse` or fixed logic |
| `Function` constructor | Compiles string into a function | Callbacks or handler allowlist |
| jQuery `html()` | Can parse HTML strings | `text()` or DOM APIs |
| Framework raw HTML API | Bypasses auto-escaping | Default text binding |

Unsafe example:

~~~js
logContainer.innerHTML += "<pre>" + logEntry.message + "</pre>";
~~~

Safe example:

~~~js
const pre = document.createElement("pre");
pre.textContent = logEntry.message;
logContainer.append(pre);
~~~

Do not rely on whether a specific `<script>` tag executes when inserted via `innerHTML`. Other attributes, URLs, and HTML structures can still trigger dangerous behavior.

## 4. Highlighting Search Terms Without Building HTML

Log viewers commonly highlight search terms. A dangerous approach is partially escaping a string and concatenating `<mark>` tags via `innerHTML`. That easily breaks with varied character sets, multiple matches, or pre-transformed data.

Use DOM nodes to split text and highlight:

~~~js
function appendHighlightedText(container, text, query) {
  if (!query) {
    container.append(document.createTextNode(text));
    return;
  }

  const lowerText = text.toLocaleLowerCase();
  const lowerQuery = query.toLocaleLowerCase();
  let cursor = 0;

  while (cursor < text.length) {
    const matchIndex = lowerText.indexOf(lowerQuery, cursor);

    if (matchIndex === -1) {
      container.append(
        document.createTextNode(text.slice(cursor))
      );
      break;
    }

    if (matchIndex > cursor) {
      container.append(
        document.createTextNode(text.slice(cursor, matchIndex))
      );
    }

    const mark = document.createElement("mark");
    mark.textContent = text.slice(
      matchIndex,
      matchIndex + query.length
    );
    container.append(mark);

    cursor = matchIndex + query.length;
  }
}
~~~

This example illustrates creating separate text nodes and `<mark>` elements. In production, specify case-folding rules, Unicode normalization, locale, and overlapping-match handling. Regardless of search algorithm changes, data must always be assigned via `textContent` or `createTextNode`.

Never build an HTML string from prefix, match, and suffix and assign it to `innerHTML`.

## 5. Rendering Structured Logs

Log viewers should receive structured data rather than a pre-rendered HTML string. Example record:

~~~json
{
  "timestamp": "2026-12-12T10:30:00Z",
  "level": "warning",
  "service": "account-api",
  "requestId": "req_82b1d4",
  "message": "Request rejected",
  "fields": {
    "path": "/profile",
    "userAgent": "Example browser",
    "reason": "Invalid input"
  }
}
~~~

The UI constructs each display region from known fields:

- Timestamp rendered as text.
- Level mapped via enum to a fixed CSS class.
- Service name rendered as text.
- Request ID rendered as text or an internal link built from a fixed route.
- Message and field values rendered as text.
- Nested objects displayed via a depth-bounded recursive component.

Never accept an `html` or `renderedMessage` field from the log pipeline and treat it as trusted markup.

### 5.1 Controlling Nested Objects

Log `fields` may be objects or arrays. When rendering:

- Limit depth and element count.
- Check data types before display.
- Create components for objects, arrays, strings, numbers, and booleans.
- Do not invoke arbitrary `toString` or custom formatters on untrusted objects if unexpected logic could run.
- Do not serialize objects into `innerHTML`.
- Do not allow object keys to become HTML tag or attribute names.
- Redact sensitive fields before sending to the UI.

A nested object can contain tokens or personal data. Proper encoding does not replace redaction and authorization.

## 6. Auto-Escaping in Template Engines

If the log viewer uses server-side templates, enable HTML auto-escaping and keep interpolation in default mode.

Conceptual example:

~~~html
<pre>{{ log.message }}</pre>
~~~

In an auto-escaping template engine, the value is encoded for the HTML text context. Exact syntax depends on the engine and configuration.

Avoid mechanisms that bypass escaping:

- `raw` or `safe` filters.
- `mark_safe`.
- `Html.Raw`.
- Template helpers returning `SafeString`.
- Framework raw HTML insertion APIs.
- Component props equivalent to `dangerouslySetInnerHTML`.

Never mark log data as safe merely because it came from a database or log collector. If a field is stored as HTML sanitized under a dedicated policy, verify the exact sanitizer, context, and processing point before permitting raw rendering.

### 6.1 Double Encoding and Misplaced Decoding

Double encoding happens when data is encoded multiple times for the same context. For example, an ampersand can appear as literal entity text if encoded twice.

The fix is not disabling auto-escaping or decoding all entities before rendering. Ensure data is stored as raw text and let the framework encode once at the sink.

If a legacy system stored HTML-escaped logs, use a migration or an adapter with an explicit contract. Never broadly decode those values and pass them into raw HTML. Treat historical data as untrusted and render it as text until a safe conversion process is complete.

## 7. When Is an HTML Sanitizer Needed?

Some log viewers may display rich text generated by another system, such as formatted incident descriptions or content from a ticketing tool. Consider an HTML sanitizer only when the product genuinely needs to preserve markup.

A sanitizer must:

- Parse HTML with a structure-aware parser, not regex.
- Permit only minimal tags such as `p`, `strong`, `em`, `ul`, `ol`, `li`, and `code` if needed.
- Permit only necessary attributes.
- Strip event handlers, `script`, `iframe`, `object`, `embed`, and `form`.
- Validate URL schemes on `href`.
- Strip arbitrary `style` or apply a very narrow property/value allowlist.
- Limit size and nesting depth.
- Use a maintained, updated, and tested library.

Example with DOMPurify:

~~~js
const safeFragment = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "code", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

target.innerHTML = safeFragment;
~~~

This is an illustrative example only. Production configuration must define URL schemes, `target`/`rel`, external link policies, and library version. Where possible, use the sanitizer's Trusted Types integration and produce `TrustedHTML` from the sanitized output. Never create an identity policy that returns input unchanged.

### 7.1 Do Not Reuse Sanitized HTML in Other Contexts

Sanitized HTML is valid only under the HTML policy and HTML sink supported by the sanitizer. Never use it as JavaScript, CSS, URL, SQL, or shell arguments.

Do not modify the string after sanitization by concatenating untrusted data. If content changes are needed, rebuild the fragment and re-sanitize the entire content per policy.

If you only need to display log messages, `textContent` is safer and simpler than a sanitizer.

## 8. Escaping at Log Write Time vs. Render Time Serve Different Purposes

Normalizing or encoding data when logging may be necessary to protect log format integrity, yet HTML escaping should not be used as a general storage format.

### 8.1 Log Injection via CR/LF

A request value containing newlines can make one log event look like multiple lines or enable log forging if the logger writes unstructured strings.

Logging-layer mitigations:

- Use structured logging with separate fields.
- Ensure the logger serializes newlines and control characters per format.
- Limit field lengths.
- Do not concatenate raw input into log prefixes or format strings.
- Attach request ID and data source.
- Redact tokens, credentials, and personal data.
- Do not let users control log level, logger name, or destination.

This protects log integrity and privacy. It does not replace HTML output encoding in the viewer.

### 8.2 Do Not Store HTML Entities as Source Data

If the logger stores HTML-escaped values, other consumers such as JSON exports, CLIs, SIEMs, or search systems may display garbled text or need to decode. A flawed decoding layer can reconstruct a payload and feed it into raw HTML.

Prefer:

- Storing data as structured values matching the log schema.
- Using the logger's JSON serializer or formatter to protect the storage format.
- Encoding per context when rendering in an HTML viewer.
- Encoding separately when exporting to CSV, terminals, or other formats.
- Never assuming one escaping pass works for every consumer.

## 9. URLs in Log Viewers

Logs can contain request URLs, redirect targets, callback URLs, or user-entered links. Displaying URLs as text is safe; turning them into clickable links requires a dedicated policy.

If creating links:

1. Parse the URL via the URL API.
2. Check permitted schemes.
3. Check the hostname if only specific domains are allowed.
4. Reject embedded credentials in URLs.
5. Do not automatically fetch URLs to generate previews.
6. Assign `href` via DOM properties after validation.
7. Apply appropriate `rel` attributes when opening in a new tab.
8. Display the original URL as text for viewer inspection.

Do not automatically linkify every string starting with `http` or `https` via regex. A URL can have spoofed hostnames, embedded credentials, or confusing encodings. Log viewers also must not become SSRF vectors by auto-fetching URLs found in logs.

## 10. Access Permissions and Sensitive Data in Logs

Output encoding prevents data from becoming markup or scripts. It does not prevent unauthorized viewers from reading sensitive data.

Before rendering logs:

- Verify the user is authorized to view the service, tenant, environment, and log category.
- Redact tokens, cookies, passwords, `Authorization` headers, and secrets.
- Limit visible fields by role and purpose.
- Do not return entire raw events if the UI only needs a few fields.
- Separate permissions for searching, viewing details, exporting, and downloading raw logs.
- Audit export operations and access to sensitive logs.
- Limit retention periods and queryable record counts.

A secure log viewer requires authorization, data minimization, and output encoding. These three controls address distinct risks.

### 10.1 Do Not Let XSS Become an Access Path to Other Logs

If the viewer supports opening raw events, downloading JSON, or viewing surrounding context, those endpoints must also enforce authorization. Never assume that because a user saw one log line, they are permitted to view all related events or the entire log file.

## 11. Isolating the Log Viewer

When architecture permits, consider serving the log viewer or log contents from a separate origin, isolating cookies and credentials from critical internal applications.

Additional measures:

- Do not share session cookies with domains serving untrusted log content.
- Use `HttpOnly`, `Secure`, and appropriate `SameSite` cookies.
- Enforce a strict CSP for the viewer.
- Avoid `unsafe-inline` and `unsafe-eval` unless necessary.
- Consider Trusted Types to govern DOM XSS sinks.
- Do not embed raw logs into scripts.
- Restrict viewer API permissions under least privilege.
- Consider sandboxing special content previews.
- Separate raw file downloads from HTML-rendered pages.

Origin isolation reduces blast radius, but does not replace escaping. An XSS on a dedicated origin can still read whatever data the viewer is allowed to load.

## 12. Content Security Policy and Trusted Types

CSP can restrict allowed scripts and reduce the impact of certain XSS bugs. Log viewers should apply a policy tailored to their actual assets and framework.

Consider:

- `script-src` restricting script origins.
- Disallowing `unsafe-eval` without an evaluated need.
- Using nonces or hashes for inline scripts if required.
- `object-src 'none'`.
- `base-uri 'none'` or tight restrictions.
- `frame-ancestors` per embedding policy.
- `connect-src` restricted to APIs the viewer needs.
- `report-to` or `report-uri` connected to violation collection.

Trusted Types can require certain DOM sinks to accept `TrustedHTML` rather than plain strings in supporting browsers. Policies must invoke an actual sanitizer. Never build an identity policy that converts every string into trusted output.

CSP and Trusted Types are defense in depth. Never use them as justification to keep rendering log data via `innerHTML`.

## 13. End-to-End Log Viewer Testing

Testing must trace the full data path:

1. Generate a log entry from untrusted input in a test environment.
2. Verify the logger stores structured data without breaking records.
3. Verify the API returns data per authorization and schema.
4. Open the log viewer via browser automation.
5. Inspect the DOM after rendering.
6. Verify data renders as text without creating elements or event handlers.
7. Test search highlighting, expansion, filtering, and exporting.
8. Check for CSP/Trusted Types violations.
9. Test legacy logs stored prior to viewer changes.
10. Verify access permissions and redaction.

Do not test only a component with a single mock string. Payloads can traverse multiple transformation layers before reaching the browser.

### 13.1 Test Data Categories

- Less-than signs, greater-than signs, ampersands, and quotes.
- Strings resembling HTML tags and event handlers.
- CR, LF, tabs, and control characters.
- URLs with disallowed schemes or hostnames.
- Unicode, combining marks, and bidi characters.
- Very long strings and deeply nested objects.
- JSON containing arrays, nulls, and nested objects.
- Error messages from external services.
- `User-Agent`, `Referer`, and query strings.
- Fields containing synthetic tokens or secrets to verify redaction.

Use test payloads with no side effects and only in controlled environments. Results must confirm zero unexpected DOM nodes, zero script execution, zero unexpected resource requests, and zero leaked sensitive data.

### 13.2 DOM Assertions

Playwright example:

~~~ts
test("log message is rendered as text", async ({ page }) => {
  await page.goto("/internal/logs/test-event");

  const message = page.locator("[data-testid=log-message]");
  await expect(message).toContainText("<sample>");
  await expect(message.locator("img, script, iframe")).toHaveCount(0);
});
~~~

Selectors and fixtures must match the application. Tests should verify both displayed text and actual child DOM nodes. Checking only HTML strings or JSON responses can miss bugs introduced during client-side rendering.

### 13.3 Testing for Zero Network Side Effects

Monitor browser network requests to confirm log payloads do not trigger unexpected image, script, stylesheet, or navigation requests. This is especially valuable when viewers feature URL auto-linking or previews.

## 14. Common Implementation Mistakes

- **Treating logs as trusted internal data:** logs can hold Internet-controlled input.
- **Using `innerHTML` to render messages:** the browser parses logs as markup.
- **Escaping at log write time and marking safe:** data may go to other consumers or get decoded.
- **Using `JSON.stringify` as an HTML encoder:** valid JSON does not mean HTML-safe.
- **Highlighting by HTML string concatenation:** matches or surrounding text can inject markup.
- **Letting log fields control attribute names:** can inject event handlers or alter the DOM.
- **Auto-linking all URLs via regex:** URLs go unchecked for scheme/host.
- **Using `raw`/`safe`/`mark_safe` to fix display issues:** bypasses auto-escaping.
- **Sanitizing via regex:** fails to handle full HTML parsing and malformed markup.
- **Modifying strings after sanitization:** breaks sanitizer guarantees.
- **Testing only new data:** historical logs can still contain legacy payloads.
- **Checking only JSON responses:** misses stored XSS during browser rendering.
- **Using CSP instead of fixing sinks:** policy does not remove the root cause.
- **Skipping redaction:** data may render syntactically safely yet expose secrets.
- **Not checking export/raw-log permissions:** viewers may obtain more data than the UI requires.

## 15. Pre-Release Checklist

- [ ] Logs are treated as untrusted data, even when coming from internal systems.
- [ ] Loggers use structured fields and handle CR/LF/control characters.
- [ ] The log viewer renders messages using `textContent` or template auto-escaping.
- [ ] `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` are not used for log text.
- [ ] `eval` and `Function` are not used to process log data.
- [ ] HTML attributes have fixed names; data never controls event handlers.
- [ ] URLs in logs become links only after parsing and scheme/host validation.
- [ ] Search highlighting builds DOM nodes rather than concatenating HTML strings.
- [ ] Nested objects are rendered per schema with depth/size limits.
- [ ] Unbounded entities or raw events are not serialized into the viewer.
- [ ] HTML-escaped text is not stored as a general log format.
- [ ] Auto-escaping is enabled and not bypassed by `raw`/`safe` helpers.
- [ ] Rich HTML is used only when necessary and processed through an updated allowlist sanitizer.
- [ ] Sanitized output is not modified or reused in other contexts.
- [ ] Secrets and personal data are redacted prior to display.
- [ ] Authorization is enforced across search, detail, export, and raw log endpoints.
- [ ] CSP and Trusted Types are configured as supplemental defense layers.
- [ ] The log viewer is isolated by origin/cookies if architecture requires.
- [ ] Browser tests verify DOM, script execution, and network side effects.
- [ ] Tests cover legacy logs, URLs, headers, error messages, and Unicode.
- [ ] No sensitive data appears in responses, caches, or telemetry outside policy.

## Conclusion

Log viewers are a stored XSS surface because logs can hold data controlled by users or external services. Store logs as structured data and render contents with `textContent` or template auto-escaping. Never pass messages to `innerHTML`, never auto-create links from arbitrary URLs, and never concatenate HTML strings for highlighting. When rich text is truly needed, use an allowlist sanitizer and keep its output within the exact HTML context. Combine authorization, redaction, CSP, Trusted Types, origin isolation, and end-to-end browser tests. Escaping at render time for the final context ensures log data always presents as data rather than becoming markup or executable code.
