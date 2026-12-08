# Feature Delegation

> **Chapter:** Permissions Policy  
> **Module:** Application Security — Browser Security (SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY)

A web page may embed videos, maps, meeting widgets, or partner applications inside an iframe. Some widgets need browser features such as camera, microphone, geolocation, fullscreen, or clipboard. Being able to load an iframe does not mean that frame is automatically allowed to use every feature; the browser needs to know whether the parent page allows and delegates that permission to the frame.

**Feature delegation** is the process by which a document allows a child browsing context to use a browser feature within a controlled scope. For iframes, this permission is typically determined across multiple layers: `Permissions-Policy` on the parent page's response, the `allow` attribute on the iframe, and the child document's policy. Once an ancestor has denied a feature, a deeper frame cannot re-enable it by adding a broader `allow`.

Feature delegation is not granting device permission on behalf of the user. The browser still enforces secure contexts, permission prompts, user activation, and API-specific requirements. The goal is to limit which frames can request a feature, and then let the browser and user decide actual usage rights.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain feature delegation between a parent document and an iframe.
2. Distinguish the `Permissions-Policy` response header from the iframe `allow` attribute.
3. Configure accurate allowlists for embedded origins.
4. Describe how policies are inherited across nested iframes.
5. Understand the role of the `src` keyword in iframe `allow`.
6. Configure dynamic iframes safely before loading content.
7. Distinguish feature delegation from user permissions, `sandbox`, CSP, and SOP.
8. Diagnose cases where an API is blocked at the parent or child frame.
9. Design and test safe feature delegation flows.

## 2. Why Is Feature Delegation Needed?

Suppose an application at `app.example.com` embeds a meeting service at `meet.example.net`. The meeting service needs camera and microphone, yet the application also embeds ads, chat widgets, and dashboards from various other providers. If broad permissions are granted to every frame, unrelated content can request to use sensitive features.

Feature delegation lets the application scope permissions per frame:

- The main page can use the camera if the product needs it.
- The meeting frame is granted camera and microphone.
- The chat widget only receives APIs needed for chat.
- The ad frame is granted neither camera, microphone, nor geolocation.

This applies the principle of least privilege to browser features. When an integration changes providers or origins, the allowlist must also be reviewed.

## 3. Three Decision Layers in an iframe

For a cross-origin iframe, three layers must be examined:

| Layer | Where Configured | Role |
| --- | --- | --- |
| Parent policy | `Permissions-Policy` HTTP response header of the parent page | Determines whether the parent can use the feature and which child origins it can allow |
| Container policy | `allow` attribute on the `iframe` element | Delegates features to the specific embedded browsing context |
| Child policy | `Permissions-Policy` HTTP response header of the child document | Can further restrict features within the child and child contexts it creates |

These layers interact with inherited policy. The `allow` attribute cannot re-open a feature that an ancestor policy denied. The child's header also cannot elevate permissions beyond the limit inherited from the parent.

For example, if the parent response sets `camera=()`, adding `allow='camera'` on the iframe does not re-grant camera access. If the parent allows `meet.example.net` and the iframe delegates `camera` to the origin of `src`, the child must still satisfy its own policy, secure context, and user permission.

## 4. Delegation Flow from Parent to Child

Example of an application at `https://app.example.com` embedding `https://meet.example.net`:

~~~http
Permissions-Policy: camera=("https://meet.example.net"), microphone=("https://meet.example.net"), geolocation=()
~~~

On the iframe:

~~~html
<iframe
  src="https://meet.example.net/room/123"
  allow="camera 'src'; microphone 'src'; fullscreen 'src'"
  title="Partner meeting room"></iframe>
~~~

The parent response allows the meeting origin to use camera and microphone. The `allow` attribute on the iframe delegates those two features to the frame whose origin comes from `src`; `fullscreen` is also delegated in the example. Geolocation is denied at the parent.

If the parent does not need to use camera/microphone itself, there is no need to add `self` to the allowlist. If the main application also needs the camera, `self` can be added:

~~~http
Permissions-Policy: camera=(self "https://meet.example.net"), microphone=(self "https://meet.example.net")
~~~

Use exact origins consisting of scheme, host, and port. `http://meet.example.net`, `https://meet.example.net`, and `https://meet.example.net:8443` are different origins.

## 5. Header Syntax and iframe `allow` Syntax Differ

This is a common source of misconfiguration. The HTTP response header uses Structured Fields syntax for Permissions Policy:

~~~http
Permissions-Policy: camera=(self "https://meet.example.net"), microphone=(), fullscreen=(self)
~~~

The iframe `allow` attribute uses its own syntax:

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera 'src'; microphone 'none'; fullscreen 'src'"
  title="Meeting room"></iframe>
~~~

| Meaning | HTTP header | iframe allow |
| --- | --- | --- |
| Same origin as document applying policy | self | 'self' |
| Origin of the iframe's `src` URL | No equivalent keyword | 'src' |
| Allow no origin | () | 'none' |
| All origins | * | * |
| Specific origin | "https://meet.example.net" | https://meet.example.net |

In the header, `self` is an unquoted token and origins are placed in double quotes. In iframe `allow`, special keywords such as `'self'`, `'src'`, and `'none'` are placed in single quotes. Do not copy syntax verbatim from the header into the HTML attribute.

## 6. The `src` Keyword in iframe `allow`

The `src` keyword binds the allowlist to the origin of the URL specified in the iframe's `src` attribute. This is usually the easiest option to manage when an iframe always loads a widget from a known origin.

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera 'src'; microphone 'src'"
  title="Meeting widget"></iframe>
~~~

When using `src`, you do not have to repeat the full origin in every directive of the attribute. However, the parent's response header still needs to allow the corresponding child origin. `src` in iframe `allow` cannot override the parent's allowlist.

If the iframe can navigate or redirect to another origin, inspect the document's actual origin after navigation and test behavior in target browsers. Do not let a user-controlled URL decide which frame receives a feature.

## 7. Delegating to a Specific Origin

Specific origins can be declared in iframe `allow`:

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera https://meet.example.net; microphone https://meet.example.net"
  title="Meeting widget"></iframe>
~~~

This approach is useful when it is important to display the granted origin explicitly. It also requires updating the attribute if the service origin changes.

Do not use wildcards if only one partner needs permission. A broad wildcard can allow unrelated frames to use the feature as well, depending on that feature's policy and default allowlist. Prefer specific origins with clear owners and business justification.

## 8. The Parent's Policy Is the Upper Bound

Suppose the parent response sends:

~~~http
Permissions-Policy: camera=(self), microphone=()
~~~

Then the HTML embeds:

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera 'src'; microphone 'src'"
  title="Meeting widget"></iframe>
~~~

Camera is still not delegated to `meet.example.net` because the parent header only allows `self`. Microphone is denied to all origins. The `allow` attribute can further restrict or select frames receiving features within the parent policy's scope; it cannot expand an allowlist already limited by the parent.

When camera needs to be delegated to a partner, the parent must declare that origin:

~~~http
Permissions-Policy: camera=(self "https://meet.example.net"), microphone=()
~~~

and the iframe must delegate camera:

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera 'src'"
  title="Meeting widget"></iframe>
~~~

## 9. The Child's Policy Can Further Restrict

A child document can send a `Permissions-Policy` response header for itself. That header can narrow which features are allowed in the child and any child contexts the child creates.

Example response from `meet.example.net`:

~~~http
Permissions-Policy: camera=(self), microphone=(self), geolocation=(), usb=()
~~~

In this case, the meeting document is permitted to use camera/microphone for its own origin, while geolocation and USB are denied. If the child does not need to delegate camera to grandchild frames, do not grant it on inner iframes.

A child's header cannot restore a feature denied by the parent. If the parent did not delegate camera, the child response cannot re-enable camera on its own by declaring `camera=(self)`.

## 10. Delegation Across Nested iframes

An application can have a chain of parent → widget → sub-widget. Each embedding boundary must be reviewed individually:

~~~text
app.example.com
  |
  | parent policy allows meet.example.net
  | iframe allow delegates camera
  v
meet.example.net
  |
  | meet's policy allows camera in needed context
  | iframe allow delegates onward to media.example.org
  v
media.example.org
~~~

A child frame can only continue delegating a feature if the feature remains allowed in its own effective policy. The immediate parent must configure `allow` on the grandchild iframe, and the intermediate parent document's policy must permit that delegation. If an ancestor has blocked the feature, deeper frames cannot re-enable it on their own.

Do not assume that granting camera to a meeting frame means every frame the vendor subsequently embeds can also use the camera. Test the entire frame tree, especially when widgets load iframes from other domains.

## 11. Default Allowlists and Delegation

Each Permissions Policy feature has its own default allowlist. Depending on the feature, the default may restrict to `self`, allow more broadly, or deny. When a feature is omitted, the browser uses the default allowlist defined for that feature.

This affects delegation:

- If the default allowlist does not permit cross-origin frames, adding only iframe `allow` may not be enough.
- The parent header may need to declare the specific partner origin.
- If the parent already denied the feature, iframe `allow` cannot re-open it.
- A feature unsupported by the browser will not become available merely because the header includes that feature name.

Do not assume all features share the same default. Check the feature's default allowlist on target browsers and explicitly declare sensitive permissions.

## 12. Feature Delegation Is Not User Permission

For the camera to work inside an iframe, it typically requires simultaneously:

1. Parent policy allows the frame's origin.
2. Iframe `allow` delegates `camera` to the frame.
3. Child policy does not deny `camera`.
4. Document meets secure context and API requirements.
5. Browser allows the user to grant permission and the user accepts.

If one condition is not met, the API may fail. The header does not turn on the camera automatically and does not replace the permission prompt. A previously granted user permission also cannot bypass a `Permissions-Policy` blocking the feature.

Example in the child:

~~~js
async function startCamera() {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false
    });

    document.querySelector('video').srcObject = stream;
  } catch (error) {
    console.error('Cannot open camera:', error.name);
  }
}
~~~

The application should display an appropriate status if the feature is blocked, no device exists, the user denies, or the browser does not support it. Do not repeatedly prompt or mislead users into thinking policy allowance equals their consent.

## 13. Example: Delegating Geolocation to an iframe

Suppose a map application needs the user's location inside the `maps.example.net` frame. Parent response:

~~~http
Permissions-Policy: geolocation=("https://maps.example.net"), camera=(), microphone=()
~~~

HTML:

~~~html
<iframe
  src="https://maps.example.net/nearby"
  allow="geolocation 'src'"
  title="Map around you"></iframe>
~~~

The child calls the Geolocation API after the user explicitly chooses the find-location action:

~~~js
navigator.geolocation.getCurrentPosition(
  ({ coords }) => showNearbyPlaces(coords.latitude, coords.longitude),
  (error) => showLocationError(error.code)
);
~~~

The parent delegates geolocation only to `maps.example.net`. Other iframes do not receive that permission via this policy. The browser still enforces user permissions and secure context requirements.

## 14. Example: Delegating Fullscreen

A video player or presentation tool might need fullscreen:

~~~http
Permissions-Policy: fullscreen=(self "https://video.example.net")
~~~

~~~html
<iframe
  src="https://video.example.net/player"
  allow="fullscreen 'src'"
  title="Video"></iframe>
~~~

Fullscreen typically also depends on user activation and API/browser rules. Delegation only lets the frame request the feature under policy; it does not automatically force content into fullscreen when the page loads.

If only the video player needs fullscreen, do not grant that same permission to every iframe on the page.

## 15. Creating Dynamic iframes Safely

Some applications create an iframe after a user opens a widget. Select origins from trusted configuration, set `allow` before loading content, and never accept arbitrary URLs from query strings or forms.

~~~js
const widgetConfig = {
  origin: 'https://meet.example.net',
  path: '/room/demo',
  allow: "camera 'src'; microphone 'src'; fullscreen 'src'"
};

const frame = document.createElement('iframe');
frame.title = 'Meeting widget';
frame.allow = widgetConfig.allow;
frame.referrerPolicy = 'strict-origin-when-cross-origin';
frame.src = new URL(widgetConfig.path, widgetConfig.origin).href;

document.querySelector('#widget-container').append(frame);
~~~

In the example, origin and path come from application-managed configuration. In production, validate host/path against an allowlist and do not let users supply arbitrary URLs into a frame holding camera/microphone permissions.

Setting attributes before appending keeps the container policy clear before the frame begins loading. If `src` or `allow` is changed afterward, verify the new navigation and effective policy in the browser.

## 16. Redirects and Origin Changes

Feature delegation is tied to the browsing context and the origin of the loaded document. An iframe can start from a trusted URL and then redirect to another origin. Do not assume the final origin remains the initial origin.

When a frame navigates:

- The browser re-evaluates policy rules for the new document.
- The new origin must be within the allowed scope of parent/container policies.
- The new document's response policy can further restrict features.
- Do not send sensitive data to a frame simply because its initial URL was allowlisted.

Minimize unnecessary redirects across unrelated origins. If a vendor uses multiple origins for login, media, or processing, identify explicitly which origin needs which feature and grant permissions only on the right frame.

## 17. Iframe `srcdoc` and `about:blank`

Iframes using `srcdoc` or `about:blank` can have special origin relationships with the document that created them. Do not use these URLs as a way to bypass allowlists or embed untrusted HTML with broad permissions.

If `srcdoc` content needs to use a feature, identify the frame's exact origin/context and effective policy. For untrusted HTML, prefer strict sandboxing and do not delegate sensitive browser features. If a widget needs camera or geolocation permission, use a dedicated operated and controlled origin rather than embedding arbitrary HTML into `srcdoc`.

## 18. Permissions Policy and iframe `sandbox`

`sandbox` and feature delegation control two different sets of capabilities:

| Mechanism | Controls |
| --- | --- |
| iframe sandbox | Scripts, forms, popups, downloads, top-level navigation, and origin behavior |
| Permissions Policy/iframe allow | Browser features such as camera, microphone, geolocation, fullscreen, and clipboard |

Example:

~~~html
<iframe
  src="https://widget.example.net/embed"
  sandbox="allow-scripts"
  allow="fullscreen 'src'"
  title="Content viewer widget"></iframe>
~~~

The frame is allowed to run scripts and can request fullscreen per policy, yet remains subject to the other sandbox restrictions. Allowing fullscreen does not automatically grant `allow-scripts`; allowing `allow-scripts` also does not automatically grant camera.

Do not add `allow-same-origin` or other sandbox tokens just to fix a blocked feature. Identify which policy layer is denying and change only that layer when there is a clear reason.

## 19. Permissions Policy and CSP

CSP has directives related to framing:

| Directive | Question |
| --- | --- |
| frame-src | From which sources may the parent page load iframes? |
| frame-ancestors | By which origins may the current page be embedded? |
| Permissions-Policy | Which browser features may the frame use? |

Example of a parent loading only a partner widget origin and delegating camera:

~~~http
Content-Security-Policy: default-src 'self'; frame-src https://meet.example.net
Permissions-Policy: camera=("https://meet.example.net"), microphone=()
~~~

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera 'src'"
  title="Meeting"></iframe>
~~~

`frame-src` does not grant camera; Permissions Policy does not restrict which iframe sources can be loaded. Use the right directive for the right security question.

## 20. Permissions Policy Does Not Replace SOP and CORS

SOP restricts DOM and data access between origins. CORS lets servers advertise which origins may read cross-origin responses. Permissions Policy decides whether a browsing context may use a browser feature.

A cross-origin iframe can be delegated camera while still unable to read the parent DOM. Conversely, CORS allowing JavaScript to read an API response does not mean camera API access is granted to that frame.

Do not use `Access-Control-Allow-Origin` to grant camera/geolocation permission. Do not use Permissions Policy to open API response read access. These mechanisms address different boundaries.

## 21. Managing the List of Delegated Origins

The list of origins permitted to use features is part of the security configuration. For each origin, record:

- Technical owner and operational point of contact.
- Feature needed and business justification.
- Specific routes/frames that should receive the feature.
- Exact scheme, host, and port.
- Production, staging, and test environments.
- Handling of redirects and subdomains.
- Review date, integration expiration, and revocation process.

Do not construct allowlists from user input or reflect the `Origin` header without verification. When a partner changes domains, do not automatically grant permissions to all new subdomains. Review the new origin and test in staging.

If multiple applications share a configuration, manage policies centrally while still allowing individual routes to have different permissions. An admin page does not necessarily need to delegate camera like an online meeting page.

## 22. Checking Feature Delegation in the Browser

When an API fails inside an iframe, inspect in order:

1. Confirm the iframe's final URL and origin.
2. Check the parent's `Permissions-Policy` response header.
3. Check the `allow` attribute on the exact `iframe` element.
4. Check the child's `Permissions-Policy` response header.
5. Check policies and attributes of ancestors if frames are nested.
6. Check secure context, user activation, and browser permissions.
7. View Console for messages about blocked features.
8. Handle API errors and distinguish policy denial from user denial or unavailable hardware.

Feature detection only tells you an API exists; it does not prove the feature is allowed by policy. Likewise, a user permission in the `granted` state cannot override a blocking policy.

## 23. Example Permission Matrix

Suppose the parent page is `app.example.com` and has three frames:

| Frame | Origin | Needed Feature | Decision |
| --- | --- | --- | --- |
| Main app | app.example.com | Geolocation | Allow `self` if product needs it |
| Meeting widget | meet.example.net | Camera, microphone, fullscreen | Delegate three features to this origin |
| Chat widget | chat.example.org | No device features needed | Deny camera, microphone, and geolocation |

Parent header can be:

~~~http
Permissions-Policy: geolocation=(self), camera=("https://meet.example.net"), microphone=("https://meet.example.net"), fullscreen=("https://meet.example.net")
~~~

Meeting widget:

~~~html
<iframe
  src="https://meet.example.net/room"
  allow="camera 'src'; microphone 'src'; fullscreen 'src'"
  title="Online meeting"></iframe>
~~~

Chat widget:

~~~html
<iframe
  src="https://chat.example.org/widget"
  allow="camera 'none'; microphone 'none'; geolocation 'none'"
  title="Customer support"></iframe>
~~~

This matrix lets reviewers clearly see which frame receives which permissions. Keep policies minimal; do not grant a feature to a frame just because it is embedded on the same page.

## 24. Verification Practice in a Lab Environment

Only use lab origins you control, test devices, and dummy data. Do not request someone else's camera, microphone, or location.

### Test A — Delegate Camera to a Cross-Origin iframe

1. Run parent on `https://app.lab.example.test` and child on `https://meet.lab.example.test`.
2. On the parent response, configure the camera allowlist for the child origin.
3. Add `allow="camera 'src'"` to the iframe.
4. In the child, call `getUserMedia` with a lab camera.
5. Remove the `allow` attribute and retry.

**Expectation:** When both parent policy and container policy allow it, the browser can show a permission prompt and the API works after user acceptance. When one policy layer is missing, the browser denies the feature.

### Test B — Parent Policy Disallows

Set `camera=()` on the parent response while keeping `allow="camera 'src'"` on the iframe.

**Expectation:** Iframe `allow` cannot re-enable camera once denied by parent policy.

### Test C — Child Response Policy Narrows Permissions

Have the parent delegate camera to the child. Then set the child response to `camera=()`.

**Expectation:** The child restricts camera within its own document; the child header cannot expand permissions denied by the parent and can also narrow delegated permissions.

### Test D — Nested iframes

Create parent → child → grandchild. Delegate the feature to the child, then try delegating onward to the grandchild using `allow` on the inner iframe. Try removing `allow` at one level.

**Expectation:** Every level must have an allowing effective policy. Once an ancestor blocks a feature, deeper frames cannot re-enable it on their own.

### Test E — Comparing Header and iframe `allow`

Test the same feature with configurations: parent header `self` only; parent header with child origin; iframe `allow` without directive; iframe `allow` using `'src'`; iframe `allow` using `'none'`.

**Expectation:** Distinguish response allowlists from iframe container policies. Record Console, response headers, and API results in each frame.

## 25. Common Delegation Mistakes

| Mistake | Consequence | Resolution |
| --- | --- | --- |
| Adding only `allow` on iframe | Parent policy may not allow child origin | Add needed origin to parent response header |
| Adding only origin to parent header | Frame not yet delegated via container policy | Configure `allow` on the specific iframe |
| Using wrong `self`/`src` syntax | Browser does not apply allowlist as expected | Use header and attribute syntax appropriate to context |
| Using wildcard for all frames | Grants broader permission than needed | Use specific origins and minimal features |
| Child header tries to re-enable feature | Cannot override inherited restrictions | Fix policy at authoritative ancestor if legitimate need exists |
| Forgetting nested iframes | Grandchild frame does not receive feature | Check and delegate at every level |
| Thinking policy allowance means user consented | API can still be denied by user/browser | Handle permission prompt and API errors |
| Not checking redirects | Frame can load an unexpected origin | Check final URL and restrict origins |
| Taking iframe URL from user input | Attacker can choose which origin receives permission | Use trusted origin configuration/manifest |
| Using Permissions Policy instead of CSP | Frames can still be loaded from unwanted sources | Use `frame-src` and `frame-ancestors` in their proper roles |
| Using CORS to grant camera | CORS does not control browser features | Use Permissions Policy and iframe `allow` |

## 26. Feature Delegation Review Checklist

- [ ] Inventoried features needed for each iframe.
- [ ] Parent response header allows exact origins requiring delegation.
- [ ] Iframe `allow` grants only necessary features to the specific frame.
- [ ] Uses exact origins with accurate scheme, host, and port.
- [ ] Understands syntax differences between header and iframe `allow`.
- [ ] Uses `src` when binding to the iframe URL's origin.
- [ ] Child response policy does not inadvertently narrow needed features.
- [ ] Checked all ancestors and nested iframes.
- [ ] Does not rely on wildcards or user-supplied origins.
- [ ] Secure context, user activation, and permission prompts handled separately.
- [ ] Redirects/navigation do not take the frame to unexpected origins.
- [ ] CSP `frame-src` restricts loadable iframe sources.
- [ ] `frame-ancestors` protects child pages from unwanted embedding.
- [ ] `sandbox` configured independently based on trust level.
- [ ] Tests exist for allowed, parent-blocked, and child-blocked cases.
- [ ] Owner and review/revocation process established for delegated origins.

## 27. Self-Check Questions

1. What problem does feature delegation solve when an application embeds third-party iframes?
2. Which three policy layers determine whether a feature is available inside an iframe?
3. Why can iframe `allow` not re-open a feature denied by parent policy?
4. How does `self` syntax in the header differ from `src` in iframe `allow`?
5. When should specific origins be used instead of a wildcard?
6. How can a child response header narrow delegated permissions?
7. Which boundaries must be checked for feature delegation across nested iframes?
8. Why does an allowing policy not mean the user has granted permission?
9. How does Permissions Policy differ from CSP `frame-src`, `frame-ancestors`, `sandbox`, SOP, and CORS?
10. What should be checked when an API works in the top-level page but fails inside an iframe?

## 28. Takeaways

Feature delegation enables a parent to grant a browser feature to a specific iframe. Inspect the parent's policy, the container policy via the `allow` attribute, and the child's policy. The parent header needs to allow the delegated origin; iframe `allow` selects features for the frame; the child's response can further restrict permissions. Once an ancestor has blocked a feature, deeper frames cannot re-enable it on their own.

Use exact origins, prefer `src` or specific allowlists, check every iframe level, and avoid wildcards unless necessary. Secure contexts, user activation, and user permissions still apply. **Permissions Policy determines whether a frame is eligible to request a feature; the browser and user still decide actual usage.**
