# Framework Auto-Escaping and Bypass Points

Modern UI frameworks typically encode data automatically when rendering templates. Auto-escaping ensures user-supplied strings are displayed as text rather than interpreted by the browser as HTML or JavaScript. This is an important defense layer against cross-site scripting (XSS), but it is only safe when data flows through the proper rendering mechanism and the right context.

Vulnerabilities commonly appear at points where the application explicitly bypasses default protections: inserting raw HTML, marking data as "safe", using DOM APIs that accept HTML strings, placing data into URLs or JavaScript, or concatenating templates via strings. A value already escaped by a framework in HTML text can still be dangerous when placed into a URL, CSS, JavaScript, or another sink.

This lesson belongs to the scope of designing controls for untrusted data at output. The goal is to understand what framework auto-escaping protects, identify bypass points, and select safe rendering approaches matching the exact context.

## Learning Outcomes

After this lesson, developers can:

- Explain where auto-escaping operates and its limitations.
- Distinguish HTML text, HTML attributes, URLs, JavaScript, CSS, JSON, and DOM sinks.
- Identify APIs or syntax that disable default framework protections.
- Render untrusted text using safe bindings/templates.
- Allow formatted HTML only after processing through an allowlist-based sanitizer.
- Validate URL schemes, avoid inserting data into scripts, and mitigate DOM-based XSS.
- Design tests to detect bypasses in templates, components, SSR, and client-side rendering.

## 1. What auto-escaping protects

When a template renders untrusted data in an HTML text node, the framework can replace characters with syntactic meaning by their corresponding entity forms. For example, a less-than character is displayed as text instead of opening an HTML tag.

General example:

~~~html
<p>{{ userComment }}</p>
~~~

If the framework supports auto-escaping and the template is in an HTML text context, user-submitted content is displayed as text. A string containing a script tag will not be turned into a script element by the browser simply because it appeared in the variable.

Auto-escaping typically has these characteristics:

- Applied when a template renders variables in certain known contexts.
- Handles special characters according to the rules of the supported context.
- Does not validate whether the data conforms to business rules.
- Does not strip HTML or scripts from the original data.
- Does not protect every DOM API, every string concatenation, or every JavaScript, CSS, and URL context.
- Can be disabled or bypassed by syntax and APIs that mark content as safe.

Therefore, auto-escaping is a protection layer at the render sink. It does not turn data into "trusted" data for use everywhere.

### 1.1 Escaping differs from sanitizing

These two operations serve different purposes:

| Mechanism | Purpose | Outcome |
|---|---|---|
| Output encoding / escaping | Prevent characters from being interpreted as syntax at a specific sink | Content is displayed as data |
| Sanitization | Allow a subset of structured content after removing disallowed parts | Certain safe tags and attributes may be preserved |
| Validation | Check whether data conforms to structure and business rules | Value is accepted or rejected |
| Canonicalization | Convert equivalent representations to a canonical form per policy | More consistent comparison and decisions |

If users submit plain text, rendering via auto-escaping bindings is usually sufficient. If the product allows users to author formatted HTML content, a dedicated sanitizer is required before passing it to an HTML sink. Do not use HTML escaping as a way to sanitize, and do not use an HTML sanitizer for JavaScript, URLs, or SQL.

## 2. Context determines the encoding method

The browser parses data differently depending on where it appears. An escape function used for HTML text is not necessarily safe when placed into an attribute, URL, or script.

| Context | Preferred handling | Key considerations |
|---|---|---|
| HTML text node | Template/framework auto-escaping | Rendered as text |
| HTML attribute | Known attribute binding, quoted and appropriately encoded | Avoid dynamic attribute names and event handlers |
| URL / `href` / `src` | Parse URL, check scheme/host, then assign via property/binding | HTML escaping does not block `javascript:` |
| JavaScript | Pass data via data binding or safe JSON serialization | Avoid concatenating data into script code |
| CSS | Use allowlisted classes or enum values | Avoid inserting untrusted strings into CSS |
| JSON | Standard JSON serializer | Valid JSON can still become XSS if inserted improperly into HTML |
| DOM HTML sink | Avoid HTML strings; use `textContent` or node APIs | `innerHTML` and similar sinks require special controls |
| SQL | Parameterized queries | HTML escaping does not protect SQL |
| Shell | Invoke executable with separate arguments, do not build command strings | HTML escaping does not protect the shell |
| Log | Structured logging and control-character handling | Do not log raw payloads or secrets |

### 2.1 HTML text node

This is the context where most template engines' auto-escaping works best. Use ordinary interpolation or bindings to render data as text.

Do not manually escape before passing data into a template if the framework already auto-escapes. Doing so can cause double-encoding, making users see entity strings instead of intended characters. Keep data as data and let the framework encode at render time.

### 2.2 HTML attribute

When assigning values to attributes, use a binding for a fixed attribute name and let the framework handle encoding. Always use quoted attribute syntax in static HTML templates.

Do not place data into attribute names, tag names, or event handler names. Attributes starting with `on` such as `onclick` can contain JavaScript code; do not allow users to control them.

A value already escaped for an attribute still requires validation based on the attribute's semantics. For example, a value assigned to `href` must have its URL scheme and host checked. Encoding quotes does not make a dangerous URL safe.

### 2.3 URLs and navigation attributes

If user data determines a URL, parse the URL with a standard library and validate scheme, host, port, and path against policy.

- Allow only necessary schemes, typically `https` or a small published set.
- For internal links, consider accepting only relative paths belonging to known routes.
- If only certain hosts are permitted, check the hostname after parsing and canonicalization.
- Do not use raw URL strings from requests as navigation targets.
- Encode individual path segments or query parameters when building URLs.
- Re-check URLs after redirects if the application fetches resources from those URLs.

The `javascript:` scheme is not made safe merely because the string has been HTML-escaped. URLs such as `data:` or other schemes also require clear policy rules.

Example:

~~~ts
function safeProfileLink(raw: unknown): string {
  if (typeof raw !== "string") {
    throw new Error("Invalid URL");
  }

  const url = new URL(raw);

  if (
    url.protocol !== "https:" ||
    url.hostname !== "profiles.example.test" ||
    url.username !== "" ||
    url.password !== ""
  ) {
    throw new Error("URL is not allowed");
  }

  return url.toString();
}
~~~

This is an example of a fixed-host allowlist. Production applications must specify port, redirect, IDN, IP address, and relative URL rules according to the use case. If the server fetches URLs on behalf of users, additional SSRF controls must be applied.

## 3. Common bypass points in frameworks

Bypasses occur when the application tells the framework to treat data as HTML or trusted content, or passes data into an API that does not apply auto-escaping.

### 3.1 Raw HTML rendering APIs

APIs such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` instruct the browser to parse strings as HTML. If the string contains untrusted data, earlier template auto-escaping no longer protects the new sink.

Dangerous example:

~~~ts
element.innerHTML = userComment;
~~~

Safer approach when only text is needed:

~~~ts
element.textContent = userComment;
~~~

If UI structure must be created, use `createElement` and `textContent` for each node instead of concatenating HTML strings.

Other HTML sinks that must be audited include:

- React: `dangerouslySetInnerHTML`.
- Vue: `v-html`.
- Angular: `innerHTML` binding and trust-bypass APIs.
- Server-side template engines: syntax marking strings as `safe` or `raw`.
- DOM manipulation libraries with methods accepting HTML strings.

API names vary by framework, but the risk is identical: data is promoted from text to markup.

### 3.2 Marking data as safe or trusted

Many frameworks provide mechanisms to mark a string as safe to bypass escaping. These may be named `SafeString`, `mark_safe`, `safe`, `raw`, `Html.Raw`, `trustAsHtml`, or similar APIs.

Do not use these mechanisms to "fix" rendering issues, avoid double-encoding, or make user data appear formatted. Marking something trusted does not sanitize its content.

Use only when:

- Content is generated by the application from controlled templates or structures.
- User content has passed through a dedicated sanitizer with a clear allowlist.
- The sink and usage context are tightly scoped.
- Someone is accountable for maintaining the policy and updating the sanitizer.

Do not pass a value marked safe across multiple layers and use it in another sink. A string considered safe for an HTML fragment is not automatically safe for attributes, URLs, JavaScript, or CSS.

### 3.3 Disabling auto-escaping

Some template engines allow disabling auto-escaping at the block, template, or application-wide level. Disabling it can turn every variable in that scope into raw HTML.

Do not disable auto-escaping simply because a page contains rich-text content. Keep default escaping enabled and handle the specific rich-text field separately via a sanitizer.

If a template is forced to disable escaping due to a legacy contract, restrict the scope as narrowly as possible, accept no untrusted data within that scope, and add security tests. Plan to eliminate the exception whenever possible.

## 4. Examples by framework

Exact syntax varies across frameworks and versions. The following examples illustrate how to recognize safe rendering paths and points requiring review.

### 4.1 React

JSX escapes strings when rendered as text:

~~~tsx
function Comment({ text }: { text: string }) {
  return <p>{text}</p>;
}
~~~

Data is displayed as text. There is no need to call a manual HTML escape function before passing data into JSX.

Bypass point:

~~~tsx
function UnsafeComment({ html }: { html: string }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
~~~

`dangerouslySetInnerHTML` requires the application to supply raw HTML. Use it only with output from an allowlist-configured sanitizer verified for that exact sink. Never pass strings directly from an API or user into this prop.

### 4.2 Vue

Normal interpolation renders content as text:

~~~vue
<template>
  <p>{{ comment }}</p>
</template>
~~~

The `v-html` directive injects strings into HTML:

~~~vue
<template>
  <div v-html="comment"></div>
</template>
~~~

Do not use `v-html` with unsanitized data. If only text is needed, keep default interpolation.

### 4.3 Angular

Normal interpolation is handled by Angular's built-in protection mechanisms:

~~~html
<p>{{ comment }}</p>
~~~

Binding to `innerHTML` is a different HTML context:

~~~html
<div [innerHTML]="comment"></div>
~~~

Angular provides sanitization across certain security contexts, but one must not assume every value or API is safe. `DomSanitizer`'s bypass-security-trust methods actively instruct the framework to trust application-supplied content. Do not call them on untrusted data merely to silence warnings.

### 4.4 Server-side template engines

Many template engines enable auto-escaping by default in HTML templates:

- Django templates have autoescape enabled by default in standard configurations; the `safe` filter or `mark_safe` can bypass escaping.
- Jinja can enable autoescape per template/environment; the `safe` filter or `Markup` marks content as safe.
- Twig uses environment- and context-based autoescape; the `raw` filter bypasses escaping.
- Razor encodes data when rendered with standard expression syntax; `Html.Raw` outputs raw HTML.

Function names and defaults can vary by configuration. Check the version, template type, autoescape configuration, and how the framework handles each context. Do not assume a template engine always enables escaping across every file.

## 5. Bypasses via JavaScript and script blocks

Do not concatenate untrusted data into JavaScript code:

~~~html
<script>
  const displayName = 'USER_VALUE';
</script>
~~~

If the data contains quotes or script syntax, it can alter the code structure. Standard HTML escaping is not JavaScript string encoding.

Preferred approaches:

- Keep data in HTML text or an appropriate attribute, then read it via safe data binding.
- Load data through a JSON API and parse it using a JSON parser.
- Use framework state/props instead of building script code from strings.
- Avoid manually embedding JSON into script blocks. If unavoidable, use a serializer and embedding mechanism designed for the HTML script context, while safely handling sequences that can close the `script` tag.
- Do not use `eval`, the `Function` constructor, or `setTimeout`/`setInterval` with untrusted strings.

JSON serialization only creates valid JSON. If JSON is placed directly in HTML, HTML boundaries must still be handled, especially sequences that can terminate the `script` element. A safer approach is usually loading JSON from an endpoint or letting the framework pass data through a supported mechanism.

## 6. Bypasses via CSS and styles

Do not insert arbitrary user strings into CSS, `style` blocks, selectors, or dynamic class names. CSS has its own syntax and some properties can load resources or affect the UI in unintended ways.

Prefer:

- Selecting classes from a fixed allowlist.
- Mapping UI choices to tokens defined in the application.
- For numeric values like width or spacing, parsing as numbers, checking valid ranges, and assigning via appropriate properties.
- Avoiding creating CSS rules via string concatenation.
- Avoiding treating user-supplied style strings as trusted values.
- For user-supplied SVG or complex CSS, considering removal or using a dedicated sanitizer pipeline.

HTML auto-escaping does not protect a string passed to a CSS parser.

## 7. Rich text: when the product needs to allow HTML

Some products require formatted content such as paragraphs, lists, links, or emphasis. In those cases, escaping all HTML destroys formatting; removing escaping entirely creates XSS.

Use a maintained HTML sanitizer configured with an allowlist:

- Allow only tags that are strictly necessary.
- Allow only necessary attributes on each tag.
- Strip event handlers such as `onclick` and attributes capable of executing code.
- Allow only appropriate URL schemes, typically `https` or validated relative links.
- Disallow `script`, `iframe`, `object`, `embed`, or SVG if the product has no explicit requirement and dedicated safeguards for them.
- Control CSS if truly needed; by default strip arbitrary `style` attributes.
- Update the sanitizer whenever security patches are released.

The sanitizer must run on HTML parsed by a library that understands HTML structure. Do not use regexes to strip `script` tags or dangerous attributes. HTML parsers have many interpretations and nested syntaxes that simple regexes fail to handle properly.

### 7.1 Do not modify HTML after sanitization

A sanitized string can become unsafe if the application subsequently appends attributes, alters markup, or inserts it into another context.

Run sanitization as close to the usage sink as possible. If content must be transformed after sanitization, re-evaluate and re-sanitize it under the appropriate policy. Do not mark something safe once and treat that value as trustworthy forever.

### 7.2 How to store rich text

You can store original content and sanitize upon display, or also store a sanitized copy under a specific policy. Both approaches require tracking the sanitizer version and having a re-processing procedure when policies change.

If storing a sanitized copy:

- Record the sanitizer version and allowlist configuration.
- When updating the sanitizer, determine whether legacy content must be re-run.
- Do not let APIs return raw HTML to clients that do not need it.
- Do not use sanitized HTML as source data for business processing.

## 8. DOM-based XSS and multi-step data flows

Not all XSS originates from server templates. Data can travel from URLs, fragments, local storage, messages, APIs, or DOM properties to a dangerous sink on the client.

Example:

~~~ts
const params = new URLSearchParams(window.location.search);
const name = params.get("name") ?? "";

document.querySelector("#greeting")!.textContent = name;
~~~

`textContent` creates text content. If replaced with `innerHTML`, data can be interpreted as markup.

Data sources that must be treated as untrusted:

- Query strings, fragments, and path parameters.
- API data or messages from external systems.
- `localStorage`, `sessionStorage`, and `IndexedDB`.
- `postMessage` from other windows or iframes.
- Clipboard contents or user-uploaded files.
- DOM properties modified by other scripts.

Sinks that must be audited:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- Framework or library APIs accepting HTML strings.
- `eval`, `Function`, and APIs executing strings.
- URL navigation or resource loading from unvalidated data.
- APIs assigning dynamic attributes, especially event handlers and URLs.

Use `textContent` or node-creation APIs when only text is needed. For intentionally allowed HTML, use a sanitizer. For URLs, validate scheme and host. Do not rely on data having passed through template auto-escaping in an earlier step.

## 9. Trusted Types and Content Security Policy

Trusted Types can help restrict passing plain strings into certain DOM XSS sinks in supporting browsers. The application defines policies to produce `TrustedHTML` after content is processed per policy.

Trusted Types does not automatically sanitize every string. A policy that returns raw input unchanged as `TrustedHTML` merely shifts the bypass point into that policy. Policies must invoke an appropriate sanitizer, be tested, and be governed as a security boundary.

Content Security Policy (CSP) can restrict which scripts are permitted to execute and reduce the impact of certain XSS flaws. However:

- CSP does not replace output encoding.
- Do not use `unsafe-inline` or `unsafe-eval` without clear justification and explicit compensating controls.
- Nonces or hashes must be generated and managed properly per response according to policy.
- CSP should be deployed and tested in report-only mode before enforcing if the application has many script sources.
- Trusted Types and CSP are defense-in-depth layers; they do not make dangerous sinks safe.

## 10. SSR, hydration, and server/client boundaries

Server-side rendering (SSR) applications generate initial HTML, after which the client may hydrate or update the DOM. Ensure data is properly serialized and passed between the two environments.

Risks include:

- The server renders a string safely as text, yet the client reads it back and passes it to `innerHTML`.
- State is serialized into a script block by manually concatenating JSON.
- Mismatches in autoescape configuration between server templates and client components.
- A component marks HTML as trusted on the server, while the client lacks the same policy.
- Caching HTML per user without proper cache-key isolation or appropriate response headers.

Rules:

- Use the framework's official state serialization mechanism.
- Do not manually concatenate JSON into script tags.
- Validate data at the boundary between server and client.
- Use normal bindings for text.
- Do not pass a client-controlled trusted flag.
- Verify both server-rendered HTML and the post-hydration DOM.
- Set appropriate caching policies if content includes per-user data.

## 11. JSON and API responses do not automatically protect the DOM

APIs returning JSON should use a standard serializer and the `application/json` content type. The JSON serializer handles quotes, slashes, and control characters per JSON format rules, yet the data inside JSON remains untrusted data.

A client might receive a string from JSON and then:

- Display it via text binding: usually safe with frameworks.
- Assign it to `innerHTML`: risks XSS.
- Assign it to `href`: requires URL validation.
- Use it as a selector or attribute name: requires restriction and validation.
- Place it into scripts or CSS: requires dedicated mechanisms.

Do not return an arbitrary HTML field from an API and expect every client to know it has been sanitized. If an API genuinely serves rich-text HTML, the contract must explicitly document that the field is sanitized HTML, along with the sanitizer policy and version; clients must still use the right sink and avoid concatenating extra content.

## 12. Do not use HTML escaping for SQL or the shell

UI framework auto-escaping only addresses how the browser interprets data in certain contexts. It does not protect database queries or operating system commands.

- SQL: use parameterized queries or prepared statements. Dynamic table names, column names, and sort directions must come from an allowlist.
- Shell: invoke a fixed executable with separate arguments through a non-shell API if possible. Do not concatenate input into command strings.
- Logs: use structured logging, enforce length limits, handle CR/LF, and redact secrets.
- JSON: use a standard JSON serializer.
- URLs: parse and validate scheme/host; encode components.

If a value is displayed on a page and later used in SQL or the shell, each sink still requires its own control. Having been HTML-escaped does not make a value safe for other systems.

## 13. How to review a rendering point

When reviewing a template or component, trace data from source to sink:

1. Identify the source: user, API, message, database, or configuration.
2. Determine who can modify the data and when.
3. Identify the final sink: HTML text, attribute, URL, JavaScript, CSS, DOM HTML, or another API.
4. Check whether the framework auto-escapes in that exact context.
5. Find all bypass operations: `raw`, `safe`, `trust`, `innerHTML`, `dangerouslySetInnerHTML`, `v-html`, `Html.Raw`, or disabled autoescape.
6. Verify whether the sanitizer is applied in the right place with the right configuration.
7. Check URL schemes, dynamic attributes, event handlers, and resource-loading attributes.
8. Inspect data after rendering, hydration, and subsequent DOM operations.
9. Confirm tests include malicious payloads and inspect the final DOM.
10. Ensure output encoding is not applied in the wrong context or double-encoded.

A useful review rule is never accepting a "safe" label without knowing who produced it, under which policy, for which sink, and whether it could be modified afterward.

## 14. Testing auto-escaping and bypasses

Do not test only that a page renders normally. Verify that malicious data does not create unexpected nodes or executable behavior.

### 14.1 Payloads to test

Use these test string categories in test environments:

- HTML tags and event handlers.
- Single quotes, double quotes, angle brackets, and ampersand characters.
- Sequences closing script tags or breaking attributes.
- URLs with disallowed schemes.
- Lookalike Unicode characters, invisible characters, and bidi controls.
- Very long strings or strings containing CR/LF.
- Data from query strings, APIs, local storage, and messages.
- Rich text containing tags, attributes, or URLs outside the allowlist.

### 14.2 What to verify

- Text bindings render strings as text without creating unexpected tags.
- No scripts or event handlers execute.
- Out-of-allowlist URLs are rejected or stripped.
- Raw HTML APIs receive only sanitized content.
- The sanitizer removes event handlers, scripts, and disallowed URL schemes.
- JSON responses are structurally valid and are not passed into the DOM via dangerous sinks.
- SSR and client hydration produce the same safe result.
- CSP/Trusted Types operate per policy if enabled.
- Error messages, rich text, and API data are all checked at the final sink.

Static analysis or lint rules should exist to flag dangerous APIs such as `innerHTML`, `dangerouslySetInnerHTML`, `v-html`, `raw`/`safe` filters, and trust-bypass APIs. Exceptions must undergo explicit review and testing.

## 15. Common implementation mistakes

- **Assuming auto-escaping protects every context:** HTML text escaping is not JavaScript, URL, or CSS encoding.
- **Using `raw`/`safe` to fix display issues:** bypasses default protection and can open XSS.
- **Using `innerHTML` for text:** the browser parses data as markup.
- **Believing calling a sanitizer somewhere is enough:** data can be concatenated or sent to another sink after sanitization.
- **Using regex to strip scripts:** fails to fully understand HTML syntax and parser handling.
- **Embedding JSON via string concatenation into scripts:** can break HTML/script boundaries.
- **HTML-escaping a URL and assuming the URL is safe:** dangerous schemes still need validation.
- **Calling trust-bypass APIs on client data:** turns untrusted data into trusted without justification.
- **Disabling autoescape for an entire template:** expands the blast radius of a single exception.
- **Escaping before storage and escaping again at render:** prone to double-encoding and breaks consistency.
- **Testing only server templates:** misses DOM-based XSS, hydration, and client-side manipulation.
- **Treating CSP as a substitute:** CSP is only a supplemental mitigation layer.

## 16. Pre-release checklist

- [ ] Auto-escaping is enabled by default for HTML templates.
- [ ] Untrusted text is rendered via standard text binding/interpolation.
- [ ] Raw HTML sinks are not used without a clear requirement.
- [ ] All `raw`/`safe`/trust-bypass APIs are cataloged and reviewed.
- [ ] Autoescape is not disabled over broad scopes.
- [ ] Attributes have fixed names, are quoted, and do not accept event handlers from data.
- [ ] URLs are parsed, checked for scheme/host, and component-encoded.
- [ ] Data is not concatenated into JavaScript or CSS.
- [ ] Rich text is sanitized with an up-to-date library and an explicit allowlist.
- [ ] Content is not modified after sanitization prior to rendering.
- [ ] Dangerous DOM sinks are replaced with `textContent` or node APIs where appropriate.
- [ ] Trusted Types policies do not return raw input unchanged; CSP is configured as defense in depth.
- [ ] SSR, hydration, and client-side rendering use consistent policies.
- [ ] APIs use JSON serializers; clients do not pass JSON data straight into HTML sinks.
- [ ] SQL and the shell use separate parameterization mechanisms rather than relying on HTML escaping.
- [ ] Tests cover XSS payloads, dangerous URLs, bypass APIs, rich text, and DOM-based XSS.
- [ ] Static analysis/linting detects common dangerous sinks and bypasses.

## Conclusion

Framework auto-escaping protects well when data is rendered as text within the exact contexts the framework supports. Protection can be lost when applications use raw HTML, `safe`/`trust` APIs, disable autoescape, manipulate the DOM using strings, or place data into JavaScript, CSS, and URLs. Keep data as data, use default bindings for text, validate URLs against allowlists, and permit rich text only after a dedicated sanitizer. Review every bypass point by source, sink, and context; test both SSR and the client-side DOM. Auto-escaping is a useful protection layer when kept within its boundaries, while every other sink still requires its own appropriate control.
