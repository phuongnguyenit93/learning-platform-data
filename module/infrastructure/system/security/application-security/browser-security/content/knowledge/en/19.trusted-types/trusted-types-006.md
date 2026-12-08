# DOM Sink Enforcement: Using Trusted Types to Control Where Data Enters the DOM

A web application can receive data from URLs, APIs, storage, user-generated content, or integrated components. When data is inserted into the DOM, how it is assigned determines whether the browser treats it as text or parses it into HTML, a URL, or code. APIs that can cause strings to be interpreted according to active syntax are called **injection sinks**. If untrusted data reaches a sink without proper control, DOM XSS vulnerabilities can arise.

**Trusted Types** is a browser mechanism that enforces a boundary at certain DOM injection sinks. Instead of accepting arbitrary strings at supported APIs, the browser can require values of a trusted type such as `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL`. The application creates these values through controlled policies. Combined with CSP, Trusted Types helps locate and prevent unsafe data paths from reaching protected sinks.

Trusted Types does not clean strings on its own and does not inherently prove content is safe. The quality of protection depends on policies, sanitizers, and how the application uses trusted values.

This lesson belongs to the **Trusted Types** chapter, within the scope of `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`: analyzing security boundaries between the browser, origin, cookies, and web applications; understanding Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning Objectives

After this lesson, learners can:

1. Identify DOM injection sinks and distinguish sinks from APIs that only set text.
2. Explain the three data types `TrustedHTML`, `TrustedScript`, and `TrustedScriptURL`.
3. Distinguish the roles of `require-trusted-types-for` and `trusted-types` in CSP.
4. Create named policies, limit their capabilities, and integrate an appropriate sanitizer.
5. Explain the risks of a default policy and policies that allow all strings.
6. Plan a migration from string-based sinks to safe DOM APIs and Trusted Types.
7. Test enforcement, CSP violations, and behavior across target browsers.
8. Recognize sink types where Trusted Types does not replace URL validation, CSS validation, or authorization.

## 2. What Is an Injection Sink?

An injection sink is an API or property where data can be interpreted in an active context rather than merely stored as text. For instance, `innerHTML` tells the browser to parse a string into markup; `script.src` can cause the browser to load code; `eval()` can interpret a string as JavaScript.

Not every DOM update operation is an injection sink:

| Operation | How the Browser Processes It | Assessment |
| --- | --- | --- |
| `element.textContent = input` | Sets content as text | Preferred for plain text. |
| `input.value = userValue` | Sets the value of a form control | Appropriate for value data. |
| `element.setAttribute('title', input)` | Sets the value of a fixed text attribute | Usually structurally safe; attribute name and semantics must still be controlled. |
| `element.innerHTML = input` | Parses string as HTML | Injection sink; avoid or control via sanitizer/Trusted Types. |
| `element.insertAdjacentHTML('beforeend', input)` | Parses string as HTML and inserts into DOM | Injection sink. |
| `script.src = input` | Loads script from URL | Script URL sink; requires trusted source and URL validation. |
| `eval(input)` | Parses string as JavaScript | Dynamic code execution; should not be used with untrusted data. |

Trusted Types focuses on a browser-supported set of sinks. Do not infer that every API capable of causing XSS is automatically protected.

### Source-to-Sink Flow

```mermaid
flowchart LR
    S["Untrusted source<br/>URL, API, storage, postMessage"] --> T["Data processing<br/>parse, transform, validate"]
    T --> P["Trusted Types policy<br/>sanitizer / checks"]
    P --> V["TrustedHTML / TrustedScriptURL"]
    V --> K["Supported DOM injection sink"]
    K --> D["DOM updated according to policy"]
```

If data does not pass through a valid policy and is assigned directly to a sink, enforcement can reject the operation. If a policy trusts every string, the boundary exists technically but loses security value.

## 3. Trusted Types

Trusted Types provides distinct object types for different contexts:

| Type | Context | Usage Example |
| --- | --- | --- |
| `TrustedHTML` | HTML content permitted to be parsed at certain HTML injection sinks | `container.innerHTML = trustedHtml` |
| `TrustedScript` | Script permitted to enter certain script injection sinks | Script-executing APIs where the browser supports Trusted Types for this type |
| `TrustedScriptURL` | URL permitted to be used at certain script-loading sinks | `script.src = trustedScriptUrl` |

These types are not interchangeable. `TrustedHTML` is not a trusted URL; `TrustedScriptURL` is not sanitized HTML; `TrustedScript` should not be used as a way to legitimize arbitrary code.

### A Trusted Value Is Not a Safety Certificate

A `TrustedHTML` object only proves the value was produced through an accepted policy in the current realm. It does not guarantee that the policy itself is sound. For example, the following policy defeats the protective goal:

```js
const unsafePolicy = trustedTypes.createPolicy('unsafe-html', {
  createHTML(input) {
    return input; // Not sanitized: every string is trusted
  }
});
```

This snippet creates `TrustedHTML` without stripping scripts, event handlers, or dangerous URLs. Never name a policy `safe` or `trusted` and treat the name as proof.

### Trusted Types Does Not Replace All Validation

Trusted Types is not a general filter for all attributes and data. Applications must still:

- Validate `href`, `src`, `action` URLs, and redirects against allowed schemes/hosts/origins.
- Control CSS and values passed to `style`.
- Validate dynamic attribute names.
- Validate schemas and business rules for API data.
- Enforce authentication, authorization, and CSRF checks on the server.

## 4. Enabling DOM Sink Enforcement with CSP

Two CSP directives have distinct roles:

- `require-trusted-types-for 'script'` requires supported sinks to receive Trusted Types instead of arbitrary strings.
- `trusted-types` restricts the policy names the page is allowed to create.

Example response header:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-html
```

In this example:

- `require-trusted-types-for 'script'` enables enforcement for sinks implemented under Trusted Types.
- `trusted-types app-html` only allows creating a policy named `app-html`.
- `default-src`, `object-src`, and `base-uri` are separate CSP directives; they are not substitutes for Trusted Types.

### trusted-types Alone Does Not Enable Enforcement

Example:

```http
Content-Security-Policy: trusted-types app-html
```

This directive restricts which policy names can be created, yet by itself does not require sinks to reject plain strings. To apply DOM sink enforcement, `require-trusted-types-for 'script'` is needed on supporting browsers.

### require-trusted-types-for Alone Does Not Restrict Policy Names

Example:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

Enforcement is enabled for supported sinks, but the application has not restricted created policy names via the `trusted-types` directive. In production deployments, both should generally be combined to limit where trusted values can be minted.

### Not All Browsers Have Identical Support

Trusted Types is implemented in Chromium and Chromium-based browsers; support in other engines may differ or be absent. Check the product's actual browser matrix. When a browser lacks support, the application must still rely on safe DOM APIs, sanitizers, and source-to-sink controls; do not assume a header is enforced simply because the server sends it.

## 5. Creating Controlled Policies

Policies are where input data is converted into Trusted Types values. A policy can define hooks such as `createHTML`, `createScript`, and `createScriptURL`. Define only the hooks genuinely needed.

### Example HTML Policy Combined with a Sanitizer

Suppose a product has a feature displaying user-generated HTML content, such as a formatted description. Use a dedicated, maintained HTML sanitizer configured with an element/attribute allowlist.

Illustrative example with DOMPurify:

```js
const htmlPolicy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: [
        'p', 'br', 'strong', 'em', 'ul', 'ol', 'li', 'a'
      ],
      ALLOWED_ATTR: ['href', 'title', 'rel'],
      RETURN_TRUSTED_TYPE: false
    });
  }
});

function renderUserDescription(container, untrustedHtml) {
  const safeHtml = htmlPolicy.createHTML(untrustedHtml);
  container.innerHTML = safeHtml;
}
```

This is an illustrative example; verify DOMPurify settings against the version in use and product requirements. Depending on the sanitizer's Trusted Types integration, `RETURN_TRUSTED_TYPE: false` ensures the policy receives the sanitized string and the policy then produces `TrustedHTML`. Do not add active tags/attributes without a clear requirement.

If the content is only plain text, neither a sanitizer nor TrustedHTML is needed:

```js
function renderPlainDescription(container, userText) {
  container.textContent = userText;
}
```

This is typically the simpler and safer choice.

### Controlling URLs in Sanitized HTML

The sanitizer must be configured to handle URLs in `href`. If the application allows only HTTPS links, restrict schemes and consider host restrictions. The fact that a string has become `TrustedHTML` does not mean every URL inside it is permitted under product policy.

If requirements are very specific, strip URLs outside the allowlist or normalize links after sanitization. Avoid writing custom URL filters with regex.

## 6. TrustedScriptURL and Loading Scripts

Certain sinks such as script-loading URLs require the `TrustedScriptURL` type when protected by Trusted Types. Do not take script URLs from query strings or arbitrary APIs and assign them directly to `script.src`.

Example mapping approved script URLs:

```js
const approvedScriptUrls = new Map([
  ['charts', new URL('/assets/charts.js', location.origin).href],
  ['reports', new URL('/assets/reports.js', location.origin).href]
]);

const scriptUrlPolicy = trustedTypes.createPolicy('app-script-url', {
  createScriptURL(input) {
    const approved = new Set(approvedScriptUrls.values());
    if (!approved.has(input)) {
      throw new TypeError('Script URL is not allowed');
    }
    return input;
  }
});

function loadApprovedScript(name) {
  const url = approvedScriptUrls.get(name);
  if (!url) throw new Error('Unsupported module');

  const script = document.createElement('script');
  script.src = scriptUrlPolicy.createScriptURL(url);
  document.head.append(script);
}
```

The mapping in the example is defined in application code. Input data only selects a module name from the list. The policy re-verifies the URL before creating `TrustedScriptURL`; never create a policy that simply returns input.

In a real application, consider using static imports or a bundled module loader when possible. CSP `script-src` must still restrict script origins; TrustedScriptURL does not replace CSP source allowlists.

## 7. TrustedScript and Dynamic Code Execution

Certain script-executing APIs can integrate with Trusted Types and require `TrustedScript` when enforcement is enabled. However, using `TrustedScript` is not a recommended way to let users submit arbitrary JavaScript.

If a feature currently needs `eval()` or `Function()`:

1. Identify the real purpose: JSON parsing, action dispatch, expression evaluation, or plugin loading.
2. Replace with a data parser, allowlist mapping, static functions, or an interpreter with a restricted grammar.
3. Remove `'unsafe-eval'` from CSP if no legitimate dependency still needs it.
4. Use TrustedScript only when the application has a genuine use case requiring dynamic scripts and the code source is tightly controlled.

Do not create a `createScript(input) { return input; }` policy just to make enforcement errors go away. That merely converts arbitrary strings into a trusted type, defeating protection.

## 8. Default Policy: A Migration Tool Easily Abused

Trusted Types can have a special policy named `default`. When created, certain sinks can invoke its corresponding hook to convert plain strings into Trusted Types. This can keep legacy applications running during migration while providing an observation point for unmigrated sinks.

Yet a default policy carries significant risk:

- It can hide sink call sites using arbitrary strings.
- An overly broad policy can accidentally trust unsafe data.
- Legacy features may continue running without individual review.
- Teams may forget to remove the transitional policy.

Never create a default policy just to return input intact. If used during migration:

1. Enable it only for a time-boxed period with a clear owner.
2. Log the sink type and call site invoked.
3. Migrate incrementally by feature group.
4. Apply an appropriate sanitizer for HTML and dedicated validation for scripts/URLs.
5. Track invocation counts and drive them down to zero.
6. Remove the default policy once sinks have been converted.

A `default` policy is not a way to automatically sanitize every context with a single function. HTML, scripts, and script URLs have different semantics and must be handled separately.

## 9. Policy Design Mistakes

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Policy returning input verbatim | Any string can become a Trusted Type | Only create policies with genuine validation/sanitization. |
| One policy used for HTML, scripts, and URLs | Mixes semantics and protection rules | Separate policies/hooks by data type and purpose. |
| Allowing arbitrary policy names | Expands the number of places able to mint trusted values | Restrict names with CSP `trusted-types`. |
| Keeping a `default` policy permanently | Unfixed legacy sinks keep running | Use time-boxed migration, telemetry, and remove the policy at the end. |
| Custom regex-based sanitizer | Misses complex HTML syntax and parser edge cases | Use a dedicated, regularly updated HTML sanitizer. |
| Thinking TrustedHTML validates URLs | Unwanted schemes/hosts can slip into links | Validate URLs in the sanitizer or dedicated logic. |
| Thinking Trusted Types replaces CSP | Script origins and dynamic execution may remain uncontrolled | Combine with proper CSP, drop `unsafe-eval`, and control sources. |
| Testing only on Chromium | Other browsers may not enforce equivalently | Test fallbacks and baseline defenses across all target engines. |

## 10. Migration Process Toward DOM Sink Enforcement

Do not enable enforcement in production while the application still has hundreds of uninventoried sinks. Migration can proceed through these steps:

### Step 1: Inventory Sinks

Locate APIs capable of parsing HTML, creating scripts, or loading script URLs. Start with:

```bash
rg -n "innerHTML|outerHTML|insertAdjacentHTML|document\\.write|DOMParser|srcdoc|eval\\s*\\(|new Function|setTimeout\\s*\\(|setInterval\\s*\\(" src
```

This is an initial review query. Inspect call sites, wrappers, aliases, and libraries; results may include tests or code not executed in production. Not every API in this list is protected identically by Trusted Types.

### Step 2: Classify by Purpose

For each sink, determine:

- Does the content need rich HTML, or just text?
- Can it be replaced with `textContent`, `createElement`, `append`, or property assignment?
- If HTML is needed, which sanitizer fits and what is the allowlist?
- If loading a script, can the URL become a static mapping?
- If executing a string, can it be replaced with a parser or function mapping?

### Step 3: Remove Unnecessary Sinks

Prefer replacing:

```js
container.innerHTML = userText;
```

with:

```js
container.textContent = userText;
```

For complex UI, construct nodes explicitly using DOM APIs. Every removed sink reduces the number of policies to maintain.

### Step 4: Create Minimal Policies

Only create policies for necessary use cases, such as an HTML policy calling a verified sanitizer. Restrict policy names in CSP and do not grant policy-creation privileges to untrusted modules/plugins.

### Step 5: Observe Before Enforcing

You can use CSP Report-Only with Trusted Types directives on supporting browsers to observe violations without breaking application flows. Combine Console inspection and CSP reports to locate call sites still passing strings. Report-Only serves observation only; it does not prove sinks are protected in practice.

### Step 6: Enable Enforcement

After addressing critical sinks, deploy:

```http
Content-Security-Policy: default-src 'self'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-html app-script-url
```

The list of policy names must match the policies actually created by the application. If no script URL policy is needed, omit `app-script-url`. Do not add spare policy names without an explicit use case.

### Step 7: Test and Maintain

- Test rich-content rendering flows, previews, editors, and third-party components.
- Check for TypeErrors caused by sinks receiving strings.
- Inspect CSP violation reports after deployment.
- Monitor dependency updates that introduce new sinks.
- Remove migration/default policies when no longer needed.

## 11. Lab: Observing DOM Sink Enforcement

Practice on a local lab page you control. Never test payloads or policies against websites you do not administer.

### 11.1. Create a Test Page

Create a page with elements:

```html
<div id="output"></div>
<p id="status">Not tested yet</p>
```

Run in the Console before enabling enforcement:

```js
const output = document.querySelector('#output');
output.innerHTML = '<strong>Test HTML content</strong>';
```

The browser parses the string into a `strong` element. Then try assigning an untrusted string to the same sink to observe the risk of HTML injection.

### 11.2. Enable Enforcement

Configure the response header on the lab page:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Reload the page. Try again:

```js
document.querySelector('#output').innerHTML =
  '<strong>Plain string</strong>';
```

On a browser supporting enforcement, assigning a string to a protected sink will be rejected and usually throw a TypeError. Inspect the Console to identify the sink and error.

### 11.3. Create a Policy for Sanitized Content

In a lab with a vetted sanitizer installed:

```js
const policy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ['strong', 'em', 'p', 'br'],
      ALLOWED_ATTR: [],
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const candidate = '<p>Hello <strong>browser</strong></p><img src=x onerror=alert(1)>';
const trusted = policy.createHTML(candidate);
document.querySelector('#output').innerHTML = trusted;
```

Inspect the DOM: allowlisted elements should remain; elements/attributes outside the allowlist are stripped according to the sanitizer configuration. Check the actual sanitizer version and settings before applying to production.

### 11.4. Test a Disallowed Policy Name

With CSP allowing only `app-html`, try:

```js
trustedTypes.createPolicy('another-policy', {
  createHTML(input) {
    return input;
  }
});
```

On a browser supporting the `trusted-types` directive, creating a policy with a disallowed name will be blocked. This is the effect of the policy name allowlist; it is not a content sanitization mechanism.

### 11.5. Test a Default Policy Intentionally

On a separate lab page, you can create a `default` policy to observe certain sinks converting strings through the default hook. Use only mock data and a controlled sanitizer policy. After observing, remove the default policy and confirm plain string assignments are rejected again. Never use a policy that returns input intact.

### 11.6. Check Browser Support

In the Console:

```js
const supported = typeof window.trustedTypes !== 'undefined';
console.log({ trustedTypesSupported: supported });
```

This only checks whether the API is present. You must also inspect CSP responses, sink behavior, and results across each browser engine. If a browser lacks support, confirm the application still uses safe DOM APIs and sanitizes properly.

### 11.7. Evidence to Capture

| Evidence | What to Verify |
| --- | --- |
| Response headers | CSP contains `require-trusted-types-for` and the appropriate list of policy names. |
| String assignment | Supported sinks reject plain strings when enforcement is active. |
| Policy output | Policy returns TrustedHTML after the sanitizer processes content. |
| Disallowed policy | Policy names outside the allowlist are blocked on supporting browsers. |
| Post-sanitization DOM | No active elements/attributes outside the allowlist remain. |
| Browser matrix | Application remains safe when Trusted Types is not supported. |

## 12. Production Checklist

| Item | Review Question | Expected Outcome |
| --- | --- | --- |
| Sink inventory | Have DOM/script injection sinks been inventoried? | List of call sites, owners, and usage purposes exists. |
| Safe DOM API | Can the sink be replaced with `textContent` or DOM APIs? | Sinks not requiring dynamic HTML are removed. |
| Policy | Do policies perform real sanitization/validation? | No policies return input verbatim. |
| Policy names | Does CSP restrict policy names? | Only required policies are permitted. |
| Enforcement | Is `require-trusted-types-for 'script'` present? | Enabled after migration and testing on supporting browsers. |
| Default policy | Is there a default policy? | If present, strictly a transitional mechanism with telemetry and a removal deadline. |
| HTML sanitizer | Is there an element/attribute allowlist and URL policy? | Uses a maintained, regularly updated, and tested library. |
| Script URL | Can static module mapping be used? | Arbitrary script URLs are not taken from external data. |
| Dynamic execution | Do eval/Function/string timers remain? | Eliminated; TrustedScript is not used to legitimize arbitrary code. |
| CSP | Are `script-src`, `object-src`, `base-uri` appropriate? | CSP and Trusted Types are reviewed together. |
| Compatibility | Which browsers do not support enforcement? | Safe fallback and cross-engine testing exist. |
| Monitoring | Are violation reports and TypeErrors tracked? | Triage, ownership, and response workflow exist. |
| Regression | Do new dependencies add sinks or policies? | CI/reviews inspect sinks and CSP after upgrades. |

## 13. Self-Check Questions

1. How does an injection sink differ from an API such as `textContent`?
2. Which contexts are `TrustedHTML`, `TrustedScript`, and `TrustedScriptURL` used for?
3. How does `require-trusted-types-for 'script'` differ from `trusted-types app-html`?
4. Why is declaring only `trusted-types` insufficient to enable DOM sink enforcement?
5. Why can a policy returning input verbatim still produce TrustedHTML without protecting against XSS?
6. Why must an HTML sanitizer have an element/attribute allowlist and URL controls?
7. How does a default policy assist migration, and why should it not be kept permanently?
8. Does Trusted Types replace URL validation for `href` or CSS validation for `style`?
9. Why does `TrustedScriptURL` not replace CSP `script-src`?
10. How do you prove that a sink rejects plain strings and accepts only values created by a valid policy?

**Completion Criteria:** learners can identify injection sinks, enable DOM sink enforcement via CSP, design minimal policies with genuine sanitization/validation, restrict policy names, handle default policies safely during migration, and prove with DevTools that protected sinks reject plain strings in supporting browsers.
