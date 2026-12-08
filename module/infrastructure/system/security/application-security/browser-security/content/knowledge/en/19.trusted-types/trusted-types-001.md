# Trusted Types Principles: Creating a Safe Boundary for DOM Injection Sinks

## 1. What Problem Does Trusted Types Solve?

**Trusted Types** is a Web API that helps applications control how string data enters certain DOM APIs that can interpret data as HTML, JavaScript, or a script-loading URL. Its primary goal is to reduce DOM-based XSS caused by untrusted data reaching an **injection sink** such as innerHTML without appropriate checks.

An application might read content from the query string and insert it into the DOM:

~~~js
const message = new URLSearchParams(location.search).get("message") ?? "";
document.querySelector("#preview").innerHTML = message;
~~~

innerHTML instructs the browser to parse the string as HTML. If the data can be controlled by a user, the application has passed untrusted data into a sink capable of creating markup. Replace it with textContent if only plain text needs to be displayed:

~~~js
const message = new URLSearchParams(location.search).get("message") ?? "";
document.querySelector("#preview").textContent = message;
~~~

In a large application, finding and fixing every sink can be difficult. Trusted Types adds a runtime boundary: when CSP enforcement is enabled, certain sinks require a value of the appropriate Trusted Type rather than accepting arbitrary strings. The application must create that value through an explicitly defined **policy**.

Trusted Types does not sanitize strings on its own and does not automatically determine which data is trustworthy. The application's policy decides how to validate, filter, or produce accepted values.

This lesson belongs to the **Trusted Types** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module examines boundaries between the browser, origin, cookies, and web applications, including XSS/CSRF/clickjacking defenses using CSP, Trusted Types, security headers, and verifying real-world behavior. This lesson builds the foundation for understanding types, policies, enforcement, and the limitations of Trusted Types in a strategy against DOM XSS.

### Learning Objectives

After this lesson, learners can:

1. Explain injection sinks and why untrusted strings at a sink can cause DOM XSS.
2. Distinguish between TrustedHTML, TrustedScript, and TrustedScriptURL.
3. Explain the role of trustedTypes.createPolicy and functions that create trusted values.
4. Read the two CSP directives trusted-types and require-trusted-types-for.
5. Build an HTML policy with an appropriate sanitizer and avoid policies that return input verbatim.
6. Understand the default policy, the risks of overly broad policies, and how to use it during a transition phase.
7. Plan how to locate sinks, fix data flows, and gradually enable enforcement.
8. State the limitations of Trusted Types regarding XSS, unsupported browsers, and out-of-scope contexts.

## 2. From Strings to Injection Sinks

In JavaScript, most data coming from APIs, URLs, storage, the DOM, or users is represented as a primitive string. A string by itself does not indicate whether the data is safe or dangerous. What matters is how the API receiving that string interprets it.

For example:

~~~js
const input = getUserProvidedText();

title.textContent = input;       // Creates a text node.
container.innerHTML = input;     // Parses as HTML.
script.src = input;              // Can select the script source.
~~~

The same variable input is used, yet the three sinks have different semantics:

- textContent treats the value as plain text.
- innerHTML treats the value as markup.
- script.src uses the value as the URL of a script.

Certain sensitive sinks are identified by the browser in the Trusted Types model. When enforcement is enabled, supported sinks can reject regular strings and require the corresponding Trusted Type.

### 2.1. Source, Transformation, and Sink

DOM XSS analysis usually starts with three parts:

| Component | Question to Answer | Examples |
| --- | --- | --- |
| Source | Who can control the data? | location.search, postMessage, API, storage. |
| Transformation | How does the application process the data? | Decode, string concatenation, JSON parse, sanitize. |
| Sink | How does the browser interpret the data? | HTML fragment, script, script URL. |

Trusted Types primarily helps control the **transformation → sink** boundary. It does not automatically detect all dangerous sources and does not prove that data originated from a trusted source.

### 2.2. Workflow Diagram

~~~mermaid
flowchart TD
    A["Data source"] --> B["Untrusted string"]
    B --> C["Application processing"]
    C --> D{"Passed through an appropriate policy?"}
    D -->| "No" | E["Plain string"]
    D -->| "Yes" | F["TrustedHTML / TrustedScript / TrustedScriptURL"]
    E --> G["Sink protected by enforcement"]
    F --> H["Sink checks type and accepts"]
    G --> I["TypeError / CSP violation"]
    H --> J["Browser continues processing according to sink semantics"]
~~~

When enforcement is active, plain strings are not automatically considered trusted. The sink requires the appropriate type; the policy is where the application explicitly creates that type.

## 3. The Three Main Trusted Types

Trusted Types defines three core value types:

| Type | Purpose | Context Examples |
| --- | --- | --- |
| TrustedHTML | Value allowed into certain HTML injection sinks | innerHTML, outerHTML, insertAdjacentHTML. |
| TrustedScript | Value allowed into certain JavaScript execution sinks | Certain APIs that evaluate strings as script. |
| TrustedScriptURL | URL allowed at certain script URL sinks | HTMLScriptElement.src. |

The name Trusted does not mean the browser has verified the content itself. It only indicates that the value was created through a policy allowed by the application. If a policy accepts every string, the trusted type does not make the data safe.

### 3.1. TrustedHTML

TrustedHTML represents HTML content that a policy has checked according to application rules. Certain HTML-parsing sinks can require TrustedHTML when enforcement is enabled.

Example sinks:

~~~js
target.innerHTML = trustedHtml;
target.outerHTML = trustedHtml;
target.insertAdjacentHTML("beforeend", trustedHtml);
~~~

The exact list of sinks depends on the browser and supported APIs. Do not infer that every API accepting HTML is already protected by Trusted Types; check the documentation and target browsers.

If the content is only plain text, use textContent to avoid needing TrustedHTML. Only create TrustedHTML when the product genuinely needs to render an allowed subset of markup.

### 3.2. TrustedScript

TrustedScript represents script source approved by a policy for certain string-executing sinks. APIs that generate or evaluate JavaScript from strings increase risk because data can become code.

The preferred design direction is to eliminate dynamic script generation:

~~~js
// Avoid turning data into source code.
setTimeout("refreshDashboard()", 1000);

// Use a callback already defined in code.
setTimeout(() => refreshDashboard(), 1000);
~~~

TrustedScript is not a reason to keep using eval or Function with data. If a legacy system truly requires dynamic script source, you must pinpoint the exact sink, code source, allowlist, and policy review; never create a policy that returns the input verbatim.

### 3.3. TrustedScriptURL

TrustedScriptURL represents a URL approved by a policy at certain sinks used to load scripts. It is a separate type because a script URL can determine which code the browser loads and executes.

Example:

~~~js
script.src = trustedScriptUrl;
~~~

A URL policy must inspect the parsed URL, origin, and path against an allowlist. Checking only whether a string starts with a prefix is easy to bypass; use a URL parser and compare structured components.

~~~js
const scriptUrlPolicy = trustedTypes.createPolicy("app-script-url", {
  createScriptURL(input) {
    const url = new URL(input, location.origin);

    if (
      url.origin !== location.origin ||
      !url.pathname.startsWith("/assets/")
    ) {
      throw new TypeError("Script URL is not allowed");
    }

    return url.href;
  }
});

const script = document.createElement("script");
script.src = scriptUrlPolicy.createScriptURL("/assets/charts.js");
document.head.append(script);
~~~

This example only allows same-origin scripts under the /assets/ path. In production, the server must avoid open redirects from allowlisted paths, and CSP script-src must still restrict script sources. TrustedScriptURL does not replace integrity checks, dependency management, or execution permission controls.

## 4. What Is a Policy?

A **Policy** is an object created by the application via trustedTypes.createPolicy(name, rules). A policy provides functions such as createHTML, createScript, and createScriptURL. Each function receives input data, performs validation/transformation, and returns a value for Trusted Types to stamp with the corresponding type.

Example structure:

~~~js
const policy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    // Validate and sanitize HTML content here.
    return sanitizeAllowedMarkup(input);
  }
});
~~~

Then:

~~~js
const safeMarkup = policy.createHTML(untrustedMarkup);
target.innerHTML = safeMarkup;
~~~

The policy name should reflect a specific purpose. An application might have one policy for rich-text editor HTML and another policy for script URLs. Do not create a single policy that accepts all kinds of data and is used across the entire application without a review boundary.

### 4.1. Policies Are Not Automatically Safe

Dangerous example:

~~~js
const unsafePolicy = trustedTypes.createPolicy("unsafe", {
  createHTML(input) {
    return input;
  }
});
~~~

This policy simply converts a regular string into TrustedHTML without any checks. If the input contains dangerous markup, the sink still receives that content. Enforcement is effectively bypassed because the application has granted trusted status to every input.

A policy must fulfill its intended purpose: sanitize, validate, allowlist, or accept only fixed data controlled by the application.

### 4.2. Keep Policies Centralized and Small

An easily reviewable design typically has:

- Policies created in a central security module.
- Clear policy names restricted by CSP.
- A small number of policies, each with a specific owner and purpose.
- No arbitrary TrustedHTML creation APIs exposed to every module.
- Unit/integration tests covering allowed and stripped content.
- Documentation of where policies are called and which sinks receive the results.

Do not let every component create its own policy without shared standards; doing so breaks centralized control.

## 5. Creating TrustedHTML with a Sanitizer

If an application needs to display user-generated rich text, it may need to allow a limited subset of HTML. In that case, a maintained sanitizer such as DOMPurify can clean the markup before the policy returns a result.

Example:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      RETURN_TRUSTED_TYPE: false
    });
  }
});

const userMarkup = getRichTextFromServer();
target.innerHTML = htmlPolicy.createHTML(userMarkup);
~~~

Here:

- DOMPurify filters markup according to the application's configuration.
- RETURN_TRUSTED_TYPE: false instructs the sanitizer to return a string inside the policy callback; the Trusted Types policy itself creates the TrustedHTML.
- The sink receives TrustedHTML instead of an arbitrary string.

The sanitizer configuration must fit the product. For instance, allowing basic formatting tags differs from allowing iframes, SVG, forms, styles, or URL attributes. Keep the sanitizer updated, test for mutation XSS, and avoid writing a custom regex-based sanitizer.

### 5.1. Do Not Sanitize and Then Corrupt the Result

After sanitizing, do not concatenate unchecked strings onto TrustedHTML or re-serialize it in a way that alters the markup. If content passes through multiple transformations, identify the final step before the sink and ensure the final output remains within the allowed markup set.

### 5.2. A Sanitizer Does Not Replace Authorization

A sanitizer decides which markup is allowed to be displayed. It does not verify that a user is authorized to view the data, does not check edit permissions on an article, and does not protect APIs. The backend must still verify authentication, authorization, and ownership.

## 6. Enabling Enforcement with CSP

Trusted Types integrates with CSP through two primary directives.

### 6.1. require-trusted-types-for

The directive:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'
~~~

requires certain browser-supported injection sinks to accept Trusted Types instead of plain strings. The word script in the directive is a CSP syntax token; it should not be interpreted as "every snippet of JavaScript is automatically inspected."

When enforcement applies, passing a plain string into a protected sink can throw a TypeError and generate a CSP violation. Exact behavior depends on the sink and browser support.

### 6.2. trusted-types

The directive:

~~~http
Content-Security-Policy: trusted-types app-html app-script-url
~~~

restricts the policy names that the page is allowed to create. In this example, only the app-html and app-script-url policies are allowed by the directive.

The two directives handle two separate tasks:

| Directive | Role |
| --- | --- |
| require-trusted-types-for 'script' | Enables type checking at supported sinks. |
| trusted-types app-html app-script-url | Restricts the policy names allowed to be created. |

They can be combined:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-html app-script-url
~~~

The policy name must match the name created by the application. If CSP allows different names or the code creates an unapproved policy name, the browser can reject policy creation.

### 6.3. Do Not Confuse trusted-types with script-src

trusted-types is not a list of script-loading hosts. script-src controls script origins and certain script execution mechanisms; trusted-types controls policy names; require-trusted-types-for applies type enforcement to supported sinks.

Both an appropriate CSP script-src and reviewed Trusted Types policies are needed. One directive does not replace the other.

## 7. Default Policy and Compatibility Risks

Trusted Types supports a special policy named **default**. When this policy exists and the browser encounters a plain string at an enforced sink, the browser can invoke the default policy to convert the string into the appropriate Trusted Type before proceeding.

This is useful when migrating a legacy application with many sinks, but it carries a risk: a default policy can silently accept every string if written too broadly.

### 7.1. A Default Policy Must Not Be a "Pass-Through" Sanitizer

Do not write a default policy that returns input verbatim for createHTML, createScript, or createScriptURL. Doing so turns enforcement into a nominal type conversion and leaves XSS paths intact.

If a default policy is needed during a migration phase:

- Use it to detect and log legacy sinks.
- Apply strict checks per sink type.
- Return a rejected outcome when verification is not possible.
- Do not log secrets or tokens contained in the input.
- Set a deadline to remove the default policy after fixing call sites.

A default policy that allows all strings can mislead a development team into thinking enforcement is safely enabled while every input is still being accepted.

### 7.2. Restrict Policy Names with CSP

If using a policy named default, the CSP trusted-types directive must allow the name default alongside other specific policies. Only add this name when the application genuinely needs it and its logic has been reviewed; do not enable a default policy as a blanket workaround for TypeError errors.

## 8. Trusted Types and DOMPurify

DOMPurify is an HTML sanitizer; Trusted Types is a type-enforcement mechanism at sinks. The two tools complement each other:

- DOMPurify decides which markup is kept.
- Trusted Types requires sinks to accept results from a defined policy.
- CSP restricts policy names and enables enforcement.

An application can wrap DOMPurify inside a createHTML policy as shown earlier. Consult the documentation for the DOMPurify version in use to pick the right Trusted Types option; in particular, avoid configuring the sanitizer to return TrustedHTML inside a callback that is expected to return a string to the policy.

Do not allow broad HTML just because a sanitizer is used. The allowlist configuration should match UI needs: typically disallowing scripts, event-handler attributes, executable URL schemes, and unnecessary markup.

## 9. Sinks and Protection Scope

Trusted Types does not cover every browser API. It protects a set of injection sinks defined in the platform specification and implemented per browser.

Some sink categories to inspect:

| Category | Representative Examples | Related Trusted Type |
| --- | --- | --- |
| HTML parsing | innerHTML, outerHTML, insertAdjacentHTML | TrustedHTML |
| Script execution | Certain APIs accepting source code as strings | TrustedScript |
| Script URL | script.src and supported script URL sinks | TrustedScriptURL |

The exact list varies by API/spec and browser. During reviews, consult the injection sinks table in current Trusted Types documentation for target browsers rather than generalizing from a single example.

### 9.1. Not Every URL Requires TrustedScriptURL

A navigation link such as anchor.href does not automatically become a TrustedScriptURL just because it is a URL. TrustedScriptURL is intended for sinks that use a URL to load scripts as defined in the Trusted Types model.

However, user-supplied URLs still require context-appropriate validation. An href can use an unwanted scheme or create an open redirect; that is a separate URL validation concern.

### 9.2. Not Every String Inserted into the DOM Is Blocked

textContent, the title attribute, and many data APIs that do not parse markup do not require TrustedHTML. The fact that they are not blocked by enforcement does not mean the data is safe for all purposes. If the same value is later passed to innerHTML or a script sink, it must be re-evaluated.

## 10. Trusted Types Is Neither a Sanitizer Nor a Sandbox

Three concepts must be distinguished:

1. **Trusted Types:** controls the type of data entering certain sinks.
2. **Sanitizer:** inspects and filters content according to an allow policy.
3. **Sandbox/isolation:** restricts execution privileges or the blast radius of code.

Trusted Types does not automatically turn input into safe HTML. A policy can produce TrustedHTML from dangerous data if the policy code allows it. Nor does it isolate scripts already running in the origin or prevent malicious scripts from accessing APIs the page is permitted to use.

If XSS has already executed within the application's origin, malicious code can read the DOM, call APIs, manipulate the session, or invoke policies exposed by the application. XSS must be prevented from source to sink, alongside CSP, sandboxed iframes, and backend authorization according to the threat model.

## 11. Relationship to CSP, Output Encoding, and Safe DOM APIs

Trusted Types is an additional layer in an XSS defense strategy:

| Control | Role | Limitations |
| --- | --- | --- |
| Context-aware output encoding | Keeps data as data in HTML/attribute/JS contexts | Requires the right context and serializer. |
| textContent / createElement | Avoids parsing data as HTML when only text/DOM nodes are needed | Does not address URLs or all sensitive attributes. |
| HTML sanitizer | Allows a filtered subset of markup | Configuring and updating the sanitizer is the application's responsibility. |
| Trusted Types | Blocks plain strings at supported sinks | Policies can be miswritten; not a sanitizer. |
| CSP script-src | Restricts script sources and execution mechanisms | Does not replace output handling or authorization. |
| Backend authorization | Controls what a user is permitted to do | Does not prevent the browser from parsing dangerous markup. |

Prioritize fixing code so HTML sinks are unnecessary. When rich text is required, sanitize; then use Trusted Types to force call sites through a reviewed policy.

## 12. Browser Support and Feature Detection

Trusted Types is a Web Platform API, yet support and enforcement levels are not uniform across all browsers/versions. An application must identify its target browsers, check support, and test policies before enabling broad enforcement.

Basic feature detection:

~~~js
if (window.trustedTypes) {
  // The browser provides the Trusted Types API.
  const policy = trustedTypes.createPolicy("app-html", {
    createHTML(input) {
      return DOMPurify.sanitize(input, {
        RETURN_TRUSTED_TYPE: false
      });
    }
  });
} else {
  // The fallback must still use a sanitizer and safe DOM APIs.
}
~~~

Feature detection only tells you the API is present. It does not prove CSP enforcement is enabled, that every sink is protected, or that the policy is configured properly.

For browsers that do not support Trusted Types, the application must still use safe DOM APIs, output encoding, sanitizers, and appropriate CSP. Never rely on older browsers ignoring enforcement as an excuse to accept unsafe input.

## 13. Roadmap for Introducing Trusted Types into a Running Application

Enabling enforcement immediately on a legacy application with many innerHTML call sites can break the UI. Transitioning in a controlled manner is recommended.

### Step 1 — Inventory Sinks

Locate APIs and flows that can pass data into HTML/script sinks:

- innerHTML, outerHTML, insertAdjacentHTML.
- document.write and parser APIs.
- eval, Function, and timers accepting strings.
- script.src and dynamic script loaders.
- Internal wrappers/helpers calling the APIs above.

Do not search solely by API name; an abstraction can hide an underlying sink.

### Step 2 — Trace Source-to-Sink

For each sink, determine whether data comes from URLs, APIs, storage, postMessage, user content, or static code. Evaluate existing transformations and whether the sink genuinely needs to parse HTML/scripts.

### Step 3 — Replace Sinks Where Possible

- Replace innerHTML used for displaying text with textContent.
- Use createElement, setAttribute for non-executable attributes, and addEventListener for behavior.
- Replace timer strings with callbacks.
- Remove eval/Function where possible.
- Use a URL allowlist for script loaders.

### Step 4 — Create Small, Reviewed Policies

Only create policies for actual requirements. HTML policies need a sanitizer; script URL policies need a strict allowlist; avoid generic policies that accept any string.

### Step 5 — Observe in Report-Only

Deploy CSP Report-Only with appropriate Trusted Types directives in test environments or supported browsers. Collect violations and fix legitimate call sites. Report-Only helps observe; it does not yet enforce sink rejection under that policy.

### Step 6 — Enforce in Staging

Enable Content-Security-Policy with require-trusted-types-for 'script' and allowed trusted-types policy names. Exercise critical flows: login, forms, rich text, upload previews, editors, dashboards, and pages with script loaders.

### Step 7 — Roll Out and Monitor

Roll out by user cohort or application if infrastructure supports it. Monitor TypeErrors, CSP violations, UI defects, and browser reports. Have a policy rollback plan while keeping safe DOM handling in code.

## 14. Complete Example: Safe Rich Text with Trusted Types

Suppose a product has a description field allowing basic formatting such as paragraphs, lists, bold text, and links. The server receives rich text and stores it; the browser needs to display it.

Example CSP:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'; require-trusted-types-for 'script'; trusted-types app-html
~~~

JavaScript:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: [
        "p", "br", "strong", "em", "ul", "ol", "li", "a"
      ],
      ALLOWED_ATTR: ["href", "title"],
      RETURN_TRUSTED_TYPE: false
    });
  }
});

function renderDescription(container, untrustedDescription) {
  const trustedMarkup = htmlPolicy.createHTML(untrustedDescription);
  container.innerHTML = trustedMarkup;
}
~~~

Link URLs must be validated according to the sanitizer policy, disallowing executable schemes. If the application does not need markup, the simpler solution is textContent with no TrustedHTML created.

### 14.1. Why Both a Policy and Enforcement Are Required

- The policy defines how TrustedHTML is created.
- CSP restricts which policy names can be created.
- require-trusted-types-for enables type checks at supported sinks.
- innerHTML receives the value created by the policy.

If enforcement is omitted, other code can still pass plain strings into sinks. If the policy returns input verbatim, the policy does not produce safe content. If CSP does not restrict policy names, other modules can create unexpected policies. All three must work together.

## 15. Testing Policies and Sanitizers

A policy must be tested as a security component, not merely tested to check that createHTML returns an object.

Cases that should be verified:

- Valid markup is permitted according to UI requirements.
- Disallowed tags and attributes are stripped.
- URLs in href use only allowed schemes.
- Event handler attributes are removed.
- SVG/MathML content or special namespaces are handled according to policy.
- Malformed input and Unicode do not break the sanitizer or unexpectedly change semantics.
- Content containing strings resembling a closing script tag does not break HTML templates.
- Enforced sinks reject plain strings.
- Policy names not allowed by CSP are rejected.
- Unsupported browsers still use a safe fallback.

Do not write executable attack payloads to test production. Use test fixtures in a controlled environment and verify the resulting DOM.

## 16. Common Design Mistakes

1. **Policy returning input verbatim:** creates TrustedHTML without sanitizing.
2. **One policy for everything:** mixes HTML, scripts, and script URLs with overly broad rules.
3. **Unrestricted policy names:** missing CSP trusted-types allows unexpected new policies to be created.
4. **Enabling only require-trusted-types-for:** enforcement can break legacy code if not migrated; sinks and policies must be addressed.
5. **Creating an overly broad default policy:** automatically accepts every string and hides unfixed sinks.
6. **Using TrustedScript to legitimize eval:** continues generating dynamic code from input.
7. **Using TrustedScriptURL with only a prefix check:** URL parser, origin, path, and redirects are not adequately controlled.
8. **Configuring an overly broad sanitizer policy:** HTML may contain unnecessary tags, attributes, or URLs.
9. **Assuming every sink is protected:** Trusted Types applies only to a defined and supported set of sinks.
10. **Ignoring older browsers:** fallbacks without Trusted Types must still be safe.
11. **Confusing Trusted Types with CSP script-src:** the two mechanisms solve different problems.
12. **Assuming XSS is completely eliminated:** malicious scripts running in the same origin can still use DOM/APIs and exposed policies.

## 17. Lab A — Observing Sinks Blocked When Enforcement Is Enabled

On a local/staging page you control, create a simple page:

~~~html
<div id="output"></div>
<script src="/assets/tt-demo.js" defer></script>
~~~

Demo JavaScript:

~~~js
const value = "<strong>Trusted Types demo</strong>";
document.querySelector("#output").innerHTML = value;
~~~

Enable CSP on the response:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

On a browser supporting enforcement, observe the Console and DOM. The protected sink can reject the plain string and raise a TypeError/CSP violation.

**Objective:** verify that enforcement controls passing strings into sinks. Do not use real data or run trial deployments on production.

## 18. Lab B — Creating an HTML Policy with a Sanitizer

Include DOMPurify installed and served from a trusted source. Create the policy:

~~~js
const htmlPolicy = trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return DOMPurify.sanitize(input, {
      ALLOWED_TAGS: ["p", "strong", "em", "ul", "li"],
      ALLOWED_ATTR: [],
      RETURN_TRUSTED_TYPE: false
    });
  }
});
~~~

Then:

~~~js
const userContent = getTestContent();
document.querySelector("#output").innerHTML =
  htmlPolicy.createHTML(userContent);
~~~

Inspect the Elements tab to verify that only allowlisted markup remains. Test plain text strings, allowed formatting tags, and disallowed tags/attributes in test fixtures.

**Objective:** the policy grants TrustedHTML only after the sanitizer performs its work.

## 19. Lab C — Restricting Policy Names with CSP

Use the header:

~~~http
Content-Security-Policy: require-trusted-types-for 'script'; trusted-types app-html
~~~

In the Console, try creating a policy with an allowed name and a name not in the allowlist:

~~~js
trustedTypes.createPolicy("app-html", {
  createHTML(input) {
    return input;
  }
});
~~~

~~~js
trustedTypes.createPolicy("unapproved-policy", {
  createHTML(input) {
    return input;
  }
});
~~~

Note: the first policy example is only for observing name enforcement in a test environment; a callback that returns input verbatim is not a safe policy to use for real content. Observe the unapproved policy being rejected by CSP on a supported browser.

**Objective:** distinguish between allowing a policy name and a policy having safe logic.

## 20. Lab D — Migrating from Legacy Sinks to Safe APIs

Create a mock list of call sites in a demo application:

~~~js
function renderTitle(value) {
  document.querySelector("#title").innerHTML = value;
}

function renderPlainMessage(value) {
  document.querySelector("#message").textContent = value;
}

function scheduleRefresh() {
  setTimeout("refreshDashboard()", 1000);
}
~~~

Refactor:

~~~js
function renderTitle(value) {
  document.querySelector("#title").textContent = value;
}

function renderPlainMessage(value) {
  document.querySelector("#message").textContent = value;
}

function scheduleRefresh() {
  setTimeout(() => refreshDashboard(), 1000);
}
~~~

If renderTitle genuinely requires rich HTML, replace it with a tested sanitizer policy instead of textContent. Enable enforcement in staging and verify the remaining UI flows.

**Objective:** eliminate unnecessary sinks before creating new policies.

## 21. Trusted Types Review Checklist

- [ ] Identify target browsers and Trusted Types enforcement support.
- [ ] Inventory HTML, script, and script URL injection sinks.
- [ ] Trace sources and transformations to each sink.
- [ ] Replace sinks with textContent/createElement/callbacks when HTML or script parsing is unnecessary.
- [ ] Create TrustedHTML only when rendering markup is genuinely needed.
- [ ] Use a maintained sanitizer configured with the smallest necessary allowlist.
- [ ] Use RETURN_TRUSTED_TYPE appropriately when wrapping DOMPurify in a createHTML policy.
- [ ] Never create policies that return input verbatim.
- [ ] Separate policies by purpose: HTML, script, or script URL.
- [ ] Restrict policy names using CSP trusted-types.
- [ ] Enable require-trusted-types-for 'script' after migration and testing.
- [ ] Avoid broad default policies; if needed for migration, log usage and have a removal plan.
- [ ] For TrustedScriptURL, parse URLs and allowlist origin/path; control redirects.
- [ ] Keep CSP script-src, output encoding, and URL validation.
- [ ] Do not treat Trusted Types as a sanitizer, sandbox, or authorization control.
- [ ] Handle unsupported browsers with a fallback that remains safe.
- [ ] Test allowed content, stripped content, and rejected sinks.
- [ ] Monitor CSP reports, TypeErrors, and UI errors during rollout.
- [ ] Do not log sensitive data when recording violations.
- [ ] Review policy code as a critical security component.

## 22. Common Misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| “Trusted Types automatically sanitizes every string.” | **False** | The application's policy must validate or sanitize. |
| “TrustedHTML means the content is always safe.” | **False** | A policy can issue TrustedHTML for dangerous input. |
| “Simply creating a policy enables enforcement.” | **False** | CSP require-trusted-types-for 'script' is required to enforce at supported sinks. |
| “trusted-types and require-trusted-types-for are the same.” | **False** | One directive restricts policy names; the other enables type enforcement. |
| “TrustedScript is a safe way to use eval with input.” | **False** | Avoid generating JavaScript source from data. |
| “TrustedScriptURL only needs to check if a string starts with /assets/.” | **False** | Parse the URL, check origin/path, and control redirects. |
| “Every URL requires TrustedScriptURL.” | **False** | This type is for supported script URL sinks. |
| “Default policy is the best choice for every application.” | **False** | An overly broad policy can silently accept unsafe strings. |
| “Trusted Types blocks XSS already running in the origin.” | **False** | Malicious scripts can still manipulate the DOM/APIs and call exposed policies. |
| “CSP script-src replaces Trusted Types.” | **False** | They control different layers and complement each other. |
| “If a browser does not support Trusted Types, sinks do not matter.” | **False** | Safe DOM APIs, sanitizers, and output encoding remain mandatory. |
| “If TypeErrors disappear, the application is safe.” | **False** | A policy might be accepting all input; review the logic and DOM output. |

## 23. Summary

Trusted Types creates a data-type boundary at certain DOM injection sinks. When CSP enforcement is enabled, supported sinks can reject plain strings and require corresponding values such as TrustedHTML, TrustedScript, or TrustedScriptURL. Applications create those values through policies with specific names and logic.

Three principles to remember:

1. **Policies are responsible for content:** Trusted Types does not sanitize on its own. HTML policies need an appropriate sanitizer; script URL policies need parsing and a strict allowlist; avoid generating scripts from input.
2. **CSP enables and restricts enforcement:** require-trusted-types-for 'script' controls supported sinks; trusted-types restricts policy names. Combine with script-src and the overall CSP.
3. **Fix source-to-sink first, use policies for what is genuinely needed:** prefer textContent, createElement, and callbacks; only use TrustedHTML when markup must be rendered. Keep safe fallbacks for unsupported browsers and remember Trusted Types does not stop malicious code already running in the origin.

When reviewing a sink, ask: **where does the data come from, how does the sink interpret it, can the sink be avoided, which policy creates the Trusted Type, what does the policy check, does CSP restrict that policy, and do target browsers enforce it?** Answering these questions clearly makes Trusted Types a meaningful control boundary in DOM XSS defense.
