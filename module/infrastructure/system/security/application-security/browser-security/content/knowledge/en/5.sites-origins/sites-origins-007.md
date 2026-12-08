# Site Isolation: How Browsers Isolate Sites at the Process Level

## 1. Why Does the Same-Origin Policy Still Need Site Isolation?

Imagine an internal admin page that opens an advertisement frame from another website. The **Same-Origin Policy (SOP)** prevents JavaScript inside the ad frame from directly reading the DOM and stored data of the admin page. However, if the code handling both pages runs inside the same browser process, both can reside in that process's memory space.

Attack classes such as **Spectre** demonstrated that attackers can sometimes exploit speculative execution behavior and side channels to infer data in memory, stepping outside the model of “JavaScript can only use permitted APIs.” SOP primarily governs **API-level access**; to reduce the amount of sensitive data co-located in the same memory space as untrusted content, browsers need a lower-level isolation layer.

**Site isolation** is a security architecture in which the browser attempts to place content from **different sites** into separate renderer processes, backed by operating system boundaries and inter-process communication controls. A prominent example is **Site Isolation** in Chromium; Firefox has a site-isolation architecture named **Fission**. Exact deployment policies depend on browser, version, platform, and system resources.

This is a key link in the web application security model:

- **Origin** defines identity so SOP can restrict DOM and API reads.
- **Site** is commonly the unit used to group or separate processes when enforcing site isolation.
- **Cookies and SameSite** follow their own rules to manage login state and reduce CSRF risk.
- **CORS, CSP, Trusted Types, sandboxing, and security headers** protect data channels, execution sinks, and framing relationships that site isolation does not handle on its own.

After this lesson, you will be able to distinguish those boundaries, read a process diagram for a page with iframes, and verify the behavior in a real browser.

## 2. Distinguishing Site, Origin, and Process

### 2.1 Origin: The Unit of SOP

For standard HTTP(S) URLs:

```text
origin = (scheme, host, port)

https://app.example.com:443/dashboard
  scheme: https
  host:   app.example.com
  port:   443 (default for HTTPS)
```

Two URLs share the same origin when **all three components** match. Path, query, and fragment do not alter origin. For example, `https://app.example.com/dashboard` and `https://app.example.com/settings` are same-origin, whereas `https://api.example.com` is cross-origin.

### 2.2 Site: A Broader Unit Than Origin

In the **schemeful site** model commonly used on the modern web, a site is defined by its **scheme** and **registrable domain** (the registerable domain determined via the Public Suffix List). For IP hosts or special hostnames, site determination uses the host itself rather than assuming “two hosts on the same machine.”

For example, starting from `https://app.example.com`:

| Target URL | Same-origin? | Same-site? | Explanation |
| --- | --- | --- | --- |
| `https://app.example.com/a` | Yes | Yes | Same scheme, host, and port. |
| `https://api.example.com/v1` | No | Yes | Different subdomain, same site `https://example.com`. |
| `https://app.example.com:8443/` | No | Yes | Different port changes origin, normally does not change site. |
| `http://app.example.com/` | No | No | Different scheme in the schemeful same-site model. |
| `https://other.example.net/` | No | No | Different registrable domain. |

**Note on the Public Suffix List:** you cannot simply slice the last two labels of a hostname. For instance, `a.github.io` and `b.github.io` are treated as two distinct sites under the public suffix list, even though both end in `github.io`.

### 2.3 Process Is an Operating System Isolation Unit

A **renderer process** is a process that performs rendering work, handles the DOM, and executes JavaScript. A single site may use multiple renderer processes; conversely, there are cases where browsers reuse processes under resource-management policies. Therefore:

> “Same-site” does not guarantee the same process, and “cross-origin” does not guarantee different processes.

The core idea of site isolation is that **the browser can separate content from different sites into dedicated processes**, and then use IPC (inter-process communication) to coordinate rendering and interaction.

## 3. How Does Site Isolation Work?

A multi-process browser has major components:

| Component | General responsibility | Security relevance |
| --- | --- | --- |
| **Browser process** | Coordinates tabs, navigations, permissions, and core browser services. | Controls decisions beyond any single renderer; enforces permission checks on sensitive operations. |
| **Renderer process** | Processes web documents, DOM, CSS, and JavaScript. | Sandboxed at the OS level per browser architecture; site isolation shrinks the scope of data co-located in the process. |
| **Frame / document** | Unit of rendered content on a page, including nested iframes. | Each document has its own origin and security policies. |
| **IPC** | Communication channel between processes. | Allows composing a page across multiple renderers without opening cross-site DOM read access. |

**Conceptual diagram with a cross-site iframe:**

```text
Browser process
│
├── Renderer A: https://shop.example.com
│   ├── Main tab document
│   └── Same-site iframe: https://help.example.com
│        (may be handled in the same or a different process,
│         depending on browser policy)
│
└── Renderer B: https://payments.example.net
    └── Cross-site payment iframe

     Browser manages the frame tree and coordinates via IPC.
     SOP still checks DOM access permissions between origins.
```

In Chromium, a cross-site iframe can become an **out-of-process iframe (OOPIF)**: to the user it looks like a seamless single page, while the iframe portion is rendered by a different renderer. The browser must still coordinate position, size, focus, input, and events across frames.

Note: the diagram illustrates the mechanism, and **does not guarantee every frame or site always has exactly one process**. Allocation strategy depends on both isolation settings and system resources; under constrained memory, browsers may apply exceptions or process optimizations. Architectural terms like OOPIF and SiteInstance are Chromium implementation details, not standard web APIs that applications may rely upon.

### 3.1 A Cross-Site Iframe Still Sits Inside the Same Visual Page

```html
<main>
  <h1>Order</h1>
  <iframe
    title="Payment"
    src="https://payments.example.net/checkout">
  </iframe>
</main>
```

This is one page containing two documents. If the browser uses an OOPIF for the payment iframe, the main document's DOM and the iframe's DOM are managed by different processes. Regardless of how processes are allocated, JavaScript on the main page **has no free access to read** `iframe.contentWindow.document` because the iframe has a different origin.

### 3.2 The Browser Maintains Window Relationships via Restricted References

The parent page can still call `iframe.contentWindow.postMessage(...)` through a window reference. The browser delivers messages in a way compatible with process boundaries without granting cross-origin data read access.

```javascript
const frame = document.querySelector("iframe");
const paymentOrigin = "https://payments.example.net";

frame.addEventListener("load", () => {
  frame.contentWindow.postMessage(
    { type: "REQUEST_STATUS" },
    paymentOrigin
  );
});

window.addEventListener("message", (event) => {
  if (event.origin !== paymentOrigin) return;
  if (event.source !== frame.contentWindow) return;
  if (event.data?.type !== "PAYMENT_STATUS") return;
  if (typeof event.data.ok !== "boolean") return;
  // Reconcile actual status with the backend before recording payment.
  console.log("Message from iframe:", event.data.ok);
});
```

**The receiver must validate `event.origin`, `event.source`, and data structure**. Never use `targetOrigin: "*"` to send secrets, and never treat an iframe message as proof of successful payment. Business outcomes must be verified on the backend.

## 4. What Risks Does Site Isolation Protect Against?

### 4.1 Reducing Memory Data Leakage via Spectre

SOP is an API-level boundary: code in `https://evil.example.net` cannot directly read the DOM of `https://bank.example.com`. Yet speculative-execution side-channel attacks can attempt to infer data processed by the CPU. When two different sites reside in separate renderers, an attacker-controlled renderer no longer easily shares the **same process address space** with the other site's secrets.

Site isolation therefore reduces an entire class of cross-boundary exploits by **keeping sensitive data out of an untrusted renderer's memory**. It is not a guarantee against every hardware side channel, and does not replace browser, OS, or microcode updates.

### 4.2 Limiting Blast Radius When a Renderer Is Compromised

If malicious code exploits a bug inside an untrusted page's renderer, isolating other sites in separate processes can limit what data the attacker can directly access within that process. Renderer sandboxing and permission checks in the browser process further restrict behavior escaping the process.

However, if an attacker simultaneously escapes the sandbox or exploits a bug in the browser process, risk remains. Site isolation should not be presented as absolute protection against every form of browser compromise.

### 4.3 What Site Isolation Does *Not* Solve on Its Own

| Risk | Why another mechanism is needed | Appropriate defenses |
| --- | --- | --- |
| **In-app XSS** | Attack script executes right inside the legitimate origin and can use that document's permissions. | Context-aware output encoding, `textContent`, CSP, Trusted Types. |
| **CSRF** | The browser can still send requests and cookies per cookie rules, even if the sending page lives in another process. | CSRF tokens, `SameSite`, Origin/Referer checks, and authorization checks. |
| **Clickjacking** | Another page can still embed certain documents in an iframe unless forbidden. | CSP `frame-ancestors`, `X-Frame-Options` when needed. |
| **Misconfigured CORS** | Site isolation does not determine whether scripts can read cross-origin `fetch` responses. | Strict CORS allowlists, credential checks, API authentication/authorization. |
| **Spoofed iframe messages** | `postMessage` still permits data exchange between windows. | Validate `event.origin`, `event.source`, schema, and request state. |
| **Leakage via observable behavior** | Certain side channels or XS-Leaks can rely on timing, navigations, or observable state. | Secure sensitive flows, isolation policies, permission checks, minimizing observable signals. |

## 5. Why Is Site Isolation Not the Same as SOP?

The two mechanisms protect at **two different layers**:

```text
Application: authentication, authorization, CSRF protection
       ↓
Web APIs: SOP, CORS, CSP, iframe sandbox, postMessage
       ↓
Browser architecture: site/process isolation, renderer sandbox, IPC
       ↓
Operating system: processes, memory spaces, sandboxing/privileges
```

- **SOP:** decides whether JavaScript can read/modify certain data of a cross-origin document through APIs.
- **Site isolation:** decides how the browser distributes work and site data across processes to strengthen memory isolation.
- **CORS:** lets servers grant controlled permission for reading cross-origin network responses.

Consider two iframes:

1. `https://a.example.com` embeds `https://b.example.com`: **cross-origin yet same-site**. SOP still blocks DOM reads; depending on process organization, both documents may share a renderer.
2. `https://a.example.com` embeds `https://other.example.net`: **cross-origin and cross-site**. SOP still blocks DOM reads; a browser with full site isolation typically places the cross-site iframe in a separate renderer.

Therefore, **do not infer DOM permissions from process counts**, and do not infer a process-isolation mechanism solely from `contentDocument` returning `null`.

## 6. Site Isolation and Other Isolation Mechanisms

Easily confused names include *site isolation*, *origin isolation*, *cross-origin isolation*, and *agent cluster*. They are related, yet distinct.

### 6.1 Origin-Agent-Cluster (OAC)

A server can send:

```http
Origin-Agent-Cluster: ?1
```

This header hints to the browser (if supported) to organize **agent clusters per origin**, rather than grouping related compatible origins in the same execution cluster. It strengthens separation between origins and restricts certain forms of resource sharing/legacy origin relaxation.

The value can be observed via:

```javascript
console.log(window.originAgentCluster);
```

Supported values and implementation semantics depend on the browser. **OAC is not a guarantee that every origin receives its own OS process**. The `document.domain` API once used to relax SOP across subdomains is now deprecated; new applications should use `postMessage` and explicit APIs instead.

### 6.2 COOP: Separating Relationships Between Top-Level Windows

**Cross-Origin-Opener-Policy (COOP)** controls whether a top-level document can share a *browsing context group* with other windows:

```http
Cross-Origin-Opener-Policy: same-origin
```

When applied, the browser can sever `window.opener` relationships with cross-origin popups or render references returned by `window.open` unusable as before. This is a change to **window relationships**, not a syntax toggle for iframe site isolation.

Payment/login applications using popups must carefully test callback flows when adding COOP.

### 6.3 COEP, CORP, and Cross-Origin Isolated State

**Cross-Origin-Embedder-Policy (COEP)** can require a document to embed only cross-origin resources that have an appropriate opt-in mechanism. For example:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

When additional secure-context and browser-policy requirements are met, an appropriate combination of COOP and COEP allows the document to achieve **cross-origin isolated** state, useful for certain sensitive APIs.

```javascript
console.log(window.crossOriginIsolated);
```

Key distinction: `crossOriginIsolated === true` is a web policy state with its own conditions; it is **not a switch or direct measurement confirming every iframe runs in a separate process**.

**Cross-Origin-Resource-Policy (CORP)** is a response header sent by a resource to control certain *no-CORS* resource loads. For example, for a resource restricted to same-site:

```http
Cross-Origin-Resource-Policy: same-site
```

If a resource needs to be embeddable from any origin, the provider can consider `Cross-Origin-Resource-Policy: cross-origin` depending on how public the resource is. CORP is not equivalent to CORS response-reading permission. COEP `require-corp` can also break images, scripts, or embedded assets that lack appropriate configuration; real-world testing is essential.

### 6.4 CSP, Sandbox, and Frame Policies

To **prevent other pages from framing a sensitive page**, the sensitive page's server can return:

```http
Content-Security-Policy: frame-ancestors 'none'
X-Frame-Options: DENY
```

`frame-ancestors` is enforced via an **HTTP response header** (not supported via `<meta>`) and helps prevent clickjacking. If a portal legitimately needs to frame the page, use an explicit origin allowlist.

To **restrict the capabilities of embedded content**, the embedding page can use:

```html
<iframe
  title="Untrusted preview"
  sandbox=""
  srcdoc="<p>Preview content</p>">
</iframe>
```

`sandbox=""` locks down many capabilities, including scripts, and gives the content an opaque origin. If scripts must run while keeping origins separated, `sandbox="allow-scripts"` can be used while evaluating required permissions. Avoid combining `allow-scripts` and `allow-same-origin` for untrusted same-origin content, as that can defeat the isolation goal.

These mechanisms govern **web privileges and framing rights**, whereas site isolation handles **process architecture**.

## 7. Relationship to Cookies and SameSite Policies

Site isolation uses the site concept but is **not** a cookie-management mechanism. Cookies follow domain/host, path, `Secure`, `HttpOnly`, `SameSite`, and browser-specific cookie/partitioning policies.

```http
Set-Cookie: session=opaque-value; Path=/; Secure; HttpOnly; SameSite=Lax
```

Examples:

- `https://app.example.com` and `https://api.example.com` are typically **same-site** yet **cross-origin**.
- A cookie set with `Domain=example.com` can apply to matching subdomains; cookies are not partitioned by port like origins.
- The `SameSite` attribute evaluates **cookie-sending context**, and does not grant DOM access.
- A compromised same-site subdomain can generate same-site requests; thus `SameSite` alone cannot mitigate all CSRF variants.

**Consequence:** never treat “the iframe runs in another process” as proof that cookies were not sent, and never treat “the cookie is same-site” as proof that an embedded page can read the DOM. The backend must still enforce authentication, authorization, and CSRF protection for state-changing operations.

## 8. Hands-On: Observing the Difference Between Site and Origin

To observe both types of boundaries, serve two sample HTML files from local HTTP servers. Use the following addresses (have the iframe server listen on loopback so both `localhost` and `127.0.0.1` are reachable):

| Role | URL | Relationship to parent page |
| --- | --- | --- |
| Parent page | `http://localhost:3000/index.html` | Baseline origin. |
| Test iframe 1 | `http://localhost:4000/child.html` | **Cross-origin, same-site** (different port). |
| Test iframe 2 | `http://127.0.0.1:4000/child.html` | **Cross-origin, cross-site** (different host/site). |

Both `localhost` and `127.0.0.1` point to the local machine in typical setups, yet **do not become the same site** because of that. Process allocation outcomes may vary by browser and security configuration.

### 8.1 Parent Page: index.html

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Site isolation verification</title></head>
<body>
  <h1>Parent page: localhost:3000</h1>
  <label for="target">Choose iframe URL:</label>
  <select id="target">
    <option value="http://localhost:4000/child.html">
      Cross-origin, same-site
    </option>
    <option value="http://127.0.0.1:4000/child.html">
      Cross-origin, cross-site
    </option>
  </select>
  <iframe id="child" title="Child document" width="500" height="170"></iframe>
  <pre id="result">Loading...</pre>
  <script>
    const frame = document.querySelector("#child");
    const target = document.querySelector("#target");
    const output = document.querySelector("#result");

    function loadFrame() {
      output.textContent = "Loading iframe...";
      frame.src = target.value;
    }

    target.addEventListener("change", loadFrame);
    frame.addEventListener("load", () => {
      const expectedOrigin = new URL(target.value).origin;
      output.textContent =
        "Parent page: " + location.origin + "\n" +
        "Iframe: " + expectedOrigin + "\n" +
        "contentDocument === null: " + (frame.contentDocument === null);

      frame.contentWindow.postMessage(
        { type: "PING", requestId: "lab-1" },
        expectedOrigin
      );
    });

    window.addEventListener("message", (event) => {
      const expectedOrigin = new URL(target.value).origin;
      if (event.origin !== expectedOrigin) return;
      if (event.source !== frame.contentWindow) return;
      if (event.data?.type !== "PONG") return;
      if (event.data.requestId !== "lab-1") return;
      if (typeof event.data.message !== "string") return;
      output.textContent += "\n" + event.data.message;
    });

    loadFrame();
  </script>
</body>
</html>
```

The snippet above only demonstrates origin checking for a simple message. Real applications should use unpredictable request IDs tied to each pending request with a bounded lifetime, especially when exchanging sensitive data.

### 8.2 Child Page: child.html

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Experiment iframe</title></head>
<body>
  <h2>Iframe on port 4000</h2>
  <p id="origin"></p>
  <script>
    document.querySelector("#origin").textContent = location.origin;
    const allowedParentOrigin = "http://localhost:3000";

    window.addEventListener("message", (event) => {
      if (event.origin !== allowedParentOrigin) return;
      if (event.source !== window.parent) return;
      if (event.data?.type !== "PING") return;
      if (event.data.requestId !== "lab-1") return;
      event.source.postMessage(
        {
          type: "PONG",
          requestId: "lab-1",
          message: "PONG from " + location.origin
        },
        allowedParentOrigin
      );
    });
  </script>
</body>
</html>
```

### 8.3 Observation Procedure

1. Open `http://localhost:3000/index.html`. Select the `localhost:4000` iframe. Confirm that the two origins differ due to port, yet share the same site. `frame.contentDocument === null` is expected to be `true`.
2. Switch to `127.0.0.1:4000`. The two documents are now both cross-origin and cross-site, yet the DOM check behaves the same. Both cases can receive `PONG` via `postMessage` when source and payload are validated properly.
3. On **desktop Chromium/Chrome**, open the browser's Task Manager (usually via `Shift+Esc`). If available, enable the **Process ID** column and observe tab/subframe tasks. Cross-site iframes often appear with a separate process. Visibility and allocation depend on version, security flags, and resources; do not use PID numbers as definitive proof of SOP.
4. In DevTools, inspect the iframe tree and Console. Try reading `frame.contentWindow.document.body` from the parent page; for both iframe URLs, this operation typically throws `SecurityError`. That illustrates SOP, and **does not by itself prove site isolation**.
5. Disable the `message` handler or change `targetOrigin` to a mismatched origin; observe that the message is not accepted/delivered as expected. Restore the proper configuration and retest.
6. Try adding `sandbox="allow-scripts"` to the iframe. The child document now has an opaque origin (due to omitting `allow-same-origin`), so the parent page's current `event.origin` check rejects the `PONG` reply. Never relax the check to all origins to paper over a design issue.

**Key takeaway:** differences in **site** can affect renderer allocation; differences in **origin** decide DOM permissions under SOP; meanwhile, `postMessage` still operates when permitted by the protocol and other policies.

## 9. Practical Application: Choosing Defenses

Suppose an e-commerce system has:

```text
https://shop.example.com       Main application
https://admin.example.com      Admin console (same-site, cross-origin)
https://payments.example.net   Payment partner (cross-site)
https://cdn.example.net        Third-party asset server (cross-site)
```

Sound design choices:

1. **Admin:** strong authentication and independent backend authorization; do not assume same-site means same privileges. Where possible, separate untrusted content from the admin origin and apply CSP/Trusted Types.
2. **Payments:** embed or open popups per the partner's technical contract; restrict origins in `postMessage` and verify transaction outcomes on the backend. Test the impact of COOP before using popups.
3. **CDN:** allow loading only required assets and explicitly configure CSP/CORS/CORP; do not treat scripts from a CDN as “running in the CDN's origin” once included via a `script` tag.
4. **Cookies:** set `Secure`, `HttpOnly`, and `SameSite` per business flow; restrict `Domain` and `Path` scope; implement CSRF defenses where needed.
5. **Clickjacking defense:** return an appropriate `Content-Security-Policy: frame-ancestors ...` on pages containing sensitive actions.
6. **Verification:** test same-origin, cross-origin same-site, and cross-site scenarios; never extrapolate from a single localhost case.

### Common Misconceptions

| Claim | Accurate assessment |
| --- | --- |
| “Site isolation prevents all XSS.” | False. XSS executes inside the application's own origin; safe DOM handling, CSP, and Trusted Types are needed. |
| “Cross-origin always means a separate renderer process.” | False. Origin and site boundaries do not coincide; process allocation depends on the browser. |
| “Same-site pages can read each other's DOM.” | False. SOP checks origin, not merely registrable domain. |
| “COOP, COEP, and site isolation are the same thing.” | False. COOP/COEP are web policies with specific effects; site isolation is browser process architecture. |
| “Moving content into an iframe makes it safe.” | False. You must examine origin, sandbox, framing permissions, messaging, and the nature of the content. |
| “CORS blocks CSRF requests because they run in different processes.” | False. CORS mainly governs script response reading; CSRF requires server-side protection. |

## 10. Check Questions and Exercises

1. Why can `https://a.example.com` and `https://b.example.com` be same-site yet not same-origin? How does that affect the DOM and renderer?
2. Can a cross-site iframe display inside the main tab even when rendered by a different process? What mechanism does the browser use to coordinate?
3. How does site isolation help mitigate risks from Spectre? Why does it not eliminate all side channels?
4. Does `Origin-Agent-Cluster: ?1` guarantee creating a separate OS process for each origin?
5. Does `window.crossOriginIsolated === true` prove that every cross-origin iframe is rendered by a separate renderer?
6. Why can a login popup break when enabling `Cross-Origin-Opener-Policy: same-origin`?
7. If a site already uses OOPIF for ad iframes, does it still need `frame-ancestors`, XSS defenses, and CSRF protection? Explain for each attack type.
8. Use browser tools to compare two iframes: `http://localhost:4000` and `http://127.0.0.1:4000` with parent `http://localhost:3000`. Separate your conclusions for origin, site, SOP, and processes.

## 11. Summary

**Site isolation** increases security by placing content from different sites into isolated renderer processes where supported by the browser. This mechanism adds memory and sandboxing boundaries beneath SOP, making it especially valuable for reducing data-leakage risks from renderer exploits or side channels such as Spectre.

Three separate questions must be answered when designing and verifying browser security:

- **Which origin?** To determine DOM, storage, and API access boundaries under SOP/CORS.
- **Which site?** To understand cookie same-site relationships and renderer separation possibilities under site isolation.
- **Which policies?** To control iframes, popups, resources, the DOM, and sensitive actions using CSP, Trusted Types, COOP/COEP, CORP, sandboxing, security headers, authentication, and CSRF protection.

Practicing across different origins/sites and inspecting DevTools helps separate these defense layers clearly, avoiding the mistake of expecting a single mechanism to replace the entire web application security design.
