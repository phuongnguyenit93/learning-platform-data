# Recovery page script policy

An account recovery page is where users can enter a new password, backup codes, or evidence to replace MFA and re-enroll passkeys. JavaScript running on the page can read much of the data the UI handles. Therefore, deciding to allow a script on this page is also deciding to grant that code partial access to the recovery process.

A script policy must answer three questions: which code actually needs to run, how the browser identifies authorized code, and what the application must still protect once code is authorized to run. Content Security Policy (CSP) assists with the second question; a low-script architecture addresses the first.

## 1. Specific risks of the recovery page

Consider a password reset page that loads the website's shared UI bundle. This bundle pulls in a tag manager, a session replay tool, and a support widget. The user types a new password into the form before submitting.

If a third-party script is unintentionally altered or has overly broad data-collection settings, that code can observe the input fields. Data does not even need to leave the browser through the official form before a script can read it.

Assets to protect include:

| Data or capability | Why it is sensitive |
| --- | --- |
| Recovery token being processed | May allow continuing a recovery transaction |
| New password and confirmation field | Authentication secret the user is about to use |
| Backup codes, verification codes | May be one-time proof to replace an authentication factor |
| Recovery eligibility check results | May disclose account status or verification progress |
| Form and submission target | Scripts can modify the UI to redirect the user to another action |
| Active recovery session | Code running in the page can send requests using the session within permitted scope |

HttpOnly cookies restrict JavaScript from directly reading cookie values, but do not stop all actions of a malicious script. Code running in the same page can still read input fields or send requests to which the browser attaches cookies.

Therefore, the recovery page should not be treated as a normal content page with a form added. It requires a dedicated set of dependencies and trust boundaries.

## 2. Start from functional requirements

Before writing a CSP, identify which parts of the journey genuinely require JavaScript. A server-processed HTML form submitting via POST can handle many password reset cases without running scripts.

Conversely, passkey registration typically requires calling browser APIs, and some UIs need to show progress or exchange data without reloading the page. In those cases, restrict scripts to the specific functionality.

An architectural choice for the recovery page:

| Component | Recommended choice | Reason |
| --- | --- | --- |
| New password form submission | Prefer an HTML form or a small first-party script | Reduces the number of components exposed to the password |
| Replacement passkey registration | First-party code calling required APIs | Must be tied to a server-verified challenge and authorization |
| Detailed behavioral analytics | Exclude from pages containing secrets | Unnecessary for performing recovery |
| Session replay | Exclude from sensitive journeys | Avoids relying on per-field masking rules |
| Shared tag manager | Omit from recovery templates | Prevents an avenue for loading extra code outside the approved list |
| Support widget | Link users to a separate help page when appropriate | Limits external code participation in the form |
| UI libraries | Keep only what is actually used | Reduces dependencies and unnecessary code |

These are design decisions for the lesson's scenario, not a rule that every UI must share the exact same structure. If external services must be used, explicitly define what data they access, who is accountable, and fallback behavior when the service is unavailable.

A file loaded from a same-origin path also needs clear provenance. Copying a third-party SDK into an assets folder does not automatically make that code more trustworthy.

## 3. CSP as the gate for code execution

CSP is sent by the server to the browser to restrict document capabilities, including loading and running scripts. It is a defense-in-depth layer; untrusted data must still be handled properly and HTML or JavaScript injection prevented. See [OWASP: Content Security Policy](https://cheatsheetseries.owasp.org/cheatsheets/Content_Security_Policy_Cheat_Sheet.html).

The policy should be sent via an HTTP response header immediately when serving the recovery document. Do not wait for JavaScript to boot and then attempt to enforce a policy on that same page.

### Page that does not need JavaScript

If the form is server-rendered and needs no scripts:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'none'; style-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'
~~~

This policy is an example for a simple page using first-party stylesheets and images and submitting forms to the same origin. Other resource needs must be specified explicitly rather than relaxing the whole policy.

### Page needing a first-party script

With a standard JavaScript bundle that does not dynamically load additional scripts, a nonce can be used:

~~~http
Content-Security-Policy: default-src 'none'; script-src 'nonce-{{NONCE}}'; script-src-attr 'none'; style-src 'self'; img-src 'self'; connect-src 'self'; form-action 'self'; base-uri 'none'; object-src 'none'; frame-ancestors 'none'; worker-src 'none'
~~~

`{{NONCE}}` is a placeholder the server must replace with a fresh random value for every HTML response. Do not send the literal placeholder and do not reuse a static string across all users.

Corresponding HTML:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Account recovery</title>
  <link rel="stylesheet" href="/assets/recovery-v1.css">
  <script nonce="{{NONCE}}" src="/assets/recovery-v1.js" defer></script>
</head>
<body>
  <main>
    <h1>Continue account recovery</h1>
    <p id="recovery-message" role="status"></p>
    <button id="show-help" type="button">View instructions</button>
  </main>
</body>
</html>
~~~

The header and nonce attribute must use the same value for a given response. Templates must only add the nonce to script tags intentionally emitted by the application; do not scan rendered HTML and attach the nonce to every script tag found, as injected code could also be authorized.

A nonce is an execution-authorization token within the document, not a user verification token, anti-CSRF secret, or proof that the file's contents passed integrity verification. MDN's CSP implementation guide explains how to use nonces and hashes to identify permitted scripts. See [MDN: CSP implementation](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/CSP).

### Role of the directives in the example

| Directive | Role in the sample page |
| --- | --- |
| default-src 'none' | Default deny for resource fetch types using this fallback |
| script-src 'nonce-...' | Allows scripts carrying a matching nonce |
| script-src-attr 'none' | Blocks code in event attributes such as onclick |
| connect-src 'self' | Restricts connections governed by this directive to the same origin |
| form-action 'self' | Restricts form submission targets |
| base-uri 'none' | Blocks using the base element to alter relative URL resolution |
| object-src 'none' | Blocks object and embed style content |
| frame-ancestors 'none' | Prevents the document from being embedded by a parent page |
| worker-src 'none' | Blocks creating new workers via mechanisms within the directive's scope |

Not every directive falls back to default-src. In particular, form-action and frame-ancestors must be declared explicitly when enforcing those restrictions. The [MDN: Content-Security-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy) documentation describes directive groups and fallbacks.

Resource-loading restrictions do not equal business authorization. `connect-src 'self'` does not distinguish a recovery endpoint from an admin endpoint on the same origin; the server must still verify authorization on every request.

## 4. Managing nonces and the trust chain

### Generating nonces on the server

Java example generating a 128-bit random value encoded in Base64:

~~~java
import java.security.SecureRandom;
import java.util.Base64;

public final class RecoveryNonce {
    private static final SecureRandom RANDOM = new SecureRandom();

    private RecoveryNonce() {
    }

    public static String create() {
        byte[] bytes = new byte[16];
        RANDOM.nextBytes(bytes);
        return Base64.getEncoder().encodeToString(bytes);
    }
}
~~~

The application calls the method once per HTML response, keeping the value scoped to that response to populate both the CSP and template. Do not generate two independent nonces for the header and script tags.

Do not derive nonces from timestamps, account IDs, query parameters, or browser-supplied values. Also do not use the CSP nonce as a recovery code.

HTML containing a nonce must be served so caching layers do not replay the same nonced document across multiple responses unintentionally. Recovery pages typically also need policies against caching sensitive responses; caching versioned static files is a separate decision.

### Do not enable strict-dynamic by habit

`'strict-dynamic'` allows trust from a root script carrying a nonce or hash to propagate to scripts it loads via CSP-defined mechanisms. On supporting browsers, source expressions like 'self' and host allowlists in script-src are ignored when this mechanism is active. See [MDN: script-src and strict-dynamic](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/script-src#strict-dynamic).

This is useful for applications with a controlled code loader, but makes selecting root scripts especially critical. Granting a nonce to a tag manager and letting it load arbitrary code defeats the goal of restricting recovery page code.

The example in this article intentionally uses a standard bundle and does not add strict-dynamic. If the architecture requires a dynamic loader, both the URL sources used by the loader and the code eligible to be loaded downstream must be determined. Never let URL parameters or user content dictate script paths.

### What do hashes and SRI solve?

Hashes in CSP are another way to allow script blocks or files whose contents match a declared digest. When contents change, the corresponding value must also change. Choose the mechanism suited to how HTML is generated and code is bundled; do not replace a nonce with a placeholder hash.

Subresource Integrity (SRI) lets the browser compare resource contents against a specified integrity value; cross-origin resources also need to satisfy relevant CORS conditions. SRI does not limit the privileges of code once it is accepted for execution. See [MDN: Subresource Integrity](https://developer.mozilla.org/en-US/docs/Web/Security/Defenses/Subresource_Integrity).

A malicious file that happens to match the configured hash is still an allowed file. Thus, CSP and SRI do not replace dependency selection, version management, and release pipeline protection.

## 5. Writing JavaScript so data does not become code

Pages with CSP still need to avoid sinks that turn untrusted data into HTML or JavaScript.

For example, the application wants to display instructions taken from configuration:

~~~javascript
(() => {
  const button = document.getElementById("show-help");
  const message = document.getElementById("recovery-message");

  if (!button || !message) {
    return;
  }

  button.addEventListener("click", () => {
    message.textContent =
      "Continue only if you requested to recover this account.";
  });
})();
~~~

This snippet uses addEventListener instead of an onclick attribute, and textContent instead of string concatenation into innerHTML. It does not require enabling unsafe-inline to work with the illustrated policy.

Practical choices for recovery code:

- Handle state with explicit data structures and conditional branches; do not use eval or Function to interpret data.
- Do not interpolate tokens, account names, or error messages into a JavaScript block inside a template.
- If JSON data from the server is needed, use safe serialization and context-appropriate embedding provided by the framework.
- Use predefined UI messages rather than inserting raw error HTML from APIs into the DOM.
- Do not obtain script loading URLs from query strings, fragments, or user-controlled values.
- Do not store recovery tokens in global variables shared across multiple SDKs.
- Do not include passwords, backup codes, or recovery tokens in analytics events or client-side logs.

Placing a token inside a closure reduces accidental access via global variables, but does not isolate it from malicious script already executing in the same page. That script can still observe the DOM or influence UI behavior.

### Trusted Types as an additional layer

In supporting browsers, `require-trusted-types-for 'script'` requires certain injection-sensitive sinks to accept Trusted Types objects rather than plain strings. The `trusted-types` directive controls which policy names may be created. See [MDN: require-trusted-types-for](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/require-trusted-types-for) and [MDN: trusted-types](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/trusted-types).

Do not create a default policy that blindly returns every input string untouched just to silence errors. Such a policy can legitimize unsafely handled data. Adoption also needs to align with libraries and browsers the product supports; baseline CSP and safe DOM handling remain essential.

## 6. Observing violations without leaking recovery data

Content-Security-Policy-Report-Only can be used to observe a proposed policy before enforcing it. This header does not block violations against the observed policy. If an enforced CSP is present concurrently, that policy still takes effect independently. See [MDN: Content-Security-Policy-Report-Only](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy-Report-Only).

Example reporting channel configuration for an observed policy:

~~~http
Reporting-Endpoints: recovery-csp="https://accounts.example.com/security/csp-report"
Content-Security-Policy-Report-Only: default-src 'none'; script-src 'nonce-{{NONCE}}'; object-src 'none'; base-uri 'none'; report-to recovery-csp
~~~

This is only an abbreviated observation policy example. It does not replace the full enforced policy shown earlier, and report delivery depends on browser support.

Violation reports are also data that must be controlled. They may contain the document URL, blocked source, or other information related to the recovery journey. When a URL still carries a token, forwarding raw reports to an external provider can create another data exposure path.

The ingestion design should:

1. Prefer a system-controlled endpoint for sensitive journeys.
2. Strip secrets from URLs and data before storing or forwarding.
3. Do not enable script-sample collection automatically if it risks capturing sensitive data.
4. Limit payload size, rate, retention period, and read access.
5. Treat reports as untrusted data, not commands to automatically modify CSP.

If reports show an unfamiliar domain, first investigate why that request occurred. Do not blindly add domains to the allowlist just to make alert dashboards cleaner.

## 7. Handling blocked or failed script loads

The recovery page must have clear behavior when JavaScript does not run. This can happen due to network errors, CSP resource blocking, or incompatibility with the user's environment.

For operations not requiring JavaScript, a server-processed form can be retained. For operations requiring browser APIs, such as passkey registration, the UI should explain that it cannot proceed yet and guide the user toward other recovery methods offered by the system.

Do not handle incidents by widening script-src to '*' or adding unsafe-inline or unsafe-eval across the entire journey. Do not weaken MFA verification requirements just because UI scripts were blocked.

An appropriate message might be:

> Unable to load a required component to continue. You can try again or choose another available recovery option.

Messages should not include tokens, full URLs, stack traces, or secrets held by the browser.

If the page uses nonces, mismatches between the header and HTML must be fixed at the server or distribution layer. Users should never be instructed to disable browser protections to proceed.

## 8. Limitations to keep in the security model

CSP reduces the chance of unauthorized code running, but does not prove that authorized code is safe.

| Common assumption | Practical limitation |
| --- | --- |
| Loading only same-origin scripts is enough | A same-origin script can have bugs, be replaced, or pull in inappropriate dependencies |
| Having a nonce means scripts load only from internal paths | A nonce is an authorization mechanism; templates must still fix src as designed |
| connect-src blocks all data exfiltration | The directive governs a specific set of connections, not every navigation behavior or leak channel |
| HttpOnly cookies make malicious scripts harmless | Scripts can still read input fields and send requests in the page context |
| worker-src 'none' deletes all existing workers | It is not a command to revoke a service worker already controlling the page |
| Browser enforcing CSP means APIs need no authorization | Every account change must still be verified independently by the server |
| Report-Only already protects users | Policies in observation mode do not enforce blocking |

If the main application has a large script footprint or a broadly scoped service worker, a dedicated recovery origin can help separate the trust surface. That separation must be designed alongside cookies, CORS, CSRF, and transaction handoffs; a new subdomain alone does not fulfill those requirements.

On the server side, single-use tokens, expiration, exact purpose, exact transaction, and required verification evidence must still be checked. Do not accept password changes, MFA removal, or passkey addition merely because the client sent a "verified" status.

A sound script policy for recovery pages starts by minimizing executable code, explicitly authorizing the remainder, and ensuring the server does not depend on JavaScript honesty to decide account privileges.
