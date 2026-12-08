# TrustedScript: Controlling JavaScript Strings Before Execution

## Learning Objectives

After this lesson, learners can:

1. Explain that TrustedScript is a data type representing JavaScript source approved by a Trusted Types policy.
2. Identify script execution sinks that accept strings, such as `eval()` and timer APIs using string callbacks.
3. Create a policy with `trustedTypes.createPolicy()` and implement `createScript()` with explicit acceptance rules.
4. Combine `require-trusted-types-for 'script'` with `trusted-types` to enforce data types and restrict policy names.
5. Distinguish TrustedScript from TrustedHTML and TrustedScriptURL.
6. Replace dynamic string execution with callbacks, named functions, or safe action tables; use TrustedScript in a controlled way for legacy cases where it is genuinely needed.
7. Test enforcement using Chrome DevTools and recognize support limitations across browsers.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications, while practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, and security headers. TrustedScript is part of Trusted Types, helping the browser distinguish ordinary JavaScript strings from values that have passed through an application-trusted policy. It reduces DOM XSS risk at code-executing sinks, though the policy itself must still be designed safely.

## 1. Why Is TrustedScript Needed?

Certain JavaScript APIs can accept a string and interpret that string as program code. If the string is constructed from untrusted data, the data can break out of its intended position and become executable code:

```js
// Unsafe: input is concatenated directly into JavaScript source
const action = new URLSearchParams(location.search).get("action");
eval("runAction('" + action + "')");
```

If the `action` value contains JavaScript syntax, the content can alter the meaning of the executed code. This is a form of DOM-based XSS or code injection.

Other sinks can also accept JavaScript strings:

```js
// Unsafe: string callback is interpreted as JavaScript by the browser
setTimeout("refreshDashboard()", 1000);
```

In this case, the callback is passed as source code rather than a function. If the application only needs to invoke a function after a delay, string execution is unnecessary.

### Trusted Types Adds a Data-Type Boundary

Normally, the browser accepts a `string` at the sink. Trusted Types adds dedicated types such as:

- `TrustedHTML`: value approved by a policy for HTML injection sinks.
- `TrustedScript`: value approved by a policy for script execution sinks.
- `TrustedScriptURL`: URL approved by a policy for script-loading sinks.

When CSP requires Trusted Types for scripts, supported sinks can reject plain strings and require an object of the appropriate type. The application must explicitly create that object via a policy.

**TrustedScript does not make code safe by itself.** It only indicates that an application-trusted policy decided to accept the content. If the policy returns every input string without checks, that layer of protection loses nearly all meaning.

## 2. What Is TrustedScript?

`TrustedScript` is an object containing JavaScript source created by `TrustedTypePolicy.createScript()`. This object can be passed to script execution sinks that support Trusted Types.

General flow:

```mermaid
flowchart TD
    A["Input string"] --> B["Trusted Types policy"]
    B --> C{"createScript rules"}
    C -->|"Invalid"| D["Reject / throw"]
    C -->|"Matches allowlist"| E["TrustedScript object"]
    E --> F["Script execution sink"]
    G["Plain string"] --> H["Sink protected by CSP"]
    H --> I["Browser rejects"]
```

TrustedScript answers the question: **which values are allowed to enter a JavaScript execution sink?** The policy is responsible for making that decision. The browser enforces the data-type boundary when CSP is enabled.

### Comparing the Three Common Trusted Types

| Type | Purpose | Example Sinks |
| --- | --- | --- |
| `TrustedHTML` | HTML checked or safely constructed by a policy | `element.innerHTML`, `insertAdjacentHTML()` |
| `TrustedScript` | JavaScript source approved by a policy | `eval()` and supported string-accepting script sinks |
| `TrustedScriptURL` | URL pointing to a script checked by a policy | `script.src` and supported script URL sinks |

Do not use TrustedScript in place of TrustedHTML or TrustedScriptURL. Each type protects a different set of sinks and a different context.

### TrustedScript Is Not a General Sanitizer

An HTML sanitizer parses HTML structure and strips or transforms dangerous content according to a policy. For JavaScript source, there is no general-purpose escaping routine that turns arbitrary code into safe code in every context.

Therefore, a `createScript()` policy should:

- Accept only reviewed constant code or a very small set of source templates.
- Reject inputs not on the allowlist.
- Never concatenate user data into source code.
- Never try to "sanitize JavaScript" by replacing characters like quotes, semicolons, or parentheses.
- Record legacy call sites so they can be phased out.

If the goal is to perform an action based on input, map the input to an existing function instead of generating new source code.

## 3. Creating TrustedScript with a Policy

The Trusted Types API is accessed through `window.trustedTypes` in supported browsers:

```js
if (window.trustedTypes) {
  console.log("Trusted Types is available");
}
```

A policy is created with `createPolicy(name, rules)`. The `createScript(input)` rule receives a string and must return the JavaScript source approved by the policy. The browser wraps the result into a TrustedScript object.

### Example Policy Accepting Only Fixed Source

Here is an illustrative example showing how to create TrustedScript for a reviewed constant code snippet:

```js
const reviewedSource = "window.appReady = true;";

const scriptPolicy = trustedTypes.createPolicy("app-static-script", {
  createScript(input) {
    if (input !== reviewedSource) {
      throw new TypeError("Script source is not approved");
    }
    return input;
  }
});

const trustedCode = scriptPolicy.createScript(reviewedSource);
console.log(trustedTypes.isScript(trustedCode)); // true
```

In this policy:

1. The application declares a fixed source code string.
2. `createScript()` accepts only the exact reviewed string.
3. Other inputs are rejected.
4. The result is a TrustedScript object, no longer a plain string.

A sink accepting TrustedScript can use this object if other CSP directives also permit that behavior. For example, calling `eval(trustedCode)` remains subject to CSP `script-src` execution restrictions; Trusted Types does not grant `eval()` permission if CSP blocks eval.

**Do not add `'unsafe-eval'` to production just to make a TrustedScript example work.** For new applications, prioritize removing eval and string-based execution.

### A Policy Must Not Return All Input

Dangerous example:

```js
// UNSAFE: every input string is "trusted" without checks
const unsafePolicy = trustedTypes.createPolicy("unsafe-script", {
  createScript(input) {
    return input;
  }
});
```

This policy merely changes the data type label without reducing code injection risk. If an attacker controls the input, the attacker can pass their code through the policy.

### Do Not Concatenate Dynamic Data into JavaScript Source

Unsafe:

```js
const userName = getUserInput();
const code = "showProfile('" + userName + "')";
const trusted = scriptPolicy.createScript(code);
```

Even with a policy, the source still contains user-controlled data. The policy would have to parse or allowlist the code; a better approach is not generating source at all:

```js
const userName = getUserInput();
showProfile(userName);
```

JavaScript already has a mechanism for passing data via function arguments. There is no need to turn data into code to invoke an action.

## 4. Enabling Enforcement with Content Security Policy

Trusted Types enforcement is enabled via the CSP directive:

```http
Content-Security-Policy: require-trusted-types-for 'script'
```

This directive requires browser-supported script injection sinks to accept appropriate Trusted Types objects instead of plain strings.

To restrict which policies are allowed to be created, also use the `trusted-types` directive:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-static-script
```

The two directives have different responsibilities:

| Directive | Role |
| --- | --- |
| `require-trusted-types-for 'script'` | Enables enforcement at sinks protected by Trusted Types |
| `trusted-types app-static-script` | Only allows creating a policy named `app-static-script` |

If the application attempts to create a policy with a name not on the list, the browser will reject policy creation under CSP. This limits the number of places in the codebase allowed to convert plain strings into TrustedScript.

### Policy Names Are Permission Boundaries

Example header:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-static-script app-template
```

The application is only permitted to create policies named `app-static-script` and `app-template`. Assign distinct names by purpose; do not add wildcards or let runtime input determine policy names.

The `trusted-types` directive controls policy creation, not a script URL allowlist, nor does it replace `script-src`.

### Trusted Types Does Not Replace script-src

CSP `script-src` continues to control script origins, inline scripts, nonces/hashes, and certain code-execution behaviors such as eval. Trusted Types adds type checking at sinks:

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-{RANDOM_NONCE}'; object-src 'none'; base-uri 'self'; require-trusted-types-for 'script'; trusted-types app-static-script
```

This is an illustrative example of policy structure; nonces must be randomly generated per response and attached properly to valid scripts. Do not use the literal string `{RANDOM_NONCE}` in production.

If `script-src` does not allow eval, passing TrustedScript into `eval()` does not bypass that restriction. View the two layers separately:

- Trusted Types: did the sink receive the correct data type?
- CSP script-src: is that script execution behavior allowed by the policy?

In new applications, a strict script-src configuration and avoiding eval remain the preferred choice.

## 5. Identifying Script Execution Sinks

TrustedScript applies to sinks that accept JavaScript source as a string. Common examples in supported browsers include:

| Sink | Risky Usage | Preferred Replacement |
| --- | --- | --- |
| `eval(string)` | Executes a string as JavaScript | Call functions directly or use a data parser |
| `setTimeout(string, delay)` | Timer interprets a string as code | Pass a function callback |
| `setInterval(string, delay)` | Repeatedly executes a string | Pass a function callback |
| Function constructor with source string | Creates a function from a dynamic string | Write a static function and pass arguments |

The list of enforced sinks can differ by browser and version. Check the Trusted Types / Fetch-compatible implementation documentation for target browsers and test directly on supported versions.

### Replacing String Timers with Functions

Unsafe:

```js
setTimeout("refreshDashboard()", 1000);
setInterval("pollStatus()", 5000);
```

Safer and clearer:

```js
setTimeout(refreshDashboard, 1000);
setInterval(pollStatus, 5000);
```

If arguments need to be passed:

```js
setTimeout(() => refreshDashboard(accountId), 1000);
```

No source code string is generated or re-parsed.

### Replacing eval with an Action Table

Unsafe:

```js
const action = new URLSearchParams(location.search).get("action");
eval("actions." + action + "()");
```

Replace with a function allowlist:

```js
const actions = new Map([
  ["open-settings", () => showSettings()],
  ["refresh", () => refreshDashboard()],
  ["sign-out", () => signOut()]
]);

function runAction(name) {
  const action = actions.get(name);
  if (!action) {
    throw new TypeError("Unsupported action");
  }
  action();
}

const requestedAction = new URLSearchParams(location.search).get("action");
runAction(requestedAction);
```

The input only selects an action already existing in the map. It cannot create new code, access arbitrary properties, or inject JavaScript syntax.

## 6. How TrustedScript Differs from TrustedScriptURL and TrustedHTML

Trusted Types are not interchangeable:

### When Inserting HTML into the DOM

`innerHTML` is an HTML injection sink. Use `TrustedHTML` and a policy that handles HTML according to product requirements. Do not use TrustedScript to assign to `innerHTML`.

### When Loading a JavaScript File

`script.src` accepts a URL to a script resource, not the script's source code. This is the use case for `TrustedScriptURL`:

```js
const script = document.createElement("script");
script.src = trustedScriptUrl;
document.head.append(script);
```

A TrustedScriptURL policy must verify the URL, scheme, host, and path against an allowlist. Do not use `TrustedScript` to represent a URL.

### When Executing Code

Sinks like `eval()` accept JavaScript source; this is the scope of TrustedScript. Even so, the best choice is usually to remove string-executing sinks.

| Data Being Passed | Appropriate Type |
| --- | --- |
| HTML markup passed through a policy | TrustedHTML |
| JavaScript source approved by a policy | TrustedScript |
| URL of a script file approved by a policy | TrustedScriptURL |

## 7. Default Policy and Migration Roadmap

Trusted Types includes the concept of a **default policy**. If a policy named `default` is created and a plain string enters a protected sink, the browser can invoke the default policy to convert the string according to the corresponding rule. This mechanism is helpful when migrating a large codebase, as it allows observing legacy call sites before rejecting them outright.

However, a default policy can mask places producing unsafe data if it silently returns the input:

```js
// Do not use: turns every string into TrustedScript without validation
trustedTypes.createPolicy("default", {
  createScript(input) {
    return input;
  }
});
```

If it must be used during migration:

- Log the sink name and call site if the environment permits, without logging sensitive contents.
- Convert only cases that have been analyzed and have specific rules.
- Return null or throw for unacceptable cases.
- Set a deadline to remove the default policy and track remaining call sites.
- Never let an identity default policy become a long-term production mechanism.

### Recommended Migration Steps

1. **Inventory:** find `eval()`, string-based timers, Function constructors, and other string-executing APIs.
2. **Classify:** determine which data is constant code, user data, and template-generated code.
3. **Eliminate unnecessary sinks:** replace with callbacks, function maps, module imports, or data structures.
4. **Write narrow policies:** allow only reviewed legacy cases; name policies clearly.
5. **Test Report-Only:** observe violations and remaining call sites in a test environment.
6. **Enforce:** ship `require-trusted-types-for 'script'` and the minimal list of policy names.
7. **Retest:** verify critical flows, supported browsers, and bundles/third-party integrations.

## 8. Header Deployment Examples

### Nginx

```nginx
add_header Content-Security-Policy "default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'self'; require-trusted-types-for 'script'; trusted-types app-static-script" always;
```

This is an illustrative policy template for an application that does not need eval and has only one policy name. If the application uses nonces, hashes, or other script hosts, adjust `script-src` according to the actual inventory. Check `add_header` inheritance across server/location blocks and ensure CDNs do not add conflicting policies.

### Node.js / Express

```js
app.use((req, res, next) => {
  res.setHeader(
    "Content-Security-Policy",
    [
      "default-src 'self'",
      "script-src 'self'",
      "object-src 'none'",
      "base-uri 'self'",
      "require-trusted-types-for 'script'",
      "trusted-types app-static-script"
    ].join("; ")
  );
  next();
});
```

In production, configure CSP centrally and inspect the final HTML response. If generating dynamic nonces, the middleware must produce a sufficiently random nonce for every response, attach the nonce to permitted scripts, and include the same nonce in the header. Do not reuse static nonces.

### Java Servlet / Spring

Headers can be emitted via a filter or security headers configuration:

```java
import jakarta.servlet.Filter;
import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.ServletRequest;
import jakarta.servlet.ServletResponse;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;

public class TrustedTypesCspFilter implements Filter {
    @Override
    public void doFilter(
        ServletRequest request,
        ServletResponse response,
        FilterChain chain
    ) throws IOException, ServletException {
        HttpServletResponse http = (HttpServletResponse) response;
        http.setHeader(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; object-src 'none'; " +
            "base-uri 'self'; require-trusted-types-for 'script'; " +
            "trusted-types app-static-script"
        );
        chain.doFilter(request, response);
    }
}
```

This example illustrates how to attach the header. In Spring Security applications, prefer configuring security headers in one central place and avoid letting other filters overwrite or emit inconsistent CSP headers.

## 9. Testing TrustedScript with Chrome DevTools

Perform this on a local page or test environment you control. Do not run real user payloads and do not enable `'unsafe-eval'` in production just to complete a lab.

### Step 1 — Check API Support

In the Console:

```js
console.log("trustedTypes" in window);
console.log(window.trustedTypes);
```

If the API does not exist, the current browser does not support this API or the feature is unavailable in the running context. Do not write an identity polyfill to simulate enforcement.

### Step 2 — Enable CSP in the Lab Environment

Return the following header for the lab page:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types demo-script
```

This minimal policy is for observing Trusted Types enforcement. Production must combine it with `script-src`, `object-src`, `base-uri`, and other necessary directives.

### Step 3 — Try a Plain String

In the Console:

```js
try {
  eval("console.log('plain string')");
} catch (error) {
  console.error(error);
}
```

With a supported browser and CSP enforcement enabled, the protected sink will reject the plain string and report a Trusted Types error. If the browser lacks support, the string may execute; this is why checking target browser compatibility is necessary.

### Step 4 — Create TrustedScript from a Restricted Policy

```js
const approvedSource = "console.log('approved script')";

const policy = trustedTypes.createPolicy("demo-script", {
  createScript(input) {
    if (input !== approvedSource) {
      throw new TypeError("Source is not in the reviewed allowlist");
    }
    return input;
  }
});

const trustedCode = policy.createScript(approvedSource);
console.log(trustedTypes.isScript(trustedCode));
eval(trustedCode);
```

In a lab without `script-src` blocking eval, the TrustedScript path can be observed. In a production application, CSP `script-src` can continue blocking eval; Trusted Types does not bypass that control.

### Step 5 — Try a Policy Name Outside the Allowlist

```js
trustedTypes.createPolicy("unlisted-policy", {
  createScript(input) {
    return input;
  }
});
```

With the header `trusted-types demo-script`, the browser will reject creating a policy without an allowed name. Do not use this identity policy in a real application.

### Step 6 — Observe Violations

1. Open DevTools → Console and Network.
2. Select the HTML document and inspect the `Content-Security-Policy` response header.
3. Test sinks with a plain string and a TrustedScript object.
4. Observe errors and CSP/Trusted Types messages.
5. Test across browsers/versions supported by the product; explicitly document cases where the API is unsupported.

### Test Matrix

| Test Case | Setup | Expected Result on Supported Browsers |
| --- | --- | --- |
| Plain string to protected sink | `require-trusted-types-for 'script'` present | Rejected |
| TrustedScript from allowed policy | Policy name included in `trusted-types` | Passes sink type check |
| Disallowed policy name | Not in CSP allowlist | Policy creation fails |
| Policy returning arbitrary input | Identity createScript | Type is created but safety is not ensured; design flaw |
| eval blocked by script-src | No eval permission | Still blocked by CSP even when input is TrustedScript |
| Browser without Trusted Types support | API absent or enforcement unsupported | Not protected by this mechanism; safe fallback required |

## 10. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking TrustedScript sanitizes JavaScript | Policy may accept malicious code | Allow only reviewed source or remove the sink |
| Creating an identity policy | Any input string can become TrustedScript | Strict allowlist or reject input |
| Using TrustedScript for script.src | Confuses source code with script-loading URL | Use TrustedScriptURL and validate URLs |
| Using TrustedScript for innerHTML | Confuses JavaScript source with HTML | Use TrustedHTML and an HTML policy |
| Enabling enforcement without inventorying sinks | Application can break in legacy flows | Inventory and test before enforcing |
| Using a default policy returning input verbatim | Hides dangerous sinks and preserves risk | Use default policy only to log/reject during migration |
| Adding unsafe-eval to fix errors | Weakens CSP and allows many forms of eval | Remove eval; use only in isolated labs for observation |
| Thinking Trusted Types replaces script-src | Loses control over script origins and eval policy | Combine with a complete CSP |
| Testing only modern Chrome | Misses unsupported browsers | Feature detect and test the full browser matrix |
| Treating policy names as secrets | Any code in the origin can call an exposed policy | Restrict where policies are created, review code, and keep policy logic safe |

## 11. Reinforcement Questions

**Question 1.** How does TrustedScript differ from a plain string?

**Answer:** TrustedScript is an object created through a Trusted Types policy. When CSP enforcement is supported and enabled, script sinks can reject plain strings and require TrustedScript.

**Question 2.** If a `createScript(input)` policy simply does `return input`, is the application protected?

**Answer:** No. The policy accepts any source without verification; an attacker can still pass arbitrary code through the sink.

**Question 3.** Can `TrustedScript` be assigned to `script.src`?

**Answer:** It should not be. `script.src` is a URL sink, so use TrustedScriptURL with a URL-validating policy; TrustedScript is for source code.

**Question 4.** Does enabling `require-trusted-types-for 'script'` allow eval when CSP script-src blocks eval?

**Answer:** No. Trusted Types controls the data type entering the sink; script-src can still block eval behavior.

**Question 5.** What is the best way to handle `setTimeout("refresh()", 1000)`?

**Answer:** Pass a function callback, such as `setTimeout(refresh, 1000)`. There is no need to build JavaScript source from a string.

**Question 6.** Why is the `trusted-types` directive needed if `require-trusted-types-for 'script'` is already present?

**Answer:** The first directive enables enforcement at sinks; the second restricts which policy names are allowed to be created, reducing the number of places privileged to turn strings into Trusted Types objects.

## 12. Summary

**TrustedScript** represents JavaScript source approved by a policy before entering a script execution sink. Enable `require-trusted-types-for 'script'` so browsers require the appropriate data type at supported sinks; use `trusted-types` to restrict policy names allowed to be created.

The policy is the real trust boundary. Do not use identity policies, do not concatenate user data into source code, and do not treat TrustedScript as a general sanitizer. Prefer replacing eval and string timers with functions/callbacks; if legacy code must be kept, accept only reviewed constant source. Combine Trusted Types with a strict script-src, test the browser matrix, and monitor violations during migration.

## References

1. [W3C — Trusted Types](https://w3c.github.io/trusted-types/dist/spec/): defines TrustedScript, policies, sinks, and enforcement.
2. [MDN — TrustedScript](https://developer.mozilla.org/en-US/docs/Web/API/TrustedScript): data type for trusted JavaScript source.
3. [MDN — TrustedTypePolicy.createScript()](https://developer.mozilla.org/en-US/docs/Web/API/TrustedTypePolicy/createScript): creating TrustedScript via a policy.
4. [MDN — require-trusted-types-for](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/require-trusted-types-for): enabling Trusted Types enforcement in CSP.
5. [MDN — trusted-types CSP directive](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/trusted-types): restricting permitted policy names.
6. [OWASP — DOM based XSS Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/DOM_based_XSS_Prevention_Cheat_Sheet.html): identifying sinks and preventing DOM XSS.
7. [web.dev — Trusted Types](https://web.dev/articles/trusted-types): deployment and migration strategies.
