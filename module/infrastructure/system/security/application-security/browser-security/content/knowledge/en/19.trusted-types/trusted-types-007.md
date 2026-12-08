# Migrating to Trusted Types

> **Chapter:** Trusted Types  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

Trusted Types helps applications control how strings are passed into certain DOM injection sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, or APIs that can interpret data as HTML/scripts. When enforcement is enabled via Content Security Policy (CSP), the browser requires protected sinks to accept an appropriate Trusted Type value rather than arbitrary strings.

In a mature application, turning on enforcement immediately can break UI flows because many components, templates, or third-party libraries still pass strings into DOM sinks. **Migrating to Trusted Types** is the process of inventorying sinks, classifying data, replacing unsafe rendering, building purpose-specific policies, observing violations, and enabling enforcement in stages.

Trusted Types does not sanitize data on its own and does not replace fixing DOM XSS. A policy can turn any string into `TrustedHTML`; if the policy returns input verbatim, the application only changes the data type without increasing security. The goal of migration is to clarify where trusted values are allowed to be created, which data is accepted, and why.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the role of Trusted Types and the CSP directives used to enable enforcement.
2. Inventory sources, transforms, and sinks in an application.
3. Classify sinks by need: plain text, formatted HTML, script URLs, or dynamic code.
4. Design `createHTML`, `createScriptURL` policies and restrict the use of `createScript`.
5. Understand the role and risks of a default policy during the transition phase.
6. Integrate a sanitizer such as DOMPurify properly into policies.
7. Handle legacy code, frameworks, and third-party libraries.
8. Deploy Report-Only, test, enable enforcement, and monitor post-release.
9. Design safe fallbacks for browsers that do not yet support Trusted Types.

## 2. What Problem Does Trusted Types Solve?

DOM XSS commonly happens when untrusted data travels from a source to a sink capable of creating structure or executing code. Example:

```js
const message = new URLSearchParams(location.search).get("message") ?? "";
document.querySelector("#output").innerHTML = message;
```

`innerHTML` parses the string as HTML. If the application does not control the data, the browser can create unintended DOM elements.

Trusted Types adds a boundary at the sink: instead of allowing arbitrary strings, the browser requires a typed value such as `TrustedHTML` when enforcement is active. An application-created policy is responsible for turning input into a trusted value according to defined rules.

```mermaid
flowchart TD
    A["Untrusted data"] --> B["Controlled policy"]
    B --> C["Validate / sanitize by purpose"]
    C --> D["TrustedHTML / TrustedScriptURL"]
    D --> E["Protected DOM sink"]
    A --> F["Arbitrary string"]
    F --> G["Sink blocked by enforcement"]
```

Trusted Types reduces the number of places in code that can pass arbitrary strings into sinks. It does not determine which data is valid for business logic, does not authenticate users, and does not prevent every class of XSS.

## 3. Trusted Type Kinds and Policies

The browser provides the main trusted value types:

| Type | Purpose | Example Sinks/Uses |
| --- | --- | --- |
| `TrustedHTML` | Markup controlled by a policy | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and certain HTML-parsing APIs |
| `TrustedScript` | Script controlled by a policy for certain string-executing sinks | Dynamic code APIs such as `eval` or `Function` in environments supporting enforcement |
| `TrustedScriptURL` | Script URL controlled by a policy | Certain script-loading sinks such as `script.src` or corresponding APIs |

Applications create trusted values via `trustedTypes.createPolicy(name, rules)`. A policy has a name and transformation functions, such as `createHTML`, `createScript`, or `createScriptURL`.

```js
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input);
  },
});

const trustedMarkup = policy.createHTML(untrustedHtml);
target.innerHTML = trustedMarkup;
```

Policy names are part of the security configuration. The CSP `trusted-types` directive can restrict which policy names are permitted to be created. Do not allow every module to arbitrarily create its own policy or create generically named policies without an owner.

## 4. Two CSP Directives to Understand

Trusted Types is enabled using two CSP directives with different purposes:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html app-script-url
```

| Directive | Role |
| --- | --- |
| `require-trusted-types-for 'script'` | Requires DOM sinks in the protected group to accept Trusted Types instead of arbitrary strings |
| `trusted-types app-html app-script-url` | Restricts the policy names the application is allowed to create |

`require-trusted-types-for 'script'` does not mean only JavaScript files are protected. The keyword `'script'` denotes the sink group in CSP/Trusted Types; it covers many HTML/script sinks capable of injection. The exact sink scope depends on the specification and browser support.

`trusted-types` does not by itself enable sink enforcement. Conversely, declaring only `require-trusted-types-for` without controlling policy names can let the application create many unnecessary policies. The two directives complement each other.

Do not confuse Trusted Types CSP with `script-src`: `script-src` controls script sources/execution behavior; Trusted Types controls the data type passed into certain sinks. Applications typically need both.

## 5. Starting Migration with a Source-to-Sink Inventory

Before writing policies, you need to know which sinks the application uses and where data comes from. A string search with `grep` is a starting point, not a complete audit result: sinks may be called indirectly through wrappers, frameworks, helpers, or dependencies.

APIs to inventory include:

| Category | APIs/Locations to Search | Initial Direction |
| --- | --- | --- |
| HTML parser sink | `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write` | Prefer text/DOM APIs; if markup is needed, sanitizer + `TrustedHTML` |
| HTML parsing API | `DOMParser.parseFromString`, `Range.createContextualFragment`, `iframe.srcdoc` | Determine if HTML parsing is needed; restrict input and policy |
| Script URL | `script.src`, certain worker/script loading APIs | URL allowlist; `TrustedScriptURL` if sink is protected |
| Dynamic code | `eval`, `Function`, string-accepting timers | Remove; pass callbacks or parse schema-validated data |
| Framework wrapper | `dangerouslySetInnerHTML`, `v-html`, `{@html}`, `.html()` | Check how the framework/library touches sinks and TT support |
| Dependency | Editors, charts, markdown renderers, widgets, analytics | Identify versions, sinks, settings, and upgrade paths |

For each location, record:

- File/module/component and owner.
- Data source: URL, form, API, storage, `postMessage`, database, or static config.
- Exact sink and required Trusted Type.
- Whether data needs markup or is just plain text.
- Any existing transforms/sanitizers; whether decoding or string concatenation happens afterward.
- Execution path, frequency, and criticality of the feature.
- Which dependency owns the sink if application code does not call it directly.

## 6. Classifying Sinks Before Creating Policies

Not every sink needs a shared policy. Classifying by purpose keeps policies narrow and easy to review:

| Case | Preferred Decision | Trusted Type/Policy |
| --- | --- | --- |
| Displaying names, titles, notifications | Use `textContent` or DOM nodes | No `TrustedHTML` needed |
| Rendering Markdown/rich text | Use renderer and sanitizer with allowlist | Dedicated `TrustedHTML` policy for rich text |
| Loading scripts from internal assets | Use static URLs or build manifest | May need `TrustedScriptURL` at protected sinks |
| Dynamic code execution | Eliminate dynamic execution | Avoid creating `TrustedScript` unless strictly required |
| Static HTML controlled by code | Consider DOM APIs or framework templates | Do not create policies just to legitimize any string |

If a flow only needs text, using `textContent` is simplest. Do not pass text through a sanitizer and into `innerHTML` just to preserve unnecessary formatting.

## 7. Replacing Sinks That Do Not Need HTML First

Effective migration usually begins by removing avoidable sinks. Example:

```js
// Before: API data is parsed as HTML.
target.innerHTML = apiResponse.displayName;

// After: data is displayed as text.
target.textContent = apiResponse.displayName;
```

If fixed structure is needed, create nodes with DOM APIs:

```js
const heading = document.createElement("h2");
heading.textContent = apiResponse.title;

const description = document.createElement("p");
description.textContent = apiResponse.description;

target.replaceChildren(heading, description);
```

For URLs, parse and validate scheme/host before assigning. For dynamic scripts, replace `setTimeout("refresh()", 1000)` with `setTimeout(refresh, 1000)`. These changes eliminate the need for trusted values and reduce the number of policies to maintain.

## 8. Creating an HTML Policy with a Sanitizer

If the product genuinely needs to render HTML supplied by users or external systems, create a dedicated policy and use a maintained sanitizer.

Example with DOMPurify:

```js
const commentHtmlPolicy = trustedTypes.createPolicy("app-comment-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
      ALLOWED_ATTR: ["href", "title"],
      FORBID_ATTR: ["style"],
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

function renderComment(target, untrustedHtml) {
  target.innerHTML = commentHtmlPolicy.createHTML(untrustedHtml);
}
```

In this example, `RETURN_TRUSTED_TYPE: false` makes DOMPurify return a string from the callback. Trusted Types wraps the callback result into `TrustedHTML` when `createHTML` finishes. Exact integration details depend on the DOMPurify version; never copy options without checking documentation for the version in use.

This policy must have a clear scope: it is intended for rich-text comment content. Do not reuse it for application templates, HTML emails, SVG, `srcdoc`, or other contexts without evaluation. Allowlist configurations must control URLs/protocols and namespaces as needed; sanitizers do not replace business validation.

## 9. Creating a Policy for Script URLs

Some applications load modules or scripts dynamically by route. If a protected sink requires `TrustedScriptURL`, the policy must restrict URLs to a manifest or controlled asset paths.

Example allowing only same-origin scripts in the asset directory:

```js
const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(input) {
    const url = new URL(input, location.origin);

    if (url.origin !== location.origin) {
      throw new TypeError("Script URL must be same-origin");
    }

    if (!url.pathname.startsWith("/assets/")) {
      throw new TypeError("Script URL is outside the asset directory");
    }

    return url.href;
  },
});

const script = document.createElement("script");
script.src = scriptUrlPolicy.createScriptURL(assetPath);
document.head.append(script);
```

This is an illustrative example. In a real application, look up assets from a fixed manifest rather than accepting arbitrary URLs; check redirects, path normalization, versioning, and module-loading permissions. `TrustedScriptURL` only satisfies the sink's data-type requirement; `script-src` still decides whether the script origin is permitted by CSP.

## 10. Avoid Creating `TrustedScript` When Possible

`TrustedScript` is for sinks that execute JavaScript from strings. Most web applications should not need to generate code from runtime data. Cases like `eval`, `new Function`, or string-accepting timers should be replaced with:

- Function callbacks already present in source code.
- JSON parsing for configuration data.
- A parser for a small expression language with an explicit grammar and allowlist.
- A mapping from action keys to application-defined functions.

Example:

```js
const actions = {
  refresh: refreshDashboard,
  close: closeDialog,
};

const action = actions[message.action];
if (action) action();
```

If a policy creates `TrustedScript` merely to let `eval(userInput)` keep running, migration has missed the security goal. Never create a `createScript` policy returning input verbatim; eliminate the need for dynamic code or design a constrained data language.

## 11. Default Policy: A Temporary Bridge, Not the Destination

Trusted Types provides a **default policy** mechanism. When a string enters a protected sink and the application has created a policy named `default`, the browser can call the policy's corresponding method to convert the string. This mechanism can keep legacy applications working during migration and log where strings are still passed.

Illustrative example of a default policy that only sanitizes HTML and logs the callsite:

```js
const defaultPolicy = trustedTypes.createPolicy("default", {
  createHTML(input) {
    console.warn("Legacy HTML sink reached", new Error().stack);
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "a"],
      ALLOWED_ATTR: ["href", "title"],
      RETURN_TRUSTED_TYPE: false,
    });
  },
});
```

The sample policy illustrates observing and sanitizing one HTML case; the application may still encounter sinks requiring other types. Do not add `createScript` or `createScriptURL` to the default policy to automatically accept all data.

Risks of a default policy:

- Can hide unfixed callsites because strings continue to be converted automatically.
- A single generic sanitizer may not fit every context or requirement.
- If returning input verbatim, a default policy turns enforcement into a formality.
- Across multiple engineering teams, a default policy can blur ownership over trusted value creation.

Use a default policy only as a time-boxed migration tool: log/count callsites, sanitize under a strict policy, set removal targets, and ultimately delete the policy. When a default policy returns `null` or lacks an appropriate method, the corresponding sink operation fails; handle errors deliberately rather than letting them pass through automatically.

## 12. Restricting Policy Names with CSP

Production policy example:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-comment-html app-script-url; object-src 'none'; base-uri 'self'
```

Where:

- `require-trusted-types-for 'script'` enables the Trusted Type requirement for supported sinks.
- `trusted-types app-comment-html app-script-url` allows creating only the two declared policy names.
- Other policies, including `default`, cannot be created if omitted from the allowlist.

Policy names should be stable, purpose-specific, and centrally managed. Do not use wildcard names or allow every policy without reason. The `'allow-duplicates'` keyword relaxes duplicate policy name rules; avoid enabling it just to dodge duplicate policy creation errors. Create a policy once in its owning module and reuse that instance.

When an application receives multiple CSP headers from the server, reverse proxy, or CDN, the browser enforces all policies simultaneously. Another header may tighten the policy or cause unexpected errors; inspect actual response headers.

## 13. Using Report-Only to Find Unmigrated Code

Before enforcement, deploy CSP Report-Only in a test environment or to an appropriate user cohort:

```http
Reporting-Endpoints: csp-endpoint="https://reports.example.com/csp"
Content-Security-Policy-Report-Only: require-trusted-types-for 'script'; trusted-types app-comment-html app-script-url; report-to csp-endpoint
```

Report-Only helps observe operations that would violate the policy without blocking them. You can add a listener on a lab page to observe events:

```js
document.addEventListener("securitypolicyviolation", (event) => {
  console.log({
    directive: event.effectiveDirective,
    blockedURI: event.blockedURI,
    disposition: event.disposition,
    sourceFile: event.sourceFile,
    lineNumber: event.lineNumber,
  });
});
```

Do not log HTML contents, tokens, or personal data in reports. The reporting endpoint must enforce size limits, anti-spam controls, access control, and retention periods. Reports can contain URLs or user-controlled info and must be treated as untrusted data.

Report-Only is an observation step; it does not replace unit tests and integration tests. Some browsers without Trusted Types support may not emit reports or enforce equivalently. Combine browser telemetry with automated tests on supporting browsers.

## 14. Handling Frameworks and Third-Party Libraries

Applications often do not call every sink directly. Frameworks or dependencies may perform HTML parsing internally.

| Technology/Location | Review Point |
| --- | --- |
| React `dangerouslySetInnerHTML` | Pass only sanitized HTML; check Trusted Types support by version and integration |
| Vue `v-html` | Inspect data entering the directive and sanitizer; never use for plain text |
| Svelte `{@html ...}` | Evaluate data source and sanitizer before rendering raw HTML |
| Angular bypass APIs such as `bypassSecurityTrustHtml` | Marks data trusted rather than sanitizing; use only after special review |
| jQuery `.html()` | Can reach HTML parsing sinks; replace with `.text()` or node APIs when appropriate |
| Markdown/rich-text editor | Inspect renderer, plugins, URL policy, and final sanitizer |
| Analytics/widget/chat SDK | Identify internal sinks, version, DOM access, and upgrade/replacement options |

Do not disable enforcement for the entire application just because one legacy library is incompatible. Upgrade, configure properly, replace the library, wrap integration at a narrow boundary, or isolate untrusted content in an appropriate origin/iframe.

Frameworks may provide their own Trusted Types integration mechanisms; read documentation for the exact version. APIs named `bypassSecurityTrust...` or similar typically mean the application assumes responsibility for the trusted-marked data, not that the framework cleaned it.

## 15. Organizing Policies by Responsibility

Policies should be created in a module with explicit authority, rather than letting every component call `createPolicy`.

Example structure:

```text
security/
  trusted-types.ts       # Creates and exports approved policies
  html-sanitizer.ts      # Configures sanitizers by content type
features/
  comments/
    render-comment.ts    # Uses only the comment HTML policy
  assets/
    load-module.ts       # Uses only the script URL policy
```

Principles:

- Each policy has its own name, purpose, owner, and tests.
- Never export a factory allowing callers to mint trusted values from arbitrary strings.
- Never provide a shared `trustAnything(value)` helper.
- Never share the same policy across HTML, scripts, and script URLs.
- Validate data before converting it into a trusted value; after creating a trusted value, never modify the string by concatenating extra content.
- Keep policy code small and easy to review; update sanitizers as security dependencies.

TypeScript can help distinguish `TrustedHTML` from `string` at compile time when proper type definitions are used, but static types do not replace browser runtime enforcement. Never use type assertions like `as TrustedHTML` to bypass checks.

## 16. Fallbacks for Browsers Without Trusted Types Support

Trusted Types is not uniformly supported across all browsers. When a browser does not support the API or CSP directive, code must still protect sinks using DOM APIs and sanitizers. Do not treat a JavaScript polyfill as a security boundary equivalent to browser enforcement: other scripts in the same origin can bypass a wrapper by accessing sinks directly.

Example wrapper with fallback:

```js
const sanitizeComment = (input) => DOMPurify.sanitize(input, {
  ALLOWED_TAGS: ["p", "strong", "em", "a"],
  ALLOWED_ATTR: ["href", "title"],
  RETURN_TRUSTED_TYPE: false,
});

const commentPolicy = window.trustedTypes
  ? window.trustedTypes.createPolicy("app-comment-html", {
      createHTML: sanitizeComment,
    })
  : null;

function renderComment(target, input) {
  const safeValue = commentPolicy
    ? commentPolicy.createHTML(input)
    : sanitizeComment(input);

  target.innerHTML = safeValue;
}
```

In browsers with Trusted Types, the sink receives `TrustedHTML`; in unsupported browsers, the sanitizer still runs and returns only processed markup. A wrapper keeps logic centralized, yet code reviews and linting must still ensure no other sinks receive raw input.

Do not use a fallback like `trustedTypes ? policy.createHTML(input) : input`; the unsupported branch must continue sanitizing or using text/DOM APIs.

## 17. Phased Migration Roadmap

A practical roadmap can be divided into the following phases:

| Phase | Tasks | Completion Criteria |
| --- | --- | --- |
| 1. Baseline | Identify target browsers, current CSP, frameworks, and dependencies | Environment matrix and compatibility risks documented |
| 2. Inventory | Locate sources/sinks, owners, data, and frequency | Every sink classified with an assigned owner |
| 3. Reduce sinks | Convert text to `textContent`, DOM APIs; remove dynamic code | Unnecessary sinks eliminated |
| 4. Build policies | Create purpose-scoped HTML/ScriptURL policies, integrate sanitizer | Small policies, names allowlisted via CSP, with tests |
| 5. Compatibility | Upgrade frameworks/dependencies, add safe fallbacks | Core flows work on target browsers |
| 6. Report-Only | Collect violations, classify callsites, and handle exceptions | No unexplained violations in critical flows |
| 7. Enforcement | Enable `require-trusted-types-for 'script'` and `trusted-types` | Disallowed string sinks blocked; features still work |
| 8. Hardening | Remove default policy, narrow policy names, add lint/tests | No broad trust shortcuts remain and regression guards exist |
| 9. Monitor | Track errors, browser support, and dependency updates | Post-release violation handling process active |

You do not necessarily have to migrate every route simultaneously. You can start with a sub-application or a group of pages with clear boundaries, while avoiding inconsistent overlapping enforcement policies across responses.

## 18. Testing the Migration

### 18.1 Unit Tests for Policies

Test sanitizers/policies with these input groups:

- Plain text and valid markup within the allowlist.
- Disallowed tags/attributes.
- Unacceptable URL schemes.
- Malformed markup, plus SVG/MathML if supported by the product.
- Empty strings, Unicode, control characters, and very long inputs.

Policy unit tests do not prove browser enforcement works; they only verify transformation logic.

### 18.2 Integration Tests with CSP Enforcement

In a browser supporting Trusted Types, verify:

- Assigning an arbitrary string to a protected sink is rejected.
- Values created by allowed policies can be used.
- Policy names absent from `trusted-types` are rejected on creation.
- A removed default policy no longer silently converts strings.
- Key frameworks and dependencies no longer generate violations.

Example check in a test page:

```js
const target = document.createElement("div");

let blocked = false;
try {
  target.innerHTML = "<b>plain string</b>";
} catch (error) {
  blocked = error instanceof TypeError;
}

console.assert(blocked, "Plain string should be rejected under enforcement");
```

Then verify that `TrustedHTML` created by the policy is assigned successfully. Tests must run in a document receiving the proper CSP header; opening a local file or running code in the Console does not necessarily reproduce production policies.

### 18.3 Regression and Browser Matrix

Run tests across browsers/versions supported by the product. Document which browsers enforce Trusted Types and which rely on fallbacks. Exercise critical flows: login, navigation, rich text, editors, upload previews, modals, widgets, admin pages, and error states.

Add regression tests for every sink that previously caused a violation. When upgrading frameworks or sanitizers, rerun the test suite and review behavioral changes.

## 19. Common Migration Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Creating a default policy returning input verbatim | Enforcement loses meaning | Default policy is temporary only; must sanitize/log and be removed post-migration |
| Using one policy for all sinks | Fails to distinguish HTML, URLs, and scripts | Create policies per purpose and trusted value type |
| Allowing all policy names | Any module can create new policies | Allowlist explicit names in CSP |
| Using `as TrustedHTML` in TypeScript | Compile-time cast only; creates no runtime trusted value | Invoke an approved policy |
| Treating a polyfill as a security boundary | Other scripts can still call sinks directly | Use browser enforcement and keep safe fallbacks |
| Enabling enforcement before inventory | Application may break in lightly tested flows | Report-Only, inventory, and phased rollout |
| Dropping sanitizers because Trusted Types is present | Policy may be trusting every input | Policies must validate/sanitize by purpose |
| Using `bypassSecurityTrust...` to fix errors | Marks data trusted without cleaning | Review data source and sanitizer |
| Ignoring third-party dependencies | Violations or bypass paths remain | Upgrade, configure, replace, or isolate dependencies |
| Running only unit tests | Fails to verify CSP enforcement in browsers | Add integration tests on real browsers |
| Keeping a default policy forever | Legacy sinks remain hidden behind fallback | Set a deadline, measure, and remove |

## 20. Pre-Enforcement Checklist

- [ ] Target browsers/versions and Trusted Types support limits identified.
- [ ] Direct, indirect, framework, and dependency sinks inventoried.
- [ ] Each sink has an explicit source, purpose, and owner.
- [ ] Text-only sinks migrated to `textContent`/DOM APIs where appropriate.
- [ ] Dynamic code (`eval`, `Function`, string timers) eliminated or given an explicit handling plan.
- [ ] Formatted HTML uses a maintained sanitizer and minimal allowlist.
- [ ] Policies have specific names, minimal privileges, and are created in owning modules.
- [ ] `trusted-types` permits only required policy names.
- [ ] `require-trusted-types-for 'script'` tested under Report-Only.
- [ ] Default policy (if present) is strictly a temporary bridge, does not return input verbatim, and has a removal plan.
- [ ] Frameworks and third-party libraries upgraded/configured/controlled.
- [ ] Fallbacks for unsupported browsers still sanitize or use safe DOM APIs.
- [ ] Policy unit tests, enforcement integration tests, and regression tests exist.
- [ ] Report endpoint is protected and does not store credentials/sensitive data.
- [ ] Rollout, monitoring, and rollback plans are ready if functional regressions occur.

## 21. Self-Check Questions

1. Which boundary in the DOM does Trusted Types protect, and which CSP directive enables enforcement?
2. How does `trusted-types` differ from `require-trusted-types-for`?
3. Why should source-to-sink inventory happen before creating policies?
4. When should `textContent` be used instead of a `TrustedHTML` policy?
5. Why do DOMPurify callbacks typically use `RETURN_TRUSTED_TYPE: false` when called inside `createHTML`?
6. Does `TrustedScriptURL` replace `script-src`? Why or why not?
7. How does a default policy aid migration, and why should it not remain as the final solution?
8. Why is `bypassSecurityTrustHtml` not synonymous with sanitization?
9. How must browsers without Trusted Types support handle fallbacks?
10. Which tests prove that runtime enforcement actually works?

## 22. Key Takeaways

Migrating to Trusted Types begins by **finding and classifying every source-to-sink path**, then eliminating unnecessary sinks, using DOM APIs for text, creating narrow policies for genuinely needed HTML/URLs, and integrating a sanitizer. `require-trusted-types-for 'script'` enables enforcement for supported sinks; `trusted-types` restricts policy names permitted to be created.

Use a default policy as a time-boxed transition tool, address frameworks/dependencies, observe with Report-Only, test on target browsers, and only then enable enforcement. Unsupported browsers still require sanitizers and safe DOM APIs; polyfills do not replace runtime enforcement. **Trusted Types creates a boundary where code explicitly declares where data may be turned into sink-compatible values; security quality depends on how thoroughly the policy actually controls that data.**
