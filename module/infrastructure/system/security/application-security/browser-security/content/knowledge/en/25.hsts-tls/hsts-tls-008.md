# Secure Context: When Does the Browser Treat a Page as a Secure Context?

## 1. What Is a Secure Context?

A **secure context** is a web environment that the browser considers trustworthy enough to grant access to Web APIs capable of affecting the user's device, data, or privacy. These APIs are commonly referred to as **powerful features**.

For example, features such as Geolocation, camera/microphone, Service Workers, the Clipboard API, and the Web Crypto Subtle API generally require a secure context. The rationale is that websites should not easily request location, access devices, or register background code when content could be tampered with in transit.

In common cases, an HTTPS page with a valid certificate is a secure context. However, HTTPS is not the only path: browsers also treat `localhost` and loopback addresses such as `127.0.0.1` or `::1` as trustworthy in development environments, even over HTTP.

Conversely, merely seeing a URL starting with `https://` is not enough to conclude that every subdocument inside is a secure context. The browser also evaluates the document's origin and its ancestor browsing context chain. An HTTPS page embedded inside an untrusted HTTP page may not be treated as a secure context.

**Principle:** a secure context is a foundational prerequisite for the browser to consider granting certain sensitive APIs. It does not prove the application is free of XSS, does not replace authentication/authorization, and does not automatically grant device permissions.

This article belongs to the **HSTS and TLS** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The topic connects TLS, HSTS, and secure contexts with origins, ancestor chains, mixed content, Permissions Policy, and protected Web APIs.

After this lesson, you will be able to:

- Explain secure contexts and the concept of a potentially trustworthy origin.
- Identify HTTPS, `localhost`, and loopback addresses as common cases.
- Analyze why an HTTPS child page may not be a secure context if an ancestor is insecure.
- Inspect status using `window.isSecureContext`.
- Distinguish secure contexts from user permissions and Permissions Policy.
- Explain the roles of TLS and HSTS in enabling conditions for a secure context.
- Distinguish secure contexts from SOP, CORS, CSP, and cross-origin isolation.
- Practice testing `localhost`, loopback addresses, and LAN IP addresses.

## 2. Potentially Trustworthy Origin

The Secure Contexts Standard uses the concept of a **potentially trustworthy origin**. The browser evaluates a document's origin before determining whether it can execute in a secure context.

### 2.1. HTTPS and WSS

Origins using HTTPS or WSS are common examples of trustworthy origins:

```text
https://app.example.com
https://api.example.com
wss://socket.example.com
```

HTTPS protects HTTP connections with TLS. WSS is WebSocket over TLS. For a web page, a secure context is determined by the document's origin; opening a WSS connection from an HTTP page does not turn that HTTP page itself into a secure context.

TLS must be configured properly to authenticate the server and protect data in transit. Never treat a user bypassing a certificate warning as proof that an endpoint has been securely authenticated. Verify certificates, hostnames, and trust chains according to the deployment environment.

### 2.2. `localhost` and Loopback Addresses

Browsers allow certain local origins to be treated as potentially trustworthy to support development:

```text
http://localhost:3000
http://127.0.0.1:8080
http://[::1]:8080
```

These addresses represent the local machine or loopback interface. Accordingly, an app running at `http://localhost:3000` typically has `window.isSecureContext === true`, even though the scheme is HTTP.

This is an intentional exception so developers can test Service Workers, Geolocation, and other APIs requiring a secure context on development machines.

### 2.3. LAN Addresses Are Not Like Loopback

A private network address such as:

```text
http://192.168.1.20:8080
http://10.0.0.15:3000
```

is not automatically treated as trustworthy merely because it belongs to an internal network. It is not a loopback address. Browsers generally consider such HTTP origins insecure unless special configuration or additional trust mechanisms are applied.

Key differences:

| URL | Case | Typical Result |
|---|---|---|
| `http://localhost:3000` | Local hostname | Potentially trustworthy |
| `http://127.0.0.1:3000` | IPv4 loopback | Potentially trustworthy |
| `http://[::1]:3000` | IPv6 loopback | Potentially trustworthy |
| `http://192.168.1.20:3000` | Private IP on LAN | Not automatically trustworthy |
| `http://app.example.com` | Standard HTTP website | Not trustworthy |
| `https://app.example.com` | HTTPS website | Potentially trustworthy |

Never implement custom security logic using string matching such as "hostname starts with 192.168". Let the browser determine secure context status and check via standard APIs.

### 2.4. Special Schemes

Certain special schemes or environments such as `file:`, extension URLs, or internal browser URLs follow rules dependent on specifications and implementations. Do not build production architectures assuming all local files or custom schemes are secure contexts.

`blob:` URLs typically inherit the origin of the environment that created the blob; `about:blank` may inherit its creator's origin. `data:` typically yields an opaque origin. For special documents, check `window.isSecureContext` in the actual browser and context.

## 3. Browsers Evaluate the Entire Ancestor Chain

A document does not just need a trustworthy origin of its own. For documents inside frames, the browser also checks ancestor browsing contexts.

### 3.1. Top-Level HTTPS Page

Example:

```text
Top-level: https://app.example.com
Origin: https://app.example.com
Ancestor chain: top-level document only
```

If the connection and origin are considered trustworthy by the browser, the document is generally a secure context.

### 3.2. HTTPS Iframe Inside an HTTPS Parent

Example:

```text
Parent: https://app.example.com
Child:  https://widget.example.net
```

The two pages are cross-origin, yet both use HTTPS and the ancestor chain is trustworthy. The child can be a secure context. However, permission to use APIs inside the iframe still depends on browser permissions, Permissions Policy, user activation, and API-specific requirements.

A secure context does not make two origins same-origin. SOP still applies.

### 3.3. HTTPS Iframe Inside an HTTP Parent

Example:

```text
Parent: http://legacy.example.com
Child:  https://widget.example.net
```

The child has an HTTPS origin, yet the ancestor chain includes an untrustworthy document. Therefore, the child is not treated as a secure context. APIs requiring a secure context may be unavailable inside the child.

This is why you cannot look solely at an iframe's URL and draw conclusions. You must inspect the entire chain of parent documents.

### 3.4. Example Matrix

| Parent | Child | Child Secure Context? |
|---|---|---|
| HTTPS | HTTPS | Possibly, if the origin and full ancestor chain are trustworthy |
| Standard HTTP website | HTTPS | No |
| HTTPS | Standard HTTP website | No |
| HTTP `localhost` | HTTP `localhost` | Typically yes, as `localhost` is treated as trustworthy |
| HTTPS | HTTP `localhost` | Usually still a secure context because `localhost`/loopback is potentially trustworthy; check policies and APIs separately |

The ancestor chain rule prevents an insecure page from embedding an HTTPS page and using the child as a trusted proxy to invoke sensitive APIs.

### 3.5. Checking Inside a Frame

You can check directly inside the child document:

```js
console.log("Child secure context:", window.isSecureContext);
console.log("Child origin:", location.origin);
```

The parent should not infer the child's status solely from `iframe.src`. Inspect inside the frame itself via DevTools or display status from a script running inside the child.

## 4. Powerful Features Commonly Requiring a Secure Context

A secure context is a prerequisite for many APIs capable of accessing devices or sensitive data. The exact list varies by browser and version.

| API / Feature | Example | Common Additional Conditions |
|---|---|---|
| Geolocation | `navigator.geolocation` | User permission granted, allowed by Permissions Policy |
| Camera/microphone | `navigator.mediaDevices.getUserMedia()` | Permission, user activation or UX conditions, Permissions Policy |
| Service Worker | `navigator.serviceWorker.register()` | Same-origin script and scope rules |
| Clipboard API | `navigator.clipboard` | Permission, user activation, and browser policy |
| Web Crypto Subtle API | `crypto.subtle` | Browser support and secure context |
| Notifications | `Notification.requestPermission()` | Permission and browser interaction requirements |
| Device/newer APIs | Hardware or device APIs | May require permissions, policies, and user activation |

### 4.1. Secure Context Does Not Automatically Grant Permissions

An HTTPS page can be a secure context yet still fail to read location or camera if the user denies permission.

Example:

```js
if (!window.isSecureContext) {
  console.warn("Page is not running in a secure context");
} else if (!navigator.geolocation) {
  console.warn("Browser does not support the Geolocation API");
} else {
  navigator.geolocation.getCurrentPosition(
    (position) => {
      console.log(position.coords.latitude, position.coords.longitude);
    },
    (error) => {
      console.error("Failed to retrieve location:", error.message);
    }
  );
}
```

This snippet requests location only after checking the environment and API availability. The browser may still prompt or deny access depending on permissions, policies, user settings, or document state.

### 4.2. Feature Detection and Secure-Context Detection

Do not check a single API property and conclude the page is secure. Two distinct questions:

- `window.isSecureContext`: does the browser consider this document a secure context?
- `navigator.geolocation`, `navigator.clipboard`, `navigator.mediaDevices`: is the corresponding API exposed in the current environment?

Example:

```js
const capabilities = {
  secureContext: window.isSecureContext,
  geolocation: "geolocation" in navigator,
  clipboard: "clipboard" in navigator,
  mediaDevices: "mediaDevices" in navigator,
  serviceWorker: "serviceWorker" in navigator,
  cryptoSubtle: Boolean(window.crypto && crypto.subtle)
};

console.table(capabilities);
```

API presence does not mean permission has been granted. Absence may be due to lack of browser support or secure-context gating; Permissions Policy and user permissions can also cause API calls to fail even when the property is exposed. Check each condition separately rather than collapsing everything into a single "secure" flag.

### 4.3. Service Workers Are a Clear Example

A Service Worker can intercept requests, cache responses, and run background tasks. If ordinary HTTP websites were allowed to register Service Workers, an on-path attacker could replace the script or tamper with loading.

Therefore, Service Workers can be registered only in a secure context, with a development exception for `localhost`/loopback.

```js
if ("serviceWorker" in navigator && window.isSecureContext) {
  navigator.serviceWorker.register("/service-worker.js")
    .then((registration) => {
      console.log("Registered:", registration.scope);
    })
    .catch((error) => {
      console.error("Registration failed:", error);
    });
}
```

Do not use this condition as a substitute for reviewing Service Worker contents. Scripts still need to be reviewed, safely updated, and served from the right origin.

## 5. Permissions Policy and Iframes

A page can be a secure context while an API remains blocked by **Permissions Policy**. This policy controls which documents are allowed to use specific features.

### 5.1. Restricting via Response Headers

Example allowing Geolocation only within the current origin:

```http
Permissions-Policy: geolocation=(self), camera=(), microphone=()
```

- `geolocation=(self)`: allows the current origin.
- `camera=()`: prevents any origin from using the camera.
- `microphone=()`: prevents any origin from using the microphone.

Syntax and support levels should be checked against target browsers. Policies can be inherited and further restricted in child browsing contexts.

### 5.2. Delegating to Iframes

If a cross-origin iframe genuinely needs Geolocation, the parent may need to grant access via policy and the `allow` attribute:

```http
Permissions-Policy: geolocation=(self "https://maps.example.net")
```

```html
<iframe
  src="https://maps.example.net/widget"
  allow="geolocation"
  title="Map">
</iframe>
```

This is only part of the process. The child must still be a secure context; the user must still grant permission if prompted by the browser; and neither parent nor child policies may forbid the feature.

### 5.3. Three Layers of Conditions to Distinguish

For an API to work, multiple layers typically must be satisfied:

1. **Secure context:** the document is sufficiently trustworthy per the browser.
2. **Permissions Policy:** the document is permitted to use that feature.
3. **User permission / activation:** the user granted permission and interactions meet API rules.

One layer does not replace another. When an API fails, check Console, Permissions Policy, permission settings, and `window.isSecureContext`.

## 6. TLS, HSTS, and Secure Contexts

TLS and HSTS help websites be reached reliably over HTTPS. A secure context is the result of the browser evaluating the origin and ancestor chain. These three concepts are related but not synonymous.

### 6.1. TLS Provides a Secure Transport Channel

TLS protects data between browser and server via:

- **Confidentiality:** on-path eavesdroppers cannot easily read content.
- **Integrity:** data cannot easily be modified without detection.
- **Server authentication:** the browser verifies the server via certificates and hostnames.

HTTPS is HTTP over TLS. A properly configured HTTPS page normally provides the foundation for a secure context.

TLS does not protect an application against XSS or flawed authorization logic. If malicious script executes on the page, it can invoke whatever APIs the page is allowed to use even over a completely valid HTTPS connection.

### 6.2. HSTS Forces Browsers to Use HTTPS

HTTP Strict Transport Security (HSTS) allows a server to declare that browsers must access the host over HTTPS for a period of time.

Example HTTPS response:

```http
Strict-Transport-Security: max-age=31536000; includeSubDomains
```

- `max-age`: duration in seconds the browser remembers the policy.
- `includeSubDomains`: applies the policy to subdomains of the host sending the header.
- HSTS is accepted by the browser only when received over a secure connection; headers sent over plain HTTP are ignored.

Once a browser remembers HSTS, it automatically upgrades certain HTTP navigations to that host to HTTPS before sending the request. HSTS reduces downgrade and SSL stripping risks.

### 6.3. First Visit and HSTS Preload

Before the browser receives an HSTS policy from the server, the first visit can still begin on HTTP if a user or link uses an HTTP URL. HSTS preload is a mechanism whereby certain domains are built directly into browsers' HSTS lists, protecting even the first visit in browsers carrying that list.

Do not send `includeSubDomains` if any subdomain is not yet ready for HTTPS. Before submitting for preloading, verify all requirements and HTTPS availability across every related hostname.

### 6.4. How Does HSTS Support Secure Contexts?

Typical chain of relationships:

```mermaid
flowchart TD
    A["Browser accesses host"] --> B{"HSTS policy already cached?"}
    B -- "Yes" --> C["Upgrade navigation to HTTPS"]
    B -- "No" --> D["May start over HTTP"]
    C --> E["TLS handshake and server authentication"]
    D --> F["Server may redirect to HTTPS"]
    F --> E
    E --> G["HTTPS document loaded"]
    G --> H["Browser evaluates origin and ancestor chain"]
    H --> I["Secure context if trust conditions pass"]
```

HSTS does not magically turn an arbitrary HTTP page into a secure context. It guides the browser to HTTPS for a host with a policy. After the document loads, the browser still evaluates the origin, ancestor chain, and secure-context rules.

## 7. Mixed Content Is a Separate Issue

An HTTPS page may attempt to load HTTP resources:

```html
<script src="http://cdn.example.net/app.js"></script>
<img src="http://cdn.example.net/banner.webp" alt="Banner">
```

Browsers enforce **Mixed Content** rules to protect HTTPS documents from insecure resources. Some active content such as scripts is typically blocked; some passive content such as images may be auto-upgraded or handled per browser rules.

Mixed content and secure context are related yet separate checks:

- Secure context evaluates the document's origin and ancestor chain.
- Mixed Content governs how an HTTPS document loads insecure resources.

Therefore, `window.isSecureContext === true` does not prove all subresources were loaded securely. Inspect Network and Console for mixed-content warnings or blocked requests.

### 7.1. Fixing Mixed Content

Prioritize:

- Serving all scripts, stylesheets, APIs, and critical resources over HTTPS.
- Updating hard-coded URLs in HTML, CSS, JavaScript, and CMS configurations.
- Using relative URLs when architecturally appropriate.
- Configuring CSP `upgrade-insecure-requests` as a migration aid after confirming all resources have HTTPS.
- Monitoring CSP/mixed-content reports and testing actual pages.

Do not rely on browser image auto-upgrading to cover lingering HTTP dependencies.

## 8. How Secure Contexts Differ from Other Security Mechanisms

These concepts often appear together yet answer different questions.

| Mechanism | Primary Question | Example |
|---|---|---|
| Secure context | Is the document trustworthy enough to use powerful APIs? | `window.isSecureContext` |
| TLS | Is the connection to the server encrypted, integrity-protected, and authenticated? | HTTPS |
| HSTS | Must the browser upgrade navigations for this host to HTTPS? | `Strict-Transport-Security` |
| SOP | Is a script allowed to access data/DOM of another origin's document? | Same-origin DOM access |
| CORS | Can JavaScript read cross-origin responses? | `Access-Control-Allow-Origin` |
| CSP | What content is the document permitted to load and execute? | `script-src` |
| Permissions Policy | Which frames/origins may use specific features? | `geolocation=(self)` |
| COOP/COEP | Do browsing contexts and cross-origin resources satisfy isolation rules? | `crossOriginIsolated` |

### 8.1. Secure Context Is Not Same-Origin

Two HTTPS pages on different hosts can both be secure contexts yet remain cross-origin. A secure context does not allow one page to read the other page's DOM.

### 8.2. Secure Context Is Not CORS Permission

An HTTPS page can call a cross-origin HTTPS API and still be blocked by CORS from reading the response if the server does not permit that origin. Secure context does not automatically add `Access-Control-Allow-Origin`.

### 8.3. Secure Context Is Not Cross-Origin Isolation

Some APIs such as `SharedArrayBuffer` in modern browsers also require cross-origin isolation. This typically requires satisfying COOP/COEP and related rules. `window.isSecureContext === true` does not guarantee `window.crossOriginIsolated === true`.

### 8.4. Secure Context Does Not Prevent XSS

If an application has XSS, malicious script can still run inside a secure context and abuse whatever permissions the page was granted. Continue using output encoding, safe DOM APIs, CSP, Trusted Types, CSRF protection, and server-side authorization.

## 9. Checking Secure Context in Applications

### 9.1. Using `isSecureContext`

Standard API to check:

```js
if (window.isSecureContext) {
  console.log("Document is a secure context");
} else {
  console.warn("Document is not a secure context");
}
```

This is the browser's signal for the current document. For iframes, run the check inside the iframe; the parent's result does not necessarily match the child's.

### 9.2. Checking Both APIs and Permission Readiness

You can inspect diagnostics without immediately prompting for permissions:

```js
function inspectEnvironment() {
  return {
    origin: location.origin,
    protocol: location.protocol,
    secureContext: window.isSecureContext,
    geolocationAvailable: "geolocation" in navigator,
    mediaDevicesAvailable: Boolean(navigator.mediaDevices),
    clipboardAvailable: Boolean(navigator.clipboard),
    serviceWorkerAvailable: "serviceWorker" in navigator,
    crossOriginIsolated: window.crossOriginIsolated
  };
}

console.table(inspectEnvironment());
```

Never request camera, microphone, or location permission solely to test for a secure context. Feature detection should not trigger permission prompts.

### 9.3. Do Not Write Custom Scheme Allowlists

Avoid code such as:

```js
// Insufficient to accurately determine a secure context.
const secure = location.protocol === "https:";
```

This misses `localhost`/loopback and ignores the ancestor chain. Likewise, do not blindly treat every private hostname or every local file as trustworthy.

Use `window.isSecureContext` for browser-side decisions. The server must still verify authentication, authorization, and request origin independently.

## 10. Local Lab: Comparing `localhost`, Loopback, and LAN IP

This lab uses a Node.js HTTP server serving the same page at multiple addresses. The goal is to observe how browsers evaluate secure context for `localhost`/loopback versus a LAN IP address.

### 10.1. Create `secure-context-lab.mjs`

```js
import { createServer } from "node:http";

const html = [
  "<!doctype html>",
  "<html lang=\"en\">",
  "<head>",
  "  <meta charset=\"utf-8\">",
  "  <meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">",
  "  <title>Secure context lab</title>",
  "</head>",
  "<body>",
  "  <h1>Secure context lab</h1>",
  "  <p>Origin: <strong id=\"origin\"></strong></p>",
  "  <p>Secure context: <strong id=\"secure\"></strong></p>",
  "  <h2>API availability</h2>",
  "  <ul id=\"features\"></ul>",
  "  <p id=\"note\"></p>",
  "  <script>",
  "    document.getElementById(\"origin\").textContent = location.origin;",
  "    document.getElementById(\"secure\").textContent = String(window.isSecureContext);",
  "    const features = [",
  "      [\"Geolocation\", \"geolocation\" in navigator],",
  "      [\"MediaDevices\", Boolean(navigator.mediaDevices)],",
  "      [\"Clipboard\", Boolean(navigator.clipboard)],",
  "      [\"Service Worker\", \"serviceWorker\" in navigator],",
  "      [\"Web Crypto Subtle\", Boolean(window.crypto && crypto.subtle)]",
  "    ];",
  "    const list = document.getElementById(\"features\");",
  "    for (const [name, available] of features) {",
  "      const item = document.createElement(\"li\");",
  "      item.textContent = name + \": \" + available;",
  "      list.append(item);",
  "    }",
  "    document.getElementById(\"note\").textContent =",
  "      \"API availability does not mean permission has been granted.\";",
  "  </script>",
  "</body>",
  "</html>"
].join("\n");

const server = createServer((req, res) => {
  if (req.url !== "/" && req.url !== "/index.html") {
    res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
});

server.listen(8080, "0.0.0.0", () => {
  console.log("Open http://localhost:8080");
  console.log("You can also test http://127.0.0.1:8080");
});
```

### 10.2. Run the Server

Inside the folder containing the file:

```bash
node secure-context-lab.mjs
```

Open sequentially:

- `http://localhost:8080`
- `http://127.0.0.1:8080`

These two URLs are loopback cases normally treated by browsers as potentially trustworthy. Observe the Secure context line and the API list.

To test a LAN address, obtain the development machine's IPv4 address via OS tools and open `http://<LAN-IP>:8080` from that machine or another device on the same network. A private IP like `192.168.x.x` is generally not treated as a secure context solely for being on a LAN.

### 10.3. Expected Results

| Address | Typical Result |
|---|---|
| `http://localhost:8080` | `isSecureContext` is `true` |
| `http://127.0.0.1:8080` | `isSecureContext` is `true` |
| `http://[::1]:8080` | `isSecureContext` is `true` if server listens on IPv6 loopback |
| `http://192.168.x.x:8080` | Typically `false` |
| `https://domain-with-valid-certificate` | Typically `true`, if ancestor chain is also trustworthy |

Results can differ if the browser runs with development flags, enterprise policies, or trust exceptions. Record the browser and environment when comparing.

### 10.4. DevTools Observations

1. Open Console and run `window.isSecureContext`.
2. Record `location.origin` and `location.protocol`.
3. Compare `localhost` with the LAN IP address.
4. Check API availability; do not invoke sensitive APIs or grant permissions unnecessarily.
5. Open the Security/Network tab to inspect HTTPS and certificates in HTTPS environments.
6. Test the same page inside an iframe in a test setup with an HTTP parent and an HTTPS child; check `window.isSecureContext` from inside the child.
7. Try switching the parent to HTTPS and observe the change once the entire ancestor chain is trustworthy.

Never use browser flags that bypass certificates or custom trust settings as production configuration.

## 11. Deployment Checklist

Before shipping a feature that requires a secure context:

1. **Origin:** Is the document served over HTTPS or an origin considered trustworthy by browsers?
2. **Ancestor chain:** If running inside an iframe, are all ancestors trustworthy?
3. **TLS:** Is the certificate valid for the hostname, unexpired, and trusted by browsers?
4. **HSTS:** Does the host emit HSTS over HTTPS? Is `includeSubDomains` safe for all subdomains?
5. **Mixed content:** Are any HTTP resources embedded in the HTTPS page?
6. **Feature detection:** Are `window.isSecureContext` and the specific API checked?
7. **Permissions Policy:** Is the feature blocked by a parent policy or response header?
8. **User permission:** Are user denials or revocations handled gracefully?
9. **Iframe:** For cross-origin children, has the parent delegated the feature via `allow` and Permissions Policy when needed?
10. **Service Worker:** Is the script same-origin, properly scoped, and securely updated?
11. **Fallback:** If the API is unavailable or the context is insecure, does the UI explain and provide an appropriate fallback path?
12. **Environment:** Has it been tested across `localhost`, staging, production, and target browsers?
13. **Security boundary:** Have you avoided treating secure context as a replacement for SOP, CORS, CSP, CSRF, or authorization?

## 12. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Only HTTPS is a secure context." | `localhost` and loopback addresses are also commonly considered trustworthy for development. |
| "Every internal IP is trusted." | Private LAN IPs are not automatically loopback or secure contexts. |
| "HTTPS on the iframe alone is enough." | The browser also checks the document's ancestor chain. |
| "Secure context automatically grants camera/location permission." | Permissions, Permissions Policy, and API rules still apply. |
| "An API existing on `navigator` means permission is granted." | Feature availability does not mean permission granted. |
| "HSTS and secure context are the same thing." | HSTS instructs the browser to use HTTPS; secure context is the evaluation of origin and ancestor chain. |
| "`isSecureContext` true means there is no mixed content." | Mixed Content is a separate check for subresources. |
| "Secure context prevents XSS." | XSS can still run on HTTPS pages and abuse page privileges. |
| "HTTPS makes two websites same-origin." | HTTPS does not change SOP's scheme/host/port rules. |
| "CORS is automatically enabled on HTTPS." | CORS still requires response headers allowing an origin to read data. |
| "Secure context means `crossOriginIsolated`." | Cross-origin isolation additionally requires COOP/COEP and compliant resources. |
| "You can check via `protocol === 'https:'`." | That misses `localhost` and ignores the ancestor chain. |

## 13. Review Questions

1. What is a secure context and why do browsers require it for certain powerful APIs?
2. What is a potentially trustworthy origin?
3. Why can `http://localhost` be a secure context while `http://app.example.com` is not?
4. How does `127.0.0.1` differ from `192.168.1.20` with respect to secure contexts?
5. What else does the browser evaluate besides the document's own origin when determining secure context inside an iframe?
6. Why might an HTTPS iframe inside an HTTP parent not be a secure context?
7. What does `window.isSecureContext` tell you and what does it not tell you?
8. Does a secure context automatically grant Geolocation or camera permission?
9. What role does Permissions Policy play for APIs in cross-origin iframes?
10. Which security properties does TLS contribute to a connection?
11. Which risks does HSTS mitigate and why must the first visit still be considered?
12. How does Mixed Content differ from secure-context evaluation?
13. How does a secure context differ from SOP and CORS?
14. Why does `window.isSecureContext === true` not imply `window.crossOriginIsolated === true`?

**Guided Answers:** (1) An environment the browser evaluates as trustworthy enough to consider granting powerful APIs. (2) An origin treated as trustworthy by the browser under the Secure Contexts Standard. (3) `localhost` is treated as trustworthy for development; ordinary HTTP websites are not. (4) `127.0.0.1` is loopback; `192.168.1.20` is a private LAN IP. (5) The browsing context's ancestor chain. (6) An untrustworthy parent prevents the child from satisfying secure-context conditions. (7) It indicates the browser evaluates the current document as a secure context; it does not prove permissions are granted or the app is safe from XSS. (8) No; permissions and policies are still required. (9) It restricts which frames/origins may use features and enables delegation when appropriate. (10) Confidentiality, integrity, and server authentication. (11) HSTS forces the browser to upgrade a host to HTTPS once the policy is known; the first visit may lack the policy unless preloaded or covered by another mechanism. (12) Mixed Content governs HTTP subresources in HTTPS documents; secure context evaluates the origin and ancestor chain. (13) Secure context is a prerequisite for powerful APIs; SOP restricts cross-origin access; CORS controls response read permission. (14) Cross-origin isolation also requires COOP/COEP and policy-compliant resources.

## 14. References

- [W3C — Secure Contexts](https://www.w3.org/TR/secure-contexts/): Definition of secure context, potentially trustworthy origin, and ancestor chain.
- [MDN — Secure contexts](https://developer.mozilla.org/en-US/docs/Web/Security/Secure_Contexts): Explanation of HTTPS, `localhost`, and APIs requiring a secure context.
- [MDN — Window.isSecureContext](https://developer.mozilla.org/en-US/docs/Web/API/Window/isSecureContext): API for checking a document's secure context.
- [MDN — Geolocation API](https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API): Geolocation and secure context/permission requirements.
- [MDN — ServiceWorkerContainer.register()](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register): Conditions for registering a Service Worker.
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): Feature control in documents and iframes.
- [MDN — Strict-Transport-Security](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Strict-Transport-Security): HSTS, `max-age`, and `includeSubDomains`.
- [MDN — Mixed content](https://developer.mozilla.org/en-US/docs/Web/Security/Mixed_content): Rules for loading HTTP resources on HTTPS pages.
- [OWASP — Transport Layer Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html): TLS configuration and connection protection.

**Connection to the Web Security Model:** Secure context indicates whether the browser can treat a document as a trustworthy environment for exposing sensitive Web APIs. TLS protects the transport channel, HSTS keeps browsers on HTTPS, and the ancestor chain prevents an HTTPS page embedded in an HTTP page from improperly inheriting trust. Secure context remains independent of SOP, CORS, CSP, permissions, and authorization; each layer must be verified according to its exact role.
