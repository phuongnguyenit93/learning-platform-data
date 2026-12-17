# Output Interpreted by Browsers, Template Engines, or Clients

This lesson belongs to the **SECURITY_APPLICATION_SECURITY_INPUT_OUTPUT_SECURITY** module and the **Threat Modeling** chapter. It focuses on scenarios where data is placed into output and then interpreted by a browser, template engine, or client-side code as executable syntax. This is a common attack path leading to Cross-Site Scripting (XSS), template injection, unintended redirects, and data exposure. During analysis, you must identify the data source, trust boundaries, the interpreter at each step, and the final point of use.

## 1. Why Can Output Become an Attack Point?

Applications routinely fetch data from requests, databases, other services, imported files, or administrators and place that data into web pages. When data is placed in a position interpreted by a browser or client, it can alter the document's structure or behavior.

For example, a display name is stored in the database as a string. When a template renders that name as the content of an HTML element, the browser parses the result. If the application inserts the string into an unsafe HTML sink, the browser may interpret part of the data as markup or code. Passing through a database and backend does not automatically make a value trustworthy.

Distinguish three roles:

- **Data:** the value the application intends to display or forward, such as a name, comment, title, URL, or Markdown content.
- **Syntax:** structures recognized by an interpreter, such as HTML tags, attributes, template expressions, JavaScript code, CSS, or URLs.
- **Interpreter:** the component that turns strings or structures into behavior, such as a template engine, HTML parser, JavaScript engine, CSS parser, URL handler, or Markdown rendering library.

Risk arises when data controlled by an untrusted party is placed into a syntax position without a mechanism keeping it in data form. Context-aware output encoding ensures the browser treats the value as text. Sanitization applies when the application intentionally accepts a subset of markup. Safe DOM APIs update the UI without parsing HTML strings.

## 2. The Source – Transformation – Sink Model

A useful way to threat model is to trace the path of data from source to point of use:

1. **Source:** request parameters, cookies, headers, user content, database, API responses, queues, file uploads, CMS content, or administrator-entered data.
2. **Transformation:** decoding, normalization, string concatenation, JSON serialization, template rendering, Markdown-to-HTML conversion, sanitization, caching, or client-side state hydration.
3. **Sink:** the location where data is interpreted as HTML, JavaScript, CSS, a URL, a template expression, or an argument to a client-side API.
4. **Principal and browser context:** the page viewer, login session privileges, origin, cookies, tokens, and resources accessible to client-side code.

Trace the path across every component rather than only asking whether data was validated upon receiving the request. A value can be checked at the API, saved to the database, returned via JSON, and then inserted into `innerHTML` by a client-side widget. The final sink can still create a vulnerability.

| Component | Threat modeling questions |
|---|---|
| Data source | Who can create or modify the value? Anonymous user, authenticated user, administrator, or another service? |
| Trust boundary | Which browsers, backends, databases, CDNs, caches, template engines, or client libraries does the data cross? |
| Transformation | Is it decoded, serialized, normalized, concatenated, rendered from Markdown, or marked as "safe"? |
| Interpreter | Which component parses the data and in what context? HTML text, attribute, script, CSS, URL, or template source? |
| Sink | Which specific API or syntax receives the value? `textContent`, `innerHTML`, raw template output, URL navigation, or script execution? |
| Impact | Could the viewer have scripts executed in the application's origin, be redirected, suffer data exposure, or perform actions using their session? |
| Controls | Are auto-escaping, contextual encoding, sanitizers, safe APIs, CSP, or Trusted Types properly applied? |

When diagramming, clearly mark the boundary between untrusted data and components privileged to interpret data. A template engine is a critical boundary because it can turn data into HTML. The browser is another boundary because the HTML parser, JavaScript engine, and URL handler each have distinct interpretation rules. Client code can introduce additional sinks after the page has loaded.

## 3. Browsers Interpret Output Across Multiple Contexts

Browsers do not treat all strings identically. They parse responses according to content type and document structure, and APIs or elements can then pass data to other parsers.

A typical web page flow includes:

1. The server returns response bytes along with headers such as `Content-Type` and charset.
2. The browser determines the content type and parses HTML if the response is an HTML document.
3. The HTML parser builds the DOM; special attributes and elements can trigger URL, CSS, or JavaScript processing.
4. JavaScript executes and may create, modify, or parse additional DOM nodes.
5. Client frameworks, widgets, Markdown renderers, or third-party libraries may interpret the data again.

Thus, the same string may be plain text in one slot yet become syntax when moved to another slot.

| Context | Browser interpretation | Appropriate control |
|---|---|---|
| HTML text node | Text content between tags. | HTML text encoding or the `textContent` API. |
| HTML attribute | Attribute value; some attributes carry special meaning. | Template attribute encoding, always quoted; validate URL attributes separately and avoid event handlers. |
| JavaScript inside HTML | Code executed by the JavaScript engine after the HTML parser processes the script tag. | Avoid interpolating data into code; use JSON endpoints or serializers designed specifically for script contexts. |
| URL in `href`, `src`, forms, or redirects | URL handler resolves scheme, host, path, and destination. | URL builder, component encoding, scheme/host allowlist per feature. |
| CSS or style | CSS parser interprets declarations, selectors, and values. | Avoid building CSS from input; use enums/allowlists or escaping APIs dedicated to that exact position. |
| Dynamically created HTML | HTML parser processes strings inserted into the DOM by JavaScript. | Use DOM APIs to create nodes and `textContent`; if rich HTML is needed, sanitize with a dedicated library. |
| JSON embedded in a page | JSON sitting inside an HTML document is subject to HTML parsing rules before JSON parsing. | Use the framework's safe HTML/script serializer or fetch JSON separately via an endpoint. |

### HTML Text and Attributes

Inside text nodes, data should be rendered as text. With client-side JavaScript, `textContent` sets text content without parsing the string as HTML:

~~~js
const message = document.querySelector("#message");
message.textContent = apiResponse.message;
~~~

When using templates, keep auto-escaping enabled. For HTML attributes, use the template engine's contextual escaping and enclose values in quotes. However, a URL attribute like `href` also requires a scheme/host policy. An event attribute like `onclick` is a JavaScript code context and should never receive data directly.

Do not assume adding quotes around an attribute is sufficient. Quotes delimit syntax, while a context-appropriate encoder keeps the data as a literal. Never concatenate strings to construct tags, attribute names, or event handlers.

### JavaScript Inside HTML

Content inside a `script` element is interpreted by the JavaScript engine. Untrusted data concatenated into script code can alter the program. Even when an application serializes an object to JSON, embedding the result inside HTML still requires handling HTML/script context rules: the HTML parser processes the tag before the JavaScript parser reads the script body.

The preferred design is to keep scripts static and load data via a JSON endpoint:

~~~js
const response = await fetch("/api/profile");
const profile = await response.json();

document.querySelector("#profile-name").textContent =
  profile.displayName;
~~~

If bootstrapping state alongside server-rendered HTML is required, use a framework helper designed to serialize data into a script context safely. Never concatenate raw `JSON.stringify` into a script tag and never write ad-hoc string replacements to "escape JSON." A value can be valid to a JSON parser while still breaking the surrounding HTML layer.

Avoid patterns like inline event handlers, `eval`, `Function`, or executing strings as code. These APIs create additional sinks that can turn data into programs.

### URLs and Navigation

A URL has structured components: scheme, host, port, path, query, and fragment. When inserting data into a URL, use a URL builder to encode each component. If the user supplies an entire URL, parse it and validate the scheme and host against product policy.

Example validating a URL before creating a link:

~~~js
function approvedLink(rawUrl) {
  const parsed = new URL(rawUrl, window.location.origin);
  const allowedHosts = new Set([
    window.location.hostname,
    "docs.example.test"
  ]);

  if (parsed.protocol !== "https:" && parsed.protocol !== "http:") {
    throw new Error("Disallowed scheme");
  }

  if (!allowedHosts.has(parsed.hostname)) {
    throw new Error("Disallowed host");
  }

  return parsed.href;
}
~~~

The host list in the example merely illustrates policy structure; real systems must use a product-approved allowlist. If a feature only needs internal routes, restrict input to internal routes instead of accepting absolute URLs. Checking whether a string starts with `https://` is insufficient because the string has not been parsed according to URL rules.

### CSS and Selectors

Data placed into CSS can alter layout, load external resources, or affect how the browser processes the document. Never concatenate input into full CSS declarations, selectors, or `style` blocks. If a feature only allows specific visual styles, map user choices to enums or fixed server-side values.

`CSS.escape` is strictly for escaping a value used as part of a CSS selector. It is not an encoder for CSS declarations, URLs, HTML, or JavaScript. You must use the right API for the right position.

## 4. Attack Types to Recognize

### Reflected XSS

Request data is placed into the response immediately within the same processing flow. For example, an error page echoes back a search keyword or a message containing a route parameter. If the template inserts the value into HTML without context-appropriate encoding, a requester can craft a page that executes code in the application's origin when opened by a victim.

When threat modeling, identify:

- Which endpoints reflect request data.
- Whether the data appears in text, attributes, URLs, or scripts.
- Which links or pages a recipient could be tricked into opening.
- Whether the response is actually HTML and runs inside a trusted application origin.

### Stored XSS

Data is persisted and later displayed to others, such as comments, display names, customer support tickets, or product descriptions. The data creator may have no access to the viewer's account, yet their content is served on a page the viewer trusts.

Stored XSS often has wide impact because a single record may be viewed by many users or inside an admin portal. Audit every place the same field is rendered: public pages, dashboards, email previews, HTML exports, moderation screens, and internal tools. Data stored in the database must still be encoded at every sink.

### DOM-based XSS

The vulnerability arises on the client when JavaScript reads data from a controllable source and passes it to a sink capable of parsing or executing it. Sources can be the URL fragment, query string, `postMessage`, browser storage, or API responses. Sinks can be `innerHTML`, `document.write`, `insertAdjacentHTML`, `eval`, or an HTML rendering library.

Crucially, the vulnerability can exist entirely in client code. The server may return a completely valid static page; the page's script subsequently reads the data and constructs an unsafe DOM.

### Template Injection

Template injection occurs when input is treated as **template source code** rather than a data value. Distinguish:

- **XSS:** data is rendered into output that the browser interprets as dangerous HTML/JavaScript.
- **Server-side template injection (SSTI):** input is fed into a server-side template engine as an expression or template source. The engine may evaluate the expression in the server environment with consequences extending beyond the browser.
- **Client-side template injection:** untrusted data is passed into a template engine running in the browser and processed by the engine as an expression/template source.

Never compile templates from user content. Keep template sources fixed, pass data via named variables, and restrict template engine capabilities. If the product offers user-authored templates, design a sandbox, limit helpers and access rights, enforce resource controls, and create a dedicated threat model for that feature.

### Markup Renderers and Rich Text

Markdown renderers, WYSIWYG editors, syntax highlighters, email previews, and content rendering libraries can transform text into HTML. When output is generated from untrusted content, the renderer becomes part of the processing chain requiring evaluation.

Do not assume Markdown remains plain text after rendering. Certain syntax generates links, images, or HTML; plugins and extensions can add extra behaviors. Configure the renderer using an allowlist, disable raw HTML if unneeded, and sanitize the rendered HTML using a suitable library. If the application only needs plain text, displaying via `textContent` significantly reduces the attack surface.

## 5. Template Engines: Keep Templates as Trusted Code, Data as Values

A template engine is responsible for binding data into a document. Auto-escaping encodes variables according to the engine's rules, though effectiveness depends on the engine, configuration, and context. A template may offer raw output modes or mark values as "safe"; misusing those features can disable escaping.

Example using Handlebars syntax:

~~~handlebars
<p>{{displayName}}</p>
~~~

The `{{...}}` syntax escapes HTML by default in Handlebars. Triple-stash syntax `{{{...}}}` outputs unescaped content and should only be used for HTML sanitized under an explicit policy. Verify behavior for the specific engine and actual configuration; never generalize defaults from one engine to another.

Principles when threat modeling templates:

1. **Template source must be trusted:** never concatenate input into a template string and compile or render it as source code.
2. **Pass variables through the engine's API:** pass data as a context object rather than building template expressions from user-supplied strings.
3. **Keep auto-escaping enabled:** avoid raw output, triple braces, safe-string markers, or escaping-disabling helpers without specific justification and controls.
4. **Identify the context:** HTML text, attributes, JavaScript, CSS, and URLs require different handling. HTML auto-escaping does not automatically protect all nested contexts.
5. **Audit helpers and partials:** custom helpers may return raw HTML; partials may use different configurations or contexts. Trace paths through helpers, layouts, and components.
6. **Keep the engine updated:** parser or sanitizer bugs in rendering libraries can affect every shared page.

Example showing the difference between data and template source:

~~~js
// Fixed template; value is passed as data.
renderTemplate("Hello {{name}}", { name: userProvidedName });

// Unsafe: input becomes template source.
renderTemplate(userProvidedTemplate, context);
~~~

Function names and syntax are illustrative; actual APIs depend on the template engine. The security principle is that template source must be controlled like code, while variables passed to templates must be handled according to the output context.

Auto-escaping is also not an authorization mechanism. A template can safely display a field that the viewer is not permitted to see. Check permissions before placing data into the template context, and pass only the fields the view needs.

## 6. Client Frameworks and DOM APIs

Client frameworks typically escape text content during standard rendering. However, frameworks still expose APIs for inserting raw HTML, setting URLs, applying styles, or integrating external libraries. These points must be treated as sinks in the threat model.

| Technology / API | Behavior to note | Control |
|---|---|---|
| React JSX `{value}` in text | Renders the value as text and escapes special characters per React's mechanism. | Use for regular text; avoid `dangerouslySetInnerHTML` with untrusted data. |
| React `dangerouslySetInnerHTML` | Inserts HTML into the DOM. | Use only with allowlist-sanitized HTML; restrict which components may use it. |
| Vue `{{ value }}` | Escaped text interpolation. | Prefer interpolation; avoid `v-html` with untrusted content unless sanitized. |
| Angular interpolation | Renders text via Angular's binding and context-aware sanitization. | Do not bypass via `bypassSecurityTrust...` for arbitrary data; inspect binding contexts. |
| Svelte `{@html value}` | Inserts raw HTML into the DOM. | Use only with sanitized content and an explicit policy. |
| DOM `textContent` | Sets text content without parsing as HTML. | Prefer for plain text. |
| DOM `innerHTML` | Parses string as HTML and mutates the DOM. | Avoid with untrusted data; if rich HTML is mandatory, sanitize first. |
| `insertAdjacentHTML` / `document.write` | Parses string as HTML. | Replace with node-creation APIs or remove the sink. |
| `setAttribute` | Behavior depends on attribute name. | Never use with user-controlled attribute names; validate URL/event/style attributes separately. |
| `eval` / `new Function` | Interprets string as JavaScript. | Never pass untrusted data; replace with data structures and static logic. |

React example: plain text is rendered normally, while raw HTML requires a separate policy:

~~~jsx
function Comment({ text, sanitizedHtml }) {
  return (
    <section>
      <p>{text}</p>
      <div dangerouslySetInnerHTML={{ __html: sanitizedHtml }} />
    </section>
  );
}
~~~

In this example, `text` is rendered by React as text. `sanitizedHtml` may only be passed to a raw HTML sink if produced by a trusted sanitizer with an appropriate allowlist and left unmodified after sanitization. The variable name `sanitizedHtml` alone does not prove the content is safe.

Do not rely on a framework to protect a value after it leaves the default rendering mechanism. For instance, data retrieved from a safe prop can still be concatenated into `innerHTML`, passed to a Markdown library, or used as a URL. Trace the value all the way to the final sink.

## 7. JSON, Hydration, and Client Initialization Data

Server-rendered applications often ship initial data alongside an HTML page so the client can hydrate the UI. When data is embedded inside a script tag, HTML attribute, or bootstrap block, it passes through both HTML parsing rules and data format parsing rules.

Principles to apply:

- Prefer loading data via a JSON endpoint with `Content-Type: application/json`, or use framework-supported serialize/hydrate helpers.
- If state must be embedded in HTML, use a serializer built specifically for that position; never concatenate hand-crafted JSON strings into script tags.
- Never serialize entire entities or session objects. Include only the fields the client needs and is authorized to know.
- Never include access tokens, refresh tokens, secrets, internal details, or unnecessary personal data in HTML bootstrap payloads.
- When the client receives JSON, continue treating fields as untrusted data at subsequent sinks. JSON parsing does not make a string HTML-safe.

Also audit caches and CDNs. If a response contains user-specific state and is mistakenly cached across sessions, data can leak to other users even without XSS. Control cache keys, `Cache-Control`, cache scope, and response contents according to data sensitivity.

## 8. Defense in Depth

Primary controls must reside in how output is generated and how sinks are used. The measures below help reduce exploitability and limit impact when a bug still exists.

### Contextual Output Encoding and Safe APIs

- Keep template engine auto-escaping enabled by default; never mark data as safe merely to fix display issues.
- Choose encoders matching the exact context: HTML text, attribute, URL, or script.
- Prefer `textContent`, `createElement`, `append`, and structured DOM APIs.
- For URLs, parse with a URL API, validate scheme/host, and permit only the destination types the feature needs.
- For CSS, use fixed choices or allowlists rather than accepting arbitrary declarations.

### Sanitization for Rich HTML Content

If the product must let users format content, use a dedicated HTML-parser-based sanitizer library. Configure allowlists for tags, attributes, and URL protocols; strip scripts, event handlers, and disallowed structures per library policy. Keep the library updated and re-check configurations when adding plugins or extensions.

Illustrative example:

~~~js
const cleanHtml = DOMPurify.sanitize(untrustedHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href"]
});

container.innerHTML = cleanHtml;
~~~

This illustrates a rich-text field requiring HTML. The allowlist must match business needs; link URL policies must be checked, and the string must not be altered after sanitization in ways that could reintroduce dangerous syntax. For plain text, use `textContent` instead of a sanitizer and raw HTML.

### Content Security Policy (CSP)

CSP can restrict where scripts are loaded from and how scripts execute. Policies should use nonces or hashes for legitimate scripts, restrict load sources, avoid `unsafe-inline` and `unsafe-eval` wherever possible, and consider `object-src 'none'`, `base-uri`, and `frame-ancestors` per architecture.

CSP is a supplementary defense layer. It does not fix output encoding bugs, make unsafe HTML sinks safe, or replace sanitizers. Overly permissive configurations or adding `unsafe-inline` to work around bugs can severely weaken the policy. Roll out in report-only mode first to observe violations, then tune and enforce.

### Trusted Types

In supported applications, Trusted Types can require values passed to certain DOM injection sinks to go through a defined policy. This helps detect or block arbitrary strings flowing into `innerHTML` and similar sinks.

Trusted Types do not replace safe sink design. A policy creating `TrustedHTML` must use a trusted sanitizer and an appropriate allowlist; if a policy simply wraps arbitrary strings, the protection loses its value. Treat it as a way to strengthen sink control in large applications.

### Content Type and Origin for User-Supplied Content

Responses must set an accurate `Content-Type`. For content that browsers do not need to render as HTML pages, never serve it under an HTML content type. `X-Content-Type-Options: nosniff` prevents browsers from content-sniffing in supported situations. User-uploaded files or untrusted HTML content can be served from a separate origin that does not share authentication cookies with the main application. For downloads, consider `Content-Disposition: attachment`.

## 9. Threat Model Analysis Example

Suppose an application lets users post comments. Comments are stored in a database, the backend renders an HTML page via a template engine, and a client-side widget also uses an API to refresh the comment list.

**Assets to protect:** login sessions, account data, private information, and the ability to perform actions within the application's origin.

**Actors and privileges:** authenticated users can post comments; viewers may be other users or support staff; some pages display comments inside the admin area.

**Data flow:**

~~~text
Comment author
       |
       v
Request / API
       |
       v
Validation and database storage
       |
       +--------------------------+
       |                          |
       v                          v
Server template                JSON API
       |                          |
       v                          v
HTML response                 Client widget
       |                          |
       v                          v
Browser HTML parser           DOM update
       |                          |
       +------------+-------------+
                    |
                    v
              Page viewer
~~~

**Questions to check:**

- Does the template auto-escape when rendering comments?
- Does the admin page use the same template or a different raw HTML component?
- Does the widget pass fields from JSON into `innerHTML` or a Markdown library?
- If comments support rich text, does the sanitizer apply the same policy across all display paths?
- Does the API return sensitive fields unnecessary for the widget?
- Can caches serve one user's comments or state into another user's session?

**Design controls:**

1. Validate type and length limits on comments at the API; check create/edit/delete permissions separately.
2. If comments are plain text, store the content and render via auto-escaping or `textContent`.
3. If rich text is supported, apply a dedicated sanitizer with an approved allowlist before inserting into raw HTML sinks.
4. Ensure all views, including admin pages and widgets, adhere to their corresponding output policies.
5. Use DTOs for JSON responses and exclude internal data.
6. Apply an appropriate CSP, monitor violations, and audit DOM sinks in client code.

This threat model shows that one source can reach multiple sinks. Fixing only the server template may be insufficient if a client widget has an independent rendering path.

## 10. How to Test Output Paths

Testing should verify both the rendered value and the context received by the browser/client. This can be done in a test environment using benign data containing special characters and recognizable markers.

- **HTML text testing:** submit a string containing characters requiring encoding such as less-than, greater-than, quotes, and ampersands; verify the browser displays them as text without creating unintended elements.
- **Attribute testing:** use markers with quotes inside values; verify the attribute remains within the intended element and does not spawn new attributes.
- **URL testing:** test schemes and hosts outside the allowlist in a test environment; verify the application rejects or strips the link per policy.
- **Script/bootstrap testing:** use data containing HTML/JSON delimiters; verify state is serialized and parsed properly without altering document structure.
- **DOM testing:** trace data sources such as query strings, fragments, storage, and API responses to sinks like `innerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, or equivalent APIs.
- **Template testing:** verify input cannot become template source; inspect raw outputs, helpers, partials, and auto-escaping settings.
- **Rich text testing:** verify disallowed tags, attributes, and URLs are stripped per policy; test both previously stored and newly submitted content.
- **Authorization and leakage testing:** ensure viewers only receive authorized data, including via hydration state, API responses, caches, and admin views.

During code reviews, search for sensitive sinks and APIs and trace backward to data sources. Useful search terms include `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `eval`, `new Function`, raw template outputs, and safe-marking helpers. Search hits are only a starting point: check whether the value is genuinely untrusted, which sanitizer is applied, and whether any transformations occur after sanitization.

## 11. Threat Modeling Checklist

- [ ] Identified who can create or modify data placed into output.
- [ ] Traced data from source through every transformation to the final sink.
- [ ] Identified which browsers, template engines, frameworks, Markdown renderers, and libraries interpret the data.
- [ ] Classified every output slot: HTML text, attribute, JavaScript, CSS, URL, JSON, or template source.
- [ ] Template sources are controlled; input is passed strictly as data values.
- [ ] Auto-escaping is enabled without unnecessary raw outputs or safe markers.
- [ ] Clients use safe DOM APIs; raw HTML sinks use appropriate sanitizers and allowlists.
- [ ] URLs are parsed and validated for scheme/host per policy; data cannot create event handlers.
- [ ] JSON/hydration payloads are safely serialized for HTML contexts and contain only necessary fields.
- [ ] Rich text/Markdown is rendered under restricted configurations and sanitized when producing HTML.
- [ ] CSP, Trusted Types, content types, and isolated origins are applied as appropriate defense layers.
- [ ] APIs, caches, and admin views do not leak data or introduce unexpected sinks.
- [ ] Output contexts are tested and re-verified whenever templates, frameworks, or rendering libraries change.

## 12. Conclusion

Output becomes an attack surface when untrusted data enters syntax interpreted by a browser, template engine, or client. The threat model must track data sources, trust boundaries, every transformation step, and the final sink. Keep template sources fixed, use auto-escaping and context-aware output encoding, prefer safe DOM APIs, sanitize only when rich HTML is genuinely required, validate URLs, and protect bootstrap/JSON data. CSP, Trusted Types, accurate content types, and separate origins help mitigate residual risk. Evaluate every display path of the same data, as server templates, client widgets, and admin pages can create distinct sinks.
