# DOM output

## Lesson Objectives

After this lesson, you will be able to explain how applications insert data into the Document Object Model (DOM), identify data sources and interpretation points in JavaScript, distinguish safe DOM APIs from sinks capable of executing or parsing markup, and evaluate risks of DOM-based XSS, HTML injection, DOM clobbering, and mutation XSS. You will also know how to use context-appropriate DOM APIs, sanitize rich HTML, apply Trusted Types and CSP, test source-to-sink flows within an approved scope, and monitor changes in client code.

## 1. What Is DOM Output?

**DOM output** is data that JavaScript or a framework inserts, updates, or replaces within a web page's DOM tree. The DOM is the object model constructed by the browser from an HTML document; scripts can read and modify nodes, attributes, content, form state, and UI structure while the page operates.

DOM output occurs in many operations:

- Displaying names, messages, search content, or API data.
- Creating HTML elements, links, images, forms, and menus with JavaScript.
- Rendering lists, tables, charts, or dynamically loaded content.
- Updating the UI after user interactions.
- Displaying rich text or user-supplied HTML content.
- Inserting query parameters, URL fragments, or `postMessage` messages into the page.
- Hydrating an application from data embedded in HTML by the server.
- Updating element attributes, URLs, CSS classes, styles, or state.

DOM output is a security boundary because the browser does not treat every assigned value as plain text. Some APIs insert data as text; others instruct the browser to parse a string as HTML, URLs, CSS, or scripts. If untrusted data enters an API interpreting the wrong context, it can alter page structure or execute code within the application's origin.

## 2. DOM and Source-to-Sink Data Flows

When reviewing DOM output, trace data from **source** (origin) to **sink** (consumption point). Sources can reside in URLs, storage, API responses, or messages from other windows. A sink is the DOM API or operation that receives data and determines how the browser interprets it.

```mermaid
flowchart TD
    A[URL, API, storage, postMessage, user input] --> B[JavaScript state / transformation]
    B --> C{Output context}
    C -->|Text| D[textContent / text node]
    C -->|HTML| E[HTML parser / innerHTML]
    C -->|URL| F[href / src / location]
    C -->|CSS| G[style / class]
    C -->|Script| H[eval / dynamic script]
    D --> I[DOM rendering]
    E --> I
    F --> I
    G --> I
    H --> I
```

A value can pass through multiple steps before reaching a sink. For example, an application reads `location.hash`, decodes the string, concatenates it into a template, and assigns it to `innerHTML`. Renaming variables or passing data through helper functions does not make it trusted. Identify all transformations, validations, encodings, and final consumption points.

### 2.1. Common Sources

| Source | Example | Notes |
|---|---|---|
| URL | `location.search`, `location.hash`, `location.pathname` | Users can control or send links containing arbitrary values |
| API response | JSON from backend or partner services | Database data can still originate from users |
| Web storage | `localStorage`, `sessionStorage` | Can be modified by same-origin scripts or the user |
| Browser messaging | `message` event, `postMessage` | Must verify origin, schema, and action permissions |
| Form/input | `value`, filename, contenteditable | Client-side validation can be bypassed |
| Referrer | `document.referrer` | May contain a URL controlled by the navigating source |
| Existing DOM | `textContent`, `innerHTML`, `dataset` | Content may have been modified by extensions or other scripts |
| Third-party SDK | Callbacks, event payloads, widget data | Depends on the vendor and script privileges on the page |

Do not assume a source is safe merely because it comes from a same-domain API. If the backend stores user content or syncs external data, responses can still contain untrusted strings. Similarly, `localStorage` is not an integrity-protected data store; users and same-origin scripts can alter values.

### 2.2. Common Sinks

| Sink/API | How the browser handles it | Risks to evaluate |
|---|---|---|
| `textContent` | Sets content as text | Generally suitable for displaying untrusted strings |
| `innerText` | Sets/reads text factoring in layout | Generally does not parse HTML; can trigger reflow and whitespace differences |
| `createTextNode()` | Creates a text node | Suitable for text content |
| `innerHTML` | Parses string as markup | HTML injection and XSS if data is unsanitized |
| `outerHTML` | Replaces element with markup | Same risk category as HTML parser sinks |
| `insertAdjacentHTML()` | Parses HTML string at specified position | HTML injection and XSS |
| `document.write()` | Writes content into the document stream | Can parse markup/scripts and alter the document |
| `DOMParser` | Parses string into a document | Parsing is not sanitization; content can become dangerous when inserted into the page |
| `Range.createContextualFragment()` | Creates fragment from markup string | Browser parses HTML by context |
| `eval()` / `Function()` | Interprets string as JavaScript | Code injection |
| Dynamic script `src` | Loads and executes script | Script source may be controllable or untrusted |
| `href`, `src`, `action` | Assigns URL target for element | Unsafe scheme or destination |
| `style` / CSSOM | Assigns CSS values | CSS injection or unintended resource loading |

This list is a starting point. Frameworks, libraries, and wrappers can hide sinks inside helpers like `html()`, `renderRaw()`, `dangerouslySetInnerHTML`, or similar directives. Reviews must locate both direct APIs and framework abstractions.

## 3. Choosing Safe DOM APIs by Purpose

For data that must be displayed as text, prefer APIs creating text nodes over HTML parser sinks.

Example:

```javascript
const message = document.querySelector("#status");
message.textContent = apiResponse.message;
```

If UI structure must be created, build elements via DOM APIs and assign each value according to attribute type:

```javascript
const item = document.createElement("li");
const label = document.createElement("span");

label.textContent = product.name;
item.append(label);
document.querySelector("#products").append(item);
```

This keeps `product.name` as text, without instructing the browser to parse it as HTML. It also keeps element structure and data separated.

### 3.1. `textContent` and `innerText`

`textContent` sets a node's text content without interpreting strings as HTML. This is typically the right choice for dynamic text content. `innerText` accounts for layout and CSS, can trigger reflows, and can return different text than `textContent`; it is also not an HTML parser sink.

Do not use `innerHTML` just because you want to display strings with special characters. If the goal is text, use a text API. If line breaks are needed, create `<br>` nodes or use CSS `white-space` as appropriate instead of converting strings into HTML.

### 3.2. Attributes and `setAttribute`

Assigning fixed attributes via properties or `setAttribute` can be appropriate when attribute names are controlled by code. However, values still require context-aware handling. Do not construct attribute names from input and never assign untrusted data into event attributes such as `onclick`, `onerror`, or `onload`.

For instance, `element.setAttribute("title", userText)` does not carry the same semantics as constructing `onerror` from a string. However, if the attribute is `href`, `src`, `action`, or an attribute capable of triggering navigation/content loading, validate the URL before assignment.

### 3.3. `dataset` and Hidden State

`dataset` is convenient for storing metadata on elements, yet data remains viewable and editable by users. Never store secrets, permissions, or security decisions in `data-*` and trust them upon receiving events. The server must verify all IDs, tenants, and actions when the client sends requests.

## 4. Handling URLs Before Placing Them in the DOM

URLs are a distinct context. An attribute-encoded string can still contain an unwanted scheme or destination. Before assigning to `href`, `src`, `action`, or navigating, parse and check against policy.

Example permitting only HTTPS links to approved hosts:

```javascript
function approvedLink(rawValue) {
  const url = new URL(rawValue, window.location.origin);
  const allowedHosts = new Set(["docs.example.com", "support.example.com"]);

  if (url.protocol !== "https:") {
    throw new Error("Unsupported URL scheme");
  }

  if (!allowedHosts.has(url.hostname)) {
    throw new Error("Destination is not allowed");
  }

  return url.href;
}

const link = document.createElement("a");
link.textContent = "Open help page";
link.href = approvedLink(apiResponse.helpUrl);
link.rel = "noopener noreferrer";
document.querySelector("#help").append(link);
```

This example should be tailored to business rules. If the application allows relative URLs, define the base origin and path rules explicitly. When opening a new tab, use `rel="noopener noreferrer"` as appropriate. Do not check merely with `startsWith("https://trusted.example")`, because strings can contain different hostnames or confusing representations.

For images or media, restrict schemes and loading sources per policy. For `iframe`, check `src`, sandboxing, origin allowlists, and `postMessage` communication. Do not permit arbitrary URLs merely because they are stored in configuration or returned by an API.

## 5. CSS and Class Output

CSS values can affect UI layout and occasionally trigger resource fetch requests. Avoid concatenating CSS strings from untrusted input or letting users supply arbitrary style snippets.

For UI states, prefer mapping data to predefined classes:

```javascript
const statusClasses = {
  pending: "status-pending",
  active: "status-active",
  blocked: "status-blocked"
};

const status = document.querySelector("#account-status");
status.className = statusClasses[account.status] ?? "status-unknown";
```

Do not use untrusted data as class names if it can affect selectors or trigger other application logic. If custom colors are needed, validate against allowed formats and value ranges and assign via CSS custom properties; do not accept raw CSS blocks from users without a dedicated sandbox model.

## 6. HTML Insertion and Rich Content

Some features must render rich text, CMS content, or HTML fragments created by editors. In that case, using an HTML parser sink may be a business requirement, but content must be sanitized by a maintained library with an explicit allowlist policy.

Principles:

- Never pass untrusted HTML directly into `innerHTML`, `outerHTML`, or `insertAdjacentHTML`.
- Use a dedicated sanitizer rather than hand-written regex.
- Permit only truly required tags, attributes, and URL schemes.
- Strip event handlers, scripts, embedded content, and dangerous attributes.
- Evaluate SVG, MathML, namespaces, and complex HTML structures if permitted by the product.
- Do not concatenate unsanitized strings after sanitization.
- Update the sanitizer and re-verify the policy when browsers or libraries change.
- Maintain a process to reprocess stored data if a legacy policy is found to be unsafe.

Illustrative example when the application needs to display sanitized HTML:

```javascript
const cleanMarkup = DOMPurify.sanitize(untrustedMarkup, {
  USE_PROFILES: { html: true }
});

document.querySelector("#article-body").innerHTML = cleanMarkup;
```

This is an illustrative example, not a configuration suitable for every application. Verify version, profiles, allowlists, URL policies, and Trusted Types integration. If only text needs to be displayed, no HTML sanitizer is needed; using `textContent` is simpler and carries less risk.

### 6.1. Sanitization Differs from Encoding

Encoding keeps data as text within a context. Sanitization strips or transforms parts of markup to retain only a permitted subset. The two mechanisms serve different purposes. Rich HTML requires a sanitizer; ordinary text should enter the DOM via text APIs or contextual encoding.

### 6.2. Do Not Treat `DOMParser` as a Sanitizer

`DOMParser` can create a document from an HTML string, but parsing does not make content safe. Dangerous nodes can persist and become active when transferred into the active document. If markup must be parsed, still sanitize prior to insertion and validate permitted URLs, attributes, and nodes.

Similarly, `Range.createContextualFragment()` and `template.innerHTML` still invoke markup parsing mechanisms. Creating a detached fragment or template does not remove XSS on its own.

## 7. DOM-Based XSS

**DOM-based XSS** occurs when client-side JavaScript passes untrusted data into a sink that causes the browser to interpret data as HTML or script. Unlike traditional reflected or stored XSS, the flaw can reside entirely in client code without requiring the server to reflect the string in an HTML response.

A typical flow:

1. User opens a URL containing a query parameter or fragment.
2. JavaScript reads the value from `location.search` or `location.hash`.
3. Code transforms or concatenates the string into UI content.
4. The string is assigned to `innerHTML` or a similar sink.
5. The browser parses the markup and can execute dangerous content.

Data sources are not limited to URLs. API responses, `postMessage`, web storage, referrer, filenames, and content from third-party widgets can also reach sinks.

### 7.1. Source-to-Sink Analysis

During review, identify sources and trace every path to sinks. Common sources:

- `location.search`, `location.hash`, `location.href`.
- `document.referrer`.
- `window.name`.
- `message` events and `event.data`.
- `localStorage` and `sessionStorage`.
- API responses or WebSocket data.
- Form values and `contenteditable` content.

Sinks requiring attention:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- `eval`, `Function`, timers receiving code strings, and input-driven dynamic imports.
- `href`, `src`, `action`, `srcdoc`, and `location` navigation.
- `style`, CSS text, and dynamic CSS-creation APIs.
- Templates or framework helpers allowing raw HTML rendering.

Searching API names is the first step; read surrounding context to know whether data is genuinely untrusted, properly validated/sanitized, and whether the sink interprets strings. A string passed to `textContent` does not carry the same risk as one passed to `innerHTML`.

### 7.2. Frameworks Do Not Automatically Protect Every Render Path

Frameworks typically escape content in default templates. However, escape-hatch APIs can bypass this mechanism, such as raw HTML directives, `dangerouslySetInnerHTML`, `v-html`, `bypassSecurityTrust...`, or custom render helpers.

Reviews must determine:

- Default escaping mechanisms and framework exceptions.
- Which components receive HTML from APIs or CMSs.
- Which helpers mark data as trusted.
- Whether custom sanitizers or policy bypasses exist.
- Where the DOM is updated directly outside the component system.
- Whether third-party widgets inject HTML or scripts into the page.

Do not mark data as trusted just to silence warnings or make UI rendering work. Use escape hatches only when content has passed controls and has an accountable owner.

## 8. DOM Clobbering

**DOM clobbering** is a class of techniques in which HTML elements with `id` or `name` attributes are crafted to affect properties exposed by the browser on `window`, `document`, or forms. If an application relies on those named properties as trusted variables or references, user-controlled elements can alter how code behaves.

Design-level risk examples:

- Code reads `window.config` or `document.forms.login` relying on automatically exposed element names.
- Injected HTML content creates an element with an `id` matching a variable or property name used by the application.
- A form field carries a `name` colliding with an expected property or method on the form.
- A sanitizer allows arbitrary `id`/`name` values while the application relies on named access.

Mitigations:

- Use `document.getElementById()` or `querySelector()` with fixed selectors instead of relying on implicit globals.
- Keep DOM references in module variables or closures created by trusted code.
- Avoid setting arbitrary `id`/`name` attributes from user content; prefix or allowlist when needed.
- Do not use DOM properties shadowable by named properties as trusted configuration sources.
- Sanitize HTML per an appropriate policy and test `id`/`name` constructs.
- Use configuration objects constructed explicitly in code rather than reading dynamically named properties from `window`.

DOM clobbering does not always lead directly to XSS. Impact depends on how the application uses named properties; it can cause logic flaws, bypass checks, or route into unsafe sinks.

## 9. Mutation XSS and Parser Differentials

**Mutation XSS (mXSS)** is a situation where content is sanitized or checked under one representation, yet after the browser parses, normalizes, or mutates the DOM, the resulting structure differs from the sanitizer's assumptions. Certain HTML/SVG/MathML combinations or complex nested markup can cause parse/serialize cycles to change meaning.

To reduce risk:

- Use a maintained, parser-aware sanitizer kept aligned with browser behavior.
- Never use regex or hand-rolled rules to clean complex markup.
- Do not sanitize once and then transform/re-serialize through a different parser without re-checking.
- Restrict permitted HTML, SVG, MathML, and namespaces to business needs.
- Use Trusted Types to limit code paths capable of passing arbitrary strings into sinks.
- Maintain regression tests for stored content and permitted markup structures.

If the application does not require rich HTML, the most effective mitigation is avoiding HTML parser sinks altogether for untrusted data.

## 10. Trusted Types

Trusted Types is a browser mechanism helping control passing strings into sensitive sinks such as HTML and scripts. When enforcement is enabled, applications must provide values of the corresponding trusted type rather than passing arbitrary strings to sinks.

Trusted Types centralizes control over points creating HTML/scripts, but does not clean data automatically. Policies creating trusted values must invoke a reviewed sanitizer or verification workflow. A policy permitting every string defeats the protection.

Implementation steps:

1. Inventory sinks and helpers able to pass strings into HTML/scripts.
2. Identify where rich HTML is required and where code can switch to text APIs.
3. Create explicit policies using a maintained sanitizer and appropriate allowlist.
4. Enable reporting/compatibility checks before enforcement on large applications.
5. Migrate component groups incrementally to trusted values.
6. Enable enforcement in phases and monitor runtime errors.
7. Review all policy changes and forbid arbitrary bypass policies.

Trusted Types is commonly combined with CSP. Support varies by browser; check compatibility and keep foundational controls such as output encoding, sanitizers, and safe DOM APIs for all clients.

## 11. CSP and Script Protection

Content Security Policy (CSP) restricts script sources and certain resource types a page may load or execute. CSP can reduce the impact of certain injection bugs, but does not replace source-to-sink reviews or safe DOM handling.

Configuration directions:

- Use `script-src` with nonces or hashes instead of unnecessarily broad sources.
- Avoid `unsafe-inline` and `unsafe-eval` if the application can migrate away from them.
- Set `object-src 'none'` if plugin objects are unnecessary.
- Use `base-uri` to restrict unexpected changes to relative URL resolution.
- Limit `connect-src`, `frame-src`, and `img-src` to necessary services.
- Set `frame-ancestors` matching embedding requirements.
- Collect and process CSP violation reports safely.

If DOM output relies on inline scripts, design nonces/hashes consistently with responses. Do not use a static nonce or reuse across multiple responses. Test CSP against real routes and states; an overly broad policy just to silence console warnings substantially reduces protection.

## 12. Third-Party Scripts and DOM Trust Boundaries

Third-party scripts running in a page generally have the ability to read or modify the DOM within the origin, unless isolated by another architecture. A chat widget, analytics script, or payment script can access data handled by the page and create DOM nodes.

Evaluate:

- Which hostname serves the script and who owns it?
- Is content pinned or verified with SRI where appropriate?
- Does the script read forms, DOM, tokens, or account data?
- What data is transmitted externally and for what purpose?
- Is the script loaded prior to user consent?
- Can it be isolated using an iframe sandbox or separate origin?
- Is there a kill-switch or vendor-switching mechanism in case of an incident?

Do not place secrets or unnecessary data in the DOM assuming third-party scripts will not read them. If a widget needs data, provide only minimal fields and use a controlled integration protocol.

## 13. Web Components, Iframes, and Cross-Context Communication

Web components and shadow DOM encapsulate structure, styles, and logic, yet do not create a strong security boundary by themselves. Same-origin scripts can still hold broad privileges; content inserted into components still needs context-aware handling.

For iframes:

- Use `sandbox` with the minimum set of required permissions.
- Restrict origins and frame sources via CSP.
- Verify `event.origin` and schemas on `postMessage`.
- Use an explicit `targetOrigin` instead of wildcards when sending sensitive messages.
- Do not transmit tokens or sensitive data if unneeded.
- Validate all `src` URLs and `srcdoc` contents.

When receiving `postMessage`, do not check only origin—also validate message structure, action type, and caller permissions. A valid origin can still send malformed data or request out-of-scope operations.

## 14. Controlled DOM Output Review Process

Reviews require a clear scope: domains, routes, environments, account types, components, source repositories, and operational limits. Combine static code review, browser Developer Tools, and test accounts in approved environments.

Reference process:

1. **Confirm scope:** list in-scope applications, routes, environments, accounts, and features.
2. **Map sources:** locate URLs, API responses, storage, forms, `postMessage`, third-party callbacks, and DOM data.
3. **Map sinks:** locate HTML parser sinks, script execution, URLs, CSS, and framework raw-render helpers.
4. **Trace flows:** connect sources to sinks across decoding, transformation, validation, escaping, and sanitization steps.
5. **Assess contexts:** determine whether the sink interprets data as text, HTML, URL, CSS, or script.
6. **Check sanitizers/frameworks:** inspect auto-escape, allowlists, Trusted Types, and bypass APIs.
7. **Review browser policies:** inspect CSP, nonces/hashes, Trusted Types enforcement, and third-party scripts.
8. **Safe verification:** use harmless markers, synthetic data, and test accounts; do not run impactful payloads against real users.
9. **Record findings:** state source, sink, path, context, impact, owner, and remediation.
10. **Retest:** re-verify the component and every route calling the helper post-release.

```mermaid
flowchart TD
    A[Approve scope] --> B[Inventory sources]
    B --> C[Inventory sinks]
    C --> D[Trace source-to-sink]
    D --> E[Review contexts and sanitizers]
    E --> F[Review CSP / Trusted Types]
    F --> G[Safe validation]
    G --> H[Findings and remediation]
    H --> I[Retest client code]
```

You do not need to execute XSS payloads in production to prove data reaches an unsafe sink. Verify via code review, harmless markers, test harnesses, and sanitizer configurations. If runtime testing is needed, use staging or an isolated environment, test accounts, and synthetic data.

## 15. Recording Findings and Prioritizing Remediation

A DOM output finding should document source, sink, component, route, output context, transformation steps, and trigger conditions. Evidence must redact tokens, personal data, and sensitive details.

| Finding | Potential impact | Remediation direction |
|---|---|---|
| URL fragment enters `innerHTML` | DOM-based XSS | Use `textContent` or a sanitizer if rich HTML is needed |
| API content rendered raw | Stored/DOM XSS | Contextual rendering and allowlist sanitizer |
| Dynamic URL assigned unchecked | Unexpected navigation or resource load | Parse URL and allowlist scheme/host |
| Input controls attribute name | Event handler or markup injection | Use fixed properties, allowlist, and avoid generating event attributes |
| HTML with arbitrary `id`/`name` | DOM clobbering | Avoid named access, constrain ID/name, and check sanitizer |
| Markup mutates after sanitization | Mutation XSS | Update sanitizer, restrict namespaces, and test parser behavior |
| Framework raw render bypass | Bypasses auto-escaping | Remove bypass or add sanitizer and review |
| Third-party script overly privileged | Reads/alters DOM or data | Minimize data, isolate, and control script sources |
| Missing Trusted Types/CSP | Increases exploitable injection paths | Phased enforcement and nonce/hash CSP |

Prioritize based on whether data comes from users or external parties, page sensitivity, viewer privileges, shared component reach, and executability. A sink used on an admin page or invoked by many routes creates broader impact than a localized component.

## 16. Example: Rendering Comment Content

Suppose an application fetches comments from an API and renders them on an article page. Comments may be plain text or rich text depending on content type.

**Plain text case:**

```javascript
const comment = document.createElement("p");
comment.textContent = apiComment.body;
document.querySelector("#comments").append(comment);
```

The string enters a text node and is not parsed as HTML.

**Permitted rich text case:**

```javascript
const safeMarkup = DOMPurify.sanitize(apiComment.richBody, {
  USE_PROFILES: { html: true }
});

const comment = document.createElement("div");
comment.innerHTML = safeMarkup;
document.querySelector("#comments").append(comment);
```

The rich-text branch requires a configured, up-to-date sanitizer checking URL schemes and tag/attribute allowlists. If the product does not need markup, avoid this branch altogether. Audit previously stored content as well as all other routes rendering the same comments.

During review, the team checks the API source, comment store, sanitizer, rendering component, and CSP. Using harmless markers in test accounts, they verify markers appear as plain text or allowlisted markup while confirming no cross-tenant data exists in responses.

## 17. Monitoring Changes to DOM Output

DOM output evolves when components are added, frameworks upgraded, widgets integrated, sanitizers altered, or data flows updated. Track these changes in reviews and CI/CD.

Monitor:

- New sources such as query parameters, `postMessage`, storage, or API responses.
- New sinks or changes to `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write` usage.
- Changes to raw HTML directives or framework bypass APIs.
- Changes to sanitizers, allowlists, HTML profiles, or Trusted Types policies.
- Changes to CSP, nonces/hashes, and third-party script sources.
- Changes to URL attributes, redirects, iframes, or dynamic script loading.
- Changes to DOM IDs/names affecting named access.
- Changes to SVG/MathML or rich-text handling.
- Changes to source maps, bundles, or dependencies affecting client rendering.

Lint rules, static analysis, dependency scans, and regression tests can be integrated into pipelines. Alerts must be reviewed in context; a sink does not automatically prove a vulnerability if data is handled safely, though every bypass requires an owner and clear rationale.

Metrics to track:

- Number of unclassified or unowned source-to-sink flows.
- Remaining raw HTML sinks and percentage with sanitizer/justification.
- Open DOM XSS or HTML injection findings.
- Percentage of rich-text components using a maintained sanitizer.
- Percentage of applications enforcing baseline CSP and Trusted Types.
- Count of third-party scripts with access to DOM and sensitive data.
- Number of DOM sink or bypass changes reviewed prior to release.
- Time to remediate findings from discovery to retest.

## 18. Common Misconceptions

- **"Data from a same-domain API is safe."** APIs can return data originating from users or third parties.
- **"Only `innerHTML` is dangerous."** URLs, CSS, scripts, templates, and framework helpers can also act as sinks.
- **"DOMParser makes HTML safe."** Parsers only parse; they do not sanitize or verify content.
- **"Using a sanitizer means all HTML is safe."** Policy, version, namespaces, and post-sanitization edits all impact safety.
- **"Frameworks auto-escape every case."** Raw HTML directives and bypass APIs can skip default protections.
- **"Trusted Types cleans strings automatically."** Policies producing trusted values must still perform proper sanitization.
- **"HttpOnly prevents DOM XSS."** Scripts can still manipulate the DOM and issue requests inside the user's session.
- **"Shadow DOM is a security sandbox."** Shadow DOM encapsulates UI, not full security boundaries.
- **"IDs and names are just HTML labels."** Named properties can alter how code accesses objects in the DOM.
- **"CSP replaces fixing sinks."** CSP is a mitigation layer; source-to-sink flows still require proper handling.

## 19. DOM Output Review Checklist

- [ ] Inventoried sources from URLs, APIs, storage, forms, `postMessage`, and third-party callbacks?
- [ ] Inventoried sinks in JavaScript, frameworks, and internal helpers?
- [ ] Traced source-to-sink across all decoding, transformation, and validation steps?
- [ ] Does text data use `textContent`, text nodes, or safe rendering mechanisms?
- [ ] Are `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, and parser APIs controlled?
- [ ] Are URLs parsed and allowlisted by scheme/host before assignment into the DOM?
- [ ] Do CSS and dynamic classes use allowlists instead of arbitrary string concatenation?
- [ ] Does rich HTML have a maintained sanitizer and an explicit allowlist?
- [ ] Are DOMParser/fragments avoided as a mistaken sanitization control?
- [ ] Do framework raw HTML directives and bypass APIs have owners/justifications?
- [ ] Has DOM clobbering via `id`/`name` and named properties been evaluated?
- [ ] Do mutation XSS and HTML/SVG/MathML namespaces align with policy?
- [ ] Do Trusted Types policies genuinely sanitize and undergo review?
- [ ] Does CSP use nonces/hashes with script sources restricted per requirements?
- [ ] Do third-party scripts, iframes, and `postMessage` have clear trust boundaries?
- [ ] Does testing use harmless markers, synthetic data, and approved environments?
- [ ] Do findings include source, sink, context, owner, remediation, and retest evidence?
- [ ] Are changes to DOM sinks, sanitizers, CSP, and frameworks tracked in CI/CD?

## Conclusion

DOM output is where JavaScript introduces data into browser structure and behavior. By tracing source-to-sink paths, using text APIs for plain text, allowlist-validating URLs and CSS, sanitizing rich HTML, restricting raw rendering, addressing DOM clobbering and mutation XSS, and applying appropriate Trusted Types/CSP, teams can reduce DOM-based XSS risks and better control how untrusted data affects web interfaces.
