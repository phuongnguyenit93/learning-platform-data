# DOM-based XSS

## 1. What is DOM-based XSS?

DOM-based Cross-Site Scripting occurs when browser-side JavaScript code passes untrusted data into a usage point capable of interpreting that data as HTML or executable code. When the boundary between data and code is broken, content controlled by another party can run inside the application's page context.

A page may receive completely normal initial HTML from the server yet develop a bug when JavaScript processes URLs, browser-stored data, or messages from another window. Therefore, inspecting only server HTML responses is insufficient to evaluate DOM-based XSS.

In security requirements design, the central question is:

> Which data can be controlled from outside the component, what transformations does it pass through, and at which point is the browser permitted to interpret it as potentially executable content?

This lesson focuses on turning answers into concrete requirements for web UIs: classifying sources and sinks, choosing appropriate APIs, controlling rich HTML exceptions, and specifying acceptance evidence.

### 1.1. Impact stems from page privileges

When unintended JavaScript executes within the application's origin, it can manipulate the DOM, read data accessible to in-page scripts, and send requests within the user's session context.

Cookies with the `HttpOnly` attribute cannot be read directly by JavaScript. However, that attribute does not stop malicious scripts from performing actions from a logged-in page or reading data displayed in the UI. Therefore, having `HttpOnly` cookies cannot be used to conclude XSS has no impact.

Specific impact scope depends on features, user privileges, browser policies, and other protections. Requirements should tie to real assets, such as integrity of checkout screens, personal data in dashboards, or admin operations.

### 1.2. DOM-based does not mean reflected from URL only

Two classification axes are often mixed up:

| Classification question | Some possibilities |
|---|---|
| Where does data come from and is it persisted? | Reflected from request, stored in backend, stored on client |
| Which component places data into a dangerous context? | Server-side rendering, client-side JavaScript manipulating DOM |

A comment stored in the database can arrive at the browser via JSON and then be passed into `innerHTML`. That case involves stored data as source and a DOM-side insertion point.

Conversely, URL fragment data can be processed by JavaScript entirely on the client; fragments are not automatically sent in HTTP requests. The server may never see the offending data in normal requests.

Hence, requirements must never state that DOM-based XSS "only needs checking query parameters" or "occurs only with unstored data."

## 2. Source → transformation → sink model

### 2.1. Source: where untrusted data enters

A source is a point where client-side code receives data that may be influenced from outside the component's trust boundary.

Examples:

| Source | Why it must be examined |
|---|---|
| URL query and fragment | Can be crafted into links by others |
| Form content | User-entered; may be shared or stored |
| API responses | May contain data created by other users |
| `localStorage`, `sessionStorage`, `IndexedDB` | Storage locations, not guarantees that data is trusted |
| `postMessage` messages | May arrive from another window or frame |
| `document.referrer` | Depends on referring page and referrer policy |
| Values from DOM attributes or `data-*` | Trust level depends on the source that created the attribute |
| Data returned by libraries, widgets, or integrated scripts | Trust boundary exists between app and external components |

Not every value read from the APIs above is dangerous data. What must be done is assess controllability and usage context rather than treating an API name as an automatic verdict.

A JSON response from an internal API can still contain display names, descriptions, or comments entered by other users. "Came from our own server" does not mean "permitted to be interpreted as HTML."

### 2.2. Transformations do not inherently create trust

Data may pass through:

- Parsing queries with `URLSearchParams`.
- Decoding JSON.
- Percent-decoding.
- String concatenation or template literals.
- Uppercasing, lowercasing, or length truncation.
- Writing into component state.
- Storing and reading back from browser storage.

These steps may change representation, yet they do not automatically make data safe for HTML or JavaScript.

For instance, `JSON.parse` validates JSON structure and creates matching JavaScript values. It is not tasked with stripping dangerous HTML inside a string field. Likewise, URL-decoded data still must be used with APIs matching the target context.

### 2.3. Sink: where data is interpreted

A sink is a point where data enters an interpretation mechanism with security significance.

Groups requiring attention:

| Sink group | Examples | Risk to control |
|---|---|---|
| HTML parsing | `innerHTML`, `outerHTML`, `insertAdjacentHTML` | Data turned into DOM structure |
| Document writing | `document.write` | Injecting content into document parse stream |
| JavaScript compilation or evaluation | `eval`, `new Function` | Data becomes code |
| String-accepting timers | `setTimeout` or `setInterval` with string argument | String evaluated as code |
| Event-handling attributes | Assigning strings to `on*` attributes | Data becomes event handler |
| Navigation or resource-loading URLs | `href`, `src`, `location` depending on element and usage | Scheme or destination may be disallowed |
| Framework escape hatches | Raw HTML render APIs | Bypassing default escaping mechanisms |

Different sinks do not share the same mitigation. `textContent` solves text display needs, yet does not validate whether a URL is an allowed destination. An HTML sanitizer can support rich HTML, yet does not turn `eval` into a good choice for running data.

What matters is accurately classifying the function of the target sink.

## 3. Example: query parameter entering innerHTML

### 3.1. Code that loses the data boundary

Suppose a screen displays a keyword taken from the URL:

```javascript
const params = new URL(window.location.href).searchParams;
const query = params.get("q") ?? "";

const resultTitle = document.querySelector("#result-title");
resultTitle.innerHTML = "Results for: " + query;
```

Here:

```text
Source: parameter q
Transformation: query parsing and string concatenation
Sink: innerHTML
```

If `query` contains markup, the browser can create elements instead of merely showing characters. Whether execution results depends on inserted structure and context, yet the design flaw already occurred the moment a field needing only text was handed to the HTML parser.

Do not conclude a sink is safe just because "a script tag inserted via `innerHTML` did not run in one test case." Other HTML structures and attributes can still trigger unintended behavior.

### 3.2. Code suited for text needs

```javascript
const params = new URL(window.location.href).searchParams;
const query = params.get("q") ?? "";

const resultTitle = document.querySelector("#result-title");
if (!resultTitle) {
    throw new Error("Missing result-title element");
}

resultTitle.textContent = "Results for: " + query;
```

`textContent` sets content as text. If `query` is:

```text
<b>example</b>
```

the user sees those exact characters; no new `b` element is created by assigning `textContent`.

The security requirement can state:

> The search-keyword display component must insert parsed `q` values into the DOM using a text API. `q` data must not pass to an HTML parser or JavaScript evaluator. Strings containing angle brackets must display verbatim as data.

This requirement describes both the intended method and observable outcome, rather than merely saying "prevent XSS."

### 3.3. When both fixed structure and dynamic data are needed

If needing to emphasize the keyword, concatenating an HTML string is unnecessary:

```javascript
function renderSearchTitle(container, rawQuery) {
    const prefix = document.createTextNode("Results for: ");
    const strong = document.createElement("strong");
    strong.textContent = rawQuery;

    container.replaceChildren(prefix, strong);
}
```

The `strong` structure is created by the application using a fixed element name; user data is assigned as text. There is no step converting `rawQuery` into markup.

DOM creation APIs preserve boundaries only when element names, attributes, and values with execution semantics are also controlled. For instance, creating a `script` element or assigning an unvalidated URL still carries risk even without `innerHTML`.

## 4. Choosing controls by actual context

### 4.1. Text: prefer text APIs

Needs such as usernames, statuses, notices, and search keywords normally require only text.

Requirements should prioritize:

- `textContent` for a text display region.
- `createTextNode` when building a DOM tree spanning multiple elements.
- Clearly defined default text bindings of frameworks.
- Purpose-specific data attributes that are never later concatenated into code or markup.

Avoid the rule "encode once on input and use everywhere." One value may be displayed in HTML, placed in URLs, JSON, or logs; contexts have differing requirements.

### 4.2. Attributes: examine attribute semantics

Setting attributes via `setAttribute` does not automatically make every attribute safe.

For example:

```javascript
element.setAttribute("title", userText);
```

aims to display text inside the `title` attribute. Yet:

```javascript
element.setAttribute("onclick", userText);
```

passes data into an attribute with execution semantics.

Requirements must control attribute names rather than letting users freely pick attribute names and values. Attributes accepting URLs, CSS, or code must have dedicated policies.

When creating event handlers, attach an application-defined function:

```javascript
button.addEventListener("click", () => {
    showDetails(itemId);
});
```

`itemId` still needs validation and authorization checks inside `showDetails`, yet it is not concatenated into a JavaScript string for execution.

### 4.3. URLs: parse and enforce destination policy

For `href` or navigation operations, HTML encoding or property assignment does not strip unwanted schemes.

An example policy for document links permitting only same-origin HTTPS:

```javascript
function parseAllowedDocumentUrl(rawValue) {
    const target = new URL(rawValue, window.location.origin);

    if (target.protocol !== "https:") {
        throw new Error("Unsupported document URL scheme");
    }

    if (target.origin !== window.location.origin) {
        throw new Error("Document URL must stay within the application origin");
    }

    if (target.username !== "" || target.password !== "") {
        throw new Error("User information is not allowed in document URLs");
    }

    return target;
}

function renderDocumentLink(anchor, rawLabel, rawUrl) {
    const allowedUrl = parseAllowedDocumentUrl(rawUrl);

    anchor.textContent = rawLabel;
    anchor.href = allowedUrl.href;
}
```

This example has an intentionally narrow policy: HTTPS environment, same origin. A product needing external links must have a designed allowlist or ruleset. Same origin also does not automatically mean every internal route is permitted; add route restrictions if the feature requires them.

The core point is parsing URLs via API, validating meaningful components, and then using the validated value. Never treat an HTML-encoded string as proof a URL can navigate safely.

### 4.4. JavaScript: use data and functions, avoid generating code from strings

If the server returns an action to execute, use a finite set of actions:

```javascript
const actions = new Map([
    ["openHelp", () => openHelpPanel()],
    ["refreshList", () => refreshList()]
]);

function dispatchAction(actionName) {
    const action = actions.get(actionName);

    if (!action) {
        throw new Error("Unknown action");
    }

    action();
}
```

Never use `eval` to run function names or code snippets returned by an API. Data must select within an application-defined behavioral contract, never become arbitrary programs.

Similarly, timers should accept functions:

```javascript
setTimeout(() => refreshList(), 1000);
```

instead of a code string.

## 5. Rich HTML: exceptions must have explicit policies

### 5.1. Escaping and sanitizing solve two different needs

If the requirement is solely displaying text, keep it as text.

If the product allows an HTML subset, such as paragraphs, lists, and links in course descriptions, sanitization under a rich HTML policy is needed. Sanitization parses content and keeps only permitted structures.

| Need | Appropriate measure |
|---|---|
| Display user-entered characters | Text APIs or contextual escaping |
| Retain a subset of HTML formatting | HTML sanitizer with concrete policy |
| Execute user-supplied JavaScript | Does not belong to same defense model; requires dedicated isolation architecture |
| Display complete external HTML | Requires isolation, privilege, and provenance evaluation; never assume a sanitizer is a default solution for all documents |

A regex stripping `script` strings is not a reliable HTML sanitizer. HTML has too many representations, attributes, and parsing rules to control with a few simple string replacements.

### 5.2. What must a rich HTML policy describe?

A policy should specify:

- Permitted element set and their purposes.
- Permitted attribute set per element type.
- URL policy for `href` or `src` if allowed.
- Handling of event handlers, `style`, SVG, MathML, `form`, `iframe`, and custom elements.
- Handling of non-conforming content: strip, keep as text, or reject.
- Size and depth limits if availability protection is required.
- Which component owns sanitization, where output is inserted, and how updates are managed.

Not every application needs to allow images, SVG, or arbitrary CSS. A smaller formatting set meeting business needs is easier to specify and verify.

### 5.3. Sanitizer boundary illustration

```javascript
function renderRichDescription(container, rawHtml, richHtmlSanitizer) {
    const sanitizedHtml = richHtmlSanitizer.sanitize(rawHtml);
    container.innerHTML = sanitizedHtml;
}
```

This is an architectural illustration, not a sanitizer implementation. `richHtmlSanitizer` must be a component selected, configured, and maintained per product policy.

The `innerHTML` exception here must be confined inside an owned wrapper. Do not let other screens bypass the wrapper by attaching a "sanitized" label to arbitrary strings.

If the application enforces Trusted Types, the wrapper must integrate the value type accepted by the Trusted Types policy rather than assuming a string will always be permitted into the sink.

### 5.4. Do not undo guarantees after sanitization

After sanitizing, subsequent transformations can break initial assumptions. Examples:

- Concatenating an uncontrolled HTML snippet.
- Decoding entities or percent-encoding out of contract.
- Moving content to a different context.
- Letting another library rewrite attributes or markup.
- Parsing and re-serializing in a way producing different structure.

Requirements must define the path from sanitizer to sink and permitted transformations. Do not treat sanitizer output as "safe everywhere" data.

Rich HTML stored in a database also needs versioning and update policies. A "sanitized" tag from the past does not prove it meets current policy.

## 6. How frameworks help and where limits lie

Many frameworks provide text bindings that auto-escape per template context. This reduces risk when developers use default APIs properly.

Yet those guarantees can be bypassed by:

- Raw HTML render APIs.
- Functions bypassing or marking data as trusted.
- Components using refs to manipulate DOM directly.
- Third-party libraries accepting HTML strings.
- Templates generated dynamically from data.
- Event handlers or URLs built via strings without policy.
- Hydration logic or server/client integration holding differing assumptions about data.

Do not write a requirement:

> The application uses a framework with auto-escape, so DOM-based XSS controls are unnecessary.

Write instead:

> All text fields must use default bindings or text APIs. Raw HTML render points must be inventoried and restricted to approved, owned rich HTML wrappers with sanitization policies and acceptance criteria.

When integrating external libraries, determine whether APIs accept text or HTML. Parameter names like `label`, `title`, or `content` are not enough to know how the library renders.

A component using `textContent` on input yet passing the same string to a tooltip library that builds via `innerHTML` still has a data flow requiring control at the final sink.

## 7. postMessage and storage data

### 7.1. postMessage has two independent boundaries

Messages from another window must have both sender origin and data structure checked before use.

Example for a widget with known window and origin:

```javascript
const trustedWidgetOrigin = "https://widget.example";
const widgetFrame = document.querySelector("#widget-frame");
const statusElement = document.querySelector("#widget-status");

if (!widgetFrame || !statusElement) {
    throw new Error("Missing widget elements");
}

window.addEventListener("message", (event) => {
    if (event.origin !== trustedWidgetOrigin) {
        return;
    }

    if (event.source !== widgetFrame.contentWindow) {
        return;
    }

    const message = event.data;

    if (
        message === null ||
        typeof message !== "object" ||
        message.type !== "status" ||
        typeof message.text !== "string" ||
        message.text.length > 500
    ) {
        return;
    }

    statusElement.textContent = message.text;
});
```

Checking origin does not mean every message field is allowed to become HTML. Schema validation also does not make text content suitable for `innerHTML`.

Conversely, using `textContent` does not replace origin checking if a message can steer business behavior. Two boundaries answer two distinct questions: who is permitted to send data, and how data is interpreted.

On the sending side, pick a concrete `targetOrigin` per contract instead of using wildcards for sensitive messages.

### 7.2. Storage is not the end of validation

Data may be written into storage from older UI versions, browser extensions, user actions, or another data flow. Upon reading back, the application must interpret it per current schema and usage context.

Example:

```javascript
const savedLabel = localStorage.getItem("saved-label") ?? "";
labelElement.textContent = savedLabel;
```

There is no reason to switch to `innerHTML` just because the string "already lives in localStorage."

For JSON state in storage, parsing structure and checking schema remain necessary, yet the final sink must also be appropriate. Data validation and rendering safety are complementary requirements.

## 8. CSP and Trusted Types in defense design

### 8.1. CSP is an impact-mitigation layer

Content Security Policy can restrict script origins and certain execution forms. A design restricting arbitrary scripts and properly managing nonces or hashes can make many attack chains harder to run.

However:

- CSP does not fix a data flow using the wrong sink.
- Non-script-executing DOM injection can still alter content, UI, or links.
- Already-permitted scripts may contain dangerous gadgets if fed uncontrolled data.
- Overly broad policies or uncontrolled exceptions reduce effectiveness.

CSP requirements must be designed for the actual resource-loading architecture, with rollout and violation monitoring. Never copy a sample policy and treat it as proof all sinks are safe.

Report-only mode helps observe impact before enforcing, yet reporting mode does not block behavior. Reports may contain sensitive data and must be collected under an appropriate policy.

### 8.2. Trusted Types manages sink entry privileges

Trusted Types helps restrict passing raw strings into certain risky DOM sinks when supported by browser and deployment configuration.

The idea is creating an explicit boundary: only values produced through controlled policies may pass to protected sinks.

Trusted Types does not determine whether an HTML string is safe. If a policy returns raw input without checking, the policy merely re-labels the data.

Requirements should describe:

- Which places may create policies and permitted policy names.
- How policies construct trusted values from data.
- Which sanitizer or validation runs inside policies per content type.
- How policies are prevented from arbitrarily returning raw strings.
- Behavior in environments that do not enforce the mechanism.
- Violation handling, monitoring, and triage.

A design must still use appropriate text APIs and sanitizers when Trusted Types is inactive. Compatibility of supplementary mechanisms must never excuse allowing raw HTML in main flows.

### 8.3. Defense in depth must not obscure root requirements

We can visualize:

```mermaid
flowchart TD
    A["Data from URL / API / storage / message"] --> B["Parse and validate schema"]
    B --> C{"Display need"}
    C -->|Text| D["Text binding / textContent"]
    C -->|Permitted rich HTML| E["Policy-based sanitizer"]
    E --> F["Controlled HTML wrapper"]
    D --> G["DOM"]
    F --> G
    H["CSP and Trusted Types per design"] -. "Supplementary defense layer" .-> F
    H -. "Reduces unintended execution" .-> G
```

Each layer has its own responsibility and limits. Never use the presence of CSP, validation, or sanitizers to excuse skipping remaining layers in other contexts.

## 9. Translating threat models into security requirements

### 9.1. Identify assets and abuse scenarios

Example of a dashboard showing notifications fetched from an API:

```text
Assets:
- Displayed account data.
- User's privilege to perform actions.
- Integrity of dashboard content.

Controllable data:
- Notification titles and bodies created by other users.

Flow:
- JSON API → UI state → notification component.

Scenario to prevent:
- Notification content gets interpreted as markup with out-of-contract behavior.
```

From there, if notifications need only text, requirements are far simpler than attempting to sanitize arbitrary HTML.

### 9.2. Sample requirement for text

> The `NotificationTitle` component must render the API `title` field as text, even when the value has HTML-like syntax. Data flowing from `title` must not pass through `innerHTML`, `insertAdjacentHTML`, event-handling attributes, or JavaScript evaluation mechanisms. When updating state or reopening stored notifications, this constraint remains in force.

Verifiable elements:

- Component name and data field.
- Update paths that must be covered.
- Expected presentation.
- Inappropriate sinks to avoid.

### 9.3. Sample requirement for rich HTML

> The formatting-enabled `description` field must pass through the `RichDescription` wrapper before DOM insertion. The wrapper enforces published element, attribute, and URL policies. All results from API, storage, or drafts use the same control boundary. No unchecked HTML concatenation occurs after sanitization.

For the requirement to be complete, the policy specification must list permitted structures and behavior for disallowed parts, rather than leaving the word "sanitize" undefined.

### 9.4. Sample requirement for dynamic URLs

> The support-link builder component must parse values with a URL parser, validate scheme and destination against the support-link policy, and then assign the accepted URL to the element property. Link labels render as text. Invalid data must never be temporarily assigned to the DOM prior to checking.

This requirement separates text labels from URL targets. The two fields must not be processed with a single generic "escape" function.

### 9.5. Sample requirement for exception management

> Every usage of an HTML-parsing sink must have a business purpose, owner, input data flow, handling policy, and acceptance criteria. Exceptions are permitted only inside controlled wrappers; other components must not call the corresponding sink directly.

Banning every `innerHTML` across an entire codebase is not strictly required, as fixed application-owned content may exist. However, trusted constants must be separated from dynamic data, preventing exceptions from expanding into arbitrary string insertion rights.

## 10. Requirement and evidence traceability matrix

| Risk | Design decision | Acceptance evidence |
|---|---|---|
| Query turns into HTML | Use text APIs | Markup-like strings display literally, create no new elements |
| JSON API contains another user's content | Preserve trust level through state | All render paths apply the field's policy |
| Double decoding alters data before sink | Decode only per layer contract | No extra decoding steps outside design |
| Rich HTML has out-of-policy attributes | Sanitize via wrapper | Only permitted structures appear in final DOM |
| Dynamic URL has disallowed scheme | Parse and validate URL | URL rejected before assignment to navigation target |
| Forged or malformed `postMessage` | Check origin, source, and schema | Non-conforming messages do not alter protected state |
| Storage data returns to dangerous sink | Render per current schema | Data restoration does not bypass control boundaries |
| Framework escape hatch used arbitrarily | Restrict raw HTML render APIs | Every exception has owner and controlled flow |
| Unchecking Trusted Types policy | Narrow policy with real processing | No policy returns untrusted input verbatim |
| Relying solely on CSP | Fix source–sink flows | Data still does not become out-of-contract HTML or code |

This table links each control to a specific problem. "CSP enabled" or "used a framework" does not substitute for data flow evidence.

## 11. Acceptance criteria and observation methods

The scenarios below describe how to verify during system implementation; they are not claims of executed tests for a concrete application.

### 11.1. Testing a text field

For text-only fields, use data with HTML-like structure that is safely observable:

```text
<b data-marker="dom-text-check">Test content</b>
```

Expected outcome:

- Content displays as literal characters.
- No `b` element with the matching `data-marker` appears from that data.
- Component updates, filtering, sorting, or reopening preserve the same behavior.
- No unintended attribute or DOM structure changes occur outside the design.

Illustrative assertion example for an isolated region:

```javascript
const container = document.createElement("div");
const rawValue = '<b data-marker="dom-text-check">Test content</b>';

renderSearchTitle(container, rawValue);

if (!container.textContent.endsWith(rawValue)) {
    throw new Error("Text value was not preserved");
}

if (container.querySelector('[data-marker="dom-text-check"]') !== null) {
    throw new Error("Untrusted text was parsed as HTML");
}
```

This non-executing marker checks one fundamental boundary. It does not replace full XSS evaluation, especially when systems feature rich HTML, dynamic URLs, or complex DOM-building libraries.

### 11.2. Test data paths, not just a single screen

One field can flow to multiple locations:

```text
Username from API
    → profile heading
    → tooltip
    → search results list
    → confirmation dialog
    → temporarily stored data then restored
```

One location using a text API does not prove remaining locations are safe. Acceptance criteria should cover consuming components and asynchronous updates.

Consider initial state, post-API updates, client-side navigation, reopening modals, and draft restoration if those paths exist in the feature.

### 11.3. Testing rich HTML against policy

Scenarios to verify include:

| Data group | Expected outcome |
|---|---|
| Permitted elements and attributes | Preserves required formatting |
| Out-of-policy event attributes | Do not exist as executable behavior in final DOM |
| Non-compliant URLs | Stripped or rejected per contract |
| Nested structures or malformed markup | Handled stably, never expanding privileges post-parse |
| Content re-processed by libraries | Remains compliant with policy |
| Legacy content read from storage | Does not bypass wrapper |
| Out-of-bounds data | Controlled error handling |

Inspect DOM outcomes and behavior, not merely searching for banned strings in output. HTML parsers can alter structure relative to original text.

### 11.4. Testing block conditions and allow conditions

A policy must both prevent disallowed behavior and preserve legitimate functionality:

- Vietnamese text, quotes, ampersands, and HTML-like characters display accurately.
- Valid rich HTML retains published formatting.
- Permitted links continue working.
- Policy-violating data is never assigned first and retracted later.
- Parse or sanitizer failures do not fall back to rendering raw strings.
- Empty states and API errors have safe rendering matching normal states.

A common bug is using a wrapper on the success path while calling `innerHTML` with raw data inside `catch` for "temporary display." Requirements must apply to error paths too.

### 11.5. Distinguishing types of evidence

Different evidence types complement one another:

| Evidence type | What it can prove | Limitations |
|---|---|---|
| Source–sink inventory | Identifies points needing control | Does not prove runtime correctness |
| Wrapper and binding review | Shows where design maintains boundaries | Can miss dynamic call paths |
| Browser DOM testing | Observes actual parse/render outcomes | Covers only executed scenarios |
| CSP or Trusted Types policy checks | Verifies supplementary mechanisms are active | Does not replace data safety |
| Post-deployment violation monitoring | Detects unexpected usage paths | Can be noisy and miss bugs |

No single tool proves an entire application is free of DOM-based XSS. Evidence scope must align with requirement scope and assets requiring protection.

## 12. Mistakes in specification and implementation

### 12.1. Banning only the `script` string

Keyword lists or regexes blocking a few tags cannot model HTML parsers and execution contexts. The proper rule keeps data in text sinks or enforces rich HTML policies through dedicated components.

### 12.2. Escaping on input then decoding before rendering

If data is encoded when saved and then decoded before `innerHTML`, the boundary breaks at the final step. Encoding must match usage context; never treat "escaped somewhere" as a global trust property.

Repeated encoding can also corrupt display. Never fix display bugs by adding arbitrary decode steps.

### 12.3. Assuming JSON cannot lead to XSS

JSON is a data exchange format. A string extracted from JSON can still reach an HTML sink. Ensuring JSON responses have proper content type and parse cleanly is necessary, yet does not fix rendering string fields in the wrong context.

### 12.4. Trusting data because it belongs to the current account

Self-entered user data can still be shared, synced, imported from other sources, or shown in admin accounts. Moreover, a flow affecting only the submitter today may be reused as a multi-user flow later.

Rendering constraints should bind to data types and sinks rather than guesses about who entered the content.

### 12.5. Using a sanitizer and ignoring other sinks

An HTML sanitizer does not verify a string is safe JavaScript, safe CSS everywhere, or a permitted URL for all purposes. Every context still needs its own policy.

### 12.6. Creating trusted policies for convenience

A bypass API or Trusted Types policy returning raw strings verbatim defeats the protection mechanism. Exceptions must have purpose, scope, owners, and verification methods.

### 12.7. Inspecting only server HTML responses

DOM-based XSS can arise after JavaScript executes, after SPA navigation, or upon receiving messages. Observe DOM and browser behavior along exact data paths.

## 13. Operations and system changes

DOM-based XSS prevention requirements do not end at the first release. A small component or library change can alter how data is interpreted.

Changes requiring boundary review include:

- Turning a text field into rich HTML.
- Adding tooltips, Markdown renderers, or content display libraries.
- Integrating widgets via `postMessage`.
- Expanding the permitted URL list.
- Changing sanitizers or their configuration.
- Adding framework escaping bypass APIs.
- Feeding legacy data from storage into a new component.
- Changing CSP or Trusted Types policies.

For each change, identify new sources, final sinks, control responsibilities, and affected acceptance criteria.

Events or violation reports should hold enough information to pinpoint components and call paths while avoiding collecting sensitive verbatim content needlessly. Collecting logs for debugging must not create additional places dispersing user data.

## 14. Key takeaways

DOM-based XSS occurs when client-side code passes untrusted data into a mechanism capable of interpreting it as out-of-contract HTML or code.

For text needs, choosing text APIs preserves boundaries most simply. For rich HTML, a concrete sanitization policy and controlled path to sinks are required. URLs, event handlers, and JavaScript code carry dedicated constraints and never share a generic escape function.

Good security requirements specify sources, sinks, contexts, owners, and observable outcomes. Frameworks, CSP, and Trusted Types support this design when properly applied, while acceptance evidence must demonstrate real data stays in the role of data across the entire browser-side flow.
