# What Is Clickjacking

**Clickjacking** (also known as **UI redressing**) is a type of attack that makes users believe they are clicking one UI element, while the actual action is sent to another element that is hidden or disguised. A common approach is for the attacker to embed the target application's page inside a **transparent iframe**, placing the iframe over a fake button or link that the victim sees. When the user clicks, the browser routes the event to the content inside the iframe.

Clickjacking exploits user trust in the UI and the fact that browsers allow one page to be embedded inside another. The attacker does not necessarily need to read the iframe's DOM or bypass the Same-Origin Policy (SOP); they only need to get the user to interact with the real UI currently rendered by the browser. The consequences can include enabling an option, granting permissions, publishing a post, changing settings, or confirming a sensitive action.

This lesson belongs to the **Clickjacking** chapter in the **Browser Security** module (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`). The content situates clickjacking within the boundary between the browser, origin, cookies, and web applications; distinguishes it from CSRF/XSS; and introduces anti-embedding defenses such as CSP `frame-ancestors` and `X-Frame-Options`.

## 1. Learning Objectives

After this lesson, you can:

1. Explain clickjacking and UI redressing using an overlaid iframe scenario.
2. Describe how the browser routes mouse/touch interactions to an element inside an iframe.
3. Distinguish cross-origin content reading permissions under SOP from the ability to embed and interact via the UI.
4. Distinguish clickjacking from CSRF and XSS, and recognize cases where these attack types are combined.
5. Configure CSP `frame-ancestors` and `X-Frame-Options` to control who is allowed to embed a page.
6. Distinguish `frame-ancestors` from `frame-src`, `iframe sandbox`, and other security headers.
7. Explain why JavaScript frame-busting, SameSite cookies, and CSRF tokens do not replace anti-framing measures.
8. Inspect embeddability using DevTools and practice a safe lab on localhost.

## 2. Clickjacking Mechanism

Suppose a user is logged in to `account.example.com`. This page has an **Allow application to access account** button. The attacker creates a page with a fake lure such as "Click to claim your prize", and places an iframe containing the account page directly over the fake button. The iframe is nearly transparent so the user does not notice it.

When the victim clicks the visible button, the click coordinates fall on the real button inside the iframe. The browser executes the interaction on the target application's document, and session cookies may be sent according to the active cookie policy.

### 2.1. Typical Attack Flow

~~~mermaid
sequenceDiagram
    actor V as Victim
    participant B as Browser
    participant A as Attacker page
    participant T as Target page
    V->>B: Log in to target page
    B->>T: GET /account
    T-->>B: Account page + session cookie
    V->>B: Open attacker page
    B->>A: GET /bait
    A-->>B: HTML with transparent iframe overlaid on fake button
    B->>T: Render target page inside iframe
    V->>B: Click visible fake button
    B->>T: Route click to real button in iframe
    T->>T: Process action in victim's session
~~~

Notable point: the attacker may not know the content inside the iframe. They can position the iframe based on observed UI dimensions or target an action with a stable position. The browser still processes the click according to hit-testing and layer stacking order.

### 2.2. Transparent Iframe and Fake UI Layer

A test page might use CSS like the following:

~~~css
.bait {
  position: absolute;
  z-index: 1;
}

.target-frame {
  position: absolute;
  z-index: 2;
  opacity: 0.01;
  pointer-events: auto;
}
~~~

`opacity: 0.01` makes the iframe nearly invisible while still receiving mouse interactions. `z-index` places the iframe on a layer above the fake button. `pointer-events: auto` allows the iframe to receive pointer events. In a real attack, the attacker may adjust dimensions, position, lure content, and display timing to increase the likelihood that the user clicks the exact target area.

Not all clickjacking uses a transparent iframe. UI redressing can use multiple UI layers, popup windows, fake content, drag-and-drop zones, or touch interfaces.

## 3. Common Forms of Clickjacking

| Type | How It Works | Example Consequence |
| --- | --- | --- |
| **Classic iframe overlay** | The target page's iframe is made transparent and overlaid on a fake button | User accidentally enables a setting |
| **Likejacking** | Real "Like", "Follow", or social interaction buttons are placed under a fake prompt | User interacts with content they did not intend to select |
| **Cursorjacking** | Displays or offsets a fake cursor to mislead about the true click position | User thinks the cursor is in a different location |
| **Drag-and-drop redressing** | A real drag-and-drop zone is overlaid or aligned with a fake zone | User drags data or drops a file onto a different target |
| **Tapjacking on touch devices** | UI is aligned so a tap triggers another component | User accidentally grants permission or confirms |
| **Nested-frame UI redressing** | Multiple iframe layers are nested to obscure the target page | Hard to tell which page actually receives the interaction |

Variants can be combined with phishing, social engineering, CSRF, or abuse of permission-granting flows. The names differ, but the common principle is **the user sees one UI and interacts with another**.

## 4. Conditions for Clickjacking to Occur

A clickjacking scenario typically requires several conditions:

1. The target page allows another page to embed it in an iframe or similar browsing context.
2. The user can access the target page, usually with an active login session or pre-granted state.
3. The attacker can create an overlaid/aligned UI so the user clicks or taps the target element.
4. The action can be performed via UI interaction without a sufficiently strong independent confirmation step.

Not every embeddable page is easily exploitable. However, if a sensitive page can be embedded and critical actions require only a single click, the risk must be taken seriously.

### 4.1. SOP Does Not Prevent Clickjacking

The Same-Origin Policy (SOP) restricts how a document reads or manipulates data of a document from another origin. For example, `attacker.example` generally cannot read the DOM inside an iframe displaying `account.example.com`.

However, **SOP does not forbid cross-origin page embedding by default**. The browser can still load and render the target page inside an iframe. The parent page cannot read the iframe's DOM, yet it can still position the iframe in the layout, overlay other elements on top, and induce the user to interact with it.

Therefore:

- Not being able to read cross-origin DOM does not mean a page cannot be embedded.
- CORS is not a mechanism to prevent an iframe from being displayed.
- Preventing clickjacking requires controlling the framing permissions of the target page itself.

### 4.2. Cookies and Login State

If the target page uses session cookies, the browser may send cookies when loading the iframe or making requests inside the iframe, depending on `SameSite`, `Secure`, third-party cookie policies, and site context. Some browsers block or partition third-party cookies, but you should not rely on this behavior as a clickjacking defense.

Two subdomains with different origins that are still same-site also require separate consideration. A SameSite policy may still allow cookies in certain same-site contexts; thus a less-trusted same-site page can still pose a framing risk if a sensitive page allows it to embed.

## 5. How Does Clickjacking Differ from CSRF and XSS?

All three attack categories can lead to state changes, yet they exploit different weaknesses:

| Criterion | Clickjacking | CSRF | XSS |
| --- | --- | --- | --- |
| Primary weakness | User is deceived about the UI/interaction | Server trusts a cookie-bearing request without verifying intent | Untrusted data is executed as script |
| User role | Usually tricked into clicking/tapping/dragging | May require no interaction | May only require opening a page with the payload |
| How action is sent | Interaction with real UI that is hidden or disguised | Browser sends cross-site request | Script runs in the application's origin |
| SOP | Does not need to read cross-origin DOM | Does not block all outbound requests | Same-origin script has SOP permission to read data |
| Primary defense | CSP `frame-ancestors`, X-Frame-Options | CSRF token, SameSite, Origin/Fetch Metadata | Safe DOM APIs, output encoding, CSP, Trusted Types |

### 5.1. Does a CSRF Token Replace Clickjacking Protection?

No. In clickjacking, the user may be interacting with the real page loaded in an iframe. The real page has already rendered the form and a valid CSRF token; the victim's click can submit the form along with that token. A CSRF token proves the request belongs to the application flow that issued the token, but it does not prove the user actually saw the intended UI when clicking.

Conversely, anti-framing with `frame-ancestors` does not replace CSRF tokens for requests that can be sent from other cross-site forms or requests.

### 5.2. XSS Can Combine with Clickjacking

XSS allows an attacker to execute script within the application's origin, thereby modifying the UI or controlling the DOM directly. Clickjacking usually does not require XSS; it exploits the fact that the target page can be embedded and interacted with by the user. If an application both has XSS and allows framing, the risk level can increase further.

## 6. Primary Defense: CSP `frame-ancestors`

`Content-Security-Policy` includes the **`frame-ancestors`** directive to specify which origins are allowed to embed the current document in an iframe, frame, object, or embed according to CSP rules.

Example:

~~~http
Content-Security-Policy: frame-ancestors 'none'
~~~

This directive forbids any other page from embedding the document. It is the appropriate choice for account pages, admin pages, settings pages, and pages with no need to be embedded.

### 6.1. Common Policies

| Policy | Meaning | Use Case |
| --- | --- | --- |
| `frame-ancestors 'none'` | Disallows any ancestor from embedding the page | Login, account, admin, and payment pages |
| `frame-ancestors 'self'` | Allows only same-origin documents to embed the page | Applications requiring internal iframes |
| `frame-ancestors 'self' https://portal.example.com` | Allows same-origin and a specific portal origin | Integration with a managed portal |
| `frame-ancestors https://portal.example.com https://admin.example.net` | Allows only the listed origins | Controlled cross-origin integration |

Example allowing a partner portal:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
~~~

Declare exact scheme, host, and port when needed. Do not use broad wildcards like `https:` or `*` just to make an iframe work; doing so can allow unwanted pages to embed the application.

### 6.2. Every Ancestor in the Frame Chain Must Be Allowed

If the target page sits inside multiple nested iframes, the browser checks the entire ancestor chain. If even one ancestor does not match the policy, the browser blocks rendering the document in the frame.

Example:

~~~text
portal.example.com
  └── wrapper.partner.example
        └── app.example.com
~~~

If `app.example.com`'s CSP allows only `portal.example.com` but not `wrapper.partner.example`, embedding may be blocked. When designing integrations, you must know the exact full parent chain.

### 6.3. `frame-ancestors` Must Be Sent via HTTP Response Header

Placing the directive in a meta tag has no effect:

~~~html
<!-- Has no effect for frame-ancestors -->
<meta http-equiv="Content-Security-Policy" content="frame-ancestors 'none'">
~~~

Configure it on the HTTP response of the document to protect:

~~~http
HTTP/1.1 200 OK
Content-Type: text/html; charset=utf-8
Content-Security-Policy: frame-ancestors 'none'
~~~

`frame-ancestors` does not fall back to `default-src`. If you want to prohibit framing, you must declare this directive explicitly.

### 6.4. `frame-ancestors` and `frame-src` Are Opposite Directions

| Directive | Who Controls It? | Question Answered |
| --- | --- | --- |
| `frame-ancestors` | The page being loaded | Which pages are allowed to embed me? |
| `frame-src` | The page embedding the iframe | Which sources am I allowed to load iframes from? |

Example:

~~~http
Content-Security-Policy: frame-src https://video.example.com; frame-ancestors 'none'
~~~

The page can embed video from `video.example.com`, but the page itself cannot be embedded into another page's iframe. Configuring `frame-src` alone does not protect the page from clickjacking.

## 7. `X-Frame-Options` for Compatibility

`X-Frame-Options` is a legacy HTTP response header used to restrict whether a document can be displayed inside a frame:

~~~http
X-Frame-Options: DENY
~~~

Common values:

| Value | Meaning |
| --- | --- |
| `DENY` | Disallows rendering the document in a frame |
| `SAMEORIGIN` | Allows framing only from the same origin according to browser rules |
| `ALLOW-FROM` | Legacy origin allowlist mechanism, deprecated and not consistently supported |

### 7.1. When to Use `DENY` or `SAMEORIGIN`?

- Use `DENY` if the page does not need to be embedded anywhere.
- Use `SAMEORIGIN` if the application only needs to embed the page within the same origin.
- If you need to allow one or more partner origins, use CSP `frame-ancestors` with a specific list; `X-Frame-Options` does not provide an equivalent multi-origin allowlist mechanism.

### 7.2. Combining CSP and `X-Frame-Options`

In modern browsers supporting CSP `frame-ancestors`, this directive takes precedence for framing decisions; `X-Frame-Options` may be ignored when `frame-ancestors` is present. Both can be sent to support older browsers, but you must ensure they do not conflict.

Example for a page that disallows embedding:

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

Example allowing only same-origin:

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

If CSP allows a cross-origin portal while `X-Frame-Options` is `SAMEORIGIN`, older browsers that only understand XFO may block that portal. Clearly define compatibility requirements and test on real browsers.

Do not use `ALLOW-FROM` as a new allowlist solution. Do not set multiple different XFO values expecting the browser to automatically pick the strictest policy.

## 8. Why Is JavaScript Frame-Busting Not Enough?

Some legacy applications use JavaScript to detect whether they are running inside an iframe:

~~~js
if (window.top !== window.self) {
  window.top.location = window.self.location;
}
~~~

This approach is commonly called **frame-busting**. It can be useful as a secondary layer in legacy environments, but it should not be the primary defense because:

- JavaScript may be disabled or fail to run before the user interacts.
- The parent page can use the `sandbox` attribute to restrict top-level navigation.
- Nested iframes and navigation edge cases can complicate frame-busting logic.
- Attackers can exploit timing, popups, or browser navigation handling.
- A broken script or one blocked by CSP can disable the mechanism.

**Use the HTTP response headers CSP `frame-ancestors` or `X-Frame-Options`.** The browser enforces framing policy before the user interacts with embedded content.

## 9. Do Other Mechanisms Replace Anti-Framing?

| Mechanism | Replaces `frame-ancestors`? | Explanation |
| --- | :---: | --- |
| SameSite cookie | No | Reduces some cross-site cookie sending; does not prevent the document from being embedded or overlaid |
| CSRF token | No | Verifies request is bound to session; clickjacking can still make a user submit a form with a valid token |
| CORS | No | Controls cross-origin response reading and preflight; does not decide whether a page can be displayed in an iframe |
| SOP | No | Restricts cross-origin data reading; does not forbid embedding by default |
| `frame-src` | No | Controls which iframes your own page loads |
| `iframe sandbox` | No | Restricts capabilities of iframe content embedded by the parent; not a policy preventing others from embedding your app |
| CSP `frame-ancestors` | Yes | Controls which ancestors are allowed to embed the document |
| X-Frame-Options | Yes, for legacy capabilities | Anti-framing header mechanism with DENY/SAMEORIGIN |

### 9.1. What Does `iframe sandbox` Do?

The `sandbox` attribute on an iframe is set by the **embedding page** to restrict the embedded content—for example restricting scripts, form submission, popups, or top-level navigation unless corresponding permissions are granted.

It is useful when your application embeds untrusted content. However, if your application is the target page and an attacker embeds it, the attacker controls the iframe attributes on the parent page. Therefore, a sandbox chosen by the attacker is not a defense the target application can rely on.

## 10. Reducing Impact for Sensitive Actions

Anti-framing via response headers is the primary defense layer. For high-impact actions, applications should add controls so that a single click is unlikely to cause unintended changes:

1. Require re-authentication or step-up authentication before critical actions.
2. Clearly display the target object, amount, permissions, or scope to be modified.
3. For sensitive transactions, use an independent confirmation channel displaying transaction details; avoid merely asking "Are you sure?" in the same UI that could be overlaid.
4. Separate permission grants or security changes into flows with explicit confirmation.
5. Record audit events and send notifications to the user after critical changes.
6. Provide the ability to revoke permissions or terminate sessions when anomalous operations are detected.

A standard confirmation dialog on the same page can still be clickjacked if that page is embeddable and the dialog can be aligned/overlaid. Step-up measures must ensure the user sees and confirms the right details in a trustworthy context.

Do not use a second confirmation button as the sole defense. Combine framing policy, re-authentication, and risk-based transaction confirmation.

## 11. Anti-Clickjacking Header Configurations

### 11.1. Page That Disallows Embedding

~~~http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
~~~

This is the appropriate configuration for most account, admin, login, and payment pages with no embedding needs.

### 11.2. Page Allowed to Be Embedded Only Same-Origin

~~~http
Content-Security-Policy: frame-ancestors 'self'
X-Frame-Options: SAMEORIGIN
~~~

Use only when the application genuinely has internal iframe flows and all same-origin pages share the same trust boundary.

### 11.3. Page Embedded by a Partner Portal

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
~~~

With this configuration, CSP3 browsers allow ancestors matching the listed origin. `X-Frame-Options` has no equivalent syntax to allow a specific origin; do not add `SAMEORIGIN` if older browsers need to embed from a cross-origin portal.

### 11.4. Per-Route Configuration

An application may have different requirements:

| Page Group | Recommended Policy |
| --- | --- |
| Login / account / security settings | `frame-ancestors 'none'` |
| Internal page embedded in same-origin dashboard | `frame-ancestors 'self'` |
| Widget for partner portal | Allowlist exact portal in `frame-ancestors` |
| Public content designed to be embedded | Allowlist necessary parents; review data and permissions separately |

Avoid configuring a broad allowlist for the entire application if only a few routes need to be embedded. Set headers on responses per page or route group, while keeping policies consistent for pages with the same sensitivity level.

## 12. Hands-On: Verifying Clickjacking on Localhost

This lab uses **Node.js 18 or higher**, with no external packages required. The lab creates two distinct origins using two ports:

- `http://localhost:3000`: page simulating a prize claim lure.
- `http://localhost:3001`: target page with a demo button.

The attacker page places a nearly transparent iframe over the lure button. When the iframe is allowed to embed, clicking the lure actually presses the button inside the target page. Then enable the anti-framing headers and observe the browser blocking the iframe.

The lab only logs a demo action in the terminal; it uses no real accounts, cookies, or actions.

### 12.1. Create the `clickjacking-lab.mjs` File

~~~js
import { createServer } from 'node:http';

const victimPage = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Victim demo</title>
  <style>
    body { margin: 0; font: 16px sans-serif; }
    button { width: 260px; height: 90px; font-size: 18px; }
    p { padding: 12px; }
  </style>
</head>
<body>
  <button id="target">Xác nhận thao tác demo</button>
  <p id="status">Chưa có thao tác.</p>
  <script>
    document.querySelector('#target').addEventListener('click', async () => {
      document.querySelector('#status').textContent = 'Nút thật trong trang mục tiêu đã được click.';
      await fetch('/action', { method: 'POST' });
    });
  </script>
</body>
</html>`;

const attackerPage = `<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <title>Clickjacking demo</title>
  <style>
    body { font: 16px sans-serif; padding: 20px; }
    #stage { position: relative; width: 340px; height: 150px; margin-top: 20px; }
    #bait {
      position: absolute; left: 0; top: 0;
      width: 260px; height: 90px;
      z-index: 1; font-size: 18px;
      background: #f2d36b; border: 2px solid #8b6b00;
    }
    #target-frame {
      position: absolute; left: 0; top: 0;
      width: 260px; height: 90px;
      z-index: 2; opacity: 0.01;
      border: 0; pointer-events: auto;
    }
    .controls { display: flex; gap: 8px; flex-wrap: wrap; }
  </style>
</head>
<body>
  <h1>Nhận phần thưởng demo</h1>
  <p>Nhấn nút bên dưới để xem hiệu ứng.</p>
  <div class="controls">
    <button id="unprotected">Tải trang không có bảo vệ</button>
    <button id="protected">Tải trang có frame protection</button>
  </div>
  <div id="stage">
    <button id="bait">Nhấn để nhận quà</button>
    <iframe id="target-frame" title="Demo target page"
      src="http://localhost:3001/unprotected"></iframe>
  </div>
  <p>Trang iframe gần như trong suốt nằm trên nút giả. Mở DevTools để quan sát.</p>
  <script>
    const frame = document.querySelector('#target-frame');
    document.querySelector('#unprotected').addEventListener('click', () => {
      frame.src = 'http://localhost:3001/unprotected';
    });
    document.querySelector('#protected').addEventListener('click', () => {
      frame.src = 'http://localhost:3001/protected';
    });
    document.querySelector('#bait').addEventListener('click', () => {
      alert('Đây là nút giả của trang demo.');
    });
  </script>
</body>
</html>`;

createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost:3001').pathname;

  if (path === '/unprotected' || path === '/protected') {
    const headers = {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    };

    if (path === '/protected') {
      headers['Content-Security-Policy'] = "frame-ancestors 'none'";
      headers['X-Frame-Options'] = 'DENY';
    }

    res.writeHead(200, headers);
    res.end(victimPage);
    return;
  }

  if (path === '/action' && req.method === 'POST') {
    console.log('[victim] Demo action received from iframe click.');
    res.writeHead(204, { 'Cache-Control': 'no-store' });
    res.end();
    return;
  }

  res.writeHead(404);
  res.end('Not found');
}).listen(3001, () => {
  console.log('Victim: http://localhost:3001');
});

createServer((req, res) => {
  if (req.url === '/') {
    res.writeHead(200, {
      'Content-Type': 'text/html; charset=utf-8',
      'Cache-Control': 'no-store',
    });
    res.end(attackerPage);
    return;
  }
  res.writeHead(404);
  res.end('Not found');
}).listen(3000, () => {
  console.log('Attacker demo: http://localhost:3000');
});
~~~

### 12.2. Run the Lab

Run:

~~~bash
node clickjacking-lab.mjs
~~~

Open `http://localhost:3000`:

1. Ensure the iframe is loading `/unprotected`.
2. Move the cursor over and click the yellow **Nhấn để nhận quà** button.
3. The target page inside the nearly transparent iframe receives the click; the terminal displays the log `[victim] Demo action received...`.
4. In DevTools → Elements, select the iframe and temporarily change `opacity` to `1` to see the real button beneath the fake button.
5. Click **Tải trang có frame protection**. The browser blocks the target page from rendering in the iframe because the response includes `frame-ancestors 'none'` and `X-Frame-Options: DENY`.
6. Open DevTools → Console to inspect the framing policy violation message.

### 12.3. Why Do Two Ports Create Two Origins?

`http://localhost:3000` and `http://localhost:3001` share the same scheme and hostname but have different ports, so they are **two different origins**. SOP prevents the attacker page from reading the target iframe's DOM, yet the browser can still render the iframe if the response does not forbid framing.

The lab does not need CORS to display the iframe and uses no authentication cookies. The goal is to demonstrate that embedding and click routing can still occur even when the parent cannot read cross-origin content.

### 12.4. Try Other Policies

In the `/protected` response, replace `frame-ancestors 'none'` with:

~~~http
Content-Security-Policy: frame-ancestors 'self'
~~~

Because the attacker and victim use two different ports, the iframe is still blocked. Only when both parent and child share the same origin will `'self'` allow it.

Try removing CSP and keeping:

~~~http
X-Frame-Options: DENY
~~~

to observe the XFO compatibility mechanism. Then test `SAMEORIGIN` and compare. Do not use `ALLOW-FROM` for new configurations.

### 12.5. Lab Limitations

- This is a UI simulation, with no login, session cookies, or real transactions.
- The lab uses HTTP localhost for ease of execution; production should use HTTPS.
- Console behavior and blocking messages may vary across browsers/versions.
- Do not include third-party URLs or accounts in the lab; test only on the two local servers.

## 13. Anti-Clickjacking Review Checklist

When reviewing a web application:

1. **Inventory sensitive pages:** login, account, admin, settings, permission grants, payments, and transaction confirmations.
2. **Inspect response headers:** do all pages needing protection have CSP `frame-ancestors` or `X-Frame-Options`?
3. **Choose a strict policy:** use `'none'` if embedding is unnecessary; `'self'` or a specific origin allowlist when product requirements demand it.
4. **Check the entire ancestor chain:** if allowing a portal, identify every intermediate iframe layer.
5. **Do not use meta tags:** `frame-ancestors` must be sent via HTTP response header.
6. **Distinguish directives:** `frame-src` controls iframes your page loads; `frame-ancestors` controls who can embed your page.
7. **Align XFO:** if using XFO for older browsers, ensure it does not conflict with CSP; avoid `ALLOW-FROM`.
8. **Do not rely on frame-busting:** JavaScript detection is only a secondary layer, not a header replacement.
9. **Check cookies/site boundaries:** do not treat SameSite or third-party cookie blocking as anti-framing protection.
10. **Protect sensitive actions:** require re-authentication, display details, and use independent confirmation when risk requires it.
11. **Test across multiple browsers:** open the page from an untrusted origin, same origin, same-site subdomain, and nested iframes.
12. **Check all responses:** login pages, error pages, redirects, and routes with sensitive content all need appropriate policies.

## 14. Misconceptions to Avoid

| Misconception | Correct Understanding |
| --- | --- |
| "SOP prevents other pages from embedding my website." | SOP restricts reading cross-origin data; framing must be controlled separately. |
| "Not being able to read an iframe means it can't be clicked." | The browser still routes clicks to elements inside the iframe even when the parent cannot read its DOM. |
| "CORS blocks clickjacking." | CORS does not decide whether a page may be displayed in an iframe. |
| "CSRF tokens prevent all clickjacking." | The real page in the iframe may already contain a valid token; the victim's click still submits that form. |
| "SameSite cookies are enough." | SameSite reduces some cross-site requests but does not prevent framing and does not cover all same-site contexts. |
| "`frame-src` protects a page from being embedded." | `frame-src` controls iframes the current page loads; `frame-ancestors` controls who may embed the current page. |
| "Meta CSP can be used for `frame-ancestors`." | This directive must be sent via an HTTP response header. |
| "JavaScript frame-busting is sufficient." | Scripts can be disabled, sandboxed, or bypassed by timing; use CSP/XFO. |
| "A confirmation dialog always prevents clickjacking." | A same-page dialog can also be aligned/overlaid; sensitive actions require appropriate independent confirmation. |
| "An attacker-placed `iframe sandbox` protects the target page." | Sandbox is a restriction applied by the parent to embedded content; the target page must set its own frame policy via response headers. |

## 15. Self-Assessment Questions

**Question 1.** What is clickjacking and why is it also called UI redressing?

**Suggested answer:** An attacker makes users think they are interacting with one UI element while the browser actually sends the click to another element that is hidden or disguised.

**Question 2.** Why does SOP not prevent cross-origin iframe overlays?

**Suggested answer:** SOP restricts a parent from reading a cross-origin DOM, but does not by default forbid the browser from loading and displaying that page in an iframe or routing clicks to content inside it.

**Question 3.** Which header is the primary measure to forbid all pages from embedding a document?

**Suggested answer:** CSP `frame-ancestors 'none'`; `X-Frame-Options: DENY` can be added for legacy browser compatibility.

**Question 4.** How does `frame-src` differ from `frame-ancestors`?

**Suggested answer:** `frame-src` restricts the iframe sources that the current page loads; `frame-ancestors` restricts the parent pages allowed to embed the current document.

**Question 5.** Why do CSRF tokens not replace frame protection?

**Suggested answer:** The user may be interacting with the real form inside an iframe; that form already has a valid token. Clickjacking deceives the UI, whereas the token only verifies that the request is tied to the session.

**Question 6.** When should `frame-ancestors 'self'` be used instead of `'none'`?

**Suggested answer:** When the product genuinely requires same-origin pages to embed the document; if there is no such need, `'none'` has a smaller permitted surface.

**Question 7.** Why should you not rely solely on JavaScript frame-busting?

**Suggested answer:** Scripts may fail to run, be restricted by sandbox, or be affected by timing/nested frames. CSP/XFO headers are enforced directly by the browser before the user interacts.

## References

- W3C — [Content Security Policy Level 3: frame-ancestors](https://www.w3.org/TR/CSP3/#directive-frame-ancestors).
- MDN — [CSP: frame-ancestors](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Content-Security-Policy/frame-ancestors), [X-Frame-Options](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/X-Frame-Options).
- OWASP — [Clickjacking Defense Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Clickjacking_Defense_Cheat_Sheet.html).
- OWASP — [Clickjacking](https://owasp.org/www-community/attacks/Clickjacking).
- MDN — [Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy), [iframe sandbox](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe#sandbox).
