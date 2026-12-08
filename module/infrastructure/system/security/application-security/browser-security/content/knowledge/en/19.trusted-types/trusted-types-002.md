# TrustedHTML: Controlling Data Passed into HTML Injection Sinks

## 1. What Problem Does TrustedHTML Solve?

Web applications frequently need to display user-generated content, such as comments, product descriptions, or formatted articles. Some interfaces insert this content into the DOM using APIs that accept HTML strings, such as `innerHTML`. If the string is not handled properly, the browser can parse unexpected markup and introduce a DOM-based XSS vulnerability.

Example:

```javascript
const comment = getCommentFromApi();
document.querySelector("#comments").innerHTML = comment;
```

Here, `innerHTML` treats `comment` as HTML. If the content contains dangerous elements, attributes, or URLs, the application can produce an unsafe DOM.

**TrustedHTML** is a data type of the Trusted Types API used to represent an HTML string that has passed through a policy trusted by the application. When the browser enables Trusted Types enforcement, HTML injection sinks can reject regular strings and accept only `TrustedHTML`.

TrustedHTML does not clean HTML on its own. The policy producing this value must perform sanitization using an appropriate library and an explicit allowlist configuration. If the policy returns the input verbatim, the application still has XSS; the dangerous string has simply been labeled trusted.

Within the browser security module, TrustedHTML is a DOM sink control layer that complements contextual output encoding, HTML sanitization, CSP, Trusted Types, and security headers. It helps centralize the places allowed to turn strings into HTML so they are easier to audit and maintain.

After this lesson, you will be able to:

- Explain `TrustedHTML`, `TrustedTypePolicy`, and `createHTML()`.
- Enable enforcement with CSP.
- Create a policy using a maintained sanitizer.
- Identify HTML injection sinks that require control.
- Use a default policy intentionally during a migration phase.
- Test browser behavior and handle environments that do not yet support Trusted Types.

## 2. TrustedHTML Is a Type, Not a Sanitizer

The Trusted Types API provides trusted-labeled data types:

| Type | Purpose |
| --- | --- |
| `TrustedHTML` | Content permitted to enter HTML injection sinks. |
| `TrustedScript` | Script permitted by a policy at script-accepting sinks. |
| `TrustedScriptURL` | Script URL permitted by a policy at script-loading sinks. |

This lesson focuses on `TrustedHTML`. The remaining types have their own policy methods and sinks; do not use `TrustedHTML` to represent JavaScript or script URLs.

A regular string value:

```javascript
const html = "<p>Hello</p>";
```

does not automatically become `TrustedHTML` merely because it contains valid markup. The application must call the policy:

```javascript
const trustedHtml = htmlPolicy.createHTML(html);
container.innerHTML = trustedHtml;
```

`createHTML()` invokes the `createHTML` function registered by the application in the policy and returns a `TrustedHTML` object. The browser can check this type at the sink when CSP enforcement is enabled.

**The type name is not proof that the content is inherently safe.** The level of safety depends on the policy, sanitizer, allowlist, and how the application manages its policies.

## 3. What Are HTML Injection Sinks?

An HTML injection sink is an API or property that the browser can use to parse a string into HTML. Common sinks include:

| Sink | Usage | Notes |
| --- | --- | --- |
| `Element.innerHTML` | Assigns or reads markup inside an element. | Common sink requiring control. |
| `Element.outerHTML` | Replaces the element with markup. | Can create new DOM structures. |
| `Element.insertAdjacentHTML()` | Inserts markup at a specified position. | Requires a trusted HTML value. |
| `Document.write()` / `writeln()` | Writes strings into the document parser stream. | Legacy API; should be removed when possible. |
| `Range.createContextualFragment()` | Parses a string into a DocumentFragment. | Can receive HTML from untrusted data. |
| `HTMLIFrameElement.srcdoc` | Sets the HTML document content for an iframe. | Requires separate content control and sandboxing. |
| `DOMParser.parseFromString(..., "text/html")` | Parses a string into an HTML document. | Must inspect how the application uses the parsed document. |

The list of sinks controlled by the browser and the level of Trusted Types support can vary across APIs and browsers. When auditing, check the documentation for target browsers and trace data paths entering the DOM parser.

### 3.1 Example of a Sink Receiving a String

```javascript
const input = getUntrustedMarkup();
const container = document.querySelector("#preview");

// The HTML parser is invoked at this sink.
container.innerHTML = input;
```

With Trusted Types enforcement, assigning a string directly can throw a `TypeError`:

```javascript
// When require-trusted-types-for 'script' is enforced,
// plain strings are rejected at HTML injection sinks.
container.innerHTML = input;
```

The application must pass the string through a controlled policy before calling the sink.

### 3.2 Not Every Sink Accepts TrustedHTML

`href`, `src`, and URL positions require validation by scheme/host; event handlers require eliminating string-based code creation; script-executing sinks may require `TrustedScript` or `TrustedScriptURL`. Do not use one HTML policy to authorize every type of sink.

## 4. Creating Policies and TrustedHTML

Policies are created via `trustedTypes.createPolicy()`. A policy declares functions that transform input data into the corresponding Trusted Types.

Minimal structural example:

```javascript
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return sanitizeRichText(input);
  }
});

const trustedHtml = htmlPolicy.createHTML(untrustedHtml);
container.innerHTML = trustedHtml;
```

In this example:

1. `createPolicy("app-html", ...)` registers a policy named `app-html`.
2. The application calls `htmlPolicy.createHTML()` with an untrusted string.
3. The `createHTML()` callback runs the sanitizer.
4. The API returns a `TrustedHTML` object.
5. The sink receives the TrustedHTML value instead of an arbitrary string.

`sanitizeRichText()` is an illustrative function, not built into the browser. In a real application, this function must call a maintained sanitizer library with an explicit configuration.

### 4.1 A Policy Is a Trust Boundary

Any code with access to a policy can ask the policy to create `TrustedHTML`. Therefore:

- Create policies in a central module rather than arbitrarily in every component.
- Grant permission to call the policy only to code that genuinely needs to render rich text.
- Do not expose a general-purpose `createHTML()` function to uncontrolled data.
- Review the sanitizer and allowlist configuration as part of the security boundary.
- Avoid creating multiple policies with different names that all return input verbatim.

The policy is the place requiring the most thorough review. Trusted Types enforcement only ensures the sink receives a value that went through a policy; it does not prove the policy callback did the right thing.

## 5. Using a Sanitizer Inside createHTML()

For rich-text content, use a mature, up-to-date HTML sanitizer library configured with an allowlist. Example with DOMPurify:

```javascript
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: [
        "p", "br", "strong", "em", "ul", "ol", "li", "a"
      ],
      ALLOWED_ATTR: ["href", "title"],
      ALLOW_DATA_ATTR: false,
      RETURN_TRUSTED_TYPE: false
    });
  }
});

function renderRichText(target, untrustedHtml) {
  target.innerHTML = htmlPolicy.createHTML(untrustedHtml);
}
```

Inside the policy callback, `RETURN_TRUSTED_TYPE: false` tells DOMPurify to return the sanitized string. The Trusted Types API then wraps the callback's return value into `TrustedHTML`. The tag/attribute configuration above is only an example; the product must define the exact set of markup it needs to support.

DOMPurify has default rules for handling dangerous URLs, yet the configuration must still be reviewed when changing the allowlist, especially for `href`, SVG, MathML, style, or extension features. Do not enable extra tags/attributes just to make rendered content look identical to the raw input.

### 5.1 Why Not Return the Input Verbatim?

The following policy is wrong:

```javascript
const unsafePolicy = trustedTypes.createPolicy("unsafe-html", {
  createHTML(input) {
    return input;
  }
});

container.innerHTML = unsafePolicy.createHTML(untrustedHtml);
```

The policy neither checks nor cleans the content. If CSP allows this policy, any string can become TrustedHTML and enter the sink. Enforcement then loses its protective value.

### 5.2 Encoding and Sanitization Have Different Roles

If only plain text is displayed, use `textContent`; there is no need to create TrustedHTML. If rich text must be preserved, a sanitizer produces permitted markup. TrustedHTML helps control the path carrying the sanitized result into the sink.

Do not use TrustedHTML as a long-term data storage format or a replacement for server-side HTML output encoding. It is a runtime type meant for browser-supported sinks.

## 6. Enabling Enforcement with Content Security Policy

Trusted Types is controlled through two commonly used CSP directives:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

The two directives have different responsibilities:

| Directive | Role |
| --- | --- |
| `require-trusted-types-for 'script'` | Requires supported sinks to use Trusted Types instead of accepting plain strings. |
| `trusted-types app-html` | Only allows creating a policy named `app-html`. |

If only `trusted-types app-html` is present without `require-trusted-types-for 'script'`, the application can create the allowed policy, but the browser does not yet require sinks to use Trusted Types.

If only `require-trusted-types-for 'script'` is present without allowing the necessary policy, code calling `trustedTypes.createPolicy("app-html", ...)` can be rejected by CSP. Therefore, both enforcement and policy names must be configured.

### 6.1 Allowing Multiple Controlled Policies

If the application has distinct modules, a set of names can be allowed:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html editor-html
```

Each policy must have a clear responsibility and be reviewed separately. Do not use wildcard names or expand the policy list merely to fix runtime errors without determining which module needs TrustedHTML creation privileges.

### 6.2 Blocking All Policies

The policy:

```http
Content-Security-Policy: trusted-types 'none'
```

disallows code from creating new Trusted Types policies under that directive. If `require-trusted-types-for 'script'` is also enabled, sinks requiring Trusted Types will have no custom policy to convert strings; the application should use safe APIs like `textContent` or redesign its HTML flows.

## 7. Default Policy and Migrating Legacy Applications

A large application may have hundreds of places assigning strings to `innerHTML`. Fixing them all at once can take time. Trusted Types supports a special policy named `default`.

When enforcement is active and a sink receives a plain string, the browser can invoke the default policy's callback to convert the string into the appropriate type. Example:

```javascript
const defaultPolicy = trustedTypes.createPolicy("default", {
  createHTML(input) {
    console.warn("Legacy HTML sink needs review");
    return DOMPurify.sanitize(input, {
      RETURN_TRUSTED_TYPE: false
    });
  }
});
```

A default policy can help a legacy application keep functioning while migrating individual sinks to dedicated policies. However, it can also obscure unfixed code locations because every string entering a sink is converted automatically.

### 7.1 Using the Default Policy as a Transitional Step

A sensible migration plan:

1. Enable CSP Report-Only to collect sinks currently receiving strings.
2. Classify sinks: text display, rich text, internal templates, or data of unknown origin.
3. Replace text-display sinks with `textContent`/safe DOM APIs.
4. Create dedicated policies for rich text and use a sanitizer.
5. If needed, use a temporary default policy to reduce breakage during transition.
6. Log where the default policy is invoked and fix each call site.
7. Remove the default policy once necessary flows have moved to explicit policies or safe sinks.
8. Enable enforcement and monitor remaining errors.

Do not create a default policy that returns input verbatim. Without a safe sanitizer, do not use a default policy to automatically trust every string.

### 7.2 The Default Policy Is Not Exempt from CSP

The name `default` must still be allowed by CSP in the `trusted-types` directive. If the policy name is forbidden by CSP, policy creation will fail. Check actual response headers and Console errors during initialization.

## 8. TrustedHTML Does Not Protect Other Contexts

TrustedHTML applies only to HTML injection sinks controlled by Trusted Types. It does not validate all data the application receives.

| Location | Appropriate Mechanism |
| --- | --- |
| Text inside an element | `textContent` or HTML text output encoding. |
| Rich HTML | Allowlist sanitizer, then create `TrustedHTML`. |
| `href`/`src` | Parse URL, allowlist scheme/host, and assign appropriate property. |
| Event handler | Do not generate code from strings; use `addEventListener`. |
| JavaScript source | Avoid interpolation; use safe JSON/DOM data or dedicated script mechanisms. |
| Script URL | Validate URL and use `TrustedScriptURL` when required by sink/enforcement. |
| CSS value | Use CSSOM and property-specific allowlists. |

A `createHTML()` policy does not make a `javascript:` URL valid. If a sanitizer allows links, the sanitizer must have its own safe URL rules. When placing URLs into `href`, validation according to application policy is still needed.

## 9. Handling Browsers Without Trusted Types Support

Trusted Types support varies across browsers and versions. Applications must check target browsers, but must never skip sanitization simply because the API is absent.

Feature detection can be used:

```javascript
if (window.trustedTypes) {
  // Create policy and use TrustedHTML.
} else {
  // Still sanitize with the same library before using an HTML sink,
  // or prefer safe DOM APIs so no HTML sink is needed.
}
```

The fallback must preserve security controls. For example, if the browser does not support Trusted Types, the application still calls the sanitizer before assigning to `innerHTML`. If only text needs to be displayed, `textContent` works without Trusted Types.

Do not do this:

```javascript
// Unsafe: unsupported browsers use raw input.
const html = window.trustedTypes
  ? policy.createHTML(input)
  : input;
```

This code skips sanitization in unsupported browsers. Instead, sanitization must be an independent step; Trusted Types only adds enforcement in supported browsers.

## 10. Integration Example with a Safe Fallback

The following example assumes DOMPurify has been loaded from a trusted source and is an up-to-date version:

```javascript
const sanitize = input => DOMPurify.sanitize(input, {
  ALLOWED_TAGS: ["p", "br", "strong", "em", "ul", "ol", "li", "a"],
  ALLOWED_ATTR: ["href", "title"],
  ALLOW_DATA_ATTR: false,
  RETURN_TRUSTED_TYPE: false
});

const htmlPolicy = window.trustedTypes
  ? window.trustedTypes.createPolicy("app-html", {
      createHTML(input) {
        return sanitize(input);
      }
    })
  : null;

function renderComment(target, untrustedComment) {
  if (htmlPolicy) {
    target.innerHTML = htmlPolicy.createHTML(untrustedComment);
  } else {
    // Browsers without Trusted Types still receive sanitized content.
    target.innerHTML = sanitize(untrustedComment);
  }
}
```

Choose a consistent design across the application so you do not unnecessarily sanitize twice. The policy and the fallback must use the same allowlist configuration.

## 11. Testing TrustedHTML in the Browser

Perform this in a development environment you control, using mock data.

### 11.1 Checking API Availability

Open DevTools Console:

```javascript
console.log("Trusted Types supported:", Boolean(window.trustedTypes));
```

If the API is absent, still test the sanitizer and safe DOM APIs. Do not use the feature detection result as an excuse to skip HTML handling.

### 11.2 Checking Enforcement

Serve a response with CSP:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Then try:

```javascript
const target = document.querySelector("#preview");
target.innerHTML = "<p>plain string</p>";
```

In a browser supporting enforcement, assigning a plain string to a protected sink must be rejected, usually with a `TypeError`, if no default policy handles it.

### 11.3 Checking the Policy

```javascript
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const safe = policy.createHTML("<p>Paragraph</p>");
document.querySelector("#preview").innerHTML = safe;
```

The expected result is that allowlisted markup is preserved and the sink accepts `TrustedHTML`. Try adding content with event handlers or disallowed URL schemes; the sanitizer must strip the dangerous parts according to configuration.

### 11.4 Checking CSP Policy Names

If the Console reports that a policy cannot be created, check:

- Does the `Content-Security-Policy` header include the `trusted-types` directive?
- Is the name `app-html` in the allowed list?
- Is there a duplicate policy name or code initializing the policy multiple times?
- Does the response have multiple CSP headers applied simultaneously?
- Is a reverse proxy or CDN overwriting or appending another CSP policy?

### 11.5 Checking the Default Policy

During migration, log each invocation of the default policy and trace it back to its call site. The goal is to steadily reduce the call count, not turn logs into an automatic allowlist. Once call sites are fixed, remove the default policy and confirm the remaining sinks use dedicated policies or safe APIs.

## 12. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking TrustedHTML sanitizes automatically | Dangerous strings can still be accepted by a policy. | Call a mature sanitizer inside `createHTML()`. |
| Policy returning input verbatim | Any string can be granted a trusted label. | Do not create passthrough policies for untrusted data. |
| Allowing too many policy names | Many modules can create hard-to-audit TrustedHTML paths. | Allowlist the minimal set of policy names via CSP. |
| Declaring only `trusted-types` | Policy names are restricted, but sinks may not be enforced. | Add `require-trusted-types-for 'script'` when ready. |
| Enabling enforcement without allowing the needed policy | `createPolicy()` fails and rendering breaks. | Synchronize CSP policy names with the code. |
| Leaving a default policy forever | Masks sinks that have not been refactored. | Use temporarily, log call sites, and remove after migration. |
| Unsupported browsers falling back to raw strings | Sanitization layer is lost in those browsers. | Run the sanitizer independently of Trusted Types. |
| Using TrustedHTML for URLs or scripts | Wrong data type and wrong security boundary. | Use appropriate validation / TrustedScript / TrustedScriptURL. |
| Trusting all HTML from the database | Content may have been stored earlier by an attacker. | Sanitize at the boundary entering the HTML sink. |
| Creating policies in many components | Hard to audit, prone to name collisions or config drift. | Centralize policies in a shared security module. |

## 13. Deployment Workflow in Existing Applications

1. **Inventory sinks:** locate `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, `srcdoc`, and HTML-parsing APIs.
2. **Trace sources:** determine whether data comes from forms, APIs, URLs, storage, postMessage, or databases.
3. **Classify needs:** switch plain text to `textContent`; rich text requires a sanitizer; remove sinks where HTML is unnecessary.
4. **Centralize policies:** create the `app-html` policy in a shared module and configure the sanitizer allowlist.
5. **Run Report-Only:** observe Trusted Types violations in supported browsers before enforcing.
6. **Fix call sites:** replace raw strings with safe APIs or `policy.createHTML()`.
7. **Enable enforcement:** serve `require-trusted-types-for 'script'` and allow only required policy names.
8. **Monitor and maintain:** inspect reports, update the sanitizer, and review whenever adding HTML rendering features.

### 13.1 CSP Report-Only

You can test the policy first:

```http
Content-Security-Policy-Report-Only: require-trusted-types-for 'script'; trusted-types app-html; report-uri /csp-report
```

Report-Only helps detect places passing strings into sinks without immediately blocking functionality. Check target browsers and the reporting endpoint; report data must be rate-limited and treated as untrusted input.

Once necessary violations are resolved, switch to enforcement:

```http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
```

Do not switch to enforcement just because the report count is low on a single page load. Test product flows, rarely visited pages, and rich-text editor features.

## 14. Security Checklist

- [ ] HTML injection sinks and data sources have been inventoried.
- [ ] Plain-text content uses `textContent` or safe DOM APIs.
- [ ] Only rich text that genuinely needs markup passes through a sanitizer.
- [ ] The `createHTML()` policy calls a maintained sanitizer with an allowlist.
- [ ] No policy returns input verbatim.
- [ ] CSP `trusted-types` allows only necessary policy names.
- [ ] CSP `require-trusted-types-for 'script'` is enabled after testing.
- [ ] Any default policy is strictly for migration and has a removal plan.
- [ ] Fallbacks for unsupported browsers still run the sanitizer.
- [ ] URLs, JavaScript, and CSS are handled per their respective contexts.
- [ ] Policies are created centrally and reviewed as security boundaries.
- [ ] Enforcement, policy names, sinks, and the rich-text sanitizer have been tested.
- [ ] CSP reports do not store excessive sensitive data.

## 15. Self-Check Questions

1. How does `TrustedHTML` differ from a regular HTML string?
2. Why does TrustedHTML not by itself prove content has been sanitized?
3. What are the roles of `trustedTypes.createPolicy()` and `policy.createHTML()`?
4. How does `require-trusted-types-for 'script'` differ from the `trusted-types` directive?
5. Why does a policy returning input verbatim defeat the purpose of enforcement?
6. When should `textContent` be used instead of TrustedHTML?
7. How does a default policy assist migration, and why should it not be kept long-term?
8. If a browser does not support Trusted Types, which protective layers must the application maintain?
9. Why does TrustedHTML not replace URL validation or TrustedScriptURL?
10. What should be checked when `createPolicy()` is rejected by CSP?

## 16. Summary

`TrustedHTML` is a data type created by the Trusted Types API to mark HTML that has passed through a policy allowed by the application. When CSP enables `require-trusted-types-for 'script'`, supported HTML injection sinks can reject regular strings and require TrustedHTML. The `trusted-types` directive restricts which policy names are permitted to be created.

The protective value resides in the policy: `createHTML()` must call a maintained sanitizer with an appropriate allowlist and never return input verbatim. Use `textContent` for plain text, TrustedHTML for sanitized rich text, and dedicated mechanisms for URLs/scripts/CSS. A default policy can aid migration, yet it must be logged, narrowed, and removed. For browsers that do not yet support Trusted Types, sanitizers or safe DOM APIs must still run. Inventory source-to-sink flows, test with Report-Only, enable enforcement after fixing call sites, and verify actual behavior in the browser.
