# Permissions Policy Header: Restricting Browser Features by Origin

**Chapter:** Permissions Policy  
**Module:** `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

**Permissions Policy** is a mechanism that allows websites to control which sensitive browser features a document may use, as well as which features that document may delegate to child iframes. The policy is typically declared via the `Permissions-Policy` HTTP response header. For example, an application can disable the camera and microphone across an entire page, allow geolocation only on the application's own origin, or delegate a feature exclusively to a verified partner origin.

This mechanism helps reduce the attack surface and prevents a third-party widget or iframe from inadvertently using the camera, microphone, location, payments, or sensitive APIs. However, Permissions Policy only decides whether a feature is permitted in the document. It does not grant user consent automatically, does not replace browser permission dialogs, does not authenticate users on the server, and does not replace CSP, SOP, or CORS.

This lesson focuses on the **policy header**: allowlist syntax, default values, restricting and delegating features to iframes, verifying the effective policy, and deploying safely across applications, reverse proxies, and CDNs.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain what Permissions Policy controls and how it differs from browser user permissions.
2. Configure the `Permissions-Policy` HTTP response header with accurate allowlists.
3. Distinguish between `*`, `self`, `()`, and specific origin expressions.
4. Understand each feature's default allowlist and why sensitive features should be declared explicitly.
5. Explain the relationship between the parent page's policy, the iframe `allow` attribute, and the child document's policy.
6. Distinguish Permissions Policy from CSP, CORS, SOP, `sandbox`, and the Permissions API.
7. Verify policies using response headers, DevTools, browser APIs, and automated tests.
8. Deploy consistent headers across HTML routes, iframes, redirects, error pages, and CDN/proxy layers.

## 2. What Problem Does Permissions Policy Solve?

Browsers provide many APIs that can access device resources or capabilities:

- Geolocation can provide the user's location.
- Camera and microphone can access video/audio recording devices.
- Display Capture can share the screen.
- Clipboard API can read or write the clipboard under permitted conditions.
- Payment API can participate in payment flows.
- Fullscreen API can put a document into fullscreen mode.
- Certain APIs related to sensors, autoplay, USB, Web Share, or other features depending on the browser.

These APIs can be useful for an application, but not every page or third party needs them. A main page may embed a video player, map, chat, analytics, or payment widget. Without restrictions, an iframe could request to use a feature its functionality does not require.

Permissions Policy allows document owners to set boundaries: which features are disabled, which features are allowed same-origin, and which features are delegated to specific origins. The browser checks the policy before letting a document use the corresponding API.

### 2.1. Example: A Page with Multiple iframes

Suppose `https://shop.example.test` embeds:

- A map widget from `https://maps.example.test`.
- A chat widget from `https://chat.vendor.test`.
- A payment widget from `https://pay.partner.test`.

The application can allow geolocation only on the main page and map widget, disallow camera/microphone on the chat widget, and allow the payment feature only in the payment frame if the browser supports that feature.

Without an explicit policy, a dependency change could cause a widget to request additional sensitive APIs. Permissions Policy helps the application set limits at the document and iframe levels while making those limits a testable part of the security configuration.

### 2.2. Feature Decision Diagram

```mermaid
flowchart TD
  A["Document calls browser feature"] --> B{"Secure context and API supported?"}
  B -->|"No"| X["API unavailable"]
  B -->|"Yes"| C{"Permissions Policy allows?"}
  C -->|"No"| Y["Browser blocks feature in document"]
  C -->|"Yes"| D{"User/browser granted permission?"}
  D -->|"No"| Z["Prompt or deny per permission state"]
  D -->|"Yes"| E{"Device and runtime conditions ready?"}
  E -->|"No"| F["API returns runtime error"]
  E -->|"Yes"| G["Feature can work"]
```

A successful API call must satisfy multiple conditions. An allowing policy is only one condition among them.

## 3. Permissions-Policy Response Header

### 3.1. Basic Syntax

The header is named:

```http
Permissions-Policy: geolocation=(self), camera=(), microphone=()
```

The header consists of policy directives, each associating a feature name with an allowlist. In modern header syntax, directives are separated by commas.

Several examples:

```http
# Disallow document or iframe from using camera and microphone
Permissions-Policy: camera=(), microphone=()

# Allow only the current origin to use geolocation
Permissions-Policy: geolocation=(self)

# Allow the current origin and one specific partner origin
Permissions-Policy: geolocation=(self "https://maps.example.test")

# Allow all origins (very broad, requires clear justification)
Permissions-Policy: fullscreen=*
```

Check the exact feature names and syntax for target browsers. Not every browser supports every feature or every version of the policy.

### 3.2. Meaning of Allowlist Expressions

| Expression | Meaning |
| --- | --- |
| `*` | Allows all origins meeting policy and other constraints |
| `self` | Allows only the current document's origin |
| `()` | Allows no origins |
| `"https://partner.example"` | Allows a specific origin |
| `src` in iframe `allow` | Allows the origin specified by the iframe's `src` attribute, per container policy syntax |

An origin is defined by **scheme, host, and port**. Therefore, `https://app.example.test` and `http://app.example.test` are two different origins; `https://app.example.test:8443` also differs from the origin using the default port. Do not use simple hostname matching to build allowlists.

In the header, specific origins are enclosed in double quotes according to Permissions Policy syntax. The keyword `self` is a policy token and is not written as an arbitrary origin string.

### 3.3. Empty Allowlists and Wildcards

Use `()` when a feature is completely unnecessary:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Using `*` expands access to every eligible origin within the directive's scope. For camera, microphone, geolocation, or display capture, a wildcard is usually too broad if the application only needs a few specific frames.

Do not add a feature to an allowlist simply because an SDK might use it. Identify what product functionality actually needs, which origin owns the widget, and when the feature is invoked.

### 3.4. Default Allowlists

Each feature has a **default allowlist** defined by the specification. Depending on the feature, the default may allow same-origin, allow more broadly, or disallow. Never assume every feature defaults to `self`.

If a feature does not appear in the header, the browser uses the default allowlist corresponding to that feature. This can keep configurations concise, but harder to read and audit. For sensitive features, declare them explicitly:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(self), display-capture=()
```

This header clearly expresses the application's intent: disable camera, microphone, and display capture; allow geolocation only on the current origin. Verify feature names and browser support before putting them into a production baseline.

### 3.5. The Header Is a Response Policy

`Permissions-Policy` is sent via the document's HTTP response header. Do not rely on `<meta>` tags to configure the policy. For the main page, the header is on the HTML response; for an iframe, the child document's response can also set its own policy to restrict that document and its descendants.

Check the final response after redirects, login routes, HTML error pages, SPA pages, and responses served from a CDN. Having the header only on the homepage does not ensure other documents are protected.

## 4. Policy Inheritance and Delegating to iframes

Permissions Policy is especially important when the main page embeds content from another origin. Three layers must be distinguished:

1. **Parent document policy:** the `Permissions-Policy` header on the parent page's response restricts which features can be used in the document and which features can be forwarded down to child frames.
2. **Iframe container policy:** the `allow` attribute on the `<iframe>` element declares features the parent wants to delegate to that frame.
3. **Child document policy:** the `Permissions-Policy` response header of the embedded page can further restrict features within the child document itself and its descendants.

For a feature to work inside an iframe, constraints from ancestors, the container, and the child document must all allow it. An iframe cannot use the `allow` attribute to re-open a feature that an ancestor policy has forbidden.

### 4.1. Example: Delegating Geolocation Only to a Map Widget

Parent page sends:

```http
Permissions-Policy: geolocation=(self "https://maps.example.test"), camera=(), microphone=()
```

Parent page HTML:

```html
<iframe
  src="https://maps.example.test/embed"
  title="Map"
  allow="geolocation 'src'">
</iframe>
```

The map widget can send its own policy:

```http
Permissions-Policy: geolocation=(self), camera=(), microphone=()
```

In this example:

- The parent page's header allows the `https://maps.example.test` origin to receive geolocation.
- The `allow` attribute delegates geolocation to the origin of the URL in `src`.
- The widget's header allows geolocation within the widget's own origin.
- Camera and microphone remain disabled in the documents governed by their respective policies.

If the map origin is removed from the parent's allowlist, `allow="geolocation 'src'"` cannot re-grant the permission on its own. If the widget sets `geolocation=()`, the widget also restricts the feature in its own document.

### 4.2. The `allow` Attribute Is Not a Permission Prompt

The `allow` attribute only configures the container policy. It does not turn on the camera automatically, does not fetch location automatically, and does not replace user consent. The browser still enforces permission state, secure-context requirements, device availability, and runtime conditions.

For example, `allow="camera 'src'"` only means the iframe is permitted by policy to request the camera. The user can still deny camera permission, the OS can block the application, or the device may lack a camera.

### 4.3. Nested iframes

If page A embeds B and B embeds C, a feature can only be used in C when the entire policy chain allows it. A delegating to B does not mean B is free to grant every feature to C. B must be allowed to receive the feature, then B must configure the container policy for iframe C; C's response policy can continue restricting the feature.

Test nested frames when an application has multiple widget layers. A correct allowlist on the immediate iframe can still fail because a higher ancestor restricted the feature.

### 4.4. Iframe `sandbox` Is an Independent Mechanism

The `sandbox` attribute can restrict scripts, forms, navigation, origin, and several other capabilities of an iframe. Permissions Policy and `sandbox` complement each other:

- `sandbox` controls the execution environment and certain document behaviors.
- `allow` together with Permissions Policy controls delegated browser features.
- CSP controls sources and types of resources loaded/executed.

Do not remove `sandbox` just to make Permissions Policy work. Identify each required capability and test the mechanisms in combination.

## 5. How Does Permissions Policy Differ from User Permissions?

A feature is usable when multiple conditions are satisfied together:

| Condition | Question |
| --- | --- |
| Secure context | Is the document loaded in a secure context required by the API? |
| Browser support | Does the browser implement the API and corresponding feature policy? |
| Permissions Policy | Do the document and all ancestors allow the feature? |
| User permission | Has the user granted permission or does the browser have a suitable permission state? |
| Runtime/device | Are the device, OS, and usage conditions ready? |

Permissions Policy is a document-side restriction. User permission is a user/browser decision. Server authorization is the application's decision on whether an account may perform a business operation. These three layers do not replace one another.

### 5.1. Example with Geolocation

If the header sets `geolocation=()`, the document cannot use geolocation even if the user previously granted location permission to the website. If the header allows `geolocation=(self)`, the browser may still prompt the user for permission, and the user can deny it.

### 5.2. Example with Camera and Microphone

A page can have camera blocked by policy even if the browser previously granted camera permission. Conversely, a policy allowing camera does not mean the user consented or a device is ready.

For sensitive operations like audio recording, video calling, or screen sharing, the UI should clearly explain the purpose, timing of use, and permission state. Do not treat policy allowance of an API as proof that the user consented.

### 5.3. The Permissions API Is Only a Supporting Signal

An application can query permission state when the browser supports the descriptor:

```javascript
async function readGeolocationPermission() {
  if (!navigator.permissions) {
    return "Permissions API is not supported";
  }

  try {
    const status = await navigator.permissions.query({
      name: "geolocation"
    });
    return status.state; // "granted", "prompt" or "denied"
  } catch {
    return "Browser does not support this descriptor";
  }
}
```

A result of `granted`, `prompt`, or `denied` describes the permission state reported by the browser. Do not use this query result as the sole check for Permissions Policy. Inspect response headers, iframe policies, and real API calls; how browsers represent policy errors can vary.

## 6. Commonly Managed Features

Feature names in the header must match the names defined in Permissions Policy. Some common features:

| Feature | Purpose | Restrictive Policy Example |
| --- | --- | --- |
| `camera` | Camera access | `camera=()` |
| `microphone` | Microphone access | `microphone=()` |
| `geolocation` | Retrieving location | `geolocation=(self)` |
| `display-capture` | Screen sharing | `display-capture=()` |
| `fullscreen` | Fullscreen mode | `fullscreen=(self)` |
| `payment` | Payment Request API | `payment=()` |
| `usb` | WebUSB | `usb=()` |
| `autoplay` | Automatic media playback | `autoplay=(self)` |

The table above shows configuration examples, not a recommendation to disable every feature for every application. Check the registry/specification and browser support for each feature; some features may not be implemented or may have different names/behaviors across versions.

### 6.1. Choosing Policies Based on Product Needs

A common baseline for applications not requiring device access:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(), display-capture=()
```

If a page needs geolocation but not camera/microphone:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(self), display-capture=()
```

If only a map widget needs geolocation, use an exact origin allowlist and the `allow` attribute on the iframe as shown in Section 4. Do not grant `*` if only one partner needs the feature.

### 6.2. Disabling Unused Features

Disabling unnecessary features has two benefits:

- Reduces the chance that a third-party script or iframe accidentally calls a sensitive API.
- Clarifies the technical contract: which widget needs which feature and which origin is allowed to use it.

However, an overly strict policy can break legitimate functionality. Inventory use cases before applying a global header, especially for applications with video calls, maps, payments, or screen sharing.

## 7. Configuring Permissions-Policy on the Server

### 7.1. Node.js / Express

The header can be set in shared middleware:

```javascript
app.use((req, res, next) => {
  res.setHeader(
    "Permissions-Policy",
    "camera=(), microphone=(), geolocation=(self), display-capture=()"
  );
  next();
});
```

If a specific widget origin needs to be allowed:

```javascript
app.use((req, res, next) => {
  res.setHeader(
    "Permissions-Policy",
    'geolocation=(self "https://maps.example.test"), camera=(), microphone=()'
  );
  next();
});
```

Place the middleware before routes and static middleware appropriately for the application architecture. Check HTML responses, error pages, redirects, and routes served by another router or service. Do not set the header only on the homepage and assume every document receives the policy.

### 7.2. Nginx

Example header configuration for responses:

```nginx
server {
    listen 443 ssl;
    server_name app.example.test;

    add_header Permissions-Policy "camera=(), microphone=(), geolocation=(self), display-capture=()" always;
}
```

The `always` keyword ensures the header appears on response statuses that `add_header` might otherwise skip by default. Check `add_header` inheritance rules between `server` and `location`; a nested configuration can alter inherited headers. After reloading, inspect actual responses with a browser or curl.

### 7.3. CDN and Reverse Proxy

If the application has multiple tiers, determine the primary owner of security headers. Check:

- Header at the origin server.
- Header after the reverse proxy or ingress.
- Header after the CDN/edge cache.
- Header on redirects and error responses.
- Header of documents inside iframes.
- Header after deployment when caches may still hold old responses.

Do not emit multiple `Permissions-Policy` headers with different values across layers without understanding how browsers process multiple emitted policies. Keep one clear, consistent, auditable policy.

### 7.4. Legacy Feature-Policy

`Feature-Policy` is the old header name, replaced by `Permissions-Policy`. For new deployments, use `Permissions-Policy` and modern syntax. Do not copy legacy `Feature-Policy` configurations without converting and re-verifying feature names, allowlist syntax, and browser support.

## 8. Distinguishing from Other Security Mechanisms

| Mechanism | Controls | Example |
| --- | --- | --- |
| Permissions Policy | Browser features a document/iframe may use | `camera=()`, `geolocation=(self)` |
| CSP | Sources and how resources are loaded/executed | `script-src 'self'` |
| SOP | DOM and data access between origins | Cross-origin script cannot arbitrarily read another page's DOM |
| CORS | JavaScript permission to read cross-origin responses | `Access-Control-Allow-Origin` |
| iframe `sandbox` | Permissions and behaviors of the document inside the frame | Restrict scripts, forms, navigation |
| Browser permission | User's consent/permission state | User allows location |
| Server authorization | Business permissions of the account | User is allowed to view or edit a record |

A page can have a very strict CSP and still allow geolocation; conversely, Permissions Policy can disable geolocation even if CSP does not block scripts. CORS does not delegate camera or microphone. Browser permission does not prove an account is authorized to perform a business operation on the server.

Use each mechanism for the right control layer and test them in combination.

## 9. Test Matrix for Permissions Policy Header

A thorough test must verify the response header, frame origin, `allow` attribute, child document policy, and browser permission state.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| PP-01 | HTML response has `Permissions-Policy` | Header appears with valid syntax |
| PP-02 | `camera=()` on main page | Document cannot use camera per policy |
| PP-03 | `geolocation=(self)` on main page | Only same-origin document is allowed by policy; user permission remains independent |
| PP-04 | Cross-origin iframe not in allowlist | Feature is blocked in the frame |
| PP-05 | Parent allowlist includes widget and iframe has `allow="geolocation 'src'"` | Widget is permitted by policy to request geolocation |
| PP-06 | Parent denies widget but iframe still has `allow` | Feature remains blocked; iframe cannot expand ancestor policy |
| PP-07 | Parent allows widget but child response sets `geolocation=()` | Feature is blocked in child |
| PP-08 | Nested iframe has an unpermitted ancestor | Feature is blocked in descendant |
| PP-09 | Allowlist has matching hostname but wrong scheme or port | Origin does not match and is blocked |
| PP-10 | Policy allows but user denies permission | API cannot be used |
| PP-11 | Policy allows but document is not in a secure context | APIs requiring secure context are unavailable |
| PP-12 | Browser does not support the feature or directive | Document support limitation; do not treat header as proof the feature is protected |
| PP-13 | Response after redirect or error page | Header is present per designed policy |
| PP-14 | Widget opened top-level and inside an iframe | Compare standalone document policy with policy inherited from ancestor |
| PP-15 | Wildcard `*` is configured | Confirm broad scope is intentional; review that permissions are not over-granted |
| PP-16 | Header added via CDN/proxy | Final response has correct policy, not unintentionally stripped or overwritten |
| PP-17 | Feature omitted from header | Browser uses feature's default allowlist; do not assume default value |
| PP-18 | Browser permission is granted but policy blocks | Feature remains restricted by policy |

### 9.1. Inspecting Response Headers

Use curl to inspect headers sent by the server:

```bash
curl -sS -D - -o /dev/null https://app.example.test/
curl -sS -D - -o /dev/null https://app.example.test/embed
curl -sS -D - -o /dev/null https://app.example.test/account/settings
```

Verify:

- The `Permissions-Policy` header is correct on each document response.
- Directives and origin allowlists match the use cases.
- Redirects, login pages, and error pages are not missed.
- Headers after the CDN/proxy match the approved policy.

Curl only verifies the response. It does not execute the policy or confirm that the browser blocks the API.

### 9.2. Inspecting in DevTools

Open DevTools → Network, select the HTML response, and view Response Headers. Then check the Console when the document or iframe calls the restricted feature. The browser may log a policy violation message; exact wording and detail depend on the version.

To draw accurate conclusions:

1. Confirm the top-level document's origin.
2. Confirm each iframe's origin.
3. Read policy headers of both parent and child.
4. Read the `allow` attribute on the iframe.
5. Check the browser permission state.
6. Call the real API in a test environment and record the result.

Do not rely solely on the absence of a permission prompt. A prompt may not appear because permission was previously granted/denied, the API is unsupported, or policy blocked the feature.

## 10. Lab: Delegating Geolocation to an iframe by Origin

The lab uses two local HTTPS origins:

- Parent page: `https://app.test:3443`.
- Widget: `https://widget.test:3444`.

The two origins differ because their hostnames and ports differ. The parent page has two routes: one route that denies the widget geolocation and one route that explicitly delegates to the widget. Both routes set the `allow` attribute on the iframe. The widget server has its own policy allowing geolocation only within its own origin.

The lab requires Node.js and `mkcert`. Do not use real accounts or real data.

### 10.1. Preparing Hostnames and Certificates

1. Install `mkcert` per your OS instructions.
2. Install the local CA and generate a certificate for both hostnames:

```powershell
mkcert -install
mkcert -key-file local-key.pem -cert-file local-cert.pem app.test widget.test
```

3. Open the hosts file as Administrator:

```powershell
notepad C:\Windows\System32\drivers\etc\hosts
```

Add the line:

```text
127.0.0.1 app.test widget.test
```

### 10.2. Creating the HTTPS Server

Create `permissions-policy-lab.mjs` in the same directory as the two certificate files:

```javascript
import { createServer as createHttpsServer } from "node:https";
import { readFileSync } from "node:fs";

const tlsOptions = {
  key: readFileSync("./local-key.pem"),
  cert: readFileSync("./local-cert.pem")
};

function send(res, status, contentType, body, headers = {}) {
  res.writeHead(status, {
    "Content-Type": contentType,
    "Cache-Control": "no-store",
    ...headers
  });
  res.end(body);
}

const parentPage = [
  "<!doctype html>",
  '<html lang="en">',
  "<meta charset=\"utf-8\">",
  "<title>Permissions Policy parent</title>",
  "<h1>Parent document</h1>",
  "<p>Select the deny or delegate route to compare policies.</p>",
  '<iframe title="Geolocation widget" ',
  'src="https://widget.test:3444/child" ',
  'allow="geolocation \'src\'" ',
  'width="620" height="240"></iframe>'
].join("\n");

const childPage = [
  "<!doctype html>",
  '<html lang="en">',
  "<meta charset=\"utf-8\">",
  "<title>Geolocation child</title>",
  "<h2>Widget origin: widget.test</h2>",
  '<button id="request">Request geolocation</button>',
  '<pre id="result">API not called yet</pre>',
  "<script>",
  'document.querySelector("#request").addEventListener("click", () => {',
  '  const output = document.querySelector("#result");',
  '  if (!navigator.geolocation) {',
  '    output.textContent = "Geolocation API unavailable";',
  '    return;',
  '  }',
  '  output.textContent = "Requesting location...";',
  '  navigator.geolocation.getCurrentPosition(',
  '    position => {',
  '      output.textContent = "Latitude: " + position.coords.latitude +',
  '        "\\nLongitude: " + position.coords.longitude;',
  '    },',
  '    error => {',
  '      output.textContent = "Geolocation error: " + error.code +',
  '        " - " + error.message;',
  '    }',
  '  );',
  '});',
  "</script>",
  "</html>"
].join("\n");

const appServer = createHttpsServer(tlsOptions, (req, res) => {
  if (req.method !== "GET" || !["/deny", "/delegate"].includes(req.url)) {
    return send(res, 404, "text/plain; charset=utf-8", "Not found");
  }

  const policy = req.url === "/delegate"
    ? 'geolocation=(self "https://widget.test:3444"), camera=(), microphone=()'
    : "geolocation=(self), camera=(), microphone=()";

  return send(res, 200, "text/html; charset=utf-8", parentPage, {
    "Permissions-Policy": policy
  });
});

const widgetServer = createHttpsServer(tlsOptions, (req, res) => {
  if (req.method === "GET" && req.url === "/child") {
    return send(res, 200, "text/html; charset=utf-8", childPage, {
      "Permissions-Policy": "geolocation=(self), camera=(), microphone=()"
    });
  }

  return send(res, 404, "text/plain; charset=utf-8", "Not found");
});

appServer.listen(3443, () => {
  console.log("Parent: https://app.test:3443/deny");
  console.log("Delegated: https://app.test:3443/delegate");
});

widgetServer.listen(3444, () => {
  console.log("Widget: https://widget.test:3444/child");
});
```

Run:

```bash
node permissions-policy-lab.mjs
```

### 10.3. Observing the Deny Policy

1. Open `https://app.test:3443/deny`.
2. The parent page sends `Permissions-Policy: geolocation=(self)` and therefore does not allow the cross-origin widget origin.
3. The iframe still has `allow="geolocation 'src'"`, but this attribute cannot widen the ancestor's policy.
4. Click **Request geolocation** inside the iframe.
5. The browser must restrict the feature per policy. The Console may log a violation; the API may return an error. Exact wording and error codes depend on the browser.

### 10.4. Observing the Delegate Policy

1. Open `https://app.test:3443/delegate`.
2. The parent page sends an allowlist containing the origin `https://widget.test:3444`.
3. The iframe has `allow="geolocation 'src'"` and the widget response allows geolocation for `self`.
4. Click **Request geolocation** inside the iframe.
5. If the browser asks for permission, select Allow to confirm the policy flow permits the feature. If the user denies it, the API still fails even though policy allows it.

If a permission state was previously saved, reset location permission for the widget origin in the browser's site settings and rerun. On the deny route, check Console and policy first; do not confuse a policy error with user permission denial.

### 10.5. Inspecting Responses and Cleaning Up the Lab

Using curl:

```bash
curl -sS -D - -o /dev/null https://app.test:3443/deny
curl -sS -D - -o /dev/null https://app.test:3443/delegate
curl -sS -D - -o /dev/null https://widget.test:3444/child
```

Verify:

- `/deny` only allows `self`.
- `/delegate` allows `self` and the specific widget origin.
- `/child` only allows `self`.
- Both parent and widget return HTML responses over HTTPS.

Stop the Node server with Ctrl+C. Remove the `127.0.0.1 app.test widget.test` line from the hosts file if no longer needed; delete `local-key.pem` and `local-cert.pem`. Only run the lab on a local machine; do not expose the server to a public network.

## 11. Common Misconceptions

**"Permissions Policy grants permission for the user."** False. The policy only allows the document to request the feature. The browser still checks user permission, secure context, device, and runtime conditions.

**"Having `allow` on an iframe guarantees the iframe can use the feature."** False. The parent policy may already forbid that origin; the child document's own policy can also restrict the feature.

**"An iframe can re-enable a feature that the parent disabled."** False. A descendant's policy cannot widen permissions restricted by an ancestor.

**"Omitting a feature from the header means the feature is disabled."** False. The browser uses each feature's default allowlist. Default values are not the same for every feature.

**"`self` only compares the hostname."** False. An origin consists of scheme, host, and port.

**"Permissions API returning `granted` means Permissions Policy allows it."** You cannot conclude this solely from that state. Inspect headers, ancestor policies, iframe `allow`, and real API calls.

**"Permissions Policy replaces CSP."** False. CSP controls resource sources; Permissions Policy controls which browser features a document may use.

**"CORS allows an iframe to use the camera or geolocation."** False. CORS controls JavaScript reading cross-origin responses; delegating features uses Permissions Policy.

**"The header on the parent page is enough for all flows."** False. You must check child document responses, nested iframes, redirects, and other HTML routes.

**"Every browser supports every feature."** False. Features and APIs have different support levels. Test browsers/versions in your support matrix and do not rely on unimplemented directives.

**"If policy allows a feature, the server must accept the business request."** False. The server must still validate sessions, authorization, CSRF, and specific business rules.

## 12. Policy Header Deployment Checklist

Before release, confirm:

1. **Feature inventory:** list the browser APIs that the main page and each widget genuinely need.
2. **Default allowlist:** check each feature's default allowlist; do not assume the default is `self`.
3. **Explicit policy:** explicitly declare sensitive features using `()`, `self`, or specific origins as needed.
4. **Origin precision:** check scheme, hostname, and port; avoid wildcards unless needed.
5. **Iframe delegation:** for each iframe, check both the parent header and the `allow` attribute.
6. **Child response:** verify the child document's own policy does not expand or conflict with the design.
7. **Nested frames:** check the entire ancestor chain when widgets contain nested iframes.
8. **User permission:** test granted, prompt, and denied user states separately from policy.
9. **Secure context:** confirm APIs requiring a secure context run over HTTPS or an appropriate trusted local environment.
10. **Browser support:** check feature names and browsers/versions in the support matrix.
11. **Response coverage:** apply the header to HTML routes, redirects, login pages, error pages, and documents inside iframes.
12. **Deployment layers:** verify headers after application middleware, reverse proxies, ingress, and CDNs.
13. **No legacy confusion:** use `Permissions-Policy`; migrate legacy `Feature-Policy` configurations.
14. **Regression tests:** check response headers and call real APIs in browser automation.
15. **Server authorization:** maintain authentication, authorization, and CSRF defenses for business operations.
16. **Documentation:** record the owner, justification, and scope of every delegated origin.

## 13. Self-Check Questions

**Question 1.** Which header controls browser features by origin?  
**Answer:** `Permissions-Policy`.

**Question 2.** What does `camera=()` mean?  
**Answer:** Allows no origin to use the camera within the scope where the policy applies.

**Question 3.** Does `geolocation=(self)` allow a cross-origin iframe to use geolocation?  
**Answer:** No. That origin must be allowlisted at the ancestor and delegated via the iframe's `allow` attribute.

**Question 4.** Can `allow="geolocation 'src'"` override a parent's denying policy?  
**Answer:** No. A container policy cannot widen permissions that an ancestor restricted.

**Question 5.** Why might a policy allow `camera` yet the API still fail?  
**Answer:** The user may deny permission, the browser/OS may block it, the API may not be supported, or the device may not be ready.

**Question 6.** If a feature does not appear in the header, how does the browser handle it?  
**Answer:** It uses the default allowlist defined for that feature.

**Question 7.** Does `self` include the same hostname on a different port?  
**Answer:** No. Scheme, host, and port together define an origin.

**Question 8.** Does `Permissions-Policy` replace CSP or CORS?  
**Answer:** No. Each mechanism controls a different layer.

**Question 9.** Why must the child iframe's response be inspected?  
**Answer:** The child document can set its own policy to restrict features within itself and its descendants; this policy is combined with restrictions from ancestors.

**Question 10.** Does the presence of the header in curl prove the browser allows the feature?  
**Answer:** No. Browser testing, iframe delegation, user permissions, and actual API calls must be verified.

## 14. Key Takeaways

`Permissions-Policy` is a response header used to restrict browser features by origin. Allowlists can use `*`, `self`, `()`, or specific origins. Each feature has its own default allowlist; for camera, microphone, geolocation, display capture, and sensitive features, declare them explicitly based on need.

When embedding iframes, permission to use a feature depends on the ancestor's policy, the iframe's `allow` attribute, and the child document's response policy. An iframe cannot re-enable a feature forbidden by a parent. Even when policy allows it, the browser still checks user permissions, secure context, and runtime conditions.

Deploy the header on all appropriate document responses, check behind CDNs/proxies, test nested frames, and automate tests on target browsers. **Permissions Policy reduces the attack surface at the browser feature level; it does not replace user consent, CSP, CORS, or server-side authorization.**

### References

- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy).
- [MDN — Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy).
- [MDN — iframe allow attribute](https://developer.mozilla.org/en-US/docs/Web/HTML/Element/iframe#allow).
- [W3C — Permissions Policy](https://www.w3.org/TR/permissions-policy/).
- [W3C — Secure Contexts](https://www.w3.org/TR/secure-contexts/).
- [MDN — Permissions API](https://developer.mozilla.org/en-US/docs/Web/API/Permissions_API).
