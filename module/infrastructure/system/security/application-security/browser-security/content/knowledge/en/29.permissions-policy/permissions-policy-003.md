# Origin Allowlists

> **Chapter:** Permissions Policy  
> **Lesson:** Origin allowlists — restricting origins permitted to use sensitive browser features  
> **Module Scope:** **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy (SOP), CORS, and isolation mechanisms; practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and real-world verification.

## Learning Objectives

After this lesson, you will be able to:

1. Explain origin allowlists in Permissions Policy and the goal of restricting document permissions.
2. Read `Permissions-Policy` header syntax with `self`, specific origins, `*`, and empty allowlists.
3. Determine an exact origin from scheme, host, and port.
4. Distinguish a response header's allowlist from the `allow` attribute on an iframe.
5. Explain how the parent page's policy, iframe container, and child document combine.
6. Design minimal allowlists for camera, microphone, geolocation, fullscreen, and other features.
7. Distinguish permissions allowed at the policy layer from permission prompts and user decisions.
8. Verify effective permissions in nested iframes, DevTools, and real browsers.
9. Identify overly broad wildcards, misconfigured origins, and common integration errors.
10. Combine Permissions Policy with CSP, `sandbox`, CORS, HTTPS, and server-side authorization.

## 1. What Is an Origin Allowlist in Permissions Policy?

**Permissions Policy** is a mechanism for websites to restrict which browser features a document is allowed to use, as well as define which features can be shared with embedded content. Those features may involve devices, sensors, media, fullscreen, or other sensitive capabilities.

For example, an online meeting application might need the camera and microphone on the main page, but not want every embedded iframe to automatically have permission to request those features. The application can declare a policy allowing only approved origins.

An **origin allowlist** is the list of origins that a policy permits to use a feature. A standard origin is defined by three components:

- Scheme, such as `https`.
- Host, such as `meet.example`.
- Port, such as `443` or `8443`.

Therefore, `https://meet.example`, `http://meet.example`, and `https://meet.example:8443` are different origins.

Permissions Policy does not verify the vendor or code quality at that origin. It only determines whether the browser lets a document at that origin use a feature, according to the effective policy.

### 1.1. Example: Allowing Only One Origin to Use the Camera

The parent page's server can return the response header:

```http
Permissions-Policy: camera=(self "https://meet.example")
```

Meaning:

- `self` allows documents sharing the same origin as the parent page to use the camera.
- `https://meet.example` is a specific origin added to the allowlist.
- Other origins not in the allowlist are not granted camera access by this policy.

Multiple features can be restricted in the same header:

```http
Permissions-Policy: camera=(self "https://meet.example"), microphone=(self "https://meet.example"), geolocation=()
```

In this example:

- The parent page and `https://meet.example` are permitted by policy to use camera/microphone.
- No document is granted geolocation through this policy because the feature's allowlist is empty.

Final usability still depends on the browser, secure context, user permission, and feature-specific conditions.

### 1.2. Permission Decision Diagram

```mermaid
flowchart TD
    A["Document requests a browser feature"] --> B["Browser reads Permissions Policy"]
    B --> C["Determine origin and frame relationship"]
    C --> D{"Origin in effective policy?"}
    D -->|No| E["Feature blocked by policy"]
    D -->|Yes| F{"Other browser conditions met?"}
    F -->|No| G["Feature remains unavailable"]
    F -->|Yes| H{"Feature requires user permission?"}
    H -->|Yes| I["Browser checks / prompts user"]
    H -->|No| J["Allowed per policy"]
    I --> K["Decision still depends on permission"]
```

An allowlist is only one condition in the decision process. It does not turn on the camera automatically, does not bypass permission prompts, and does not grant server-side API access.

### 1.3. Commonly Managed Features

Some common features:

| Feature | Controlled Capability | Usage Example |
|---|---|---|
| `camera` | Camera access | Video meetings, code scanning |
| `microphone` | Microphone access | Voice calls, audio recording |
| `geolocation` | Location access | Maps, location-based services |
| `fullscreen` | Requesting fullscreen mode | Video players, presentations |
| `autoplay` | Automatic media playback | Embedded video/audio |
| `display-capture` | Screen sharing | Online meetings |
| `clipboard-read` | Reading clipboard | Editing applications |
| `clipboard-write` | Writing clipboard | Copying content |
| `payment` | Payment Request API | Checkout |
| `usb` | WebUSB | Hardware device applications |
| `accelerometer` | Accelerometer sensor | Motion experiences |

Feature names and support levels may vary by browser/version. Check compatibility documentation for the specific feature before using it in production.

## 2. Origin Allowlist Syntax in the Response Header

Permissions Policy is primarily configured via an HTTP response header:

```http
Permissions-Policy: camera=(self "https://meet.example"), microphone=()
```

The header contains a list of directives. Each directive consists of a feature name, an `=` sign, and an allowlist inside parentheses.

### 2.1. Common Allowlist Values

| Value | Meaning |
|---|---|
| `self` | Origin of the document that sent the policy |
| `"https://host.example"` | A specific origin |
| `*` | All origins within the directive's scope |
| `()` | No origin is allowed |
| List of multiple origins | Only the listed origins are allowed |

In the HTTP Structured Fields syntax of the modern header, the `self` token and `*` wildcard are not quoted; serialized origins are enclosed in double quotes.

Example:

```http
Permissions-Policy: geolocation=(self "https://maps.example" "https://dispatch.example"), camera=(), microphone=(self)
```

### 2.2. What Does `self` Mean?

`self` refers to the origin of the document emitting the policy header. It does not mean every subdomain under the same registrable domain or every website owned by the same company.

For example, a page with origin:

```text
https://app.example:443
```

means `self` does not automatically include:

- `http://app.example`
- `https://api.example`
- `https://app.example:8443`
- `https://partner.example`

Those origins differ in scheme, host, or port.

### 2.3. Origins Must Match Exactly

Suppose the allowlist has:

```http
Permissions-Policy: camera=("https://meet.example")
```

This policy does not automatically allow:

- `http://meet.example` because the scheme differs.
- `https://meet.example:8443` because the port differs.
- `https://meet.example.attacker.invalid` because the hostname differs.
- `https://other.example` because the host differs.

Write origins in the form scheme + host + port, without adding paths, queries, or fragments. For example, `https://meet.example/room/1` is a URL, not an origin value to put in an allowlist.

Do not rely on substring matching such as `host.includes("meet.example")` in application security logic.

### 2.4. Wildcards Have a Very Broad Scope

Example:

```http
Permissions-Policy: camera=*
```

`*` allows all origins within the directive's scope, subject to browser rules and conditions. This can open the feature to embedded content the application did not intend to trust.

Only use a wildcard when you truly intend to allow all relevant origins. For camera, microphone, geolocation, or display capture, specific allowlists are usually easier to control.

### 2.5. Empty Allowlists

Example:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

This is how to disable those features for the document and child contexts within policy scope. It is useful for marketing pages, static content pages, or areas with no reason to use devices.

Do not confuse `()` with omitting a directive. When a directive is omitted, the browser applies the feature's default allowlist; this default varies by feature.

## 3. Default Allowlists and When to Declare Explicitly

Each feature has a **default allowlist** defined by the feature's specification. When an application does not declare the corresponding directive, the browser applies that default allowlist.

Default values typically fall into one of three categories:

- `self`: only same-origin documents are allowed by default.
- `*`: usable on all origins within the default scope.
- `none`: no origin is allowed by default.

There is no single default across all features. For example, device-related features generally have more restrictive defaults than less sensitive capabilities. Look up each feature's default allowlist in standard documentation and test target browsers.

### 3.1. Why Declare Policies Explicitly?

When a response has no `Permissions-Policy` header, browsers still have default allowlists. However, to make reviews and operations easier, an application can explicitly declare unneeded features:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(), usb=()
```

If a page only needs the camera for meetings, that exact feature can be opened while keeping others disabled:

```http
Permissions-Policy: camera=(self "https://meet.example"), microphone=(self "https://meet.example"), geolocation=(), usb=()
```

This configuration lets reviewers see the application's intent and avoids accidentally relying on defaults that can vary by feature or browser.

### 3.2. Do Not Confuse Default Allowlists with User Permissions

There are three different questions:

1. **Policy:** is a document at this origin permitted to request the feature?
2. **Permission:** do the browser/user grant permission to use the feature?
3. **Availability:** do the device, browser, secure context, and environment satisfy the conditions?

An iframe can be in the allowlist yet the camera still fails because the user denied permission, the device has no camera, the page is not in a secure context, or the browser does not support the feature.

## 4. Delegating to iframes via the `allow` Attribute

The response header sets the document's maximum policy boundary. When a parent page embeds an iframe, the `allow` attribute on the iframe can **delegate** certain features to the child document within the bounds allowed by the policy.

For example, an application page at `https://app.example` embeds a meeting app at `https://meet.example`.

### 4.1. Step 1: Parent Response Header Allows the Target Origin

The parent page returns:

```http
Permissions-Policy: camera=(self "https://meet.example"), microphone=(self "https://meet.example")
```

This header allows the parent's origin and the meeting origin to appear in the allowlist for camera/microphone.

### 4.2. Step 2: Parent Delegates Features on the iframe

Parent HTML:

```html
<iframe
  src="https://meet.example/room/42"
  title="Meeting room"
  allow="camera https://meet.example; microphone https://meet.example"
  referrerpolicy="strict-origin"
></iframe>
```

The `allow` attribute specifies which features are delegated to the iframe's browsing context. Use an origin matching the actual origin of the frame URL.

If the parent header does not allow the target origin, merely adding `allow` to the iframe cannot override the parent's maximum policy.

### 4.3. Step 3: Child Document Remains Subject to Its Own Conditions

Even when the parent delegates camera and microphone:

- The browser can still request user permission.
- The child document must run in a secure context as required by the feature.
- Policies set by the child document's response can further restrict the feature.
- The browser, OS, and device may be unsupported or unavailable.
- The user may have blocked permissions at the site or browser level.

Delegation does not automatically grant device usage. It only allows the child document to participate in requesting the feature.

### 4.4. Header Allowlists and iframe `allow` Differ

| Mechanism | Where Declared | Role |
|---|---|---|
| `Permissions-Policy` | Document HTTP response header | Sets document policy and limits delegation scope |
| `iframe allow` | Attribute on parent's iframe element | Delegates or restricts features for child browsing context |
| User permission | Browser/OS permission UI and user state | Allows or denies actual feature usage |

For same-origin documents, a feature may be allowed by the parent's policy without cross-origin delegation. For cross-origin iframes, declare both the allowlist on the parent and delegation on the iframe explicitly.

### 4.5. Disabling Features for a Specific iframe

If an iframe does not need camera/microphone, the parent can restrict it specifically:

```html
<iframe
  src="https://video.example/embed"
  title="Embedded video"
  allow="camera 'none'; microphone 'none'; geolocation 'none'"
></iframe>
```

This is an additional restriction layer for that iframe. Use a minimal allowlist based on functionality, and verify syntax/support on target browsers.

## 5. Policy Inheritance in Nested iframes

Permissions Policy propagates down the browsing context tree. When one document embeds another, the child frame's effective policy is computed from the inherited policy and the container policy placed on the iframe by the parent. The child's response policy can further narrow permissions.

This can be understood by the rule: **a child frame can only use a feature if all relevant policy layers allow it**.

### 5.1. Frame Tree Example

Suppose:

- Page A: `https://app.example`.
- Page B: `https://meet.example`, embedded by A.
- Page C: `https://recorder.example`, embedded by B.

A delegates `camera` to B. B wants to delegate `microphone` to C, but A did not grant B `microphone`.

In that case, B cannot grant C a permission that B did not receive from its ancestor. B adding tokens to its child iframe cannot expand a policy already restricted by its parent.

### 5.2. Inheritance Diagram

```mermaid
flowchart TD
    A["A: app.example<br/>Response Permissions-Policy"] --> B["Iframe container<br/>allow attribute"]
    B --> C["B: meet.example<br/>Child response policy"]
    C --> D["Iframe container in B"]
    D --> E["C: recorder.example"]
    F["Ancestor policy"] --> G["Frame's effective policy"]
    B --> G
    C --> G
    D --> G
    G --> H{"All layers allow?"}
    H -->|Yes| I["Feature can be requested"]
    H -->|No| J["Feature blocked by policy"]
```

### 5.3. Each Level Must Delegate to the Right Origin

If an application has multiple levels of iframes, check each parent-child relationship:

- Does A's header allow origin B?
- Does the iframe element created by A delegate the feature to B?
- Does B's response keep the feature within its own policy?
- Does the iframe element created by B delegate the feature to C?
- Does origin C match the allowlist at the proper level?

Do not check only the final iframe. If an ancestor level blocked the feature, lower levels cannot re-enable it on their own.

### 5.4. Child Response Policies Can Narrow Permissions

For example, B receives `camera` from A, but B's response returns:

```http
Permissions-Policy: camera=()
```

B restricts `camera` for its own document and child contexts per that policy. A child cannot ask B to re-open `camera` via its own iframe attribute.

Good design means each document declares a policy matching its responsibilities, and parents delegate only the appropriate features to the right children.

## 6. Allowlists and User Permissions

Permissions Policy decides whether a document is permitted to use a feature per the page's policy. Browser permission is a separate decision layer, typically involving the user.

### 6.1. Allowing Policy Does Not Mean the Browser Granted Permission

For example, the parent page delegates `camera` to an iframe:

```http
Permissions-Policy: camera=(self "https://meet.example")
```

and:

```html
<iframe
  src="https://meet.example/room"
  allow="camera https://meet.example"
></iframe>
```

If the user has not granted camera access, the browser may still display a permission prompt. If the user denies it, the iframe cannot use the camera solely because of the allowlist.

Similarly, a permission previously granted by the user cannot override a `Permissions-Policy` blocking the feature. Both policy and user permission must allow it per browser rules.

### 6.2. Not Every Feature Has the Same Prompt

- Camera and microphone typically require user permission.
- Geolocation typically requires user permission and a secure context.
- Fullscreen typically depends on user activation and browser conditions.
- Autoplay is subject to the browser's own autoplay policy.
- Some features may not prompt yet still be blocked by policy.

Do not write application logic assuming every feature invokes an identical permission prompt.

### 6.3. Permissions Can Be Saved at the Site Level

Users can grant or deny permissions in browser settings. Editing response headers does not automatically clear saved user permission choices.

When testing:

1. Confirm the policy allows the feature.
2. Confirm the browser is in a secure context if the feature requires it.
3. Check site permissions in the browser.
4. Check that the device is available and not occupied by another application.
5. Retry in a clean profile if needed to distinguish policy from stale permission state.

Do not ask users to unblock permissions to mask an allowlist bug. Check policy and delegation first.

## 7. Combining Permissions Policy with Other Browser Mechanisms

Permissions Policy has its own boundaries. Other mechanisms solve different questions and must be configured concurrently when the architecture requires them.

| Mechanism | Question It Answers | Example |
|---|---|---|
| Permissions Policy | Which document/origin may use a browser feature? | Allow `camera` on `https://meet.example` |
| CSP `frame-src` | Where may this page load iframes from? | Load frames only from approved meeting host |
| CSP `frame-ancestors` | Which websites may embed the current page? | Block unknown websites from embedding admin pages |
| iframe `sandbox` | Which behaviors is the child browsing context restricted from? | Block scripts, forms, or top navigation |
| CORS | Which cross-origin responses may JavaScript read? | API allows specific origin to read JSON |
| SOP | Which DOM/storage may a cross-origin document access? | Cross-origin widget cannot read parent DOM |
| HTTPS / secure context | Are the connection and environment secure enough for the feature? | Camera/geolocation require a secure context |
| Server authorization | Which business actions may the user perform? | API verifies account permissions |

### 7.1. CSP `frame-src` Is Not a Feature Origin Allowlist

Example:

```http
Content-Security-Policy: frame-src https://meet.example
Permissions-Policy: camera=(self "https://meet.example"), microphone=(self "https://meet.example")
```

`frame-src` allows the parent to load an iframe from `https://meet.example`. `Permissions-Policy` decides which features a document at that origin can use.

Having `frame-src` alone does not grant camera. Having `Permissions-Policy` alone also does not mean CSP allows loading an iframe from that host.

### 7.2. iframe `sandbox` Can Still Restrict a Delegated Frame

Example:

```html
<iframe
  src="https://meet.example/room"
  sandbox="allow-scripts allow-same-origin"
  allow="camera https://meet.example; microphone https://meet.example"
  title="Meeting room"
></iframe>
```

`allow` delegates camera/microphone under Permissions Policy. `sandbox` applies its own browsing context restrictions. Both layers must be compatible with the required functionality.

For untrusted content, do not carelessly grant `allow-same-origin` and other sandbox tokens just to fix a feature error. Evaluate origins and trust boundaries before loosening `sandbox`.

### 7.3. CORS Does Not Grant Camera or Microphone

CORS only controls JavaScript's permission to read cross-origin responses. Adding `Access-Control-Allow-Origin` for `https://meet.example` does not automatically allow an iframe to use the camera.

Conversely, allowing camera in Permissions Policy does not grant permission to read cross-origin API responses. If the widget needs to call APIs, CORS and server authorization must still be configured separately.

### 7.4. Permissions Policy Does Not Replace Server-Side Authorization

An iframe allowed to use geolocation can still send coordinates to the server. The server must authenticate the user, check access rights, and process data according to business requirements.

Do not use an origin allowlist as proof that a user is authorized to view accounts, read profiles, or execute transactions.

## 8. Designing Allowlists with Least Privilege

Start from actual functionality instead of enabling every feature for every origin.

### 8.1. Inventory Needed Features and Origins

Suppose a meeting application has:

- Main page `https://app.example` needing camera/microphone.
- Meeting widget `https://meet.example` needing camera/microphone.
- Map `https://maps.example` needing geolocation.
- Embedded video `https://video.example` needing only fullscreen.
- Remaining pages needing no camera, microphone, or geolocation.

The policy can be:

```http
Permissions-Policy: camera=(self "https://meet.example"), microphone=(self "https://meet.example"), geolocation=(self "https://maps.example"), fullscreen=(self "https://video.example"), usb=(), display-capture=()
```

Then the parent delegates only the corresponding features to each specific iframe:

```html
<iframe
  src="https://meet.example/room"
  allow="camera https://meet.example; microphone https://meet.example"
  title="Meeting"
></iframe>

<iframe
  src="https://maps.example/embed"
  allow="geolocation https://maps.example"
  title="Map"
></iframe>

<iframe
  src="https://video.example/player"
  allow="fullscreen https://video.example"
  title="Video"
></iframe>
```

Illustrative examples must be adapted to actual features, default allowlists, and target browser capabilities.

### 8.2. Split Policies by Route When Needs Differ

Not every page in an application needs the same features. Response headers can be configured per route:

- Meeting routes: camera and microphone.
- Map routes: geolocation.
- Static content routes: disable camera, microphone, geolocation.
- Admin routes: enable only features genuinely needed for administration.

This reduces the impact radius if a route is compromised or an unexpected third-party widget is added.

### 8.3. Do Not Trust an Origin Just Because Its Domain Looks Familiar

Before adding an origin:

- Verify the organization controlling the host.
- Verify HTTPS and certificates.
- Verify the host is not a shared domain hosting user-controlled content.
- Check redirects and the final origin of the iframe.
- Verify the host actually needs the feature.
- Record the owner, justification, and review date for the allowlist.

A shared CDN host or a subdomain permitting content uploads may not be suitable to receive camera/microphone permissions just because it belongs to the same provider.

### 8.4. Use Exact Origins, Avoid Substring Checks

If the application needs to check origins in JavaScript itself, use the URL parser and compare normalized origins:

```js
const trustedOrigins = new Set([
  'https://meet.example',
  'https://maps.example',
]);

function isTrustedOrigin(value) {
  try {
    const url = new URL(value);
    return trustedOrigins.has(url.origin);
  } catch {
    return false;
  }
}
```

Do not use:

```js
value.includes('example')
```

Substring matching can accept spoofed hostnames such as `https://example.attacker.invalid`. However, checking origins in JavaScript does not replace the `Permissions-Policy` response header; it is only an additional check for application logic.

## 9. Server Configuration and Environment Management

Permissions Policy is a response header. Set the header at the server, reverse proxy, ingress, or CDN that produces the final response.

### 9.1. Node.js / Express

Middleware example:

```js
app.use((req, res, next) => {
  res.setHeader(
    'Permissions-Policy',
    'camera=(self "https://meet.example"), microphone=(self "https://meet.example"), geolocation=()'
  );

  next();
});
```

If routes have different requirements, attach policies per route or route group. Do not copy the same broad header to every response without reviewing each page's functionality.

### 9.2. Nginx

Example:

```nginx
add_header Permissions-Policy "camera=(self \"https://meet.example\"), microphone=(self \"https://meet.example\"), geolocation=()" always;
```

Quoting syntax in configuration files depends on how the server parses strings. After deployment, verify the actual response header in Network; do not trust configuration file contents alone.

### 9.3. Checking Headers Behind Reverse Proxies/CDNs

A response may pass through multiple layers:

```text
Browser
  -> CDN
  -> Load balancer / ingress
  -> Application server
```

Headers at the application server can be overwritten, stripped, or added again by proxies. Inspect the final response received by the browser and resolve duplicate/conflicting header configurations.

### 9.4. Avoid Legacy Feature-Policy

The legacy `Feature-Policy` header has been replaced by `Permissions-Policy`. For new deployments, use the modern header and test target browsers. Only retain legacy configurations when a specific compatibility requirement is identified; do not blindly send both.

## 10. Verifying Effective Policy in the Browser

When a feature does not work, determine whether the failure comes from policy, permissions, secure context, hardware, or browser support. Do not start by widening the allowlist.

### 10.1. Checking Response Headers

In DevTools:

1. Open the Network tab.
2. Reload the top-level document.
3. Select the Document-type request.
4. View Response Headers and locate `Permissions-Policy`.
5. Verify the header is accurate on the final response after redirects.
6. Check for duplicate headers or different policies added by CDN/proxy.

For an iframe, select the frame's document request and inspect the child's own response headers. Also check the parent HTML to confirm the `allow` attribute is on the right iframe.

### 10.2. Checking Actual Origins

Use Console in both parent and child to inspect origins:

```js
console.log({
  href: location.href,
  origin: location.origin,
  secureContext: window.isSecureContext,
});
```

Compare scheme, host, and port against the allowlist. If an iframe redirects to another origin, the final origin may no longer match the configured value.

### 10.3. Checking Feature Policy via Diagnostic APIs

Some browsers provide an API to query the current policy:

```js
const policy = document.permissionsPolicy ?? document.featurePolicy;

if (policy?.allowsFeature) {
  console.log('camera allowed:', policy.allowsFeature('camera'));
  console.log('geolocation allowed:', policy.allowsFeature('geolocation'));
} else {
  console.log('Permissions Policy inspection API is unavailable');
}
```

This diagnostic API is not yet uniformly supported across all browsers. Use it as a supplementary signal; response headers, iframe attributes, Console, and real feature tests remain the primary verification sources.

### 10.4. Reading Console and API Errors

Messages may indicate a feature was blocked by Permissions Policy. For example, a browser may log a policy violation when a document calls camera or geolocation disallowed by policy.

Distinguish errors:

- Policy violation: origin or frame is not permitted by policy.
- Permission denied: user/browser denied permission.
- `NotAllowedError`: may relate to policy, permission, or usage conditions.
- `NotFoundError`: device has no matching source.
- `SecurityError`: environment or security policy does not meet conditions.
- `NotSupportedError`: browser does not support that API/feature.

Error names and messages may differ by API/browser. Read Console alongside exceptions and site permission state.

## 11. Troubleshooting Common Allowlist Errors

### 11.1. Origin Added, Yet iframe Still Cannot Use the Feature

Check:

1. Does the parent response have a directive for the feature?
2. Does the origin in the allowlist match scheme, host, and port?
3. Does the iframe have an `allow` attribute delegating the feature?
4. Did the iframe redirect to a different origin?
5. Did any ancestor frame block the feature?
6. Did the child's response policy set an empty allowlist itself?
7. Does the browser require a secure context or user permission?

Do not add a wildcard before identifying which policy layer is blocking.

### 11.2. Using `self`, Yet Subdomain Is Not Permitted

`self` is only the origin of the current document. If the page is at `https://app.example` and the iframe is at `https://meet.example`, those are two different origins.

Add the specific origin if that host has been verified as trusted and truly needs the feature.

### 11.3. Different Port or Scheme

An allowlist containing `https://meet.example` does not automatically include `https://meet.example:8443` or `http://meet.example`.

Check `location.origin` of the final frame and declare the exact origin. Do not use HTTP in production as a workaround to bypass certificate or secure-context errors.

### 11.4. CDN Header Overwrites Application Configuration

If the application server sends the correct policy but the browser receives a different policy, check reverse proxies, ingress, and CDNs. Multiple layers may be adding or overwriting response headers.

Fix it at the layer responsible for emitting headers and re-verify the actual response in Network.

### 11.5. Parent Allows, Yet Child Remains Blocked

The child may be restricted by:

- The `allow` attribute on the iframe.
- Policy inherited from an ancestor.
- The child's `Permissions-Policy` response header.
- Policy of an outer nested iframe at a preceding level.

Check from top-level down through each frame, not just the final document.

### 11.6. Policy Allows, Yet Permission Is Denied

If both policy and delegation are correct, check site permissions in the browser, OS permissions, devices, and secure context. Reset permissions only in a test profile when needed to reproduce a first-run state.

Do not ask users to unblock browser permissions if the functionality is unnecessary or they do not wish to grant permission.

## 12. Practice A — Blocking Unnecessary Features with an Empty Allowlist

Perform this on a local/staging page you control.

### Step 1: Configure the Response Header

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

### Step 2: Test Calling the Feature

Open Console and try:

```js
console.log('secure context:', window.isSecureContext);

navigator.geolocation?.getCurrentPosition(
  (position) => console.log('position available'),
  (error) => console.log('geolocation error:', error.name, error.message)
);
```

Expected result: the browser blocks the feature per policy and may log a policy violation in Console. There is no need to request real location data to verify the header; use a test environment and do not store coordinates.

## 13. Practice B — Delegating Camera to a Cross-Origin iframe

Use two local/staging HTTPS origins you control, such as two distinct dev hostnames. Camera requires a secure context and user permission.

### Step 1: Parent Response

```http
Permissions-Policy: camera=(self "https://meet.dev.example")
```

### Step 2: Parent HTML

```html
<iframe
  src="https://meet.dev.example/camera-test"
  title="Camera test"
  allow="camera https://meet.dev.example"
></iframe>
```

### Step 3: Child Document

In the child, create a button so the user explicitly tests the camera:

```html
<button id="start-camera">Test camera</button>
<pre id="result"></pre>

<script>
  document.querySelector('#start-camera').addEventListener('click', async () => {
    const output = document.querySelector('#result');

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ video: true });
      output.textContent = 'Camera granted to test page';
      stream.getTracks().forEach((track) => track.stop());
    } catch (error) {
      output.textContent = error.name + ': ' + error.message;
    }
  });
</script>
```

Verify:

1. The browser receives the proper header on the parent response.
2. The iframe has the correct `src` and `allow`.
3. The child runs in a secure context.
4. The browser shows a permission prompt if no prior decision exists.
5. After the user allows it, the camera works; denying permission causes the feature not to work.
6. Try removing the origin from the parent allowlist or removing `allow` on the iframe and observe policy errors.

Do not record images/video or keep streams active after the lab ends.

## 14. Practice C — Distinguishing Exact Origins

Create two local hosts/ports to simulate distinct origins:

- Parent: `https://app.dev.example`
- Child: `https://meet.dev.example`
- Test variant: `https://meet.dev.example:8443`

Set the allowlist to only the first child origin:

```http
Permissions-Policy: camera=("https://meet.dev.example")
```

Then:

1. Embed the child at the allowed host/port.
2. Embed the child at port `8443`.
3. Observe the policy violation on the different-port variant.
4. Switch the scheme to HTTP in a test environment if possible and note that it is a different origin; note that camera also requires a secure context.
5. Verify substring matching is not used to classify origins.

## 15. Practice D — Observing Policy Inheritance

Create three test pages A, B, and C:

1. A embeds B and delegates camera to B.
2. B embeds C without delegating camera.
3. Try using the camera in C.
4. Add delegation in B and try again.
5. Set `Permissions-Policy: camera=()` on B's response and try again.
6. Observe policies at each level and record where permission is restricted.

Expected result: C is only permitted to request the camera when inherited policy and delegation at all levels allow it. A child cannot re-enable a feature blocked by an ancestor or its own response policy.

## 16. Origin Allowlist Review Checklist

| Item | Question to Answer |
|---|---|
| Feature | Which features does the page genuinely need? |
| Default | What is the feature's default allowlist on target browsers? |
| Header | Is `Permissions-Policy` sent on the right responses? |
| Origin | Do scheme, host, and port match exactly? |
| Wildcard | Is `*` used? Have the justification and scope been reviewed? |
| Empty list | Are unneeded features set to `()`? |
| iframe | Is delegation configured via `allow` on the right iframe? |
| Inheritance | Do ancestors and nested frames have compatible policies? |
| Child response | Does the child's response policy narrow the feature itself? |
| Redirect | Does the iframe's final origin match the allowlist? |
| Permission | Do user permissions and site settings allow it? |
| Secure context | Does the feature require HTTPS/secure context? |
| CSP | Does `frame-src` appropriately restrict iframe sources? |
| Sandbox | Are sandbox flags compatible while preserving least privilege? |
| CORS | Do cross-origin APIs have separate CORS when needed? |
| Server | Does the backend enforce independent authentication and authorization? |
| Testing | Have allow, deny, wrong origin, wrong port, and nested frame cases been tested? |
| Operations | Are there owners, justifications, and review schedules for each allowed origin? |

## 17. Self-Check Questions

**1.** What is Permissions Policy used for?  
**Answer:** Restricting which browser features a document is allowed to use and controlling feature delegation to embedded content.

**2.** What components typically make up an origin?  
**Answer:** Scheme, host, and port.

**3.** Does `self` automatically include all subdomains?  
**Answer:** No. `self` is the origin of the current document; another subdomain is a different origin.

**4.** What does an empty allowlist `()` mean?  
**Answer:** Allows no origin to use the feature under that directive within the policy scope.

**5.** What does `*` mean?  
**Answer:** Allows all origins within the directive's scope, so it must be weighed carefully for sensitive features.

**6.** How does the `Permissions-Policy` header differ from iframe `allow`?  
**Answer:** The header sets document policy and maximum scope; `allow` delegates or restricts features for a child browsing context.

**7.** Is adding `allow="camera"` alone enough for a cross-origin iframe to use the camera?  
**Answer:** Not necessarily. Parent policy, delegation, inherited policy, secure context, and user permission must all be checked.

**8.** Can a child document re-enable a feature blocked by an ancestor?  
**Answer:** No. Effective policy is bounded by inherited policies and container policies.

**9.** Does an allowlist automatically grant camera permission for the user?  
**Answer:** No. The browser still enforces user permissions, secure context, and device conditions.

**10.** Is `frame-src` the same as Permissions Policy?  
**Answer:** No. `frame-src` restricts iframe loading sources; Permissions Policy restricts which features a document is allowed to use.

**11.** Does CORS allow camera access?  
**Answer:** No. CORS controls reading cross-origin responses, while camera is controlled by Permissions Policy and browser permissions.

**12.** Why should wildcards not be used for camera/microphone if only one widget needs them?  
**Answer:** A wildcard exposes the feature to more origins than needed and increases impact if untrusted embedded content is present.

## Takeaways

**Origin allowlists determine which documents are allowed to request a browser feature.** Use the `Permissions-Policy` response header to set boundaries for the document, then use iframe `allow` to delegate necessary features to the proper frame. Origins must match scheme, host, and port; `self` does not include all subdomains, and `*` opens a very broad scope.

Policy is only one condition. Browser permissions, secure contexts, devices, and feature-specific policies still apply. Inspect from the parent down to every nested frame, distinguish Permissions Policy from CSP/CORS/`sandbox`, keep allowlists minimal, and always enforce business authorization on the server.
