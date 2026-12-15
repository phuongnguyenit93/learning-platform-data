# Trusted Types: protecting DOM XSS sinks with typed data boundaries

## Learning Objectives

After this lesson, learners can:

1. Explain what problem **Trusted Types (TT)** solves in preventing **DOM-based XSS** and why enabling Trusted Types does not equate to data being sanitized.
2. Distinguish **untrusted data sources**, **HTML/JavaScript injection sinks**, **TrustedHTML**, **TrustedScript**, **TrustedScriptURL**, and **TrustedTypePolicy**.
3. Choose **safe DOM APIs** like `textContent`, `createTextNode`, `createElement`, and `append` instead of concatenating strings into `innerHTML` when custom HTML is unneeded.
4. Create **narrowly scoped policies**, combine with an appropriate maintained HTML sanitizer (e.g., DOMPurify), and understand when `RETURN_TRUSTED_TYPE` must be enabled or disabled.
5. Configure **CSP** with `require-trusted-types-for 'script'` and `trusted-types`; plan rollouts via observation → sink fixes → enforcement.
6. Understand limitations: browser support, default policies, third-party libraries, uncovered sinks, URLs, JavaScript execution, and post-sanitization DOM edits.
7. Write tests verifying raw string assignment to sinks is blocked under enforcement, only approved policies produce Trusted Types, and output causes no out-of-scope effects.
8. Combine Trusted Types with **output encoding, sanitization, CSP, authorization, and multi-tenant data controls**.

## 1. Problem to solve: data accidentally entering the HTML parser

In web applications, data can come from query strings, fragments, forms, APIs, WebSockets, `localStorage`, or content stored in a database. If the program treats that string as **HTML source** and tells the browser to parse it, untrusted content can become DOM with attributes, URLs, or elements carrying unintended behaviors.

Example:

```javascript
// UNSAFE: content received from API is parsed by browser as HTML.
const notice = responseFromServer.message;
document.querySelector("#notice").innerHTML = notice;
```

If `notice` only needs to display as text, do:

```javascript
const notice = responseFromServer.message;
document.querySelector("#notice").textContent = notice;
```

`textContent` uses the data as a **text node**, creating no HTML markup. It fits when the requirement is displaying text. Meanwhile, `innerHTML` asks the browser to **parse an HTML string** and create nodes. This is an **injection sink**.

**Trusted Types** is a web platform mechanism designed to force certain dangerous APIs to accept **trusted typed objects** instead of arbitrary strings when the corresponding CSP policy is enabled. This mechanism helps developers identify and govern **points converting data strings into HTML/script sources**.

Trusted Types relate especially to **DOM XSS**: injection occurring in client-side JavaScript without necessarily passing through server-rendered HTML templates. However, the same source → sink tracing methodology also helps with stored/reflected XSS and multi-layer data flows.

## 2. Three components: source, sink, and type-conversion policy

A simple data flow:

```mermaid
flowchart TD
    A["URL / API / localStorage / WebSocket / DB"] --> B["Application code"]
    B --> C{"How is data used?"}
    C --> D["textContent / DOM text APIs"]
    D --> E["Text node, no HTML parsing"]
    C --> F["HTML / script / script URL sink"]
    F --> G{"Trusted Types CSP enforcement"}
    G -- "Raw string disallowed" --> H["TypeError / report"]
    G -- "Matching Trusted value" --> I["DOM parser / script-related API"]
    I --> J["Browser behavior"]
    K["TrustedTypePolicy: validation / sanitizer / allowlist"] --> L["TrustedHTML / TrustedScript / TrustedScriptURL"]
    L --> G
```

| Term | Role | Example |
| --- | --- | --- |
| **Source** | Where data originates | `location.search`, JSON API, user text |
| **Sink** | API interpreting strings as HTML, script, or script URL | `innerHTML`, `document.write`, and other protected sinks |
| **Trusted value** | Object created via the Trusted Types mechanism | `TrustedHTML` |
| **Policy** | Rule converting strings into a Trusted Type | `trustedTypes.createPolicy("app-html", {...})` |
| **CSP enforcement** | Requires using the right Trusted Type at applicable sinks | `require-trusted-types-for 'script'` |
| **CSP policy allowlist** | Restricts which policy names may be created | `trusted-types app-html` |

Key takeaway: **attaching a `"TrustedHTML"` label does not prove a string is actually harmless**. If a policy simply returns the string unchanged without inspection, it creates a bypass around enforcement opened by the application itself.

Trusted Types should be designed to **minimize points allowed to convert data into source** and place strict checks at a few intentional locations.

## 3. Types of Trusted Types and their meanings

The Trusted Types platform defines three main value types:

| Type | Meaning | Typical use case |
| --- | --- | --- |
| **TrustedHTML** | Value intended for HTML-parsing sinks | Rendering HTML fragments processed by a sanitizer |
| **TrustedScript** | Value intended for corresponding script-evaluation sinks | Very specialized needs; avoid dynamic script generation |
| **TrustedScriptURL** | Value intended as a script-loading URL at covered sinks | Module/script URLs from an approved list |

These objects are normally created by a **TrustedTypePolicy** with appropriate callbacks:

```javascript
const policy = trustedTypes.createPolicy("app-policy", {
  createHTML: (input) => sanitizeHtml(input),
  createScript: (input) => validateStaticScript(input),
  createScriptURL: (input) => validateScriptUrl(input),
});
```

The snippet above is **API-illustrative pseudocode**: `sanitizeHtml`, `validateStaticScript`, and `validateScriptUrl` must be genuinely implemented; never assume a function named "validate" is safe enough. In most ordinary applications, **there is no need to enable all three capabilities**. If only HTML fragments are needed, the policy should define only `createHTML`. If dynamic scripts are unused, do not grant `createScript`.

**A Trusted type is an enforcement mechanism at the API boundary**, not a user authorization system. A `TrustedHTML` object can still hold tenant B's content that user A is not allowed to see if backend or frontend supplied the wrong data.

## 4. Common DOM XSS sinks

Several APIs can cause the browser to interpret strings as HTML or code and fall under Trusted Types enforcement in supporting/enforcing environments:

| Group | Example sink | Why control is needed |
| --- | --- | --- |
| HTML fragment | `element.innerHTML` | Parses string into DOM subtree |
| HTML replacement | `element.outerHTML` | Replaces element with parsed HTML |
| HTML insertion | `element.insertAdjacentHTML(...)` | Parses and inserts an HTML snippet |
| HTML document writer | `document.write(...)`, `document.writeln(...)` | Creates HTML source in document stream |
| HTML parsing | `DOMParser.parseFromString(html, "text/html")` | Creates document from HTML string |
| HTML iframe source | `iframe.srcdoc` in applicable environments | Creates embedded HTML document |
| Script evaluation | `eval(...)` and corresponding sinks | Interprets string as code |
| Script URL | `script.src` and flagged URL sinks | Determines which script code is loaded |
| Certain script/handler APIs | APIs flagged by the browser engine | Turns data into script or script source |

**Accuracy note:** the exact set of enforced sinks depends on **browser, version, and implementation specs**. Never rely on a memorized list to claim all dangerous APIs are covered by Trusted Types. Every app must run **integration tests on supported browsers** and inventory actual sinks in the codebase.

Example of data entering HTML:

```javascript
const content = apiResponse.htmlFragment;

// Risky if receiving raw string from outside:
target.innerHTML = content;

// Also HTML parsing:
target.insertAdjacentHTML("beforeend", content);
```

Switching from `innerHTML` to `insertAdjacentHTML` **does not solve** the issue if the string is still parsed as HTML.

### Trusted Types do not replace all URL and DOM controls

Example:

```javascript
const link = document.createElement("a");
link.href = untrustedUrl;
link.textContent = "Open document";
```

Even when the application enables Trusted Types for script sinks, **hyperlink URLs still need dedicated URL policies** (scheme, origin, redirects, ownership). Do not infer from `innerHTML` being locked down that `href` or CSS `url()` operations are equivalently protected.

## 5. First measure: avoid HTML parsing if only text is needed

Before designing a policy, check whether **the sink can be eliminated**.

Wrong:

```javascript
function showUsername(username) {
  document.querySelector("#name").innerHTML = username;
}
```

Right:

```javascript
function showUsername(username) {
  document.querySelector("#name").textContent = username;
}
```

For multi-element UI, build the DOM:

```javascript
function renderNotice(target, title, description) {
  const heading = document.createElement("h3");
  heading.textContent = title;

  const body = document.createElement("p");
  body.textContent = description;

  target.replaceChildren(heading, body);
}
```

In this example, `title` and `description` **are never re-parsed as HTML**; the browser builds nodes decided by code. This is stronger than routing every string through a sanitizer.

Useful APIs:

- `textContent`, `createTextNode`: insert text.
- `document.createElement`: create elements with code-decided tag names.
- `append`, `appendChild`, `replaceChildren`: attach nodes without parsing HTML strings.
- `classList.add`: add controlled classes; validate names/styles per contract if client-selectable.
- `dataset` and `setAttribute`: store or set **properly typed** attributes, while still needing separate policies for URLs, event handlers, styles, or attributes with sensitive semantics.
- `element.style.setProperty`: appropriate when property name is app-decided and value is validated for CSS context.

**Do not use `textContent` as a workaround for features genuinely needing rich HTML rendering**. In those cases, use an HTML sanitizer and a protected policy, or design structured content (e.g., editor JSON AST → trusted DOM nodes).

## 6. TrustedHTML policy: centralize sanitization at one point

Suppose the system needs to display an HTML fragment formatted with paragraphs, bold text, and lists. This is a valid use case for an **HTML sanitizer** followed by creating `TrustedHTML`.

A minimal architectural policy:

```javascript
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML: (untrustedHtml) => {
    return sanitizeWithApprovedLibrary(untrustedHtml);
  },
});
```

Here `sanitizeWithApprovedLibrary` is not a built-in function; you must use a trusted, up-to-date HTML sanitizer library configured to requirements. The policy callback **receives a string and must return properly processed HTML**, after which the Trusted Types API wraps it into a `TrustedHTML` object for the caller.

A dangerous **anti-pattern**:

```javascript
// UNSAFE: policy only swaps labels, provides no HTML protection.
const unsafePolicy = trustedTypes.createPolicy("allow-any-html", {
  createHTML: (input) => input,
});

const value = unsafePolicy.createHTML(userHtml);
element.innerHTML = value;
```

When CSP allows this policy name, the browser accepts `TrustedHTML`, yet **the content was never sanitized**. If the application has untrusted data sources, this undermines XSS prevention.

Policies must be defined in reviewed code; restrict who can call them and what data may pass through. A page where untrusted same-origin script runs could try calling an exposed policy; therefore **policies must remain safe even on arbitrary input**, never relying on variable names or assuming every caller is trustworthy.

## 7. Jinja example? No: Trusted Types run in the browser, not server templates

Although Trusted Types are often deployed alongside React, Vue, Angular, or server-side templates, the primary mechanism lives in **browser DOM APIs**.

For example, a server might HTML-escape data properly before sending the page:

```html
<p id="message">Server-encoded content</p>
```

Yet a client-side script later does:

```javascript
const fragment = new URLSearchParams(location.search).get("preview");
document.querySelector("#message").innerHTML = fragment;
```

creating a new injection boundary at the **DOM sink**. Trusted Types help control this evaluation point, yet do not replace server-side output encoding in HTML/attribute/JavaScript/URL contexts.

Conversely, if the server sends unsafe HTML in the initial response, the browser can parse it **before JavaScript establishes any Trusted Types policy**. Trusted Types are not a server-side HTML response filter and **cannot fix** reflected/stored XSS already present in server-returned HTML source.

That is why **context-sensitive output encoding** and safe server templates must be used **together with** client-side DOM sink protection.

## 8. Integrating DOMPurify and Trusted Types: two modes to distinguish

DOMPurify is an HTML sanitizer library commonly used to handle HTML/SVG/MathML depending on configuration. In this lesson, to reduce attack surface, assume the app needs only **HTML fragments** and picks an HTML-only profile.

When writing the `TrustedTypePolicy.createHTML` callback, the callback usually needs to **return a sanitized string**, since the policy mechanism wraps the value into `TrustedHTML`.

Example in a browser environment supporting Trusted Types:

```javascript
// Assume DOMPurify is imported from a pinned/up-to-date dependency.
import DOMPurify from "dompurify";

const htmlPolicy = window.trustedTypes.createPolicy("app-html", {
  createHTML: (input) => {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

function setSanitizedHtml(target, untrustedHtml) {
  const trusted = htmlPolicy.createHTML(untrustedHtml);
  target.innerHTML = trusted;
}
```

Key points:

1. `createHTML` receives untrusted HTML and calls the sanitizer before returning.
2. `USE_PROFILES: { html: true }` illustrates a policy needing HTML only, without arbitrarily enabling SVG/MathML.
3. `RETURN_TRUSTED_TYPE: false` **is intentional** when DOMPurify sits **inside** the `createHTML` callback; the callback returns a string, and the policy creates the trusted object.
4. `target.innerHTML = trusted` uses the `TrustedHTML` object created via the policy.
5. Verify DOMPurify/browser versions, allowed tags/attributes/URL settings, and where data is used.
6. The policy grants only `createHTML` capability, not script code or script URL creation.

### Mode where DOMPurify returns TrustedHTML directly

In supported versions and environments, DOMPurify can be called to **return `TrustedHTML` directly**:

```javascript
const trustedHtml = DOMPurify.sanitize(untrustedHtml, {
  USE_PROFILES: { html: true },
  RETURN_TRUSTED_TYPE: true,
});
target.innerHTML = trustedHtml;
```

In this mode, the application does not necessarily define its own callback policy, yet must check **which policy name the library creates or uses**, support levels, and configured CSP `trusted-types`. Internal policy names, behavior, and integration details depend on the library version; verify in actual builds rather than guessing.

**Never pass `RETURN_TRUSTED_TYPE: true` inside a `createHTML` callback just because it sounds safer**. The two APIs have different responsibilities. If writing a self-managed policy, test that the callback returns the exact type expected by the browser contract.

### A sanitizer without proper configuration is still insufficient

A sanitizer might allow tags/attributes/URLs that business logic does not need. Explicitly determine:

- Is real HTML needed, or only text + lists?
- Are links allowed? Which schemes? Is `rel="noopener noreferrer"` needed for links opening new windows?
- Are images, videos, SVG, iframes, or embedded content allowed? If not, strip them.
- Are `style` attributes, CSS, forms, event handlers, or custom elements allowed? If not, disallow by policy.
- Is re-sanitization needed if HTML from editors/plugins was altered after the first pass?
- Are there limits on HTML size, node count, or DOM depth?

**Trusted Types do not supply a good sanitization policy automatically.** The application is responsible for selecting and verifying the sanitizer, configuration, and downstream sinks.

## 9. CSP require-trusted-types-for: enabling enforcement at supported DOM sinks

A page can declare a CSP policy like:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html; script-src 'self'; object-src 'none'; base-uri 'none'
```

Two directives relate directly to Trusted Types:

1. **`require-trusted-types-for 'script'`**: requires sinks in the specified enforcement group to accept matching trusted values instead of raw strings on supporting browsers.
2. **`trusted-types app-html`**: allows creating Trusted Types policies only with listed names (here `app-html`), subject to spec-configured exceptions/options.

This is a **starting example**, not a complete CSP suitable for every application. Systems still need sources configured for JS/CSS/images/fonts, frames, network, and other directives per need. Allowing only `app-html` must also align with libraries using Trusted Types: a library creating its own differently named policy may be blocked.

### Why is the literal `'script'` even when blocking innerHTML?

The syntax `require-trusted-types-for 'script'` uses the `'script'` keyword to designate the **sink group defined in the Trusted Types specification**, encompassing many HTML-injection sinks, not solely direct JavaScript execution calls. The keyword does not mean only `eval` is blocked.

### Enforcement effect example

In a supporting browser with an enforcing policy:

```javascript
const node = document.createElement("div");

// Typically rejected with a TypeError when sink requires TrustedHTML
// and no default policy converts raw strings.
node.innerHTML = "<strong>Text</strong>";
```

Whereas:

```javascript
node.textContent = "<strong>Text</strong>";
```

remains allowed because it only sets text.

**Two important conditions:** the browser must actually support/enforce Trusted Types CSP; and there must be no **default policy** automatically converting raw strings into `TrustedHTML` at sinks. If a default policy is configured, behavior differs — raw strings pass through that policy instead of being immediately rejected.

Never claim every browser or WebView throws a `TypeError` for the snippet above; unsupported environments may ignore the directive.

## 10. The trusted-types directive: controlling where policies are created

Even when `require-trusted-types-for` mandates typed values, the app still needs to restrict **who can create policies and under which names**.

Example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html app-script-url
```

In fully supporting browsers, this policy restricts created policy names to `app-html` and `app-script-url`; code attempting to create unlisted policies can be blocked by CSP.

Governance rules to apply:

- Create as few policies as possible, matching truly needed capabilities.
- Keep policy creation in **a central reviewed module**, never letting every component create policies "for convenience".
- Every policy has a **name, owner, purpose, sink set, and tests**.
- Configure CSP `trusted-types` based on app policy names **and** verified dependencies.
- Avoid `'allow-duplicates'` unless compatibility clearly demands it and impacts are understood; avoid creating multiple same-named policies haphazardly.
- If no Trusted Types policies are needed at all, consider `trusted-types 'none'` alongside **completely removing sinks requiring trusted values**; test compatibility before applying.
- Never assume `trusted-types *` is production-ready: it widens policy naming scope, weakening control over where typed values are minted.

**A Trusted Types policy name is not authentication.** Malicious script already executing on the same page can try accessing remaining policies or capabilities; this mechanism narrows surface and aids code review rather than "revoking all privileges" of running JavaScript.

## 11. Default policy: helpful during migration, easy to erode boundaries

Trusted Types supports the concept of a **default policy**. When configured, it can be invoked to convert raw strings at enforced sinks.

During migration, a default policy can help log and handle legacy locations not yet fixed. Yet distinguish carefully:

- **Default policy returning raw string verbatim:** severely weakens enforcement, risking turning the protection into a "label swapper".
- **Default policy running a sanitizer:** can reduce risk on some HTML sinks, yet one-size-fits-all conversion across diverse sinks/business semantics can be wrong; insufficient to replace per-site review.
- **No default policy:** passing raw strings to protected sinks **fails closed** on enforcing browsers, exposing violations clearly.

Pattern to avoid:

```javascript
// UNSAFE: turns any string into TrustedHTML without checking.
trustedTypes.createPolicy("default", {
  createHTML: (input) => input,
});
```

An app can temporarily use a default policy for telemetry, yet must maintain a **removal plan** post-migration. For critical production paths, prefer individual scoped policies with explicit callers, letting mistyped strings be rejected.

If CSP specifies `trusted-types`, creating a default policy must also be permitted by the active policy. Check specific browser behavior instead of assuming a default policy can always be created.

## 12. Do not use TrustedScript as a detour to eval user input

Seeing `TrustedScript`, developers may mistakenly think: "just create a policy returning the string and call `eval`". That defeats injection prevention.

Flawed by design:

```javascript
// UNSAFE if untrustedCode is a string from a request.
const scriptPolicy = trustedTypes.createPolicy("run-whatever", {
  createScript: (input) => input,
});
const code = scriptPolicy.createScript(untrustedCode);
eval(code);
```

Trusted Types only place a control layer around script-code creation; **they do not verify code is authorized or harmless** when the callback accepts any input.

For ordinary business functionality:

- Use normal JavaScript functions with typed arguments.
- Use enums/dispatch tables to select code-defined actions.
- Avoid `eval`/`new Function` on inputs.
- If the app genuinely runs user-written code, build a dedicated **untrusted-code execution** architecture with privilege/worker isolation rather than trying to use `TrustedScript` as a sandbox.

**`TrustedScript` is not a JavaScript sandbox** and creates no OS/network/file isolation.

## 13. TrustedScriptURL: controlling script-loading URLs

Some apps must create `<script>` tags and set `src` dynamically, such as loading bundled modules. Script-loading URLs are sensitive capabilities because they determine **code loaded and executed in the origin**.

Do not do:

```javascript
// RISKY: app hands script URL selection directly to the client.
const script = document.createElement("script");
script.src = requestJson.scriptUrl;
document.head.appendChild(script);
```

If dynamic script loading is genuinely needed, select only from a **constant URL map managed by the app**:

```javascript
const APPROVED_SCRIPTS = Object.freeze({
  charts: "/static/js/charts-v4.js",
  export: "/static/js/export-v2.js",
});

const approvedUrls = new Set(Object.values(APPROVED_SCRIPTS));

const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL: (candidate) => {
    if (!approvedUrls.has(candidate)) {
      throw new TypeError("Script URL is not approved");
    }
    return candidate;
  },
});

function loadApprovedScript(kind) {
  if (!Object.hasOwn(APPROVED_SCRIPTS, kind)) {
    throw new TypeError("Invalid module");
  }
  const url = APPROVED_SCRIPTS[kind];
  const script = document.createElement("script");
  script.src = scriptUrlPolicy.createScriptURL(url);
  document.head.appendChild(script);
}
```

This is an example of a **narrow allowlist policy**. The URLs are all static paths built/deployed and write-protected. Real systems also need:

- Proper `script-src` CSP, possibly nonces/hashes or module loading per design.
- Protecting asset/CDN integrity and deployment pipelines; if URLs are fixed yet files can be tampered with, a URL allowlist is insufficient.
- Never letting clients invent arbitrary module types; only choosing `kind` in the allowlist and authorized for that feature.
- Never concatenating dynamic queries/paths from input into new script URLs without policy, URL validation, and authorization.
- Checking `TrustedScriptURL` and sink support in real browsers.
- Preferring **static imports** or build-time module composition whenever possible to avoid dynamic script loading.

**Note:** `Object.hasOwn` is used to avoid matching inherited properties like `constructor` when looking up user-supplied keys on JS objects.

## 14. Modifying DOM after sanitization: risk of breaking guarantees

Suppose an app sanitizes an HTML fragment properly:

```javascript
const trusted = htmlPolicy.createHTML(userHtml);
preview.innerHTML = trusted;
```

If right afterward plugin code runs:

```javascript
// RISKY: concatenating new data directly into HTML source later.
preview.innerHTML = preview.innerHTML + moreUserText;
```

then an **HTML-to-string serialization and re-parse** has occurred. In enforcing environments, raw string assignment may be blocked; in non-enforcing ones, DOM XSS can return.

Similar cases:

- Sanitizer creates safe DOM, yet a plugin later attaches unchecked event handlers or URLs.
- Sanitized HTML is passed into a template engine and re-parsed.
- A library reads a node's `outerHTML` and appends user content before writing it back.
- A DOM mutation uses uncontrolled strings/attributes.
- Initial HTML followed policy A, yet gets moved to another sink with different privileges/semantics.

Defensive principles:

1. Sanitization and `TrustedHTML` creation should happen **near the sink**, under checked contracts.
2. When adding text, use `append(document.createTextNode(...))` or `textContent` on new nodes rather than reading/modifying `innerHTML` via string concatenation.
3. Never label content "safe from an earlier step" and skip checks at a new usage point.
4. Audit plugins, event handlers, custom rendering hooks, and DOM-building utilities.
5. When upgrading sanitizer or browser versions, run regression tests on real DOM and policy behavior.

Trusted Types help prevent one class of raw-string assignments, yet **do not guarantee the DOM remains harmless across all subsequent mutations**.

## 15. Frameworks and third-party libraries: check actual sinks

Many apps never write `innerHTML` directly yet still have data paths to sinks through frameworks or plugins.

### React

React typically renders text as text nodes:

```jsx
function Comment({ body }) {
  return <p>{body}</p>;
}
```

This is the right choice for text-only content. For HTML fragments:

```jsx
function RichComment({ html }) {
  return <div dangerouslySetInnerHTML={{ __html: html }} />;
}
```

`dangerouslySetInnerHTML` explicitly signals content becomes HTML. It **does not sanitize** input automatically. If rich HTML is genuinely required, use a sanitizer with a suitable policy and verify Trusted Types compatibility with your **React version and renderer**. Never assume frameworks handle `TrustedHTML` identically across every version/SSR/hydration path.

### Angular

Angular has built-in sanitization and a `SafeHtml` type in certain bindings. However:

- Framework `SafeHtml` and **browser `TrustedHTML`** are two distinct mechanisms; verify integration.
- Trust-marking/security-bypass APIs must only be used with genuinely controlled sources, never just to "silence warnings" on client data.
- Inspect plugins/DOM APIs called outside template bindings directly.

### Vue

Vue text interpolation is the right choice when only text is needed. `v-html` inserts HTML into the DOM, requiring review of sanitizers, sources, and Trusted Types support for your renderer/version. A library mutating the DOM directly can bypass template protections.

### Editors, charts, markdown renderers, and legacy plugins

WYSIWYG editors, markdown-to-HTML converters, syntax highlighters, analytics, widgets, or legacy libraries can call sinks internally. When enabling CSP enforcement, they can trigger **Trusted Types violations** even when app code contains no obvious `innerHTML` calls.

Do not fix this by disabling enforcement or granting an "allow any HTML" policy app-wide. Inventory dependencies and choose one of these paths:

1. Upgrade to a library version supporting Trusted Types.
2. Use library APIs operating on **DOM nodes** or text instead of HTML strings.
3. Pass the library a named/strictly scoped sanitizer policy.
4. If unfixable immediately, track flows needing migration and monitor via Report-Only; do not call it fully protected.

## 16. CSP Report-Only: observe before blocking

Enabling enforcement immediately on a large SPA can break features using legacy HTML sinks. A controlled rollout:

**Phase 1 — Inventory sinks and data flows.** Find `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, `srcdoc`, script loaders, `eval`, and wrapping libraries. Separate constant strings, data strings, sanitizer outputs, and trusted HTML fragments.

**Phase 2 — Deploy CSP Report-Only.** Example:

```http
Content-Security-Policy-Report-Only: require-trusted-types-for 'script'; trusted-types app-html app-script-url; report-to csp-endpoint
Reporting-Endpoints: csp-endpoint="https://reports.example.test/csp"
```

This example uses an app-operated reporting endpoint requiring proper HTTPS/retention/permissions. Reporting mechanisms and browser support can vary; consider compatible reporting directives for supported browsers. **Report-Only logs violations without blocking like enforcing CSP**, so raw sinks must continue to be remediated.

**Phase 3 — Migrate sinks to safe APIs.** Use `textContent` for text; sanitizers/policies for rich HTML; narrow allowlists or removal of dynamic scripts for script URLs.

**Phase 4 — Integrate and test dependencies.** Test pages, modals, editors, markdown, export/print, locales, and feature flags; watch violation reports and browser console errors.

**Phase 5 — Enable enforcement.** Once legitimate violations are resolved, switch to:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html app-script-url; report-to csp-endpoint
```

**Phase 6 — Maintain controls.** Lint/code review, test on supporting browsers, track policy owners, update libraries/sanitizers, and block regressions.

Rollout notes:

- CSP reports can contain URLs and sensitive metadata snippets; configure collection/storage per security policy.
- Duplicate reports may arise from a single dependency or false positives; group by route/build/version/sink.
- Report-Only is **telemetry**, not proof a page is free of XSS.
- Browsers without Trusted Types support will not emit corresponding reports or enforcement. Never rely solely on the absence of reports to conclude safety.

## 17. Browser support and progressive enhancement

Trusted Types are not uniformly supported across every browser, WebView, and version. Beyond API presence, enforcement of the corresponding CSP directives must also be verified.

In code, you can check:

```javascript
if (typeof window.trustedTypes !== "undefined") {
  // Trusted Types API exists in the current environment.
  // Does not yet prove CSP enforcement or properly configured policies.
}
```

Do not interpret `window.trustedTypes` existing as proof the page has enforcing CSP. Two independent conditions exist:

- **API availability:** browser exposes the mechanism to create Trusted Types.
- **CSP enforcement:** document carries a policy requiring trusted types at corresponding sinks.

A codebase can support older browsers by:

1. **Preferring non-injection sinks** for text content — `textContent` works broadly.
2. For rich HTML, applying **sanitization whether Trusted Types are present or not**.
3. On supporting browsers, using typed values and CSP enforcement.
4. Never falling back to raw, unsanitized HTML just because the Trusted Types API is absent.
5. Testing in both supporting and non-supporting environments with accurate expectations: in unsupported environments, raw string assignment will not be blocked, so safety must come from sanitizers/DOM APIs.

An app can use a small adapter returning `TrustedHTML` when supported and sanitized strings where unsupported. However, the adapter must enforce the **exact same sanitization policy**, have tests, and guard sinks; never use a fallback branch that skips security checks.

## 18. Trusted Types do not replace CSS, URL, authorization, and other XSS defenses

Trusted Types have a specific scope, not acting as a "scanner for all dangerous strings".

| Risk | What do Trusted Types help with? | What else is needed? |
| --- | --- | --- |
| DOM XSS from raw HTML sinks | Requires `TrustedHTML` when enforced | Sanitizers/DOM text APIs, CSP, testing |
| Initial server HTML response | Does not filter HTML responses | Context-appropriate template autoescaping |
| Event handlers/scripts in trusted HTML | Policy produces typed values, does not auto-sanitize | Sanitizer stripping event handlers, `script-src` CSP |
| Dynamic script code | `TrustedScript` at matching sinks | Never `eval` input, fixed code/isolated execution |
| Script URLs | `TrustedScriptURL` at matching sinks | Static asset allowlist, `script-src`, integrity/deploy controls |
| Link `href` | Does not protect all URLs the same way | Validate protocol/origin and permissions |
| CSS `style`/`url()` | Does not replace CSS context encoding/validation | CSSOM, typed values, resource policies |
| Server-side template injection | Not a server-engine defense | Template source/data separation and proper sandboxing |
| SQL/LDAP/XPath/OS injection | Does not cover non-DOM parsers | Parameterization, builders, argv/allowlists |
| Tenant/object IDOR | Does not decide resource permissions | Authentication, authorization, scoped data access |
| DoS from huge HTML | Does not automatically cap volume/depth | Input/output/resource limits |

For instance, user A accesses a rich-text document of tenant B: if the backend returns that HTML and the frontend converts it into `TrustedHTML` via a valid sanitizer policy, the content may be safe from XSS yet still **expose unauthorized data**. Authorization checks must run before returning or rendering data.

## 19. Designing narrow, accountable, version-controlled policies

An organization can house policies in a dedicated module:

```text
security/trusted-html:
  - owner: frontend platform
  - purpose: rich-text preview with allowlisted tags/attributes
  - sanitizer: pinned/updated dependency
  - CSP policy name: app-html
  - allowed callers: components using rich HTML by design
  - tests: sanitizer/DOM/CSP/browser compatibility
```

This is an **architectural documentation sample**, not a file to create in Step 4.

Principles:

- **Policy per capability:** rich HTML differs from script loading; never create one catch-all policy for every source type.
- **Never expose an `unsafeTrustedHTML` factory** codebase-wide or globally just to cast types.
- **Synchronize policy names and CSP allowlists** across build, framework, and dependencies.
- **Avoid exposing methods/host APIs** through unnecessary helper callbacks.
- **Configure sanitizers consistently**, reviewing changes to allowed tags/attrs/protocols.
- **Scope cached outputs properly**, never using tenant B's sanitized `TrustedHTML` as "proof of authorization" for tenant A.
- **`TrustedHTML` does not encode ownership/provenance:** typed values can be reused across components; business permissions and semantics must be checked separately.
- **Never rely on bypass policies as permanent compatibility workarounds.** Every exception needs an issue, owner, and removal plan.

If the codebase uses TypeScript, type definitions on policy wrappers can block passing raw strings at compile time. TypeScript catches coding mistakes, yet **build-time type checking does not replace runtime CSP enforcement** against dynamic data or scripts running in the browser.

## 20. Second-order DOM XSS: safe storage does not mean safe rendering

Suppose a system saves comments via SQL prepared statements:

```text
POST /comments
  -> database INSERT comment_text = ?
  -> data stored as text, no SQL injection.

GET /comments
  -> JSON returns comment_text

Frontend
  -> commentElement.innerHTML = comment_text
  -> browser parses comment_text as HTML.
```

This is **stored/second-order DOM XSS**: input was stored validly, yet later usage places it into an improper HTML sink.

Fix:

```javascript
// If comment is text only:
commentElement.textContent = commentText;

// If genuinely a rich HTML fragment per policy:
commentElement.innerHTML = htmlPolicy.createHTML(commentHtml);
```

Sources requiring audit extend beyond direct APIs:

- `location.search`, `location.hash`, and deep links;
- `postMessage` from iframes/windows, even when source origin is checked;
- `localStorage` and `sessionStorage`;
- WebSocket or SSE payloads;
- Markdown parser/editor/translation system outputs;
- CSV/import data, DB, caches, object storage;
- Search/highlight/autocomplete responses;
- Content generated by automation/AI;
- Third-party plugins or widgets;
- Already-sanitized HTML concatenated with text and re-parsed.

Data **does not become trusted HTML merely because it came from an internal server**, was stored safely in a database, or rendered successfully in another view.

## 21. Testing Trusted Types: right sink, right browser, right policy

Testing should have three layers: **utility/policy unit tests**, **DOM integration tests**, and **end-to-end tests with enforcing CSP in supported browsers**.

| Scenario | Test to run | Expected |
| --- | --- | --- |
| Ordinary text | Use `textContent` with HTML chars | Rendered as text, creates no tags |
| Raw HTML string | Assign string to `innerHTML` on enforcing browser | Rejected if no default policy exists |
| Policy-compliant `TrustedHTML` | Built via sanitizer + `createHTML` | Accepted by sink and renders permitted content |
| HTML event handler | Sanitizer receives markup with test handler | Handler absent in resulting DOM |
| Script-like tag | Sanitizer receives out-of-allowlist markup | Stripped per policy |
| Unusual URL protocol | Rich HTML contains invalid link | Sanitizer/URL policy rejects or handles properly |
| DOM post-mutation | Plugin appends HTML text after sanitization | Test catches broken boundary |
| Dynamic policy name | Code tries creating policy outside CSP allowlist | Rejected on enforcing browsers |
| Default policy | Test confirms default policy opens no bypass | No dangerous implicit passthrough |
| `TrustedScriptURL` | Selecting script outside URL allowlist | Policy rejects |
| Unsupported browser | Same render flow in legacy browser | Still sanitizes, no raw HTML fallback |
| React/Vue/editor | Library render flows | No violating raw-string sinks |
| CSP Report-Only | Render legacy path | Appropriate reports emitted; functionality unblocked |
| CSP Enforce | Switch to production policy | Migrated sinks run, raw sinks blocked |
| Oversized document | Fragment exceeds policy size/depth | Resource-bounded |
| Tenant B | User A opens B's rich text | Backend denies before rendering |
| Cache scope | A/B share same component | No mixed content or artifacts |
| Output to PDF/email | HTML consumed by another renderer | Separate HTML/URL/network policy |
| Logging | Violation reports contain fake sensitive data | Logged/redacted per policy |

### Direct test example on enforcing browser

```javascript
// Run this test in a browser with Trusted Types enforcement
// and WITHOUT creating a default policy converting raw strings.
const el = document.createElement("div");

let wasBlocked = false;
try {
  el.innerHTML = "<em>safe-looking markup</em>";
} catch (error) {
  wasBlocked = error instanceof TypeError;
}

console.assert(wasBlocked, "Raw HTML string must be blocked");
```

This test **must not** be used indiscriminately across all browsers; first verify the test page **received the right CSP header, the browser enforces Trusted Types, and no default policy exists**. Without those conditions, results prove neither correctness nor failure.

### Testing policy and sanitization

```javascript
// Illustrative once valid htmlPolicy is configured.
const container = document.createElement("div");
const untrusted = '<p>Hello</p><img src="x" onerror="exampleHandler()">';

container.innerHTML = htmlPolicy.createHTML(untrusted);

console.assert(container.querySelector("p") !== null);
console.assert(
  container.querySelector("[onerror]") === null,
  "Sanitizer must not keep event handlers"
);
```

Tests should use **isolated fixtures**, avoid unintended resource loads, and inspect attributes, URLs, tags, and policy configs. Asserting `[onerror]` is absent is a start, not proof all XSS payloads are blocked. Build regression fixtures, CSP/DOM tests, and monitor sanitizer upgrades.

## 22. Common misconceptions

| Misconception | Why it is wrong | Right approach |
| --- | --- | --- |
| "`TrustedHTML` means content is clean" | Policy callback could return raw string | Verified sanitizer and narrow policy |
| "Enabling CSP Trusted Types stops all XSS" | Applies only to matching sinks/engines/browsers | Server output encoding, CSP, sanitizers, and testing |
| "Trusted Types auto-sanitize HTML" | They govern value types and sink assignments | Use DOMPurify/sanitizer per context |
| "Having `trustedTypes` API means CSP is enforcing" | API availability differs from enforcement | Check CSP headers and sink behavior |
| "Switching `innerHTML` to `insertAdjacentHTML` is safe" | Both can parse HTML source | Text/DOM APIs or `TrustedHTML` |
| "`RETURN_TRUSTED_TYPE:true` must always be on" | `createHTML` callbacks must return strings; direct mode differs | Distinguish the two DOMPurify integration paths |
| "Passthrough default policy causes no issues" | Allows raw strings to self-elevate to trusted | Avoid fallback/bypasses; schedule removal during migration |
| "`trusted-types *` is standard production" | Widens policy-creation permissions | Allowlist minimal necessary policies |
| "`TrustedScript` makes `eval`ing user source safe" | Type does not sandbox code | Never `eval` input; isolated code runner if needed |
| "`TrustedScriptURL` guarantees clean scripts" | URL can point to tampered assets | URL allowlist + deploy integrity + CSP |
| "Framework autoescapes so no need to test DOM sinks" | Plugins, rich HTML APIs, and legacy code still hit sinks | Check per version and runtime behavior |
| "Data already in DB is trusted" | May be user text saved earlier | Maintain data/code boundary on every use |
| "Safe HTML means authorized to display" | Sanitization does not decide tenant/owner | Authentication and object authorization |
| "Zero violation reports means safe" | Browser coverage, CSP rollout, report sampling | Real testing + static review + telemetry |

## 23. Code review and rollout checklist

Before marking an application as having adopted Trusted Types, answer:

1. Which **untrusted sources** enter the DOM: URLs, APIs, storage, markdown, editors, iframe messages, third-party widgets?
2. How many sites use `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `DOMParser`, `srcdoc`, script evaluation, and script URLs?
3. Can each site be replaced with `textContent` or DOM node APIs?
4. Where is rich HTML genuinely required? Does the HTML sanitizer have an appropriate profile/URL policy and resource limits?
5. Do `createHTML`, `createScript`, `createScriptURL` policies hold **least capability** and undergo review?
6. Are there any policies merely doing `input => input`, or named so client code can invoke them freely?
7. Is any default policy masking detection of raw-string sinks?
8. Does CSP include **both** `require-trusted-types-for 'script'` and appropriate `trusted-types`?
9. Has Report-Only uncovered legacy sinks, and is there a target date/criteria to switch to enforcement?
10. Have dependencies like DOMPurify, editors, markdown parsers, React/Vue/Angular been checked for version/compatibility?
11. Does CSP `trusted-types` list exact policy names created by both app and libraries?
12. How many sinks/URLs/attributes **outside Trusted Types scope** still need separate validators?
13. Does any code sanitize and then concatenate strings, re-parse/re-render, or let plugins mutate the DOM?
14. Are there separate **authorization** rules for documents, rich text, tenants, and output recipients?
15. Are there resource quotas and resource-loading policies for downstream HTML/PDF/email renderers?
16. Are tests run on browsers supporting **and** not supporting Trusted Types?
17. Are real enforcement tests running, rather than checking a single config flag or lint rule?
18. Is there violation report logging/monitoring, redaction, and regression handling?
19. Do all bypasses/exceptions have an owner, reason, scope, and removal plan?
20. Are new routes and feature flags checked for Trusted Types compliance before release?

An effective code review does not just grep for the string `innerHTML`. It also checks utilities named `renderHtml`, editor libraries, plugins, and indirect DOM-building systems. **Function names do not prove sink safety**; trace data flows to the final API.

## 24. Practical scenario: multi-tenant content widget

A SaaS platform lets tenants create formatted announcements. The API looks like:

```json
{
  "tenantId": "tenant-b",
  "documentId": "doc-202",
  "previewHtml": "<p>New <strong>announcement</strong></p>",
  "scriptUrl": "https://external.example.test/widget.js"
}
```

The caller belongs only to tenant A. Legacy frontend:

```javascript
// UNSAFE: lacks authorization and sink boundary.
const payload = await fetchDocumentConfig(requestedDocumentId);
const host = document.querySelector("#preview");

host.innerHTML = payload.previewHtml;

const script = document.createElement("script");
script.src = payload.scriptUrl;
document.head.appendChild(script);
```

The backend checks only that `documentId` exists, without checking whether the principal is authorized for the tenant/document. A developer proposes replacing it with:

```javascript
const policy = trustedTypes.createPolicy("quick-fix", {
  createHTML: (html) => html,
  createScriptURL: (url) => url,
});

host.innerHTML = policy.createHTML(payload.previewHtml);
script.src = policy.createScriptURL(payload.scriptUrl);
```

**Question:** Does this proposal prevent DOM XSS and cross-tenant data leakage? How should the new design look?

### Analysis

1. **No.** `quick-fix` merely relabels strings as `TrustedHTML`/`TrustedScriptURL` **without sanitizing or restricting URLs**; if CSP permits the policy, protective value can be minimal.
2. **Authorization is still missing.** Trusted Types do not verify whether the caller has permission to read `documentId` belonging to tenant B.
3. **Raw rich HTML** needs a sanitizer with tags/attributes/URL policy suited to requirements, or a structured content model instead of arbitrary HTML.
4. **Client-supplied script URLs** grant capability to load and run code inside the origin. Never accept arbitrary external URLs; allow only app-bundled and approved scripts/modules if the feature truly needs them.
5. **CSP** must allowlist narrow policy names and require typed values at supported sinks; enable Report-Only during migration and enforce after remediation.
6. **Output recipients** must be verified; previews and rendered data must not be cached across tenants.
7. **Other sinks** such as link `href`, editor HTML, CSS `url()`, file exports, or PDF renderers still need dedicated policies.
8. **Do not freely grant capabilities to third-party plugins** or let them define bypass policies; inventory and verify compatibility before deploying.

### Redesign on backend and frontend

Backend:

```text
GET /documents/{id}/preview
  -> authenticate principal
  -> authorize documents.read against real owner/tenant
  -> load permitted document version
  -> return structured data or rich HTML per contract
  -> never include tenant-chosen arbitrary scriptUrl in response
  -> cache per document/tenant/version and permissions
```

Frontend:

```text
If only text is needed:
  DOM textContent.

If rich HTML is needed:
  approved HTML sanitizer -> TrustedHTML policy -> sink
  + enforcing Trusted Types CSP on supporting browsers.

If JavaScript functionality is needed:
  feature enum -> approved static module
  + narrow TrustedScriptURL policy (if required by sink/architecture).

In all cases:
  verify CSP/reporting/browser compatibility
  verify output encoding, URLs, owner/tenant, and resource limits.
```

Code like this can be used for the HTML part:

```javascript
// htmlPolicy here is implemented with a strict sanitizer.
const preview = document.querySelector("#preview");
preview.innerHTML = htmlPolicy.createHTML(payload.previewHtml);

// Never load scripts from payload.scriptUrl.
// If interactive modules are needed, pick from app module registry.
```

### Minimum test cases

- User A cannot view real document of B even if knowing the ID.
- Text-only HTML renders via `textContent`; rich HTML goes through sanitizer.
- Raw HTML string is rejected at enforcing sink when no default policy exists.
- Sanitizer strips attributes/event handlers and out-of-policy URLs.
- Policy `quick-fix` does not exist or is not in CSP allowlist.
- Out-of-list script URLs cannot produce `TrustedScriptURL`.
- No raw-string fallback exists on browsers lacking API support.
- Editors/plugins and double-renders do not inject unsanitized HTML.
- Caches/previews/outputs never leak across tenants.
- Browser CSP violation telemetry and integration tests pass properly.

## 25. Remember

**Trusted Types are runtime guardrails at browser-supported DOM injection sinks**, forcing code to explicitly convert strings into `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL` through policies. They **do not sanitize automatically** and **do not decide authorization**.

The priority order is: **eliminate sinks using text/DOM APIs** → if rich HTML is truly required, **sanitizer + narrow policy** → **CSP `require-trusted-types-for 'script'` and `trusted-types`** to enforce on supporting browsers → testing/reporting/maintenance. Never use passthrough policies, "allow everything" default policies, `TrustedScript` to `eval` inputs, or `TrustedScriptURL` from arbitrary URLs. Combine server-side output encoding, URL/CSS validation, object/tenant authorization, and testing across pre-stored data sources to systematically prevent DOM XSS.
