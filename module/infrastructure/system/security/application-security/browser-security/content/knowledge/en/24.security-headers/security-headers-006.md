# Permissions-Policy

> **Chapter:** Security headers  
> **Module:** Application Security — Browser Security (`SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY`)

A web page can use the camera, microphone, geolocation, fullscreen, clipboard, payment APIs, and many other browser capabilities. These features are useful, yet third-party embedded content does not necessarily need access to all of those permissions. **Permissions-Policy** is an HTTP response header that lets a page owner restrict which browser features the document and child frames are permitted to use.

For example, an application that only displays content can disable camera, microphone, and geolocation. An online meeting page can allow camera/microphone on its own origin and delegate those two permissions to the meeting provider's iframe. The browser still enforces user permissions, secure context requirements, and API-specific conditions; the header does not grant device access on its own.

Permissions Policy is a layer for reducing the attack surface and controlling the privileges of embedded content. It does not replace Same-Origin Policy, CORS, CSP, iframe `sandbox`, user authentication, or server-side authorization.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain Permissions Policy and why browser features need to be restricted.
2. Configure the `Permissions-Policy` HTTP header with explicit allowlists.
3. Distinguish header syntax from the iframe `allow` attribute.
4. Understand default allowlists and how policies are inherited across nested frames.
5. Delegate camera, microphone, geolocation, or fullscreen to the right iframe.
6. Distinguish browser policy from user-decided permission prompts.
7. Combine Permissions Policy with CSP, `sandbox`, SOP, and CORS.
8. Deploy the header on a server, verify responses, and troubleshoot compatibility issues.
9. Test allowed/denied features in a lab environment.

## 2. What problem does Permissions Policy solve?

Browsers expose many APIs capable of accessing sensitive hardware, data, or interactions. Examples:

- Camera and microphone can capture audio/video.
- Geolocation can disclose device location.
- Clipboard can read or write data the user copies.
- Screen capture can share screen contents.
- Payment APIs can initiate payment flows.
- USB or device APIs can interact with hardware.
- Fullscreen can alter how content takes over the entire screen.

A page may embed videos, ads, chat widgets, dashboards, or partner applications in iframes. Without restricting features, frames could request access to APIs they do not need. Permissions Policy lets the document owner establish a **per-feature allowlist**, then decide whether to delegate selected features to specific frames.

Example response header:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

This policy denies these three features in the document and child contexts subject to policy inheritance. It does not mean the browser blocks network requests from the page or disables JavaScript generally.

## 3. Permissions Policy is not user permission

There are two separate decision layers:

1. **Permissions Policy:** is the website allowed to use the feature in the current context?
2. **User permission:** has the user granted the origin permission to use the feature?

For the camera to work, both the policy and browser/user permission conditions must allow it. If Permissions Policy denies the camera, the fact that the user previously granted camera permission to the origin will not bypass the policy. Conversely, a policy allowing camera does not mean the user consented to turning on the camera.

APIs like camera, microphone, and geolocation also require a secure context in modern browsers. Browsers may additionally require user activation, display a permission prompt, enforce device-level restrictions, or deny access due to privacy settings.

Therefore, never treat Permissions Policy as proof of user consent. The application must still explain the purpose, request permission at the right time, handle denials gracefully, and provide an option to turn the feature off.

## 4. `Permissions-Policy` HTTP header syntax

The header uses feature names and allowlists. Common forms:

```http
Permissions-Policy: geolocation=(self), camera=(), microphone=(), fullscreen=(self)
```

| Syntax | Meaning |
| --- | --- |
| `feature=()` | No origin is allowed to use the feature under this policy |
| `feature=(self)` | Only the same origin as the policy-applying document is allowed |
| `feature=(self "https://partner.example")` | Allows the same origin and listed origins |
| `feature=*` | Allows all origins within policy scope, subject to feature/browser support |

This uses modern Structured Fields header syntax. `self` in the header is not enclosed in single quotes; origins are enclosed in double quotes. For example, `camera=(self "https://meet.example.com")`.

Do not confuse this syntax with CSP. In CSP, the source keyword is written `'self'`; in the `Permissions-Policy` header, the value is `self` without single quotes. Nor should you confuse it with the iframe `allow` attribute syntax, where keywords such as `'self'`, `'src'`, and `'none'` follow their own attribute syntax.

`Feature-Policy` was the older/experimental header name. For modern deployments, use `Permissions-Policy` and current syntax; if older browsers must be supported, verify compatibility against a browser matrix rather than assuming old and new headers are interchangeable everywhere.

## 5. Meaning of allowlists

Allowlists determine which origins can use a feature under a policy. Key options:

| Allowlist | Meaning | When to use |
| --- | --- | --- |
| `()` | No origin permitted | Feature is unused by the application |
| `(self)` | Current origin only | App uses the feature itself without broad delegation |
| `(self "https://widget.example")` | Current origin and one specific origin | Approved partner widget |
| `*` | All origins | Consider only when the feature truly needs every origin; usually too broad |

An origin is the tuple of scheme, host, and port. `https://meet.example.com` differs from `http://meet.example.com`, `https://meet.example.com:8443`, and `https://sub.meet.example.com`. List exact origins rather than using wildcards just to avoid managing the list.

If a feature is omitted, the browser applies the **default allowlist** defined for that feature. Defaults can differ: some features default to `self`, some allow more broadly, and some are disabled. Do not assume all features share equally safe defaults; check each feature's default allowlist and explicitly declare sensitive capabilities.

## 6. Features commonly worth reviewing

Feature names in the header are typically standardized lowercase hyphenated strings. Support lists evolve across browsers and versions.

| Feature | Controlled capability | Why evaluate it |
| --- | --- | --- |
| `camera` | Camera access | Captures video/images |
| `microphone` | Microphone access | Captures audio |
| `geolocation` | Location access | Sensitive location data |
| `display-capture` | Screen sharing | Can expose screen contents |
| `fullscreen` | Transitioning content to fullscreen | Affects how users perceive UI |
| `autoplay` | Automatic media playback | Experience and media control |
| `clipboard-read` | Reading clipboard | Can access copied user data |
| `clipboard-write` | Writing clipboard | Can alter content a user intends to paste |
| `payment` | Payment API | Tied to payment flows |
| `usb` | WebUSB | Accesses supported USB devices |
| `serial` | Web Serial | Communicates with serial devices |
| `bluetooth` | Web Bluetooth | Discovers/connects Bluetooth devices |
| `accelerometer`, `gyroscope`, `magnetometer` | Sensor APIs | Motion and environmental sensor data |
| `publickey-credentials-get` | WebAuthn credential retrieval per feature policy | Affects authentication flows inside frames |
| `screen-wake-lock` | Prevents device sleep via API | Permission to keep screen awake |
| `web-share` | Shares via device system dialog | Transfers data to other apps |

Not all browsers support every feature; names and behaviors can change with specifications. Verify features needed on target browsers, and avoid adding features to the policy if the application has no real need for them.

## 7. Example: denying unused features

An internal application that only renders dashboards and does not need camera, microphone, geolocation, USB, or payment APIs can start with:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(), usb=(), payment=()
```

This configuration denies the listed features. It helps prevent a dependency or frame from unexpectedly invoking them. However, it is not an exhaustive allowlist for the entire browser; identify which features the app actually uses and check default allowlists for the rest.

If the page needs geolocation on its own origin:

```http
Permissions-Policy: geolocation=(self), camera=(), microphone=()
```

Same-origin documents can then request geolocation, though secure context and user permission are still required. Cross-origin frames do not automatically gain geolocation just because the parent is allowed.

## 8. The iframe `allow` attribute

Response headers set restrictions for the document; the `allow` attribute on an `<iframe>` delegates features to a specific frame within the parent's policy bounds.

Example:

```html
<iframe
  src="https://meet.example.com/room"
  allow="camera 'src'; microphone 'src'; fullscreen 'src'"
  title="Online meeting room"></iframe>
```

Here, `'src'` is an iframe attribute keyword representing the origin of the iframe's `src` URL for the corresponding feature. The parent delegates camera, microphone, and fullscreen solely to that frame rather than to all frames on the page.

Keywords inside iframe `allow` follow a different syntax from the HTTP header:

```html
<iframe allow="geolocation 'self'; camera 'none'"></iframe>
```

In the `allow` attribute, special keywords are generally written in single quotes. In the HTTP header, the equivalent form uses `geolocation=(self); camera=()`.

Do not use `allow` as a substitute for the parent's header. If the response header has already denied a feature, the `allow` attribute cannot re-enable it.

## 9. Policy inheritance across nested frames

A child frame's policy is constrained by the parent document's policy and the container policy set on the iframe. The child document's own response header can further restrict features within that child document. A deeply nested frame cannot re-grant a feature denied by any ancestor.

Example:

```http
Permissions-Policy: camera=(self "https://meet.example.com")
```

The parent permits camera for itself and the meeting origin. Yet for the meeting frame to actually receive permission, the parent must still delegate it on the iframe:

```html
<iframe
  src="https://meet.example.com/room"
  allow="camera 'src'"
  title="Meeting"></iframe>
```

If `meet.example.com` subsequently embeds another frame, camera permission does not propagate infinitely. The intermediate frame's policy and the next container's `allow` attribute continue gating delegation. Inspect each step in the ancestor chain.

## 10. Full example: delegating camera and microphone to a meeting provider

Suppose `https://app.example.com` embeds the meeting service `https://meet.example.com`. The app wants to block other widgets from accessing the camera/microphone.

Parent page response header:

```http
Permissions-Policy: camera=(self "https://meet.example.com"), microphone=(self "https://meet.example.com"), geolocation=(), usb=()
```

Iframe:

```html
<iframe
  src="https://meet.example.com/room/123"
  allow="camera 'src'; microphone 'src'; fullscreen 'src'"
  referrerpolicy="strict-origin-when-cross-origin"
  title="Partner meeting"></iframe>
```

The response from `meet.example.com` can further restrict features per its own needs. The browser still requires the user to grant camera/microphone permission; if the user denies it, the API fails even though the policy permits it.

If the app only needs camera/microphone inside the meeting frame, you can omit `self` from the parent header so the parent itself cannot use those two features. Choose an allowlist matching your real architecture.

## 11. `src` and delegated origins

In the `allow` attribute, the `'src'` keyword binds the feature to the origin of the iframe's `src` URL. This is convenient when the frame has a stable URL and you want to grant access to that service specifically.

If using an explicit origin instead of `'src'`, ensure it matches the frame's actual origin:

```html
<iframe
  src="https://meet.example.com/room"
  allow="camera https://meet.example.com; microphone https://meet.example.com"
  title="Meeting"></iframe>
```

Redirects or destination URL changes can cause the actual origin to differ from expectations. Never automatically delegate to an uncontrolled redirect URL. Verify the final endpoint and restrict origins in both the parent header and the iframe container.

## 12. Permissions Policy and permission prompts

Example JavaScript using geolocation:

```js
navigator.geolocation.getCurrentPosition(
  ({ coords }) => {
    console.log(coords.latitude, coords.longitude);
  },
  (error) => {
    console.error("Failed to retrieve location", error.code, error.message);
  }
);
```

The call can fail for several reasons:

- The document is not in a secure context.
- Permissions Policy denies geolocation in the current context.
- The user denied or has not granted permission.
- The browser or OS does not support or has disabled location services.
- Request timed out or device could not determine position.

The application must handle errors cleanly and avoid nagging with repeated prompts. Never infer that `Permissions-Policy` allowing a feature guarantees the API will succeed.

For camera/microphone, `navigator.mediaDevices.getUserMedia()` is similarly subject to policy, secure context, and user permission. For clipboard, fullscreen, or payment, user activation and API-specific rules may also apply.

## 13. Distinguishing Permissions Policy from other mechanisms

| Mechanism | Question it answers | Example |
| --- | --- | --- |
| Permissions Policy | May this document/frame use this browser feature? | `camera=()` |
| CSP `frame-src` | Which sources may the parent page load in an iframe? | `frame-src https://meet.example.com` |
| CSP `frame-ancestors` | Which origins may embed the current page? | `frame-ancestors 'self'` |
| iframe `sandbox` | May the frame run scripts, submit forms, open popups, or navigate? | `sandbox="allow-scripts"` |
| SOP | May a script access DOM/data of another origin? | Blocks cross-origin `contentDocument` access |
| CORS | May JavaScript read a cross-origin response? | `Access-Control-Allow-Origin` |
| User permission | Did the user grant access to the feature? | Allowing camera in browser prompt |
| Server authorization | Is the user authorized to perform the action/access data? | Checking permissions on the API |

These layers complement one another. Permissions Policy does not prevent loading an iframe; CSP `frame-src` restricts frame sources. `sandbox` restricts many frame capabilities but does not replace feature allowlists. CORS is not a mechanism for delegating camera or geolocation.

## 14. Deploying the header on the server

Permissions Policy is delivered via an HTTP response header. Do not use `<meta http-equiv="Permissions-Policy">` as a substitute.

Express example:

```js
app.use((req, res, next) => {
  res.setHeader(
    "Permissions-Policy",
    "camera=(), microphone=(), geolocation=(), usb=(), payment=()"
  );
  next();
});
```

Nginx example:

```nginx
add_header Permissions-Policy "camera=(), microphone=(), geolocation=(), usb=(), payment=()" always;
```

This is an illustrative policy for apps that do not need the listed features. If a route needs camera or geolocation, craft a route-appropriate policy and test the response. `always` adds the header across additional response status codes per Nginx behavior; confirm no other `location` block overwrites or drops the header.

Place the header at the layer controlling final HTML responses: application, reverse proxy, or CDN. Check Network to verify the header actually arrives on document responses, not just in config files.

## 15. Default features and explicit policies

Each feature has its own default allowlist in the Permissions Policy specification. When a feature is undeclared, the browser applies that default. Because defaults can be `self`, `*`, or `none`, omitting a directive can result in broader permissions than the development team expects.

Guidelines:

- For sensitive features, explicitly set `()` if the app does not need them.
- If only the main app needs a feature, use `(self)`.
- If delegation is needed, list exact origins and configure iframe `allow` accordingly.
- Avoid `*` unless the product has a genuine requirement for every origin.
- Track new browser-supported features and update policies according to your threat model.

Do not copy a long feature list from another application without understanding each entry. Some features may lack browser support or have changed names/status; headers do not replace testing.

## 16. Multiple frames and third-party widgets

A page may embed multiple widgets with differing needs:

| Frame | Requirement | Delegation approach |
| --- | --- | --- |
| Public video | Autoplay or fullscreen depending on UX | Delegate only required features to the video origin |
| Map | Geolocation may be unnecessary for a static map | Do not grant geolocation by default |
| Meeting widget | Camera, microphone, fullscreen | Permit only the meeting provider's origin |
| Support chat | Usually does not need camera/microphone | Deny unrelated features |
| Advertisements | Usually need no device features | Use minimal allowlist or deny |

Do not wrap every widget in a generic iframe carrying `allow="camera; microphone; geolocation; ..."`. Configure by content type and exact origin. If widgets load dynamically, the origin-to-feature mapping must come from trusted code/config; never take an origin from user input and concatenate it into the policy.

## 17. Interaction with iframe sandbox

`sandbox` and Permissions Policy address two different dimensions:

- `sandbox` restricts capabilities of the document inside the frame, such as scripts, forms, popups, downloads, top-level navigation, and origin behavior.
- Permissions Policy restricts specific browser features such as camera, microphone, geolocation, fullscreen, or clipboard.

Example:

```html
<iframe
  src="https://widget.example.net/embed"
  sandbox="allow-scripts"
  allow="fullscreen 'src'"
  title="Content viewer widget"></iframe>
```

The frame can run scripts and request fullscreen per policy, while remaining subject to all other `sandbox` restrictions. If `sandbox` makes the origin opaque or blocks a needed behavior, do not automatically add `allow-same-origin` or other tokens. Re-evaluate trust level, origin, and actual feature needs.

A feature denied by either `sandbox` or Permissions Policy cannot be reopened simply by loosening the other layer. Inspect both policies when debugging.

## 18. Limitations and things not to assume

Permissions Policy has clear boundaries to keep in mind:

- Not every browser supports the same feature list or latest syntax.
- The header does not grant user permission and does not bypass secure context checks.
- Policies do not govern every web API; only standardized and implemented features are covered.
- Policies do not replace server-side authorization or API permission checks.
- Policies do not stop frames from making normal network requests.
- Policies do not replace CSP, SOP, CORS, or anti-clickjacking.
- A feature allowed in the parent does not automatically mean every child can use it; delegation and inheritance still apply.
- A missing permission prompt could be due to policy, browser settings, user choice, or other API conditions.

Verify across real browsers and versions. Do not rely on a single browser if the product supports multiple platforms.

## 19. Verification and troubleshooting

### 19.1 Verifying response headers

In DevTools → Network:

1. Select the top-level document response.
2. Locate `Permissions-Policy` in Response Headers.
3. Verify the header matches the expected route, environment, and origin.
4. Select the iframe request and confirm its final URL/origin after redirects.
5. Inspect the iframe's `allow` attribute in Elements.
6. Check Console for messages stating a feature was blocked by Permissions Policy.

If headers are added at a proxy/CDN, verify the final response after all intermediate layers. Config in source code does not guarantee the header reaches the browser.

### 19.2 Checking features in code

Feature detection indicates an API exists, not that policy allows it:

```js
const hasGeolocationApi = "geolocation" in navigator;
console.log({ hasGeolocationApi });
```

Even when the API exists, calls can still be rejected by policy or user permission. Run real browser tests and handle API errors. Some browsers expose policy inspection APIs, but naming and support vary; never rely on non-standard inspection APIs instead of behavioral tests.

### 19.3 Diagnosing causes

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| Camera won't open | Header denies, iframe lacks delegation, user denied, not secure context | Check response, `allow`, Console, and browser permissions |
| Works in parent, fails in iframe | Header allows `self` but not delegated via iframe `allow` | Check child origin and container policy |
| Iframe has `allow` yet still blocked | Parent header denies or ancestor policy restricts | Inspect full ancestor chain and response headers |
| Feature works on browser A but not B | Differences in feature support / default allowlist | Check browser/version and feature support |
| Geolocation shows no prompt | Policy blocks, user already denied, insecure context, or browser setting | Check Console, permission state, and API error |
| Header configured properly but absent in browser | Proxy/CDN/location block overwrites or omits header | Check final Network response |

## 20. Phased rollout

A practical rollout workflow:

1. **Inventory:** list browser features actually used by the app and each iframe.
2. **Owner:** identify the module/vendor responsible for each feature.
3. **Baseline:** check default allowlists and browser matrix.
4. **Policy:** deny unused features; allow `self` or specific origins only when needed.
5. **Delegation:** configure `allow` individually per iframe.
6. **Test:** test permission prompts, API success/failure, nested frames, and user denial.
7. **Rollout:** deploy headers per route/environment, monitoring errors and user feedback.
8. **Review:** periodically audit delegated origins and revoke access when integrations end.

Do not open `*` or grant all features to every iframe as a quick fix. Identify which feature is blocked, which frame needs it, and which origin owns that frame.

## 21. Hands-on verification in a lab environment

Use only local pages or test domains you control. Use lab devices and mock data; never request other people's camera/microphone or location.

### Lab A — Denying geolocation

1. Create a lab HTTPS page with a button calling `navigator.geolocation.getCurrentPosition`.
2. Send response header `Permissions-Policy: geolocation=()`.
3. Reload and click the button.
4. Observe Console and the error callback.
5. Change the policy to `geolocation=(self)` and retry with browser permission granted in the lab environment.

**Expected:** `()` denies the feature by policy; `(self)` lets the current origin request the feature, still subject to user permission and secure context.

### Lab B — Parent delegating camera to an iframe

1. Serve parent and child on two distinct lab origins.
2. Set parent header `camera=(self "https://child.lab.example.test")`.
3. Embed child with `allow="camera 'src'"`.
4. Inside child, call `navigator.mediaDevices.getUserMedia({ video: true })` with a lab camera.
5. Remove the `allow` attribute and reload to compare.

**Expected:** The feature only works when the parent policy allows it, the container delegates properly, and the user grants permission. Do not use a real camera if unnecessary; observing policy errors in the test browser is sufficient.

### Lab C — Denied header cannot be reopened by iframe

Set parent header `camera=()` and add `allow="camera 'src'"` to the iframe.

**Expected:** The `allow` attribute cannot relax a policy denied by the parent. Record the Console message.

### Lab D — Nested iframes

Create parent → child → grandchild. Delegate a feature to child, but do not delegate from child to grandchild. Observe the API in each frame.

**Expected:** Permissions do not propagate automatically across all levels; each container/ancestor policy must allow delegation.

### Lab E — Separating policy from user permission

Allow geolocation in the policy, then deny permission in the browser. Call the API and observe the error. Then grant permission again in the lab and retry.

**Expected:** Permissions Policy permits the feature but does not replace user choice. The API succeeds only when all other conditions are also met.

## 22. Common configuration mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Using CSP `'self'` syntax in Permissions Policy header | Header may fail to parse as intended | Use `self` in `feature=(self)` |
| Confusing header syntax with iframe `allow` | Delegation fails to work | Header uses `camera=(self)`; iframe uses `allow="camera 'src'"` |
| Configuring only the parent header | Frame needing access stays blocked | Delegate via `allow` on the specific iframe |
| Adding `allow` when parent sets `camera=()` | Permission is not reopened | Update parent policy per real needs and threat model |
| Using `*` for every feature | Grants overly broad access to frames | Use `()`/`(self)` and explicit origin allowlists |
| Assuming allowed policy means user consented | API can still be rejected | Handle permission prompts and API errors |
| Confusing Permissions Policy with CORS | CORS does not delegate camera/geolocation | Configure the right mechanism for the right feature |
| Thinking `frame-src` controls iframe features | `frame-src` only restricts frame loading sources | Use Permissions Policy and `allow` |
| Assuming default allowlist is always `self` | Some features have different defaults | Check each feature and declare explicitly |
| Ignoring browser support | Policy behavior may vary across browsers | Maintain a browser matrix and run real tests |
| Inspecting only server config | Proxy/CDN may modify responses | Inspect final headers in Network |

## 23. Permissions Policy review checklist

- [ ] Browser features genuinely needed by the app and iframes are listed.
- [ ] Unused sensitive features are set to `()` where appropriate.
- [ ] App-only features are restricted with `(self)`.
- [ ] Third-party origins are explicitly allowlisted, including scheme/host/port.
- [ ] `*` is avoided unless there is an explicit business justification.
- [ ] Default allowlists for undeclared features have been checked.
- [ ] Header is delivered via HTTP response, not via `<meta>` tags.
- [ ] The `allow` attribute delegates only necessary features to specific iframes.
- [ ] Header syntax and iframe `allow` syntax are properly distinguished.
- [ ] Nested iframes and policy inheritance have been tested.
- [ ] User permission, secure context, and user activation are handled separately.
- [ ] Permissions Policy is distinguished from CSP, `sandbox`, SOP, and CORS.
- [ ] Policy is not treated as a replacement for server-side authorization.
- [ ] Final responses behind proxy/CDN and on target browsers are verified.
- [ ] Tests cover allowed, denied, and user-denial states.
- [ ] Delegated origins are reviewed and revoked when no longer needed.

## 24. Self-check questions

1. What does Permissions Policy control and how does it differ from permission prompts?
2. How do `camera=()` and `camera=(self)` differ?
3. Why must each feature's default allowlist be checked?
4. How does `self` syntax in the HTTP header differ from `'self'` in iframe `allow`?
5. How does the iframe `allow` attribute delegate permissions?
6. Why can't `allow` reopen a feature denied by the parent's policy?
7. When should `'src'` be used in an iframe's `allow` attribute?
8. How does Permissions Policy differ from CSP `frame-src` and `frame-ancestors`?
9. Why can an API exist while calls to it are still rejected by policy or user permission?
10. What should you check when a feature works in the parent but fails inside an iframe?

## 25. Takeaways

Permissions Policy restricts which browser features a document and child frames are allowed to use. The HTTP header sets per-feature allowlists: `()` to deny, `(self)` to restrict to the same origin, and explicit origin lists for controlled delegation. The `allow` attribute on an iframe further restricts/delegates features for that frame; it cannot reopen permissions denied by a parent policy.

An allowed policy does not imply the user granted permission. Secure context, permission prompts, user activation, and API-specific requirements still apply. Grant the right features to the right origins, check every iframe level, and combine Permissions Policy with CSP, `sandbox`, SOP, CORS, and server-side authorization. **The goal is to reduce the browser capabilities each document can access down to strictly what it actually needs.**
