# Default Policy — Controlling Legacy DOM Sinks When Adopting Trusted Types

> **Chapter:** Trusted Types  
> **Goal:** Understand the Trusted Types default policy, how the browser automatically invokes it when plain strings enter protected injection sinks, its role in migrating legacy applications, how to build safe policies for HTML/Script/ScriptURL, the limitations of a default policy, and the roadmap to transition to explicit per-component policies.

## 1. What Problem Does a Default Policy Solve?

A long-lived application may have hundreds of places assigning data into the DOM:

```js
element.innerHTML = apiResponse.description;
container.insertAdjacentHTML("beforeend", comment);
script.src = pluginUrl;
```

These lines can exist across many modules, libraries, or frameworks. When Trusted Types enforcement is enabled, the browser requires protected injection sinks to accept the right kind of Trusted Type rather than an ordinary JavaScript string. Legacy code passing strings can start throwing `TypeError`.

A **Default policy** is a special policy named precisely `default`. When Trusted Types enforcement is enabled and a plain string is passed to a protected sink, the browser can automatically invoke the corresponding callback of the default policy to convert the data into a Trusted Type.

Conceptual example:

```js
const defaultPolicy = trustedTypes.createPolicy("default", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

// With enforcement enabled, the default policy can be called implicitly
// when a string enters a protected HTML injection sink.
element.innerHTML = untrustedHtml;
```

A default policy can help a legacy application continue functioning while the engineering team inventories and fixes individual sinks. However, it is also an **implicit conversion path with broad scope**. If a callback returns every input without checking, Trusted Types enforcement becomes virtually meaningless at those sinks.

## 2. How Does Trusted Types Work Together with CSP?

Trusted Types is commonly enabled using two CSP directives:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types default app-html
```

- `require-trusted-types-for 'script'` requires supported injection sinks to receive an appropriate Trusted Type instead of a plain string.
- `trusted-types default app-html` restricts the policy names the page is allowed to create; this example allows the `default` and `app-html` policies.

If only `require-trusted-types-for` is enabled without a default policy, legacy code passing strings into protected sinks is typically rejected and the browser throws a `TypeError`.

If a default policy is allowed to be created and has been initialized, the browser can call the appropriate callback when encountering a string. The policy must still return a valid value to produce a Trusted Type; if the callback throws an error or no corresponding callback exists, the operation does not automatically become safe.

**CSP controls which policies can be created and requires Trusted Types at sinks.** It does not write a sanitizer on its own and does not decide which HTML content is allowed.

## 3. When Is the Default Policy Called?

The default policy is not middleware that runs on all application data. It is used by the browser in specific situations:

1. The page has Trusted Types enforcement active.
2. Code passes a plain string value into an injection sink protected by Trusted Types.
3. The browser finds a default policy with a callback matching the sink type.
4. The callback transforms the input into a value wrapped as a Trusted Type.
5. The sink receives that Trusted Type and proceeds according to the API's rules.

If code already passes a `TrustedHTML` object into a sink requiring TrustedHTML, the default policy does not need to be invoked again. The long-term goal is for modules to explicitly create Trusted Types using their own narrow policies rather than relying on implicit conversion.

### The Default Policy Does Not Automatically Clean All Strings

If an application creates a default policy with only `createHTML`, that does not mean every kind of sink is protected by the same callback. Sinks can require other types:

| Trusted Type | Role |
| --- | --- |
| `TrustedHTML` | Data permitted to enter HTML injection sinks |
| `TrustedScript` | Data permitted to enter certain JavaScript-interpreting sinks |
| `TrustedScriptURL` | URL permitted to be used for script-loading sinks |

There is no single universal Trusted Type that covers every context. The browser checks the value type per sink; a TrustedHTML cannot substitute for a TrustedScriptURL.

## 4. A Default Policy Is Not a Built-in Default Sanitizer

The name `default` is easily misunderstood. The browser does not provide a built-in HTML-cleaning algorithm simply because a policy carries this name.

The application defines the callback itself:

```js
trustedTypes.createPolicy("default", {
  createHTML(input) {
    return input;
  },
});
```

The example above returns the string verbatim. It causes every string passing through the HTML callback to be wrapped as TrustedHTML without any content controls. **This is a dangerous configuration** if the input can contain attacker-controlled markup or attributes.

A default policy is safe only when every callback has explicit rules:

- HTML must be sanitized using a dedicated library configured for the product.
- Dynamic scripts should be rejected unless there is a fixed, reviewed set of code.
- Script URLs must be parsed and checked against an exact allowlist.
- Callbacks that cannot safely handle a context must fail closed by throwing an error.

Do not write HTML sanitizers using regex, and do not use a single string-escaping function across HTML, JavaScript, and URLs.

## 5. Creating a Default Policy for the Transition Phase

A default policy used during migration can allow sanitized rich-text HTML while rejecting script types that have no safe rule:

```js
const defaultPolicy = trustedTypes.createPolicy("default", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },

  createScript() {
    throw new TypeError("Creating scripts from strings is not allowed");
  },

  createScriptURL(input) {
    const url = new URL(input, location.origin);
    const allowedPaths = new Set([
      "/assets/app.js",
      "/assets/editor.js",
    ]);

    if (url.protocol !== "https:" || url.origin !== location.origin) {
      throw new TypeError("Script URL is not allowed");
    }
    if (!allowedPaths.has(url.pathname) || url.search || url.hash || url.username || url.password) {
      throw new TypeError("Script path is not allowed");
    }

    return url.href;
  },
});
```

This is an illustrative example. In production:

- Enforce URL policy using the parsed origin and path; do not rely on raw URL prefix string matching.
- Explicitly decide whether query strings, ports, or specific filenames are needed.
- Replace the illustrative asset list with the application's exact allowlist; do not permit every file under a directory unnecessarily.
- Use DOMPurify only from a managed, up-to-date, and properly configured dependency.
- Do not create a default policy merely to make all TypeError errors vanish.

Inside the `createHTML` callback, DOMPurify returns a sanitized string because of `RETURN_TRUSTED_TYPE: false`. Then the Trusted Types API wraps the result into TrustedHTML. If DOMPurify is configured to return TrustedHTML directly inside the createHTML callback, type nesting may not match the callback contract.

### A More Minimal Policy Version

If the application does not need to support legacy script URL strings, it is better to define only the HTML callback and leave script types blocked:

```js
trustedTypes.createPolicy("default", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});
```

Having no `createScript` or `createScriptURL` callback means the application has no implicit conversion path for those corresponding sinks. Those operations must be fixed to use explicit policies or removed.

## 6. Why Does a Default Policy Carry a Large Risk Scope?

A default policy can be called from many places where code does not directly invoke `defaultPolicy.createHTML()`. Consequently, an overly broad callback can mask numerous unsafe data paths:

- A module inserting user comments into `innerHTML`.
- A legacy library assigning strings to `outerHTML`.
- A plugin constructing script URLs from configuration data.
- A component of unknown origin passing strings into an HTML sink.

If the default policy always returns a Trusted Type for every input, architectural flaws persist while no longer being caught by enforcement. This is why a default policy should be viewed as a **controlled migration bridge**, not the final destination.

An HTML policy using a sanitizer also does not solve the following problems:

- URL redirects or navigation to wrong destinations.
- Server-side access control and authorization.
- Script URLs pointing to malicious resources that still pass an overly broad allowlist.
- DOM clobbering or faulty application logic.
- XSS in a context outside the HTML callback.

## 7. How Do Default Policies and Explicit Policies Differ?

| Criterion | Default policy | Explicit named policy |
| --- | --- | --- |
| Name | Must be `default` | Application-chosen name, e.g., `article-html` |
| Invocation | Browser can invoke implicitly when a string enters a protected sink | Code calls `policy.createHTML()` or corresponding API |
| Scope | Can affect multiple modules and legacy libraries | Can be scoped to a single component or domain |
| Suitable purpose | Migration, observation, and time-boxed compatibility | Long-term design with clear boundaries |
| Risk | Easy to accidentally permit too many sinks | Still dangerous if callback is overly broad, but easier to audit |

Example of an explicit policy:

```js
const articleHtmlPolicy = trustedTypes.createPolicy("article-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});

const trustedArticle = articleHtmlPolicy.createHTML(articleBody);
document.querySelector("#article").innerHTML = trustedArticle;
```

The code makes clear which module is requesting sanitized HTML. During an audit, you can search for calls to `articleHtmlPolicy.createHTML` and evaluate the input, callback, and corresponding sink.

## 8. Policy Factory and Restricting Policy Names via CSP

The `trusted-types` directive in CSP specifies which policy names are permitted to be created:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types default article-html script-assets
```

In this example, the page can create policies named `default`, `article-html`, and `script-assets`. If code attempts to create a policy with another name, the browser can reject policy creation under CSP.

Some notes:

- Policy names are identifiers, not secrets.
- Avoid allowing wildcard policy names unless needed.
- Do not use `allow-duplicates` unless there is an evaluated architectural reason; duplicate policy names make it hard to control who created a policy.
- Do not let every plugin create arbitrary policies.
- Maintain a centralized list of policies with clear owners and purposes.

Example creating a policy for script URLs:

```js
const scriptAssetsPolicy = trustedTypes.createPolicy("script-assets", {
  createScriptURL(input) {
    const url = new URL(input, location.origin);
    const allowedPaths = new Set([
      "/assets/app.js",
      "/assets/editor.js",
    ]);

    if (url.origin !== location.origin || url.protocol !== "https:") {
      throw new TypeError("Invalid script origin");
    }
    if (!allowedPaths.has(url.pathname) || url.search || url.hash) {
      throw new TypeError("Script path is not in the allowlist");
    }
    return url.href;
  },
});

const script = document.createElement("script");
script.src = scriptAssetsPolicy.createScriptURL("/assets/app.js");
document.head.append(script);
```

The policy above uses an exact allowlist for path, origin, and scheme. In a real application, ports or versioned asset paths may be needed; include them explicitly in the policy rather than allowing all URLs under a broad host.

## 9. Do Not Create TrustedScript from Arbitrary Data

`TrustedScript` is intended for certain sinks that interpret strings as JavaScript. Wrapping a string into TrustedScript does not make the code inside the string safe.

Dangerous example:

```js
trustedTypes.createPolicy("default", {
  createScript(input) {
    return input;
  },
});
```

This policy permits arbitrary strings to enter protected script execution paths. Typically, applications should:

- Eliminate `eval`, `new Function`, and string-based timers.
- Use functions/modules defined in source code.
- If a legacy library truly requires dynamic scripts, define the exact set of permitted code and replace the library when possible.
- Never use an HTML sanitizer to process JavaScript.

If there is no legitimate need for TrustedScript, do not define `createScript` in the default policy. Letting sinks reject strings helps surface code that needs fixing.

## 10. createScriptURL Needs a Strict Allowlist

`TrustedScriptURL` is commonly used for script-loading sinks like `script.src`. If a default policy accepts any URL, any legacy code can turn untrusted data into an accepted script URL.

Do not do this:

```js
trustedTypes.createPolicy("default", {
  createScriptURL(input) {
    return input;
  },
});
```

A script URL policy must:

1. Parse using `new URL(input, base)`.
2. Accept only an appropriate scheme, usually HTTPS.
3. Compare the exact origin against an allowlist.
4. Check paths or asset identifiers against a list controlled by build/deployment.
5. Reject username/password, port, query, or fragment if unnecessary.
6. Not follow arbitrary redirects to script sources outside the policy.

Do not confuse TrustedScriptURL with ordinary link URLs. A path might be valid for `a.href` yet forbidden as a JavaScript source.

## 11. Default Policy and HTML Sanitizers

When legacy code uses `innerHTML` to render rich text, the default policy can invoke a sanitizer:

```js
const defaultPolicy = trustedTypes.createPolicy("default", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});
```

This is appropriate only when the product genuinely needs to render HTML. If only plain text needs to be displayed, changing the sink to `textContent` is simpler and carries less risk.

The sanitizer must be:

- Updated regularly for new releases and security advisories.
- Configured with an allowlist of necessary tags/attributes.
- Tested against real browsers/parsers.
- Used in the correct output context.
- Protected against subsequent code concatenating strings or mutating the DOM after sanitization in ways that defeat protection.

Do not add tags, attributes, or URI schemes to the allowlist just to make content look the same as before. Identify product requirements and the risk of each capability.

## 12. Observing the Default Policy During Migration

A default policy can help the development team discover where legacy code passes strings into sinks. However, the callback only sees invocations routed through the policy by the browser; not every DOM operation is covered and not every XSS flaw passes through a Trusted Types sink.

During migration, you can log:

- Which callback type was called: HTML, Script, or ScriptURL.
- Module/route and call stack at the necessary level.
- Sink type or calling component if information is available.
- Call counts per build/version to track progress.

Do not log raw input verbatim if it may contain personal information, tokens, or sensitive content. Avoid sending user data into telemetry solely for debugging.

The purpose of observation is to build a list of sinks needing fixes, not to prove the callback is cleaning every input.

## 13. Roadmap for Migrating from Default Policy to Explicit Policies

A roadmap can be split into stages:

1. **Inventory:** find `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, script URLs, and related injection sink APIs.
2. **Enable observation:** test Trusted Types with Report-Only if target browsers support it, and categorize violation paths.
3. **Create a fail-closed default policy:** support only sanitized rich-text HTML cases; reject script/script URL cases lacking rules.
4. **Fix simple sinks:** replace HTML sinks with `textContent`, structured DOM APIs, or safe template bindings.
5. **Create named policies:** give each component an explicit policy, such as `article-html` or `script-assets`.
6. **Narrow the default policy:** remove callbacks no longer needed; monitor remaining implicit calls.
7. **Remove the default policy:** once all sinks have moved to explicit Trusted Types or safe sinks, delete the `default` policy so legacy strings are rejected.
8. **Enforce and regression test:** retain CSP enforcement, test across supported browsers, and monitor runtime errors.

Do not keep the default policy indefinitely just because one library has not been fixed. Document the owner, deadline, and removal criteria for the policy.

## 14. Report-Only, Enforcement, and Browser Support

Trusted Types is typically deployed via CSP:

```http
Content-Security-Policy-Report-Only: require-trusted-types-for 'script'; trusted-types default article-html
```

Report-Only allows observing violations without blocking under that policy. When switching to:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types default article-html
```

supporting browsers will enforce Trusted Types requirements for in-scope sinks.

Trusted Types enforcement is supported primarily in Chromium-based browsers; support levels vary across browser engines and versions. A polyfill can provide part of the API to aid development or testing, but **cannot create native enforcement at browser sinks if the browser does not support that mechanism**.

Therefore:

- Define the product's minimum supported browsers/versions.
- Use feature detection and safe fallbacks.
- Do not rely solely on a polyfill as a security boundary.
- Maintain safe DOM APIs, sanitizers, and CSP script policies for unsupported browsers.
- Test Report-Only and enforcement on real browsers in your support matrix.

## 15. Common Mistakes with Default Policies

| Mistake | Consequence | Remediation |
| --- | --- | --- |
| Default policy returns input verbatim | Untrusted strings get wrapped into Trusted Types | Sanitize HTML; reject Script/ScriptURL if lacking rules |
| Creating a policy named default without restricting via CSP | Other components can create unexpected policies | Use the `trusted-types` directive with an explicit name list |
| Allowing all script URLs | Data can pick arbitrary script sources | Parse URLs and allowlist exact origin/path |
| Using createScript to fix TypeErrors | Re-opens dynamic code execution paths | Remove eval/Function/string timers or use static code |
| Using an HTML sanitizer for every sink type | Wrong context; fails to protect URL/script/CSS | Separate callbacks by Trusted Type and sink semantics |
| Keeping the default policy forever | Masks legacy sinks; hard to audit | Set a migration deadline and move to named policies |
| Logging full input in callbacks | Can leak sensitive data | Log minimal metadata and call sites |
| Thinking a polyfill enforces like a browser | Native sinks may still accept strings | Check native support; keep safe APIs independent |
| Thinking Trusted Types blocks all XSS | XSS can go through other sinks or application logic | Combine output encoding, CSP, authorization, and testing |

## 16. Lab: Observing the Default Policy in DevTools

Perform this in a lab application you control, using harmless test data.

### Step 1 — Enable Trusted Types Enforcement

The test server returns:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types default
```

On a supporting browser, try assigning a string to an HTML injection sink:

```js
document.querySelector("#preview").innerHTML = "<strong>Demo</strong>";
```

Without a default policy, the browser can throw a `TypeError` because the sink requires TrustedHTML.

### Step 2 — Create a Default Policy with a Sanitizer

```js
trustedTypes.createPolicy("default", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      USE_PROFILES: { html: true },
      RETURN_TRUSTED_TYPE: false,
    });
  },
});
```

Repeat the assignment. Observe the callback being invoked and content being sanitized before entering the sink.

### Step 3 — Try a Plain String at a Script URL Sink

Create a script element in the lab and try assigning a test URL. If the default policy lacks `createScriptURL`, the plain-string operation must be rejected under enforcement. Do not add a callback returning the URL verbatim just to make the test pass.

### Step 4 — Transition to a Named Policy

Create the `article-html` policy and explicitly call `articleHtmlPolicy.createHTML(input)` in the rich-text component. Then remove reliance on the default policy for that flow.

### Step 5 — Monitor and Remove the Default Policy

Record any callbacks still invoked in test flows, fix each sink, and try removing the `default` policy. Legacy code still passing strings into protected sinks should be caught during testing.

Do not run experiments on production pages with real user data.

## 17. Default Policy Design Checklist

- Only create a policy named `default` when there is a clear migration goal.
- Enable `require-trusted-types-for 'script'` and restrict policy names via `trusted-types`.
- Never return input verbatim just to stop sinks from throwing TypeErrors.
- For HTML, use a maintained sanitizer with minimal configuration; prefer text sinks if rich HTML is unnecessary.
- For Script, reject dynamic strings by default; eliminate eval/Function/string timers.
- For ScriptURL, parse URLs and allowlist exact scheme, origin, and path.
- Never reuse one callback or sanitizer across every context.
- Log usage safely, avoiding sensitive content.
- Gradually migrate to narrow named policies per component/domain.
- Set criteria and a deadline for removing the default policy.
- Test CSP Report-Only, enforcement, browser support, and fallbacks.
- Combine Trusted Types with output encoding, CSP script-src, XSS prevention, and server-side authorization.

## 18. Self-Check Questions

1. What is the default policy's name and in what situations does the browser invoke it?
2. Why is a default policy not a built-in sanitizer?
3. What happens when enforcement is enabled without a default policy and code passes a string to a sink?
4. Why should the `createHTML` callback use a sanitizer instead of returning input?
5. How do TrustedHTML, TrustedScript, and TrustedScriptURL differ?
6. Why should a default policy's `createScript` reject if the application has no explicit requirement?
7. Why does `createScriptURL` require an exact origin and path allowlist?
8. What does the CSP directive `trusted-types` control?
9. Why should a default policy be a time-boxed migration bridge?
10. Why cannot a polyfill replace native Trusted Types enforcement?

**Key Takeaway:** A default policy is a special policy named `default` that the browser can call implicitly when plain strings enter injection sinks protected by Trusted Types. It helps migrate legacy code, yet its broad scope means overly permissive callbacks can defeat enforcement. Use a sanitizer for HTML that is genuinely needed, reject dynamic scripts, strictly allowlist ScriptURLs, observe legacy sinks, and transition to explicit named policies. The ultimate goal is to remove the default policy once the application no longer needs implicit conversion.
