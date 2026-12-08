# Browser Process in the Web Security Model

## 1. What Is the Browser Process?

When opening a web page, the browser does not simply download HTML and execute JavaScript inside a single all-privileged program. Modern browsers typically divide work across multiple **operating system (OS) processes**, each with its own address space and privilege level. In a multi-process architecture, the **browser process** is the coordinator for critical browser activities: managing windows/tabs, navigation, the frame tree, the lifecycle of renderers, and certain privileged decisions regarding permissions, devices, or browser data.

A web page's HTML, CSS, and JavaScript are typically processed inside a **renderer process**. That content comes from the network and may contain malicious code; therefore, the renderer is normally placed inside a **sandbox** to restrict direct access to operating system resources. The browser process serves as coordinator and enforces checks that cannot be safely delegated entirely to the renderer.

This article uses **Chromium/Chrome** for illustration because its architecture is widely documented. Firefox, Safari, and Chrome builds on other platforms may divide processes and services differently. Process names, sandbox levels, and actual process counts are not part of web standards.

**Lesson objectives:**

- Distinguish the browser process, renderer processes, and service processes such as network/GPU.
- Understand the trust boundary between untrusted web content and privileged browser components.
- Explain why **origin**, **site**, and **process** are three different concepts.
- Describe the browser process's role in navigation, cross-site frames, permissions, and inter-process communication.
- Connect process architecture to Same-Origin Policy (SOP), CORS, Site Isolation, XSS, CSRF, clickjacking, and defense layers such as CSP and Trusted Types.

## 2. Multi-Process Architecture Overview

The following diagram is a conceptual model, not a fixed diagram for every browser version:

```mermaid
flowchart TB
    U["User: tabs, address bar, permissions"] --> B["Browser process<br/>Navigation, frame tree, permissions, and process lifecycle"]
    B <--> |"Validated IPC"| R1["Renderer A (sandboxed)<br/>DOM, CSS, JavaScript"]
    B <--> |"Validated IPC"| R2["Renderer B (sandboxed)<br/>DOM, CSS, JavaScript"]
    B <--> N["Network service/process<br/>HTTP(S), connections, policy-governed cookies"]
    B <--> G["GPU process/service<br/>Graphics tasks"]
    N --> W["Server on the network"]
    R1 -. "postMessage via managed channel" .-> R2
```

| Component | Typical responsibilities | Security perspective |
|---|---|---|
| **Browser process** | Manages tabs/windows, navigation, frames, process lifecycle; decides or brokers privileged operations | Must treat data and requests from renderers as untrusted; verifies sender, permissions, and context |
| **Renderer process** | Parses and renders documents, runs JavaScript, operates the DOM and many Web APIs | Processes potentially attacker-controlled content; constrained by sandbox and web policies |
| **Network service/process** | Handles connections, network requests and responses, and request/cookie checks | Network resources and credentials must be controlled by origin, site, request mode, and policies |
| **GPU process/service** | Supports graphics and compositing | Isolates graphics and driver code from other components |
| **Utility/service process** | Performs specialized tasks, depending on platform and implementation | Reduces the amount of privileged functionality co-located in one process |

**Note:** The table describes **logical roles**. Some functionality may belong to a dedicated service process or be coordinated through the browser process; you should not infer that every HTTP request, cookie, or CORS check is handled directly by code running in the browser process.

### 2.1. Why Not Run Web Pages Inside the Browser Process?

Suppose a web page from `https://evil.example` exploits a JavaScript engine vulnerability and gains control of the renderer. If the renderer could freely read files, access devices, or steal cookies of every site, the impact would spread across the entire machine. Combining multi-process architecture with sandboxing reduces that risk:

1. Web page code runs in a lower-privilege renderer.
2. When privileged operations are needed, the renderer must go through APIs or **IPC (Inter-Process Communication)** channels.
3. The receiving component on the browser side verifies the request, caller, associated frame/origin, and policies before executing.
4. Renderer separation mechanisms and Site Isolation add layers of protection when code execution inside a renderer is compromised.

This boundary supports the principles of **least privilege** and **defense in depth**. It does not make the browser process invulnerable; an IPC validation bug on the privileged side can still lead to a **sandbox escape**.

### 2.2. The Browser Process Is a Privilege Boundary, Not a "JavaScript Runner"

A JavaScript call like `navigator.geolocation.getCurrentPosition(...)` originates from code running in a renderer, yet location access must depend on a secure context, user permission, and browser policy. A renderer cannot simply claim "the user granted permission". Likewise, displaying an authentic browser permission dialog should not be spoofed by a web page and blindly trusted by the system.

An accurate statement is: **the browser process coordinates sensitive decisions, while individual Web APIs may be implemented across multiple components or services**.

## 3. Origin, Site, and Process: Three Easily Confused Separation Layers

Confusing these three concepts leads to wrong conclusions about SOP, CORS, and whether an iframe can read its parent page's contents.

### 3.1. Origin: Security Identity Under Web Standards

For standard HTTP(S) URLs, origin is defined by the tuple **scheme + host + port**. Two documents are same-origin when these three components match under web platform rules.

| URL A | URL B | Same origin? | Why |
|---|---|---|---|
| `https://app.example.com/a` | `https://app.example.com/b` | Yes | Scheme, host, and default port are identical |
| `https://app.example.com` | `https://api.example.com` | No | Different host |
| `https://app.example.com` | `http://app.example.com` | No | Different scheme |
| `https://app.example.com` | `https://app.example.com:8443` | No | Different port |

For `data:`, `blob:`, `file:`, and sandboxed documents, origin rules have special behaviors. Do not rely solely on hostname to infer origin.

**Same-Origin Policy** constrains many data read/modify operations across origins, such as accessing a cross-origin iframe's DOM. It is a web platform policy and must still be enforced even if two documents happen to run in the same OS process.

### 3.2. Site: A Unit Tied Closer to Domain Relationships

In the **schemeful same-site** context, an HTTP(S) URL's site is generally tied to its scheme and **registrable domain** (eTLD+1, determined using the Public Suffix List). Thus:

- `https://shop.example.com` and `https://api.example.com`: **cross-origin yet same-site**.
- `https://shop.example.com` and `https://login.example.org`: **cross-site**.
- `http://shop.example.com` and `https://shop.example.com`: **different schemeful site**.
- Differing ports can make two URLs cross-origin without making them cross-site.

The site concept plays a role in **SameSite cookies** and in many **Site Isolation** decisions, though the exact algorithm depends on the specific mechanism under consideration.

### 3.3. Process: An Operating System Boundary

A **process** is an execution unit provided by the operating system. Pages and frames are mapped to renderer processes depending on the browser's architecture, isolation policy, compatibility requirements, and available resources.

**No web standard rule says "every origin always has exactly one renderer process".** Multiple frames can share a renderer; the same site can also span multiple renderers; sites requiring separation may be placed by the browser into different renderers. Browsers may also reuse or replace processes in certain cases.

| Boundary | Question to answer | Typical mechanisms |
|---|---|---|
| **Origin** | May this script read/modify that document's data? | SOP, CORS, Web API permissions |
| **Site** | Are two URLs considered same-site under a specific policy? | SameSite cookies, certain Site Isolation policies |
| **Process** | Does code run in the same OS address space? | Renderer allocation, sandbox, memory isolation |
| **Browser ↔ renderer** | What may web code ask privileged components to do? | IPC, permission checks, frame/origin checks, sandbox |

A **process boundary** does not automatically grant or revoke SOP permissions. An **origin boundary** also does not by itself guarantee that two pages are separated into two processes.

## 4. How Does the Browser Process Manage Navigation?

Consider a user typing `https://bank.example` into the address bar:

1. **Navigation initiation:** The browser process receives the URL open action or frame navigation request, associating it with the relevant tab and frame.
2. **Checks and placement:** The browser applies navigation constraints and determines the appropriate execution environment; a new renderer may be needed when switching sites.
3. **Resource loading:** The network service handles the corresponding network work, coordinating redirects, cookies, and request/response policies.
4. **Document commit:** When navigation is permitted to commit, the browser binds the new document to the chosen frame and renderer. The actual flow also depends on navigation type, caching, service workers, and optimizations.
5. **Rendering:** The renderer parses HTML, constructs DOM/CSSOM, executes scripts per policy, and displays content.

This flow prevents a malicious page's renderer from unilaterally deciding that it will become a frame with access to another site's data. Decisions about **who owns a frame, where a frame is navigating, and which requests are allowed** must be protected at the trust boundary.

### 4.1. Cross-Site Iframes and OOPIF

Suppose a page has:

```text
https://shop.example.com (parent page)
└── iframe: https://pay.example.net (payment frame)
```

In Chromium with Site Isolation enabled, a cross-site iframe can be placed in a different renderer from its parent page. This mechanism is commonly called **Out-of-Process Iframe (OOPIF)**. The browser process maintains the frame structure across processes and coordinates navigation, compositing, focus, and necessary messages.

Placing the iframe in a separate process **does not break embedding functionality**: the two frames can still communicate through permitted APIs such as `postMessage`. Conversely, even if two iframes reside in the same process, SOP must still block DOM access between disallowed origins.

### 4.2. What Does Site Isolation Protect Against?

**Site Isolation** aims to reduce the risk of data from one site appearing in the execution space of a renderer processing another site's content. Combined with request/response and IPC checks, this isolation mitigates the impact of certain renderer compromises and side-channel attacks.

However, Site Isolation does not solve every threat:

- If a trusted application suffers from **XSS**, malicious script can run **inside the application's own origin**; separating processes between sites does not automatically protect that origin's data.
- If a state-changing endpoint lacks **CSRF** protection, the browser can still send certain valid cross-site requests at the network level; renderer isolation does not replace CSRF tokens.
- If an application has server-side logic, authorization, or authentication flaws, the browser process cannot fix the application on its behalf.

## 5. IPC: Both Communication Channel and Trust Verification Point

**IPC** is the mechanism allowing processes to exchange information. In Chromium, many calls are packaged through structured interfaces and messages; details like Mojo are implementation-specific.

An attacker-controlled renderer can send malformed requests, forge operation ordering, or try to use identifiers belonging to another frame. Therefore, checks in privileged components must answer:

- Which process, frame, and document did the request originate from? Does that object still exist?
- Which origin/site does this frame actually belong to, and does that privilege match the request?
- Has the user granted permission; do Permissions Policy, sandbox, and secure context apply?
- Are input data, object types, state ordering, and resource ownership valid?

**Thought experiment:** You cannot trust a plain text field `origin: "https://bank.example"` supplied by the renderer itself to allow reading credentials. The receiving side must verify against trusted frame/document state maintained by the browser.

This is the key distinction between **a renderer executing UI logic** and **the browser process/privileged services verifying whether a sensitive action is valid**.

## 6. How Does the Browser Process Relate to Web Policies?

Process architecture is one layer of defense; web policies are other layers. When building applications, understand how they complement each other.

| Policy/Mechanism | Primary goal | Relationship to the browser process |
|---|---|---|
| **Same-Origin Policy (SOP)** | Limits script access to cross-origin data/DOM | Must be enforced regardless of process mapping; browser-side boundaries help govern data access |
| **CORS** | Lets servers specify which origins may read cross-origin responses in CORS-governed requests | Enforced by the browser's fetch/network stack; not a process-creation rule |
| **Site Isolation** | Reduces renderer memory sharing across sites requiring separation | Browser process coordinates frames and renderer assignment |
| **SameSite cookie** | Restricts sending cookies in cross-site contexts per cookie policy | Decision tied to request/site context, not purely process-based |
| **CSP, Trusted Types** | Reduces dangerous script injection/execution and abuse of DOM injection sinks | Applied at document/renderer level and related components; does not replace sandbox |
| **COOP, COEP, CORP** | Controls relationships between browsing contexts and embedding/sharing cross-origin resources | Can create additional isolation boundaries; should not be interpreted as a guarantee that every origin gets its own process |
| **Permissions Policy** | Restricts Web API features permitted in documents and iframes | Coordinates with browser/service permission and context checks |
| **CSP frame-ancestors / X-Frame-Options** | Restricts who may embed the page to reduce clickjacking | Checked during document load/embedding; independent of whether the iframe shares or has a separate process |

### 6.1. SOP Differs from CORS and Site Isolation

For example, `https://shop.example.com` executes:

```js
fetch("https://api.example.com/account", {
  credentials: "include"
})
  .then((response) => response.json())
  .then(console.log);
```

The two hosts are **cross-origin**. For JavaScript to read the response under normal CORS mode, the server must allow the calling origin through appropriate CORS headers. When using credentials, `Access-Control-Allow-Origin` must be the specific allowed origin, along with `Access-Control-Allow-Credentials: true`; wildcard `*` cannot be used to permit credentialed responses. Whether cookies are attached to the request also depends on cookie attributes, SameSite, browser policies, and request context.

The two hosts being **same-site** does not make them same-origin and does not bypass CORS. Having two renderer processes also does not change that rule.

**CORS is not a general CSRF defense mechanism.** It mainly governs whether scripts can read responses and controls certain requests via preflight; requests that can be sent as simple requests can still trigger actions on the server if endpoints lack protection.

### 6.2. Crossing Boundaries Safely with postMessage

When an iframe needs to send information to a cross-origin parent page, use `postMessage`, specify the exact `targetOrigin`, and verify on the receiving side:

```js
// In iframe https://pay.example.net:
window.parent.postMessage(
  { type: "PAYMENT_READY" },
  "https://shop.example.com"
);

// In parent page https://shop.example.com:
window.addEventListener("message", (event) => {
  if (event.origin !== "https://pay.example.net") return;
  if (event.source !== paymentFrame.contentWindow) return;
  if (event.data?.type !== "PAYMENT_READY") return;

  // Only process validated data structures.
  console.log("Payment frame is ready");
});
```

In this snippet, `paymentFrame` is a reference to a valid iframe previously created by the parent page. For sensitive data, apply stricter schema/payload validation and never treat `postMessage` as transaction authentication. Crossing into another process does not automatically make a message trustworthy.

### 6.3. COOP/COEP and Cross-Origin Isolation

Response headers such as:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

can help a page achieve **cross-origin isolated** status when related requirements are met (e.g., secure context and compliant embedded resources). COOP affects relationships between top-level browsing contexts; COEP requires embedded cross-origin resources to satisfy appropriate CORS or CORP conditions.

These headers can break existing iframe, popup, font, script, or image integrations if applied hastily. Check `window.crossOriginIsolated` and Network/Console in DevTools, and understand that these are web platform isolation policies, not promises of an absolute process layout.

## 7. Attack Scenarios: How Does the Browser Process Help?

### 7.1. Compromised Renderer of a Malicious Page

**Scenario:** An attacker exploits a bug in the JS engine of the renderer displaying `https://evil.example`.

**Desired behavior in secure design:** The sandbox blocks direct access to OS resources; Site Isolation limits other sites' data from residing in the same renderer address space; invalid IPC requests are rejected by privileged components.

**Limitations:** If there is a sandbox escape, IPC validation bug, driver flaw, or privileged-component vulnerability, the boundary can still be bypassed. Protection mechanisms reduce risk rather than guaranteeing absolute safety.

### 7.2. XSS Directly Inside a High-Value Origin

**Scenario:** A banking page inserts unsanitized input into HTML, allowing attacker-crafted script to execute as a script of `https://bank.example`.

The XSS script can manipulate the DOM, send valid requests in that origin's context, and read data that scripts of that origin are permitted to read. **The browser process and Site Isolation cannot distinguish "good" scripts from "bad" scripts running under the same origin's authority.**

Application countermeasures: context-aware output encoding; avoiding dangerous DOM APIs; sanitization when HTML must be rendered; appropriate CSP; Trusted Types in supported browsers; `HttpOnly` cookies help prevent direct cookie reading via JavaScript but do not stop all XSS actions.

### 7.3. CSRF via an Authenticated Session

**Scenario:** A cross-site page causes the browser to send a state-changing request to the application while the user is logged in.

Separate processes do not prevent the request from being sent. Defense must exist on the application side: unpredictable server-verified CSRF tokens, checking `Origin`/`Referer` where appropriate, `SameSite` cookies, avoiding state changes via GET; Fetch Metadata (`Sec-Fetch-Site` and related headers) can be added.

### 7.4. Clickjacking via Iframe

**Scenario:** A malicious website embeds a sensitive page's UI and overlays it or tricks the user into misclicking.

Process boundaries also cannot stop this UI deception trick. Sensitive pages must configure `Content-Security-Policy: frame-ancestors 'none'` or an allowlist of trusted embedders; `X-Frame-Options` can support legacy compatibility. Careful design of confirmation screens for sensitive actions remains important.

## 8. Hands-on Observation in the Browser

The following exercises help separate two questions: **can a cross-origin page access the DOM?** and **how many processes does the browser allocate?**

### Exercise A — Observing Processes

1. On desktop Chrome, open several tabs and a page containing a cross-site iframe.
2. Open **Chrome Task Manager** (many desktop builds use `Shift+Esc` or Chrome's menu) and observe entries for Browser, Renderer, GPU, Network Service/Utility if shown.
3. Close or navigate tabs and observe renderers appearing, disappearing, or being reused.
4. Open DevTools → **Security** and **Network** to inspect the page's origin, connections, and response headers.

**Takeaway:** Observed process counts can vary by version, OS, extensions, resource optimization modes, and Site Isolation status. Never infer that two origins always equal two processes based on a single Task Manager snapshot.

### Exercise B — Verifying SOP Across Two Local Origins

Create two folders `parent` and `child`. Save the following file as `parent/index.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>Parent page</title>
<h1>Parent: localhost:8000</h1>
<iframe id="child" src="http://localhost:8001/child.html"></iframe>
<script>
  const frame = document.getElementById("child");

  frame.addEventListener("load", () => {
    try {
      console.log(frame.contentWindow.document.body.textContent);
    } catch (error) {
      console.log("SOP blocked reading iframe DOM:", error.name);
    }
  });

  window.addEventListener("message", (event) => {
    if (event.origin !== "http://localhost:8001") return;
    if (event.source !== frame.contentWindow) return;
    if (event.data?.type !== "READY") return;
    console.log("Valid postMessage:", event.data);
  });
</script>
```

Save the following file as `child/child.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>Child page</title>
<p>Contents of cross-origin iframe.</p>
<script>
  window.parent.postMessage(
    { type: "READY" },
    "http://localhost:8000"
  );
</script>
```

Open two terminals in the folders containing `parent` and `child` respectively:

```bash
# Terminal 1, inside the parent directory
python -m http.server 8000

# Terminal 2, inside the child directory
python -m http.server 8001
```

Visit `http://localhost:8000/index.html` and open DevTools → Console. Observe:

- The parent page cannot read the iframe's `document.body` because **port 8000 differs from port 8001**, meaning they are cross-origin. Console logs the blocked access error.
- The parent page receives a valid message via `postMessage` when `origin` and `source` are verified properly.
- Both URLs are still generally treated as **same-site** despite being cross-origin. Thus this experiment verifies **SOP**, **not** that the iframe was moved to a separate renderer process.

Stop the HTTP servers after finishing. When testing cross-site or OOPIF scenarios, an environment with two genuinely different sites is required; the browser and Site Isolation settings determine process allocation.

### Exercise C — Observing CORS Independently of Processes

From the parent page's Console, run:

```js
fetch("http://localhost:8001/child.html")
  .then((response) => response.text())
  .then(console.log)
  .catch((error) => console.error("Could not read response:", error));
```

The simple HTTP server in Exercise B does not return `Access-Control-Allow-Origin` for origin 8000 by default. The browser may send the request, yet refuses to let the script read the response due to missing CORS permission. In DevTools → Network, observe the request/response and CORS message. This result illustrates **response-reading policy**, not process allocation.

## 9. Common Misconceptions and Corrections

| Misconception | Accurate understanding |
|---|---|
| "Every tab is a single process." | A tab can host multiple renderers due to cross-site iframes; multiple tabs can also share or reuse processes depending on the situation. |
| "Every origin always gets its own process." | Process assignment does not map 1:1 with origins. |
| "If two pages run in different processes, SOP is no longer needed." | SOP is a web access-control boundary and must still be enforced. |
| "Same-site means same-origin." | Subdomains are usually same-site yet cross-origin; ports also affect origin. |
| "CORS prevents malicious websites from sending requests." | CORS primarily restricts scripts from reading responses and gates certain requests via preflight; it does not replace CSRF protection. |
| "The sandbox prevents XSS." | The sandbox restricts OS privileges of the renderer; XSS can still execute with the privileges of the vulnerable origin. |
| "Enabling COOP/COEP gives every iframe its own process." | COOP/COEP enforce context/resource policies; process mapping still depends on implementation. |
| "Once an IPC request from a renderer is checked, all its data fields are trustworthy." | The privileged side must verify the sender and all parameters related to permissions, objects, and state. |

## 10. Checklist When Designing or Reviewing a Web Application

When analyzing a browser ↔ web application flow, ask:

1. **Identity:** What is the document/request's origin? What is its site? Are any iframes, popups, or cross-origin requests involved?
2. **Data:** Which scripts may read DOM, responses, storage, or messages from other frames? Are SOP/CORS used properly?
3. **Session-bearing requests:** Do cookies have appropriate `Secure`, `HttpOnly`, and `SameSite` flags? Do state-changing endpoints have server-side CSRF protection?
4. **Untrusted content:** Which DOM sinks receive user/API data? Are context-aware escaping/encoding, HTML sanitization, CSP, and Trusted Types in place?
5. **Embedding and communication:** Who may iframe the page? Does `postMessage` restrict `targetOrigin` and verify `event.origin`, `event.source`, and data?
6. **Additional isolation:** Is there a need for COOP/COEP/CORP or iframe sandboxing? Do those features break valid interactions?
7. **Verification:** Have you tested against actual target browsers, DevTools, and server logs instead of assuming based on process counts?

## 11. Knowledge Self-Check

1. Why must a renderer be treated as untrusted even though the browser itself spawned it?
2. Distinguish origin, schemeful site, and process using the pair `https://a.example.com` and `https://b.example.com`.
3. Can a cross-origin yet same-site iframe read its parent page's DOM? What determines this?
4. What role does the browser process play when a renderer requests navigation or device permissions?
5. Why does an XSS vulnerability remain dangerous even when Site Isolation and sandboxing are active?
6. Why might a response without CORS headers have already been sent over the network while JavaScript cannot read it?
7. If an iframe uses `postMessage`, what must the receiver verify before processing a security-relevant command?

**Suggested answers:** (1) Because the renderer processes data and scripts from potentially malicious sources. (2) The two pages in the example are same-site, cross-origin; process layout cannot be inferred from them. (3) No, SOP blocks direct DOM access except via specifically permitted mechanisms. (4) Coordinates frame/navigation state and enforces privilege checks with related services. (5) XSS runs with the privileges of the exploited origin itself. (6) CORS governs a script's permission to read responses. (7) Sender sets `targetOrigin`; receiver checks `origin`, `source`, message type and payload, plus business authorization.

## 12. References for Deeper Study

- [Chromium — Multi-process Architecture](https://www.chromium.org/developers/design-documents/multi-process-architecture/): Overview of the browser/renderer model and multi-process organization.
- [Chromium — Site Isolation](https://www.chromium.org/Home/chromium-security/site-isolation/): Motivation and design of site isolation.
- [MDN — Same-origin policy](https://developer.mozilla.org/en-US/docs/Web/Security/Same-origin_policy): Rules and exceptions of SOP.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/CORS): How CORS, preflight, and credentials work.
- [MDN — Cross-origin isolation](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): COOP/COEP and cross-origin isolation state.
- [OWASP — Cross Site Scripting Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html), [CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): Application-level defenses.

**Connection to the web security model:** The browser process, renderer sandbox, and Site Isolation establish trust boundaries at the browser architecture layer. Origin/site and policies such as SOP, CORS, CSP, SameSite, and COOP/COEP alongside server-side checks establish access boundaries at the web layer. A secure application must understand and verify **both layers**, because neither layer fully replaces the other.
