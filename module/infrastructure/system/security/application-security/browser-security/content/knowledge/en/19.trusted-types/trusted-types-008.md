# Testing Trusted Types

> **Chapter:** Trusted Types  
> **Topic:** Testing Trusted Types  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms. Practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning Objectives

After this lesson, you will be able to:

1. Explain how Trusted Types protects DOM injection sinks such as `innerHTML`.
2. Distinguish `TrustedHTML`, `TrustedScript`, and `TrustedScriptURL`.
3. Verify that policies are created, permitted by CSP, and handle untrusted data properly.
4. Roll out in stages: sink inventory, Report-Only, code fixes, and enforcement.
5. Detect overly broad default policies, policy bypasses, duplicate policy names, and incompatible third-party libraries.
6. Verify behavior in the browser and read CSP violation reports to assess deployment outcomes.

## 1. What Problem Does Trusted Types Solve?

Many DOM-based XSS vulnerabilities arise when JavaScript passes an untrusted string into an API that the browser can parse as HTML, JavaScript, or a script URL. Example:

```js
const value = new URLSearchParams(location.search).get('message') || '';
document.querySelector('#result').innerHTML = value;
```

If `value` contains markup or event handlers, `innerHTML` can create unintended DOM nodes. Validating strings with a few regular expressions is insufficient to guarantee safety across all HTML constructs.

**Trusted Types** is a browser mechanism that helps control these sensitive sinks. When an application enables the CSP directive:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

Supported sinks require values of the corresponding Trusted Types type rather than accepting arbitrary strings. The application must produce values through a clearly named `TrustedTypePolicy` and process the data before passing it into the sink.

Trusted Types establishes a control boundary in code: any place creating HTML/scripts/script URLs must pass through a policy permitted by the application. This mechanism helps detect and limit accidental placement of untrusted strings into dangerous sinks.

**Trusted Types does not sanitize data on its own.** Policies written by the application decide which content is accepted. If a policy returns an untrusted string verbatim, the application can still have XSS even though the sink receives a `TrustedHTML` object.

## 2. Three Trusted Types Data Types

| Type | Used For | Typical Sink Examples |
|---|---|---|
| `TrustedHTML` | HTML markup processed by a policy | `innerHTML`, `outerHTML`, `insertAdjacentHTML` |
| `TrustedScript` | Script generated under control | Certain script-accepting sinks such as `eval` or script text |
| `TrustedScriptURL` | URL used to load scripts | `HTMLScriptElement.src` |

These are distinct types and cannot be substituted arbitrarily for one another. A `TrustedHTML` value is not a `TrustedScriptURL`; an HTML policy should not be used to authorize script loading.

### 2.1. TrustedHTML

`TrustedHTML` represents HTML that the application has passed through a policy:

```js
const htmlPolicy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return sanitizeWithApprovedLibrary(input);
  },
});

target.innerHTML = htmlPolicy.createHTML(untrustedMarkup);
```

`sanitizeWithApprovedLibrary` here represents an HTML sanitizer that has been selected, configured with an allowlist, and tested. Trusted Types does not provide a built-in HTML sanitization function and does not automatically strip dangerous tags or attributes.

If the application only needs to display plain text, there is no need to create HTML. Using `textContent` is simpler:

```js
target.textContent = untrustedText;
```

### 2.2. TrustedScriptURL

`TrustedScriptURL` is for URLs used to load scripts. Policies should strictly limit script sources:

```js
const allowedScriptPaths = new Set(['/assets/app.js']);

const scriptUrlPolicy = trustedTypes.createPolicy('app-script-url', {
  createScriptURL(input) {
    const url = new URL(input, location.origin);
    if (url.origin !== location.origin ||
        !allowedScriptPaths.has(url.pathname)) {
      throw new TypeError('Script URL is not allowed');
    }
    return url.href;
  },
});

const script = document.createElement('script');
script.src = scriptUrlPolicy.createScriptURL('/assets/app.js');
document.head.append(script);
```

Do not create a policy that returns arbitrary user-supplied URLs. `TrustedScriptURL` is a trust decision regarding which code source will be loaded; use a narrow allowlist and CSP `script-src` as an additional control layer.

### 2.3. TrustedScript

`TrustedScript` is for certain sinks that accept JavaScript as a string. In typical applications, avoid generating JavaScript code from dynamic data and eliminate APIs such as `eval()` or `Function()` unless there is a very explicit design requirement.

Trusted Types does not turn dynamic code execution into a safe practice. If strictly required, the policy must generate scripts only from fixed logic controlled by the application; never convert user input into trusted scripts.

## 3. Policies Are the Application's Trust Boundary

Policies are created via `trustedTypes.createPolicy(name, rules)`:

```js
const policy = trustedTypes.createPolicy('app-html', {
  createHTML(input) {
    return sanitizeHtml(input);
  },
  createScriptURL(input) {
    return validateScriptUrl(input);
  },
});
```

`createHTML`, `createScript`, and `createScriptURL` are where the application defines how input data is converted into Trusted Types values. Not every policy needs all three functions; define only the types the application actually uses.

A good policy should:

- Have a name describing its purpose, such as `app-html` or `app-script-url`.
- Create only the types it owns; avoid using one generic policy for all sinks.
- Process data using a sanitizer or allowlist appropriate to the data type.
- Reject invalid input rather than guessing intent.
- Have unit tests and browser tests for valid/invalid cases.
- Limit how many places in the codebase are allowed to call `createPolicy`.

By default, browsers disallow creating multiple policies with the same name in the same document. If CSP explicitly permits the `'allow-duplicates'` keyword in the `trusted-types` directive, that restriction can be relaxed; avoid enabling that exception unless there is a specific compatibility need. Testing should verify that policy names are initialized only in the intended module and are not claimed first by another library.

### 3.1. Trusted Types Is Not a Sanitizer

The following remains dangerous:

```js
const unsafePolicy = trustedTypes.createPolicy('unsafe-html', {
  createHTML(input) {
    return input;
  },
});

target.innerHTML = unsafePolicy.createHTML(untrustedInput);
```

The sink no longer receives a raw string, yet the policy granted a trusted label to uncleaned content. This is a policy design flaw. During reviews, read the implementation of every policy rather than merely checking whether the application calls `createPolicy`.

### 3.2. Separating Policies by Purpose

Do not have a `default` or `app` policy that handles everything:

- An HTML policy can sanitize rich text against an element and attribute allowlist.
- A script URL policy accepts only fixed asset paths.
- A script policy, if truly needed, produces only fixed application-owned code.

Separating policies helps reviewers understand why a value is trusted and reduces the risk of a broad utility function over-granting privilege.

## 4. CSP Controls Trusted Types

Two important CSP directives:

```http
Content-Security-Policy:
  require-trusted-types-for 'script';
  trusted-types app-html app-script-url;
```

- `require-trusted-types-for 'script'` enables Trusted Types checks for browser-supported injection sinks.
- `trusted-types app-html app-script-url` restricts which policy names are permitted to be created in the document.

If `trusted-types` is not declared, policy names are not restricted by this directive. In production, list the exact required policy names. `trusted-types 'none'` can be used when forbidding policy creation, though the application then cannot create Trusted Types values via policies.

### 4.1. Enforce and Report-Only

**Enforce** blocks passing non-Trusted-Types strings into protected sinks:

```http
Content-Security-Policy:
  require-trusted-types-for 'script';
  trusted-types app-html app-script-url;
```

**Report-Only** logs violations without blocking operations:

```http
Content-Security-Policy-Report-Only:
  require-trusted-types-for 'script';
  trusted-types app-html app-script-url;
  report-uri /csp-report;
```

Report-Only is suitable for inventorying sinks and finding unmigrated code paths before enabling enforcement. It is not the final protection mode: violating requests and DOM operations can still proceed.

### 4.2. Default Policy

A policy named `default` has special behavior: when code passes a plain string to a protected sink, the browser can invoke the default policy to convert that string into Trusted Types. If this policy is used, the name `default` must also be allowed by CSP in the `trusted-types` directive. This mechanism helps during certain migration stages, yet can also mask unfixed call sites.

Avoid default policies like:

```js
trustedTypes.createPolicy('default', {
  createHTML(input) {
    return input;
  },
});
```

The policy above turns every string into trusted HTML without any processing. It defeats the purpose of Trusted Types. If a temporary default policy is needed, it must apply safe processing, log call sites, and have a post-migration removal plan.

### 4.3. CSP Should Be Sent from the Server

In production, serve CSP as an HTTP response header so it applies consistently to the document. Do not rely on a late-inserted meta tag in HTML to substitute for the full policy header. When multiple CSP policies apply simultaneously, browsers combine them in the more restrictive direction; adding a policy does not loosen an existing one.

## 5. Trusted Types Testing Workflow

Testing should proceed in stages. The goal is to find all sinks and unsuitable policies before enabling broad enforcement.

### Step 1 — Inventory Injection Sinks

Search source code and dependencies for APIs that can feed data into parsers or scripts:

- HTML: `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`.
- Fragment/parser: `Range.createContextualFragment`, `DOMParser.parseFromString` with an HTML MIME type in supporting browsers.
- Script: `eval`, `Function`, and sinks accepting script strings.
- Script URL: `HTMLScriptElement.src` and dynamic script-loading APIs.
- Framework wrappers or helpers that may call those APIs internally.

The list of protected sinks depends on browser and version. Consult compatibility documentation for target browsers and observe actual violations; do not treat the list above as exhaustive of every relevant API.

### Step 2 — Document Data Flows

For each sink, note:

1. Does the data come from URLs, forms, APIs, databases, or third-party libraries?
2. Which call sites create or transform the data?
3. Can `textContent` or safer DOM APIs be used instead?
4. If HTML is needed, which sanitizer processes it and what is in the allowlist?
5. Which policy is permitted to create Trusted Types, and is that policy tested?

Prioritize deleting unnecessary sinks before writing policies. For instance, if content only needs plain-text display, replace `innerHTML` with `textContent` without creating `TrustedHTML`.

### Step 3 — Run Report-Only

Deploy the Report-Only header in a test environment or to a controlled slice of traffic. Use DevTools Console and CSP reports to locate:

- Sinks receiving raw strings.
- Routes or UI actions triggering sinks.
- Third-party libraries dynamically generating HTML.
- Policy names absent from the allowlist.
- Rare code paths that run only in admin pages, editors, or login flows.

Record the route, sink type, call stack if provided by the browser, and application version. Do not include raw sensitive content or user data in report logs.

### Step 4 — Fix Code and Create Minimal Policies

For each violation:

- Use `textContent` if the goal is displaying text.
- For rich text, use a maintained sanitizer configured with a minimal allowlist.
- Create purpose-specific policies; never use policies that return input verbatim.
- For script URLs, allowlist specific origins/paths; never accept arbitrary URLs.
- Update or replace dependencies calling unsafe sinks.
- Add tests for valid inputs, malicious inputs, malformed inputs, and empty cases.

### Step 5 — Enforce in Staging

Enable `require-trusted-types-for 'script'` alongside the exact policy name list. Run regression across all routes and workflows. Assigning a raw string to a sink must be blocked and produce an error/report; assigning Trusted Types objects created by a valid policy must succeed.

Promote to production only after critical flows have been tested and remaining violations have been resolved or explicitly dispositioned.

## 6. Required Tests

| Test Case | Expected Result Under Enforcement |
|---|---|
| Assigning a plain string to `innerHTML` | Browser rejects, typically throwing a TypeError and CSP violation |
| Assigning `TrustedHTML` from an allowed policy | Sink accepts the value |
| Creating a policy name not in CSP `trusted-types` | Browser rejects policy creation |
| Creating a duplicate policy name a second time | Browser rejects by default; allowed only if CSP explicitly enables `'allow-duplicates'` |
| Policy sanitizing input containing disallowed markup | Output contains only allowlisted content |
| Policy returning untrusted input verbatim | Security test must fail because the policy is unsafe, even if the sink accepts it |
| Assigning `TrustedHTML` to a sink requiring `TrustedScriptURL` | Not accepted as the corresponding type |
| Using a script URL outside the allowlist | Policy rejects before assignment to `script.src` |
| Third-party library assigning raw strings to a sink | Violation detected; library must be fixed, configured, or replaced |
| Browser without Trusted Types support | Feature detection recognizes it; CSP directive may not be enforced by that browser |

Do not test only rejection cases. Also verify that legitimate content still works, rich text matching the allowlist still renders, and workflows do not break under enforcement.

## 7. Reading CSP Violations and Diagnosing

When a sink is blocked, the Console typically reports a Trusted Types requirement or policy violation. CSP reports can provide the directive type, document URI, blocked URI, and violation location depending on the browser.

When diagnosing:

1. Identify the document and route generating the violation.
2. Locate the call stack or source location in DevTools.
3. Identify the actual sink; do not just patch the last line if data was malformed upstream.
4. Check whether the policy name is allowed by CSP.
5. Read the policy implementation: does it have a sanitizer/allowlist, or does it merely return input?
6. Check whether dependencies or framework wrappers call the sink indirectly.
7. Confirm whether the violation came from production code, an extension, or browser tooling in the test environment.

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| innerHTML throws TypeError | Assigning a plain string while enforcement is on | Find call site; switch to textContent or an appropriate HTML policy |
| createPolicy rejected | Policy name not allowlisted by CSP or policy with same name already exists | Check trusted-types directive and policy initialization sites |
| Report-Only logs violations but UI works | Report-Only logs without blocking | Fix sinks, then enable enforcement in staging |
| Enforcement breaks editor/rich text | Dependency builds HTML via raw strings | Upgrade/configure dependency and integrate sanitizer/policy |
| No violations despite dangerous sinks in code | Directive not enabled, browser lacks support, or code path never executed | Verify response headers, browser support, and test workflows |
| TrustedHTML still contains dangerous payload | Policy grants label without sanitizing | Fix policy; Trusted Types does not clean HTML automatically |
| Default policy lets app keep accepting strings | Default policy converts strings implicitly at sinks | Remove broad policy, log call sites, and migrate explicitly |

## 8. Practice: Trusted Types Lab with Node.js

This lab creates a local page with two modes:

- `mode=report`: CSP Report-Only records assigning raw strings to `innerHTML` while still allowing the operation.
- `mode=enforce`: CSP enforces Trusted Types and blocks assigning raw strings.

The page includes an `app-text` policy that simply converts input into HTML-escaped text. Because this policy is only for displaying text, it does not attempt to preserve rich-text markup.

### Step 1 — Create `trusted-types-lab.cjs`

```js
const http = require('node:http');
const crypto = require('node:crypto');

function page(mode, nonce) {
  const script = [
    "const mode = " + JSON.stringify(mode) + ";",
    "const input = document.querySelector('#input');",
    "const output = document.querySelector('#output');",
    "const status = document.querySelector('#status');",
    "function escapeHtml(value) {",
    "  const map = { '&': '&amp;', '<': '&lt;', '>': '&gt;',",
    "    '\"': '&quot;', \"'\": '&#39;' };",
    "  return String(value).replace(/[&<>\"']/g, (ch) => map[ch]);",
    "}",
    "let textPolicy = null;",
    "if (window.trustedTypes) {",
    "  textPolicy = trustedTypes.createPolicy('app-text', {",
    "    createHTML(value) { return escapeHtml(value); }",
    "  });",
    "}",
    "document.querySelector('#safe').addEventListener('click', () => {",
    "  const safeValue = textPolicy ? textPolicy.createHTML(input.value)",
    "    : escapeHtml(input.value);",
    "  output.innerHTML = safeValue;",
    "  status.textContent = 'Rendered via app-text policy';",
    "});",
    "document.querySelector('#raw').addEventListener('click', () => {",
    "  try {",
    "    output.innerHTML = input.value;",
    "    status.textContent = 'Raw assignment executed; check Console/Report';",
    "  } catch (error) {",
    "    status.textContent = error.name + ': ' + error.message;",
    "  }",
    "});",
    "document.querySelector('#mode').textContent = 'CSP mode: ' + mode;",
    "document.querySelector('#support').textContent =",
    "  window.trustedTypes ? 'Trusted Types API: supported' : 'Trusted Types API: unavailable';"
  ].join('\n');

  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<meta name="viewport" content="width=device-width, initial-scale=1">',
    '<title>Trusted Types lab</title></head><body>',
    '<h1>Testing Trusted Types</h1>',
    '<p id="mode"></p><p id="support"></p>',
    '<label>Input <textarea id="input"><b>canary</b></textarea></label>',
    '<p><button id="safe" type="button">Render via safe policy</button>',
    '<button id="raw" type="button">Try raw innerHTML</button></p>',
    '<p id="status"></p><div id="output"></div>',
    '<script nonce="' + nonce + '">' + script + '</script>',
    '</body></html>'
  ].join('\n');
}

http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');

  if (req.method === 'POST' && url.pathname === '/csp-report') {
    let size = 0;
    req.on('data', (chunk) => { size += chunk.length; });
    req.on('end', () => {
      console.log('CSP report received; bytes=' + size);
      res.writeHead(204);
      res.end();
    });
    return;
  }

  if (url.pathname !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  const mode = url.searchParams.get('mode') === 'enforce'
    ? 'enforce' : 'report';
  const nonce = crypto.randomBytes(18).toString('base64');
  const basePolicy =
    "default-src 'none'; script-src 'nonce-" + nonce +
    "'; style-src 'self'; object-src 'none'; base-uri 'none'; form-action 'none'";
  const trustedPolicy =
    "require-trusted-types-for 'script'; trusted-types app-text; report-uri /csp-report";

  res.setHeader('Content-Type', 'text/html; charset=utf-8');
  res.setHeader('Cache-Control', 'no-store');
  res.setHeader('X-Content-Type-Options', 'nosniff');

  if (mode === 'enforce') {
    res.setHeader('Content-Security-Policy', basePolicy + '; ' + trustedPolicy);
  } else {
    res.setHeader('Content-Security-Policy', basePolicy);
    res.setHeader('Content-Security-Policy-Report-Only', trustedPolicy);
  }

  res.end(page(mode, nonce));
}).listen(3000, () => {
  console.log('Report-Only: http://localhost:3000/?mode=report');
  console.log('Enforce:     http://localhost:3000/?mode=enforce');
});
```

Run:

```sh
node trusted-types-lab.cjs
```

Open the page in a browser that supports Trusted Types, and open DevTools → Console and Network. The lab uses a fresh nonce on each response and loads no scripts from external origins.

### Step 2 — Check Report-Only

Open `http://localhost:3000/?mode=report`.

1. Enter `Hello <b>Trusted Types</b>` into the textarea.
2. Click **Render via safe policy**. The content must display as text; the `b` tag must not become an element.
3. Click **Try raw innerHTML**. In Report-Only mode, the operation can still execute, but the browser logs a violation in the Console and sends a report to `/csp-report`.
4. Observe the terminal logging the received report. Report-Only does not block sinks, so do not treat the UI continuing to work as a passing enforcement test.

### Step 3 — Check Enforce

Open `http://localhost:3000/?mode=enforce`.

1. Click **Render via safe policy**. The `app-text` policy returns HTML-escaped content as `TrustedHTML`; the sink accepts it.
2. Click **Try raw innerHTML**. A browser supporting Trusted Types must reject plain strings at the sink; the status displays a TypeError or corresponding error.
3. Open Console and verify the Trusted Types/CSP message.
4. Try entering a string containing `<img src=x onerror=...>`; the text policy must display it literally and not create an image element.

The expected outcome is that the CSP-permitted policy works while raw string assignment is blocked. If the browser does not support Trusted Types, the page reports API unavailable; do not use that browser to conclude enforcement is working.

### Step 4 — Try a Disallowed Policy Name

In DevTools Console on the enforce page, try creating another policy:

```js
trustedTypes.createPolicy('unlisted-policy', {
  createHTML(value) { return value; }
});
```

CSP `trusted-types app-text` disallows creating the `unlisted-policy` policy; the browser must reject it. This test verifies the policy name allowlist is in effect.

Do not add unsafe policies to production pages just to "make things run." Perform this only in a local lab.

### Step 5 — Evaluate the Policy and Sink

Open the lab source and answer:

- Why does `app-text` escape input before returning `TrustedHTML`?
- Why is this policy suitable only for text content and not a sanitizer for rich text?
- If certain formatting tags needed to be allowed, what allowlist sanitizer step would need to be added?
- Why can raw assignment run in Report-Only yet get blocked in Enforce?
- If the `trusted-types app-text` directive were omitted, which policy names could be created?

## 9. Testing Policies for Rich Text and Script URLs

The lab above only renders text. For rich-text applications, use a maintained sanitizer with an explicit configuration of permitted tags/attributes. Architectural example:

```js
const richTextPolicy = trustedTypes.createPolicy('app-rich-text', {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ['p', 'strong', 'em', 'ul', 'ol', 'li', 'a'],
      ALLOWED_ATTR: ['href', 'title'],
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

container.innerHTML = richTextPolicy.createHTML(untrustedRichText);
```

This is an integration example; configure a version of DOMPurify supporting Trusted Types appropriately for how the application uses policies, while also validating URLs in `href` attributes and namespace/parser edge cases. Never write a custom regex-based sanitizer.

For script URLs, test all of the following:

- Allowlisted asset paths.
- Same-host URLs whose paths are outside the allowlist.
- Cross-origin URLs.
- Non-HTTP(S) schemes.
- URLs with userinfo or spoofed hostnames.
- Server-side redirects that could lead to a different script source.

The TrustedScriptURL policy and CSP `script-src` should jointly constrain script-loading sources. Never grant TrustedScriptURL to a URL merely because its hostname contains a trusted domain name.

## 10. Browser Compatibility and Production Rollout

Trusted Types is supported unevenly across browsers and versions. Before deploying:

1. Identify browsers/versions in the product support matrix.
2. Feature-detect `window.trustedTypes` in code needing compatibility.
3. Test CSP enforcement on each target browser.
4. Keep output encoding, sanitizers, and safe DOM APIs as baseline defenses; never rely solely on Trusted Types.
5. Check extensions, embedded webviews, and kiosk environments if supported by the product.

Practical rollout:

- Start with inventory and Report-Only.
- Group violations by route, sink, and library.
- Eliminate unnecessary sinks; replace with textContent/safe DOM APIs.
- Create named, narrow-scoped policies; add unit/browser tests.
- Enable enforce on staging and run critical workflows.
- Monitor reports post-release; never collect sensitive user data in reports.
- When policies change, test both legacy and new flows before rolling out further.

## 11. Trusted Types Testing Checklist

- [ ] Injection sinks and call sites have been inventoried.
- [ ] Supported browsers/versions in the deployment environment have been identified.
- [ ] CSP Report-Only has been run and violations classified.
- [ ] Sinks used only for displaying text have been moved to textContent where appropriate.
- [ ] HTML policies use a tested sanitizer/allowlist.
- [ ] ScriptURL policies permit only specific assets.
- [ ] No policy returns untrusted input verbatim.
- [ ] Policy names are restricted via CSP trusted-types.
- [ ] Broad default policies are not used to mask unmigrated sinks.
- [ ] Enforcement blocks raw string assignment at protected sinks.
- [ ] TrustedHTML/TrustedScriptURL have the right types and purposes.
- [ ] Third-party libraries have been tested under enforcement.
- [ ] CSP reports are ingested without logging sensitive data.
- [ ] Regression tests cover valid inputs, malicious inputs, and rejected policies.

## 12. Self-Check Questions

**1.** Does Trusted Types automatically sanitize HTML?  
**Answer:** No. Trusted Types requires sinks to accept values created via a policy; the policy itself must use a sanitizer or safe allowlist logic.

**2.** What does `require-trusted-types-for 'script'` do?  
**Answer:** Enables Trusted Types checking for browser-supported injection sinks, rejecting plain strings when enforcement is active.

**3.** What does the directive `trusted-types app-html app-script-url` control?  
**Answer:** Restricts the policy names that the document is allowed to create.

**4.** Why can `TrustedHTML` not substitute for `TrustedScriptURL`?  
**Answer:** They are distinct types representing different trust purposes: HTML markup versus script-loading URLs.

**5.** Why is a policy returning input verbatim dangerous?  
**Answer:** It assigns a TrustedHTML label to unprocessed data; the sink accepts it, yet XSS can still occur.

**6.** Does Report-Only block raw string assignments?  
**Answer:** No. It records violations to observe and fix before enforcing.

**7.** Why can a default policy cause difficulties during migration?  
**Answer:** The browser automatically invokes this policy when plain strings enter sinks, allowing unfixed call sites to keep running and remain obscured.

**8.** When should `textContent` be used instead of creating `TrustedHTML`?  
**Answer:** When only plain text needs to be displayed. textContent does not invoke the HTML parser on the string.

**9.** Is CSP `script-src` still necessary when Trusted Types is enabled?  
**Answer:** Yes. Trusted Types controls the creation of values entering sinks; CSP script-src restricts which script sources may be loaded/executed.

**10.** What happens if a browser does not support Trusted Types?  
**Answer:** This mechanism may not be enforced. The application must still use output encoding, appropriate sanitizers, and safe DOM APIs across all supported browsers.

## Summary

Testing Trusted Types requires verifying **sinks, policies, and CSP** together. First inventory sinks, run Report-Only to discover code paths, replace text-only display operations with `textContent`, and then create small policies with an appropriate sanitizer or allowlist. Enforce `require-trusted-types-for 'script'` alongside the exact list of policy names and verify that raw strings are blocked in target browsers. Trusted Types does not clean data on its own; protection quality depends on policies and the output encoding, sanitizer, and CSP layers deployed by the application.
