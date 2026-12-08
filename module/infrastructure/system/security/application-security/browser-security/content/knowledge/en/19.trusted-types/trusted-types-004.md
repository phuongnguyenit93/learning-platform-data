# TrustedScriptURL: Controlling URLs Used to Load JavaScript Code

Trusted Types provides special data types so applications can control browser APIs that can insert data into the DOM or load code. Among these, `TrustedScriptURL` represents a URL approved by an application policy for use at a script URL sink.

The key point is that a script URL is not merely a resource address. When the browser loads JavaScript from that URL, the received code can execute with the privileges of the page. If the URL is assembled from user-controlled parameters, the application can inadvertently load code from an unintended location. `TrustedScriptURL` helps establish a clear boundary: only a policy that performs validation may produce values accepted by a protected sink.

## Learning Objectives

After this lesson, you will be able to:

- Explain what `TrustedScriptURL` is and why it differs from a regular URL string.
- Identify data flows that can lead to unintended script loading.
- Distinguish `TrustedScriptURL` from `TrustedScript` and `TrustedHTML`.
- Create a policy with an explicit URL allowlist and use it at script URL sinks.
- Combine Trusted Types with CSP `trusted-types`, `require-trusted-types-for`, and `script-src`.
- Understand the limitations of Trusted Types, CSP, and Subresource Integrity (SRI).
- Test and review dynamic script loaders in an application.

## 1. What Is TrustedScriptURL?

`TrustedScriptURL` is a Trusted Types object type. It represents a URL created through the `createScriptURL` method of a Trusted Types policy. The application can pass this value to sinks defined by the browser as accepting script URLs.

A common example is the `src` property of an `HTMLScriptElement`:

~~~js
const script = document.createElement("script");
script.src = trustedScriptURL;
document.head.append(script);
~~~

When the browser enforces Trusted Types, a protected sink requires the appropriate type instead of accepting a regular string. A string whose contents are an identical URL is still a regular string; it does not automatically become a `TrustedScriptURL`.

This type helps the application separate two concerns:

1. Selecting which URLs are permitted to load scripts.
2. Passing a policy-checked URL into a sink capable of loading code.

`TrustedScriptURL` does not by itself verify that a server is safe, that the script contents are trustworthy, or that the code is the right version. Those decisions require allowlists, CSP, deployment controls, and mechanisms such as SRI where appropriate.

## 2. Why Are Script-Loading URLs a Security Boundary?

A web page can load static scripts from HTML or create scripts dynamically via JavaScript. The latter often appears in:

- Module loaders or features loaded only when the user opens a screen.
- Plugin systems, internal extensions, or widgets.
- Applications loading charts, editors, or document viewers on demand.
- Third-party SDK integration code.
- Script loaders driven by server configuration or API responses.

A dangerous flow can look like this:

~~~text
Untrusted URL parameter / API data / configuration
                      |
                      v
              JavaScript reads data
                      |
                      v
          Assembles or selects script URL
                      |
                      v
          Assigns to HTMLScriptElement.src
                      |
                      v
             Browser loads JavaScript
                      |
                      v
         Loaded code can run in the page
~~~

Buggy example:

~~~js
const params = new URLSearchParams(location.search);
const scriptUrl = params.get("module");

const script = document.createElement("script");
script.src = scriptUrl;
document.head.append(script);
~~~

If users can control `module`, they can cause the application to load an unexpected URL. Depending on CSP policies and other controls, this can lead to unintended code execution in the page.

Similar flaws can arise when the URL comes from:

- Query strings, fragments, or `postMessage` data.
- APIs returning user-generated filenames or paths.
- `localStorage`, `sessionStorage`, or IndexedDB.
- Plugin configuration stored from an untrusted source.
- Data concatenated from multiple parts where one part is user-controlled.

Data already stored in a database or returned from a server must still be evaluated based on its origin and control permissions. Passing through a storage layer does not make a URL trustworthy.

## 3. Distinguishing the Three Trusted Types

Trusted Types has three main types commonly encountered when protecting browser-side sinks.

| Type | Represents | Example Purpose |
|---|---|---|
| `TrustedHTML` | HTML processed by a policy | Inserting rich-text content into an HTML sink |
| `TrustedScript` | Script code content approved by a policy | Certain sinks accepting script code as a string |
| `TrustedScriptURL` | URL used to load a script | Assigning a URL to a script URL sink |

Do not confuse these types with one another. A sanitized HTML fragment is not a script URL. An allowlisted script URL is not JavaScript code content. Each type protects a different set of sinks and a different purpose.

Example:

~~~js
// HTML fragment: the policy must clean the HTML structure.
const safeMarkup = htmlPolicy.createHTML(untrustedMarkup);

// Script code: the policy must control the code content.
const trustedCode = scriptPolicy.createScript(untrustedCode);

// Script-loading URL: the policy must verify the permitted destination.
const trustedUrl = scriptUrlPolicy.createScriptURL(scriptPath);
~~~

For this lesson, the focus is the URL used to load code. Do not use `createScriptURL` to sanitize HTML or validate JavaScript content.

## 4. How Does a Policy Creating TrustedScriptURL Work?

The application creates a policy using `trustedTypes.createPolicy`. The policy provides a `createScriptURL` callback. The callback receives an input string, validates it against application rules, and returns the approved URL string. The browser wraps the result into a `TrustedScriptURL` object.

Minimal structural example:

~~~js
const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(input) {
    // Validate the URL here.
    return input;
  }
});
~~~

The minimal snippet above only illustrates the API shape. A callback that returns input verbatim without checking is a pass-through policy and provides no meaningful security barrier. Do not use it in a real application.

A responsible policy must:

- Accept only URLs or paths expected by the application.
- Parse URLs using a standard API like `URL`, rather than checking with simple regexes.
- Validate origin, path, and other components against policy.
- Reject malformed or non-allowlisted URLs.
- Never allow arbitrary user data to determine the script host or path.
- Be created in a controlled module and not shared as an arbitrary trust function.

## 5. Using a Fixed Allowlist for Dynamic Scripts

A safer pattern is to use a registry mapping feature names to application-controlled script paths. Users only select a feature name; they do not supply a URL.

~~~js
const SCRIPT_PATHS = Object.freeze({
  charts: "/assets/charts.8f2a.js",
  reports: "/assets/reports.1b7c.js"
});

const allowedPaths = new Set(Object.values(SCRIPT_PATHS));

const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(input) {
    const url = new URL(input, window.location.origin);

    const isAllowed =
      url.origin === window.location.origin &&
      url.username === "" &&
      url.password === "" &&
      url.search === "" &&
      url.hash === "" &&
      allowedPaths.has(url.pathname);

    if (!isAllowed) {
      throw new TypeError("Script URL is not allowed");
    }

    return url.href;
  }
});

function loadFeature(name) {
  const path = SCRIPT_PATHS[name];

  if (!path) {
    throw new TypeError("Unknown feature");
  }

  const script = document.createElement("script");
  script.src = scriptUrlPolicy.createScriptURL(path);
  script.async = true;
  document.head.append(script);
}
~~~

In this example:

- `SCRIPT_PATHS` is a fixed list of paths in application code.
- `allowedPaths` contains the approved paths.
- `new URL` parses and normalizes the URL before validation.
- The policy accepts only same-origin URLs without userinfo, query, or fragment, and whose pathname is in the allowlist.
- The `loadFeature` function accepts a feature key, not an arbitrary URL from the user.

In a real product, paths may include build versions or content hashes. Update the registry alongside the release pipeline so permitted URLs always match deployed assets.

If the application needs to load scripts from a CDN, the allowlist must specify the required origin and paths. Do not replace exact origin checks with substring conditions like `url.href.includes("cdn.example")`; such checks easily accept spoofed hostnames or URLs with misleading userinfo.

## 6. Validating URLs Properly

A URL can contain multiple components that need inspection:

~~~text
https://cdn.example.test:443/assets/app.js?mode=prod#entry
|       |                 |             |          |
scheme  host              path          query      fragment
        + port
~~~

Depending on the architecture, the policy may need to check:

- Scheme: accept only protocols permitted by the application, typically HTTPS in deployed environments.
- Origin: compare `url.origin` against the application origin or approved CDN origins.
- Hostname: do not use substring matching.
- Port: permit only necessary ports.
- Pathname: use a list of paths or prefix rules with clear boundaries.
- Username/password: reject userinfo unless the application has an explicit need.
- Query and fragment: permit only when required by the feature and values are controlled.

### 6.1 Comparing Origin Instead of URL Strings

Do not use:

~~~js
if (input.includes("trusted.example.test")) {
  return input;
}
~~~

A URL can contain that string in the query, path, or username while the actual host differs. Use a URL parser and compare parsed properties:

~~~js
const url = new URL(input, window.location.origin);

if (url.origin !== "https://trusted.example.test") {
  throw new TypeError("Unexpected script origin");
}
~~~

Comparing origins covers scheme, hostname, and port. If policy allows multiple hosts, use a set of exact origins.

### 6.2 Checking Paths with Clear Boundaries

If the application uses prefixes, avoid checks like:

~~~js
url.pathname.startsWith("/assets")
~~~

That condition can also match a path such as `/assets-evil/loader.js`. If a prefix is needed, check `url.pathname === "/assets" || url.pathname.startsWith("/assets/")`, and consider allowing only specific filenames.

An exact allowlist of script URLs is usually easier to review. If using prefixes, include tests for similar paths, encoded characters, dot segments, and repeated slashes.

### 6.3 Do Not Rely on File Extensions

A path ending in `.js` does not prove the resource is a trusted script. The server may return different content, redirect to another address, or be misconfigured. The URL policy controls the initial address; CSP and server-side controls remain necessary.

## 7. Combining with CSP

Trusted Types is enabled with CSP. Two key directives are:

- `require-trusted-types-for 'script'`: requires protected sinks to accept appropriate Trusted Types values instead of plain strings.
- `trusted-types app-script-url`: restricts the policy names permitted to be created.

Example header:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; require-trusted-types-for 'script'; trusted-types app-script-url
~~~

In this example:

- `script-src 'self'` controls the script sources the browser is allowed to load or execute under CSP.
- `require-trusted-types-for 'script'` enables enforcement for the supported script sink group.
- `trusted-types app-script-url` permits creating only the policy named `app-script-url`.

The policy name in code must match the name permitted in CSP:

~~~js
trustedTypes.createPolicy("app-script-url", {
  createScriptURL(input) {
    // Check allowlist before returning the URL.
    return validateScriptURL(input);
  }
});
~~~

If the policy name is not permitted by CSP, the browser can reject policy creation. If the application creates a policy without enabling enforcement, sinks can still accept plain strings. Therefore, inspect both the actual headers and runtime behavior.

`script-src` and Trusted Types address two different layers. A URL can be accepted by a Trusted Types policy yet still blocked by `script-src`. Conversely, `script-src 'self'` permits same-origin sources but does not verify that a specific string passed into a sink is an intended script path.

## 8. TrustedScriptURL Does Not Replace CSP or SRI

The mechanisms below complement each other:

| Mechanism | Question It Addresses |
|---|---|
| TrustedScriptURL | Which values are allowed to enter protected script URL sinks? |
| CSP `script-src` | Which origins is the browser allowed to load or execute scripts from? |
| SRI (`integrity`) | Do the bytes of the downloaded resource match the expected hash? |
| HTTPS and server controls | Over which infrastructure is the resource transmitted and served? |

Example SRI for a static script:

~~~html
<script
  src="https://cdn.example.test/library-4.2.0.min.js"
  integrity="sha384-BASE64_HASH_GENERATED_BY_BUILD"
  crossorigin="anonymous"></script>
~~~

SRI fits when the application knows the expected content of the resource in advance. For dynamic scripts with multiple versions or changing content, design a corresponding release and hashing workflow.

`TrustedScriptURL` does not compute hashes and does not inspect downloaded content. SRI does not decide which URLs are allowed into every sink. Nor does CSP replace application-level URL allowlists.

## 9. Redirects and Risks from Permitted URLs

A URL on the allowlist can still redirect. For example, `https://app.example.test/load-script?id=42` might return a redirect to another host. Checking the initial input URL does not guarantee the final URL or final content will be safe.

Measures to consider:

- Avoid generic redirect endpoints as script sources.
- Use static asset paths or build-generated manifests.
- Control redirects on the server and restrict redirect targets.
- Use CSP to restrict allowed script origins.
- Use SRI when resource contents can be pinned.
- Inspect Network to observe redirect chains and final responses.

If a policy permits a CDN, understand which paths that CDN serves, who has publish permissions, how accounts are authenticated, and the package update process. Trusting a hostname also means trusting the content deployment pipeline at that hostname.

## 10. Do Not Let a Policy Become an Arbitrary Privilege-Granting API

A policy has the privilege to create `TrustedScriptURL`. If untrusted code can invoke the policy with any string, the protective boundary loses meaning.

Avoid exposing public APIs such as:

~~~js
window.makeTrustedScriptURL = value =>
  scriptUrlPolicy.createScriptURL(value);
~~~

Any code on the page could call this function with a URL of its choosing. Instead, keep the policy inside an internal module and expose only a high-level function accepting defined feature keys:

~~~js
function loadApprovedFeature(featureName) {
  const path = SCRIPT_PATHS[featureName];

  if (!path) {
    throw new TypeError("Feature is not approved");
  }

  return loadFeature(featureName);
}
~~~

Additional principles:

- Do not attach policy objects to `window` or share them with untrusted plugins.
- Do not let API data dictate policy names.
- Do not create new policies inside individual components just to bypass enforcement errors.
- Do not use pass-through default policies.
- Do not catch policy errors and fall back to assigning plain strings.
- Log and handle errors when a URL is outside the allowlist.

A policy is a security privilege. Only responsible modules should hold that privilege.

## 11. Default Policy and Transition Phase

Trusted Types can use a policy named `default` to handle certain legacy cases where code passes strings to protected sinks. This is a compatibility mechanism, not a way to make every string automatically safe.

For script URLs, a default policy, if present, must perform the same level of validation as a dedicated policy. If it accepts every input, legacy code can still load scripts from arbitrary URLs and the benefit of enforcement is diminished.

During the transition phase:

1. Enable reporting to locate sinks receiving strings.
2. Classify each sink by purpose: HTML, script code, or script URL.
3. Create dedicated policies with appropriate validation.
4. Migrate callers to reviewed high-level APIs.
5. Remove the default policy once legacy flows have been addressed and the application no longer needs it.

Do not create a default policy that merely returns input verbatim to make console errors disappear.

## 12. Multiple Policies and Policy Creation Privileges

The CSP `trusted-types` directive restricts policy names that can be created in the document. Example:

~~~http
Content-Security-Policy: trusted-types app-script-url app-html; require-trusted-types-for 'script'
~~~

This policy permits the two listed policy names. Each policy should have a distinct purpose and callbacks suited to the data type it creates.

Do not use one shared policy name for every task merely for convenience. An HTML policy and a script URL policy have different validation requirements. Separating names clarifies privilege reviews and reduces the chance that a change in one policy affects another sink.

If multiple CSP enforcement policies apply to the same document, all policies take effect simultaneously. Another header cannot widen privileges that an existing header has restricted.

## 13. Browser Compatibility

Trusted Types enforcement depends on browser support. Do not assume every browser or version enforces identically.

When deploying:

- Check the product's supported browser matrix.
- Confirm `window.trustedTypes` exists before calling the API.
- Inspect CSP response headers and the console on each browser.
- Do not treat a polyfill as a security boundary equivalent to native browser enforcement.
- Maintain baseline defenses such as CSP `script-src`, HTTPS, application-level URL checks, and secure release processes.

If a browser does not support Trusted Types, in-code allowlists remain useful, though sinks are not type-enforced by the browser under the Trusted Types mechanism. Treat this as a difference in protection level and include it in compatibility testing.

## 14. Testing with DevTools

### 14.1 Confirming Enforcement

On a lab page, configure the header:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; require-trusted-types-for 'script'; trusted-types app-script-url
~~~

Try assigning a plain string to a script URL sink:

~~~js
const script = document.createElement("script");
script.src = "/assets/charts.js";
document.head.append(script);
~~~

In a browser supporting enforcement, this operation must be rejected because the value passed to the sink is a plain string.

### 14.2 Confirming a Valid Policy

Create a policy with an allowlist and assign the generated value:

~~~js
const policy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(input) {
    const url = new URL(input, location.origin);

    if (
      url.origin !== location.origin ||
      url.pathname !== "/assets/charts.js" ||
      url.search ||
      url.hash
    ) {
      throw new TypeError("URL is not approved");
    }

    return url.href;
  }
});

const script = document.createElement("script");
script.src = policy.createScriptURL("/assets/charts.js");
document.head.append(script);
~~~

Confirm that the allowlisted URL is accepted and the resource still has to satisfy `script-src`.

### 14.3 Confirming Out-of-Allowlist URLs Are Rejected

Test sequentially:

~~~js
policy.createScriptURL("https://attacker.example.test/payload.js");
policy.createScriptURL("/uploads/user-provided.js");
policy.createScriptURL("/assets/charts.js?next=https://attacker.example.test");
~~~

These inputs must be rejected by the policy under the example's rules. Do not use test code that could actually load external scripts; you can simply call the policy and observe the error.

### 14.4 Inspecting Network and Console

Check:

- Whether a script request is sent.
- The final URL after redirects.
- Response status, Content-Type, and loading source.
- Trusted Types errors when a sink receives a plain string.
- CSP violations if the URL does not match `script-src`.
- Whether the CSP header has the right policy name and enforcement directive.

Note: a policy rejecting a URL before assignment will not trigger a request. CSP blocking an origin typically manifests as a separate violation. Distinguishing the two error types helps identify which control layer acted.

## 15. Source Code Review

Locate places that can load dynamic scripts or accept script URLs:

~~~js
document.createElement("script");
script.src = value;
script.setAttribute("src", value);
import(value);
new Worker(value);
navigator.serviceWorker.register(value);
~~~

The list above represents points to investigate; it does not imply every API listed uses the exact same Trusted Types sink or is enforced identically across all browsers. Cross-check the sink type and platform support where the application is deployed.

For each location, answer:

1. Where is the URL constructed?
2. What data can influence the URL?
3. Which policy creates `TrustedScriptURL`?
4. Does the policy have an explicit origin and path allowlist?
5. Are there any redirect endpoints or CDNs in the loading chain?
6. Does CSP `script-src` independently restrict origins?
7. Can SRI be used to verify contents?
8. Is the policy exposed to untrusted code?
9. Is the behavior when a URL is rejected safe and easy to diagnose?
10. Has it been tested on both Trusted-Types-supporting and non-supporting browsers?

Do not conclude a vulnerability exists merely from seeing `createElement("script")`. Trace the URL source, policy, CSP, redirects, and asset publishing permissions.

## 16. Common Implementation Mistakes

### 16.1 Pass-Through Policies

The callback returns the input string verbatim with no checks. Any URL can be wrapped into a trusted value.

### 16.2 Substring Allowlists

Checking `includes("trusted.example")` can accept URLs whose actual hostname is not the intended host. Parse the URL and compare exact origin or hostname.

### 16.3 Allowing an Entire Scheme

Allowing `https:` can open up to many hosts. HTTPS protects transport, but does not prove every HTTPS server is permitted to supply code to the application.

### 16.4 Trusting the .js Extension

File extensions do not verify response content. Source controls, publish permissions, and resource content validation remain necessary.

### 16.5 Ignoring Redirects

The policy checks the initial URL, yet the server can redirect elsewhere. Avoid generic redirect endpoints and inspect the final URL in Network.

### 16.6 Enabling Only Trusted Types While Forgetting script-src

Trusted Types does not decide which origins may be loaded. If CSP `script-src` is overly broad, URL policies can also permit unintended origins.

### 16.7 Turning Off Enforcement to Fix Errors

Removing `require-trusted-types-for 'script'` lets sinks fall back to accepting plain strings. Fix the callers and policies rather than removing the barrier.

### 16.8 Sharing One Policy Across All Plugins

A broad policy shared by many modules makes it hard to determine who is permitted to load which scripts. Use registries and high-level feature-scoped APIs.

## 17. Lab Exercises

Perform these on a local lab page. Use sample scripts you control and do not introduce external code into real applications.

### Exercise 1: Observing a Script URL Sink

Create a script element using `document.createElement`. Assign a URL using a plain string in an environment with Trusted Types enforcement enabled. Observe the error and explain why a syntactically valid URL string is still not a `TrustedScriptURL`.

### Exercise 2: Creating an Allowlist Policy

Create a policy allowing only two script paths on the same origin. Call the policy with an allowed path, a different path, a cross-origin URL, and a URL with a query string. Record which inputs are accepted and rejected.

### Exercise 3: Building a Feature-Name Loader

Create a registry object mapping feature names to static URLs. Write a `loadFeature(name)` function that accepts only keys in the registry. Test nonexistent names and verify the function does not accept arbitrary URLs.

### Exercise 4: Comparing Trusted Types with CSP

Keep the allowlist policy, but modify `script-src` to block the script's origin. Observe that the policy can create a TrustedScriptURL while the browser still blocks loading under CSP. Then restore the permitted source and retest.

### Exercise 5: Checking Redirects and SRI

Use a lab endpoint that redirects to another path. Observe the initial URL and the final URL. If the script is a static asset, try adding SRI with a hash generated from the exact file. Explain the distinct roles of URL allowlists, CSP, and SRI.

## 18. TrustedScriptURL Review Checklist

- [ ] Exact script URL sinks in use have been identified.
- [ ] Arbitrary URLs from query strings, APIs, or storage are not passed directly into sinks.
- [ ] The `createScriptURL` policy validates URLs using a standard parser.
- [ ] The allowlist restricts origin and path to the minimum needed.
- [ ] No substring checks, wildcards, or overly broad schemes are used.
- [ ] Query, fragment, userinfo, port, and redirects have been considered.
- [ ] The policy is not pass-through and is not exposed to untrusted code.
- [ ] CSP `trusted-types` permits only required policy names.
- [ ] CSP `require-trusted-types-for 'script'` is enforced on supported browsers.
- [ ] CSP `script-src` still restricts script origins independently.
- [ ] SRI is used when script contents can be pinned.
- [ ] Tested on browsers with and without Trusted Types enforcement.
- [ ] Logging and error handling exist when the policy rejects a URL.
- [ ] There is no fallback to plain strings when the policy fails.

## 19. Self-Check Questions

**1. What does TrustedScriptURL represent?**

It represents a URL used to load a script, created by the `createScriptURL` callback of a Trusted Types policy.

**2. Why is a valid URL string still not a TrustedScriptURL?**

Because syntactic validity does not prove the URL is permitted by the application. TrustedScriptURL is created only through a policy, and the policy must verify the destination.

**3. How does TrustedScriptURL differ from TrustedScript?**

TrustedScriptURL is an address for loading code; TrustedScript represents code content in sinks that accept script code. They are not interchangeable.

**4. Should a createScriptURL policy return input verbatim?**

No. A pass-through policy does not validate the URL and can turn any input into a trusted value.

**5. Why use a URL parser instead of includes?**

A parser allows inspecting origin, hostname, port, path, and separate components. Substring checks can accept spoofed URLs containing a trusted hostname inside another component.

**6. Does TrustedScriptURL bypass script-src?**

No. CSP `script-src` continues to control which script sources are allowed to be loaded or executed.

**7. How do SRI and TrustedScriptURL differ?**

TrustedScriptURL controls the URL value entering the sink. SRI checks whether the bytes of the downloaded resource match the expected hash.

**8. What happens if a browser does not support Trusted Types?**

Native enforcement may not run. Applications still need in-code allowlists, CSP script-src, HTTPS, and release controls; document differences in the browser matrix.

**9. Why should a policy not be exposed on window?**

Because other code on the page could call the policy with a URL of its choice, breaking centralized control over TrustedScriptURL creation privileges.

## Key Takeaways

`TrustedScriptURL` places a data-type boundary at protected script-loading sinks. Policies must verify URLs against a specific allowlist and grant trusted values only for resources approved by the application. CSP `script-src` continues to restrict loading origins, while SRI can verify static resource contents. These three mechanisms answer different questions and must be tested together.
