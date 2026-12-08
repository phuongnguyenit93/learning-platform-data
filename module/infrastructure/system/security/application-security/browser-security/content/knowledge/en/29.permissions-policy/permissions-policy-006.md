# Default Allowlists

A **default allowlist** is the default list of origins permitted to use a browser feature when a document does not declare an explicit policy for that feature. In **Permissions Policy**, each feature such as geolocation, camera, microphone, or fullscreen has a default allowlist defined by the feature's specification and documentation.

Default allowlists affect two things: whether a top-level document can use the feature when no header is sent, and whether the feature is automatically granted to child iframes. For example, a **self** default allowlist permits the top-level page and same-origin iframes, but does not automatically grant the feature to cross-origin iframes. To grant it to an external iframe, the parent page must delegate the feature via the **allow** attribute and ensure the HTTP header does not block that origin.

Permissions Policy decides **which document contexts are permitted to use a feature**. Permissions stored by the browser for the user are a separate layer. The Permissions API can return effective states **granted**, **denied**, or **prompt**; if Permissions Policy blocks a feature, queries typically return **denied** and the browser does not need to prompt the user. This permission also does not replace application authorization or server-side access checks.

This lesson belongs to the **Permissions Policy** chapter in the **Browser Security** module (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY). It focuses on default allowlists, combining response headers with iframe delegation, inspecting state via the Permissions API, and distinguishing browser permissions from application feature authorization.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain default allowlists and their role when a document does not declare an explicit Permissions Policy.
2. Distinguish wildcard, `self`, empty allowlists, and `src` in headers or iframe attributes.
3. Determine why a `self` default allowlist permits the top-level page but does not automatically grant features to cross-origin iframes.
4. Configure the `Permissions-Policy` response header to set an upper bound on allowed origins.
5. Delegate a feature to an iframe using the `allow` attribute and understand how policies are inherited.
6. Use `navigator.permissions.query()` to read `PermissionStatus.state`.
7. Distinguish browser permission state, Permissions Policy, and application business authorization.
8. Identify support limitations across browsers, feature directives, and Permissions API descriptors.
9. Test default policies, delegation, and policy denials using DevTools and a Node.js lab.

## 2. What Problem Does Permissions Policy Solve?

Browsers provide many APIs that can access sensitive device data or capabilities, for example:

- Geolocation reads device location.
- Camera and microphone access video/audio capture devices.
- Fullscreen switches an element or document into fullscreen mode.
- Autoplay controls automatic media playback.
- Other APIs such as WebUSB, WebBluetooth, WebXR, or Screen Wake Lock.

A page can embed content from another provider using an iframe. If an iframe were allowed to use every feature supported by the browser, a third-party widget could request permissions or trigger capabilities beyond product needs.

**Permissions Policy** enables a parent page to restrict which features may be used inside a document and which iframes may receive those features. Policies are sent via the **Permissions-Policy** HTTP response header; an iframe can be granted a narrower set of permissions through its **allow** attribute.

Permissions Policy is a browser feature control mechanism. It is not an application user permission system, does not verify account roles, and does not replace backend authorization checks.

### 2.1. Three Layers to Distinguish

| Layer | Question | Mechanism |
| --- | --- | --- |
| Permissions Policy | Is this document or iframe permitted to use the feature? | `Permissions-Policy` header and iframe `allow` |
| Browser permission | Have the user/browser allowed the origin to use the feature? | Browser permission settings and Permissions API |
| Application authorization | Is this account authorized to view or modify business data/operations? | Session, roles, permissions, and server-side checks |

For example, a map iframe can be delegated geolocation via Permissions Policy. The user can still refuse to share location in the browser. If the user agrees, the map application still can only access business data the server authorizes for that account.

## 3. What Is a Default Allowlist?

Each policy-controlled feature has a **default allowlist**. This value is used when the document does not declare a corresponding directive in its response header and when determining whether the feature is automatically granted to child browsing contexts.

For the `Permissions-Policy` HTTP header, standard default allowlists are typically:

- **self**: allows the top-level document and same-origin iframes per inheritance rules.
- **wildcard (*)**: allows the top-level document and iframes on all origins by default.

The exact default value depends on each directive. Do not assume all features share the same default allowlist. Check the reference page of the directive in use and target browsers.

For example, MDN documentation currently lists `geolocation`, `camera`, `microphone`, `fullscreen`, and `autoplay` directives as having a default allowlist of `self`.

### 3.1. Default `self`

Suppose the top-level page has origin `https://app.example.com` and does not send a `geolocation` directive:

~~~text
https://app.example.com
  ├── iframe https://app.example.com/map
  └── iframe https://maps.partner.example/widget
~~~

With a `self` default allowlist:

- The top-level document can use geolocation if other conditions are also met.
- The same-origin iframe can be granted the feature by default.
- The `https://maps.partner.example` iframe is not automatically granted the feature.

Default `self` does not mean disabling the feature for the main page. The top-level document's origin is its own origin, so it matches `self`.

### 3.2. Default Wildcard

If a feature has a wildcard default allowlist, the feature is allowed in the top-level document and can automatically be used in child iframes on all origins unless an explicit policy restricts it.

This is why checking each feature's default is essential. A page might send no `Permissions-Policy` header yet still have features automatically delegated more broadly than expected.

### 3.3. Empty Allowlists Are Explicit Blocking Policies

Empty parentheses in the HTTP header represent an empty allowlist:

~~~http
Permissions-Policy: geolocation=()
~~~

This directive blocks geolocation in the document and child browsing contexts governed by that policy. Unlike a default allowlist, this is an active choice declared by the application to turn off the feature.

If a parent has blocked the feature, an iframe cannot re-enable it using the `allow` attribute. Blocking is inherited along the browsing context chain.

## 4. Distinguishing Wildcard, `self`, Empty Allowlist, and `src`

These keywords appear in multiple places, but their meaning and syntax depend on where they are declared.

| Value | In HTTP Header | In iframe `allow` |
| --- | --- | --- |
| Wildcard (*) | All origins | All origins within container policy scope |
| self | Origin of the response setting the header | Origin of the document containing the iframe |
| Empty allowlist | Use `()` to block feature | Use `'none'` to block feature |
| src | Not a header default allowlist value | Origin of the URL in the iframe's `src` attribute |

`src` is especially important: if an iframe has `allow="geolocation"` without writing an allowlist, the `allow` attribute's default value is `'src'`. Thus:

~~~html
<iframe src="https://maps.example/widget" allow="geolocation"></iframe>
~~~

is equivalent to:

~~~html
<iframe
  src="https://maps.example/widget"
  allow="geolocation 'src'"></iframe>
~~~

`src` does not mean the parent page's origin. It points to the origin of the iframe URL declared in `src`.

In the header, specific origins are placed in parentheses as quoted strings:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example")
~~~

In the iframe attribute, specific origins are usually written directly:

~~~html
<iframe
  src="https://maps.example/widget"
  allow="geolocation https://maps.example"></iframe>
~~~

## 5. Configuring Defaults and Explicit Policies via HTTP Headers

### 5.1. Example: Allowing Only the Application's Origin

~~~http
Permissions-Policy: geolocation=(self), camera=(), microphone=(), fullscreen=(self)
~~~

Meaning:

- Geolocation is allowed only on the application's origin and same-origin contexts per inheritance rules.
- Camera and microphone are disabled.
- Fullscreen is allowed only on the application's origin.

An explicit header policy keeps development teams from relying solely on each feature's default.

Support for the `Permissions-Policy` header and individual directives varies across browsers/versions. The legacy header name `Feature-Policy` has been replaced by `Permissions-Policy`; use the new syntax and check compatibility tables for each feature before broad deployment.

### 5.2. Allowing One Partner Origin

~~~http
Permissions-Policy: geolocation=(self "https://maps.partner.example")
~~~

This header defines the maximum set of origins eligible to receive geolocation. For the partner iframe to actually receive the feature, the `iframe` element must also delegate it:

~~~html
<iframe
  src="https://maps.partner.example/embed"
  allow="geolocation"
  title="Partner map"></iframe>
~~~

If the iframe navigates to a different origin not present in the header's allowlist, the new origin does not gain permission simply because the element still has `allow="geolocation"`.

### 5.3. Blocking Unnecessary Features

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=(), usb=()
~~~

This reduces the feature surface for pages that do not need device or location access. Include only directives supported by browsers and tested by the application. Some directives may not be uniformly implemented across browsers.

### 5.4. Headers with Explicit Directives Limit Delegation Capability

Suppose the header is:

~~~http
Permissions-Policy: geolocation=(self "https://maps.partner.example")
~~~

A different-origin iframe has:

~~~html
<iframe
  src="https://untrusted.example/widget"
  allow="geolocation *"></iframe>
~~~

The iframe cannot widen permissions beyond the parent header's allowlist. The `allow` attribute only delegates features to origins within the origin set allowed by the parent policy.

## 6. Iframe `allow` and How Policies Are Inherited

The response header sets the upper limit for the document and child contexts. The `allow` attribute on an iframe grants a specific set of permissions to that iframe.

### 6.1. How Header and iframe `allow` Work Together

~~~mermaid
flowchart TD
    A["Parent response: Permissions-Policy"] --> B["Maximum set of allowed origins"]
    B --> C["Iframe element: allow"]
    C --> D{"Is iframe origin in parent allowlist?"}
    D -->|No| E["Feature blocked"]
    D -->|Yes| F{"Does iframe allow grant feature?"}
    F -->|Yes| G["Feature delegated"]
    F -->|No| H["Apply feature's default allowlist"]
    H --> I["Check other browser permission conditions"]
    G --> I
    I --> J["Feature usable if all other conditions are met"]
~~~

### 6.2. Grant Only Needed Features

For example, a video iframe needing autoplay and fullscreen:

~~~html
<iframe
  src="https://video.partner.example/player"
  allow="autoplay; fullscreen"
  title="Video player"></iframe>
~~~

Do not use `allow="*"` or grant camera, microphone, or geolocation if the widget does not need them.

### 6.3. Multiple Features in One iframe

The `allow` attribute uses semicolons to separate directives:

~~~html
<iframe
  src="https://meeting.partner.example/room"
  allow="camera 'src'; microphone 'src'; fullscreen 'src'"
  title="Meeting room"></iframe>
~~~

In HTTP headers, directives are separated according to Structured Fields syntax, typically using commas:

~~~http
Permissions-Policy: camera=(self "https://meeting.partner.example"), microphone=(self "https://meeting.partner.example"), fullscreen=(self "https://meeting.partner.example")
~~~

Do not copy separators from the iframe attribute into the HTTP header or vice versa.

### 6.4. Policy Cannot Be Re-Enabled in a Child Frame

If a parent has set `geolocation=()`, a child iframe cannot restore the feature with:

~~~html
<iframe
  src="https://maps.partner.example"
  allow="geolocation *"></iframe>
~~~

Likewise, an intermediate frame cannot re-enable a feature blocked by an earlier ancestor. This rule prevents an embedded widget from expanding permissions beyond the host page's decision.

## 7. How Do Default Allowlists Apply to iframes?

This is the most easily confused point: **a feature's default allowlist in Permissions Policy differs from the default value of the iframe `allow` attribute.**

| Scenario | Result for a Feature with Default `self` |
| --- | --- |
| Top-level page with no header directive | Feature allowed in top-level page if other conditions are met |
| Same-origin iframe, directive omitted in `allow` | Feature can be granted per default `self` |
| Cross-origin iframe, directive omitted in `allow` | Feature is not automatically granted |
| Cross-origin iframe with `allow="geolocation"` and parent has no restricting header | `allow` delegates feature to the origin in `src` |
| Parent header has `geolocation=(self)` and cross-origin iframe has `allow="geolocation"` | Blocked because iframe origin is outside parent allowlist |
| Parent header has `geolocation=()` and iframe has `allow="geolocation"` | Blocked |
| Parent header has `geolocation=(self "https://maps.partner.example")` and matching iframe has `allow="geolocation"` | Feature delegated, still depends on browser permission and API conditions |

When the parent omits a directive for a feature, iframe `allow` can still delegate the feature to the stated origin. If the iframe omits that feature, the feature's default allowlist determines automatic granting.

### 7.1. Origin Example

Suppose:

- Parent: `https://app.example.com`
- Iframe A: `https://app.example.com/map`
- Iframe B: `https://maps.partner.example/embed`

With default `self`, A is granted by default; B is not granted automatically. If the product needs B to use geolocation, the parent must delegate explicitly and check policies across all ancestors.

## 8. How Does the Permissions API Check Permission State?

The **Permissions API** provides a way to query the permission state of a feature in the current context. Example with Geolocation:

~~~js
const status = await navigator.permissions.query({
  name: 'geolocation',
});

console.log(status.state);
~~~

`PermissionStatus.state` has three values:

| State | Meaning |
| --- | --- |
| granted | Current permission conditions allow feature use; the browser does not need to prompt the user at that point |
| prompt | No permission decision yet; when calling an API that uses the feature, the browser may ask the user |
| denied | Feature is currently not permitted in this context; cause may be user/browser setting or policy restriction |

The Permissions API does not open a prompt itself. Prompts are triggered by specific APIs, such as calling `navigator.geolocation.getCurrentPosition()` when state is `prompt`.

### 8.1. The Permissions API Accounts for Permissions Policy

The queried state is the effective state in the context, not merely the choice the user saved in the browser. Conditions can include:

- Secure context requirement.
- Permissions Policy applying to the document and iframe.
- User or browser permission decisions.
- User activation requirements or API-specific conditions.

If Permissions Policy blocks a feature, the Permissions API typically returns `denied`; the browser does not need to ask the user to grant a feature the document is not permitted to use.

### 8.2. `denied` Does Not Specify the Exact Cause

`denied` can come from:

- The user blocked location/camera/microphone for the origin.
- The browser or OS blocked device access.
- Permissions Policy blocked the feature in the document or iframe.
- The document did not meet required security conditions.

Therefore, do not conclude that the user clicked Block solely from `state === 'denied'`. Inspect response headers, iframe `allow`, secure context, and browser permission settings.

### 8.3. Permissions API Is Not the Permissions Policy API

The two APIs serve different purposes:

| API | Question Answered |
| --- | --- |
| `navigator.permissions.query()` | Does the current context have an effective permission state of `granted`, `denied`, or `prompt`? |
| `document.permissionsPolicy` if supported by browser | Is the feature allowed by Permissions Policy in this document? |

The Permissions API does not return the list of origins in an allowlist and does not indicate which directive blocked it. To inspect policy, check response headers, iframe attributes, and policy introspection APIs if supported by the browser.

### 8.4. Monitoring State Changes

`PermissionStatus` fires a `change` event when state changes:

~~~js
const status = await navigator.permissions.query({
  name: 'geolocation',
});

console.log('Initial state:', status.state);

status.addEventListener('change', () => {
  console.log('Permission changed:', status.state);
});
~~~

This allows updating UI when the user changes permissions in browser settings or when the context's permission state changes.

## 9. Checking Feature Policy and Calling Real APIs

### 9.1. Querying Permissions with Error Handling

Not every browser supports every permission descriptor. For example, `geolocation` is widely supported, whereas a newer API's descriptor may throw a `TypeError`.

~~~js
async function inspectGeolocationPermission() {
  if (!navigator.permissions?.query) {
    return {
      supported: false,
      reason: 'Permissions API unavailable',
    };
  }

  try {
    const status = await navigator.permissions.query({
      name: 'geolocation',
    });

    return {
      supported: true,
      state: status.state,
    };
  } catch (error) {
    return {
      supported: false,
      reason: error.message,
    };
  }
}

inspectGeolocationPermission().then(console.log);
~~~

Do not assume every permission name is supported simply because `navigator.permissions` exists.

### 9.2. Inspecting Permissions Policy When Introspection API Is Available

The current specification describes `document.permissionsPolicy`, with methods such as `allowsFeature()` and `getAllowlistForFeature()`. Browser support remains limited, so feature detection is needed:

~~~js
function inspectGeolocationPolicy() {
  const policy = document.permissionsPolicy;

  if (!policy || typeof policy.allowsFeature !== 'function') {
    return {
      supported: false,
      allowed: null,
      reason: 'Browser does not provide PermissionsPolicy introspection API',
    };
  }

  return {
    supported: true,
    allowed: policy.allowsFeature('geolocation'),
    allowlist:
      typeof policy.getAllowlistForFeature === 'function'
        ? policy.getAllowlistForFeature('geolocation')
        : null,
  };
}

console.log(inspectGeolocationPolicy());
~~~

The legacy API `document.featurePolicy` belongs to Feature Policy and is marked deprecated/non-standard. It should not be used as a foundation for new code. If older browsers need support, treat it as a limited diagnostic tool and continue checking headers/iframes in DevTools.

### 9.3. Calling Features Only After User Action

Geolocation example:

~~~js
const button = document.querySelector('#get-location');
const output = document.querySelector('#location-status');

button.addEventListener('click', () => {
  if (!navigator.geolocation) {
    output.textContent = 'Browser does not support Geolocation API.';
    return;
  }

  navigator.geolocation.getCurrentPosition(
    (position) => {
      output.textContent =
        'Location received with accuracy ' +
        position.coords.accuracy +
        ' meters.';
    },
    (error) => {
      output.textContent =
        'Unable to retrieve location: ' + error.message;
    },
    {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 30000,
    },
  );
});
~~~

Do not automatically call sensitive APIs on page load. Explain why the feature is needed and let the user explicitly trigger it. For geolocation, only display coordinates or send them to the server when the application actually needs them and has an appropriate processing basis.

## 10. Browser Permission Differs from Application Authorization

A `granted` state does not mean the user is authorized to access all data the feature can gather.

For example:

1. The browser permits the page to read device location.
2. The application receives current coordinates.
3. The backend must still verify whether the account has permission to view stores, orders, or data for that region.

Similarly:

- Camera allowed by browser does not mean the user is authorized to join every meeting.
- Microphone allowed by browser does not mean the user is authorized to record sessions.
- Geolocation allowed by browser does not mean the client is authorized to change delivery addresses in the database.

Authorization must be enforced on the server based on identity, permissions, and the specific resource. Do not trust JavaScript values, permission states, or client-supplied data as proof of authorization.

## 11. Deployment Examples Based on Default Allowlists

### 11.1. Page Not Needing Geolocation

~~~http
Permissions-Policy: geolocation=()
~~~

This is the clear choice for pages not needing location. Child iframes also cannot re-enable geolocation on their own.

### 11.2. Page Using Geolocation Only on Its Own Origin

~~~http
Permissions-Policy: geolocation=(self)
~~~

The top-level page and same-origin iframes are allowed by policy. Cross-origin iframes are not granted the feature.

### 11.3. Page Granting Geolocation to One Partner Map

Response header:

~~~http
Permissions-Policy: geolocation=(self "https://maps.partner.example")
~~~

HTML:

~~~html
<iframe
  src="https://maps.partner.example/embed"
  allow="geolocation"
  title="Partner map"></iframe>
~~~

The user still needs to grant browser permission for the appropriate origin. If permission is `prompt`, the browser may ask when the iframe calls the Geolocation API. If the user/browser denies, policy `allow` cannot force the browser to allow it.

### 11.4. Widget Not Needing Sensitive Features

~~~http
Permissions-Policy: camera=(), microphone=(), geolocation=(), usb=()
~~~

For the widget iframe:

~~~html
<iframe
  src="https://widget.partner.example/embed"
  title="Public widget"></iframe>
~~~

Do not add `allow` for unneeded features. Delegate only according to confirmed functional requirements.

## 12. Practice: Testing Default Allowlists and Delegation

This lab uses **Node.js 18 or later**, with no external packages. Two servers run on the same `localhost` hostname on different ports:

- `http://localhost:3000`: parent page.
- `http://localhost:3001`: child page inside iframe.

The two URLs have different ports and are therefore different origins. `localhost` is treated as a secure context by browsers in development environments, so the Geolocation API can be tested. The lab does not need to read real location to observe policies; the location lookup only runs when the learner clicks the button inside the iframe.

The lab has four modes:

| Route | Parent Header | Iframe `allow` | Purpose |
| --- | --- | --- | --- |
| `/default` | `geolocation` omitted | None | Observe default allowlist `self` |
| `/iframe-only` | `geolocation` omitted | `geolocation` | Observe explicit container delegation |
| `/header-allow` | `geolocation=(self "http://localhost:3001")` | `geolocation` | Both header and iframe allow |
| `/header-deny` | `geolocation=()` | `geolocation` | Prove iframe cannot re-enable feature blocked by parent |

### 12.1. Create `permissions-policy-lab.mjs`

~~~js
import { createServer } from 'node:http';

function childPage() {
  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<title>Child permissions probe</title>',
    '<style>body{font:15px sans-serif;padding:16px}code{overflow-wrap:anywhere}</style>',
    '</head><body>',
    '<h2>Iframe origin: localhost:3001</h2>',
    '<p>Permissions Policy: <strong id="policy-state">Checking...</strong></p>',
    '<p>Permissions API: <strong id="permission-state">Checking...</strong></p>',
    '<button id="get-location">Test location</button>',
    '<p id="result">Geolocation API not called yet.</p>',
    '<script>',
    'async function inspect() {',
    "  const policy = document.permissionsPolicy;",
    "  const policyOutput = document.querySelector('#policy-state');",
    "  if (policy && typeof policy.allowsFeature === 'function') {",
    "    policyOutput.textContent = String(policy.allowsFeature('geolocation'));",
    '  } else {',
    "    policyOutput.textContent = 'Introspection API not supported in this browser';",
    '  }',
    "  const permissionOutput = document.querySelector('#permission-state');",
    '  if (!navigator.permissions || !navigator.permissions.query) {',
    "    permissionOutput.textContent = 'Permissions API unavailable';",
    '    return;',
    '  }',
    '  try {',
    "    const status = await navigator.permissions.query({ name: 'geolocation' });",
    '    permissionOutput.textContent = status.state;',
    "    status.addEventListener('change', () => {",
    '      permissionOutput.textContent = status.state;',
    '    });',
    '  } catch (error) {',
    "    permissionOutput.textContent = 'Unable to query: ' + error.message;",
    '  }',
    '}',
    "document.querySelector('#get-location').addEventListener('click', () => {",
    "  const result = document.querySelector('#result');",
    '  if (!navigator.geolocation) {',
    "    result.textContent = 'Geolocation API unavailable.';",
    '    return;',
    '  }',
    '  navigator.geolocation.getCurrentPosition(',
    '    (position) => {',
    "      result.textContent = 'Allowed. Accuracy: ' + position.coords.accuracy + ' meters.';",
    '    },',
    '    (error) => {',
    "      result.textContent = 'Unable to retrieve location (code ' + error.code + '): ' + error.message;",
    '    },',
    '    { timeout: 10000, maximumAge: 30000 }',
    '  );',
    '});',
    'inspect();',
    '</script>',
    '</body></html>',
  ].join('\n');
}

function parentPage(mode) {
  const withAllow = mode !== 'default';
  const allowAttribute = withAllow ? ' allow="geolocation"' : '';

  return [
    '<!doctype html>',
    '<html lang="en"><head><meta charset="utf-8">',
    '<title>Permissions Policy lab</title></head><body>',
    '<h1>Permissions Policy default allowlist</h1>',
    '<p>Current mode: <strong>' + mode + '</strong></p>',
    '<ul>',
    '<li><a href="/default">Default allowlist</a></li>',
    '<li><a href="/iframe-only">Iframe allow only</a></li>',
    '<li><a href="/header-allow">Header allow + iframe allow</a></li>',
    '<li><a href="/header-deny">Header deny + iframe allow</a></li>',
    '</ul>',
    '<p>The iframe below has origin localhost:3001.</p>',
    '<iframe src="http://localhost:3001/child"' + allowAttribute +
      ' title="Permissions test child" width="100%" height="340"></iframe>',
    '</body></html>',
  ].join('\n');
}

createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost:3001').pathname;

  if (path !== '/child') {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  });
  res.end(childPage());
}).listen(3001, () => {
  console.log('Child: http://localhost:3001/child');
});

createServer((req, res) => {
  const path = new URL(req.url, 'http://localhost:3000').pathname;
  const mode = path.slice(1) || 'default';
  const modes = new Set([
    'default',
    'iframe-only',
    'header-allow',
    'header-deny',
  ]);

  if (!modes.has(mode)) {
    res.writeHead(404);
    res.end('Not found');
    return;
  }

  const headers = {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
  };

  if (mode === 'header-allow') {
    headers['Permissions-Policy'] =
      'geolocation=(self "http://localhost:3001")';
  }

  if (mode === 'header-deny') {
    headers['Permissions-Policy'] = 'geolocation=()';
  }

  res.writeHead(200, headers);
  res.end(parentPage(mode));
}).listen(3000, () => {
  console.log('Parent: http://localhost:3000');
});
~~~

### 12.2. Run the Lab

~~~bash
node permissions-policy-lab.mjs
~~~

Open `http://localhost:3000/default`.

### 12.3. Observe the Default Allowlist

On the `/default` route:

- The parent does not send a `geolocation` directive.
- The cross-origin iframe has no `allow` attribute.
- Because `geolocation` has default allowlist `self`, the cross-origin iframe is not automatically granted the feature.
- In browsers with full support, the Permissions API in the child typically returns `denied` due to policy.

This demonstrates that the default allowlist governs automatic delegation when the iframe does not declare the feature.

### 12.4. Test iframe `allow`

Open `/iframe-only`:

- The parent still does not declare a `geolocation` directive.
- The iframe has `allow="geolocation"`.
- The default value for a feature in iframe `allow` is `src`, i.e., origin `http://localhost:3001`.
- If the browser supports it, policy may allow the feature in the child. The Permissions API may then return `prompt`, `granted`, or `denied` depending on the origin's browser permission.

Click **Test location** to have the browser process the real request. Grant permission only if you want to verify this behavior.

### 12.5. Test Header Allow

Open `/header-allow`:

~~~http
Permissions-Policy: geolocation=(self "http://localhost:3001")
~~~

The parent header allows the application origin and the iframe origin. The iframe also has `allow="geolocation"`, so both policy layers permit delegation. The user still needs browser permission if the state is `prompt`.

### 12.6. Test Header Deny

Open `/header-deny`:

~~~http
Permissions-Policy: geolocation=()
~~~

The iframe still has `allow="geolocation"`, yet the parent's header blocked the feature. The child cannot re-grant it. The Permissions API typically returns `denied`, and attempting to get location fails without the browser prompting the user.

### 12.7. Verify in DevTools

- Open Network and select the parent page response; inspect the `Permissions-Policy` header.
- Select the iframe in Elements and inspect the `allow` attribute.
- Switch Console execution context to the child frame.
- Check `navigator.permissions.query({ name: 'geolocation' })`.
- If available, check `document.permissionsPolicy?.allowsFeature('geolocation')`.
- Click the button in the iframe to observe the Geolocation API result and Console messages.

### 12.8. Lab Limitations

- The lab requires a browser supporting the `geolocation` directive and Permissions Policy for iframes; support levels can differ across browsers/versions.
- `document.permissionsPolicy` is not uniformly supported yet. If the introspection API is missing, inspect headers and iframe `allow` directly.
- Geolocation only works in a secure context. Browsers generally treat `localhost` as a secure context for local development.
- Browser permission state depends on origin settings and may have been previously granted/denied.
- The lab does not send coordinates to the server and does not use location data for real business logic.

## 13. Common Misconfigurations

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking all features default to `self` | A feature with default wildcard can be delegated more broadly than expected | Look up each directive's own default allowlist |
| Thinking `self` is the iframe's origin | Allows wrong origin or blocks wrong iframe | In header, `self` is header-sending origin; in iframe `allow`, `self` is parent document origin |
| Confusing `src` with `self` | Delegates to wrong origin | `src` is origin from iframe URL; only used in iframe `allow` |
| Using `()` in iframe attribute | Invalid syntax for empty allowlist | Use `none` in iframe `allow`; use `()` in HTTP header |
| Setting only iframe `allow`, ignoring parent header | Iframe remains blocked by ancestor allowlist | Inspect both response headers and each iframe |
| Parent blocks and expecting child to re-enable | Feature stays blocked | Grant at parent only when actually needed |
| Query returns `denied` and concluding user clicked Block | Misdiagnoses root cause | Check Permissions Policy, secure context, and browser settings |
| Seeing `granted` and skipping backend checks | Client can access feature without business authorization | Authorization must always be checked on the server |
| Using `document.featurePolicy` in new code | Depends on legacy, non-standard API | Prefer `document.permissionsPolicy` if supported; otherwise check headers/iframes |
| Assuming all browsers support the same directives | Feature may be ignored or ineffective in other browsers | Check browser support per directive and test in practice |

## 14. Permissions Policy Deployment Checklist

1. **Inventory features:** identify which of camera, microphone, geolocation, fullscreen, autoplay, or other APIs the app and each iframe genuinely need.
2. **Check default allowlists:** consult documentation for each directive; do not infer from other features.
3. **Set explicit policies:** use response headers to define the maximum allowed origins.
4. **Use narrow allowlists:** prefer `self` or specific origins; avoid wildcards unless clearly justified.
5. **Delegate per iframe:** add `allow` only for widgets needing the feature.
6. **Check ancestor chain:** once an ancestor blocks a feature, descendants cannot re-enable it.
7. **Check user permission:** use the Permissions API to reflect `granted`, `denied`, or `prompt` when the descriptor is supported.
8. **Do not infer cause from state:** `denied` does not prove the user clicked Block.
9. **Verify secure context:** camera, microphone, and geolocation generally require HTTPS or an equivalent secure context.
10. **Keep authorization on server:** browser permission is not data/business access authorization.
11. **Feature detect:** check API and directive support in target browsers.
12. **Test iframes:** test same-origin, cross-origin, nested iframes, redirects, and navigation to other origins.
13. **Observe runtime:** check Network headers, Console violations, Permissions API, and feature call outcomes.
14. **Review periodically:** whenever adding iframes or new vendors, review which features that content is delegated.

## 15. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| "Default allowlist is permission the user already granted." | It is the origin policy permitted to use the feature, not user permission. |
| "Default `self` blocks the top-level page too." | The top-level document's origin matches `self` itself, so the feature can still be used. |
| "No `Permissions-Policy` header means all features are granted to all iframes." | Each feature's default allowlist still governs automatic delegation. |
| "Iframe `allow` can override parent header." | Ancestor headers set the upper bound; the iframe only delegates within allowed scope. |
| "`allow geolocation` means the browser will not ask the user." | It only delegates the feature; user/browser permission can still require a prompt. |
| "`Permissions API query` is an API for requesting permission." | `query` only reads state; calling the feature-using API is what can trigger a prompt. |
| "`denied` is always due to user refusal." | Policy, secure context, or browser settings can also produce the `denied` state. |
| "`granted` means the account is authorized to use the data." | Application authorization is a separate layer and must be checked on the server. |
| "Permissions Policy replaces CSP." | Permissions Policy controls features; CSP controls resource sources and behavior. |
| "`document.featurePolicy` is a modern API." | It is a legacy, non-standard/deprecated API; support for the newer introspection API still needs checking. |

## 16. Self-Assessment Questions

**Question 1.** What does a default allowlist determine?

**Suggested Answer:** It determines whether a feature is permitted in a document that does not declare an explicit policy and whether it is automatically delegated to child iframes.

**Question 2.** Does default `self` block a feature in the top-level page?

**Suggested Answer:** No. The top-level page's origin matches `self`; only cross-origin iframes are not granted automatically.

**Question 3.** What value is `allow="geolocation"` equivalent to?

**Suggested Answer:** `allow="geolocation 'src'"`; `src` is the origin of the iframe's URL.

**Question 4.** Why can an iframe not re-enable a feature blocked by the parent header?

**Suggested Answer:** Policies are inherited along the browsing context chain; a child's container policy cannot expand beyond ancestor limits.

**Question 5.** Which states does the Permissions API return?

**Suggested Answer:** `granted`, `denied`, and `prompt`.

**Question 6.** Why does a query returning `denied` not prove the user refused?

**Suggested Answer:** The effective state also accounts for Permissions Policy, secure context, and other browser restrictions.

**Question 7.** How does browser permission differ from application authorization?

**Suggested Answer:** Browser permission allows an origin to use a device/API capability; authorization determines which resources or business actions an account may access and must be checked by the server.

## References

- W3C — [Permissions Policy](https://www.w3.org/TR/permissions-policy/), sections Default Allowlists and Policy Introspection.
- W3C — [Permissions](https://www.w3.org/TR/permissions/).
- MDN — [Permissions Policy guide](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy).
- MDN — [Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy).
- MDN — [Geolocation directive](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/geolocation), [Camera directive](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/camera), [Microphone directive](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/microphone), [Fullscreen directive](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/fullscreen).
- MDN — [Permissions API](https://developer.mozilla.org/en-US/docs/Web/API/Permissions_API), [PermissionStatus.state](https://developer.mozilla.org/en-US/docs/Web/API/PermissionStatus/state).
- MDN — [Geolocation API](https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API).
