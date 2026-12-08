# Iframe allow attribute: selectively delegating browser features

> **Chapter:** Iframe  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses with CSP, Trusted Types, security headers, and verifying real-world behavior.

The `allow` attribute of an `<iframe>` element declares the **Permissions Policy container policy** for the embedded content. It lets the parent page decide which browser features a specific iframe can use, such as geolocation, camera, microphone, fullscreen, autoplay, or payment. As a result, an application can grant a required permission to a trusted iframe while disabling that same feature in other iframes.

`allow` is not an unconditional permission grant. It only creates a limit or delegation for the child browsing context; the `Permissions-Policy` header in the parent page's response still sets the upper bound. The browser also enforces secure context requirements, user-granted permissions, user activation, and API-specific rules. If an ancestor has disabled a feature, an iframe cannot re-enable that feature on its own.

This lesson analyzes `allow` syntax, origin allowlists, how it combines with the `Permissions-Policy` HTTP header, behavior when an iframe navigates, the differences among allow, sandbox, and CSP, and verification using DevTools and Node.js.

## Learning Objectives

After this lesson, learners can:

1. Explain that `allow` is a container policy for an iframe belonging to Permissions Policy.
2. Write allowlists for the `src` attribute's origin, the parent page's origin, and specific origins.
3. Distinguish HTML `allow` syntax from the structured header syntax of `Permissions-Policy`.
4. Explain how the parent page's policy bounds the permissions an iframe can receive.
5. Distinguish permitting an API in policy from user-granted permissions and browser security requirements.
6. Understand the impact of cross-origin redirects/navigation on `'src'`.
7. Distinguish `allow` from `sandbox`, `allowfullscreen`, CSP `frame-src`/`frame-ancestors`, and CORS.
8. Design minimal allowlists, avoid unnecessary wildcards, and handle unsupported browsers.
9. Practice testing geolocation and fullscreen inside an iframe on localhost.

## 1. Iframes and browser features

### 1.1 An iframe creates its own browsing context

The `<iframe>` element embeds another document into the current page. The child document has its own browsing context and can be same-origin or cross-origin with the parent page.

Example:

~~~html
<iframe
  src="https://maps.example.net/embed"
  title="Store location map"
  width="640"
  height="360">
</iframe>
~~~

If the iframe belongs to another origin, the Same-Origin Policy restricts the parent page from reading its DOM and vice versa. However, iframe content may still need certain browser features, for example:

- Maps need geolocation to determine location.
- Conferencing apps need camera and microphone.
- Video players need autoplay or picture-in-picture.
- Presentation apps need fullscreen.
- Payment widgets need the Payment Request API in supported browsers.
- Web apps need USB, serial, or display capture in special cases.

The parent page should not assume a third-party iframe needs every permission. Identify which features are actually required for each piece of embedded content.

### 1.2 Permissions Policy controls features, not the DOM

Permissions Policy determines whether a document or browsing context is allowed to use a controlled feature. It does not change the Same-Origin Policy and does not grant cross-origin DOM read access.

For example, permitting geolocation in an iframe does not mean the parent page can read the iframe's DOM. Likewise, CORS does not grant camera or fullscreen permissions; each mechanism has its own objective.

### 1.3 Two places where policy can be declared

| Mechanism | Primary scope | Where declared |
|---|---|---|
| `Permissions-Policy` | Document policy and bounds for child browsing contexts | HTTP response header |
| `allow` | Container policy for a specific iframe | HTML attribute on `<iframe>` |

The header defines the maximum set of origins allowed to use a feature. The `allow` attribute selects permissions for a specific iframe within the bounds allowed by upstream policies. Ancestors may also have restricted a feature before reaching the current parent page.

## 2. Syntax of the allow attribute

### 2.1 General structure

HTML syntax:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'src'; fullscreen 'src'">
</iframe>
~~~

The structure consists of:

- Feature name, such as `geolocation` or `fullscreen`.
- An allowlist for that feature.
- Multiple directives separated by semicolons.
- Multiple origins in the same allowlist separated by spaces.

Common feature names include `camera`, `microphone`, `geolocation`, `fullscreen`, `autoplay`, `payment`, `usb`, and `display-capture`. The feature list and support vary by browser; not every browser implements every directive.

### 2.2 Allowlist values

In `allow`, commonly used special values are:

| Value | Meaning |
|---|---|
| `'src'` | Origin of the URL in the iframe's `src` attribute |
| `'self'` | Origin of the current parent document |
| `'none'` | Allow no origins |
| `*` | Allow all origins |
| `https://widget.example.net` | Allow only a specific origin |

The keywords `'src'`, `'self'`, and `'none'` are enclosed in single quotes. Explicit origins in HTML syntax are not enclosed in quotes.

The values `*` and `'none'` are used standalone in an allowlist. `'self'` and `'src'` can be combined with one or more explicit origins.

### 2.3 Omitting an allowlist defaults to 'src'

If a feature is listed without an allowlist, the browser uses `'src'` as the default value for that feature.

The following two forms are equivalent:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation">
</iframe>
~~~

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'src'">
</iframe>
~~~

This means the feature is allowed inside the iframe if the loaded document has the same origin as the URL in `src`. This is a concise form and is usually appropriate when granting permission only to the embedded widget itself.

Distinguish this from when **a feature does not appear in `allow`**. When omitted, the browser uses the feature's default allowlist under Permissions Policy and inherited policies. The default allowlist may be `self` or `*` depending on the feature. Therefore, do not conclude every feature is disabled simply because it is omitted from `allow`.

### 2.4 Examples allowing or denying multiple features

Allow only an iframe matching the `src` origin to use geolocation and fullscreen; disable camera/microphone:

~~~html
<iframe
  src="https://maps.example.net/embed"
  title="Map"
  allow="geolocation 'src'; fullscreen 'src'; camera 'none'; microphone 'none'">
</iframe>
~~~

Allow geolocation on the parent page and a partner origin:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'self' https://maps.example.net">
</iframe>
~~~

Completely disable sensitive features inside the iframe:

~~~html
<iframe
  src="https://widget.example.net"
  allow="camera 'none'; microphone 'none'; geolocation 'none'; fullscreen 'none'">
</iframe>
~~~

Do not grant features to all origins without a specific requirement:

~~~html
<!-- Very broad scope; use only with a clear justification. -->
<iframe src="https://widget.example.net" allow="camera *; microphone *">
</iframe>
~~~

The `*` wildcard increases the number of origins that can receive permissions and makes auditing recipients harder. For third-party content, prefer `'src'` or explicit origins.

## 3. Origins in the allow attribute

### 3.1 An origin includes scheme, host, and port

An origin is the combination of scheme, host, and port. For example:

- `https://maps.example.net`
- `https://maps.example.net:8443`
- `http://maps.example.net`

are different origins if the scheme or port differs. The path is not part of the origin: `https://maps.example.net/map` and `https://maps.example.net/embed` are still same-origin.

Therefore, allowlists must specify full origins. Do not use approximate domain names or suffix string checks in JavaScript to replace browser origin rules.

### 3.2 'src' is tied to the iframe's initial URL

Example:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'src'">
</iframe>
~~~

`'src'` represents the origin of the URL set in the `src` attribute. If the iframe navigates to a different origin, the policy does not automatically apply to that new origin.

Suppose the widget initially at `https://maps.example.net` navigates to `https://login.partner.example`. If you want to let that navigated origin use the feature, you must intentionally list that origin:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'src' https://login.partner.example">
</iframe>
~~~

Add the target origin only if the navigation flow is a controlled part of the integration. Do not use a wildcard to handle redirects from unknown sources.

### 3.3 'self' does not mean the iframe's origin

In `allow` syntax, `'self'` refers to the origin of the parent document. `'src'` refers to the origin of the URL in the iframe's `src`.

For example, a parent page at `https://app.example.com` embeds a widget at `https://maps.example.net`:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation 'self'">
</iframe>
~~~

The `'self'` allowlist is the app's origin, not maps. The cross-origin widget will not match this allowlist. If the goal is to grant permission to the widget matching the embedded URL, use `'src'`.

### 3.4 Multiple specific origins

Multiple origins can be allowed:

~~~html
<iframe
  src="https://widget.example.net"
  allow="geolocation 'src' https://maps.partner.example https://login.partner.example">
</iframe>
~~~

Origins in HTML syntax are not enclosed in quotes. If using subdomain wildcards, check browser support and remember a subdomain wildcard does not automatically include the apex domain. For example, `https://*.example.net` is not equivalent to `https://example.net`.

## 4. Relationship between iframe allow and the Permissions-Policy header

### 4.1 The header sets the upper bound

The parent page's response can send:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net"), camera=(), microphone=(), fullscreen=(self "https://maps.example.net")
~~~

The HTTP header syntax differs from HTML `allow` syntax:

- The header uses `feature=(allowlist)`.
- Origins in the header are enclosed in double quotes.
- An empty allowlist is written `()`.
- `self` in the header is a token without single quotes.

Meanwhile, the HTML attribute takes the form:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation; fullscreen; camera 'none'; microphone 'none'">
</iframe>
~~~

Do not copy the header syntax verbatim into the attribute or vice versa.

### 4.2 An iframe only receives permissions within what ancestors allow

Suppose the parent page's header is:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net"), camera=()
~~~

The parent page permits geolocation for itself and the maps origin; camera is disabled for all child browsing contexts.

If the iframe is maps:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation">
</iframe>
~~~

maps can receive geolocation if other conditions are met. `allow="geolocation"` is shorthand for the `'src'` allowlist, matching the origin in `src`.

If the iframe tries to enable camera:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="camera *">
</iframe>
~~~

camera remains blocked because the upstream header set `camera=()`. A child cannot relax a restriction imposed by a parent/ancestor.

### 4.3 Disabled permissions cannot be re-enabled in descendants

Permissions Policy is unidirectional once a feature has been disabled at an ancestor:

~~~text
Top-level response
  Permissions-Policy: camera=()
          |
          v
Parent document
          |
          v
<iframe allow="camera *">
          |
          v
Camera remains blocked
~~~

A child frame cannot re-grant itself a feature denied by an ancestor. This is an important principle when building multi-layer iframe systems or embedding third-party widgets.

### 4.4 What if the header does not declare a feature?

When the header does not contain a directive for a feature, delegation ability depends on the feature's default allowlist and inherited policy. `allow` can grant the feature to listed origins if the feature remains enabled in the parent document. However, if the feature is already blocked by an ancestor or the default policy does not allow that origin, the attribute cannot override this restriction.

Do not assume omitting the header means every feature is enabled for every iframe. Check each feature's default allowlist in browser/spec documentation and set explicit headers for sensitive features your application needs to manage.

### 4.5 Scope of the child document's header

The child document can also send a Permissions-Policy header for itself and its descendants. That header further narrows permissions in the subtree below; it cannot re-open a feature disabled by an ancestor.

If an application nests multiple iframes, check policies at every layer. Permission must be allowed throughout the ancestor chain and container policies.

## 5. allow is not user consent

### 5.1 Permissions Policy and Permissions API address two different things

Permissions Policy determines whether a feature is permitted in a document/browsing context. The Permissions API and the browser's permission mechanism determine whether the user has granted permission to that website or feature.

For camera, microphone, and geolocation, allowing an iframe to use the API in policy **does not mean the browser automatically grants permission**. The browser can still prompt the user, return a denied state, or require other conditions.

A feature can fail because:

- Permissions Policy blocks the feature.
- The user denied the permission.
- The page is not in a secure context.
- The browser or device does not support the API.
- The user has not performed a required interaction.
- The operating system does not grant permission to the browser.
- API-specific rules are not met.

### 5.2 Secure context

Sensitive APIs normally require a secure context. HTTPS is the standard deployment option; localhost is treated as trustworthy by browsers in many development scenarios, so local labs can test certain APIs without a public domain.

If an iframe embeds HTTP from a host not considered a secure context, adding `allow="geolocation"` cannot turn it into a secure context.

### 5.3 User activation

Some APIs require direct user interaction:

- Fullscreen normally requires transient user activation, such as clicking a button.
- Autoplay may be restricted by the browser under user experience policies.
- Certain device APIs require a prompt or specific gesture.

Therefore, `allow="fullscreen"` does not mean an iframe automatically enters fullscreen on load.

### 5.4 Checking permission state

Permission state can be queried where the API is supported:

~~~js
async function inspectGeolocationPermission() {
  if (!navigator.permissions?.query) {
    return 'Permissions API is not supported in this browser.';
  }

  try {
    const result = await navigator.permissions.query({
      name: 'geolocation'
    });
    return result.state;
  } catch (error) {
    return error.name + ': ' + error.message;
  }
}
~~~

Results `granted`, `prompt`, or `denied` reflect the permission state reported by the browser. If policy blocks a feature, the browser may report `denied` or reject the API without showing a prompt. Not every feature can be queried via the Permissions API; check support per specific API.

## 6. Commonly delegated features

| Feature | Related API/capability | Notes |
|---|---|---|
| `geolocation` | `navigator.geolocation` | Secure context and user permission |
| `camera` | `navigator.mediaDevices.getUserMedia()` with video | Permission, device, and secure context |
| `microphone` | `navigator.mediaDevices.getUserMedia()` with audio | Permission, device, and secure context |
| `fullscreen` | `Element.requestFullscreen()` | Usually requires user activation |
| `autoplay` | Automatic media playback | Also depends on browser autoplay policy |
| `picture-in-picture` | Picture-in-Picture API | Browser support and conditions |
| `payment` | Payment Request API | Browser support and payment methods |
| `usb` | WebUSB | Secure context, device support, and permission |
| `display-capture` | Screen Capture API | Requires user gesture/permission per API |
| `clipboard-read` | Clipboard API | Permission and user activation per browser |

Directive names are identifiers defined by Permissions Policy. Do not invent feature names from JavaScript API names. Check directive lists and browser support before deploying.

## 7. allow, sandbox, and other iframe mechanisms

### 7.1 allow and sandbox differ

| Attribute | Purpose | Example |
|---|---|---|
| `allow` | Delegates/restricts features governed by Permissions Policy | Allowing geolocation in an iframe |
| `sandbox` | Applies restrictions to the embedded document such as scripts, forms, popups, navigation, and origin | Embedding untrusted content with fewer permissions |
| `allowfullscreen` | Legacy attribute for fullscreen capability | Gradually replaced by the `fullscreen` feature in `allow` |
| `referrerpolicy` | Controls the Referrer header when loading the iframe | Reducing source URL leakage |
| `loading` | Controls lazy loading | Loading an iframe when near the viewport |

Combined example:

~~~html
<iframe
  src="https://usercontent.example.net/view"
  title="User content"
  sandbox="allow-scripts"
  allow="camera 'none'; microphone 'none'; geolocation 'none'; fullscreen 'none'"
  referrerpolicy="no-referrer"
  loading="lazy">
</iframe>
~~~

`sandbox` restricts document capabilities according to granted tokens. `allow` controls policy-controlled features. Both can apply together; permitting a feature in `allow` does not remove sandbox restrictions.

Be especially cautious with the combination of `allow-scripts` and `allow-same-origin` when embedding content same-origin with the parent page. For untrusted content, this combination can undermine the isolation goal of sandbox.

### 7.2 allowfullscreen is a legacy attribute

Previously, applications commonly wrote:

~~~html
<iframe src="https://video.example.net/embed" allowfullscreen></iframe>
~~~

The modern approach uses the Permissions Policy feature:

~~~html
<iframe
  src="https://video.example.net/embed"
  allow="fullscreen">
</iframe>
~~~

When `allow` declares the `fullscreen` feature, the `allowfullscreen` attribute no longer takes effect for that feature. If only legacy `allowfullscreen` is used without declaring fullscreen in `allow`, legacy compatibility handling may create a broad `*` allowlist. Thus, `allow="fullscreen"` has a narrower scope defaulting to the `src` origin.

### 7.3 allow and CSP frame-src

The parent page's CSP `frame-src` controls which origins the page is allowed to load in an iframe:

~~~http
Content-Security-Policy: frame-src 'self' https://maps.example.net
~~~

CSP `frame-ancestors` in the child page's response controls which pages are allowed to embed it:

~~~http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
~~~

`allow` does not replace these two directives:

- CSP `frame-src` decides whether that frame may be loaded.
- CSP `frame-ancestors` decides who may embed the document.
- Permissions Policy `allow` decides which features can be delegated to the iframe.

### 7.4 allow is not CORS

CORS controls whether JavaScript at another origin may read a response. `allow` controls which browser features are allowed inside the iframe. An iframe may be delegated geolocation while still preventing the parent page from reading its DOM due to SOP; a cross-origin fetch API call still needs CORS if scripts want to read the response.

## 8. Designing a secure allowlist

### 8.1 Grant only features the widget needs

For example, a map widget that only needs geolocation:

~~~html
<iframe
  src="https://maps.example.net/embed"
  title="Map"
  allow="geolocation">
</iframe>
~~~

Do not grant camera, microphone, USB, or clipboard if the widget does not use them. When integrating a third party, require a specific list of features and business justification.

### 8.2 Use the header as the upper bound

For example, a parent page only permits geolocation and fullscreen for the main origin and the map widget:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net"), fullscreen=(self "https://maps.example.net"), camera=(), microphone=(), usb=()
~~~

Then the iframe receives only the exact needed features:

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation; fullscreen">
</iframe>
~~~

The header enforces the upper bound at the page level; the attribute permits individual frames within that set. Another iframe that omits the declaration or is separately restricted will not automatically receive the same permissions as the map widget.

### 8.3 Avoid wildcards

Do not use:

~~~html
<iframe src="https://widget.example.net" allow="camera *; microphone *">
</iframe>
~~~

unless every origin that can be navigated to or permitted inside the browsing context genuinely needs the feature and has been assessed. For camera/microphone, wildcards are especially sensitive.

Prefer:

- `'src'` when only the embedded URL's origin needs the feature.
- Specific origins when there is a known navigation flow.
- `'none'` when disabling a feature in the iframe.
- Minimal header allowlists for origins eligible to receive permissions.

### 8.4 Do not treat an iframe as an absolute trust boundary

A cross-origin iframe creates an SOP boundary for the DOM and many APIs, but content inside can still perform delegated actions. Consider:

- The provider and origin owner.
- Redirects and navigation inside the iframe.
- Scripts/SDKs loaded inside the child document.
- Delegated device permissions.
- postMessage communication between parent and child.
- Third-party cookie and login policies.
- CSP, sandbox, and Permissions Policy across layers.

Grant permissions only to origins with a valid reason and manageable integration lifecycle.

## 9. Testing and diagnostics

### 9.1 Inspecting in DevTools

Open DevTools on the parent page and inspect:

1. Network → select the parent page's HTML response.
2. Check the `Permissions-Policy` header.
3. Elements → select the iframe, inspect the actual `src` and `allow` after framework rendering.
4. Console → look for Permissions Policy violation messages.
5. Network → check whether the iframe loaded the expected origin or redirected.
6. Application/Frames or the frame selector in DevTools to switch to the iframe's execution context.
7. Inside the iframe context, inspect APIs and test the feature after a user action.

Some browsers expose policy information via dedicated diagnostic APIs such as `document.featurePolicy` (legacy API names and support may vary). Do not rely on non-standard diagnostic APIs as a security mechanism; response headers, DOM, and actual API behavior are the primary evidence.

### 9.2 Distinguishing policy errors from permission errors

| Symptom | Possible cause |
|---|---|
| API does not exist | Browser/device lacks support or API is not exposed in this context |
| Console reports Permissions Policy violation | Ancestor header or iframe allowlist does not allow the feature |
| API returns NotAllowedError | Policy blocked it, user denied it, or permission was not granted; check context |
| No prompt appears | Feature is blocked by policy, permission was already denied, or browser does not prompt in that case |
| Geolocation fails on HTTP | Page is not in a secure context |
| Fullscreen is denied | Missing user activation, policy disallows it, or browser does not support it |
| Widget redirects to another origin then loses permission | New origin is not in the iframe's allowlist |
| allow looks right but feature is still blocked | Ancestor header blocked it, feature is unsupported, or another API restriction applies |

Do not assume every `NotAllowedError` is caused by `allow`. Check headers, actual origin, user permissions, and console messages.

## 10. Hands-on: delegating geolocation and fullscreen on localhost

This lab creates two local HTTP servers on two different ports. Two ports create two different origins, allowing testing of cross-origin delegation. Browsers typically treat localhost as a secure context for development purposes, though geolocation still requires user permission and fullscreen requires a click interaction.

### 10.1 Create file `iframe-allow-lab.mjs`

~~~js
import { createServer } from 'node:http';

const parentHtml = [
  '<!doctype html>',
  '<html lang="en">',
  '<head><meta charset="utf-8"><title>Iframe allow parent</title></head>',
  '<body>',
  '<h1>Parent: localhost:3000</h1>',
  '<p>Child runs at localhost:3001, a different origin due to a different port.</p>',
  '<iframe',
  '  src="http://localhost:3001/child"',
  '  title="Permissions Policy demo"',
  '  width="700"',
  '  height="360"',
  '  allow="geolocation; fullscreen; camera \'none\'; microphone \'none\'">',
  '</iframe>',
  '</body></html>'
].join('\n');

const childHtml = [
  '<!doctype html>',
  '<html lang="en">',
  '<head><meta charset="utf-8"><title>Iframe allow child</title></head>',
  '<body>',
  '<h2>Child: localhost:3001</h2>',
  '<p>Click each button to test delegated features.</p>',
  '<button id="geo" type="button">Test geolocation</button>',
  '<button id="full" type="button">Test fullscreen</button>',
  '<pre id="result">Not run yet.</pre>',
  '<script>',
  'const result = document.querySelector("#result");',
  'document.querySelector("#geo").addEventListener("click", () => {',
  '  if (!navigator.geolocation) {',
  '    result.textContent = "Geolocation API is unavailable.";',
  '    return;',
  '  }',
  '  navigator.geolocation.getCurrentPosition(',
  '    () => { result.textContent = "Geolocation succeeded; lab does not display coordinates."; },',
  '    error => { result.textContent = error.name + ": " + error.message; }',
  '  );',
  '});',
  'document.querySelector("#full").addEventListener("click", async () => {',
  '  try {',
  '    await document.documentElement.requestFullscreen();',
  '    result.textContent = "Fullscreen activated.";',
  '  } catch (error) {',
  '    result.textContent = error.name + ": " + error.message;',
  '  }',
  '});',
  '</script>',
  '</body></html>'
].join('\n');

const parentServer = createServer((req, res) => {
  if (req.url !== '/') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'Permissions-Policy':
      'geolocation=(self "http://localhost:3001"), ' +
      'fullscreen=(self "http://localhost:3001"), ' +
      'camera=(), microphone=()'
  });
  res.end(parentHtml);
});

const childServer = createServer((req, res) => {
  if (req.url !== '/child') {
    res.writeHead(404);
    return res.end('Not found');
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store'
  });
  res.end(childHtml);
});

parentServer.listen(3000, 'localhost', () => {
  console.log('Parent: http://localhost:3000');
});

childServer.listen(3001, 'localhost', () => {
  console.log('Child:  http://localhost:3001/child');
});
~~~

### 10.2 Run the lab

~~~bash
node iframe-allow-lab.mjs
~~~

Open `http://localhost:3000`. The parent sends the header:

~~~http
Permissions-Policy: geolocation=(self "http://localhost:3001"), fullscreen=(self "http://localhost:3001"), camera=(), microphone=()
~~~

The iframe declares:

~~~html
allow="geolocation; fullscreen; camera 'none'; microphone 'none'"
~~~

Points to observe:

1. Child on port 3001 is cross-origin with parent on port 3000.
2. `geolocation` and `fullscreen` are delegated to the iframe's origin.
3. Click the geolocation button. The browser may show a prompt; grant permission only if you want to test. The lab does not display coordinates.
4. Click the fullscreen button. The action is invoked from a click, satisfying typical user activation requirements.
5. Camera and microphone are disabled in the parent header and in the iframe's allowlist; the child attribute cannot re-enable them.
6. Open DevTools Console to observe policy errors or permission errors if a feature fails to run.

### 10.3 Experiment with policy changes

Try each change, reload the page, and compare:

**A. Deny geolocation at the iframe**

~~~html
<iframe
  src="http://localhost:3001/child"
  allow="geolocation 'none'; fullscreen">
</iframe>
~~~

Geolocation must be blocked in the child, even though the parent header allows that origin.

**B. Deny geolocation in the header**

~~~http
Permissions-Policy: geolocation=(), fullscreen=(self "http://localhost:3001"), camera=(), microphone=()
~~~

Even while the iframe still has `allow="geolocation"`, geolocation cannot be re-enabled.

**C. Try a mismatched origin**

Change the iframe to another origin or have the child endpoint redirect to another origin. When the target origin is not in the appropriate header allowlist/iframe allowlist, the feature will no longer be inherited as before.

**D. Try removing the allow attribute**

Remove `allow` from the iframe and test again. Features will follow the feature's default allowlist and header/ancestor policies. Results may vary across features; do not assume all are blocked identically.

After the lab, stop both servers. Do not use wildcards or grant camera/microphone to third-party content just to run tests.

## 11. Common mistakes

| Mistake | Why it is wrong | How to fix |
|---|---|---|
| Thinking `allow="geolocation"` automatically grants user permission | The attribute only permits the feature in policy; the browser still enforces permissions and secure context | Handle prompts, denied states, and API errors |
| Using `allow="geolocation 'self'"` for a cross-origin widget | `'self'` is the parent page's origin | Use `'src'` or the widget's specific origin |
| Thinking allow can override the header | Header/ancestors create the upper bound | Open only the needed origin in the header, then restrict per iframe |
| Using header syntax inside the HTML attribute | The two serialization syntaxes differ | Use `feature 'src'` in HTML; `feature=(...)` in the header |
| Using wildcards for all iframes | Expands features to unnecessary origins | Allowlist specific origins |
| Ignoring redirects | `'src'` only represents the origin of the src URL | List known navigation origins or keep redirects same-origin |
| Confusing allow with sandbox | One manages features, the other applies browsing context restrictions | Design and test both independently |
| Confusing frame-src with allow | CSP determines frame sources; allow determines features | Declare both CSP and Permissions Policy per objective |
| Confusing allow with CORS | CORS controls response reading, not feature delegation | Handle CORS separately for cross-origin requests |
| Thinking allowfullscreen and allow="fullscreen" are identical | Legacy allowfullscreen has broader allowlist semantics | Use allow="fullscreen" and test target browsers |
| Relying on the featurePolicy API as a security guarantee | Diagnostic APIs vary/are legacy across browsers | Inspect response headers and actual behavior |
| Skipping browser support checks | Features/directives may be unsupported | Test target browsers and handle graceful fallbacks |

## 12. Self-check questions

**Question 1.** What does the iframe `allow` attribute control?

**Answer:** It declares the container Permissions Policy for the iframe, specifying which features are delegated to the child browsing context and which origins are allowed to use them.

**Question 2.** What syntax is `allow="geolocation"` equivalent to?

**Answer:** `allow="geolocation 'src'"`. When the allowlist is omitted after the feature name, it defaults to the origin of the URL in the `src` attribute.

**Question 3.** In `allow`, how do `'self'` and `'src'` differ?

**Answer:** `'self'` is the origin of the parent document; `'src'` is the origin of the URL in the iframe's src attribute.

**Question 4.** Why does `allow="camera *"` fail to enable the camera if the parent header sets `camera=()`?

**Answer:** The header/ancestor disabled the feature. An iframe cannot relax a policy denied by an ancestor.

**Question 5.** How does `Permissions-Policy` header syntax differ from HTML `allow`?

**Answer:** The header uses structured syntax like `geolocation=(self "https://maps.example")`; the HTML attribute uses legacy feature policy syntax like `geolocation 'src'`, with explicit origins unquoted.

**Question 6.** Does `allow="fullscreen"` automatically put an iframe into fullscreen on page load?

**Answer:** No. The feature is permitted by policy, but requestFullscreen usually still requires user activation and browser conditions.

**Question 7.** If an iframe has `allow="geolocation 'src'"` and navigates to another origin, does the new origin automatically receive the permission?

**Answer:** No. That navigated origin must be listed in the allowlist to delegate the feature to it, and the ancestor header must also allow it.

**Question 8.** How does `allow` differ from `sandbox`?

**Answer:** allow controls Permissions Policy features; sandbox restricts embedded document capabilities such as scripts, forms, popups, navigation, and origin. Both can apply together.

**Question 9.** Does `allow` replace CSP `frame-src` or `frame-ancestors`?

**Answer:** No. frame-src controls where the parent page can load iframes from; frame-ancestors controls who can embed the child page; allow controls features of the iframe.

**Question 10.** Why might an iframe allowed geolocation still receive a NotAllowedError?

**Answer:** The user may deny the permission, the page may not be a secure context, the browser/device may lack support, the feature may be blocked by an ancestor policy, or API-specific conditions may apply.

## 13. Checklist for implementing the allow attribute

Before embedding an iframe that uses browser features, check:

1. **Need:** which features does the widget genuinely require? Remove all unnecessary permissions.
2. **Origin:** identify the exact scheme, host, and port of the iframe.
3. **Allowlist:** use `'src'` or specific origins; avoid `*` unless clearly justified.
4. **Header:** set the Permissions-Policy header as the upper bound for sensitive features.
5. **Inheritance:** check policies of all ancestors; a child cannot re-enable a disabled feature.
6. **Navigation:** evaluate redirects and target origins; `'src'` does not automatically cover new origins.
7. **User permission:** handle prompts, denied states, and secure context; do not treat allow as user consent.
8. **User activation:** check gestures required for fullscreen/autoplay and related APIs.
9. **Sandbox:** design sandbox independently, especially for untrusted content.
10. **CSP:** configure frame-src and frame-ancestors for permitted embedding/loading sources.
11. **Browser support:** test each feature on target browsers and implement graceful fallbacks.
12. **Observation:** inspect response headers, iframe attributes, console violations, and API errors.
13. **Third parties:** review providers, scripts, redirects, postMessage, and device permissions before delegating.
14. **Periodic review:** remove unused origins/features and inspect new integrations.

**Key takeaway:** `allow` is a way to selectively grant features to individual iframes. Use `'src'` to restrict to the embedded URL's origin, use explicit origins for known flows, and coordinate with the Permissions-Policy header to maintain upper bounds. Browsers still enforce secure contexts, user permissions, and API-specific conditions. `allow` does not replace sandbox, CSP, SOP, or CORS.

## References

- [W3C — Permissions Policy](https://www.w3.org/TR/permissions-policy/)
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)
- [MDN — HTMLIFrameElement.allow](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/allow)
- [MDN — iframe element](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Elements/iframe)
- [MDN — Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy)
- [Chrome for Developers — Control browser features with Permissions Policy](https://developer.chrome.com/docs/privacy-security/permissions-policy)
