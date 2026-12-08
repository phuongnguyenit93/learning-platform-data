# Permission Inheritance: Inheriting Permissions Policy Across Nested iframes

## 1. Why Is Understanding Permission Inheritance Necessary?

An application can embed multiple layers of content: the main page embeds a partner widget, and the widget in turn embeds another provider's map or media player. These frames may need certain browser features such as Geolocation, Camera, Microphone, Fullscreen, or Payment Request.

**Permissions Policy** enables a page to control which features may be used in the current document and embedded browsing contexts. Policies are configured using the `Permissions-Policy` HTTP response header; individual `iframe` elements can use the `allow` attribute to grant or restrict features for a specific frame.

When multiple iframe layers exist, permissions are evaluated across each parent-child boundary. A frame can only forward a feature if it is itself permitted to use that feature. If any level has disabled the feature, a child frame cannot re-enable it on its own by setting a broader `allow`.

For example, `shop.example` embeds `checkout.example`, and then checkout embeds `identity.example`. If camera is granted to checkout, yet checkout is not allowed to forward camera to identity, the identity frame cannot use the camera even if the final iframe tag declares `allow="camera"`.

This lesson focuses on testing nested iframes and how allowlists are inherited across multiple levels. The goal is to properly understand the roles of response headers, iframe container policies, default allowlists, and each document's own policy.

After this lesson, you will be able to:

- Distinguish declared policy, inherited policy, and container policy.
- Accurately read `Permissions-Policy` header syntax and iframe `allow` syntax.
- Explain why permissions must be granted at each parent-child boundary.
- Distinguish a frame's own permission to use a feature from its permission to delegate onward.
- Test the chain top-level → middle iframe → nested iframe.
- Diagnose cases where one level denies a feature and subsequent levels cannot re-enable it.
- Distinguish Permissions Policy from user permissions, secure context, `sandbox`, and Same-Origin Policy.

## 2. Concepts to Distinguish

Permissions Policy involves multiple policy layers. Using precise terms helps prevent assuming an iframe `allow` can override every upstream configuration.

| Concept | Meaning |
| --- | --- |
| Policy-controlled feature | A browser feature/API controllable by policy, e.g., `geolocation`, `camera`, `microphone`, `fullscreen`. |
| Declared policy | The policy a document declares via the `Permissions-Policy` response header. |
| Inherited policy | The Enabled/Disabled state a document receives from its parent document and its container iframe. |
| Container policy | Policy at the iframe boundary, constructed from the `allow` attribute (and certain legacy attributes). |
| Allowlist | Set of origins permitted to use a feature in the corresponding policy. |
| Default allowlist | Each feature's default rule when the header or iframe `allow` does not declare that feature. |

### 2.1 Response Headers Belong to the Document

`Permissions-Policy` is an HTTP response header. The server sends the header alongside the document's HTML response. The browser uses that policy for the document and for delegating features to child browsing contexts.

Example:

```http
Permissions-Policy: geolocation=(self "https://maps.example")
```

The header above restricts Geolocation in the document and frames evaluated against the document's allowlist. `self` is the origin of the document receiving the response; external origins are written as double-quoted strings per Structured Fields syntax.

Do not place `Permissions-Policy` inside a `<meta>` tag as a substitute for a response header. This policy is delivered over HTTP responses.

### 2.2 iframe `allow` Is a Container Policy

The `allow` attribute is placed on the `<iframe>` element in the parent document:

```html
<iframe
  src="https://maps.example/embed"
  allow="geolocation">
</iframe>
```

It creates a container policy for the browsing context contained by the iframe. This policy is evaluated when the browser creates the child document and determines whether the feature is inherited across that boundary.

`allow` is not a global permission for the entire frame tree. Each iframe has its own container policy.

### 2.3 Inherited Policy Is an Enabled/Disabled State Passed Down

The child document receives an inherited policy derived from the parent document's policy and the containing iframe's container policy. If a feature is Disabled during inheritance, the child document's response header cannot re-enable that feature.

When a feature is inherited in the Enabled state, the child document can further restrict usage and delegate to child iframes according to the policy declared by the child document itself along with `allow` on its child iframes.

Important point: the inherited state and the allowlist declared by the current document are two distinct parts. The top-level response header's allowlist should not be treated as a verbatim list that must be repeated in every deeper iframe; each level is evaluated against its immediate parent document's effective policy.

## 3. How Does the Browser Combine Policy Layers?

When creating a document inside an iframe, the browser evaluates conditions at the parent-child boundary:

1. Is the feature currently enabled in the parent document's policy?
2. Does the parent document's policy allow the child document's origin?
3. Does the container policy from the iframe's `allow` attribute match the child document's origin?
4. If the iframe omits the feature in `allow`, does the feature's default allowlist permit automatic inheritance?
5. When the child document loads its response, does its own `Permissions-Policy` header further restrict the feature for that document and frames it embeds?

If any required inheritance step returns Disabled, the child frame cannot restore permission simply by adding a broader allowlist at a lower level.

### 3.1 The Feature Must Be Enabled in the Parent Document

A document cannot delegate a feature that is already disabled for itself by policy. For example, if the top-level response returns:

```http
Permissions-Policy: geolocation=()
```

then Geolocation is disabled in the top-level and child documents. Even if the iframe has `allow="geolocation"` and the child document returns a header allowing all origins, the inherited Disabled state still blocks the feature.

### 3.2 The Child's Origin Must Be Allowed at the Current Boundary

Suppose the parent has the header:

```http
Permissions-Policy: geolocation=(self "https://middle.example")
```

The parent only allows same-origin documents and `https://middle.example` to receive the feature under this header. An iframe pointing to `https://untrusted.example` does not receive Geolocation simply because it has `allow="geolocation"`.

For cross-origin iframes, both permission from the parent's policy and proper delegation on the iframe are required. Merely listing an origin in the header does not automatically grant the feature to a cross-origin iframe.

### 3.3 iframe `allow` Must Grant to the Embedded Document

Example:

```html
<iframe
  src="https://middle.example"
  allow="geolocation">
</iframe>
```

`allow="geolocation"` is shorthand for `allow="geolocation 'src'"`. The `'src'` token represents the origin of the URL in the `src` attribute when the container policy is declared.

If the parent's header already allows `middle.example`, this iframe `allow` permits the document loaded from that origin to receive the feature across the iframe boundary.

### 3.4 The Child Document's Own Policy Can Restrict the Next Level

Once the middle document is permitted to use Geolocation, its response can declare:

```http
Permissions-Policy: geolocation=(self "https://leaf.example")
```

When middle embeds leaf, middle's policy is evaluated for leaf's origin and middle's iframe `allow` must also delegate the feature. If middle declares `geolocation=()`, leaf cannot re-enable it.

If middle omits the `geolocation` directive, the inherited feature can still be delegated onward using `allow` on the child iframe, subject to the default allowlist and conditions at that boundary. Distinguish omitting a directive from declaring an allowlist containing only `self`.

## 4. HTTP `Permissions-Policy` Syntax

The header uses Structured Fields syntax. Each feature is a dictionary member; multiple features are separated by commas.

Example:

```http
Permissions-Policy: geolocation=(self "https://maps.example"), camera=(), microphone=()
```

Several allowlist forms:

| Header Value | Meaning |
| --- | --- |
| `geolocation=*` | Allows the feature on all origins under this policy. |
| `geolocation=()` | Allows no origin to use the feature. |
| `geolocation=(self)` | Allows only the origin of the document receiving the header. |
| `geolocation=(self "https://maps.example")` | Allows the current document and the listed origin. |
| `geolocation=("https://maps.example")` | Allows only the listed origin; the current document can also be blocked if not in the allowlist. |

Origins in the header are enclosed in double quotes. `self` is an unquoted token.

### 4.1 Narrower Allowlists Are Usually Safer

Do not use `*` for camera, microphone, geolocation, or sensitive features without a clear requirement. Listing specific partner origins helps limit where the feature can be received.

Different subdomains are cross-origin even though they may be same-site. Different ports also create different origins. For example, `https://app.example` and `https://widget.example` must be evaluated separately; `http://localhost:3000` and `http://localhost:3001` are also two distinct origins.

### 4.2 Header Omitting a Feature

If a response omits a directive for a feature, the document is not automatically denied solely due to the missing directive. Inheritance and onward delegation depend on the feature's default allowlist, inherited policy, and iframe container policy.

Default allowlists are not identical for all features. Some features default to `self`, and some default to `*`. Look up the exact feature's default allowlist instead of inferring from another example.

## 5. iframe `allow` Syntax

The `allow` value uses HTML attribute serialization syntax, not the Structured Fields syntax of the HTTP header.

Example:

```html
<iframe
  src="https://maps.example/embed"
  allow="geolocation 'src'; camera 'none'; fullscreen 'self'">
</iframe>
```

| Iframe Value | Meaning |
| --- | --- |
| `geolocation 'src'` | Allows the origin declared by the iframe's `src` URL. |
| `geolocation 'self'` | Allows the origin of the document containing the iframe element. |
| `geolocation https://maps.example` | Allows the specified origin. Origins in the attribute are unquoted. |
| `geolocation 'none'` | Allows no origin to use the feature in this frame. |
| `geolocation *` | Allows all origins in this container policy. |

`'src'`, `'self'`, and `'none'` are single-quoted keywords inside the attribute. Regular origins are written directly without quotes.

### 5.1 Feature Omitted from `allow`

If `allow` omits a feature, the browser uses the feature's default allowlist to determine the container policy. Therefore, lacking `allow` does not mean all features are blocked or all are enabled.

For features such as Geolocation with default allowlist `self`, cross-origin iframes typically need explicit delegation. The clearest approach is to declare the desired feature and allowlist on the iframe.

### 5.2 Do Not Use Header Syntax in the Attribute

Correct example:

```html
<iframe
  src="https://maps.example"
  allow="geolocation 'src'">
</iframe>
```

The corresponding header has different syntax:

```http
Permissions-Policy: geolocation=(self "https://maps.example")
```

Do not copy the header's `geolocation=(self "...")` string verbatim into the `allow` attribute.

## 6. Three-Level Model: Top-Level, Middle, and Leaf

Use three origins to observe the inheritance process:

| Role | Origin | Responsibility |
| --- | --- | --- |
| A — top-level | `http://localhost:3000` | Decides whether to grant Geolocation to middle. |
| B — middle iframe | `http://localhost:3001` | Receives permission from A and decides whether to delegate to leaf. |
| C — leaf iframe | `http://localhost:3002` | Can only use Geolocation if granted across both A→B and B→C boundaries. |

Different ports create different origins, even with the same `localhost` hostname.

### 6.1 Configuring A's Response

Server A returns header:

```http
Permissions-Policy: geolocation=(self "http://localhost:3001")
```

A's HTML:

```html
<iframe
  id="middle"
  src="http://localhost:3001/middle.html"
  allow="geolocation">
</iframe>
```

The header allows origins A and B. The `allow` attribute delegates Geolocation across iframe A→B.

### 6.2 Configuring B's Response

Server B returns header:

```http
Permissions-Policy: geolocation=(self "http://localhost:3002")
```

B's HTML:

```html
<iframe
  id="leaf"
  src="http://localhost:3002/leaf.html"
  allow="geolocation">
</iframe>
```

B's header allows B and C. The `allow` attribute on B's iframe delegates Geolocation across the B→C boundary.

### 6.3 Document C Checks the Feature

The leaf page can inspect policy and call the API:

```javascript
const policy = document.permissionsPolicy || document.featurePolicy;

console.log(
  "Geolocation allowed by document policy:",
  policy?.allowsFeature?.("geolocation")
);

function requestLocation() {
  navigator.geolocation.getCurrentPosition(
    position => {
      console.log("Location available:", position.coords.latitude);
    },
    error => {
      console.error("Geolocation failed:", error.code, error.message);
    }
  );
}
```

`allowsFeature()` is an introspection API with varying support across browsers. If the API is unavailable, inspect Console and feature call outcomes in target browsers.

## 7. Why Do Permissions Not Automatically Propagate Across All Levels?

Permissions Policy does not act like a global flag turned on at top-level that automatically permits every deeper frame. Each child document must be created with an appropriate inherited policy, and each document can apply its own declared policy.

A helpful way to read this:

- A must be allowed to use the feature and must delegate across iframe A→B.
- B must receive the feature in the Enabled state.
- B's response policy can further limit which origins are permitted to receive the feature from B.
- B must delegate across iframe B→C.
- C can only use the feature if all necessary conditions at both boundaries are met.

B being permitted to use Geolocation does not mean every iframe B creates is automatically permitted. C having `allow="geolocation"` also cannot fix a denial that occurred at A→B or in B's policy.

### 7.1 Separating Inherited State and Each Document's Allowlist

Suppose A only declares `geolocation=(self "http://localhost:3001")`. This header gives B inheritance permission at the A→B boundary. Once B is allowed, B can declare its own policy to restrict child frames, such as `self` and `http://localhost:3002` only.

If B omits the `geolocation` directive, B can still delegate to C with an appropriate iframe `allow`, provided the feature remains Enabled in B and default/container policies allow it. If B declares `geolocation=(self)`, B keeps permission for itself yet prevents origin C from inheriting through B.

This is why each document's header must be inspected instead of reading only the top-level header and inferring the state of all descendants.

## 8. Default Allowlists and Automatic Delegation Rights

Each feature has its own default allowlist. Two common forms:

- `self`: feature is inherited by default by same-origin documents of the parent; cross-origin children require explicit delegation.
- `*`: feature can be inherited by default by all origins, unless restricted by policy or container policy.

For example, Geolocation typically has a default allowlist of `self`. Therefore, cross-origin iframes must be granted explicitly. Do not infer defaults of Camera, Microphone, Fullscreen, or other features from Geolocation; check the list of features and default allowlists supported by the browser.

### 8.1 Omitting the Header Differs from Declaring an Empty Allowlist

The following two cases have different meanings:

```http
# No geolocation directive in response
```

and:

```http
Permissions-Policy: geolocation=()
```

The first case creates no declared restriction for that feature; the default allowlist and container policy determine inheritance. The second case actively disables Geolocation for all origins within the document's policy scope, including nested browsing contexts.

### 8.2 iframe `allow` Omitting a Feature

If an iframe does not list Geolocation in `allow`, the browser applies Geolocation's default allowlist to the container policy. With default `self`, a same-origin child can be automatically allowed when the parent already has the feature; a cross-origin child will not be granted automatically.

If the iframe declares `allow="geolocation"`, the container policy uses `'src'` as the default allowlist for the stated feature. This is an explicit delegation mechanism for the origin declared in `src`.

## 9. Navigating an iframe to Another Origin

An iframe can navigate after initial load. A policy granted to the initial origin does not automatically apply to every origin the frame may move to.

Example:

```html
<iframe
  src="https://trusted.example/start"
  allow="geolocation">
</iframe>
```

`allow="geolocation"` is equivalent to `'src'`, i.e., the origin of the declared `src` URL. If the document inside the iframe navigates to `https://next.example`, the new origin does not automatically inherit the policy intended for the initial origin.

If navigation is intentional and the destination origin is trusted, the permitted origins can be listed explicitly:

```html
<iframe
  src="https://trusted.example/start"
  allow="geolocation https://trusted.example https://next.example">
</iframe>
```

The parent's response header must also allow the appropriate origin. Do not add a destination origin to `allow` if you do not control or trust the content that could be loaded there.

### 9.1 Testing Navigation

1. Create an iframe to origin B with `allow="geolocation"` and confirm B is granted the feature.
2. Have B navigate to origin C.
3. Observe C does not receive permission solely based on `'src'` from origin B.
4. Add origin C to the iframe allowlist and parent response policy as needed.
5. Reload, repeat the test, and confirm origins outside the allowlist remain blocked.

## 10. Permissions Policy Does Not Replace User Permissions

Permissions Policy is a restriction set by the website/embedding document. It does not automatically grant device or data access on behalf of the user.

For Geolocation to work, it also requires:

- Browser supports the feature and corresponding API.
- Document runs in a secure context as required by the API.
- Permissions Policy allows the feature in the current document.
- User has not denied Geolocation permission for the website/browser.
- Operating system and device permit location access.

For Camera/Microphone, it also depends on hardware availability, OS permissions, and browser permission state. An iframe permitted by policy can still receive an error when the user denies permission.

### 10.1 Policy Allows but User Denies

If `allowsFeature("geolocation")` returns `true`, that only states policy does not block the feature for the inspected document. It does not prove the user granted permission or that location can currently be retrieved.

### 10.2 Policy Blocks Even Though User Granted Permission

Conversely, the user may have granted Geolocation permission for a site yet an iframe's Permissions Policy still blocks the feature. User permission and policy are two independent control layers; both must allow it for the API to work.

## 11. Distinguishing Permissions Policy from `sandbox`, SOP, and CSP

| Mechanism | Primary Control | Does Not Replace |
| --- | --- | --- |
| Permissions Policy | Features/APIs a document is permitted to use. | User permission, `sandbox`, SOP, or CSP. |
| iframe `sandbox` | Capabilities of embedded content such as scripts, forms, origin, and other behaviors. | Permissions Policy feature allowlists. |
| Same-Origin Policy (SOP) | Data/DOM access between origins. | Whether an API like Geolocation is enabled or disabled. |
| Content Security Policy (CSP) | Sources for scripts, styles, frames, connections, and other resource types. | Granting Camera, Microphone, or Geolocation permissions. |

Mechanisms can apply together. For example, an iframe may be granted Geolocation by Permissions Policy yet `sandbox` makes its origin opaque; in that case the origin does not match allowlists as a normal origin. An iframe can also be permitted Camera by policy yet CSP or `sandbox` still restricts other behaviors.

Do not use `allow` as a way to bypass `sandbox`, bypass SOP, or bypass CSP. Each mechanism addresses a different protection layer.

## 12. Inspecting Policy in JavaScript

Some browsers implement an introspection API to inspect effective policy:

```javascript
const policy =
  document.permissionsPolicy ||
  document.featurePolicy;

if (policy && typeof policy.allowsFeature === "function") {
  console.log("geolocation:", policy.allowsFeature("geolocation"));
  console.log("camera:", policy.allowsFeature("camera"));
} else {
  console.warn("Permissions Policy introspection is unavailable");
}
```

`document.permissionsPolicy` is the API name per current specification. `document.featurePolicy` is the older name still appearing in some browsers. Both the introspection API and the list of supported features can vary by browser.

### 12.1 Inspecting the `iframe` Element

The specification also defines `iframe.permissionsPolicy` to observe the container's policy:

```javascript
const frame = document.querySelector("#middle");
const framePolicy =
  frame.permissionsPolicy ||
  frame.featurePolicy;

console.log(
  framePolicy?.allowsFeature?.("geolocation")
);
```

The result on the `iframe` element only reflects the policy observable from the parent document and iframe attribute. It does not prove the cross-origin document inside received the feature, because the child document's response header or subsequent navigation may further restrict permissions.

### 12.2 API Introspection Does Not Replace Real Testing

If the introspection API is unavailable or inconsistent, use three sources:

1. Response headers of each document in Network.
2. Console messages when the browser blocks a feature due to Permissions Policy.
3. Outcomes of calling the real API in each frame, after handling user permissions.

Do not inspect only at top-level and infer the result for leaf iframes.

## 13. Lab: Testing Inheritance Across Three Origins

The lab uses:

- A: `http://localhost:3000`
- B: `http://localhost:3001`
- C: `http://localhost:3002`

Each port is a distinct origin. `localhost` is typically treated as potentially trustworthy by browsers for testing APIs requiring a secure context, though this should be confirmed on target browsers.

### 13.1 Serving Response Header on A

If using Express, middleware for server A:

```javascript
app.use((req, res, next) => {
  res.setHeader(
    "Permissions-Policy",
    'geolocation=(self "http://localhost:3001")'
  );
  next();
});
```

Page A:

```html
<!doctype html>
<html lang="en">
<body>
  <h1>Top-level A</h1>
  <iframe
    id="middle"
    src="http://localhost:3001/middle.html"
    allow="geolocation"
    title="Middle frame">
  </iframe>
</body>
</html>
```

### 13.2 Serving Response Header on B

Server B:

```javascript
app.use((req, res, next) => {
  res.setHeader(
    "Permissions-Policy",
    'geolocation=(self "http://localhost:3002")'
  );
  next();
});
```

Page B:

```html
<!doctype html>
<html lang="en">
<body>
  <h2>Middle B</h2>
  <iframe
    id="leaf"
    src="http://localhost:3002/leaf.html"
    allow="geolocation"
    title="Leaf frame">
  </iframe>
</body>
</html>
```

### 13.3 Page C Calls Geolocation

Page C:

```html
<!doctype html>
<html lang="en">
<body>
  <h3>Leaf C</h3>
  <button id="locate">Request location</button>
  <pre id="result"></pre>
  <script>
    const output = document.querySelector("#result");
    const policy =
      document.permissionsPolicy ||
      document.featurePolicy;

    output.textContent =
      "Policy allows geolocation: " +
      (policy?.allowsFeature?.("geolocation") ?? "unknown");

    document.querySelector("#locate").addEventListener("click", () => {
      if (!navigator.geolocation) {
        output.textContent += "\nGeolocation API unavailable";
        return;
      }

      navigator.geolocation.getCurrentPosition(
        position => {
          output.textContent +=
            "\nSuccess: " + position.coords.latitude;
        },
        error => {
          output.textContent +=
            "\nError " + error.code + ": " + error.message;
        }
      );
    });
  </script>
</body>
</html>
```

In the browser, allow Geolocation for the lab origins if prompted. Click the button in frame C and observe Console, API output, and policy introspection.

### 13.4 Expected Outcome of Baseline Configuration

With A's header allowing B, B's header allowing C, and both iframes having `allow="geolocation"`:

- A can use Geolocation if the user and browser allow it.
- B receives Geolocation across the A→B boundary.
- C receives Geolocation across the B→C boundary.
- C still requires a secure context and appropriate user permission.

## 14. Nested iframe Test Matrix

Change one configuration at a time to pinpoint the exact boundary causing a block.

| Test Case | Header A | iframe A→B | Header B | iframe B→C | Expected Result at C |
| --- | --- | --- | --- | --- | --- |
| T1 — Both levels granted | Allows A and B | `allow="geolocation"` | Allows B and C | `allow="geolocation"` | Allowed by policy. |
| T2 — A does not delegate | Allows A and B | `allow` omitted | Allows B and C | `allow="geolocation"` | B is blocked; C is also blocked. |
| T3 — A disables feature | `geolocation=()` | `allow="geolocation"` | Allows B and C | `allow="geolocation"` | B and C are blocked. |
| T4 — B disables feature | Allows A and B | `allow="geolocation"` | `geolocation=()` | `allow="geolocation"` | B and C are blocked. |
| T5 — B allows `self` only | Allows A and B | `allow="geolocation"` | `geolocation=(self)` | `allow="geolocation"` | B is allowed by policy; C is blocked. |
| T6 — B omits directive | Allows A and B | `allow="geolocation"` | No `geolocation` directive | `allow="geolocation"` | B can delegate onward to C. |
| T7 — B allows C but iframe lacks `allow` | Allows A and B | `allow="geolocation"` | Allows B and C | `allow` omitted | C is blocked if default allowlist does not auto-grant cross-origin. |
| T8 — Origin C outside B's allowlist | Allows A and B | `allow="geolocation"` | Only B and another origin | `allow="geolocation"` | C is blocked. |

In T6, B omits the Geolocation directive and therefore adds no separate allowlist restriction for that feature. B must still receive the inherited feature from A and must delegate via iframe B→C.

In T7, `allow` does not list Geolocation, so the browser uses the default allowlist. With Geolocation defaulting to `self`, cross-origin C is not automatically granted.

## 15. Lab Execution Procedure

Follow the order below to avoid changing multiple policies simultaneously:

1. Start the three applications on ports 3000, 3001, and 3002.
2. Confirm A returns a header allowing origin B.
3. Confirm iframe A→B has `allow="geolocation"`.
4. Confirm B returns a header allowing B itself and origin C.
5. Confirm iframe B→C has `allow="geolocation"`.
6. Open A and inspect response headers of both A and B in Network.
7. Check Console in each frame; call the API from B and C.
8. Grant Geolocation permission to the lab origins when the browser prompts.
9. Run each case T1–T8 in the matrix, changing only one condition at a time.
10. Record origin, header, iframe attributes, policy introspection, and API result.

### 15.1 Inspecting the Right Response for Each Document

In DevTools → Network:

- Select document A's request and inspect Response Headers.
- Select the `middle.html` request and inspect the header returned by server B.
- Select the `leaf.html` request and confirm C's final response.
- Inspect redirects if the initial URL is not the final URL.
- Ensure headers are emitted on actual HTML responses, not merely sitting in server config or internal responses behind a reverse proxy.

### 15.2 Inspecting Each Frame

Open the Console execution context selector and select A, B, and C in turn. Run:

```javascript
({
  origin: location.origin,
  secureContext: isSecureContext,
  geolocationApi: typeof navigator.geolocation,
  policyAllowsGeolocation:
    (document.permissionsPolicy || document.featurePolicy)
      ?.allowsFeature?.("geolocation")
});
```

If the browser lacks the introspection API, the policy value will be `undefined`; continue checking via Console messages and real Geolocation operations.

## 16. Testing Origins and Navigation

Nested iframes often become more complex when redirects, `src` changes, or script-driven navigations occur. Test the following scenarios.

### 16.1 Same-Site but Different Origin

Examples:

- `https://app.example.com`
- `https://widget.example.com`

Two hostnames can be same-site yet are two different origins. The `self` allowlist does not automatically include other subdomains. Similarly, `http://localhost:3000` and `http://localhost:3001` are different origins because their ports differ.

### 16.2 Same Origin but Different Path

`https://app.example.com` and `https://app.example.com/embed` share the same origin. There is no need to list paths separately in allowlists; policy evaluates origins, not paths.

### 16.3 Target Origin After Redirect

If an iframe initially declares origin B yet the response redirects to C, do not assume permissions meant for B also apply to C. Check the final origin, response headers, and container allowlist. When intentional navigation must be allowed, list the specific destination origin in iframe `allow` and in the parent's policy.

### 16.4 `sandbox` and Opaque Origins

An iframe using `sandbox` without `allow-same-origin` can receive an opaque origin. An opaque origin does not match a specific origin in an allowlist. Do not widen the allowlist to `*` just to make a sandboxed iframe work; first identify why the frame needs the feature and whether a safer capability design is possible.

## 17. Common Errors and Diagnostics

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| B cannot use Geolocation even though A header lists B | Missing `allow` on iframe A→B or origin B mismatch. | Inspect container policy, `src`, scheme, host, and port. |
| C cannot use it even though B is allowed | B did not delegate across iframe B→C, or B's header restricts allowlist to `self` only. | Check B's response header and `allow` attribute on iframe C. |
| Broad `allow` yet feature remains blocked | Parent or an ancestor document disabled the feature. | Inspect headers and Console at every level from top-level down. |
| Same-site iframe blocked | Same-site does not mean same-origin. | Compare scheme, hostname, and port. |
| Feature works in B but not in C | B has permission to use it but B's policy does not let C inherit. | Check B's declared policy and B→C container policy. |
| API returns permission denied despite policy introspection `true` | User, OS, or browser has not granted permission; secure context or device may not meet requirements. | Check permission UI, `isSecureContext`, Console, and device status. |
| Fails only after redirect/navigation | Final origin is not in the applied allowlist. | Trace redirect chain and inspect `src`/final origin. |
| Header is in config but missing in Network | Reverse proxy, CDN, or route stripped/overwrote header. | Inspect the final response received by the browser. |
| Feature is not restricted as expected | Wrong directive name or browser does not support feature. | Check feature token and browser support. |

### 17.1 Do Not Infer Solely from API Errors

Geolocation can return a permission denied error due to policy, user permission, or device configuration. A single API error does not pinpoint which iframe level caused the block. Cross-reference response headers, Console, policy introspection, and a top-level control test.

### 17.2 Do Not Confuse `allow` with User Permission

Adding `allow="camera"` only delegates the feature across the iframe. It does not click the browser's allow button, does not enable camera permissions in the OS, and does not guarantee user approval.

## 18. Policy Design Guidelines for Multi-Level Applications

When building multi-layered widgets or micro-frontends:

1. Inventory features genuinely needed in each document.
2. Document origins of top-level, each iframe, and any origin that could be navigated to.
3. In each document, use `Permissions-Policy` to set the maximum boundary that document is allowed to delegate.
4. On each iframe, use `allow` to grant the exact features to the exact origins.
5. Avoid `*` for sensitive features; use only when all origins in scope are truly trusted.
6. Omit a directive to keep default behavior only after understanding that feature's default allowlist.
7. Test both success and denial branches before release.
8. Re-verify policies when adding partners, changing subdomains, changing CDNs, or adding redirects.
9. Document policies in deployment docs so operations teams can verify real responses.

### 18.1 Minimal Permissions per Frame

For example, the main page only needs Geolocation for a map widget, while an ad widget needs no device permissions at all. Set the policy to allow the map origin, then add `allow="geolocation"` only to the map iframe. Other iframes are not delegated the feature.

### 18.2 Restricting in Child Documents

If a widget is allowed to use Geolocation yet does not need to pass that permission down to user-generated content, the widget's response can declare `geolocation=(self)` or `geolocation=()` as required. Child iframes will then be unable to widen those restricted permissions on their own.

## 19. Nested iframe Testing Checklist

- [ ] Accurately listed origins of top-level, middle, and leaf.
- [ ] Identified the default allowlist of the feature under test.
- [ ] Checked `Permissions-Policy` on each document's response.
- [ ] Checked `allow` on each iframe container.
- [ ] Confirmed parent is allowed to use the feature before delegating.
- [ ] Tested missing `allow` at each boundary.
- [ ] Tested parent header using an empty allowlist.
- [ ] Tested child header allowing `self` only.
- [ ] Tested child omitting directive and delegating onward.
- [ ] Tested same-site yet cross-origin and different-port cases.
- [ ] Tested iframe redirects/navigation to another origin.
- [ ] Tested `sandbox`/opaque origins if used by the application.
- [ ] Distinguished policy denial from user permission denial.
- [ ] Confirmed header on final responses through reverse proxy/CDN.
- [ ] Tested on target browsers.

## 20. Self-Check Questions

1. How does declared policy differ from inherited policy?
2. What type of policy does the iframe `allow` attribute create?
3. Why can a child not re-enable a feature disabled by a parent?
4. Which allowlist is `allow="geolocation"` equivalent to?
5. Why is a parent header listing an origin not enough to grant a feature to a cross-origin iframe?
6. If middle omits the Geolocation directive, under what conditions can middle delegate to leaf?
7. If middle declares `geolocation=(self)`, what result will a cross-origin leaf receive?
8. Why does `self` not include other subdomains or other ports?
9. What happens when an iframe navigates to an origin not in the allowlist?
10. How does Permissions Policy differ from user permissions?
11. Why does `allowsFeature()` returning `true` not prove the API will definitely work?
12. Which responses and iframe attributes must be checked when a leaf frame is blocked?

## 21. Summary

Permissions Policy controls document usage and delegation of browser features via the `Permissions-Policy` response header and container policies from iframe `allow`. When the browser creates a nested document, the inherited policy is determined from the parent document's policy and the iframe's container policy. If a feature is Disabled at a boundary, the child document and its descendants cannot re-enable it using a broader allowlist.

Each document can declare its own policy to restrict features for itself and frames it embeds. Therefore, inherited Enabled/Disabled state must be distinguished from each document's declared allowlist. For an A→B→C chain, A must grant the feature to B; once B receives the feature, B's policy and iframe B→C decide whether C receives it onward. A's header is not a list of origins to copy verbatim into every level.

When testing, verify each document's response header, each iframe's `allow` attribute, the final origin after redirects/navigation, and the feature's default allowlist. Finally, remember that policy is only one control layer: secure context, user permission, `sandbox`, SOP, and CSP can still affect API outcomes.
