# Cross-Origin-Opener-Policy: Isolating Windows and Controlling Opener Relationships

A web page can open another page via a link or `window.open()`. Browsers typically maintain a relationship between the two windows through `window.opener` and the reference returned by `window.open()`. This relationship is useful for login flows, payments, and integrated popups, but it also creates an attack surface: an external page can interact with the window that opened it within what the browser permits, exploit cross-site leaks, or alter the behavior of the original tab.

Cross-Origin-Opener-Policy (COOP) is an HTTP response header that allows a top-level document to control whether it shares a Browsing Context Group (BCG) with other documents. When two documents are not permitted in the same group, the browser can place them into separate groups and sever opener references between them.

This lesson explains COOP values, impacts on popups and OAuth, how to deploy Report-Only, and the relationship with Cross-Origin-Embedder-Policy (COEP) when an application requires cross-origin isolation.

## Learning Objectives

After this lesson, you will be able to:

- Explain Browsing Context Groups and the role of COOP.
- Distinguish `unsafe-none`, `same-origin`, `same-origin-allow-popups`, and `noopener-allow-popups`.
- Predict when a navigation or `window.open()` preserves or severs the opener relationship.
- Recognize COOP's impact on `window.opener`, `WindowProxy`, and `postMessage`.
- Choose appropriate configurations for standard apps, OAuth popups, and apps needing cross-origin isolation.
- Combine COOP with COEP and verify `crossOriginIsolated`.
- Use `Cross-Origin-Opener-Policy-Report-Only` to identify integrations that may be affected.
- Test headers across real navigation, popup, redirect, and callback flows.

## 1. What is a Browsing Context Group?

### 1.1 Browsing context

Each tab, popup window, or iframe is a browsing context. It has its own `Window`, `Document`, and navigation history. When a page opens a popup, the two browsing contexts can retain a relationship through the opener.

~~~text
App tab A
  |
  +-- window.open()
        |
        +-- Popup B

Normal relationship:
A can hold a WindowProxy to B
B can have window.opener pointing to A
~~~

This relationship is helpful when a popup needs to return a result to the page that opened it. However, if the popup is an external page, the application needs to consider what operations the two windows can perform.

### 1.2 Browsing Context Group

A Browsing Context Group (BCG) is a set of browsing contexts that can share certain relationships and interaction mechanisms under the browser's model. Windows within the same group can retain opener references according to platform rules.

COOP allows a top-level document to request that the browser place it in a new BCG when its policy is incompatible with the document that opened it or the document it navigates to. When group separation occurs:

- The opener relationship between the two browsing contexts can be severed.
- The `WindowProxy` reference held by the opener window may appear closed.
- `window.opener` in the opened document can be `null`.
- The two documents can no longer communicate through that window relationship as before.

COOP helps mitigate attacks relying on cross-window observation or interaction, including certain XS-Leaks. Browsers may also use BCG separation to improve process isolation, though a BCG should not be treated as a guarantee that each group always runs in its own separate OS process.

### 1.3 COOP applies to top-level documents

COOP is a policy for top-level documents. An iframe cannot use COOP to detach itself from its parent page the way a top-level tab does. For iframes, consider mechanisms such as:

- Same-Origin Policy to restrict DOM access.
- `sandbox` to restrict capabilities of the child document.
- CSP `frame-src` to restrict which iframe sources the parent loads.
- CSP `frame-ancestors` to restrict which pages may embed the document.
- Permissions Policy to restrict browser features granted to the iframe.

Do not use COOP as a substitute for iframe management policies.

## 2. What does COOP control?

COOP is an HTTP response header:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

The browser reads the policy from a top-level document's response and decides whether the document may share a BCG with its opener or opened documents.

COOP is especially important when:

- Another website opens your page via `window.open()`.
- Your page opens a login or payment popup.
- A popup navigates across multiple origins and returns to your application's callback.
- Your application requires features demanding `crossOriginIsolated`, such as `SharedArrayBuffer`.
- Pages with differing trust levels share the same origin and hold window relationships.

COOP does not govern every type of cross-origin access. SOP still governs reading DOM and many properties of cross-origin windows. COOP adds an isolation layer at the browsing context relationship level.

## 3. COOP values

COOP has four values commonly found in modern deployment documentation. Select a value based on interaction requirements between the page and popups.

| Value | Main behavior | Use case |
|---|---|---|
| `unsafe-none` | Allows sharing BCG under default behavior if the other side's policy is compatible | Default when isolation is not actively enabled |
| `same-origin` | Keeps in the same BCG only with same-origin documents having a matching policy | Strong top-level isolation; typically required for cross-origin isolation |
| `same-origin-allow-popups` | Similar to `same-origin`, but allows retaining relationships with `unsafe-none` popups in specified cases | Apps needing to open cross-origin OAuth/payment popups and retain references |
| `noopener-allow-popups` | Severs relationship with the document's own opener while still able to open `unsafe-none` popups per its rules | Isolates a page from whatever opened it while still opening integrated popups |

COOP rules evaluate the policies of both the opening and opened documents. Inspecting headers on only one side is insufficient to predict the final relationship.

### 3.1 unsafe-none

`unsafe-none` is the default value when a document does not explicitly set COOP. It allows the document to share a BCG with other documents per default browser rules.

~~~http
Cross-Origin-Opener-Policy: unsafe-none
~~~

In practice, sending this header is usually unnecessary because it is the default behavior. Declaring it explicitly can be useful in labs to compare policies.

With `unsafe-none`, a page can retain an opener relationship with cross-origin windows if the other side and navigation rules permit it. That keeps compatibility with many legacy integrations, while retaining certain XS-Leaks and cross-window interaction surfaces.

Do not choose `unsafe-none` as a security choice merely because it makes popups work. Determine whether the popup genuinely needs an opener relationship.

### 3.2 same-origin

`same-origin` requires the document to share a BCG only with same-origin documents that have a compatible COOP policy.

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

When a cross-origin page opens this document, the browser typically places the document in a new BCG and severs the opener relationship. Similarly, if this page opens a cross-origin popup, the reference to the popup can be severed per COOP rules.

This is typically the choice needed when an application wants to establish cross-origin isolation with COEP. It suits applications wanting to reduce interaction with cross-origin windows, but it can break popup flows relying on `window.opener` or the `WindowProxy` returned by `window.open()`.

Before deploying, verify:

- OAuth or OpenID Connect login via popup.
- Provider payment popups.
- Links opening support pages or documentation.
- Callback flows needing `postMessage` back to the opener page.
- Internal same-origin pages holding window relationships with each other.

### 3.3 same-origin-allow-popups

`same-origin-allow-popups` is similar to `same-origin`, but relaxes rules for `unsafe-none` popups opened via `window.open()`.

~~~http
Cross-Origin-Opener-Policy: same-origin-allow-popups
~~~

This value is designed for applications needing stronger isolation while still opening cross-origin popups that do not actively set COOP, such as OAuth login or payment pages.

~~~text
Your application
  COOP: same-origin-allow-popups
        |
        | window.open()
        v
OAuth Provider
  COOP: unsafe-none or no COOP declared

When compatible:
Your app retains the popup reference
and can receive results via the designed protocol.
~~~

This value does not mean every popup retains its relationship. If the popup or any page along its navigation chain sends an incompatible COOP, the browser can split the BCG and sever the opener relationship.

In particular, test the callback route after the login provider redirects back. If your own application's callback sends `COOP: same-origin`, it can alter the window relationship the OAuth flow depends on.

### 3.4 noopener-allow-popups

`noopener-allow-popups` is an additional value for cases where a document wants to sever its relationship with its own opener while still needing to open certain popups.

~~~http
Cross-Origin-Opener-Policy: noopener-allow-popups
~~~

This policy typically isolates the document from its opener, even when the opener is same-origin. For navigations between two same-origin documents with matching policies, BCG-matching rules still have exceptions. It can fit when an app wants to prevent whatever opened it from accessing the window back, yet still needs to open external `unsafe-none` popups.

Understand the two distinct directions:

- A document receiving `noopener-allow-popups` does not retain an opener relationship with the page that opened it.
- That document can still open an `unsafe-none` popup and keep the reference per COOP rules.

This value is newer and browser support can vary. Check Browser Compatibility Data and test on exact target browsers before relying on it as a baseline requirement.

It also does not create a complete security boundary between two same-origin applications. Same-origin applications can still share cookies, storage, service workers, endpoints, and other channels. If you need to isolate apps with different trust levels, prefer separate origins and server-side resource controls.

## 4. Navigations and window.open have different rules

COOP does not merely compare the current page's header value. The outcome also depends on how the new browsing context is created.

### 4.1 When navigating between two documents

For navigation, two documents can remain in the same BCG when:

- Both use `unsafe-none`; or
- Both documents are same-origin and share a compatible matching COOP policy.

If policies mismatch, the browser can create a new BCG. This typically severs any prior opener relationship.

### 4.2 When using window.open()

For `window.open()`, the rules include exceptions to support popups:

- A popup with `noopener-allow-popups` opens in a new BCG.
- An `unsafe-none` popup can stay in the same BCG when the opener uses `same-origin-allow-popups` or `noopener-allow-popups`.
- If both documents have matching policies and are same-origin under the corresponding rule, they can share a BCG.
- Other combinations typically result in a new BCG.

The table below summarizes common outcomes under HTML Standard `window.open()` rules. "Same" means it can stay in the same BCG; "New" means it opens in a new BCG.

| Opener COOP ↓ / Popup COOP → | `unsafe-none` | `same-origin-allow-popups` | `same-origin` | `noopener-allow-popups` |
|---|---|---|---|---|
| `unsafe-none` | Same | New | New | New |
| `same-origin-allow-popups` | Same | Same if same-origin | New | New |
| `same-origin` | New | New | Same if same-origin | New |
| `noopener-allow-popups` | Same | New | New | New |

This is a high-level summary for learning the rules, not a replacement for testing the entire redirect chain and response headers of a live application.

## 5. COOP impacts on opener and WindowProxy

### 5.1 window.opener can become null

If COOP causes a document to open in a new BCG, the opener relationship can be severed. Inside the popup document:

~~~js
if (window.opener === null) {
  console.log("No opener relationship");
}
~~~

Do not treat a non-null `window.opener` as proof that a popup is trustworthy. Validate origins and message protocols even when `opener` still exists.

### 5.2 The reference returned by window.open may appear closed

Example:

~~~js
const popup = window.open(
  "https://login.example.test/authorize",
  "login-popup"
);

if (popup) {
  console.log("Popup handle:", popup);
}
~~~

If COOP creates a new BCG, the reference held by the opener can report `closed === true` per the behavior defined for a severed `WindowProxy`. This does not necessarily mean the user closed the popup window.

Therefore, never use `popup.closed` as the sole signal that login failed or the user closed the popup. The application flow needs its own completion mechanism, such as a callback redirect, server-side status polling, or a verified message protocol.

### 5.3 postMessage cannot bypass severed relationships

`postMessage` requires a reference to the receiving browsing context. If COOP severed the opener reference or split the popup from the original group, the application may no longer have a valid handle to send messages as before.

Even when handles still work, always:

- Specify an exact `targetOrigin`.
- Verify `event.origin`.
- Verify `event.source` against the expected window.
- Validate message schema and version.
- Confirm business state from the server.

COOP does not replace `postMessage` security checks.

## 6. COOP and cross-origin attacks

### 6.1 XS-Leaks

XS-Leaks are techniques that infer cross-site information via observable side effects, such as navigation state, load timing, window behavior, or resource responses.

If your website is opened in a popup by another website, an intact window relationship can expose signals to the opener. COOP can split browsing contexts and limit that observability.

COOP does not block all XS-Leaks. Other channels such as timing, caches, request behavior, URLs, embedded resources, or side channels still require evaluation.

### 6.2 Reverse tabnabbing

Reverse tabnabbing occurs when an opened page uses `window.opener` to navigate the original tab to a spoofed page.

Risk example:

~~~js
if (window.opener) {
  window.opener.location = "https://lookalike.example.test/login";
}
~~~

COOP can sever the opener relationship when policies are incompatible. However, for links opening new tabs, use `rel="noopener"` when an opener is unnecessary:

~~~html
<a
  href="https://external.example.test"
  target="_blank"
  rel="noopener">
  Open external page
</a>
~~~

`noopener` and COOP have different scopes:

- `noopener` applies at the point of opening a link or window.
- COOP is a top-level document response policy affecting how browsers group browsing contexts.

You do not need to enable COOP solely to solve reverse tabnabbing on a link. Choose the mechanism suited to the protection goal.

### 6.3 COOP does not replace SOP

SOP restricts reading DOM and data across origins. COOP determines whether top-level documents share a BCG and opener relationship.

An application may be restricted by SOP yet still retain an opener relationship; COOP can sever that relationship. Conversely, COOP does not turn a same-origin page into a completely privilege-isolated application.

## 7. COOP and cross-origin isolation

Certain security- and performance-sensitive APIs, such as `SharedArrayBuffer`, require a document to be cross-origin isolated in modern browsers.

To reach this state, a common configuration is:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

Or in suitable environments:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: credentialless
~~~

### 7.1 Role of COOP

`COOP: same-origin` isolates the top-level document from cross-origin browsing contexts via BCGs. It is the opener-related half of the protection.

### 7.2 Role of COEP

COEP controls how the document loads cross-origin resources. With `require-corp`, cross-origin resources must be loaded via CORS or carry an appropriate CORP header. With `credentialless`, certain `no-cors` requests are sent without credentials per browser rules.

COEP can break loading of third-party images, fonts, scripts, workers, or iframes if the resource server lacks proper opt-in headers. Audit active resources before enforcing.

### 7.3 Checking crossOriginIsolated

After deploying headers, check at runtime:

~~~js
if (window.crossOriginIsolated) {
  const shared = new SharedArrayBuffer(1024);
  console.log("Cross-origin isolation is active", shared);
} else {
  console.log("Cross-origin isolation is not active");
}
~~~

`crossOriginIsolated` is the runtime signal indicating whether the current document achieved the required isolation state. Never infer this state merely from seeing headers in config files; check live responses and the runtime property.

Beyond COOP and COEP, also account for browser support, the `cross-origin-isolated` Permissions Policy, and other platform requirements.

### 7.4 Does same-origin-allow-popups replace same-origin?

Do not assume so. `same-origin-allow-popups` preserves certain `unsafe-none` popups, whereas standard cross-origin isolation configurations require `COOP: same-origin` with a compatible COEP. If the app needs `SharedArrayBuffer`, verify `crossOriginIsolated` and target browser documentation rather than guessing COOP values.

## 8. COOP is not an application authorization boundary

COOP isolates browsing contexts and severs opener relationships. It does not replace other defenses:

- Does not replace server-side authentication and authorization.
- Does not prevent XSS within the document itself.
- Does not prevent CSRF against endpoints carrying valid cookies.
- Does not isolate cookies or `localStorage` between two same-origin applications.
- Does not block all communication via `BroadcastChannel`, service workers, or same-origin requests.
- Does not guarantee same-origin applications run in separate OS processes.
- Does not replace CSP, Permissions Policy, or resource-loading controls.

If two applications have different trust levels—for instance, a user-generated-content chat app and a password manager—isolating them onto separate origins is usually a much stronger choice. COOP can supplement window relationship protection, but it does not replace origin design.

## 9. COOP Report-Only and the Reporting API

Deploying COOP can break popups, OAuth, payments, or window-opening flows. Before enforcing, you can use `Cross-Origin-Opener-Policy-Report-Only` to observe incompatible interactions.

Configuration example:

~~~http
Reporting-Endpoints: coop="https://app.example.test/reports/coop"
Cross-Origin-Opener-Policy-Report-Only: same-origin; report-to="coop"
~~~

The Report-Only header tells the browser the intended policy to generate reports, without enforcing BCG separation under that policy.

When reviewing reports:

- Identify the relevant route or document.
- Check what COOP values the opener and popup are using.
- Trace redirect chains, especially OAuth flows.
- Identify which integrations genuinely need `WindowProxy` or `window.opener`.
- Distinguish violations from legitimate flows versus unnecessary ones.
- Do not log or store sensitive report data beyond investigation needs.

Reporting API behavior and report support can differ across browsers. Never treat the absence of reports as proof that a policy definitely has no impact.

After addressing legitimate integrations, switch to `Cross-Origin-Opener-Policy` for enforcement.

## 10. Deploying COOP on the server

COOP is a response header, so it must be configured at the layer actually serving HTML responses. It can be set at the application, web server, reverse proxy, or CDN.

Example header for an app wanting cross-origin window isolation:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

Nginx example:

~~~nginx
add_header Cross-Origin-Opener-Policy "same-origin" always;
~~~

Depending on framework and architecture, use equivalent middleware or configuration. Ensure the header is returned on all relevant top-level responses, including callback pages, login pages, and routes served via CDN.

### 10.1 Configuring by route group

Not every route shares the same requirements. For example:

| Route group | Requirement | COOP considerations |
|---|---|---|
| Main application | Isolate from cross-origin openers | Consider `same-origin` |
| Page opening OAuth popup | Must retain `unsafe-none` popup | Consider `same-origin-allow-popups` if compatible |
| OAuth callback page | Needs to exchange results with opener | Must inspect callback policy and navigation chain |
| Standalone documentation page | Needs no opener | Consider `same-origin` or `noopener-allow-popups` per goal |
| Legacy integration page | Depends on cross-origin popups | Use Report-Only to evaluate first |

Do not apply the exact same header to all routes without checking business flows. A CDN-wide header could inadvertently apply to the callback route and prevent popups from completing.

### 10.2 Verifying live responses

Use DevTools Network or an HTTP tool to check:

~~~bash
curl -I https://app.example.test/
~~~

Look for the header:

~~~http
Cross-Origin-Opener-Policy: same-origin
~~~

Inspect responses after redirects as well. A header on the initial page does not guarantee the final callback response carries the intended policy.

## 11. Safe rollout workflow

A rollout workflow can follow these steps:

1. Inventory all `window.open()` flows, `target="_blank"` links, and integrated popups.
2. Identify which flows require `window.opener`, `WindowProxy`, or `postMessage`.
3. Inspect current COOP headers on opener, popup, and callback pages.
4. Enable `Cross-Origin-Opener-Policy-Report-Only` with the planned policy.
5. Collect reports and manually test critical flows.
6. Choose the appropriate COOP value per route group.
7. Enforce the header and verify responses after redirects.
8. Test `window.opener`, `popup.closed`, message handshakes, and business outcomes.
9. If cross-origin isolation is required, configure COEP and audit all cross-origin resources.
10. Monitor post-release errors and keep a rollback path to the prior policy if legitimate integrations break.

Do not enable `same-origin` across the entire application before understanding popup and callback flows. A minor response header change can break login or checkout even while page content appears to load normally.

## 12. Testing COOP in the browser

### 12.1 Basic opener check

Create two lab pages on different origins. Have page A open page B with `window.open()`. In page B, check:

~~~js
console.log(window.opener);
~~~

Vary COOP on pages A and B, then observe when `opener` remains intact and when it is severed.

### 12.2 Checking the returned WindowProxy

In page A:

~~~js
const popup = window.open(
  "https://b.example.test/popup",
  "coop-lab"
);

setTimeout(() => {
  console.log({
    hasHandle: popup !== null,
    appearsClosed: popup ? popup.closed : null
  });
}, 1000);
~~~

Test different policies on both A and B. Record cases where `popup.closed` reflects a severed reference even though the popup remains open.

### 12.3 Checking redirect chains

Build a lab flow:

~~~text
App page A
    |
    | window.open()
    v
Provider B
    |
    | redirect
    v
Callback C on app A
~~~

Vary COOP on A, B, and C. Observe the exact point where the opener relationship is severed. This is especially important for OAuth, because the callback may carry headers different from the starting page.

### 12.4 Checking postMessage

If the popup still holds a reference, try sending a message with an exact origin. Verify the receiver checks:

- `event.origin`.
- `event.source`.
- `type` and `version`.
- Pending request ID.
- Server-confirmed transaction state.

If COOP severs the opener relationship, note that the current protocol depends on window relationships and requires an alternative architecture.

### 12.5 Checking cross-origin isolation

Configure:

~~~http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
~~~

Then check:

~~~js
console.log(window.crossOriginIsolated);
~~~

If the value is `false`, inspect live headers, cross-origin resources, CORS/CORP, COEP, and Permissions Policy. Do not inspect only the COOP header.

## 13. Common deployment mistakes

### 13.1 Enabling same-origin without testing OAuth

Login popups can be placed in a separate BCG. The opener loses its handle or fails to receive callback messages. Test the entire redirect chain before enforcing.

### 13.2 Assuming same-origin-allow-popups preserves all popups

This value only relaxes specific cases, notably `unsafe-none` popups. Popups with incompatible COOP can still be isolated.

### 13.3 Treating noopener-allow-popups as a boundary between same-origin apps

It severs the opener relationship, but does not isolate cookies, storage, service workers, or same-origin requests. Separate origins are required if application isolation is the goal.

### 13.4 Configuring COOP only on the main page

Callback routes, login pages, or post-redirect responses can use different headers and alter the BCG. Check every top-level response in the flow.

### 13.5 Using popup.closed to determine whether the user closed the popup

COOP can cause `WindowProxy` to appear closed when the relationship is severed. Use independent server-side business state and verified callbacks.

### 13.6 Thinking COOP alone enables cross-origin isolation

Cross-origin isolation generally requires `COOP: same-origin` together with a compatible COEP and additional conditions. Verify `crossOriginIsolated`.

### 13.7 Assuming COOP prevents XSS or CSRF

COOP does not sanitize data, block malicious scripts on the page, or authenticate requests. Use appropriate defenses such as output encoding, safe DOM APIs, Trusted Types, CSP, CSRF tokens, `SameSite` cookies, and server-side authorization.

### 13.8 Skipping Report-Only

Enforcing immediately can break popups or SSO. Use Report-Only and test real flows before switching to enforcement.

## 14. Practice exercises

Perform these on lab pages you control. Never use real accounts or live payment flows.

### Exercise 1: Comparing COOP values

Create two lab origins A and B. Have A open B using `window.open()`. Test combinations of `unsafe-none`, `same-origin`, and `same-origin-allow-popups`. Record:

- `window.opener` in B.
- `popup.closed` value in A.
- Ability to send `postMessage`.
- Cases where the two pages share or split BCGs per browser behavior.

### Exercise 2: Testing same-origin-allow-popups

Configure page A with `same-origin-allow-popups` and open an `unsafe-none` page B. Verify the popup handle and message handshake. Then add an incompatible COOP header to B and observe the change.

### Exercise 3: Simulating an OAuth redirect

Create three lab pages: opener, provider, and callback. Provider redirects to callback. Vary COOP on the callback and note when the opener relationship is severed. Propose how to complete the flow without relying on a handle if policy requires splitting BCGs.

### Exercise 4: Report-Only

Configure `Cross-Origin-Opener-Policy-Report-Only: same-origin` and a Reporting API endpoint. Open lab popups, inspect reports, and identify which integrations would break upon switching to enforcement.

### Exercise 5: Cross-origin isolation

Configure COOP `same-origin` and COEP `require-corp`. Check `crossOriginIsolated`, then add a cross-origin resource lacking CORS/CORP and observe the error. Fix the resource response to satisfy the policy.

## 15. Cross-Origin-Opener-Policy review checklist

- [ ] Top-level routes requiring COOP are identified.
- [ ] Popups, OAuth, payments, and opener-dependent flows are inventoried.
- [ ] Impacts of each COOP value are understood.
- [ ] `same-origin` is not assumed compatible with all popups.
- [ ] `same-origin-allow-popups` is used only where `unsafe-none` popups must be preserved and tested.
- [ ] Browser support for `noopener-allow-popups` has been evaluated.
- [ ] Response headers on main pages, redirects, and callbacks are verified.
- [ ] `window.opener`, `WindowProxy`, and `popup.closed` have been tested.
- [ ] `postMessage` still validates origin, source, and schema.
- [ ] Report-Only was used prior to enforcement where existing integrations exist.
- [ ] If cross-origin isolation is required, COEP is configured alongside COOP.
- [ ] `window.crossOriginIsolated` is verified at runtime.
- [ ] COOP is not treated as an authorization mechanism or boundary between same-origin apps.
- [ ] Configuration is verified across target browsers.

## 16. Self-check questions

**1. What is COOP?**

COOP is an HTTP response header that lets a top-level document control sharing a Browsing Context Group with other documents and affects opener relationships.

**2. What is the role of a Browsing Context Group?**

It groups browsing contexts that can share certain window relationships. COOP can instruct the browser to place a document into a new group.

**3. What is the default COOP value?**

`unsafe-none`, meaning the document does not actively request COOP isolation.

**4. How does same-origin affect cross-origin popups?**

It generally causes cross-origin popups to open in a new BCG, severing the opener relationship and causing the opener's `WindowProxy` reference to no longer work as before.

**5. When should same-origin-allow-popups be used?**

When an application needs stronger isolation yet still must open `unsafe-none` popups—such as certain OAuth or payment flows needing to keep a reference.

**6. How does noopener-allow-popups differ from same-origin-allow-popups?**

`noopener-allow-popups` severs the relationship between the current document and its own opener, even if same-origin; it can still open `unsafe-none` popups per its own rules.

**7. Does COOP prevent XSS?**

No. COOP controls browsing context relationships; XSS requires output encoding, safe DOM APIs, Trusted Types, and appropriate CSP.

**8. Why can popup.closed be misleading?**

When COOP splits a BCG, the `WindowProxy` reference may appear closed even while the popup window remains visible.

**9. Is COOP alone enough to enable SharedArrayBuffer?**

No. Typically `COOP: same-origin`, a compatible COEP, and other cross-origin isolation conditions are required. Check `crossOriginIsolated`.

**10. Does Report-Only block BCG sharing?**

No. It only reports incompatibilities under the planned policy; enforcement is what applies group splitting.

## Summary

COOP controls relationships between top-level documents via Browsing Context Groups. `same-origin` increases isolation but can break cross-origin popups; `same-origin-allow-popups` supports certain `unsafe-none` popups; `noopener-allow-popups` severs the relationship with the document's own opener. Test all popup and redirect flows, use Report-Only before enforcing, and pair COOP with COEP when the application requires cross-origin isolation.

## References

- [MDN: Cross-Origin-Opener-Policy (COOP) header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy)
- [HTML Standard: Cross-origin opener policies](https://html.spec.whatwg.org/multipage/browsers.html#the-coop-headers)
- [web.dev: Making your website cross-origin isolated](https://web.dev/articles/coop-coep)
