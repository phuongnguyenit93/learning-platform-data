# Window Opener Isolation: Protecting Browsing Contexts with noopener and COOP

## 1. What Is Window Opener?

When a page opens another window or tab via a `target="_blank"` link or JavaScript `window.open()`, the browser can establish an **opener** relationship between the opening page and the new page.

Example:

~~~html
<a href="https://docs.example.test" target="_blank">
  Open documentation
</a>
~~~

Or:

~~~js
const popup = window.open("https://login.example.test", "_blank");
~~~

Inside the opened page, the `window.opener` property can reference the window of the page that opened it. This relationship is useful for integration flows such as OAuth, payments, or account-picker popups: the child window can send results back to the parent page via `postMessage`.

However, the opener relationship also introduces risk. The opened page can use certain cross-origin operations permitted by the browser to navigate the page that opened it to a different address. An attacker can exploit this to replace the original page with a spoofed interface. This technique is commonly called **reverse tabnabbing**.

**Window opener isolation** is the practice of controlling or severing relationships between browsing contexts when mutual trust is unnecessary. Two important mechanisms are:

- **noopener:** proactively opens a new window without creating an opener relationship.
- **Cross-Origin-Opener-Policy (COOP):** uses an HTTP response header to control whether a top-level document shares the same browsing context group with its opener.

This lesson belongs to the **Cross-origin isolation** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origins, cookies, and web applications; this lesson focuses on opener relationships, separating browsing context groups, compatibility with integrated popups, and the relationship between COOP, COEP, and cross-origin isolation.

### Learning Objectives

After this lesson, learners will be able to:

1. Explain `window.opener` and the capabilities an opened page can exercise.
2. Describe reverse tabnabbing and why SOP does not completely eliminate opener-navigation risks.
3. Use `rel=noopener`, `rel=noreferrer`, and `window.open()` features properly.
4. Explain COOP and the role of browsing context groups.
5. Distinguish common policies: `unsafe-none`, `same-origin`, and `same-origin-allow-popups`.
6. Identify when COOP clears `window.opener` or causes popup references to stop working as before.
7. Deploy COOP Report-Only and inspect reports before enforcing.
8. Explain how COOP combines with COEP to create a cross-origin isolated environment.
9. Plan compatibility for OAuth, payments, and popup callbacks.
10. Verify behavior using DevTools across test origins.

## 2. window.opener and the Trust Model

Suppose Page A opens Page B:

~~~js
// Executed in Page A.
const child = window.open("https://b.example.test", "_blank");
~~~

If the opener relationship is preserved, inside Page B:

~~~js
window.opener
~~~

can reference Page A's window.

This relationship does not mean B can freely read A's entire DOM. If A and B are cross-origin, the Same-Origin Policy (SOP) still restricts reading. However, cross-origin `Window` references still expose a limited set of operations, including capabilities such as `focus`, `close`, `postMessage`, and navigating certain `Location` properties per browser rules.

Therefore, separate two concepts:

- **Reading:** can Page B read A's DOM, cookies, or state?
- **Navigation control:** can Page B ask the browser to navigate A?

SOP primarily protects against reading cross-origin data. It does not mean a cross-origin page cannot affect all navigation behaviors of its opener.

### 2.1. Why Can the Opener Be a Risk?

If Page B is compromised, contains malicious ads, or belongs to an untrusted domain, it can attempt to navigate A:

~~~js
if (window.opener) {
  window.opener.location = "https://login-lookalike.example.test";
}
~~~

The user may switch back to Tab A and see the spoofed page instead of the original application. If they do not notice the origin in the address bar, they might enter credentials into the fake page.

This example illustrates the ability to navigate an opener under browser-permitted conditions. It does not demonstrate that Page B can read A's content; SOP still applies to data access.

### 2.2. Reverse Tabnabbing

A typical flow:

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application page A
    participant B as External page B
    U->>A: Clicks link opening new tab
    A->>B: Opens B with opener relationship
    B->>B: Receives window.opener
    B->>A: Requests navigating opener to spoofed page
    A-->>U: Original tab displays spoofed page
~~~

Risk increases when an application opens links to user-controlled content, ad pages, partners without equal trust, or unvalidated redirect URLs.

## 3. SOP Does Not Replace noopener

SOP restricts cross-origin pages from reading each other's data. Yet when an opener exists, the opened page can still invoke certain `Window` APIs permitted across origin boundaries.

For example, a cross-origin page normally cannot read:

~~~js
window.opener.document.body.innerHTML
~~~

yet may be able to request navigation:

~~~js
window.opener.location = "https://example.test";
~~~

Cross-origin access details are bounded by the browser's Window/Location model. Do not rely on SOP as the sole defense against reverse tabnabbing.

Use `noopener` when the new window does not need opener access. If exchanging results is required, design an intentional protocol using `postMessage`, origin validation, and an exact `targetOrigin`; consider COOP compatibility to ensure the browsing context relationship remains intact.

## 4. rel=noopener for Links Opening New Tabs

A simple way to prevent the target page from receiving an opener is adding `rel=noopener`:

~~~html
<a
  href="https://external.example.test/article"
  target="_blank"
  rel="noopener"
>
  Open article
</a>
~~~

With `noopener`, the new page receives no `window.opener` reference to the page that opened it. This prevents the new page from using the opener to navigate the original tab.

### 4.1. noopener Does Not Block Opening the Tab

`noopener` only severs the opener relationship. It does not mean the browser skips opening the target URL. The new page still loads and functions as an independent tab.

### 4.2. Modern Browsers and target=_blank

Modern browsers apply implicit `noopener` behavior to most `target="_blank"` hyperlinks. However, declaring `rel=noopener` explicitly remains helpful:

- Clarifies security intent for code reviewers.
- Reduces reliance on legacy browser behavior.
- Makes code easier to audit when `target` can be changed dynamically.
- Protects tab-opening flows generated from templates or components.

Do not add `rel=opener` unless the application genuinely needs the opener relationship and the risk has been evaluated.

### 4.3. noopener and Named Targets

`noopener` also affects reusing named browsing contexts. For targets other than special values like `_self`, `_parent`, `_top`, the browser treats it as a new browsing context rather than letting the link navigate an existing named context in certain cases per HTML rules.

If an application relies on named targets to reuse popups, test behavior when adding `noopener` and select an appropriate design.

## 5. rel=noreferrer and Differences from noopener

Another option:

~~~html
<a
  href="https://external.example.test"
  target="_blank"
  rel="noreferrer"
>
  Open external page
</a>
~~~

`noreferrer` instructs the browser not to send `Referer` information in the request per applicable policy and implies `noopener` behavior.

| Value | Severs window.opener | Affects Referer |
| --- | --- | --- |
| noopener | Yes | Does not automatically suppress Referer. |
| noreferrer | Yes | Suppresses sending Referer where applicable. |
| noopener noreferrer | Yes | Suppresses sending Referer where applicable. |

Use `noreferrer` only when you want to reduce leaking the source page's information. Omitting `Referer` can affect analytics, traffic source checks, or partner integrations. If you only need to prevent reverse tabnabbing, `noopener` is usually sufficient.

## 6. window.open() and the noopener Feature

JavaScript can specify `noopener` in the feature string:

~~~js
const popup = window.open(
  "https://external.example.test",
  "_blank",
  "noopener"
);
~~~

It can be combined with `noreferrer`:

~~~js
window.open(
  "https://external.example.test",
  "_blank",
  "noopener,noreferrer"
);
~~~

When using `noopener`, `window.open()` may return `null` per API behavior. Therefore, do not use the return value as the sole way to distinguish a browser-blocked popup from an opened popup whose opener was severed.

If tracking popup state is necessary, design a dedicated flow and verify behavior on target browsers. Do not omit `noopener` solely to obtain a `Window` handle if the external page is not truly trusted.

### 6.1. When a Popup Needs a Callback

Some integrations require the popup to send results back to the opening page. When `noopener` is used, the popup has no `window.opener` to call `postMessage` back to that page.

Design options:

- Use a redirect to a same-origin callback page within your application.
- Use server-side state and poll an authenticated endpoint.
- Use a popup bridge on a trusted origin that maintains a controlled opener relationship.
- Use `postMessage` with an exact `targetOrigin` when the opener relationship is preserved and COOP policies are compatible.

Do not sacrifice opener isolation for all external links just because one popup flow needs a callback. Isolate the route or integration flow that has special requirements.

## 7. What Is Cross-Origin-Opener-Policy (COOP)?

**Cross-Origin-Opener-Policy (COOP)** is an HTTP response header that lets a website control whether a top-level document is placed in the same **browsing context group** as its opener.

Example:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

When the policy requires same-origin isolation, the browser may place the document into a separate browsing context group if the opener or popup lacks a compatible policy. When the group is separated, the opener relationship may be severed and references to the other window no longer work as before.

COOP operates at the browsing context group level, not merely checking whether JavaScript may read the DOM. It adds a boundary between top-level browsing contexts and can affect popups, `postMessage`, `window.closed`, and integrations.

### 7.1. Browsing Context Group

A browsing context group is a group of browsing contexts that can maintain certain synchronous relationships, such as opener links. The browser can separate contexts into different groups when COOP policies are incompatible.

Conceptual diagram:

~~~mermaid
flowchart TD
    A["Tab A: portal.example.test"] --> B["Open popup B"]
    B --> C{"Is COOP compatible?"}
    C -->| "Yes" | D["May remain in same browsing context group"]
    C -->| "No" | E["Browser separates browsing context group"]
    D --> F["Opener relationship may remain"]
    E --> G["Opener relationship severed"]
~~~

A browsing context group is a web platform concept. Do not equate it strictly with a single OS process; browsers may use multiple processes or share processes depending on implementation and their own policies.

### 7.2. COOP Is a Response Policy

COOP is sent via an HTTP response header of the top-level document. Placing JavaScript to inspect `window.opener` after loading does not replace this policy.

COOP is not an HTML attribute on iframes and cannot be applied using a meta element. The header must be configured on the server, reverse proxy, or response delivery platform.

## 8. Common COOP Values

Common policies:

| Value | General behavior | Use case |
| --- | --- | --- |
| unsafe-none | Default behavior, allowing opener interaction per other browser rules. | Applications without COOP enabled. |
| same-origin | Separates top-level document from browsing context groups incompatible in origin/policy. | Pages needing strong opener isolation. |
| same-origin-allow-popups | Retains interaction with certain popups that do not opt in to COOP, while enforcing boundaries per compatibility rules. | Popup integrations like OAuth or payments requiring evaluation. |

Compatibility details depend on the policies of both the opener and the opened document. Do not assume inspecting headers on only one side is enough to know whether a popup will retain its opener or be placed in a separate group.

### 8.1. unsafe-none

`unsafe-none` is the default behavior if the response does not declare COOP. The document can share a browsing context group with a cross-origin opener according to browser rules and SOP.

This is convenient for legacy integrations, but does not establish a clear opener isolation boundary. If an application opens many external pages, use `noopener` for links that do not need an opener.

### 8.2. same-origin

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

`same-origin` instructs the browser to keep the document in a browsing context group compatible with same-origin documents having a compatible policy. If opened by or opening an incompatible cross-origin document, the browser can separate the group and sever the opener relationship.

This policy is commonly used when an application wants to isolate windows from cross-origin content and is a key requirement for cross-origin isolation when paired with COEP.

Impacts to test:

- `window.opener` may become `null` on the popup side.
- The `WindowProxy` reference held by the opener may appear closed or disconnected.
- `postMessage` across the popup relationship may stop working.
- Some OAuth/payment flows relying on popup callbacks may fail.
- `window.closed` checks may not reflect whether the popup is actually still visible on screen as legacy apps expect.

### 8.3. same-origin-allow-popups

~~~http
Cross-Origin-Opener-Policy: same-origin-allow-popups
~~~

This policy is designed for cases where an application needs to retain interaction with certain popups that do not opt in to COOP, such as external authentication or payment pages. It permits compatible popup relationships per COOP rules, while still isolating from contexts with incompatible policies.

This is a compatibility compromise, not strict isolation like `same-origin` in all situations. Evaluate the popup page, callback flow, and exchanged data before choosing it.

Do not choose `same-origin-allow-popups` solely because `same-origin` broke a popup; identify exactly which popup needs an opener and whether it can be replaced with a callback bridge or server-side flow.

### 8.4. Policy Values and Browser Support

COOP is a modern browser feature, though support and behavioral details can vary by version. Specifications/documentation may add policy values; when using values beyond the common options in this lesson, check the compatibility matrix of target browsers.

Browsers that do not support COOP may ignore the header. Therefore, still use `rel=noopener` for external links opening new tabs and do not rely on COOP as the sole layer for all clients.

## 9. COOP Affects Both the Opener and the Opened Document

COOP is not merely a header for a popup to "protect itself". It participates in deciding the browsing context group for a top-level document and can alter the relationship between both sides.

Example:

- A opens B.
- A has COOP `same-origin`.
- B has an incompatible policy.
- The browser may place B in a different browsing context group.
- The opener relationship between A and B is severed as a result.

Similarly, a page with COOP `same-origin` opened from a cross-origin page can be separated from its opener. Therefore, test both directions:

1. Does the application open cross-origin popups?
2. Is the application opened from a cross-origin page?
3. Does the popup page have its own COOP response?
4. Do redirects route the popup through a different origin/policy?

### 9.1. You Cannot Relax One Side's Policy to Override the Other's

COOP compatibility depends on both the opener document and the opened document. One page cannot unilaterally instruct the browser to ignore the strict isolation policy of the other page.

When an integration fails, inspect the actual headers of both responses and the navigation flow. Do not change headers solely on the main application and assume the popup will work.

## 10. COOP and postMessage

`postMessage` is often used for a popup to return results to its opener:

~~~js
// Inside popup.
window.opener.postMessage(
  { type: "auth-complete", code: "temporary-code" },
  "https://app.example.test"
);
~~~

Parent receives:

~~~js
window.addEventListener("message", (event) => {
  if (event.origin !== "https://login.example.test") return;
  if (event.source !== popupReference) return;
  if (event.data?.type !== "auth-complete") return;

  completeLogin(event.data);
});
~~~

This works only if the opener relationship and browsing context communication still exist. If COOP separates the groups or the popup was opened with `noopener`, `window.opener` may be `null` and the callback will not reach the parent this way.

### 10.1. Origin Validation Is Still Required

If popup callbacks work, the receiver must still validate:

- Exact `event.origin` of the popup callback.
- `event.source` matching the expected popup.
- Message schema, types, and state.
- Login or payment transaction `state`/`nonce`.
- One-time-use codes verified by the backend.

COOP does not replace `event.origin`, `event.source`, or `state` checks in OAuth/OIDC.

### 10.2. Avoid Sending Long-Lived Tokens via Opener

If a callback is needed, prefer sending a short-lived, single-use authorization code bound to `state`/PKCE per the corresponding flow. The backend should exchange the code and verify the transaction. Never send long-lived access tokens or refresh tokens via `postMessage` just because the opener relationship exists.

## 11. Designing OAuth and Payments with COOP Enabled

Traditional popup flows rely on:

1. Application opens provider page with `window.open()`.
2. User logs in or confirms.
3. Provider redirects popup to the application's callback URL.
4. Callback calls `window.opener.postMessage()`.
5. Main page completes the flow.

COOP `same-origin` or `noopener` can make step 4 unavailable.

Design options:

| Option | Characteristics | When suitable |
| --- | --- | --- |
| Controlled popup opener retention | Choose compatible COOP, restrict trusted popups, strictly validate messages. | Legacy integrations not yet changeable. |
| Same-origin callback bridge | Popup redirects to a same-origin callback route, dispatching result after state verification. | When you can maintain an application callback page. |
| Server-side completion | Backend receives callback and updates transaction; main page polls authenticated status. | High-reliability flows independent of opener. |
| Top-level redirect | Full-page navigation through provider and back. | When popup state does not need to be preserved. |
| Securely bootstrapped MessageChannel | Uses a dedicated channel after verifying initial origin and context. | Two apps with a controlled integration protocol. |

If keeping a popup opener, limit it to the specific integration route needing it. Standard external links should still use `noopener`.

## 12. COOP and window.closed

Applications frequently check popups:

~~~js
if (popup.closed) {
  // Did the user close the popup?
}
~~~

When COOP separates browsing context groups, the popup reference may be treated by the browser as closed to the opener, even while the popup window remains visible on screen. This can cause legacy polling code to mistakenly conclude the user closed the popup.

Do not use `window.closed` as the sole signal of flow completion. Rely on verified callbacks, server-side transaction status, or an explicit protocol state.

## 13. COOP Report-Only and Reporting

Before enforcing COOP, you can use Report-Only mode to observe expected impact:

~~~http
Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to="coop"
Reporting-Endpoints: coop="https://app.example.test/reports/coop"
~~~

The Report-Only header lets the browser log situations where the policy is expected to trigger a browsing context group switch or affect openers without applying the policy in enforcement mode.

Check target browsers and actual Reporting API configurations. Some older systems use different reporting mechanisms; do not assume all browsers send identical formats or that every report includes full URLs.

### 13.1. Report-Only Does Not Protect Users

Report-Only is strictly observational. If the response lacks enforced COOP or `noopener`, the opener relationship can still exist. Do not treat receiving reports as having prevented reverse tabnabbing.

### 13.2. Rollout Process

1. Inventory all popups, `window.open`, and `target=_blank` links.
2. Identify flows needing `window.opener` or popup callbacks.
3. Add COOP Report-Only in staging.
4. Exercise OAuth, payment, login, dashboard, and partner integration flows.
5. Collect reports, console messages, and callback errors.
6. Fix flows not needing an opener; apply `noopener` to external links.
7. Choose an enforcement policy suitable for popups that truly must retain relationships.
8. Roll out gradually and monitor transaction failures, `window.closed`, and `postMessage`.

Do not automatically relax the policy just because a report appears. Determine whether the popup is a legitimate integration and whether it can be replaced with a callback bridge.

## 14. COOP and Cross-Origin-Embedder-Policy (COEP)

COOP is frequently mentioned alongside **Cross-Origin-Embedder-Policy (COEP)** when an application needs cross-origin isolation for certain web APIs.

A commonly used configuration:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

In supporting browsers, within a secure context and when related conditions are met, combining COOP `same-origin` with an appropriate COEP can yield:

~~~js
window.crossOriginIsolated === true
~~~

Cross-origin isolation may be required for features like `SharedArrayBuffer` in modern browsers and certain high-resolution performance/timing capabilities.

### 14.1. COOP Alone Is Not Enough

Simply setting:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

does not guarantee `crossOriginIsolated` is `true`. The application also needs a compatible COEP, a secure context, browser support, and no restrictions from higher-level policies.

### 14.2. COEP require-corp

With:

~~~http
Cross-Origin-Embedder-Policy: require-corp
~~~

embedded cross-origin resources must satisfy corresponding CORS or Cross-Origin-Resource-Policy (CORP) rules. This can cause images, fonts, scripts, workers, or CDN resources to be blocked if origin servers have not opted in.

Another option is `credentialless` in supporting browsers; it changes credential handling for certain cross-origin no-CORS requests. Do not pick it merely to make errors vanish without understanding cookie and cache implications.

### 14.3. Checking crossOriginIsolated

In Console:

~~~js
console.log(window.crossOriginIsolated);
~~~

If `false`, inspect COOP, COEP, secure context, browser support, and blocked resource errors. This is a useful runtime signal, not a comprehensive test for all application security requirements.

## 15. COOP Is Not CSP and Does Not Replace SOP

These mechanisms have distinct roles:

| Mechanism | Primary boundary | Question |
| --- | --- | --- |
| SOP | Cross-origin data access | Can a script from this origin read data from that origin? |
| COOP | Relationship between top-level browsing contexts | Does this page share a browsing context group with its cross-origin opener? |
| CSP | Resource sources and certain document behaviors | Where may this page load scripts/frames/images from and under what execution policy? |
| COEP | Embedded cross-origin resources | Have cross-origin resources opted in per embedding requirements? |

COOP does not sanitize HTML, prevent XSS, check CSRF, or authenticate messages. It reduces certain cross-origin relationships at the browsing context level.

If XSS executes within the application's own origin, COOP does not prevent that script from manipulating the DOM or calling APIs the page has permission to access. Output encoding, safe DOM APIs, CSP, Trusted Types, and backend authorization are still required.

## 16. Where Does COOP Apply?

COOP is a policy for top-level documents. Do not use the COOP header on an iframe as a way to control the iframe's opener or restrict who may embed that iframe.

For iframes, other mechanisms serve distinct roles:

- `frame-src` on the parent restricts which frame URLs may be loaded.
- `frame-ancestors` on the child restricts which ancestors may embed the child.
- `sandbox` restricts the capabilities of frame content.
- `postMessage` is used to exchange data with origin/source checks.

If a page inside an iframe opens a popup or top-level window, evaluate the browsing context, opener relationship, and policies of the relevant top-level documents. Do not assume COOP on an iframe response produces the same effect as COOP on a top-level response.

## 17. Common Implementation Mistakes

1. **Relying solely on SOP to prevent reverse tabnabbing:** SOP restricts reading but does not eliminate all opener navigation operations.
2. **Forgetting rel=noopener:** external links opening new tabs may retain openers under legacy browser behavior or specific configurations.
3. **Using noreferrer without understanding its impact:** `Referer` is stripped, which can affect analytics and integrations.
4. **Assuming noopener blocks opening the tab:** it severs the opener relationship, not URL opening.
5. **Using window.open noopener while expecting a handle:** the API can return `null`.
6. **Enabling COOP same-origin without testing popups:** OAuth/payment callbacks can be severed.
7. **Thinking COOP only affects popups opened by the page:** the page can also be separated from the opener that opened it.
8. **Checking only window.opener:** `WindowProxy` references and browsing context states can change after navigation/COOP.
9. **Relying on window.closed to know if a popup closed:** COOP separation can make the reference appear closed.
10. **Assuming same-origin-allow-popups equals same-origin:** this policy preserves certain compatible popup relationships and carries different trade-offs.
11. **Thinking COOP alone enables cross-origin isolation:** COEP and browser/runtime conditions are required.
12. **Enabling COEP without checking CDNs:** cross-origin resources may be blocked due to missing CORS/CORP.
13. **Putting COOP in a meta tag:** COOP requires an HTTP response header.
14. **Configuring only one side of a popup:** compatibility depends on the policies of both the opener and the opened document.
15. **Using COOP instead of postMessage validation:** COOP does not verify `event.origin`, `event.source`, or payloads.
16. **Treating COOP as comprehensive XSS defense:** malicious same-origin scripts still retain document permissions.
17. **Not testing older browsers:** browsers ignoring COOP still need `noopener` and SOP-safe practices.
18. **Ignoring the final redirect:** the final document's policy and redirect flow can affect integration outcomes.

## 18. Hands-On A — Observing window.opener and noopener

Create two local/test pages on two different origins, such as `app.example.test` and `external.example.test`.

On Page A, create a link:

~~~html
<a href="https://external.example.test/popup" target="_blank">
  Open popup without noopener
</a>
~~~

In Page B, open DevTools Console and inspect:

~~~js
console.log(window.opener);
~~~

Then add `rel=noopener` to the link and test again. Observe `window.opener` in B.

**Goal:** confirm that `noopener` severs the opener relationship while still permitting the new page to open.

## 19. Hands-On B — Observing COOP same-origin

On Page A's HTML response, send:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

Use A to open B on another origin. Inspect:

- `window.opener` inside B.
- The value of `popup.closed` observed by A.
- Ability to exchange `postMessage`.
- Console messages and response headers of both A/B.

Try changing B's policy and record the differences. Use only test origins, never real login flows.

## 20. Hands-On C — Report-Only Before Enforcing

In staging, send:

~~~http
Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to="coop"
Reporting-Endpoints: coop="https://app.example.test/reports/coop"
~~~

Exercise the flows:

- Open a login popup.
- Open a test payment gateway.
- Return to the callback route.
- Send `postMessage`.
- Close the popup and inspect state.

Record reports, Console output, and UI errors. After understanding the impact, deploy enforced COOP in staging before considering production.

## 21. Hands-On D — Verifying Cross-Origin Isolation

In an HTTPS test environment, configure:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

Open Console:

~~~js
console.log({
  isolated: window.crossOriginIsolated,
  sharedArrayBuffer: typeof SharedArrayBuffer
});
~~~

If `crossOriginIsolated` is `false`, check:

1. Is COOP present on the top-level response?
2. Is COEP sent on the final response?
3. Does the browser support the feature?
4. Is the page a secure context?
5. Do cross-origin resources have proper CORS/CORP?
6. Does Console report resources blocked by COEP?

Do not add broad allowlists just to get past errors. Fix response policies at the resource source or replace CDN origins with compatible endpoints.

## 22. Window Opener Isolation Review Checklist

- [ ] Inventory `target=_blank`, `window.open`, and popups opened by the application.
- [ ] Use `rel=noopener` for external links not needing callbacks.
- [ ] Use `noreferrer` only when dropping `Referer` is needed and its impact is understood.
- [ ] Do not trust a target page simply because it was opened from the application.
- [ ] Identify all flows that genuinely need `window.opener` or a popup handle.
- [ ] Choose COOP per requirements: `unsafe-none`, `same-origin`, or `same-origin-allow-popups`.
- [ ] Evaluate policies of both the opener and the opened document.
- [ ] Inspect redirects and final response headers.
- [ ] Test `window.opener`, `popup.closed`, and `postMessage` after enabling COOP.
- [ ] Do not rely on `window.closed` as the sole signal of popup lifecycle.
- [ ] For OAuth/OIDC, verify `state`, PKCE, and callbacks per standard flows.
- [ ] Never send long-lived access/refresh tokens via `postMessage`.
- [ ] Use exact `targetOrigin` and validate `event.origin`/`event.source` when retaining popup callbacks.
- [ ] Have a callback bridge or server-side completion plan if the opener is severed.
- [ ] Use COOP Report-Only prior to enforcement.
- [ ] Send COOP via HTTP response header on top-level documents.
- [ ] Do not confuse COOP with `frame-ancestors` or `frame-src`.
- [ ] If cross-origin isolation is needed, pair COOP with an appropriate COEP.
- [ ] Check CORS/CORP for resources when COEP is enabled.
- [ ] Verify `window.crossOriginIsolated` in target browsers.
- [ ] Keep `noopener` as a fallback for browsers not supporting COOP.
- [ ] Monitor reports, popup errors, and integration errors post-rollout.

## 23. Common Misconceptions

| Statement | Assessment | Explanation |
| --- | --- | --- |
| "SOP prevents external pages from navigating the opener." | **False** | SOP restricts data reading; certain navigation actions remain permitted. |
| "noopener blocks opening new tabs." | **False** | The tab still opens; the opener relationship is severed. |
| "noreferrer and noopener are identical." | **False** | `noreferrer` also suppresses sending `Referer` where applicable. |
| "target=_blank always includes noopener in every browser." | **False** | Modern browsers usually default to it; explicit declaration is still good for compatibility. |
| "COOP is a CSP directive." | **False** | COOP is a separate HTTP response header. |
| "COOP same-origin affects only popup documents." | **False** | The policy can separate documents from cross-origin openers in both directions. |
| "same-origin-allow-popups is the strongest isolation." | **False** | It retains certain compatible popup relationships and involves trade-offs. |
| "COOP same-origin is always compatible with OAuth popups." | **False** | It can sever the opener and cause legacy callbacks to fail. |
| "window.opener being null proves the popup closed." | **False** | Opener can be `null` due to `noopener` or COOP separation. |
| "popup.closed always reflects whether the window is visible." | **False** | COOP can sever the reference and make it appear closed. |
| "COOP enables crossOriginIsolated by itself." | **False** | COEP and runtime/browser conditions are required. |
| "COEP only affects scripts." | **False** | Many types of cross-origin resources may need CORS/CORP. |
| "COOP replaces event.origin validation." | **False** | COOP does not verify message senders or payloads. |
| "COOP blocks XSS." | **False** | Same-origin XSS can still manipulate the DOM and APIs. |
| "COOP inside an iframe works like top-level." | **False** | COOP applies to top-level documents, not as an iframe control mechanism. |

## 24. Summary

Window opener creates a link between an opening page and a new page. This relationship is useful for integrated popups, yet can allow the target page to affect the opener, leading to reverse tabnabbing. `rel=noopener` is a simple way to sever that relationship when callbacks are unnecessary.

COOP controls whether a top-level document shares a browsing context group with its opener. The `same-origin` policy can separate incompatible contexts and sever opener relationships; `same-origin-allow-popups` retains certain popup integrations per compatibility rules. Both sides must be tested prior to enforcement.

Three principles to remember:

1. **Sever openers when unneeded:** use `noopener` for external links and retain popup callbacks only in verified flows.
2. **Roll out COOP with control:** understand `same-origin` and `same-origin-allow-popups`, use Report-Only, and test OAuth/payments, `postMessage`, `window.closed`, and redirects.
3. **Distinguish opener isolation from cross-origin isolation:** COOP manages browsing context groups; COEP paired with COOP can enable cross-origin isolation in capable browsers. They do not replace SOP, CSP, CORS, Trusted Types, or authorization.

When reviewing a popup, ask: **does the new page need `window.opener`, how could it affect the original tab if navigated, are the COOP policies of both responses compatible, does the callback depend on `postMessage`, and does the app have a fallback if the opener is severed?** Answering these questions clearly helps isolate external windows while preserving required integrations.
