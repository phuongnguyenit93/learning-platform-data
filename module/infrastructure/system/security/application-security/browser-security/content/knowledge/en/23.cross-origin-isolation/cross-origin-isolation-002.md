# COOP (Cross-Origin-Opener-Policy)

> **Chapter:** Cross-origin isolation  
> **Lesson:** COOP — isolating browsing contexts and controlling opener relationships between windows  
> **Module scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and empirical behavior verification.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the purpose of **Cross-Origin-Opener-Policy (COOP)** and the concept of a browsing context group.
2. Describe how COOP separates top-level pages from incompatible openers and affects `window.opener`, `window.open()`, `WindowProxy`, and `postMessage`.
3. Distinguish between `unsafe-none`, `same-origin`, and `same-origin-allow-popups`.
4. Choose an appropriate policy for standard pages, applications with popups, OAuth, and payment flows.
5. Explain why COOP differs from Same-Origin Policy, CORS, COEP, CORP, and CSP.
6. Deploy `Cross-Origin-Opener-Policy-Report-Only` to observe behavior before enforcement.
7. Understand COOP's role in cross-origin isolation and the limitations of enabling COOP alone.
8. Verify opener behavior, popups, and `crossOriginIsolated` status on target browsers.

## 1. What Problem Does COOP Solve?

A web page can open a new window or tab via a link, `window.open()`, or a form target. The browser may maintain an **opener** relationship between the opening page and the newly opened page:

- The opening page holds a reference to the new window via the return value of `window.open()`.
- The opened page can access `window.opener`.
- Both sides can send messages via `postMessage`.
- Under the Same-Origin Policy, permission to read the DOM and sensitive properties still depends on origin.

The opener relationship can create risks when your page opens external content or is opened by an external page. An opened page can navigate the opener window in certain situations, creating a **reverse tabnabbing** attack. Additionally, multiple pages with different trust levels sharing a browsing context group can affect resource isolation and performance-sensitive APIs.

**Cross-Origin-Opener-Policy (COOP)** is an HTTP response header that allows a top-level document to instruct the browser to place it in an appropriate browsing context group, separating it from cross-origin pages with incompatible COOP policies.

COOP primarily controls **relationships between top-level browsing contexts and openers**. It is not a mechanism that grants DOM access in place of SOP, nor is it a rule allowing JavaScript to read cross-origin responses like CORS.

### 1.1. Example of the Opener Problem

Page A opens Page B:

```js
const popup = window.open('https://outside.example', '_blank');
```

Without appropriate opener-separation measures, Page B may hold a reference:

```js
window.opener
```

Page B cannot automatically read Page A's DOM if they are cross-origin, but it may have certain interaction capabilities via `WindowProxy`, including navigating the opener under browser-permitted conditions.

For links that open in a new tab, you can use:

```html
<a
  href="https://outside.example"
  target="_blank"
  rel="noopener noreferrer"
>
  Open external page
</a>
```

`noopener` prevents establishing an opener relationship for that navigation. `noreferrer` simultaneously suppresses sending the referrer and also implies `noopener` in modern behavior. This is a per-navigation measure; COOP is a response-level policy for the top-level document.

### 1.2. COOP Does Not Replace Same-Origin Policy

SOP restricts a document from accessing the DOM and data of a document from another origin. COOP determines which top-level documents can reside in the same browsing context group and retain an opener relationship.

Two pages can still be cross-origin even when opened from the same tab flow. Conversely, COOP can sever the opener relationship even when the primary goal is to prevent a cross-origin page from controlling the window.

## 2. Browsing Context Groups and Openers

### 2.1. What Is a Browsing Context?

A browsing context is the browser environment that displays a document, such as a tab, window, or iframe. A top-level browsing context can open auxiliary browsing contexts such as popups.

Browsing contexts can be linked through opener relationships and organized into a **browsing context group (BCG)**. A BCG can be understood as a group of contexts among which the browser maintains certain coordination relationships and references.

COOP can instruct the browser to switch a top-level document to a different BCG when its policy is incompatible with the document that opened it or with a related popup.

### 2.2. What Happens When a BCG Is Separated?

When the browser separates a page into a different BCG:

- The opener relationship between the two sides may be severed.
- `window.opener` in the new document may be `null`.
- The `WindowProxy` reference held by the opener may become inaccessible as before; its `closed` property may return `true` after separation.
- `postMessage` communication over the severed reference will no longer work through the legacy flow.
- Popup/OAuth operations relying on the opener may be affected.

Observable details can vary depending on how the window was opened, navigation steps, and the browser. Do not rely on a single return value from `window.open()` to determine whether COOP took effect; verify both sides and the business flow.

### 2.3. Relationship Diagram Before and After COOP

```mermaid
flowchart TD
    A["Page A: app.example"] -->|window.open| B["Popup B: vendor.example"]
    A --- C["Same browsing context group"]
    B --- C
    D["COOP: same-origin on A or B"] --> E["Browser evaluates policy compatibility"]
    E --> F["Separate browsing context group"]
    F --> G["Opener relationship severed"]
    G --> H["window.opener may be null"]
    G --> I["Old WindowProxy may report closed"]
```

Conceptual illustration. Specific outcomes depend on the COOP of both documents and how navigation occurs.

## 3. COOP Values

COOP is typically configured using one of the following three common values:

| Value | General behavior | Use case |
|---|---|---|
| `unsafe-none` | Default behavior; allows opener relationships per browser rules unless another policy requires separation | Compatibility with legacy pages and popup flows |
| `same-origin` | Shares BCG only with top-level documents that have a compatible policy and the same origin; separates from incompatible cross-origin openers | Applications wanting to isolate windows from cross-origin content |
| `same-origin-allow-popups` | Retains a compatibility exception for popups opened by a page with this policy, especially popups using `unsafe-none`; still isolates in other incompatible policy cases | Applications needing third-party OAuth/payment popups |

If a response does not send COOP, the default behavior is `unsafe-none`.

### 3.1. unsafe-none

This is the default when a page does not set COOP. The page can maintain opener relationships with other pages according to browser rules and the other side's policy.

Example:

```http
Cross-Origin-Opener-Policy: unsafe-none
```

Explicit declaration is usually unnecessary. Some legacy flows relying on popups, openers, and callbacks may need to retain default behavior, but the application should evaluate reverse tabnabbing and related risks.

### 3.2. same-origin

Example:

```http
Cross-Origin-Opener-Policy: same-origin
```

With this policy, the browser isolates the top-level document from browsing contexts with incompatible origins. If Page A opens cross-origin Page B and B is loaded with COOP `same-origin`, the browser may place B in a new BCG and sever the opener relationship.

This is the policy commonly used when an application wants to establish strict opener boundaries. However, it can break popup-based integrations, such as:

- OAuth popups sending results back to the opening page.
- Payment widgets opening an authentication page and invoking a callback via the opener.
- Third-party login pages needing `window.opener.postMessage()`.
- Legacy application flows tracking popups via `WindowProxy`.

Do not enable in production without testing popup and callback flows.

### 3.3. same-origin-allow-popups

Example:

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

This policy is a compatibility option when an application needs to retain certain relationships with cross-origin popups that have an `unsafe-none` policy. It allows pages that open popups such as OAuth providers to continue receiving opener-based callbacks in compatible cases.

It is not a way to allow all cross-origin pages to share a BCG. The popup can also declare a different policy and cause the browser to separate the group.

Use this policy when there is a clear popup requirement, the provider has been verified, and you understand that opener isolation differs from `same-origin`.

### 3.4. Comparing Choices

| Requirement | Direction to consider |
|---|---|
| Standard application page, not dependent on popup opener | `same-origin` |
| Page opening OAuth/payment popups needing callbacks via opener | `same-origin-allow-popups` if compatible with the provider |
| Legacy page depending on openers from multiple sources | Evaluate keeping `unsafe-none` during transition while fixing integration flows |
| Only needs to open external links without callbacks | Use `noopener` on links/`window.open`; COOP is still designed separately for the document |
| Needs cross-origin isolation for performance APIs | COOP `same-origin` combined with an appropriate COEP, then verify `crossOriginIsolated` |

## 4. COOP and Real-World Popup Flows

COOP issues are most visibly discovered when an application uses popups. These flows must be tested end-to-end because the opening page and the popup may be operated by different organizations.

### 4.1. OAuth Popups

A popup-based OAuth flow typically works as follows:

1. The application opens the identity provider's login window.
2. The user authenticates in the popup.
3. The provider redirects the popup to the application's callback URL.
4. The callback uses `window.opener.postMessage()` to send the result back to the initial page.
5. The initial page validates the message and completes login.

If COOP causes the popup and the opening page to be placed in separate BCGs, the opener reference may be severed. The callback can no longer send messages via `window.opener` as before.

Mitigation options:

- Use `same-origin-allow-popups` on the opening page if the provider and popup flow are compatible with this policy.
- Prefer redirect-based OAuth when a popup is not needed.
- Use a same-origin callback as the completion point, then transfer state via the server or a well-designed mechanism.
- Do not weaken the policy across the entire application just to fix one popup; consider isolating a dedicated route or origin for the integration flow if the architecture permits.

With OAuth, you must still validate `state`, PKCE, exact redirect URI, and verify results on the server. COOP does not replace login protocol protections.

### 4.2. Payment and Verification Widgets

A payment widget may open a popup to a bank or authentication provider page. If the SDK relies on the opener to report results, COOP can break that flow.

Before changing the policy:

- Read the provider's current integration guide.
- Determine whether the popup needs to call back to the parent via the opener.
- Check whether the popup sends its own COOP header.
- Verify whether the callback uses `postMessage` and validates origin/source.
- Test successful, failed, canceled, and timed-out payments.

Do not grant broader popup exceptions than necessary simply because a single test failed.

### 4.3. External Links and Reverse Tabnabbing

If a page merely opens an external website for the user to read, keeping the opener is usually unnecessary. Use `rel="noopener noreferrer"` on `target="_blank"` links or the `noopener` feature for `window.open()`.

COOP `same-origin` creates a boundary at the top-level document level and helps separate incompatible openers. `noopener` blocks the opener right at the opening point. Both mechanisms can complement each other.

## 5. Where Is COOP Configured?

COOP is sent via an **HTTP response header** of the top-level document:

```http
Cross-Origin-Opener-Policy: same-origin
```

COOP cannot be enabled via `<meta http-equiv>` tags in HTML. The header must be present on the actual response of the document to be protected.

### 5.1. Server Configuration

Node/Express example:

```js
app.use((req, res, next) => {
  res.setHeader('Cross-Origin-Opener-Policy', 'same-origin');
  next();
});
```

This is only an example for an application that can use `same-origin` on all routes. If some pages require OAuth popups or legacy integrations, configure per route and test the corresponding flows before deployment.

Nginx example:

```nginx
add_header Cross-Origin-Opener-Policy "same-origin" always;
```

Depending on the system, headers can also be added at a reverse proxy, ingress, or CDN. Inspect the final response in the browser because multiple layers can overwrite or duplicate headers.

### 5.2. Applies Only to Top-Level Documents

COOP is designed to control the browsing context group of top-level documents. Do not set the COOP header on an iframe response expecting it to isolate the frame in the same way. For embedded documents, consider `sandbox`, SOP, CSP, COEP, and related policies.

### 5.3. Routes to Check

Do not check only the homepage. Verify COOP on:

- Login pages and OAuth callbacks.
- Payment pages and provider callbacks.
- Pages opening popups or multi-window dashboards.
- Error pages, redirects, and landing pages.
- Routes served from a CDN or sub-application.
- Pages integrating third-party widgets.

Inconsistent policies across top-level responses can produce varying behaviors at different navigation steps.

## 6. COOP Report-Only and Violation Reporting

Before enforcing `same-origin`, you can observe its impact using:

```http
Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to="coop"
Reporting-Endpoints: coop="https://reports.example/coop"
```

In this example, the `coop` group is mapped to an endpoint via `Reporting-Endpoints`. The browser can send a report when it observes a situation where the proposed policy would require separating the browsing context group.

**Report-Only does not sever the opener relationship and does not perform BCG separation under that policy.** It helps detect popup flows that could be affected before switching to enforcement.

### 6.1. Combining Report-Only with an Enforced Policy

A response can retain the current COOP while adding an experimental policy:

```http
Cross-Origin-Opener-Policy: unsafe-none

Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to="coop"
Reporting-Endpoints: coop="https://reports.example/coop"
```

The enforced policy still determines actual behavior. The Report-Only policy logs situations that need evaluation if switching to `same-origin`.

### 6.2. Reading and Handling Reports

COOP reports are telemetry about opener/BCG relationships that may be affected. Depending on the browser, reports may contain information about:

- The applied policy and disposition.
- URL of the involved document.
- Values or attributes related to the opener.
- Navigation source and related context.
- Source location information if provided by the browser.

Do not assume all browsers send the same schema or that every report includes all fields. Check the format from target browsers and treat payloads as untrusted data.

The collector should:

- Accept POST over HTTPS only.
- Limit body size, batch size, and field lengths.
- Parse/validate JSON and schema before storing.
- Redact sensitive query strings, fragments, or identifiers when needed.
- Rate limit, deduplicate, and enforce retention periods.
- Render reports using text/auto-escaping to avoid Stored XSS in dashboards.

### 6.3. Reports Are Not Proof of a Successful Attack

A report may reflect a legitimate popup integration, normal navigation, or third-party page behavior. Report-Only does not block actions. Cross-reference with routes, deployment timing, browsers, Network logs, and business flows before changing the policy.

## 7. COOP and Cross-Origin Isolation

COOP is a key component in the **cross-origin isolation** architecture, but enabling COOP alone is not enough for a page to become cross-origin isolated.

Cross-origin isolation enables browsers to provide more powerful APIs or reduce certain resource-sharing channels across contexts. An important example is `SharedArrayBuffer` in browsers requiring cross-origin isolation.

To enable this mode, a common configuration is:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Another COEP option in supporting browsers is:

```http
Cross-Origin-Embedder-Policy: credentialless
```

The application must run in a secure context (typically HTTPS, or `localhost` in development environments) and meet browser requirements.

### 7.1. Checking Status from JavaScript

```js
if (window.crossOriginIsolated) {
  console.log('Document is cross-origin isolated');
} else {
  console.log('Document is not cross-origin isolated');
}
```

`crossOriginIsolated` is a useful runtime signal to verify the outcome. Do not infer the state solely from the server sending a header; the browser may reject the configuration due to embedded resources or other conditions.

### 7.2. COOP and COEP Have Different Roles

| Header | Primary responsibility |
|---|---|
| `Cross-Origin-Opener-Policy` | Separates the browsing context group and opener relationships of a top-level document |
| `Cross-Origin-Embedder-Policy` | Controls how a document loads cross-origin resources |
| `Cross-Origin-Resource-Policy` | Resource owner specifies which origins/sites may embed the resource in applicable requests |
| `Access-Control-Allow-Origin` | Server specifies which origins may read the response via CORS |

COOP controls window relationships. COEP controls resource embedding. CORP is a header on resources to control loading in certain cross-origin contexts. CORS is a conditional cross-origin response-sharing mechanism.

### 7.3. COEP Affects Third-Party Resources

When using `Cross-Origin-Embedder-Policy: require-corp`, cross-origin resources loaded in no-CORS mode require an appropriate CORP policy or must be loaded with CORS and a permitting response.

Resources that can be affected:

- Images and fonts from CDNs.
- Vendor scripts/styles.
- Video, audio, and embedded documents.
- Workers and auxiliary files.
- Tracking pixels/analytics or tracking resources.

With `credentialless`, the browser can make certain no-CORS requests without sending credentials, depending on request type and browser support. This can help integrate some resources, but changes cookie/credential behavior; test before deploying.

### 7.4. Process for Moving to Cross-Origin Isolation

1. Enable COOP `same-origin` in a test environment.
2. Enable COEP `require-corp` or `credentialless` based on requirements and compatibility.
3. Inventory all cross-origin resources.
4. Request providers to configure proper CORS/CORP or self-host controllable resources.
5. Test iframes, popups, workers, CDNs, analytics, and payments.
6. Inspect Console and Network for blocked resources.
7. Read `window.crossOriginIsolated` in target browsers.
8. Only enable APIs dependent on cross-origin isolation after runtime status is confirmed.

COOP alone does not enable `SharedArrayBuffer` in browsers that require both COOP and COEP.

## 8. Common Implementation Mistakes

### 8.1. Enabling same-origin and Breaking Popups

This is a common issue when an application uses OAuth or popup-based payments. The new policy separates browsing context groups, breaking callbacks that rely on `window.opener`.

How to handle:

1. Identify exactly which popups need an opener.
2. Check COOP headers on the opening page, provider page, and callback.
3. Test `same-origin-allow-popups` if the third-party popup uses `unsafe-none` and the flow must retain the opener.
4. If the provider also enforces `same-origin`, consider a redirect flow or an alternative callback mechanism.
5. Keep strict policies on routes that do not require popups.

Do not remove COOP across the entire application just because one legacy integration is incompatible.

### 8.2. Setting the Header Only on the Homepage

COOP is processed per response of the top-level document being navigated to. If callbacks, error pages, or secondary routes lack the expected policy, opener relationships can change across steps.

Inspect the final response after redirects, not just the initial response. In particular, OAuth callback routes often have different configurations from the main application pages.

### 8.3. Thinking COOP Protects All Iframes

COOP is not an iframe sandbox. For embedded content, use the appropriate mechanisms:

- `iframe sandbox` to restrict child browsing context capabilities.
- `frame-src` for the parent to control iframe sources.
- `frame-ancestors` for a document to declare who may embed it.
- SOP/CORS to control cross-origin access.
- COEP/CORP when controlling cross-origin resource embedding.

### 8.4. Thinking COOP Alone Enables Cross-Origin Isolation

If the goal is `SharedArrayBuffer` or APIs requiring cross-origin isolation, COOP generally must be paired with an appropriate COEP and a secure context. After deployment, verify `window.crossOriginIsolated` at runtime.

If the property remains `false`, inspect blocked cross-origin resources, workers, COEP headers, redirect responses, and browser support.

### 8.5. Treating Report-Only as Already Protected

`Cross-Origin-Opener-Policy-Report-Only` only reports situations the proposed policy would affect. It does not sever opener relationships and does not create cross-origin isolation under the test policy.

Consider the policy applied only when the actual response includes the enforcement header and runtime behavior has been verified.

## 9. Safe COOP Deployment Process

A practical roadmap:

1. **Inventory openers:** find `window.open()`, `window.opener`, popups, target blank links, and opener-dependent callbacks.
2. **Classify flows:** separate flows not needing an opener, OAuth/payment flows requiring popups, and legacy integrations.
3. **Establish a baseline:** record current COOP on critical top-level routes.
4. **Enable Report-Only:** send the test policy and reporting endpoint in staging or an appropriate user cohort.
5. **Triage reports:** identify legitimate popups, providers, routes, and affected browsers.
6. **Fix integrations:** add `noopener` to external links; migrate legacy popups to secure callbacks or redirects where appropriate.
7. **Select policy:** use `same-origin` for pages not needing cross-origin openers; use `same-origin-allow-popups` when a compatibility need is verified.
8. **Enforce per route:** configure headers at the server/proxy and verify final responses.
9. **Test flows:** OAuth, payments, external tabs, popups, callbacks, back/forward navigation, and redirects.
10. **If cross-origin isolation is needed:** add COEP, handle cross-origin resources, and verify `crossOriginIsolated`.
11. **Post-deploy monitoring:** monitor popup errors, reports, and behavior across supported browsers.
12. **Maintain:** review new integrations and policies whenever adding providers or routes.

## 10. Hands-On A — Observing Opener Without COOP

Perform this on two local origins you control, such as two different ports on `localhost`. Do not use real accounts or real data.

### Step 1: Create the Opening Page

```html
<button id="open">Open popup</button>
<pre id="status"></pre>

<script>
  let popup;

  document.querySelector('#open').addEventListener('click', () => {
    popup = window.open('http://localhost:4000/popup.html', 'coop-demo');
    document.querySelector('#status').textContent =
      popup ? 'Popup opened' : 'Popup blocked by browser';
  });

  window.addEventListener('message', (event) => {
    document.querySelector('#status').textContent =
      'Message from: ' + event.origin;
  });
</script>
```

### Step 2: Create the Popup

```html
<p>Popup demo</p>
<button id="notify">Send message to opener</button>

<script>
  document.querySelector('#notify').addEventListener('click', () => {
    if (window.opener) {
      window.opener.postMessage(
        { type: 'ready', version: 1 },
        'http://localhost:3000'
      );
    }
  });
</script>
```

### Step 3: Observe

1. Open the parent page and click the button.
2. Inspect `window.opener` inside the popup.
3. Click the send message button.
4. Verify the parent page receives the message.
5. Note that two different ports create two distinct origins despite having the same hostname.

A real parent page must verify `event.origin`, `event.source`, and schema before processing messages. This lab only observes the opener relationship.

## 11. Hands-On B — Observing COOP same-origin Separating a Popup

Keep both local pages and add a response header to the popup:

```http
Cross-Origin-Opener-Policy: same-origin
```

Reload the parent page and open the popup:

1. Check `window.opener` in the popup.
2. Check the popup reference in the parent page.
3. Observe the `closed` property of the `WindowProxy` if the browser separated the BCG.
4. Try sending a message and confirm the opener-based callback no longer works as before.
5. Inspect Console and Network to verify the header is sent on the popup response.

Repeat by placing COOP on the parent page to observe the effect from the opener's side. Record results by browser/version and the policies on both responses.

## 12. Hands-On C — Testing same-origin-allow-popups

On the parent page, configure:

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

Leave the local test popup without a COOP header (equivalent to `unsafe-none`):

1. Open the cross-origin popup.
2. Check `window.opener` in the popup.
3. Try `postMessage` back to the parent.
4. Compare with the results of Lab B.
5. Add COOP `same-origin` to the popup and observe the difference.

This lab illustrates the compatibility exception for popups using the default policy. Do not infer that every provider's popup will retain the opener; the popup's own policy can change the outcome.

## 13. Hands-On D — Using COOP Report-Only

In staging, configure:

```http
Reporting-Endpoints: coop="https://reports.example/coop"

Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to="coop"
```

1. Open the popup flows currently used in the test application.
2. Observe Console and Network.
3. Check report requests if the browser supports the Reporting API.
4. Group reports by route, provider, and popup type.
5. Identify which flows will be affected upon enforcement.
6. Fix or replace integrations before enabling enforcement headers.

Report-Only does not alter current opener relationships. Do not use it as proof that the page is isolated.

## 14. Hands-On E — Verifying Cross-Origin Isolation

In an HTTPS test environment, configure:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In Console:

```js
console.log({
  secureContext: window.isSecureContext,
  crossOriginIsolated: window.crossOriginIsolated,
  sharedArrayBufferAvailable: typeof SharedArrayBuffer !== 'undefined',
});
```

1. Check secure context.
2. Check `crossOriginIsolated`.
3. Open Network and look for blocked cross-origin resources.
4. Inspect CORS/CORP on images, fonts, scripts, workers, and third-party resources.
5. Fix resource responses or adjust loading methods to satisfy COEP requirements.
6. Re-verify in target browsers.

If an application does not need APIs requiring cross-origin isolation, do not enable COEP just to have stricter-looking header values; every policy should align with specific product requirements.

## 15. COOP Review Checklist

| Item | Question to answer |
|---|---|
| Header | Is COOP sent on actual top-level responses? |
| Scope | Which routes need COOP? Are there separate callback/redirect routes? |
| Policy | Is `same-origin`, `same-origin-allow-popups`, or `unsafe-none` appropriate? |
| Opener | Does the application use `window.opener` or `WindowProxy`? |
| Popup | Do OAuth/payment/providers need callbacks via opener? |
| External links | Do `target="_blank"` links use `noopener` when an opener is not needed? |
| Reporting | Are Report-Only and a collector in place to observe before enforcing? |
| Browser | Have target browsers/versions been tested? |
| Redirect | Have policies on the final response after redirects been verified? |
| Iframe | Is COOP being confused with iframe `sandbox` or `frame-ancestors`? |
| COEP | If cross-origin isolation is needed, is COEP configured and are resources compatible? |
| Runtime | Is `window.crossOriginIsolated` in the expected state? |
| Operations | Are dashboards, triage, and rollback procedures ready for popup errors? |

## 16. Self-Check Questions

**1.** What does COOP control?  
**Answer:** COOP controls whether a top-level document shares a browsing context group and opener relationship with other documents.

**2.** Does COOP replace Same-Origin Policy?  
**Answer:** No. SOP restricts cross-origin data/DOM access; COOP separates browsing context groups and openers.

**3.** What is the default COOP value when no header is present?  
**Answer:** Behavior corresponding to `unsafe-none`.

**4.** What effect does `same-origin` have on cross-origin popups?  
**Answer:** The browser may separate the popup into a different browsing context group and sever the opener relationship if policies are incompatible.

**5.** When is `same-origin-allow-popups` useful?  
**Answer:** When a page needs to retain certain opener relationships with cross-origin popups using the `unsafe-none` policy, such as certain OAuth/payment flows.

**6.** Does COOP eliminate all communication between two origins?  
**Answer:** It can sever the opener reference and break channels relying on `WindowProxy`; other channels must be designed separately. SOP/CORS remain separate mechanisms.

**7.** How does `noopener` differ from COOP?  
**Answer:** `noopener` blocks the opener for a specific opening action; COOP is a top-level document response policy affecting the BCG.

**8.** Can COOP be set using a meta tag?  
**Answer:** No. It must be sent as an HTTP response header.

**9.** Does COOP Report-Only separate browsing context groups?  
**Answer:** No. It logs potential impacts without enforcing that policy.

**10.** Does COOP alone enable `crossOriginIsolated`?  
**Answer:** Not in browsers requiring COEP and a secure context as well; runtime verification is required.

**11.** How do COEP and CORP differ?  
**Answer:** COEP is the document's policy regarding embedded resources; CORP is the policy on a resource response declaring which cross-origin contexts are allowed to embed it.

**12.** Why shouldn't `same-origin` be enabled without testing OAuth popups?  
**Answer:** The popup or callback may lose its opener relationship, preventing the login flow from returning results to the opening page.

## Key Takeaways

**COOP controls opener relationships by placing a top-level document into an appropriate browsing context group.** `same-origin` increases isolation from incompatible cross-origin popups/openers; `same-origin-allow-popups` preserves a useful exception for certain popups using the default policy; `unsafe-none` is the default behavior.

Inventory all popups and callbacks before enforcing. Use COOP Report-Only to observe, verify headers on final responses, and test OAuth/payments on target browsers. If the goal is cross-origin isolation, combine COOP with an appropriate COEP and check `window.crossOriginIsolated`; COOP alone does not replace CORS, CORP, iframe `sandbox`, or server authorization.
