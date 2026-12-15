# Recovery page framing

## 1. Framing alters the context the user sees

**Recovery page framing** is when an account recovery page is loaded inside another page, typically via an `iframe`. The outer page may belong to a legitimate support portal, or it may be controlled by an attacker.

The typical threat is **clickjacking**: the outer interface makes users believe they are clicking a harmless button, while the actual interaction affects the recovery page inside the frame. An attacker can overlay, shift, or obscure the frame to alter how the user perceives the action. The mechanism of deceiving user actions through UI layers is described in [RFC 7034, Introduction](https://www.rfc-editor.org/rfc/rfc7034.html#section-1).

Hypothetical example:

1. Lan has a limited recovery session after verifying with a valid method.
2. Lan opens a website promising to "check if the device is ready".
3. That website embeds the account service's authentication-factor replacement confirmation page.
4. A button on the website is positioned directly over the confirmation button inside the frame.
5. If server-side conditions are still satisfied, Lan's click could advance an action she does not properly understand.

This scenario **does not assume every recovery page can be attacked equally**. The embedded page still has to load, and the action still requires whatever evidence the server demands. If an endpoint requires an unexposed secret token, an attacker does not obtain that token merely by creating an `iframe`.

What needs to be protected is the clarity of the action: the user must see and understand the page requesting changes to account access.

## 2. Why the recovery flow needs protection both before and after verification

Recovery can start when the user is not yet signed in. Therefore, anti-framing policies cannot be applied only to pages behind a login filter.

In a hypothetical product, the following screens all belong to the boundary requiring protection:

| Screen | Risk when appearing in a misleading context |
| --- | --- |
| Entering an identifier to request recovery | Guided into submitting repeated requests or selecting the wrong account |
| Receiving a link or entering a recovery code | Misunderstanding which party is requesting the proof |
| Choosing an available verification method | Selecting a method contrary to user intent |
| Resetting the password | Performing a credential change inside a manipulated UI |
| Confirming MFA or passkey replacement | Approving a critical access-path change |
| Completion, expiration, or error message | Redirected into an untrusted next step |

The impacts in the table are considerations for design, not an assertion that a single click is enough to bypass the entire workflow.

In particular, resetting a password, disabling MFA, and registering a new passkey must be separate permissions under the recovery policy. Blocking framing helps protect the UI; it neither grants nor revokes those business permissions.

## 3. Default policy for pages without embedding needs

For a recovery flow that can open directly in its own tab, the simple choice is to forbid any page from embedding the recovery document.

Example HTTP response:

```http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY

<!doctype html>
<html lang="en">
  <head><title>Account recovery</title></head>
  <body>...</body>
</html>
```

`frame-ancestors 'none'` prevents the document from having any ancestor page containing it in a frame. `'self'` is another option when same-origin embedding is required. Refer to the meaning of values in [MDN: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

This is an example of the **anti-framing configuration portion**, not the application's entire CSP policy. If the product already has directives controlling scripts, styles, or connections, keep them when adding this policy.

The header must be placed on the **recovery page response**. Placing a policy on an external website and expecting a malicious website to follow suit does not protect the inner document.

This policy still allows users to open the recovery page directly at the top level of a tab. Thus, users following an email link into a separate tab are not blocked just because embedding is disallowed.

## 4. Distinguishing frame-ancestors from frame-src and default-src

The directive names look similar but control two opposite directions:

| Directive | Question the directive answers | Directly determines who may embed the recovery page? |
| --- | --- | --- |
| `frame-ancestors` | Which pages may act as ancestors containing the current document? | Yes |
| `frame-src` | Where may the current document load child frames from? | No |
| `default-src` | What is the default source for resource-loading directives that have a fallback? | Does not replace `frame-ancestors` |

Example:

```http
Content-Security-Policy: frame-src 'none'
```

The configuration above prevents the protected page from loading child frames. It does not by itself forbid another website from putting that page inside a frame. This control direction is explained in [MDN: frame-src](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-src).

Two implementation details easy to overlook:

- `frame-ancestors` does not inherit a fallback value from `default-src`.
- `frame-ancestors` placed in a `meta` tag has no effect under CSP rules.

Therefore, `default-src 'none'` or a `meta` tag saying "CSP" does not prove a page has an anti-framing policy. Both rules are stated at [MDN: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

## 5. Role of X-Frame-Options

`X-Frame-Options` is an anti-framing header used alongside appropriate compatible policies.

| Value | Design meaning |
| --- | --- |
| `DENY` | Disallows embedding the document |
| `SAMEORIGIN` | Restricts embedding to the same origin |
| `ALLOW-FROM ...` | Obsolete syntax; do not use as the basis for new configurations |

Do not set `X-Frame-Options` via a `meta` tag, and do not construct a list of origins by concatenating arbitrary values into the header. See [MDN: X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options).

For the disallow-embedding example, the configuration pair shares the same intent:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

Under current CSP processing rules, an enforced `frame-ancestors` policy obsoletes `X-Frame-Options` processing. This relationship is specified in [CSP Level 3](https://www.w3.org/TR/CSP3/#frame-ancestors-and-frame-options).

Therefore, do not design two headers that intentionally contradict each other and rely on one value expected to "win" across all browsers. For instance, allowing an external partner to embed via CSP while simultaneously sending `SAMEORIGIN` can create inconsistent behavior in environments that understand only part of the policy.

If compatibility with a specific set of browsers is needed, product policy must explicitly define the required support capabilities. Do not infer current compatibility from a historical browser table.

## 6. Embedding exceptions must match the trust boundary

An organization might want to place the recovery UI inside an internal support portal. Before allowing this, clarify whether that benefit justifies accepting the support portal as a party controlling the display context.

Example allowing only the same origin:

```http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
```

If the page is at `https://accounts.example.com`, this origin differs from `https://support.example.com`. Sharing an organization's domain name does not automatically mean same origin.

Example CSP with an explicitly specified exception:

```http
Content-Security-Policy: frame-ancestors https://support.example.com
```

This is a syntax illustration, not a recommendation to open exceptions for all systems. In this design, the support portal owner must take responsibility for content that may appear around the frame, third-party scripts, and the possibility that part of the portal is compromised.

With nested frames, every ancestor must match the policy. An allowed intermediate page does not make a disallowed ancestor valid. The mechanism for checking the entire ancestor chain is described in [MDN: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors).

```mermaid
flowchart TD
    A["External website"] --> B["Allowed support portal"]
    B --> C["Recovery page"]
    C --> D["Check all ancestors"]
    D --> E["Disallowed ancestor present: block embedding"]
```

If there is no clear business need, opening the recovery page in a separate tab reduces the number of parties inside the trust boundary. Avoid using broad wildcards just for a quick fix to an integration error.

## 7. The policy must accompany the document actually displayed

A flow often has multiple routes and multiple components returning HTML. For example:

```text
/recovery/start
/recovery/open
/recovery/verify
/recovery/new-password
/recovery/replace-authenticator
/recovery/complete
/recovery/error
```

In the reference design, every sensitive document in this group receives an appropriate anti-framing policy, including documents returned when a token is missing or a session has expired.

Three places need to be distinguished:

1. The application generating HTML.
2. The reverse proxy or CDN forwarding the response.
3. The browser receiving the final response.

Declaring it correctly in the application is not enough if a downstream layer strips the header or serves a different HTML version. For gateway-generated error pages, the application middleware may never have executed.

Redirects also do not turn one response's policy into a global configuration for every destination page. The page actually displayed must receive its own policy; do not attach headers only at the link-opening endpoint and omit the final form.

If CSP is being emitted by multiple layers, they must be managed as an owned configuration. Having multiple enforced policies is not a way for one layer to arbitrarily relax permissions forbidden by another layer. CSP describes the combined effect of multiple policies in the [Effect of multiple policies section](https://www.w3.org/TR/CSP3/#multiple-policies).

This section describes how a product organizes deployment; it does not require infrastructure changes outside the scope of the lesson.

## 8. Report-only mode and JavaScript do not replace an enforced policy

Two headers have different purposes:

```http
Content-Security-Policy: frame-ancestors 'none'
```

```http
Content-Security-Policy-Report-Only: frame-ancestors 'none'
```

The second header is not a blocking barrier. Report-only mode is for observation rather than policy enforcement, per [CSP Level 3, Policy Delivery](https://www.w3.org/TR/CSP3/#csp-report-only-header).

If a recovery flow must be forbidden from embedding, emitting only a report-only configuration must not be treated as meeting that requirement. Receiving reports also depends on reporting configuration and the browser environment.

A JavaScript snippet like "if inside an iframe, change `window.top.location`" should not be the primary defense either. It depends on script execution and navigation conditions at that moment. OWASP analyzes the limitations of frame-breaking scripts in the [Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html#best-for-now-legacy-browser-frame-breaking-script).

A UI notice may be used to explain the requirement to open a separate tab when appropriate. However, an explanatory UX does not replace server-provided headers.

## 9. SameSite, CSRF, and authorization protect other layers

Anti-framing should stand alongside other controls, each with its own responsibility.

| Control | Role in the recovery flow |
| --- | --- |
| `frame-ancestors` | Restricts contexts allowed to embed the page |
| `SameSite` cookies | Controls cookie transmission by site context |
| CSRF protection | Validates state-changing requests |
| Recovery token | Proves possession of a secret for the issued purpose |
| Server-side authorization | Restricts actions the recovery record or session is allowed to perform |
| Additional verification | Meets the evidence level required for sensitive actions |

A `SameSite` cookie is not an anti-embedding policy. A same-site but cross-origin page may still be an untrusted context. In addition, a step using a URL token may not depend on standard login cookies. See the limitations of SameSite in [OWASP: Defending with SameSite Cookies](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html#defending-with-samesite-cookies).

A valid CSRF token present inside the embedded page itself does not guarantee the user understands what they are clicking. Thus, in the lesson's example, the server still needs CSRF and authorization, while the browser receives an anti-framing policy to reduce the chance of the real UI being placed in a confusing presentation layer.

Similarly, `frame-ancestors` cannot be replaced by disabling CORS. Configuring whether cross-origin scripts can read responses and deciding whether a document can be displayed in a frame are two different problems.

## 10. Designing the UX when embedding is disallowed

Suppose a support portal previously displayed the entire recovery form inside an iframe. When switching to a no-embedding policy, the design can change to:

1. The support portal only displays instructions and a link to the official account domain.
2. The user actively opens the recovery page in a separate tab.
3. New passwords, recovery codes, and verification evidence are entered only on the account page.
4. The support portal does not ask the user to send back the raw URL containing the token.
5. Upon completion, the user receives an appropriate notice in the recovery flow; the support portal does not need to receive secrets to render status.

This is the product approach recommended by the lesson. It lets the account page directly present the impact of the action, such as:

> You are replacing the authentication method for this account. Continue only if you requested this.

Notices must correspond to the exact action and the record's evidence level. Do not use a generic confirmation button to implicitly authorize password reset, MFA removal, and new passkey registration all at once.

Do not automatically disable framing protection just because users use an in-app browser in an email client or a webview. First distinguish environments opening a standalone page from cases where the document is genuinely being embedded.

## 11. Limitations to understand accurately

Anti-framing policies prevent one type of document arrangement in browsers that support the policy. They do not prove a website in a separate tab is trustworthy and do not fix identity verification flaws.

Situations that still require separate controls include:

- A spoofed website rendering a UI mimicking the recovery page.
- A leaked token used directly in a separate tab.
- Malicious script executing within the account origin itself.
- A server-side endpoint accepting actions exceeding the recovery session's privileges.
- Interaction-confusion tricks in a top-level window rather than an iframe.

For flows involving lost passwords, MFA, passkeys, or authenticator devices, the consistent approach is to ensure sensitive pages carry an explicit embedding policy while keeping all requirements for evidence, tokens, privilege limits, and sessions intact. The UI helps the user understand the action; the server decides whether that action is permitted to execute.
