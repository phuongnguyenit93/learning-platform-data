# Trusted Types for DOM sinks when available

DOM-based XSS commonly occurs when untrusted data enters an API that causes the browser to interpret a string as HTML or code. Sinks such as `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `eval`, and certain script-loading APIs can turn data into executable structure or behavior. Output encoding and sanitizers remain essential controls, but a large application can have many sinks scattered across components, libraries, and legacy code.

Trusted Types is a browser mechanism that constrains the data types passed into certain DOM XSS sinks. When CSP enables `require-trusted-types-for 'script'`, supported sinks require a value of the matching Trusted Type instead of accepting plain strings. The application must produce trusted values through a policy defined in trusted code. A policy can invoke a maintained sanitizer, verify URL sources, or reject invalid data.

Trusted Types does not automatically sanitize strings and does not automatically make any data safe. If a policy returns untrusted input verbatim, this mechanism merely moves the dangerous point into the policy. This lesson focuses on using Trusted Types when browsers support it, creating narrow and accountable policies, rolling out CSP in phases, and maintaining safe fallbacks in environments that do not yet support it.

## Learning objectives

After this lesson, developers will be able to:

- Explain Trusted Types and its role in preventing DOM-based XSS.
- Distinguish `TrustedHTML`, `TrustedScript`, and `TrustedScriptURL`.
- Identify DOM sinks protected by Trusted Types.
- Enable `require-trusted-types-for 'script'` via Content Security Policy.
- Create policies only in trusted code and scope their purpose narrowly.
- Integrate policies with a maintained HTML sanitizer.
- Avoid identity policies and overly broad default policies.
- Validate script URLs and resource sources against an allowlist.
- Roll out enforcement in phases while handling browser compatibility.
- Test sinks, policies, CSP reports, and fallbacks in a production-like environment.

## 1. What problem does Trusted Types solve?

An application may have hundreds of places where data enters the DOM. Some places use safe APIs like `textContent`; some require formatted HTML; some dynamically load scripts. If every developer has to remember how to handle each sink manually, it is easy for a code path to miss a sanitizer or use the wrong encoder.

Trusted Types introduces a type boundary at supported sinks. Instead of accepting any `string`, the sink requires a trusted value type produced through a policy.

Example of an HTML sink:

~~~js
const target = document.querySelector("#content");
target.innerHTML = untrustedHtml;
~~~

When enforcement is enabled in a supporting browser, assigning a plain string to a protected sink is rejected unless a suitable policy or default policy is used. The application must pass data through a policy that produces `TrustedHTML`.

### 1.1 Trusted Types does not replace safe DOM APIs

If the goal is to display plain text, use `textContent`:

~~~js
target.textContent = untrustedText;
~~~

There is no need to create `TrustedHTML` for ordinary text. Routing a string through a Trusted Types policy should happen only when the use case genuinely requires a sink capable of parsing HTML or executing content.

Prioritize:

- `textContent` and text nodes for plain text.
- `createElement` and structured DOM APIs to build UI.
- URL parsers and allowlists for links/resources.
- HTML sanitizers for permitted rich text.
- Trusted Types to enforce boundaries at supported sinks.

### 1.2 What Trusted Types does not do

Trusted Types does not:

- Automatically sanitize HTML.
- Verify access permissions or business authorization.
- Replace input data validation.
- Protect every URL, CSS property, or browser API.
- Replace Content Security Policy.
- Protect browsers that do not support the mechanism.
- Make a policy safe if it returns input unchanged.
- Replace source-to-sink testing and code review.

Trusted Types is an additional browser-side defensive layer. Safe sinks, appropriate sanitizers, and authorization remain the application's responsibility.

## 2. The three main Trusted Types

The Trusted Types API defines value types for specific groups of sinks:

| Type | Purpose | Example use case |
|---|---|---|
| `TrustedHTML` | HTML processed by a policy | Rich text content assigned to `innerHTML` |
| `TrustedScript` | Script processed by a policy | Certain sinks executing string-form scripts |
| `TrustedScriptURL` | URL permitted as a script source | Loading scripts from controlled sources/manifests |

The type name indicates the context for which the value was created. Do not use `TrustedHTML` for script URLs or `TrustedScriptURL` for HTML.

### 2.1 TrustedHTML

`TrustedHTML` is used for HTML sinks protected by Trusted Types, such as `innerHTML` and certain markup parsing/insertion APIs. A policy producing `TrustedHTML` must ensure the content adheres to an HTML allowlist and contains no unintended executable constructs.

If only displaying text, do not create `TrustedHTML`. If rich text is required, run a dedicated HTML sanitizer before producing `TrustedHTML`.

### 2.2 TrustedScript

`TrustedScript` is intended for certain sinks accepting JavaScript source code. In typical applications, there should be no need to generate dynamic scripts from data. Eliminate `eval`, the `Function` constructor, and string-based timers.

If a legacy system has a genuine need for `TrustedScript`, it must have a threat model and a very narrow policy. Do not create `TrustedScript` by checking a few keywords or stripping dangerous characters.

### 2.3 TrustedScriptURL

`TrustedScriptURL` is used for certain sinks receiving script URLs, such as script sources. URLs must come from an application-controlled manifest or allowlist. Never let users submit arbitrary URLs and wrap them into `TrustedScriptURL`.

Example principles:

- Load scripts only from approved sources.
- Use an asset manifest / build manifest generated by the release pipeline.
- Validate origin, path, and version against policy.
- Use integrity metadata where appropriate.
- Do not build script URLs from query strings or profile data.
- Do not treat producing a `TrustedScriptURL` as verifying the script's content.

## 3. Enabling enforcement via Content Security Policy

The CSP directive `require-trusted-types-for 'script'` requires Trusted Types for supported sinks in the script-related DOM XSS sink category.

Example response header:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html dompurify;
~~~

In this example, `require-trusted-types-for 'script'` turns on enforcement. `trusted-types` restricts the policy names allowed to be created. The policy list must match the policies of the application and any sanitizer library in use.

An actual CSP must be combined with other directives such as `default-src`, `script-src`, `object-src`, `base-uri`, and `frame-ancestors` according to the application architecture. The example above focuses only on Trusted Types, not a complete CSP.

### 3.1 The trusted-types directive

The `trusted-types` directive restricts which policy names may be created via `trustedTypes.createPolicy`. Example:

~~~http
Content-Security-Policy: trusted-types app-html dompurify;
~~~

If the application creates a policy named `app-html` while CSP does not permit that name, policy creation will be blocked. If a sanitizer uses its own internal policy, consult the documentation for that exact library version and intentionally allowlist only the required policy names.

Do not add wildcards or allow all policy names just to silence errors. Every allowed policy is a point where trusted values are created and must be reviewed.

### 3.2 Do not enable enforcement without auditing policies first

If enforcement is enabled before legacy sinks are handled, features may break. You must inventory sinks, create use-case-specific policies, run reporting, and test on a near-production build.

You can deploy CSP in report-only mode first to observe violations, then fix the code and enable enforcement. Report-only helps find sinks receiving plain strings, but it does not block behavior itself.

## 4. Creating policies responsibly

A policy is where the application decides how to convert input into a Trusted Type. Only trusted code should be allowed to create policies. Do not allow plugins, user content, or uncontrolled modules to register policies.

A policy should:

- Have a specific name reflecting its purpose.
- Have clear inputs and outputs.
- Use a maintained sanitizer/parser when handling HTML.
- Use an allowlist when handling script URLs.
- Reject invalid inputs.
- Never return untrusted input unchanged.
- Never grant broad permissions across all sinks.
- Have unit/integration tests.
- Be subject to change control and security review.

### 4.1 Avoid identity policies

An identity policy returns the input string unchanged:

~~~js
const unsafePolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return input;
  }
});
~~~

This is an anti-pattern. The policy turns an untrusted string into `TrustedHTML` without processing the content. Sinks will accept dangerous data simply because it has been labeled trusted.

Do not create an identity policy to bypass enforcement errors. If the data is just text, use `textContent`. If HTML is needed, use an allowlist-based sanitizer.

### 4.2 Do not create a generic policy for every context

Do not create a helper like `trust(value)` that returns `TrustedHTML`, `TrustedScript`, or `TrustedScriptURL` based on a caller parameter. A generic policy is difficult to review and easy to misuse across contexts.

Separate policies by purpose:

- A rich-text policy producing `TrustedHTML` from a sanitizer.
- A script URL policy accepting only URLs present in the manifest.
- No `TrustedScript` policy unless the application has a proven need.
- Do not export policy objects broadly to code that does not need them.

A policy's name is not a capability grant. What matters is the policy callback and where the resulting value is used.

## 5. Integrating a maintained HTML sanitizer

If the product needs to display rich text, use a dedicated HTML sanitizer with an allowlist. Trusted Types ensures the sink receives a value produced through the policy; the sanitizer determines which markup is permitted.

Illustrative example with DOMPurify:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "ol", "li", "a"],
      ALLOWED_ATTR: ["href", "title"],
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const trustedMarkup = htmlPolicy.createHTML(untrustedHtml);
document.querySelector("#article").innerHTML = trustedMarkup;
~~~

In the `createHTML` callback, DOMPurify returns a sanitized string because `RETURN_TRUSTED_TYPE` is set to `false`; the Trusted Types policy constructs `TrustedHTML` from that result. Actual configuration must follow the documentation for the specific DOMPurify version in use, particularly internal policy names, URL policies, and Trusted Types integration.

### 5.1 Allowlists must match the use case

Do not allow all HTML when only paragraphs and links are needed. Define:

- Allowed tags.
- Allowed attributes per tag.
- Allowed URL schemes in `href`.
- Whether `target` is permitted.
- Whether `style` is permitted.
- Whether `id`/`name` are permitted.
- How SVG, MathML, and namespaces are handled.
- How malformed markup is handled.

DOMPurify has default URL checks, but configurations must be reviewed and tested. Never use regex to replace a sanitizer.

### 5.2 Do not modify content after sanitization

If the application sanitizes HTML and then concatenates untrusted strings, modifies attributes, or moves the result into a different context, the sanitizer's guarantees can be lost.

Rules:

- Sanitize close to the consuming sink.
- Do not concatenate additional input after sanitizing.
- Do not use `TrustedHTML` as JavaScript, CSS, or a script URL.
- Do not pass sanitized content to another sink without evaluating the context.
- When policies change, re-evaluate stored content and re-sanitize if needed.
- Continue treating raw content as untrusted data.

### 5.3 Sanitization does not replace validation

A sanitizer decides which markup is permitted. Validation verifies whether content meets contracts and limits. A rich-text payload still needs limits on byte length, node count, depth, URL length, and processing rate.

Do not use a sanitizer to verify permissions, ownership, or business validity of content.

## 6. Policies for script URLs

Some applications load modules or scripts by feature name. Never take a URL from input and create a `TrustedScriptURL` directly.

Example policy backed by a fixed manifest:

~~~js
const scriptManifest = new Map([
  ["charts", "/assets/charts.8f31a2.js"],
  ["editor", "/assets/editor.71bc90.js"]
]);

const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(name) {
    const path = scriptManifest.get(name);

    if (!path) {
      throw new TypeError("Unknown script asset");
    }

    return new URL(path, location.origin).href;
  }
});

const trustedScriptUrl = scriptUrlPolicy.createScriptURL("charts");
const script = document.createElement("script");
script.src = trustedScriptUrl;
document.head.append(script);
~~~

Here the caller selects a logical key; the application looks up the URL from a manifest managed by the build/release pipeline. Do not accept arbitrary URLs or validate hostnames via substring checks.

If CSP enables the `trusted-types` directive, add `app-script-url` to the list of allowed policy names. Use appropriate `script-src` allowlists/nonces/hashes and Subresource Integrity when the architecture supports it.

### 6.1 TrustedScriptURL does not verify script contents

`TrustedScriptURL` only proves that the URL was created through a policy. The policy must guarantee that the URL belongs to an approved source and asset. It does not verify that the downloaded bytes match the expected artifact.

Combine with:

- Versioned asset manifests.
- HTTPS and trusted sources.
- CSP `script-src`.
- Integrity metadata where appropriate.
- Deployment/CDN controls.
- Review of manifest changes.

Do not allow users to select script URLs via profile data, query strings, or messages.

## 7. TrustedScript and why dynamic code should be avoided

`TrustedScript` can be used in certain sinks accepting JavaScript source. In most applications, however, data should not become executable code.

Replacements:

- Replace `eval(expression)` with a restricted expression parser and interpreter.
- Replace `Function(source)` with functions defined in source code.
- Replace `setTimeout(string)` with callback functions.
- Replace string event handlers with `addEventListener` and a function.
- Replace dynamic script text with built modules and a manifest allowlist.

Do not produce `TrustedScript` by filtering a few keywords, encoding quotes, or checking regexes. JavaScript grammar is complex and has many valid syntactic forms. If dynamic code cannot be eliminated, it requires dedicated isolation design and security review; Trusted Types is not a sandbox.

## 8. Default policies and the risk of hiding legacy sinks

Trusted Types can support a `default` policy. This policy is invoked when code passes a plain string to a protected sink in certain situations. It can assist in migrating a large application, yet it easily turns into a catch-all conversion path for every string.

Risks:

- Legacy sinks continue working without being fixed.
- Developers cannot tell which data actually requires an HTML sanitizer.
- A broad default policy can allow dangerous inputs through.
- Violation reporting gets masked.
- Different contexts get handled uniformly.

Do not use an identity default policy. In production enforcement, prefer having no default policy or a default policy that explicitly rejects. If used during migration, time-box it, log callsites, and allow conversion only through reviewed policies.

Do not create a default policy merely to keep all legacy tests or pages running.

## 9. CSP and Trusted Types are complementary layers

Trusted Types is typically enabled via CSP, yet their goals differ:

- Trusted Types controls the value types entering specific DOM sinks.
- CSP restricts the sources and types of content the browser may load or execute.
- Sanitizers filter HTML against an allowlist.
- Output encoding keeps data as data in the appropriate context.
- Authorization decides who may access data.

A CSP with a strict `script-src` but no Trusted Types can still suffer DOM XSS at sinks not directly blocked by CSP. Trusted Types enforcement with a weak policy is also unsafe.

Example combined header that must be tailored to the application:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-random-value'; object-src 'none'; base-uri 'self'; require-trusted-types-for 'script'; trusted-types app-html app-script-url dompurify;
~~~

Nonces must be freshly generated per response according to CSP design; do not use this sample literal. Script sources and policy names must reflect the real application. Never add `unsafe-eval` to work around Trusted Types errors.

## 10. Feature detection and browser compatibility

Trusted Types is not yet uniformly supported across all browsers and WebViews. Chromium-based browsers provide broad support; other engines or versions may lack support or differ in support level.

Check for capability before using the API:

~~~js
const supportsTrustedTypes =
  typeof window !== "undefined" &&
  "trustedTypes" in window;
~~~

If the browser supports it, create the policy and pass Trusted Types to required sinks. If unsupported, you must still use sanitizers, safe DOM APIs, and appropriate CSP. Never fall back by skipping sanitization or passing raw input into `innerHTML`.

### 10.1 Safe fallbacks

Fallbacks should preserve the same security principles:

- Plain text uses `textContent`.
- Rich HTML still goes through a maintained sanitizer.
- Script URLs still come from a manifest/allowlist.
- Dynamic code remains eliminated.
- CSP is still enforced according to browser capability.
- Unsupported browsers are tested separately.

If the API does not exist, do not call `trustedTypes.createPolicy`. You can use a two-branch wrapper: the supported branch produces `TrustedHTML` after sanitization; the unsupported branch returns the sanitized string produced by the same sanitizer. Sinks must still receive sanitized output.

Do not treat feature detection as a decision that disables other protective layers.

## 11. Framework integration

Frameworks may manage DOM sinks internally and provide specific APIs for raw HTML. Trusted Types enforcement can uncover code paths using bypass APIs.

### 11.1 React

Standard React text interpolation keeps content as text. The `dangerouslySetInnerHTML` API requires sanitized HTML and an appropriate policy. Do not use `dangerouslySetInnerHTML` for raw data.

When Trusted Types enforcement is turned on, test the exact React version and renderer in use to confirm which sinks are protected and how the framework passes `TrustedHTML`. Do not cast types merely to silence warnings.

### 11.2 Vue

Standard interpolation renders text. `v-html` passes content into an HTML sink and requires sanitization. Test the Vue version, compiler, and runtime under CSP Trusted Types enforcement.

Do not use `v-html` as a shortcut to display strings with simple markup. When only text is needed, use interpolation.

### 11.3 Angular

Angular has its own sanitizer and `SafeValue` abstractions. Security-trust bypass APIs can remove the framework's protective layer. Never call `bypassSecurityTrustHtml` on untrusted data.

Verify compatibility between the Angular version, its sanitizer, and browser Trusted Types. Do not confuse the framework's `SafeHtml` with the browser's `TrustedHTML`; they have different contracts.

### 11.4 Third-party libraries

Editors, charts, markdown renderers, widgets, and analytics SDKs may touch DOM sinks. Check:

- Do they write to `innerHTML` or script URLs?
- Do they support Trusted Types?
- Which policy names are created?
- Do they require a default policy?
- Do they include their own sanitizer or allow raw HTML?
- Is the dependency maintained and updated?

Do not broaden CSP policy names or create a global default policy just to make an unreviewed library work.

## 12. Rollout process for existing applications

Enabling Trusted Types in a large application requires planning to avoid breaking features.

### Phase 1: Inventory

- Locate `innerHTML`, `outerHTML`, `insertAdjacentHTML`, and `document.write`.
- Locate `eval`, `Function`, and string-based timers.
- Locate framework raw HTML APIs.
- Locate `script.src` or APIs creating dynamic scripts.
- Identify the data source for each sink.
- Classify sinks: text, rich HTML, script code, or script URL.

### Phase 2: Eliminate unnecessary sinks

- Replace `innerHTML` used for text with `textContent`.
- Replace `document.write` with DOM APIs.
- Replace string timers with callbacks.
- Replace `eval` with a parser or fixed mapping.
- Replace arbitrary URLs with a manifest/allowlist.

### Phase 3: Create narrow policies

- Create a dedicated policy for rich HTML only if genuinely needed.
- Use a maintained sanitizer and allowlist.
- Create a script URL policy only if dynamic asset loading is needed.
- Do not create a `TrustedScript` policy without an approved use case.
- Review policy names and callbacks.
- Do not grant identity/default policies.

### Phase 4: Report-only and observation

- Deploy CSP report-only per browser support.
- Collect violations by route and callsite.
- Eliminate false positives via root-cause investigation.
- Do not include sensitive raw payloads in reports.
- Track supported browser versions and WebViews.

### Phase 5: Enforce and regression test

- Enable `require-trusted-types-for 'script'`.
- Restrict policy names via `trusted-types`.
- Run browser tests across critical routes.
- Monitor console errors and CSP reports.
- Maintain a release rollback plan in case features are affected.
- Keep enforcement enabled in subsequent releases.

Do not turn on production enforcement without testing login, checkout, upload, rich text, lazy loading, and critical widget flows.

## 13. Testing Trusted Types

### 13.1 Policy unit tests

- HTML sanitizer strips tags/attributes outside the allowlist.
- URL schemes outside the policy are rejected.
- Script asset keys absent from the manifest are rejected.
- Policies do not return inputs verbatim.
- Oversized or mistyped inputs are rejected.
- Policies do not produce `TrustedHTML` for data that only requires plain text.
- No identity default policy exists.

### 13.2 Browser integration tests

Run tests on browsers that support Trusted Types:

- Assigning a plain string to `innerHTML` is blocked when enforcement is on.
- `TrustedHTML` from a valid policy is accepted.
- Dangerous HTML is stripped by the sanitizer.
- `eval`/`Function` have not been reintroduced.
- Script URLs outside the manifest are rejected.
- CSP violations are recorded.
- Policy names outside the allowlist cannot be created.
- Framework components work properly with the sanitizer.
- No new sinks appear during hydration or route transitions.

### 13.3 Testing unsupported browsers

- Feature detection takes the fallback branch.
- Fallback still sanitizes HTML.
- Plain text still uses `textContent`.
- Script URLs still use the allowlist.
- No raw string bypass exists.
- CSP and remaining defensive layers stay effective.
- Critical features do not depend solely on the Trusted Types API.

### 13.4 Static analysis and code review

Search for APIs/syntax:

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- `document.write` and `DOMParser`.
- `eval`, `Function`, string-based timers.
- `dangerouslySetInnerHTML`, `v-html`, and trust-bypass APIs.
- `script.src` populated from dynamic data.
- `trustedTypes.createPolicy` and default policies.
- Policy callbacks returning input verbatim.
- `TrustedHTML`/`TrustedScriptURL` created in untrusted modules.

Every policy must have an owner, purpose, sanitizer/allowlist, and corresponding tests.

## 14. Common implementation mistakes

- **Thinking Trusted Types sanitizes automatically:** the policy is what decides whether content is safe.
- **Creating an identity policy:** turning raw strings into `TrustedHTML` without processing.
- **One policy for every sink:** mixing HTML, JavaScript, and script URLs.
- **Allowing all policy names in CSP:** loses control over policy creation.
- **Using an overly broad default policy:** masks legacy sinks and allows arbitrary conversion.
- **Using `TrustedHTML` for plain text:** complicates code and exposes unnecessary sinks.
- **Using regex to create `TrustedScript`:** cannot prove JavaScript is safe.
- **Creating `TrustedScriptURL` from user URLs:** opens a path to load arbitrary scripts.
- **Modifying HTML after sanitization:** breaks sanitizer guarantees.
- **Treating framework `SafeHtml` as `TrustedHTML`:** the two types have different contracts.
- **Enabling enforcement without inventorying sinks:** can break production functionality.
- **Skipping sanitization when browsers lack support:** the fallback becomes an XSS vector.
- **Not testing older WebViews/browsers:** misses real user environments.
- **Adding `unsafe-eval` to fix CSP:** weakens defenses and masks the root cause.
- **Believing Trusted Types replaces CSP or authorization:** their protective scopes are not the same.

## 15. Pre-release checklist

- [ ] DOM sinks and data sources have been inventoried.
- [ ] Ordinary text uses `textContent` or framework interpolation.
- [ ] HTML sinks are used only when rich text is needed.
- [ ] HTML passes through a maintained sanitizer and allowlist.
- [ ] Trusted Types policies are created in trusted code.
- [ ] Policies have specific names and purposes.
- [ ] No identity policy or pass-through default policy exists.
- [ ] `trusted-types` CSP permits only reviewed policy names.
- [ ] `require-trusted-types-for 'script'` is deployed after rollout/testing.
- [ ] `TrustedHTML` is used only for appropriate HTML sinks.
- [ ] `TrustedScriptURL` comes only from a manifest/allowlist.
- [ ] `TrustedScript` is not used to legitimize user data.
- [ ] Content is not modified after sanitization before entering a sink.
- [ ] Framework raw HTML APIs and trust bypasses have been reviewed.
- [ ] Browser support is feature-detected and the fallback still sanitizes.
- [ ] CSP reports do not contain sensitive payloads.
- [ ] Policy unit tests and browser integration tests exist.
- [ ] Tests exist for browsers that do not support Trusted Types.
- [ ] Sanitizer/framework dependencies are maintained and kept updated.
- [ ] `unsafe-eval` has not been added to bypass enforcement.
- [ ] Regression tests cover routes, hydration, rich text, and lazy loading.

## Conclusion

Trusted Types helps browsers enforce type boundaries at selected DOM XSS sinks when supported. Enable `require-trusted-types-for 'script'`, restrict policy names with `trusted-types`, and create narrow policies per use case. `TrustedHTML` should be created only after a maintained HTML sanitizer; `TrustedScriptURL` should come only from a manifest or allowlist; `TrustedScript` can usually be avoided by eliminating dynamic code. Never use identity policies or pass-through default policies. Roll out in phases, test frameworks and browser compatibility, and keep `textContent`, sanitizers, CSP, and authorization in place. Trusted Types is effective when policies genuinely control data before it reaches sinks.
