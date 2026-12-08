# Why Browsers Need Sandboxing

> **Chapter:** The Big Picture  
> **Scope:** Web application security in the browser — boundaries between the operating system, browser processes, origins, and embedded content. This forms the foundation for understanding Same-Origin Policy (SOP), CORS, cookies, XSS, CSRF, clickjacking, CSP, Trusted Types, and security headers.

## 1. What Privileges Is a Web Page Actually Granted?

When visiting a web page, we allow the browser to download HTML, CSS, JavaScript, images, and various resources from the network and process them on our machine. That content may come from a trusted provider, a third-party advertisement, a tampered link, or an attacker-controlled page. Regardless of where it comes from, the browser still needs to **render the page and run legitimate web functionality** without letting that content by default control the computer or read data from other websites.

Imagine a spoofed page sending JavaScript with the following intentions:

- Reading every file in the home directory or stealing passwords stored in the operating system.
- Accessing the DOM and login data of an open banking tab.
- Silently turning on the camera, microphone, or accessing precise location.
- Arbitrarily controlling the parent window, redirecting the page, or opening swarms of ad popups.

If all of these were allowed simply because a user opened a URL, the web could not serve as a platform running content from multiple parties. **Sandboxing** is a core part of the solution: placing low-trust code and documents into a restricted environment, allowing boundary crossings only through controlled mechanisms.

Importantly, there are **multiple distinct boundaries**. The process sandbox protects the operating system; the Same-Origin Policy protects data between origins; the `iframe` sandbox restricts an embedded document. They complement one another, rather than replacing each other.

## 2. What Is a Sandbox, and Who Does It Protect?

In security, a *sandbox* is an execution environment granted fewer privileges than the host environment. Content inside it can compute, render UI, and use permitted APIs, but cannot arbitrarily cross boundaries to perform sensitive operations.

The browser's threat model starts from the assumption: **content loaded over the network may be malicious, even when it looks like a normal website**. The browser must balance two goals: running enough functionality for web applications to work, and limiting the impact if malicious HTML/JavaScript—or even a vulnerability in the web engine itself—is exploited.

For example, a web-based spreadsheet needs to manipulate data cells, draw charts, and send requests to the application's server. It does not need permission to read the entire disk or control other processes. The corresponding design principle is **least privilege**: grant only the permissions truly needed and require a checking intermediary when attempting sensitive operations.

Some components also provide *isolation* even without carrying the name "sandbox." Therefore, when reading technical documentation, ask clearly: **what object is isolated, from which resources, by what boundary, and who decides exceptions?**

## 3. Common Security Boundaries in the Browser

| Boundary | What is restricted | Typical prevention | Should not be misunderstood as |
| --- | --- | --- | --- |
| **OS/process-level sandbox** | Processes handling web content and privileged operations | Code inside the renderer directly accessing arbitrary OS resources | An authorization mechanism across all web accounts |
| **Same-Origin Policy (SOP)** | Scripts/documents from one origin relative to data of another origin | A script on page A directly reading the DOM or protected responses of page B | A ban on sending all requests or embedding any cross-origin resources |
| **Process/site isolation (Site Isolation and related mechanisms)** | Content from different sites in memory/processes, depending on the browser | Reducing blast radius when a content-handling process is compromised | A guarantee that every iframe or every origin always has its own process |
| **HTML `iframe sandbox`** | A specific embedded document | Scripts, forms, popups, retaining origin, top-level navigation… unless granted | A protection mode automatically applied to every iframe |
| **API permissions and Permissions Policy** | APIs such as camera, microphone, location, features inside iframes | Using sensitive features beyond permissions granted by the user or policy | A replacement for the process sandbox or server-side authorization checks |

These layers appear at different points along a page's execution path. A request may be sent over the network while JavaScript is still blocked from reading the response; an iframe may run scripts while being prevented from opening popups; a renderer may draw the UI while being blocked from directly reading arbitrary files.

## 4. Process Sandbox: Why JavaScript Does Not Become an OS Program

Modern browsers use a multi-component/multi-process architecture with different privilege levels. A common conceptual model includes:

1. **Higher-privilege coordinator component** managing tabs, navigation, resource access permissions, and operations requiring control.
2. **Renderer** parsing content and executing JavaScript, laying out pages, and handling the DOM. This is where untrusted web data is routinely touched.
3. **OS sandboxing mechanisms** restricting which syscalls, resources, and capabilities the renderer can use directly.
4. **Controlled communication channels** allowing the renderer to request needed services. The service provider must check context and permissions before fulfilling requests.

```mermaid
flowchart TB
    Web["HTML, CSS, JavaScript from network"] --> R["Renderer: processes untrusted content"]
    subgraph Boundary["Process sandbox boundary"]
      R
    end
    R -->|"Requests via controlled API/IPC"| B["Higher-privilege browser component"]
    B -->|"Checks policy and permissions"| OS["OS resources, devices, files"]
    R -. "No arbitrary direct OS access" .-> OS
```

This diagram illustrates the principle only; process counts, process names, sandbox policies, and separation granularity vary across browsers, platforms, and versions. Do not assume every tab has exactly one renderer or every origin has exactly one process.

**The key takeaway:** if a page exploits a bug in web-content processing code, malicious code still has to escape the sandbox or abuse a privileged interface to reach protected OS resources. Sandboxing reduces blast radius; it does not guarantee every implementation bug is harmless. That is why keeping browsers updated and reducing attack surface remain essential.

Site Isolation solves a different part of the same problem: attempting to keep content belonging to different sites out of shared execution/memory regions where supported. This helps limit the impact of renderer bugs and supports protecting cross-site data. The **process sandbox** asks "what can the renderer do to the OS?", whereas **site isolation** asks "what execution environment can content from different sites share?"

## 5. Origin: Why Two Web Pages Cannot Freely Read Each Other's Data

An OS sandbox is not enough. If two pages both run validly in the browser yet one page reads the other's data, passwords, emails, and user profiles can still leak without touching the operating system.

The browser uses the concept of an **origin**, consisting of the triple **scheme + hostname + port**. The URLs below illustrate how it is determined:

| URL | Relationship to `https://app.example.com/dashboard` | Reason |
| --- | --- | --- |
| `https://app.example.com/profile` | Same origin | Same scheme, hostname, effective port |
| `http://app.example.com/` | Cross origin | Different scheme |
| `https://api.example.com/` | Cross origin | Different hostname |
| `https://app.example.com:8443/` | Cross origin | Different port |

The default port for HTTPS is `443`; writing `:443` or omitting it does not change the origin. **Site** is a different concept from origin, typically based on scheme and *registrable domain*. For instance, `https://app.example.com` and `https://api.example.com` are cross-origin yet can be same-site. This distinction matters when studying `SameSite` cookies and site isolation.

### What Does Same-Origin Policy Allow and Prevent?

Suppose a user is logged into `https://bank.example.com`. When they open `https://news.example.net`:

- JavaScript on the news site **cannot directly read** the DOM, JavaScript variables, or protected responses of the banking tab merely because both tabs are open in the same browser.
- The browser can still **send certain cross-origin requests** or load certain embedded resources, depending on request type, policy, and other defenses. Sending a request is different from letting scripts read the response body.
- If two documents genuinely need to exchange data, they can use a mechanism designed for cross-origin communication such as `postMessage`, accompanied by checks on origin, source, and data structure.

For example, a script on `https://app.example.com` tries to call an API at `https://api.example.com`:

```js
fetch("https://api.example.com/account")
  .then((response) => response.json())
  .then((data) => console.log(data))
  .catch((error) => console.error("Unable to read response:", error));
```

This is a **cross-origin** request. Under CORS, the API server must return an appropriate header, such as `Access-Control-Allow-Origin: https://app.example.com`, for the browser to let `app.example.com`'s JavaScript read the response. Depending on the method/headers, the browser may send an extra *preflight* check request first. For requests carrying credentials, there are additional CORS conditions regarding credentials and allowed origins.

CORS is a policy for **sharing data with scripts in the browser**, not a user authentication system. The API must still verify the login session, per-resource access permissions, and input data. Seeing a CORS error also does not prove the request never left the browser; you need to inspect the request type and the Network panel to evaluate it.

### Intentional Cross-Origin Communication

An application can embed a partner widget and exchange messages via `postMessage`. The following example **assumes the iframe retains the partner's real origin** (not turned into an opaque origin by `sandbox`):

```html
<iframe id="partner" src="https://widget.partner.example.com/" title="Partner widget"></iframe>
<script>
  const frame = document.querySelector("#partner");
  const partnerOrigin = "https://widget.partner.example.com";

  frame.addEventListener("load", () => {
    frame.contentWindow.postMessage({ type: "PING" }, partnerOrigin);
  });

  window.addEventListener("message", (event) => {
    if (event.origin !== partnerOrigin) return;
    if (event.source !== frame.contentWindow) return;
    if (!event.data || event.data.type !== "PONG") return;

    console.log("Received valid response from widget");
  });
</script>
```

The widget side must also verify `event.origin` before processing. `targetOrigin` must be the expected origin; never use `"*"` when sending sensitive data. Checking `event.source` helps bind the sender to the expected iframe, though it does not replace authentication and message payload validation.

## 6. `iframe sandbox`: Narrowing Permissions for an Embedded Document

An `iframe` allows page A to display document B inside its UI. A regular iframe **does not automatically have the same restricted permission set as when the `sandbox` attribute is added**. SOP still applies to cross-origin iframes, but the embedded page can perform many browser-supported actions within its own context.

The `sandbox` attribute applies an extra set of restrictions to the embedded document:

```html
<iframe
  src="https://widget.partner.example.com/"
  title="Third-party content"
  sandbox
></iframe>
```

With an empty `sandbox`, capabilities such as running scripts, submitting forms, opening popups, and navigating the top-level page are restricted according to the corresponding *sandbox flags*. The content is also placed into a separate **opaque origin** unless `allow-same-origin` is granted. An opaque origin does not mean "the partner's real origin renamed"; it has concrete consequences for same-origin access, storage, and messaging.

We can re-grant **only each needed capability** using tokens:

```html
<!-- Allow JS execution while keeping other sandbox restrictions. -->
<iframe
  src="https://widget.partner.example.com/"
  title="Widget requiring JavaScript"
  sandbox="allow-scripts"
></iframe>
```

| Token | Primary effect when added to `sandbox` |
| --- | --- |
| `allow-scripts` | Allows scripts to execute inside the iframe |
| `allow-forms` | Allows form submission |
| `allow-popups` | Allows creating popups, though popups may still inherit restrictions unless other appropriate permissions are granted |
| `allow-same-origin` | Does not force the document into an opaque origin solely due to sandboxing; normal origin rules continue to apply |
| `allow-top-navigation-by-user-activation` | Allows top-level navigation conditioned on user activation |

Do not grant tokens just because an iframe feature "doesn't work." Find the exact permission required and grant the minimal set. In particular, **avoid combining `allow-scripts` and `allow-same-origin` for iframe content that shares the parent page's origin**: a same-origin document can manipulate the iframe element in the parent page and effectively bypass the sandbox upon reload. For third-party content, you still need to assess trust level before granting broad permissions.

`sandbox` and the `allow` attribute are not synonymous. For example, `allow="camera"` (Permissions Policy) governs the ability to use the camera API inside the iframe; it does not remove script or origin restrictions imposed by `sandbox`, and user permission may still need to be granted separately.

### Small Experiment: Two Iframes, One Difference

Save the following snippet to **a separate HTML file to test in a learning environment** and open it in a browser. Both iframes display the same button; only the second iframe is granted `allow-scripts`:

```html
<!doctype html>
<html lang="vi">
  <meta charset="utf-8">
  <title>Thử nghiệm iframe sandbox</title>
  <h1>So sánh sandbox flags</h1>

  <p>1. Không cấp quyền chạy script:</p>
  <iframe
    title="Sandbox chặn JavaScript"
    sandbox
    srcdoc="<button onclick='document.body.textContent=&quot;Script đã chạy&quot;'>Bấm thử</button>"
  ></iframe>

  <p>2. Chỉ cấp quyền chạy script:</p>
  <iframe
    title="Sandbox cho phép JavaScript"
    sandbox="allow-scripts"
    srcdoc="<button onclick='document.body.textContent=&quot;Script đã chạy&quot;'>Bấm thử</button>"
  ></iframe>
</html>
```

**Expected result:** the first button does not execute the JavaScript handler; the second button changes the iframe content to "Script đã chạy". In the DevTools Console, the browser typically reports script execution being blocked due to sandbox flags. The example intentionally uses `srcdoc` and omits `allow-same-origin`; do not conclude from this experiment that the second iframe is allowed to read the parent page's DOM.

When embedding real documents, evaluate the content source and application policy. Do not use an iframe sandbox to directly view content that could harm servers or real accounts; the test above only checks a single browser boundary.

## 7. Sandboxing Does Not Replace Application Defense Layers

A properly functioning sandbox still does not stop all web attacks. Each security layer must address its own class of risk.

| Risk | Why sandbox/SOP alone is insufficient | Appropriate application-level defenses |
| --- | --- | --- |
| **XSS** | Scripts injected by an attacker into **the application's own origin** can run with that origin's web privileges; SOP does not distinguish "good scripts" from "bad scripts" in the same origin | Context-aware escaping/encoding, avoiding dangerous DOM sinks, input controls, CSP, Trusted Types when appropriate |
| **CSRF** | The browser can send certain cross-origin requests with matching cookies; SOP generally blocks reading responses rather than blocking request side effects by default | CSRF tokens, `Origin`/`Referer` checks where appropriate, `SameSite`, avoiding state-changing operations via GET |
| **Clickjacking** | Your website can be embedded by another party inside an iframe to deceive user clicks; a sandbox on an iframe you create does not decide who may embed **your page** | CSP `frame-ancestors` and, when compatibility requires, `X-Frame-Options` |
| **Cookie/session exposure** | Cookies are automatically sent by the browser according to domain/path scope and related policies; SOP is not a complete session-control suite | `HttpOnly`, `Secure`, `SameSite` cookies, server-side session management and permission checks |
| **API permission abuse / phishing** | A page can persuade users to grant permissions or enter secrets; a sandbox cannot determine user intent on its own | Request permissions only when needed, Permissions Policy, clear UX, authentication defenses, and user awareness |
| **Browser vulnerability exploitation** | Sandboxes can have bugs, or code can exploit a privileged intermediary service | Keep browsers and OS updated, reduce privileges, and maintain defense in depth |

For example, a server has a money-transfer endpoint accepting a `POST` along with a session cookie. An external page may be unable to read the response due to SOP/CORS, but that **does not automatically prove** the transfer request was not sent or processed. The server must verify state-changing intent with CSRF protection and check authorization. Conversely, if an application page suffers from XSS, malicious code can call same-origin APIs with the user's session privileges; the OS sandbox still works, yet application data remains at risk of abuse.

Regarding clickjacking, the response of a page that needs to prevent embedding can declare:

```http
Content-Security-Policy: frame-ancestors 'none'
```

This header tells the browser that the document must not be placed inside another page's frame. It differs fundamentally from `iframe sandbox`, which is declared by the **embedding** page for the child document. `X-Frame-Options: DENY` is a traditional header with a similar effect within its supported scope.

## 8. Reading Browser Errors to Identify the Right Boundary

When a feature does not work, do not lump every error together as "blocked by sandbox." Each signal points to a different layer:

| Observation in DevTools | Typically relates to | Investigation direction |
| --- | --- | --- |
| “Blocked a frame with origin … from accessing a cross-origin frame” or `SecurityError` when accessing `contentDocument` | SOP | Check scheme/host/port; design `postMessage` if communication is needed |
| “Blocked script execution … sandboxed … 'allow-scripts' …” | HTML iframe sandbox | Check `sandbox` tokens and actual script requirements |
| “Blocked by CORS policy” | Cross-origin response-reading policy, sometimes with preflight | Inspect Network panel, request/response headers, and server-side CORS configuration |
| `getUserMedia()` denied | User permission, secure context, Permissions Policy, or API requirements | Check HTTPS, browser permissions, iframe `allow`, and the specific API |
| Page refused to render in iframe due to `frame-ancestors` | Policy of the **embedded** page | Inspect that page's CSP response; do not try to "fix" it by loosening iframe sandbox |

Exact messages vary across engines and versions. To diagnose accurately, record the parent and iframe origins, iframe attributes, request/response headers, API permission status, and Console messages. Do not enable overly broad CORS, remove `sandbox`, or disable browser protections just to make errors disappear.

## 9. How to Reason When Designing a Web Feature

Suppose an e-commerce platform wants to put a partner's product review widget on its checkout/product page:

1. **Identify data and trust levels.** The widget is third-party code; account data, shopping cart, and host-application tokens must have clear boundaries.
2. **Determine least privilege.** If the widget only needs to display content, it may not need JavaScript, popups, forms, or device permissions. If scripts must run, consider `sandbox="allow-scripts"` and test actual functionality.
3. **Define the communication channel.** If the widget needs to receive a product ID from the parent page, pass minimal data via `postMessage`; if the frame has an opaque origin, design the verification protocol carefully because `event.origin` may be `"null"`, not a real origin to compare safely.
4. **Protect the server side.** Host-application APIs must check session, authorization, CSRF protection, and proper CORS; never trust a request by default just because it came from a browser.
5. **Test failure cases.** Test widget errors, denied popups, cross-origin DOM access, cross-origin requests, user denial of API permissions, and unexpected navigation.

Deciding which permissions to grant an iframe must be based on specific functionality and content source. If the same feature can work with a smaller permission set, the smaller set generally reduces damage when content is replaced or exploited.

## 10. Remembering the Layered Model

- **Process sandboxing** limits the ability of web-processing code to directly affect the operating system and privileged resources.
- **Origin + SOP** limits content of one origin from reading protected data in another origin; **CORS** is the server mechanism for allowing cross-origin response sharing with scripts.
- **Site Isolation** and content separation mechanisms reduce blast radius across sites, though enforcement is not uniform across all browsers.
- **`iframe sandbox`** narrows the privileges of a child document; enable only needed tokens, and be especially cautious with combining `allow-scripts` and `allow-same-origin`.
- **Cookies, API permissions, and application defenses** address risks that sandboxing cannot solve on its own: XSS, CSRF, clickjacking, session abuse, and tricking users into granting permissions.

A useful question whenever encountering a browser security risk is: **“Who is trying to cross which boundary, and which mechanism is actually responsible for controlling that boundary crossing?”** Answering this question will help you choose SOP, CORS, CSP, Trusted Types, security headers, CSRF tokens, or `iframe sandbox` accurately in the upcoming lessons.
