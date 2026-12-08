# Renderer Process: The Web Content Execution Process in the Browser Security Model

## Learning Objectives

After this lesson, the learner can:

1. Explain what the **renderer process** does and distinguish it from the **browser process**, network service, and GPU/Viz process.
2. Distinguish **origin**, **site**, **SiteInstance**, **frame**, and **OS process**; avoid equating one tab with one renderer.
3. Describe how the **sandbox**, **Site Isolation**, and browser-process permission checks work together to limit damage when malicious web content or a renderer is exploited.
4. Explain why the renderer process does not replace the **Same-Origin Policy (SOP)**, **CORS**, **CSP**, or defenses against **XSS/CSRF/clickjacking**.
5. Use built-in Chromium/Chrome tools to observe the renderers of a main page and a cross-site `iframe`, accurately evaluating the limits of observed results.

> **Scope:** This lesson uses the **Chromium/Chrome** architecture as its primary example. Other browsers also separate processes and use sandboxes, though process allocation rules, isolation levels, and diagnostic tools may differ. This is a lesson on the **web security model**: the focus is on trust boundaries between the browser, origin, cookies, and web applications, not rendering performance optimization.

## 1. What Is a Renderer Process?

A **renderer process** is an **operating system process** used by the browser to process one or more web documents. In Chromium, the renderer typically executes JavaScript using **V8**, processes HTML/CSS/DOM/layout using **Blink**, runs most browser-side application logic, and produces display output for the rendering pipeline to composite the final image.

Web pages can supply untrusted HTML, CSS, JavaScript, and data. Therefore, Chromium places the renderer inside a **restricted-privilege sandbox**; operations requiring elevated privileges must pass through browser services and validation steps.

A renderer process is **not**:

- **A tab:** One tab may use multiple renderers when embedding cross-site frames; multiple frames or documents may share a single renderer.
- **An origin:** Two different origins can belong to the same site; origin boundaries are determined by web policies, whereas OS process allocation depends on the process model.
- **The entire browser:** The address bar, navigation coordination, many permission controls, and parts of resource control reside outside the renderer.
- **A complete sandbox against every attack type:** A compromised renderer can still try to send malicious messages or affect data it is permitted to handle.

### Related Components

| Component | Primary responsibility | Security significance |
| --- | --- | --- |
| **Browser process** | Coordinates tabs, navigation, browser UI, permissions, and manages child processes | The more privileged side; validates requests from renderers and binds processes to permitted sites/origins |
| **Renderer process** | Runs web code, DOM, JavaScript, style/layout, and generates display content | Processes untrusted data; runs inside a sandbox |
| **Network service** | Performs network operations coordinated by the browser | Renderers cannot arbitrarily open OS network connections; data access controls must pass through authoritative layers |
| **Viz/GPU process** | Composites and presents graphical output from multiple components | Separates graphics work from JavaScript execution; does not imply a single renderer for the entire screen |
| **Frame/document** | A document displayed in the main page or an `iframe` | Each document has its own origin and web access permissions; cross-site frames may run in separate renderers |

Overview diagram (connections illustrate coordination flows, not every actual IPC flow):

```mermaid
flowchart TB
    U["User, tabs, and navigation"] --> B["Browser process<br/>permissions and coordination"]
    B <--> |"Mojo / IPC"| R1["Renderer A<br/>main page: app.example.test"]
    B <--> |"Mojo / IPC"| R2["Renderer B<br/>iframe: partner.test"]
    B <--> N["Network service"]
    R1 --> V["Viz / GPU<br/>display compositing"]
    R2 --> V
    B --> V
```

**Trust flow:** Page JavaScript runs on the renderer side; when it needs to access a browser-managed capability, the request passes through exposed interfaces and may trigger **IPC** (inter-process communication) to another process/service. The privileged side must verify the request based on sender, permissions, and security context; it must never implicitly trust content coming from a renderer.

## 2. Origin, Site, and SiteInstance: Three Concepts Shaping Boundary Understanding

### Origin Is Used to Enforce Web Access Policies

For standard HTTP(S) URLs, an **origin** consists of **scheme + hostname + port**. Two pages are **same-origin** only when all three components match (after normalizing default ports).

For example, the origin of `https://shop.example.test/account` is `https://shop.example.test:443`; the `/account` path is not part of the origin.

The **Same-Origin Policy** primarily restricts scripts at one origin from reading or manipulating data/DOM of another origin. Certain types of resource loading or cross-origin communication are permitted via specific mechanisms, such as `postMessage` or CORS when the target server permits it.

### Site Is Used to Organize Process Isolation

In Chromium's Site Isolation context, a **site** is typically defined by **scheme + registrable domain (eTLD+1)**; subdomains and ports are normally excluded. Therefore, `https://app.example.test` and `https://api.example.test` are **same-site** yet **cross-origin**. This is a critical distinction: **same-site does not grant permission to read cross-origin DOM**.

| URL pair (compared to `https://app.example.test`) | Same-origin? | Same-site? | Reason |
| --- | :---: | :---: | --- |
| `https://app.example.test/profile` | Yes | Yes | Different path does not create a new origin |
| `https://api.example.test/data` | No | Yes | Different hostname, same scheme and registrable domain |
| `https://app.example.test:8443` | No | Yes | Different port; site normally ignores port |
| `http://app.example.test` | No | No | Different scheme; the **schemeful site** model treats them as cross-site |
| `https://widget.partner.test` | No | No | Different registrable domain |

> The `.test` domains in this lesson are illustrative only; they are not public addresses available for live access. For special URLs like `about:blank`, `data:`, `blob:`, or opaque origins, origin determination rules must be evaluated separately.

### SiteInstance Is Not Equivalent to a Process

**SiteInstance** is an internal Chromium concept for grouping documents that share relationships requiring direct interaction. The browser process maps SiteInstances and frames to appropriate renderers subject to security and resource constraints.

Some implications:

- Multiple frames may share a renderer if process sharing is safe under active policies.
- Opening the same site twice **does not guarantee** using the same PID.
- A page containing multiple sites may require multiple renderers via **out-of-process iframes (OOPIFs)**.
- Process sharing also depends on platform, Chromium version, relationships between documents, and process limits; **never guess a PID from hostname alone**.

## 3. What Happens When a Page Loads?

Suppose a user opens `https://app.example.test/dashboard`, which contains an `iframe` embedding `https://widget.partner.test/chart`.

1. **Navigation begins:** The browser process receives the navigation request and coordinates content loading through the network service; it decides which context and process the document will be attached to.
2. **Renderer selection:** Under Site Isolation policy, the main page belongs to site `https://example.test`. The embedded frame belongs to site `https://partner.test`, so on desktop Chromium configurations with full Site Isolation, the cross-site frame is placed into a **separate renderer**.
3. **Content construction:** Each document's renderer processes its own DOM, CSS, JavaScript, layout, and rendering output; the outputs are composited into the final interface.
4. **Controlled communication:** Main page scripts cannot directly read the private DOM of the cross-origin iframe. If data exchange is needed, both sides can use `window.postMessage()` with origin and source validation.
5. **Navigation or crash:** Navigating to another site may switch renderers. If one renderer crashes, the browser can show an error for the affected tab/frame while other processes keep running.

```mermaid
flowchart LR
    T["One tab"] --> P["Main document<br/>app.example.test"]
    T --> F["iframe<br/>widget.partner.test"]
    P --> R1["Renderer A"]
    F --> R2["Renderer B (OOPIF)"]
    R1 -. "postMessage via browser mechanism" .-> R2
```

This diagram shows the **typical desktop Chrome model**. If the iframe is blocked by `X-Frame-Options` or CSP `frame-ancestors`, that document will not be embedded successfully. On some devices and configurations, the degree of Site Isolation may differ.

## 4. Three Defense Layers Around the Renderer Process

### Layer 1: Same-Origin Policy — Data Access Boundary at the Web Layer

When JavaScript runs in a document, **SOP** controls permission to read or manipulate resources of another origin. For example, a page from `https://app.example.test` cannot directly read `iframe.contentWindow.document` of `https://widget.partner.test`.

SOP remains necessary even when two documents are separated into different processes. Conversely, two origins sharing a renderer **does not mean** their JavaScript is allowed to read each other's data.

### Layer 2: Renderer Sandbox — Privilege Boundary Toward the Operating System

The renderer executes content downloaded from the Internet and therefore has low trust. The sandbox relies on operating system mechanisms to restrict the process's capabilities, such as file access, device access, and direct network operations. Privileged capabilities are provided via browser services and validated requests.

The sandbox matters even when an attacker exploits an engine bug and **runs native code** inside the renderer. However, the sandbox does not guarantee prevention of all sandbox escapes or abuse of permitted APIs.

### Layer 3: Site Isolation and Browser-Enforced Checks — Reducing Renderer Data and Privileges

**Site Isolation** strives to confine content from different sites into different OS processes. A renderer can be **locked to a site or origin**; the browser process validates messages from the renderer and restricts which sensitive response data that process may receive.

Combining these layers, when a renderer is compromised, an attacker does not automatically gain data from other tabs or sites within that process's memory space. Mechanisms such as blocking unauthorized sensitive response bodies from reaching a renderer help narrow the data leak surface. Nevertheless, isolation does not replace patching browser vulnerabilities and application-level controls.

| Security question | Primary answering mechanism |
| --- | --- |
| May site A's script read site B's DOM? | **SOP** and origin-based access rules |
| May site A's JavaScript read origin B's API response? | **SOP/CORS**; the API must permit the appropriate origin if sharing is intended |
| Can a renderer arbitrarily open system files? | **Sandbox** and privilege checks in privileged processes/services |
| If site A's renderer is exploited, is site B's data in the same memory space? | **Site Isolation** aims to separate sites, combined with permission checks and data filtering |
| Can an XSS script running directly inside origin B manipulate B's login session? | **Renderer isolation does not solve this**; XSS defenses and session protection are needed in the application |

## 5. Threat Model: What If a Renderer Is Compromised?

Distinguish **malicious script running in a page** from **a renderer compromised at the native code level**:

- **Case A — JavaScript on an attacker's site:** Code runs with the web permissions of the attacker's origin. SOP, CORS, and other browser mechanisms limit what data it can read; even with broad control over its own page, JavaScript does not inherently possess server or OS privileges.
- **Case B — XSS on the victim application itself:** Attacker code runs inside the affected application's origin. SOP treats it as same-origin with the application's data; Site Isolation cannot automatically distinguish trusted JavaScript from an XSS script within the same page.
- **Case C — Exploiting an engine bug to compromise the renderer:** An attacker can bypass certain renderer-side checks and even craft anomalous IPC messages. The sandbox restricts OS privileges; Site Isolation and browser-process checks restrict access to other sites' data. If an additional bug exists in the sandbox or a privileged component, impact can escalate.

```mermaid
flowchart TD
    A["Attacker-controlled web content"] --> B{"Compromise level?"}
    B -->|"JavaScript only"| C["SOP, CORS, and<br/>origin permissions apply"]
    B -->|"Native renderer compromise"| D["Can bypass checks<br/>inside the renderer"]
    D --> E["Sandbox restricts<br/>OS privileges"]
    D --> F["Site Isolation and<br/>browser-process checks"]
    E --> G["Reduces blast radius"]
    F --> G
```

**Scenario:** A user is logged into a bank at `https://bank.example.test` and also opens a malicious page at `https://malicious.partner.test`. If the malicious page only runs ordinary JavaScript, SOP prevents reading the bank's DOM. If it exploits its own renderer, Site Isolation on desktop Chrome keeps the bank document out of the compromised process, and the browser process validates out-of-bounds requests. However, if the attacker injects XSS directly onto the banking page, process isolation layers **do not replace** preventing XSS.

**Limitation to remember:** Site Isolation is defense in depth against engine bugs, compromised renderers, and certain Spectre-like risks; it is **not** a cure for XSS, CSRF, clickjacking, or every form of cross-page leakage.

## 6. Cross-Frame Communication: SOP, CORS, and postMessage

A cross-origin `iframe` can still be rendered if embedding policies permit. Displaying it **does not grant** DOM read access to the parent frame. For example, on the parent page:

```html
<iframe id="widget" src="https://widget.partner.test/chart"></iframe>
<script>
  const frame = document.getElementById("widget");
  frame.addEventListener("load", () => {
    try {
      console.log(frame.contentWindow.document.title);
    } catch (error) {
      console.log(error.name); // Typically: "SecurityError"
    }
  });
</script>
```

In a real environment, replace `.test` domains with reachable origins and ensure the target site allows embedding. The DOM read error originates from **SOP**, not standalone proof that the iframe has a different PID.

If both sides need to exchange data, use the channel designed for cross-origin messaging:

```js
// In parent page https://app.example.com
const iframe = document.querySelector("#widget");
const widgetOrigin = "https://widget.partner.test";

iframe.contentWindow.postMessage(
  { type: "GET_SUMMARY" },
  widgetOrigin // Specify receiving origin, avoid "*" for sensitive data
);

window.addEventListener("message", (event) => {
  if (event.origin !== widgetOrigin) return;
  if (event.source !== iframe.contentWindow) return;
  if (!event.data || event.data.type !== "SUMMARY") return;

  // The application must still validate schema and contents of received data.
  console.log(event.data.payload);
});
```

On the iframe side, when replying, verify `event.origin`, `event.source`, message type, and send only to a specific `targetOrigin`. **Separating renderers does not prevent valid communication**; the browser supports these messages across process boundaries when needed.

For HTTP requests like `fetch("https://api.example.test/data")`, **CORS** determines whether JavaScript may read the cross-origin response per server policy. CORS **does not** determine which renderer a page is assigned to and is **not** a user authentication mechanism. Cookies have their own rules such as `Secure`, `HttpOnly`, `SameSite`, domain/path scope, and credential-sending conditions. A request may have been sent while JavaScript is still blocked from reading the response due to CORS.

## 7. How Does the Renderer Process Relate to Application Defenses?

| Goal | Appropriate mechanism | Relationship to the renderer |
| --- | --- | --- |
| Block rogue scripts or reduce harm from HTML injection | **CSP**, context-aware escaping/encoding, avoiding dangerous sinks, **Trusted Types** where supported | Reduces the likelihood of creating XSS **inside** a renderer |
| Limit ability to invoke actions using the victim's login session | **CSRF tokens**, verifying `Origin`/`Referer` where appropriate, `SameSite` cookies | CSRF remains a risk even when each site gets a separate process |
| Prevent other sites from embedding sensitive pages to trick clicks | CSP **`frame-ancestors`**; `X-Frame-Options` for legacy environments | Controls **embedding** permission, not merely choosing a process for the iframe |
| Control who may read cross-origin HTTP responses | **CORS** and SOP rules | Not directly related to having one or multiple renderers |
| Restrict which websites may embed cross-origin resources | **CORP**, **COEP** when appropriate | Adds resource controls; requires testing as it may block valid integrations |
| Detach opener relationships and enable cross-origin isolated environments | **COOP** combined with **COEP** and appropriate Permissions-Policy | Can increase context isolation; **`crossOriginIsolated` does not mean Site Isolation** |

For example, an application requiring `SharedArrayBuffer` can configure the following response headers after auditing related cross-origin resources:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

In the console, you can inspect `window.crossOriginIsolated`. A `true` value depends on page conditions and related permission policies; **do not use this value to infer renderer counts**. COEP settings can block third-party resources if compatible CORS/CORP policies are absent.

## 8. Hands-on Practice: Observing Renderers and Verifying Boundaries

### Lab A — Viewing Tab Processes

1. Open **desktop Chrome/Chromium** and visit two cross-site websites in two tabs.
2. Open Chrome's **Task Manager** (**More tools → Task manager** menu; on many Windows/Linux builds you can use `Shift+Esc`).
3. Enable or view the **Process ID** column; compare groups of rows for tabs, frames, and processes. Note whether they have separate PIDs.
4. Open `chrome://process-internals/#web-contents` in the address bar to view **SiteInstances** and mappings between documents and processes (this is an internal diagnostic page whose UI may change across versions).
5. Reload or navigate pages; observe changes. **Do not conclude that opening one tab always yields exactly one renderer**, or that same-site always yields the same PID.

### Lab B — Page with a Cross-Site Iframe

In a test application with two HTTPS hostnames having different registrable domains, place an iframe on the main page:

```html
<h1>Main page</h1>
<iframe
  title="Partner widget"
  src="https://widget.partner.test/chart"
  width="600"
  height="300">
</iframe>
```

Replace the example hostnames with two domains you control or are allowed to embed. Check:

1. Does the iframe load? If blocked by `frame-ancestors` or `X-Frame-Options`, that is an embedding policy, **not** a Site Isolation failure.
2. Can the parent page read `iframe.contentWindow.document`? If cross-origin, it is expected to be blocked by SOP.
3. Do Task Manager and `chrome://process-internals/#web-contents` show a different renderer/PID? On desktop Chrome with full Site Isolation, a **cross-site** iframe will normally run in an OOPIF.
4. Try a **same-site yet cross-origin** iframe (such as app and api subdomains). Even though they may share a renderer, direct DOM reading is still blocked by SOP.

**Sample observation table** — fill in with actual results rather than guessing beforehand:

| Case | DOM read result from parent frame | PID in Chrome Task Manager |
| --- | --- | --- |
| Same-origin iframe | Normally allowed if no sandbox/other policy restrictions apply | Record observed PID |
| Same-site, cross-origin iframe | Blocked by SOP | Record observed PID |
| Cross-site, cross-origin iframe | Blocked by SOP | Record observed PID; expected separate on desktop Chrome with full Site Isolation |

### Lab C — Distinguishing Process Issues from Response Header Issues

Open DevTools → **Network** and **Console** on the test application:

- Perform a `fetch` to a cross-origin API. Inspect `Origin` in the request, `Access-Control-Allow-Origin` in the response, and any CORS error. A CORS error concerns **JavaScript's permission to read the response**, not proof of the presence or absence of an OOPIF.
- Check the `Cross-Origin-Opener-Policy` and `Cross-Origin-Embedder-Policy` response headers and run `window.crossOriginIsolated`. This tests **cross-origin isolation**, which differs from counting renderers.
- When an iframe fails to display, check Console messages for CSP `frame-ancestors` or `X-Frame-Options` before looking for process-level causes.

### When Evaluating Results

Record the **browser version, operating system, source/target URLs, same-origin/same-site relationship, iframe policies, and PIDs**. Process allocation results can differ by platform, configuration, and version; SOP/CORS restrictions must still be verified independently.

## 9. Common Misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Every tab has exactly one renderer process." | A tab can contain multiple renderers via OOPIFs; a renderer can also host multiple documents. |
| "Sharing a renderer means two pages can read each other's DOM." | DOM permissions are based on **origin** and web policies, not PID alone. |
| "Site Isolation replaces SOP/CORS." | Site Isolation is **defense in depth** if certain checks are bypassed; SOP/CORS still govern normal web behavior. |
| "The sandbox prevents all application attacks." | The sandbox restricts OS privileges of the process; it does not fix XSS, CSRF, or API authorization flaws. |
| "Enabling COOP/COEP guarantees every tab gets its own PID." | COOP/COEP relate to browsing contexts and embedding/resource policies; they are not a one-tab → one-PID mapping. |
| "A cross-site iframe failed to load because it runs in a different process." | First check CSP `frame-ancestors`, `X-Frame-Options`, CORS/CORP/COEP, and specific network errors. |

## 10. Knowledge Self-Check

**Scenario 1:** `https://admin.example.test` embeds `https://reports.example.test`. The two frames may share a renderer on some configurations; can the admin page directly read the reports DOM?

**Explanation:** No, because they have different hostnames and thus are cross-origin. Being same-site or sharing a PID does not remove the SOP boundary.

**Scenario 2:** An attacker compromises the renderer for `https://evil.partner.test`. Why is Site Isolation useful in this case?

**Explanation:** In a configuration with Site Isolation, data and documents of a cross-site banking site are placed outside the compromised process's address space; the browser process also enforces privilege constraints and data access checks. This reduces the ability for an attack to spread to other sites, though it does not guarantee absolute safety.

**Scenario 3:** A website has XSS and malicious script runs in the logged-in origin itself. Can we simply enable Site Isolation to fix it?

**Explanation:** No. The XSS script executes with the web permissions of the victim origin. We must fix the injection point, encode contextually, apply appropriate CSP/Trusted Types, and protect sessions/endpoints.

## 11. Conclusion

The renderer process is the environment for handling low-trust web content. **Origin/SOP** delineates web code permissions, the **sandbox** reduces privileges toward the OS, and **Site Isolation** plus browser-process checks add a process boundary against severe renderer bugs. Application defenses such as **CSP, XSS/CSRF defenses, anti-clickjacking, CORS, and cookie protection** remain independent, necessary layers.

When analyzing a web security bug, ask sequentially: **under which origin does the code run**, **what web permissions does it hold**, **does the document belong to another site**, **which renderer is it in**, and **which steps are verified by a privileged process**. Asking in this order avoids confusing application access permissions with process execution placement.

## References

1. [Chromium — Process Model and Site Isolation](https://chromium.googlesource.com/chromium/src/+/main/docs/process_model_and_site_isolation.md): definitions of SiteInstance, process limits, Site Isolation, and diagnostic tools.
2. [Chromium — Site Isolation](https://www.chromium.org/Home/chromium-security/site-isolation/): defense-in-depth goals and limitations of Site Isolation.
3. [Chromium — Threat Model and Defenses Against Compromised Renderers](https://chromium.googlesource.com/chromium/src/+/main/docs/security/compromised-renderers.md): threat model for compromised renderers and browser-side checks.
4. [Chromium — Multi-process Architecture](https://www.chromium.org/developers/design-documents/multi-process-architecture/): renderer/browser responsibilities and sandbox mechanisms.
5. [MDN — Origin](https://developer.mozilla.org/en-US/docs/Glossary/Origin): origin definition and relationship to SOP.
6. [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy), [Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy), and [Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): distinguishing cross-origin isolation from Site Isolation.
