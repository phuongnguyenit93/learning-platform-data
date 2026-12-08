# Iframe Permissions — Controlled Delegation of Browser Features

> **Chapter:** Permissions Policy  
> **Goal:** Understand how a parent document grants or restricts browser feature access for iframes; distinguish the `Permissions-Policy` response header from the `allow` attribute; configure origin-based allowlists for same-origin and cross-origin iframes; handle nested iframes, `sandbox`, browser permissions, and user activation; verify delegation of camera, microphone, geolocation, and other features using DevTools.

## 1. What Is Iframe Permission?

A page can embed content from another application using an iframe. Content inside the iframe is a separate document that may need browser features such as camera, microphone, geolocation, fullscreen, or payment.

For example, an online meeting page embeds a widget from a partner:

```html
<iframe
  src="https://meet.partner.example/room"
  title="Meeting room"
></iframe>
```

If the widget needs to open the camera or microphone, the browser must determine whether the document inside the iframe is permitted to use that feature. **Permissions Policy** enables a parent document to restrict features and delegate selected features to child frames via response headers and the iframe's `allow` attribute.

Delegation does not mean the browser automatically grants camera/microphone permissions on behalf of the user. Browser permissions, operating system permissions, and other security conditions still apply.

## 2. Condition Layers Before an iframe Can Use a Feature

An iframe can only use a feature when all relevant layers allow it:

1. The browser supports the API and that feature.
2. The document runs in a secure context if the API requires it.
3. The parent document's Permissions Policy allows the feature to be delegated to the iframe.
4. The iframe's `allow` attribute allows the target origin to use the feature.
5. The child document's own policy does not restrict that feature.
6. The user's browser permission allows access.
7. The OS and hardware allow the browser to use the device if applicable.
8. API-specific requirements such as user activation or page state are satisfied.

For example, a user may have allowed the camera in the browser, yet the iframe still cannot open the camera if the parent page's response sets `camera=()`. Conversely, if both the header and `allow` permit the camera but the user denies permission, the API still fails.

Do not collapse these layers into a single "granted" state. When debugging, identify which layer is blocking.

## 3. What Does Permissions Policy Control?

Permissions Policy is a mechanism by which the browser enforces a document's policy for certain browser features. A policy can:

- Disable a feature completely in the document.
- Allow only same-origin documents to use it.
- Allow one or more specific origins.
- Restrict feature delegation to child iframes.

Example response header locking camera, microphone, and geolocation:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Example allowing only same-origin documents:

```http
Permissions-Policy: camera=(self), microphone=(self), geolocation=(self)
```

The header is sent with the document's response. It serves as the baseline policy for the document and child browsing contexts under inheritance/delegation rules.

The former name of this mechanism was Feature Policy. The `Feature-Policy` header is obsolete; new deployments should use `Permissions-Policy` and test target browsers.

## 4. Response Header and iframe `allow` Have Different Roles

The two mechanisms are commonly used together:

| Mechanism | Where Declared? | Role |
| --- | --- | --- |
| `Permissions-Policy` | Document's HTTP response header | Sets document-level feature boundaries and allowlists, including child frames |
| `allow` | Attribute on the `<iframe>` element | Delegates or narrows features for a specific iframe |
| Browser permission | Browser/user decision | Allows or denies actual usage of sensitive features |

For example, the parent page's header allows camera for itself and one partner origin:

```http
Permissions-Policy: camera=(self "https://meet.partner.example"), microphone=(self "https://meet.partner.example")
```

Corresponding iframe:

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Meeting room"
></iframe>
```

The header allows the partner origin in the parent page's policy; the `allow` attribute delegates those two features to that specific frame. User browser permissions must still allow camera/microphone.

**The `allow` attribute cannot expand permissions beyond an ancestor's policy.** If the parent page's header already sets `camera=()`, the iframe cannot re-enable camera via `allow="camera"`.

## 5. Allowlist Syntax in the `Permissions-Policy` Header

The header uses a list of features and allowlists:

```http
Permissions-Policy: camera=(self "https://meet.partner.example"), geolocation=(), fullscreen=(self)
```

Common forms:

| Syntax | Meaning |
| --- | --- |
| `()` | Allows no origin to use the feature |
| `(self)` | Only the current document's origin |
| `(*)` | Allows all origins within policy scope |
| `(self "https://partner.example")` | Allows same-origin document and listed partner origin |

Origins in an allowlist must be specified accurately, including scheme, host, and port if non-default. Do not use a URL with a path as an origin.

Examples:

- `https://meet.partner.example` differs from `http://meet.partner.example`.
- `https://meet.partner.example:8443` differs from the origin using the default port.
- `https://partner.example.evil.test` is not `https://partner.example`.

Do not reflect client-supplied origins into the header. Configure allowlists from trusted sources and review them when adding partners.

## 6. `allow` Syntax on an iframe

The `allow` attribute sets the policy for a specific iframe:

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Meeting room"
></iframe>
```

Directives are separated by semicolons. The first part is the feature name, and the following part is the allowlist for that feature in the iframe.

For an iframe with a fixed origin, the `'src'` token can be used to restrict the feature to the origin from the iframe's `src` attribute:

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera 'src'; microphone 'src'"
  title="Meeting room"
></iframe>
```

When using `'src'`, remember it refers to the origin of the resource specified by `src` in the container policy context. If the iframe navigates or the application changes the target URL, re-verify the policy and browser behavior.

Do not use `allow="camera *; microphone *"` if the widget only needs one origin. Wildcards widen delegated permissions and make embedded content harder to control.

## 7. Same-Origin and Cross-Origin iframes

### Same-Origin iframes

Parent page and iframe share scheme, host, and port:

```html
<iframe
  src="/tools/camera-preview"
  allow="camera 'src'; microphone 'src'"
  title="Camera preview"
></iframe>
```

The policy can allow only `self` in the header:

```http
Permissions-Policy: camera=(self), microphone=(self)
```

A same-origin iframe remains subject to the parent document's policy and the child document's own policy. Being same-origin does not mean every feature is automatically granted.

### Cross-Origin iframes

For a cross-origin partner, the header must allow the partner origin and the container policy must delegate the feature:

```http
Permissions-Policy: camera=(self "https://meet.partner.example"), microphone=(self "https://meet.partner.example")
```

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Partner meeting room"
></iframe>
```

Only list origins that are genuinely required. Do not allow all subdomains simply because they belong to the same organization or site.

## 8. Feature Default Allowlists

Each Permissions Policy feature has a default allowlist defined by the feature and specification. Some features default to `self` only, some may have a broader scope, and some are disabled by default.

Do not assume every feature shares the same default. Declare explicit policies for sensitive features your application uses:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(), payment=()
```

Then enable only the needed features for the required origins. This approach reduces reliance on browser defaults or specification changes.

When you need to know whether a specific feature supports Permissions Policy and what its default allowlist is, check current browser documentation and test on target browsers.

## 9. Policy Inheritance Across Nested iframes

A page can embed iframe A, and iframe A can in turn embed iframe B. B's permissions are subject to constraints from the ancestor chain and relevant container policies.

Example:

```mermaid
flowchart TD
  T["Top-level: shop.example.com"] -->|"Header allows partner"| A["Iframe A: portal.partner.example"]
  A -->|"allow delegates feature"| B["Iframe B: meet.partner.example"]
  B --> C["getUserMedia()"]
  C --> D{"All policies and browser permissions allow?"}
  D -->|Yes| E["Feature can work"]
  D -->|No| F["Browser denies"]
```

Iframe A being allowed to use the camera does not automatically prove iframe B can use the camera. You must check both the policy A receives from ancestors and how A delegates onward to B.

If an ancestor has blocked a feature, a descendant cannot re-open that permission using its own `allow` attribute. Each level can only preserve or narrow permissions passed down.

When debugging nested iframes, inspect every response header and every `allow` attribute along the entire path, not just the final iframe.

## 10. Permissions Policy Does Not Replace Browser Permissions

Permissions Policy is a restriction set by the document. Browser permission is a browser/user decision.

Examples:

| Header/iframe policy | Browser permission | Outcome |
| --- | --- | --- |
| Allows camera | Granted | API can work if other conditions are met |
| Allows camera | Denied | Browser denies access |
| Blocks camera | Granted | Iframe remains blocked by policy |
| Allows camera | Prompt | API may ask the user to decide per browser behavior |

A response header cannot automatically grant camera, microphone, or geolocation on behalf of the user. A website must also not assume the user consented simply because the iframe was delegated the feature.

Clearly explain why the feature is used and only invoke the API after an appropriate user action.

## 11. Camera and Microphone in iframes

A video conferencing widget may need both camera and microphone. The parent must delegate both features:

```http
Permissions-Policy: camera=(self "https://meet.partner.example"), microphone=(self "https://meet.partner.example")
```

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Meeting"
></iframe>
```

Inside the iframe document:

```js
async function startCall() {
  const stream = await navigator.mediaDevices.getUserMedia({
    video: true,
    audio: true,
  });

  document.querySelector("video").srcObject = stream;
  return stream;
}
```

The application should call `startCall()` after the user clicks "Join with camera and microphone". When leaving the room, stop all tracks:

```js
function stopCall(stream) {
  if (!stream) return;
  for (const track of stream.getTracks()) {
    track.stop();
  }
}
```

If only microphone or camera is needed, request only the needed device. Do not request both by default.

## 12. Geolocation in iframes

Geolocation can be delegated to a partner origin when a feature genuinely requires it:

```http
Permissions-Policy: geolocation=(self "https://map.partner.example")
```

```html
<iframe
  src="https://map.partner.example/nearby"
  allow="geolocation https://map.partner.example"
  title="Nearby places map"
></iframe>
```

Inside the iframe:

```js
navigator.geolocation.getCurrentPosition(
  (position) => {
    renderNearbyPlaces(position.coords.latitude, position.coords.longitude);
  },
  (error) => {
    showLocationError(error.code);
  },
  { timeout: 10000, maximumAge: 30000 },
);
```

Delegation does not automatically grant location permission. The browser still enforces user permissions and secure context requirements. Only delegate geolocation when the product has a clear purpose; do not grant it to ads or widgets that do not need location.

## 13. Fullscreen, Payment, and Other Features

Several other features can be controlled with Permissions Policy, depending on browser support:

| Feature | Use Case Example | Considerations |
| --- | --- | --- |
| `fullscreen` | Video or dashboard in an iframe | Delegate only to widgets needing fullscreen |
| `payment` | Payment flows via Payment Request API | Verify integration and browser support |
| `autoplay` | Auto-playing media | Still depends on autoplay policy and user interaction |
| `clipboard-read` / `clipboard-write` | Copy/paste widget | API has specific conditions and varying support |
| `usb` | WebUSB | Sensitive feature, do not delegate broadly |

Not every browser feature has identical directives or support. Before adding to a header or iframe attribute, check the feature name, syntax, and browser matrix.

Permissions Policy is only one control layer. For example, allowing `fullscreen` does not guarantee every fullscreen call will succeed; the document must still satisfy API-specific requirements.

## 14. Iframe `sandbox` and Permission Delegation

The `sandbox` attribute restricts an iframe's capabilities:

```html
<iframe
  src="https://widget.partner.example/"
  sandbox="allow-scripts"
  allow="camera https://widget.partner.example"
  title="Isolated widget"
></iframe>
```

`sandbox` and Permissions Policy solve two different problems:

- `sandbox` restricts browsing context capabilities such as scripts, forms, popups, navigation, and origin behavior.
- `allow` delegates browser features to the iframe.
- The `Permissions-Policy` header sets limits at the document and ancestor levels.
- Browser permission remains a separate decision.

A sandboxed iframe without `allow-same-origin` typically has an opaque origin. This can affect origin matching, storage, and APIs. Do not add `allow-same-origin` just to work around a camera or geolocation error; evaluate the content's trust boundary first.

If a widget needs sensitive features, design a dedicated origin, minimal sandbox tokens, and explicit policy delegation. Test actual behavior on target browsers.

## 15. When an iframe Navigates or Changes `src`

An iframe's policy is tied to the container and loaded document. When the application changes `src`, redirects, or navigates the frame, the target origin may differ from the initial origin.

Principles:

- Do not use a broad allowlist merely because the iframe might navigate.
- Grant features only to origins that actually need them.
- Verify redirects and final document origins.
- When changing widgets or partners, re-review headers and the `allow` attribute.
- Do not treat an iframe starting at a trusted origin as a guarantee that all documents after navigation are trusted.

For dynamic content, construct iframes from a vetted allowlist and control URL sources at the server/configuration level. Do not take arbitrary origins from query parameters and place them into the `allow` attribute.

## 16. Server Response Header Configuration

### Node.js/Express

Example of a parent page allowing camera/microphone for itself and one partner widget:

```js
app.get("/meeting", (req, res) => {
  res.setHeader(
    "Permissions-Policy",
    'camera=(self "https://meet.partner.example"), microphone=(self "https://meet.partner.example"), geolocation=()'
  );

  res.render("meeting");
});
```

This is an illustrative example. If the application already uses security headers middleware, integrate directives at the centralized configuration source rather than overwriting headers on other routes. Enable only the features needed for specific flows.

### Nginx

Example response header:

```nginx
add_header Permissions-Policy "camera=(self \"https://meet.partner.example\"), microphone=(self \"https://meet.partner.example\"), geolocation=()" always;
```

Check escaping and inheritance configuration according to your Nginx version, server block, and location. Verify final responses behind reverse proxies/CDNs instead of inspecting configuration files alone.

## 17. Complete Example: Parent Page Embedding a Meeting Widget

Parent page response header:

```http
Permissions-Policy: camera=(self "https://meet.partner.example"), microphone=(self "https://meet.partner.example"), geolocation=()
```

HTML:

```html
<iframe
  id="meeting-widget"
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Online meeting widget"
></iframe>
```

Widget calls the API after the user chooses to join:

```js
async function joinMeeting() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: true,
    });

    document.querySelector("#local-preview").srcObject = stream;
    return stream;
  } catch (error) {
    showJoinError(error.name);
    return null;
  }
}
```

For the flow to work, it requires:

1. The parent page is served in a secure context.
2. The parent page's response header allows the widget origin.
3. The `allow` attribute delegates camera/microphone to the iframe.
4. The widget document does not block the feature itself with its own policy.
5. Browser and OS permissions allow device access.
6. The user actively joins and the API meets runtime conditions.

When the meeting ends, the widget stops media tracks and releases resources.

## 18. Security When Delegating to Partners

Allowing an origin to use the camera or microphone is a decision with privacy implications. Before adding a partner to the allowlist:

- Verify the owner and how the origin is operated.
- Identify the exact features needing delegation.
- Check whether the partner embeds additional iframes.
- Evaluate redirect possibilities, user-generated content, and subdomains.
- Send only necessary data to the widget.
- Clearly indicate to users when camera/microphone/location is in use.
- Provide a way to stop the feature and leave the widget.
- Re-review when domains or vendors change.

Do not delegate camera/microphone to all subdomains if only one widget needs it. An allowed origin could change content or be compromised; the broader the permission, the greater the impact.

## 19. Permissions Policy and Browser Permissions in Failure States

When an API fails, the cause may lie across multiple layers:

| Symptom | Layer to Inspect |
| --- | --- |
| Console reports feature disallowed by Permissions Policy | Ancestor header or iframe `allow` |
| API returns `NotAllowedError` | Browser permission, OS permission, policy, or secure context |
| API does not exist | Browser support or context |
| Camera has no device | Hardware/driver/operating system |
| Top-level page works but iframe fails | Delegation or origin allowlist |
| Iframe A works but iframe B fails | Nested policy and `allow` attribute at each level |
| User granted permission but is blocked next time | Permission revoked, policy changed, or OS setting |

Do not draw conclusions from exception names alone. Inspect Console, Network response headers, and browser site settings state.

## 20. Testing iframe Permissions with DevTools

Practice in staging or a lab using origins you control. Use test devices; do not capture another person's camera/microphone data.

### Step 1 — Create Top-Level Document and iframe

Create a parent page at one origin and a widget at another origin. Start without the `allow` attribute, then attempt to call camera/geolocation from the widget to observe default behavior and errors.

### Step 2 — Inspect the Response Header

Open DevTools → Network and select the parent document response. Verify:

- Whether the `Permissions-Policy` header is present.
- Whether the feature is in the allowlist.
- Whether the partner origin is listed accurately.
- Whether there are duplicate headers or different policies at a proxy/CDN.

### Step 3 — Add iframe `allow`

Add:

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Meeting lab"
></iframe>
```

Reload and test the API after a user action. If browser permission has no prior decision, the browser may display a prompt per its policy.

### Step 4 — Test a Blocking Header

Change the response header to:

```http
Permissions-Policy: camera=(), microphone=()
```

Keep the iframe's `allow` attribute unchanged. Verify the iframe still cannot use the feature because the container cannot override ancestor policy.

### Step 5 — Test Nested iframes

Have widget A embed widget B. Delegate camera only to A and test B. Then add appropriate delegation in A and test again. Observe that policy must allow access across the entire chain.

### Step 6 — Test Revoking Browser Permission

Allow camera in site settings, confirm the widget works, then revoke permission. Return to the page and retry; the application must handle the error and not assume permission still exists.

### Step 7 — Test `sandbox`

Try a sandboxed iframe without `allow-same-origin`. Observe the impact on origin/APIs. Do not add broad tokens just to make the test pass; note how the security boundary changes.

## 21. Diagnosing Common Failures

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Top-level can use camera but iframe cannot | Not delegated via header or `allow` | Check both response header and iframe attribute |
| Iframe `allow` includes camera yet still blocked | Ancestor policy sets `camera=()` or origin mismatch | Fix allowlist at the authoritative ancestor level |
| Legitimate partner cannot use feature | Scheme/host/port differs from declared origin | Compare actual origin with allowlist |
| Nested iframe cannot use feature | An intermediate level did not delegate onward | Check policy and `allow` on each iframe |
| User granted camera yet API errors | Permissions Policy, OS, secure context, or device | Check Console, site settings, and OS |
| Iframe blocked after redirect | Final origin is not in allowlist | Check final URL and intentionally scope/adjust origin |
| `sandbox` causes API to behave differently | Opaque origin or sandbox restriction | Evaluate sandbox tokens and trust boundary |
| Header differs between staging and production | Proxy/CDN adds or overwrites header | Check final response in Network |
| Feature unrecognized in header | Browser does not support directive or wrong feature name | Check browser support and standard directive name |

## 22. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Adding `allow` guarantees the iframe can use the camera." | Ancestor policy, browser permission, secure context, OS, and hardware still apply. |
| "The parent page's header can be expanded by the iframe." | An iframe cannot exceed ancestor limits. |
| "Same-site means same-origin." | An origin consists of scheme, host, and port; subdomains can be different origins. |
| "Permissions Policy automatically grants user permission." | It restricts/delegates features; browser permission is a separate decision. |
| "If top-level works, the iframe works too." | The iframe needs proper delegation and is subject to its own policy. |
| "If one iframe is delegated, all nested iframes inside it are too." | Each level is subject to inherited policy and ancestor container policies. |
| "`sandbox` and `allow` do the same thing." | `sandbox` restricts the browsing context; `allow` delegates browser features. |
| "Wildcards can be used to avoid integration errors." | Wildcards expand access to many origins and increase impact if content is compromised. |
| "Every feature name is supported by every browser." | Directives and default allowlists differ by feature/browser. |

## 23. Iframe Permission Delegation Checklist

- Identify features the iframe genuinely needs and the business reason.
- Use the `Permissions-Policy` response header to set document-level allowlists.
- Use the `allow` attribute on the right iframe to delegate specific features.
- Allow exact origins including scheme, host, and port.
- Do not use wildcards or allow all subdomains unless needed.
- Remember that iframe `allow` cannot override any ancestor's policy.
- Check nested iframes and delegation at every level.
- Evaluate the child document's own policy and `sandbox`/opaque origins.
- Separate delegation from browser permissions, OS permissions, and business authorization.
- Request features after explicit user actions and explain the purpose.
- Stop media tracks or clean up resources when the user finishes.
- Check redirects/final origins, response headers behind CDNs/proxies, and browser support.
- Test granted, denied, prompt, revoked permission, and policy-blocked states.
- Re-review allowlists when changing partners, domains, or widget structures.

## 24. Self-Check Questions

1. What problem does iframe permission delegation solve?
2. How do the `Permissions-Policy` response header and iframe `allow` differ?
3. Why can iframe `allow` not override an ancestor's policy?
4. What components make up an origin in an allowlist?
5. Why should camera/microphone not be delegated with a wildcard?
6. Through which levels must nested iframes satisfy policy conditions?
7. How does Permissions Policy differ from browser permissions?
8. Why can the camera be blocked even when browser permission is `granted`?
9. How can `sandbox` affect origins and features inside an iframe?
10. When a partner redirects to a different origin, what must be checked?
11. How do you distinguish a delegation error from a hardware or OS error?
12. What steps should be tested in DevTools before releasing a widget?

**Takeaway:** Iframe permission is the delegation of browser features from a parent document to a child document. The `Permissions-Policy` response header sets limits at the document and ancestor levels; the `allow` attribute grants features to a specific iframe within those limits. Origins must be allowed accurately across the entire nested frame chain. Browser permissions, secure contexts, OS permissions, and API requirements still apply. Delegate minimally, inspect final responses, and test both allow and deny states before release.
