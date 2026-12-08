# XSS in the browser: understanding data sources, execution sinks, and defenses

## 1. What is XSS and why is the browser a critical boundary?

**Cross-Site Scripting (XSS)** is a vulnerability that allows untrusted data to be interpreted by the browser as executable or interactive content in an unintended way, typically JavaScript running within the origin of the affected application. When malicious code runs inside a trusted origin, the browser treats it like the application's own code. It can read the DOM, access data the page is permitted to read, modify the UI, send requests using the current session's privileges, and perform actions on behalf of the user.

For example, a user logs in at `https://app.example.com`. The application displays a name or bio entered by the user. If that data is inserted into the DOM as HTML without proper handling, the browser can create elements or execute event handlers controlled by an attacker. At that point, the script runs inside the `app.example.com` origin, with the same browser-side privileges as the application's legitimate scripts.

XSS is not just "an alert dialog popping up." Real-world consequences can include:

- Reading page content, personal information, and data in Web Storage that the origin's JavaScript is allowed to access.
- Sending requests to APIs under the logged-in session and modifying data if the server permits it.
- Stealing tokens stored in locations readable by JavaScript.
- Manipulating the UI to trick users into entering information or confirming actions.
- Sending spoofed messages over channels trusted by the application.
- Enabling follow-on attack steps within the application.

An `HttpOnly` cookie cannot be read directly via `document.cookie`, but the browser can still automatically attach that cookie when an XSS script sends an eligible request. Therefore, `HttpOnly` reduces one type of credential theft, but does not eliminate the ability to manipulate the session.

In module `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`, XSS must be understood alongside origin boundaries, SOP, cookies, CSP, Trusted Types, and security headers. This lesson focuses on how data flows from an untrusted source to a DOM or executable API; how to choose the appropriate handling approach; and how to verify defenses in the browser.

### Learning outcomes

After this lesson, learners can:

1. Distinguish reflected XSS, stored XSS, and DOM-based XSS.
2. Identify sources, transformations, and sinks in a client-side data flow.
3. Explain why the same string can be safe in a text context yet dangerous in an HTML, attribute, URL, CSS, or JavaScript context.
4. Use safe DOM APIs, contextual output encoding, and an appropriate HTML sanitizer.
5. Evaluate the roles and limitations of CSP, Trusted Types, HttpOnly, and SOP.
6. Test an XSS flow using DevTools, test cases, and browser evidence.

## 2. The data source → processing → sink model

To analyze XSS, trace three parts:

- **Source:** where untrusted data enters the application, such as a query string, fragment, form, API response, database-stored data, or `postMessage`.
- **Transformation:** operations that transform, validate, encode, or sanitize data. Processing must match the target context.
- **Sink:** an API or location where the browser interprets data as HTML, script, URL, CSS, or navigation behavior.

```mermaid
flowchart LR
    S["Source<br/>URL, form, API, storage"] --> T["Transformation<br/>validate / encode / sanitize"]
    T --> D{"Sink"}
    D -->|Safe text sink| A["textContent / text node"]
    D -->|HTML parsing sink| B["innerHTML / insertAdjacentHTML"]
    D -->|Script execution sink| C["eval / Function / string timer"]
    D -->|URL sink| E["href / src / navigation"]
    B --> R["Browser parses and builds DOM"]
    C --> R
    E --> R
```

Not every source is dangerous, and not every sink is always dangerous. Risk arises when data controllable by a user or external party reaches a sink with context-inappropriate handling.

### 2.1. Common sources

| Source | Examples | Notes |
| --- | --- | --- |
| Query string | `location.search`, `URLSearchParams` | Can be sent by a user via a link |
| Fragment | `location.hash` | Not sent to the server in an HTTP request, but readable by JavaScript |
| Form/input | `input.value`, rich text content | Data entered by users |
| API response | JSON, HTML from a backend or external service | Responses may still contain data controlled by another user |
| Web Storage | `localStorage`, `sessionStorage` | Data can persist across multiple page loads |
| `postMessage` | `event.data` | Must verify the origin, source, and schema of the message |
| URL/referrer | `document.referrer`, navigation URLs | May contain data from external sources |
| Database | Comments, display names, descriptions | Stored data does not automatically become trustworthy |

### 2.2. Sinks to inspect

| Sink group | Examples | Risk |
| --- | --- | --- |
| HTML parser | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | Strings are parsed into DOM; event handlers and markup can cause unintended behavior |
| Script execution | `eval`, `Function`, `setTimeout("...")`, `setInterval("...")` | Strings can be interpreted as JavaScript code |
| URL/navigation | `location`, `href`, `src`, `action`, `formAction` | Can navigate to untrusted hosts or dangerous protocols |
| DOM attributes | `setAttribute` with dangerous attribute names | Certain attributes such as `onerror` have execution semantics |
| CSS | `style` or dynamically generated stylesheets | Can alter the UI or load unintended resources; modern browsers restrict many older CSS execution techniques |
| Framework escape bypass | `dangerouslySetInnerHTML`, `[innerHTML]`, `v-html` | Bypasses the framework's default escaping mechanism |

Searching for API names is an initial screening step, but not enough to conclude a vulnerability exists. You must trace the data to the sink and determine whether the data is controlled and handled properly for the context.

## 3. Three common categories of XSS

### 3.1. Reflected XSS

Reflected XSS occurs when data in a request is immediately reflected into the response or DOM without context-appropriate encoding or validation. An attacker typically crafts a URL containing malicious data and tricks a victim into opening that URL.

Example of unsafe logic:

```js
const params = new URLSearchParams(location.search);
const message = params.get("message") || "";
document.querySelector("#result").innerHTML = message;
```

If a user opens a URL with a `message` query containing markup or an event handler, `innerHTML` parses that string into the DOM. `URLSearchParams` itself only helps read query parameters in a structured way; it **does not sanitize HTML**.

Defense:

- If only displaying text, use `textContent`.
- If HTML is required, use a trusted sanitizer with an appropriate configuration.
- On server-rendered pages, encode output according to the exact HTML context.
- Do not trust data just because it came from a query string or passed through the backend.

### 3.2. Stored XSS

Stored XSS occurs when malicious data is saved in a database, CMS, logs, user profile, or user-generated content, and is then displayed to others in an unsafe manner.

Example: a user enters a bio; the server saves the content; every user's profile page renders that content via `innerHTML`. With a single save, many viewers can be affected.

Defense:

- Store data according to its business meaning; do not try to "sanitize HTML with regex" upon receiving input.
- Encode at render time according to the target context.
- If rich text is allowed, sanitize using a dedicated library and allowlist required elements and attributes.
- Check every place where the same data is displayed: profile pages, admin pages, HTML emails, previews, exports.
- When changing a sanitizer or policy, consider reviewing and re-cleaning legacy data through a defined process.

### 3.3. DOM-based XSS

DOM-based XSS occurs when client-side JavaScript reads data from a source and passes it into a dangerous sink. The server might only return a static HTML/JavaScript file; the vulnerability lies in how client code processes URLs or runtime data.

Example:

```js
const value = new URLSearchParams(location.search).get("name") || "";
document.querySelector("#welcome").innerHTML = "Hello " + value;
```

This flow has a query parameter as its source and `innerHTML` as its sink. Safe fix:

```js
const value = new URLSearchParams(location.search).get("name") || "";
document.querySelector("#welcome").textContent = "Hello " + value;
```

DOM-based XSS is not a separate sink type; it describes a data path inside the DOM. An application can simultaneously have stored/reflected XSS and DOM-based flows.

### 3.4. Comparison

| Category | Typical data origin | Reflection/execution point | Detection approach |
| --- | --- | --- | --- |
| Reflected | Current request, typically query/path/form | Server response or DOM of the returned page | Inspect URL/request and response |
| Stored | Database, CMS, user-saved content | Pages displaying saved data | Inspect write flow and all render locations |
| DOM-based | URL, storage, message, API response | Client JavaScript passes data into a DOM/sink | Trace source-to-sink in code and DevTools |

## 4. Output context: why one encoding method is not enough

There is no single "escape everything" function safe for every location. A browser has multiple parsers: an HTML parser, a JavaScript parser, a URL parser, a CSS parser, and nested contexts.

| Context | Target example | Preferred handling |
| --- | --- | --- |
| HTML text | Content between two tags | Template auto-escaping or text node/`textContent` |
| Standard HTML attribute | `title="..."`, `value="..."` | Contextual attribute encoding; use safe DOM properties when possible |
| URL attribute | `href`, `src`, `action` | Parse URL, allowlist scheme/host, then set the attribute |
| JavaScript | Values inside inline scripts | Avoid embedding untrusted data into scripts; pass via JSON endpoint or DOM data |
| CSS | Values inside style | Do not concatenate CSS strings from input; use specific properties and validate values |
| HTML rich text | Content needing a subset of markup | Dedicated allowlist-based HTML sanitizer |
| SVG/MathML | Vector or XML-like markup | Avoid accepting untrusted markup; if needed, use a sanitizer that understands namespaces and structure |

### 4.1. HTML text context

If you only want to display text content:

```js
const comment = userInput;
document.querySelector("#comment").textContent = comment;
```

`textContent` creates a text node. Characters like `<` and `>` are displayed as text rather than parsed as HTML elements.

### 4.2. Attribute context

Avoid building HTML via string concatenation:

```js
// Unsafe
container.innerHTML = '<input value="' + userInput + '">';
```

Create an element and set the property:

```js
const input = document.createElement("input");
input.value = userInput;
container.replaceChildren(input);
```

Not every attribute is pure data. Event attributes like `onclick`, `onerror`, `onload`, URL attributes like `href`/`src`, and the style attribute have distinct semantics. Do not call `setAttribute` with a user-controlled attribute name, and do not place data into event-handler attributes.

### 4.3. URL context

A URL can parse successfully yet still be dangerous for the feature. For example, `javascript:` is inappropriate for external links. Check the protocol and host after parsing:

```js
function safeExternalUrl(raw) {
  let url;
  try {
    url = new URL(raw);
  } catch {
    return null;
  }

  if (!["https:", "http:"].includes(url.protocol)) return null;
  if (url.username || url.password) return null;
  return url;
}

const target = safeExternalUrl(userProvidedUrl);
if (target) {
  const link = document.createElement("a");
  link.href = target.href;
  link.textContent = "Open link";
  link.rel = "noopener noreferrer";
  link.target = "_blank";
  container.append(link);
}
```

If the application only needs HTTPS, remove `http:` from the allowlist. If only specific hosts are permitted, check `url.origin` or `url.hostname` against an exact allowlist. Do not use `includes("example.com")` to verify a hostname.

### 4.4. JavaScript context

Do not concatenate untrusted data into inline scripts:

```html
<script>
  const displayName = "USER_INPUT_HERE";
</script>
```

Even when calling `JSON.stringify`, embedding JSON into an HTML script still requires properly handling characters that can terminate the script element or alter the context. Simpler approaches are:

- Return data through a JSON endpoint and read it with `fetch`.
- Insert data into the DOM using safe APIs.
- Use a template engine or framework with serialization and escaping designed for that context.
- Avoid `eval`, `Function`, and string-based timers.

### 4.5. CSS context

Do not build styles by concatenating arbitrary CSS from input:

```js
// Avoid putting untrusted CSS strings into style.
element.setAttribute("style", userInput);

// For color properties, check the value against a simple allowlist.
const allowedColors = new Set(["red", "blue", "green"]);
if (allowedColors.has(userColor)) {
  element.style.color = userColor;
}
```

If a feature allows multiple CSS styles, design a data schema and validate each property/value; do not let users submit an arbitrary stylesheet snippet unless there is a clear product requirement and an appropriate isolation mechanism.

## 5. Safe DOM APIs and sinks to avoid

### 5.1. Safe sinks to prefer

| Need | API to use |
| --- | --- |
| Display text | `textContent`, `createTextNode` |
| Create elements | `document.createElement` |
| Attach elements | `append`, `appendChild`, `replaceChildren` |
| Set input value | `.value` |
| Set label | `.textContent` |
| Change classes | `classList.add/remove/toggle` with fixed tokens |
| Navigation | `URL` parser + allowlist + `location.assign`/`href` |
| JSON data | `response.json()` then validate schema and render via safe sinks |

Example of creating a comment card:

```js
function renderComment(container, author, message) {
  const article = document.createElement("article");
  const heading = document.createElement("h3");
  const body = document.createElement("p");

  heading.textContent = author;
  body.textContent = message;

  article.append(heading, body);
  container.append(article);
}
```

### 5.2. APIs that require careful review

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- `eval`, `new Function`, `setTimeout`/`setInterval` with string arguments.
- `javascript:` in URLs that can navigate or trigger from certain URL sinks.
- `iframe` `srcdoc` if receiving untrusted HTML.
- Framework escape bypasses such as `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrustHtml`.
- Outdated template or sanitizer libraries, or overly broad allowlist configurations.

Not every use of `innerHTML` is a vulnerability; if the input is a trusted constant or a `TrustedHTML` created through a safe policy, the risk profile changes. However, every HTML sink must have a clear justification and a verifiable data-processing path.

## 6. When is an HTML sanitizer needed?

If a product needs to display user-generated rich text, using `textContent` alone strips formatting. In that case, a dedicated HTML sanitizer is needed to preserve an allowed set of elements and attributes while removing potentially executable content.

A good sanitizer must:

- Understand HTML structure and namespaces rather than using regex string replacement.
- Have a clear element/attribute allowlist.
- Handle URLs in `href`/`src` using a protocol/host policy.
- Strip event-handler attributes and disallowed content.
- Be updated regularly as browsers and markup variants evolve.
- Be configured for actual requirements; do not enable all of SVG/MathML or arbitrary CSS if unnecessary.

Illustrative example with DOMPurify:

```js
// DOMPurify must be installed and kept updated from a trusted source.
const clean = DOMPurify.sanitize(untrustedRichText, {
  USE_PROFILES: { html: true }
});

container.innerHTML = clean;
```

This is only a starting example. If rich text requires links, images, or styles, review the corresponding URL policy and allowlists. Do not loosen a sanitizer just to make content render without assessing the risk.

**Where to sanitize?** You can sanitize on save or on render, depending on architecture. What matters is that every display path is protected and stored data is not assumed to be safe HTML by default. If storing the sanitized version, you must know which policy/version produced it and be able to reprocess it when the policy changes.

## 7. Content Security Policy (CSP) as an XSS mitigation layer

CSP is a policy sent by the server to the browser via the `Content-Security-Policy` response header. CSP can restrict sources of scripts, styles, images, connections, frames, and certain document behaviors. CSP reduces the likelihood that an XSS payload executes successfully, but **does not replace fixing an unsafe source-to-sink flow**.

### 7.1. A baseline policy

Example restrictive policy:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'
```

Explanation:

- `default-src 'self'`: by default, only allows loading resources from the same origin unless overridden by a specific directive.
- `script-src 'self' 'nonce-...'`: allows same-origin scripts and scripts carrying the matching nonce.
- `object-src 'none'`: blocks unnecessary plugins/objects.
- `base-uri 'none'`: prevents the document's base URL from being altered via a `<base>` tag.
- `frame-ancestors 'none'`: prevents other origins from embedding this document.

Nonces must be generated using a CSPRNG **freshly for every response**, with the same value attached to the header and allowed scripts. Do not hardcode nonces or reuse a fixed nonce across responses. If the application uses inline scripts, inventory them and migrate them to an appropriate nonce/hash; avoid adding `'unsafe-inline'` just to make the app work.

### 7.2. CSP Report-Only

When rolling out CSP on an existing application, you can start with:

```http
Content-Security-Policy-Report-Only: default-src 'self'; script-src 'self' 'nonce-RANDOM_PER_RESPONSE'; object-src 'none'; base-uri 'none'; report-to csp-endpoint
```

Report-Only mode records violations without blocking behavior. Collect reports, identify legitimate scripts/resources, fix the application, and then switch to enforcement. Do not include sensitive data in the report endpoint and control spam/abuse against the report-receiving endpoint.

With the `report-to` directive, you must configure the corresponding endpoint group using the `Reporting-Endpoints` response header (for example `Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"`). If older browsers or configurations need support, also evaluate `report-uri` according to your application's compatibility matrix.

### 7.3. CSP is not an HTML filter

CSP does not make data in the DOM safe. If the application renders data with `innerHTML`, a payload can still create markup and different behaviors; CSP can only block certain scripts or requests based on policy. CSP can also be overly broad or contain unsafe exceptions. Use CSP as a supplemental defense layer after fixing output handling.

Things to avoid:

- `'unsafe-inline'` in `script-src` when nonces/hashes can be used.
- `'unsafe-eval'` without an evaluated need.
- Allowing scripts from broad external hosts without control.
- Believing CSP alone can block every form of XSS.

## 8. Trusted Types: controlling paths into DOM sinks

**Trusted Types** is a browser mechanism (in supporting browsers) that controls sensitive DOM sinks by requiring values to be created through a declared policy. Instead of accepting an arbitrary string for certain sinks like HTML parsing, the application can require a trusted type such as `TrustedHTML`.

A CSP header can enable enforcement:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Illustrative example creating a policy using a sanitizer:

```js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true }
    });
  }
});

const safeHtml = htmlPolicy.createHTML(untrustedRichText);
container.innerHTML = safeHtml;
```

A policy is only safe if `createHTML` actually cleans the data according to an appropriate policy. **Do not create a policy that returns the raw input unchanged**:

```js
// Wrong: this policy only relabels the data type without cleaning it.
const unsafePolicy = trustedTypes.createPolicy("unsafe", {
  createHTML(input) {
    return input;
  }
});
```

Trusted Types does not sanitize on its own; it forces the application to route through a control point. You must inventory sinks, test third-party libraries, and evaluate target browser support. For browsers without support, the application must still remain safe through safe sinks, sanitizers, and CSP.

## 9. Cookies, SOP, and the limits of XSS

When an XSS script runs in the application's origin, SOP does not prevent the script from accessing same-origin resources. This is why XSS can be dangerous even when SOP is working properly.

| Mechanism | Effect in an XSS scenario |
| --- | --- |
| SOP | Prevents scripts from other origins from directly reading DOM/data; an XSS script already running in the app's origin holds that origin's privileges |
| `HttpOnly` cookie | Prevents reading the cookie via JavaScript; the browser still sends the cookie on eligible requests |
| `Secure` cookie | Protects cookie transmission over insecure connections; does not stop XSS scripts on HTTPS |
| `SameSite` cookie | Restricts certain cross-site requests; does not block scripts running same-origin |
| CORS | Controls cross-origin response reading permissions; does not protect same-origin data from XSS |
| CSRF token | Prevents forged requests from other contexts; XSS inside the origin can access many data items/flows used by legitimate pages |
| CSP | Reduces the ability of unintended scripts to load or execute; requires tight configuration |
| Trusted Types | Reduces paths for passing arbitrary strings into certain DOM sinks |

Do not treat `HttpOnly` as an XSS prevention measure. It is useful for protecting cookie secrets from direct reading, but malicious code can still call APIs and read permitted responses.

## 10. Frameworks and template engines

Modern frameworks typically auto-escape interpolated data in template text/attribute contexts. This mechanism is useful, but is only safe when using the right APIs and not bypassing default escaping.

| Framework/template type | Mechanism to watch |
| --- | --- |
| React | JSX text interpolation is escaped; `dangerouslySetInnerHTML` bypasses that mechanism |
| Angular | Template binding has contextual sanitization; `bypassSecurityTrust...` can skip checks |
| Vue | `{{ }}` interpolation escapes text; `v-html` inserts HTML |
| Server-side templates | Verify auto-escaping is enabled and matches the context; avoid marking arbitrary data as safe |

Principles:

- Do not disable auto-escaping globally.
- Do not use bypass APIs for user data.
- If HTML is required, sanitize per policy and keep usage paths explicit.
- Do not concatenate strings to build HTML/JS/URLs.
- Test admin pages, previews, HTML emails, and exports as well; a sink in an internal interface can still have severe impact.

## 11. Testing XSS in the browser

### 11.1. Safe DOM XSS lab

Create a local test page with the following content:

```html
<!doctype html>
<meta charset="utf-8">
<title>DOM XSS lab</title>
<h1>DOM XSS lab</h1>
<p id="output"></p>
<script>
  const value = new URLSearchParams(location.search).get("message") || "";
  document.querySelector("#output").innerHTML = value;
</script>
```

Open the page with a query containing harmless formatting markup, for example:

```text
?message=%3Cstrong%3EHello%20browser%3C%2Fstrong%3E
```

Observe the `<strong>` element created in the Elements tab. This is evidence that the string was parsed as HTML. Change `innerHTML` to `textContent`, reload, and observe the string displayed as text. This test demonstrates HTML injection; to assess executable XSS, use only harmless verification payloads on an isolated lab page, never on someone else's account or website.

On the same isolated localhost page, you can verify event-handler execution using a test payload that only displays an alert dialog:

```text
?message=%3Cimg%20src%3Dx%20onerror%3Dalert(1)%3E
```

If the test image fails to load, the event handler can run and show a dialog. After switching the sink to `textContent`, the same value displays solely as text. Do not use this test on a live website or an account outside your control.

### 11.2. Testing matrix

| ID | Source | Sink/target | Check | Expected result |
| --- | --- | --- | --- | --- |
| XSS-01 | Query string | `textContent` | Value containing markup characters | Displayed as text |
| XSS-02 | Query string | `innerHTML` in lab | Value containing harmless markup | Confirm browser parses into DOM; then fix the sink |
| XSS-03 | API response | Profile page | Stored content containing HTML characters | Does not execute when displayed |
| XSS-04 | `postMessage` | DOM | Wrong origin or invalid payload schema | Rejected |
| XSS-05 | User-entered URL | `href` | Protocol not on allowlist | Rejected |
| XSS-06 | Rich text | Sanitizer + HTML sink | Test elements/attributes outside allowlist | Stripped |
| XSS-07 | Script injection path | CSP | Script without nonce/hash or from disallowed source | Browser blocks per policy |
| XSS-08 | DOM sink | Trusted Types | Assign arbitrary string to protected sink | Supporting browser rejects enforcement |

### 11.3. Using DevTools

1. **Elements:** check whether data appears as a text node or an HTML element.
2. **Console:** check for CSP errors, Trusted Types errors, and JavaScript errors.
3. **Network:** inspect the HTML response, CSP headers, and loaded script sources.
4. **Sources:** set breakpoints at the source and sink; inspect values before and after processing.
5. **Application/Storage:** inspect data stored in localStorage/sessionStorage; do not copy real tokens into reports.
6. **Security/Issues:** check warnings related to mixed content or browser policies if present.

When you find a sink, trace the data back to its source. When you find a source, follow every data path to its sinks. A string validated against a schema is not automatically safe for use in an HTML context.

## 12. Common mistakes

| Misconception | Correct understanding |
| --- | --- |
| "Just filtering `<script>` stops all XSS." | XSS takes many forms across markup, event handlers, URLs, and parser contexts; contextual handling is required |
| "Data from the API/database is trustworthy." | Data may have been created and saved by another user; it must still be handled on render |
| "`encodeURIComponent` makes HTML safe." | This function encodes URL components, not HTML |
| "`textContent` and `innerHTML` are equivalent." | `textContent` creates text; `innerHTML` parses HTML |
| "CSP replaces output encoding." | CSP is a mitigation layer; data flows to sinks must still be fixed |
| "Trusted Types automatically cleans HTML." | Trusted Types enforces routing through a policy; the policy must sanitize properly |
| "HttpOnly stops all impact of XSS." | Scripts can still send requests using the current session and read permitted responses |
| "CORS prevents XSS scripts in the application." | CORS controls cross-origin response reading; XSS running same-origin has same-origin privileges |
| "The framework auto-escapes so no checks are needed." | Bypass APIs or HTML sinks can still introduce XSS |
| "Only user-facing pages need testing." | Admin pages, previews, emails, and exports can also render untrusted data |

## 13. Synthesis scenario: personal bio

**Scenario:** An application has a profile page that lets users enter a bio. Content is saved in the database and displayed on the public profile page. The product wants to support basic formatting such as paragraphs, lists, and links.

Design the solution:

1. Identify sources: input form, API response, and database.
2. List all sinks: profile page, admin page, preview, notifications/email, and export.
3. Choose the rich text policy: allowlist elements such as `p`, `strong`, `em`, `ul`, `ol`, `li`, `a`; explicitly decide allowed attributes and protocols for links.
4. Use a maintained HTML sanitizer configured with the allowlist; reject event handlers and invalid protocols.
5. Render using the sanitizer output; do not mix with `innerHTML` of unprocessed data.
6. Add CSP with nonces/hashes and do not enable `'unsafe-inline'` just to support user content.
7. Consider Trusted Types to control sinks; the policy must call the sanitizer.
8. Test legacy content, API data, and admin pages; verify valid content still renders.

### Sample report

| Flow | Risk | Mitigation | Evidence |
| --- | --- | --- | --- |
| Form → database | Malicious content gets stored | Schema validation; store according to data meaning | Test request and saved record |
| Database → profile | Stored XSS | Sanitizer + controlled HTML sink | Post-render DOM |
| Query → notice | Reflected/DOM XSS | `textContent` | Displayed as text |
| URL → link | Dangerous protocol/host | URL parser + allowlist | Protocol/host test cases |
| Unintended script | Payload execution | CSP nonce/hash | Console and CSP reports |
| Arbitrary DOM sink | String bypassing policy | Trusted Types | Browser rejects string assignment |

### Completion criteria

The design meets expectations when:

- Plain text data is rendered via safe sinks.
- Rich text only allows approved markup and attributes.
- URLs are parsed and verified for scheme/host as required.
- No untrusted data path leads directly into a script execution sink.
- CSP is enforced without unreviewed broad exceptions.
- Trusted Types (if used) has a policy that actually sanitizes.
- All pages sharing the same data are tested.

## 14. XSS prevention checklist

- [ ] Trace source → transformation → sink for untrusted data.
- [ ] Use `textContent`/DOM APIs for text content.
- [ ] Encode appropriately for HTML, attribute, URL, JavaScript, or CSS context.
- [ ] Avoid `innerHTML`, `document.write`, `eval`, `Function`, and string timers with untrusted data.
- [ ] If rich text is needed, use a dedicated HTML sanitizer with an allowlist.
- [ ] Parse and allowlist URL protocols/hosts before placing into URL sinks.
- [ ] Verify `postMessage` origin, source, and schema.
- [ ] Do not disable framework auto-escaping or use bypasses arbitrarily.
- [ ] Deploy tight CSP, preferring nonces/hashes and testing Report-Only first.
- [ ] Consider Trusted Types to govern DOM sinks.
- [ ] Configure `HttpOnly`, `Secure`, and `SameSite` cookies appropriately, but do not treat them as an XSS fix.
- [ ] Test legacy stored data, admin pages, previews, and all re-render locations.

### Key takeaways

**XSS occurs when untrusted data enters a context the browser can interpret as markup or executable code.** The primary defense is keeping source-to-sink boundaries clear: use safe DOM APIs for text, contextual encoding for templates, sanitizers for rich HTML, and URL allowlists for navigation. CSP and Trusted Types serve as supplemental mitigation layers; cookie flags do not remove the privileges of an XSS script already running inside the application's origin. Every display data flow must be verified in the browser.
