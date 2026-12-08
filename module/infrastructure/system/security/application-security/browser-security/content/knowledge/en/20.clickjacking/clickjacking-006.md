# Transparent Overlay

> **Chapter:** Clickjacking  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

**Transparent overlay** is a technique commonly used in clickjacking: an attacker places a target web page inside an `iframe`, makes the frame nearly transparent, and aligns a real button or interactive area directly over a fake button visible to the victim. The user believes they are clicking the button on the current page, yet the browser sends the click to the content inside the iframe.

The danger is that the target page may still preserve the user's logged-in session. If the page allows itself to be embedded and the sensitive operation lacks an appropriate confirmation layer, a seemingly harmless click can trigger an action inside the account. This is a form of **UI redressing**: the interface is rearranged so users misunderstand where they are interacting.

The primary defense resides on the side of the page being protected: control which pages are allowed to embed it with CSP `frame-ancestors`, use `X-Frame-Options` for necessary compatibility, and require additional confirmation for high-impact actions. `SameSite` and CSRF tokens have their own roles; they do not replace anti-framing policies.

## 1. Learning Objectives

After this lesson, you can:

1. Describe clickjacking via transparent overlay and the role of the iframe.
2. Explain why the browser delivers clicks to the real frame even though the user sees a fake UI layer.
3. Identify the conditions under which clickjacking can affect a logged-in account.
4. Distinguish clickjacking from CSRF, phishing, and XSS.
5. Configure `frame-ancestors` to deny or restrict which origins may embed a page.
6. Understand the role and limitations of `X-Frame-Options`, `SameSite`, and JavaScript frame-busting.
7. Design sensitive action confirmation and test anti-framing layers.
8. Set up a harmless lab on test domains to observe a transparent overlay.

## 2. What Are Clickjacking and Transparent Overlay?

Clickjacking occurs when a user is tricked into interacting with a different element than the one they think they are clicking. In the transparent overlay technique, the attacker's page displays a decoy UI while the target page is placed in a transparent iframe positioned directly over the area where the user will click.

Conceptual UI illustration:

```text
What the user sees:
+--------------------------------------+
|             Video player page        |
|                                      |
|        [       PLAY       ]          |
|                                      |
+--------------------------------------+

How the browser actually stacks layers:
+--------------------------------------+
| Target page inside iframe            |
|        [ CONFIRM / ALLOW ]           |  <- receives the click
+--------------------------------------+
| Attacker's decoy page                |  <- visible underneath
+--------------------------------------+
```

The user sees the `PLAY` button, but browser hit-testing determines that the transparent iframe sits on top at those coordinates. The mouse event is dispatched to the real button inside the iframe. JavaScript on the decoy page does not need to read the target page's DOM; it only needs to create a layout that induces the user to misclick.

## 3. Why Does the Browser Still Forward Clicks Through a Transparent Layer?

Browsers separate **how an element is painted** from **which element receives interaction**. The CSS `opacity` property adjusts visual transparency, yet an element with `opacity: 0` can still participate in hit-testing and receive pointer events unless excluded from interaction by other means.

An iframe can be positioned above the decoy button using `position`, `z-index`, dimensions, and coordinates. If the iframe is nearly transparent, the user struggles to see it, yet the browser still treats the iframe's content as the topmost layer.

Elements typically used in this technique:

- An `iframe` loading the target page.
- `position: fixed` or `absolute` to place the iframe at the exact position.
- `z-index` to stack the iframe above the decoy UI.
- Very low or zero `opacity` to hide the iframe's visual content.
- Dimensions and alignment so the real control overlaps the area the user intends to click.

`pointer-events: none` on the iframe prevents it from receiving clicks, so it is not how a clickjacking overlay is constructed. The core requirement is that the iframe lies in the hit-testing path at the coordinates where the user clicks.

## 4. Layer Model in an Attack

```mermaid
flowchart TD
    A["Attacker-controlled decoy page"] --> B["Load target page in iframe"]
    B --> C["Position iframe above decoy button"]
    C --> D["Make iframe transparent"]
    D --> E["Align click target area"]
    E --> F["User clicks visible button"]
    F --> G["Browser hit-tests onto iframe"]
    G --> H["Target page receives click"]
    H --> I["Action occurs if application permits"]
```

A single click only produces an impact if the target page has an interactive element at that position and the action is accepted by the server. Clickjacking does not automatically bypass every confirmation step, automatically grant API permissions, or guarantee the action succeeds. However, it can make a user actively trigger a button they cannot see.

## 5. Conditions for Clickjacking to Have Impact

Risk assessment must consider multiple conditions:

1. **Target page permits framing:** the response lacks an appropriate anti-embedding policy, or the frame ancestor allowlist is overly broad.
2. **Victim visits the decoy page:** the decoy page can be opened via a link, ad, email, or another page.
3. **Victim has a valid session:** the browser holds cookies or credentials matching the request inside the iframe.
4. **A valuable action exists:** such as granting permissions, enabling features, changing settings, confirming transactions, or deleting data.
5. **UI can be aligned:** the attacker can align the real click region with the decoy region under specific viewport and layout conditions.
6. **Lack of additional confirmation:** the application does not require an explicit confirmation step or re-authentication for sensitive actions.

If any condition is absent, exploitability or impact may be reduced. For example, if the page blocks all ancestors with `frame-ancestors 'none'`, the browser does not render the page in the iframe; the decoy layer cannot overlay that page's button.

## 6. Role of Cookies and Login Sessions

Clickjacking typically targets interfaces where the victim is logged in. When the target page loads inside an iframe, the browser decides whether to send cookies based on cookie scope, `SameSite`, `Secure`, credentials, and privacy policies.

For cross-site iframes, `SameSite=Lax` or `Strict` cookies are generally not sent in embedded contexts; `SameSite=None` cookies require `Secure` and may still be blocked or partitioned depending on browser policies. If the decoy page and target are same-site yet cross-origin, SameSite rules may allow matching cookies to be sent.

You should not rely on browser third-party cookie blocking as an anti-clickjacking defense. Cookie policies vary across browsers and user preferences; same-site cross-origin still exists; public pages or unauthenticated actions can also be targeted. **Controlling framing on the target page's response is the direct defense layer.**

## 7. How Transparent Overlay Differs from CSRF, Phishing, and XSS

| Technique | How It Works | Does Attacker Need to Read Target DOM? |
| --- | --- | --- |
| Clickjacking | Tricks user into clicking real UI hidden beneath a decoy layer | No |
| CSRF | Causes browser to send credentialed requests without user intent | No |
| Phishing | Builds a fake UI to trick user into entering credentials or info | No need to read target page |
| XSS | Executes unintended script within the application's origin | Script runs in target context |

Clickjacking can combine with CSRF or phishing, yet is not synonymous with them. In clickjacking, the user genuinely interacts with an element inside the frame. Consequently, a CSRF token may still be present in the form and the request may be valid with respect to the token. CSRF defense remains essential for other flows, but does not substitute for preventing untrusted pages from embedding sensitive UIs.

CORS is also not an anti-clickjacking measure. CORS decides whether JavaScript on another origin may read a response; it does not prevent browsers from displaying a page inside an iframe.

## 8. Safe Lab: Observing a Transparent Overlay

Run this exercise only on two lab applications under your control, e.g., `https://app.lab.example.test` and `https://attacker.lab.example.test`. The target page should contain only a harmless button such as toggling a test label; do not use payment pages, real accounts, or external websites.

### 8.1 Target Page

The target page can display a lab button:

```html
<main>
  <h1>Target application in lab</h1>
  <button id="lab-action" type="button">Enable test label</button>
  <p id="lab-status">Unchanged</p>
</main>
<script>
  document.querySelector("#lab-action").addEventListener("click", () => {
    document.querySelector("#lab-status").textContent = "Lab button clicked";
  });
</script>
```

This is purely a local UI change, making no API calls and modifying no real data.

### 8.2 Simulated Decoy Page

On another lab page, create a fake button and place the target iframe over it. The example below uses only `.test` domains reserved for test environments:

```html
<main class="decoy">
  <h1>Interactive demo page</h1>
  <p>Click the button to continue viewing lab content.</p>
  <button class="fake-button" type="button">PLAY DEMO</button>

  <iframe
    class="target-frame"
    src="https://app.lab.example.test/clickjacking-demo"
    title="Test target page"></iframe>
</main>
```

```css
.decoy {
  position: relative;
  width: 720px;
  min-height: 420px;
}

.fake-button {
  position: absolute;
  left: 250px;
  top: 190px;
  width: 220px;
  height: 64px;
  z-index: 1;
}

.target-frame {
  position: absolute;
  left: 250px;
  top: 190px;
  width: 220px;
  height: 64px;
  opacity: 0.02;
  border: 0;
  z-index: 2;
}
```

If the button in the target page is aligned accurately, clicking the fake button actually routes to the iframe. In the lab, observe the target page's status to confirm hit-testing. If the target page carries anti-framing CSP, the iframe is blocked and the experiment no longer works.

### 8.3 What to Observe

- The Network tab shows the request loading the iframe document.
- The Console may show CSP `frame-ancestors` or `X-Frame-Options` errors.
- When framing is permitted, the click goes to the target page's button even though the frame's content is nearly invisible.
- When framing is blocked, the browser does not render the target page inside the iframe.

Do not add code that exfiltrates data, do not use forms that mutate real state, and do not target websites outside your control.

## 9. Primary Defense: CSP `frame-ancestors`

`frame-ancestors` is a CSP directive specifying which ancestors are allowed to embed the current document in `frame`, `iframe`, `object`, or `embed`. It is the modern and direct measure to prevent clickjacking.

### 9.1 Block All Embedding Pages

If the page does not need to be embedded:

```http
Content-Security-Policy: frame-ancestors 'none'
```

`'none'` denies all ancestors. This is usually the right choice for account, admin, payment, and sensitive action pages that do not need iframe integration.

### 9.2 Allow Only Same Origin

If the application only needs to embed itself:

```http
Content-Security-Policy: frame-ancestors 'self'
```

`'self'` allows same-origin ancestors. Origin includes scheme, host, and port; different subdomains are not automatically permitted.

### 9.3 Allow a Specific Portal

If the product needs to be embedded in a managed portal:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

Add only origins that are genuinely necessary. Avoid wildcards or allowlisting all subdomains if any hosts contain user-generated content, tenants, or third-party services.

### 9.4 Every Ancestor in the Frame Chain Must Comply

If the page sits inside multiple nested iframes, the browser checks the entire ancestor chain. Having the immediate frame permitted is insufficient if an upper ancestor does not match the policy. This prevents a trusted page from being embedded inside an untrusted page.

## 10. Key Technical Points of `frame-ancestors`

- Must be sent via the **`Content-Security-Policy` HTTP response header**.
- Declaring `frame-ancestors` via a `<meta http-equiv>` tag is not supported as an equivalent measure.
- Does not fall back to `default-src`; must be declared explicitly if you want to control framing.
- Accepts appropriate source expressions such as `'none'`, `'self'`, scheme, or host sources.
- When multiple enforcing CSP policies exist, browsers apply all of them; another policy cannot relax a stricter policy.
- Must be configured on the response of the **page to be protected**, not merely on the decoy page.

A common mistake is setting `frame-src 'none'` and thinking it stops others from embedding your page. `frame-src` controls which sources **the current page is allowed to load into frames**; `frame-ancestors` controls **who is allowed to embed the current page**. The two directives govern opposite directions.

## 11. `X-Frame-Options` for Compatibility

`X-Frame-Options` is a legacy HTTP response header supported by many browsers to restrict framing:

```http
X-Frame-Options: DENY
```

Or:

```http
X-Frame-Options: SAMEORIGIN
```

| Value | Meaning |
| --- | --- |
| `DENY` | Disallows displaying the page in a frame |
| `SAMEORIGIN` | Allows framing only from the same origin per browser implementation |
| `ALLOW-FROM` | Legacy allowlist mechanism, deprecated and inconsistently supported |

For modern applications, prioritize CSP `frame-ancestors`. You may keep `X-Frame-Options: DENY` or `SAMEORIGIN` as a compatibility layer if it aligns with your actual policy. If a cross-origin portal must be allowed, `X-Frame-Options` has no reliable multi-origin allowlist mechanism; evaluate target browser support and avoid letting a legacy XFO value accidentally block legitimate embedding flows.

Do not use `ALLOW-FROM` as a modern solution. Do not arbitrarily set multiple XFO values; browsers may handle them inconsistently.

## 12. JavaScript Frame-Busting Is Not the Primary Defense Layer

Some legacy applications use JavaScript to detect whether they are inside a frame:

```js
if (window.top !== window.self) {
  window.top.location = window.self.location;
}
```

This is the *frame-busting* technique. It can fail or be neutralized in many situations:

- The frame has a `sandbox` attribute restricting top-level navigation.
- Browsers enforce differing navigation policies and permissions.
- Multiple nested iframe layers exist or frame navigation occurs at different timing.
- JavaScript is disabled, errors out, or has not run yet before the user interacts.
- The page may render before the script detects and redirects.

Therefore, frame-busting should be viewed only as a supplementary compatibility measure in legacy systems. The browser needs to receive the anti-framing policy right in the response header to refuse rendering the frame before the user can interact.

## 13. Do `SameSite` and CSRF Replace Frame Protection?

No. The three mechanisms address different problems:

| Mechanism | Question Solved |
| --- | --- |
| `frame-ancestors` / `X-Frame-Options` | Which pages are allowed to embed this UI? |
| `SameSite` | Should cookies be sent in the current site context? |
| CSRF token / Origin check | Did the state-changing request originate from an authorized flow? |

A same-site yet cross-origin page may be allowed to receive cookies under SameSite rules and can still be embedded if `frame-ancestors` permits it. Conversely, a cross-site page might not receive cookies yet still display public content or induce a click on a sessionless element.

CSRF tokens are also not a complete anti-clickjacking layer. When a user clicks a button inside a real iframe, the application's form may already contain a valid CSRF token. Unwanted framing must be prevented and sensitive actions protected in context.

## 14. Protecting Sensitive Actions

Anti-framing policy is the first layer. For high-impact actions, additional confirmation designed so users clearly understand the action should be present:

- Display a dedicated confirmation screen naming the action, recipient account, amount, or modified resource.
- Require re-authentication or step-up authentication for high-risk actions.
- Use WebAuthn/passkeys with user verification when appropriate for the business flow.
- Bind confirmation to specific transaction details; avoid a generic "Confirm" button.
- Check permissions and business state on the server at execution time.
- Use out-of-band confirmation or dual-approval workflows for particularly critical actions if required by the risk model.

A confirmation modal placed inside the same iframe with the same overlay exposure can still be clickjacked. Confirmations must be designed alongside anti-framing policies; never assume adding one extra button is sufficient.

## 15. Allowing Controlled Embedding

Some products need to embed dashboards, charts, or widgets inside partner portals. In those cases, blocking all framing is not strictly required, but the allowlist must be managed as a trust boundary.

Principles:

1. Identify the exact allowed portal origins, including scheme, host, and port.
2. Verify the portal's ownership and security posture.
3. Allow only pages/routes needing embedding; admin, payment, or authentication pages can keep separate policies.
4. Avoid wildcard subdomains if tenants or users can control content there.
5. Test the entire ancestor chain, not just the immediate parent.
6. Audit periodically and revoke origins when integrations end.

Example:

```http
Content-Security-Policy: frame-ancestors https://portal.partner.example https://workspace.example
```

Only the specific listed origins are permitted as ancestors under the policy. If multiple customers must be supported, maintain a managed and verified configuration rather than reflecting the `Origin` header or automatically trusting all subdomains.

## 16. Iframe Attributes and Their Limitations

The `sandbox` attribute on an iframe can restrict capabilities of embedded content, such as scripts, forms, popups, or top-level navigation. However, in clickjacking, the attacker creates the iframe, so they can choose not to enable `sandbox` or re-grant needed permissions. Therefore, the target page cannot rely on the attacker sandboxing their own iframe.

If your own application embeds third-party content, use `sandbox` with minimal permissions and add tokens like `allow-scripts`, `allow-forms`, or `allow-same-origin` only when needed. Carefully evaluate combining `allow-scripts` and `allow-same-origin`, especially when the iframe is same-origin with the parent page.

`referrerpolicy`, `loading`, `allow`, and other iframe attributes do not replace `frame-ancestors`. The `allow` attribute primarily relates to Permissions Policy feature permissions within the frame; it is not an allowlist of origins permitted to embed the page.

## 17. Deploying Headers on the Server

For a page that does not need embedding, the response can contain:

```http
HTTP/1.1 200 OK
Content-Security-Policy: frame-ancestors 'none'; object-src 'none'; base-uri 'self'
X-Frame-Options: DENY
```

For a page allowing only same-origin:

```http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
```

These are header examples, not configurations to copy verbatim across all routes. Ensure:

- Headers are attached to actual HTML responses, including error responses or login pages if they also need protection.
- Reverse proxies/CDNs do not strip or overwrite the policy.
- Headers are not added solely to one route while other sensitive pages remain embeddable.
- Embeddable pages have distinct policies reviewed according to business requirements.
- Responses after redirects and final destination pages are verified.

## 18. Testing and Diagnostics

### 18.1 Inspect Response Headers

In DevTools → Network, select the target page's document response and check:

- Does `Content-Security-Policy` contain `frame-ancestors`?
- Does `X-Frame-Options` have an appropriate value?
- Are multiple CSP headers coming from the app, proxy, or CDN?
- Are headers missing on login pages, error pages, or other sensitive routes?

HTTP client tools can be used in authorized environments to inspect response headers, yet real browser results still need confirmation since redirects, cookies, and policies affect behavior.

### 18.2 Framing Test Matrix

| Parent Page | Target Page Policy | Expected Result |
| --- | --- | --- |
| Same origin | `frame-ancestors 'none'` | Blocked |
| Cross origin | `frame-ancestors 'none'` | Blocked |
| Same origin | `frame-ancestors 'self'` | Allowed |
| Cross origin | `frame-ancestors 'self'` | Blocked |
| Allowlisted origin | `frame-ancestors https://portal.example.com` | Allowed if entire ancestor chain matches |
| Non-allowlisted origin | Policy allowing only specific portal | Blocked |

### 18.3 Signs in Console

Browsers may log a violation indicating the page was refused display in a frame due to `frame-ancestors` or `X-Frame-Options`. Read the directive and ancestor URL to identify which origin was blocked. Do not rely solely on an empty iframe: network errors, TLS issues, redirects, or frame content can also leave an iframe blank.

## 19. Common Defense Mistakes

| Mistake | Why It Is Insufficient | Remediation |
| --- | --- | --- |
| Hiding the iframe only with CSS on the target page | Attacker controls the parent page and its CSS | Send `frame-ancestors` from the target server |
| Using `frame-src 'none'` to block others from embedding your page | That directive controls frames loaded by the current page | Use `frame-ancestors` |
| Placing `frame-ancestors` in a `<meta>` tag | This directive is not enforced via meta | Send CSP via HTTP response header |
| Relying solely on JavaScript frame-busting | Can be bypassed by `sandbox`/browser policies or timing | Use CSP and `X-Frame-Options` |
| Relying solely on `SameSite` | Same-site cross-origin and public pages remain embeddable | Block framing in the response |
| Relying solely on CSRF tokens | A real click inside the frame can submit a valid token | Combine frame protection and action confirmation |
| Allowing all `*.example.com` | May trust subdomains controlled by tenants/third parties | Exact allowlist of required origins |
| Protecting only the main page | Login, confirmation, or error routes may still be embeddable | Inventory and protect every sensitive page |
| Adding XFO `SAMEORIGIN` when a cross-origin portal is needed | May block legitimate integrations on XFO-enforcing browsers | Design a clear CSP allowlist and compatibility strategy |

## 20. Anti-Transparent-Overlay Review Checklist

- [ ] Identified pages that do not need embedding and set `frame-ancestors 'none'`.
- [ ] Pages needing same-origin embedding use an appropriate policy such as `frame-ancestors 'self'`.
- [ ] Partner portals are allowlisted by exact origin, with an owner and justification.
- [ ] `frame-ancestors` is sent via HTTP response header, not placed in `<meta>`.
- [ ] `frame-src` is not confused with `frame-ancestors`.
- [ ] Entire ancestor chain and nested iframes have been checked.
- [ ] `X-Frame-Options` is configured compatibly (`DENY`/`SAMEORIGIN`) where appropriate.
- [ ] `ALLOW-FROM` or JavaScript frame-busting is not used as the primary protection layer.
- [ ] `SameSite` cookies and CSRF are evaluated as separate layers.
- [ ] Sensitive actions have explicit confirmation, step-up, or transaction binding when needed.
- [ ] Headers are present on login pages, error pages, and all sensitive routes.
- [ ] Responses behind proxy/CDN, redirects, and on target browsers have been verified.
- [ ] Labs/tests exist confirming unauthorized frames are genuinely blocked by the browser.

## 21. Self-Check Questions

1. Which element does transparent overlay cause the user to click, and why?
2. Does `opacity: 0` stop an iframe from receiving pointer events?
3. What conditions allow clickjacking to modify account data?
4. How does clickjacking differ from CSRF? Why do CSRF tokens not replace frame protection?
5. How does `frame-ancestors` differ from `frame-src`?
6. Why must `frame-ancestors` be sent via HTTP headers?
7. Is `X-Frame-Options: SAMEORIGIN` suitable if embedding from a cross-origin portal is required?
8. Why should you not rely on `SameSite` or browser third-party cookie blocking to prevent clickjacking?
9. When allowing a partner portal to embed a page, how should the ancestor chain and ownership be checked?
10. What measures should protect sensitive actions even after framing policy is configured?

## 22. Key Takeaways

Transparent overlay places a nearly transparent iframe over a decoy interface. The user sees a fake button, yet the browser dispatches the click to a real element on the target page. If the target page allows itself to be embedded, the user has a valid session, and the action lacks additional confirmation, clickjacking can trigger unintended actions.

Control framing directly in the target page's response with CSP `frame-ancestors` (`'none'`, `'self'`, or an exact origin allowlist), retain `X-Frame-Options` when compatibility is needed, and protect sensitive operations separately. `SameSite`, CSRF tokens, CORS, and JavaScript frame-busting solve different problems. **The browser must refuse to render the page inside an unauthorized frame before the decoy UI layer ever has a chance to redirect the click.**
