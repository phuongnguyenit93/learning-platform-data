# Permissions Policy: Controlling Browser Feature Access

## Learning Objectives

After completing this lesson, learners can:

1. Explain Permissions Policy and why websites need to restrict sensitive browser APIs.
2. Configure the `Permissions-Policy` HTTP response header to allow or block features by origin.
3. Use the `allow` attribute on an `iframe` to delegate features to embedded content.
4. Understand how policies are inherited across the `iframe` tree and why a child frame cannot re-enable a feature that has been blocked by a parent frame.
5. Distinguish Permissions Policy from user-granted permissions, the Permissions API, CSP, CORS, and `iframe` `sandbox`.
6. Apply the principle of least privilege to camera, microphone, geolocation, fullscreen, and other powerful features.
7. Verify policy behavior using HTTPS, Chrome DevTools, and a browser matrix.

> **Context:** The Browser Security module analyzes the security boundaries between the browser, origins, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; while also practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. Permissions Policy adds a control layer for powerful browser features, especially when a website embeds iframes from other origins.

## 1. What Problem Does Permissions Policy Solve?

Browsers provide many APIs that can access sensitive device resources or capabilities:

- Camera and microphone.
- Geolocation.
- Screen sharing.
- Fullscreen.
- Clipboard.
- USB, serial, and certain hardware devices.
- Autoplay and capabilities that affect the user experience.

These APIs are useful, but a page or embedded content does not always need them. If a page contains multiple iframes from different providers, allowing every frame to use every feature expands the attack surface and privacy exposure.

Permissions Policy allows website owners to declare which features may be used within a document and which origins can be granted those features in nested iframes.

For example, a website that does not need the camera, microphone, or location:

    Permissions-Policy: camera=(), microphone=(), geolocation=()

The browser applies this policy to the document and child browsing contexts within the corresponding scope. If JavaScript attempts to call an API blocked by the policy, the browser may reject the operation, return a denied state, or prevent the feature from functioning, depending on the API.

### Permissions Policy Is a Website-Level Control Layer

Permissions Policy answers the question: does this website allow this document or iframe to use this browser feature?

It does not automatically grant camera or location permission on behalf of the user. If the policy allows it, the browser still enforces permission prompts, user permission settings, secure context requirements, and other API-specific conditions.

## 2. Two Mechanisms for Setting Policy

| Mechanism | Scope | Purpose |
| --- | --- | --- |
| `Permissions-Policy` HTTP response header | The document receiving the response and embedded content inside it | Establishes permission boundaries at the page level |
| `allow` attribute on `iframe` | A specific `iframe` | Delegates or narrows features for that frame |

The header is sent by the document's server. The `allow` attribute is placed on the `iframe` element in the parent page.

### The Header Sets Page-Level Boundaries

    Permissions-Policy: camera=(), microphone=(), geolocation=(), display-capture=()

The policy above blocks the listed features in the document and child frames according to inheritance rules.

### The iframe `allow` Attribute Delegates to a Specific Frame

    <iframe
      src="https://meet.example.test/room/123"
      title="Meeting room"
      allow="camera; microphone; fullscreen">
    </iframe>

The `allow` attribute asks the browser to grant the listed features to the iframe's content, within the bounds of the parent page's policy. It does not override restrictions set by the parent's header.

### How the Two Mechanisms Work Together

    Host page response
    Permissions-Policy:
      camera=(self "https://meet.example.test")
      microphone=(self "https://meet.example.test")
                     |
                     v
    Host page creates iframe
    allow="camera; microphone"
                     |
                     v
    Browser computes effective policy for the iframe
                     |
                     v
    Frame can only use the feature if all layers allow it

The header defines the maximum set of allowed origins. The iframe's `allow` attribute scopes the permission grant to a specific frame. This approach helps the host page control the set of trusted origins at the response level and grant only the exact permissions needed to each iframe.

## 3. Permissions-Policy HTTP Header Syntax

General syntax:

    Permissions-Policy: <feature>=<allowlist>

The header uses Structured Fields syntax. Multiple directives can be declared in the same header, separated by commas:

    Permissions-Policy: camera=(), microphone=(), geolocation=(), fullscreen=(self)

The former name of this mechanism was Feature Policy. The HTTP header name and header syntax were changed to `Permissions-Policy`; the `allow` attribute syntax on iframes retains its own form compatible with the legacy syntax. For new applications, use `Permissions-Policy` and do not rely on the legacy `Feature-Policy` header.

`Permissions-Policy` is delivered via an HTTP response header. Do not place this policy in a `meta http-equiv` tag expecting the browser to enforce it like a header.

Common allowlist values:

| Value | Meaning |
| --- | --- |
| () | Allows no origin to use the feature |
| * | Allows all origins, including nested browsing contexts |
| (self) | Allows the same-origin document and same-origin frames according to policy rules |
| ("https://meet.example.test") | Allows only the stated origin |
| (self "https://meet.example.test") | Allows the current origin and the partner origin |

Example of blocking completely:

    Permissions-Policy: camera=(), microphone=(), geolocation=()

Example of allowing only the current page and one video meeting origin:

    Permissions-Policy: camera=(self "https://meet.example.test"), microphone=(self "https://meet.example.test"), geolocation=()

### Meaning of `self`

In the HTTP header, `self` is a token representing the origin of the document applying the policy. It does not mean that all subdomains under the same registrable domain are allowed.

For example:

    https://app.example.test
    https://admin.example.test
    https://meet.example.test

These three origins are different because their hosts differ. A `(self)` policy on `app.example.test` does not automatically allow `admin.example.test` or `meet.example.test`.

### Meaning of Wildcard and Empty Allowlist

The wildcard `*` allows all origins within the directive's scope:

    Permissions-Policy: geolocation=*

This is usually too broad for camera, microphone, geolocation, or sensitive features. Only use a wildcard when there is a clear requirement and every iframe in scope has been evaluated.

An empty allowlist blocks all origins:

    Permissions-Policy: microphone=()

This is the clear choice when the application does not need that feature.

## 4. Default Allowlists: Not Every Feature Has the Same Default

Each directive has its own default allowlist. Depending on the feature, the default may be `self`, `*`, or `none`. When a feature is not declared in the header, the browser applies that feature's default allowlist.

Therefore:

- Do not assume every sensitive API defaults to same-origin only.
- Do not assume every feature defaults to open for all origins.
- Look up each directive's default allowlist in supported browser/spec documentation.
- For sensitive features, declare the policy explicitly so the security intent is easy to verify.

A baseline can start by blocking features the application does not use:

    Permissions-Policy: camera=(), microphone=(), geolocation=(), display-capture=(), usb=()

Feature lists and support levels vary across browsers. If a browser does not recognize a directive, that directive may be ignored; therefore, check compatibility rather than assuming the header is enforced uniformly.

## 5. Delegating Features to an iframe

Suppose the host is at origin `https://shop.example.test` and embeds a map at origin `https://maps.example.test`. The host wants to let the map use geolocation, but does not want other frames to have this capability.

### Step 1 — Declare the Maximum Set of Origins in the Header

Host response:

    Permissions-Policy: geolocation=(self "https://maps.example.test")

The header allows the host origin and `maps.example.test` to be within the set of origins eligible to be granted geolocation.

### Step 2 — Grant Permission to a Specific iframe

    <iframe
      src="https://maps.example.test/embed"
      title="Map"
      allow="geolocation">
    </iframe>

When a feature is listed in `allow` without an explicit allowlist, the iframe's default value is `src`. That means the feature is granted to the document sharing the same origin as the iframe's `src` URL.

### Step 3 — Check User Permission

Even when Permissions Policy allows geolocation, the browser may still prompt the user to grant location permission. If the user denies it, the API still will not provide the location.

    Is the feature supported by the browser?
              |
              v
    Is it a valid secure context?
              |
              v
    Does Permissions Policy allow it?
              |
              v
    Did the parent delegate it to the iframe?
              |
              v
    Do the user/browser allow it?
              |
              v
    Does the API meet its own specific requirements?
              |
              v
    Feature works

### Features Blocked by a Parent Cannot Be Re-Enabled

If the parent returns:

    Permissions-Policy: geolocation=()

then an iframe cannot re-enable geolocation for itself using:

    <iframe
      src="https://maps.example.test/embed"
      allow="geolocation">
    </iframe>

A policy blocked at an ancestor is a one-way restriction. Child frames and their descendants cannot widen permissions removed by a parent.

## 6. iframe `allow` Syntax Differs from HTTP Header Syntax

This is an easy point of confusion when transferring configuration from headers to HTML.

HTTP header:

    Permissions-Policy: geolocation=(self "https://maps.example.test")

Iframe `allow`:

    <iframe
      src="https://maps.example.test/embed"
      allow="geolocation 'src'; fullscreen 'none'">
    </iframe>

Syntax differences:

| Meaning | HTTP header | iframe allow |
| --- | --- | --- |
| Allow same-origin | self | 'self' |
| Allow all origins | * | * |
| Block all origins | () | 'none' |
| Allow the iframe `src` origin | No `src` token in header | 'src' |
| Specific origin | "https://maps.example.test" inside allowlist | https://maps.example.test, without quotes |

### The `src` Value

In iframe `allow`, `src` is a keyword referring to the origin of the URL in the `src` attribute. If the iframe navigates to another origin, a policy tied to the initial `src` does not automatically apply to the new origin unless that origin is also allowed in the allowlist.

For example:

    <iframe
      src="https://maps.example.test/embed"
      allow="geolocation">
    </iframe>

is equivalent to:

    <iframe
      src="https://maps.example.test/embed"
      allow="geolocation 'src'">
    </iframe>

### Blocking Features on a Single iframe

    <iframe
      src="https://comments.example.test"
      allow="camera 'none'; microphone 'none'; geolocation 'none'">
    </iframe>

This is an additional restriction for a specific iframe. It does not replace the page-level policy header.

## 7. Policy Inheritance Across Multiple iframe Layers

A page can embed frames across multiple levels:

    Top-level: https://app.example.test
           |
           v
    Frame A: https://portal.partner.test
           |
           v
    Frame B: https://video.partner.test
           |
           v
    Frame C: https://widget.vendor.test

For Frame C to use the camera, permission must be allowed across all relevant policy layers:

1. The top-level header must allow the necessary origins within scope.
2. Iframe A must delegate `camera` to the child frame's origin.
3. Frame A's header must not block `camera` for descendants.
4. Iframe B must further delegate `camera` to Frame C if Frame C needs to use it.
5. Frame B's header must also not block the feature.
6. Browser permissions and API conditions must still allow it.

If an ancestor sets an empty allowlist for `camera`, deeper frames cannot re-enable it.

### Example of a Policy Blocked Mid-Tree

Top-level:

    Permissions-Policy: camera=(self "https://portal.partner.test" "https://video.partner.test" "https://widget.vendor.test")

Frame A allows camera:

    <iframe
      src="https://portal.partner.test"
      allow="camera">
    </iframe>

However, Frame A's response is:

    Permissions-Policy: camera=()

Frame A has blocked `camera` for itself and its child frames. Frame B or C cannot re-enable `camera` on their own, even though the top-level allowed their origins.

### Design Principles

- Identify the features needed in each iframe.
- The top-level header only lists origins that may be granted permission.
- Each iframe only receives the features it needs via `allow`.
- If there are multiple embed levels, verify delegation along every edge in the tree.
- Do not grant broad permissions at a parent frame just so a single child frame can function.

## 8. Permissions Policy Is Not a Permission Prompt

Permissions Policy and user-granted permissions are two separate layers:

| Layer | Decision Maker | Example |
| --- | --- | --- |
| Permissions Policy | Website via response header and iframe `allow` | Host denies camera to an iframe |
| User permission | User via browser prompt/settings | User denies camera |
| Secure context | Browser evaluating the environment | API only works on HTTPS or localhost considered secure |
| API-specific requirement | Browser and API | Requires user gesture, available device, or state condition |

An allowing policy does not mean the browser skips the prompt. A blocking policy means the user cannot use a prompt to re-enable a feature forbidden to the document.

### The Permissions API Does Not Replace Permissions Policy

JavaScript can query the state of certain permissions via `navigator.permissions.query()`. For example:

    const result = await navigator.permissions.query({
      name: "geolocation"
    });

    console.log(result.state);

Values can be `granted`, `denied`, or `prompt` depending on the permission and browser. This API describes the permission state provided by the browser; it does not replace configuring Permissions Policy.

Do not use a single query result as proof that the header has been applied correctly. Inspect response headers, iframe delegation, and test calling the API in target browsers.

## 9. Distinguishing Permissions Policy from CSP, CORS, and Sandbox

| Mechanism | Primary Question | Example |
| --- | --- | --- |
| Permissions Policy | Which browser APIs may a document/iframe use? | Block camera or geolocation |
| Content Security Policy | Under what rules may the page load resources and execute scripts? | script-src, frame-src |
| CORS | May JavaScript read cross-origin responses? | Access-Control-Allow-Origin |
| iframe sandbox | What execution and interaction capabilities is the frame restricted from? | Block scripts, forms, popups via tokens |
| Same-Origin Policy | Which origins' DOM/data may a script read? | Prevent arbitrary cross-origin DOM reads |

### Permissions Policy and CSP

CSP `frame-src` controls which iframe sources the page is allowed to load. Permissions Policy controls which browser features the document or iframe is allowed to use.

    Content-Security-Policy: default-src 'self'; frame-src https://maps.example.test
    Permissions-Policy: geolocation=(self "https://maps.example.test")

Both headers complement each other: CSP allows loading the map frame; Permissions Policy allows the map origin to use geolocation if the iframe is also delegated.

### Permissions Policy and CORS

CORS does not grant camera or location permissions. It controls reading cross-origin responses through networking APIs. An iframe can be delegated geolocation while still not being allowed to read cross-origin API responses if CORS does not allow it.

### Permissions Policy and iframe Sandbox

`sandbox` restricts certain frame behaviors, while Permissions Policy restricts usable features. If an iframe has both `sandbox` and `allow`, the browser must satisfy both sets of rules.

Do not remove `sandbox` just because `camera` is needed; configure sandbox tokens and delegation according to actual requirements.

## 10. Selecting Features and Allowlists Using Least Privilege

| Feature | Risk if Granted Too Broadly | Suggested Baseline |
| --- | --- | --- |
| camera | Captures video/surroundings | Block if unused; grant only to video calling apps |
| microphone | Captures audio | Block if unused; grant only to meeting rooms |
| geolocation | Exposes user location | Grant only to maps/location-based services |
| display-capture | Shares screen contents | Grant only to meeting or support services that require it |
| fullscreen | Occupies full screen and causes UI confusion | Grant only to players/games that need it |
| usb | Accesses supported USB devices | Block if there is no hardware workflow |
| autoplay | Auto-plays media affecting UX | Grant only if product needs it and browser supports it |

Directive names and support vary by browser. Cross-check the feature list in MDN and compatibility tables before using them in production.

### Baseline for Applications Not Needing Sensitive Features

    Permissions-Policy: camera=(), microphone=(), geolocation=(), display-capture=(), usb=()

### Baseline for Applications with Partner Video Calls

    Permissions-Policy: camera=(self "https://meet.example.test"), microphone=(self "https://meet.example.test"), geolocation=(), display-capture=()

Iframe:

    <iframe
      src="https://meet.example.test/room"
      title="Video meeting"
      allow="camera; microphone">
    </iframe>

Grant camera/microphone only to the verified meeting origin. Do not grant geolocation if the meeting functionality does not need location.

## 11. Deploying Permissions-Policy on the Server

### Nginx

Example blocking unused features:

    server {
        listen 443 ssl;
        server_name app.example.test;

        add_header Permissions-Policy "camera=(), microphone=(), geolocation=(), display-capture=(), usb=()" always;

        location / {
            proxy_pass http://application;
        }
    }

Example allowing a meeting service:

    add_header Permissions-Policy "camera=(self \"https://meet.example.test\"), microphone=(self \"https://meet.example.test\"), geolocation=()" always;

Check `add_header` inheritance rules between `server` and `location`. Avoid having CDNs, reverse proxies, and applications emit conflicting policies simultaneously.

### Node.js / Express

    import express from "express";

    const app = express();

    app.use((req, res, next) => {
      res.setHeader(
        "Permissions-Policy",
        [
          "camera=()",
          "microphone=()",
          "geolocation=()",
          "display-capture=()",
          "usb=()"
        ].join(", ")
      );
      next();
    });

If a route needs camera/microphone, emit a separate policy for that route's response and inspect every embedded iframe. Do not enable a feature globally just because a single page needs it.

### Java / Spring Security

The header can be added via `StaticHeadersWriter`:

    import org.springframework.context.annotation.Bean;
    import org.springframework.security.config.annotation.web.builders.HttpSecurity;
    import org.springframework.security.web.SecurityFilterChain;
    import org.springframework.security.web.header.writers.StaticHeadersWriter;

    @Bean
    SecurityFilterChain securityFilterChain(HttpSecurity http) throws Exception {
        http.headers(headers -> headers.addHeaderWriter(
            new StaticHeadersWriter(
                "Permissions-Policy",
                "camera=(), microphone=(), geolocation=(), display-capture=(), usb=()"
            )
        ));

        return http.build();
    }

This is a static header configuration example. Spring Security APIs can differ by version; verify dependencies and actual application responses.

## 12. Testing with Chrome DevTools

Test on HTTPS staging or localhost. Camera, microphone, and geolocation typically require a secure context; do not conclude a policy is wrong just because a test page runs over insecure HTTP.

### Step 1 — Verify the Response Header

1. Open the page in the browser.
2. DevTools → Network.
3. Select the main document.
4. Inspect Response Headers.
5. Confirm `Permissions-Policy` matches the server configuration.
6. Check the iframe's response if the iframe has its own policy.

### Step 2 — Test Blocking Camera and Microphone

Serve the header in staging:

    Permissions-Policy: camera=(), microphone=()

Try calling the API:

    try {
      await navigator.mediaDevices.getUserMedia({
        video: true,
        audio: true
      });
    } catch (error) {
      console.log(error.name, error.message);
    }

Observe the Console and API errors. When the policy blocks them, the browser should not let the document use the features even if the user previously granted permission in settings.

### Step 3 — Test Geolocation

Header:

    Permissions-Policy: geolocation=()

Test:

    navigator.geolocation.getCurrentPosition(
      (position) => console.log(position.coords.latitude),
      (error) => console.log(error.code, error.message)
    );

Do not log real user coordinates or send them to test systems.

### Step 4 — Test iframe Delegation

Parent response:

    Permissions-Policy: geolocation=(self "https://maps.example.test")

HTML:

    <iframe
      src="https://maps.example.test/embed"
      title="Map"
      allow="geolocation">
    </iframe>

Verify:

1. The frame matches the exact origin declared in the header.
2. The `iframe` has the appropriate `allow` attribute.
3. The browser runs in a secure context.
4. The user has granted location permission if the browser requests it.
5. Try removing `allow` or removing the origin from the header and confirm the feature is blocked.

### Step 5 — Test Nested iframes

Create parent → child → grandchild. Delegate the feature on each required iframe. Then place a blocking policy on the child and confirm the grandchild cannot re-enable it on its own.

### Test Matrix

| Test Case | Setup | Expected Result |
| --- | --- | --- |
| Feature blocked in header | camera=() | Document and child frames cannot use camera |
| Same-origin feature | geolocation=(self) | Same-origin document is allowed by policy |
| Unlisted cross-origin | geolocation=(self) | Different-origin frame is not granted |
| Listed and delegated cross-origin | Origin in header + iframe allow | Frame can use API if other conditions allow |
| Header allows but iframe lacks allow | Feature not delegated to frame | Frame receives no permissions beyond applicable default policy |
| Parent blocks, child allows | Parent geolocation=() | Child remains blocked |
| User denies permission | Policy allows | API still does not receive data |
| Insecure HTTP | Feature requires secure context | API may be unavailable even if policy allows |
| Browser does not support directive | Header contains unsupported feature | Must not assume policy is enforced |

## 13. Reporting and Observing Violations

Some browsers support reporting Permissions Policy violations via the Reporting API or in-page observation. Reporting support and syntax can vary by browser and version.

If deploying reporting:

- Define `Reporting-Endpoints` according to mechanisms supported by the browser.
- Check the `report-to` directive in current documentation.
- Do not send location, camera, microphone, or sensitive payloads in reports.
- Treat reports as diagnostic signals, not complete proof that all browsers enforce the policy.

DevTools Console and real API testing remain necessary. Do not rely solely on the absence of reports to conclude the policy has no violations.

## 14. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking an allowing header means the user already granted permission | API may still show a permission prompt or be denied | Check both policy and user permission |
| Using wildcard for camera/microphone | Any iframe could be granted the feature | Allowlist specific origins |
| Thinking iframe `allow` overrides parent header | Child frame cannot re-enable feature blocked by ancestor | Check policy at every ancestor |
| Copying header syntax into `allow` | Syntax error because the two mechanisms differ | Use the specific syntax for iframe `allow` |
| Thinking `self` includes all subdomains | Mistakenly allows origins or misunderstands scope | Match exact origin |
| Omitting sensitive features | Default allowlists differ by directive | Set explicit policy for features needing restriction |
| Checking only top-level document | Misses permissions delegated to iframes | Inspect the entire frame tree |
| Thinking Permissions API replaces header | Cannot control frame permissions | Use `Permissions-Policy` and test in practice |
| Confusing CSP `frame-src` with Permissions Policy | Can load iframe but API is still blocked or vice versa | Use the right mechanism for the right question |
| Trusting every browser supports every directive | Policy may be ignored in older browsers | Check compatibility and fallbacks |
| Enabling a feature globally because one page needs it | Opens unnecessary permissions to other pages | Serve route-specific headers and delegate to the right iframe |

## 15. Review Questions

**Question 1.** What does Permissions Policy control?

**Answer:** It restricts which specific browser features a document and iframes are allowed to use, such as camera, microphone, or geolocation.

**Question 2.** Does a header allowing `camera` mean the user no longer needs to grant permission?

**Answer:** No. The policy only allows the website to use the feature; the browser may still ask the user for permission and enforce secure context along with API conditions.

**Question 3.** Can a `camera=()` header be re-opened by `iframe allow="camera"`?

**Answer:** No. An ancestor's policy has blocked the feature; a child iframe cannot expand that permission.

**Question 4.** Do the HTTP header and iframe `allow` use the same syntax?

**Answer:** No. The header uses an allowlist in parentheses, e.g., `geolocation=(self "https://maps.example.test")`; iframe `allow` uses its own syntax, e.g., `allow="geolocation 'src'"`.

**Question 5.** Why is it necessary to test nested iframes?

**Answer:** Each ancestor can restrict or delegate a feature. A frame blocked mid-tree cannot re-enable it for descendants.

**Question 6.** Does Permissions Policy replace CSP or CORS?

**Answer:** No. Permissions Policy controls browser features; CSP controls resources and execution; CORS controls cross-origin response reading permissions.

**Question 7.** Does an iframe delegated `geolocation` always receive location data?

**Answer:** No. The browser may still require user permission, a secure context, and other API conditions.

## 16. Summary

**Permissions Policy** enables websites to restrict powerful browser features at the document level and selectively delegate them to iframes. Use the HTTP response header to set maximum origin-based boundaries; use the `allow` attribute on individual iframes to grant only the necessary features.

Policies are inherited through the browsing context tree, and a child frame cannot re-enable a feature blocked by an ancestor. The HTTP header syntax differs from the iframe `allow` syntax, and default allowlists vary by feature and browser, so declare sensitive permissions explicitly and test on target browsers.

Permissions Policy does not replace user-granted permissions, secure contexts, CSP, CORS, or iframe `sandbox`. Apply least privilege, minimize wildcards, inspect all nested frames, and verify actual API behavior before release.

## References

1. [W3C — Permissions Policy](https://www.w3.org/TR/permissions-policy/): policy specification, HTTP header, iframe `allow`, and inheritance.
2. [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): concepts, allowlist syntax, default allowlists, and iframe examples.
3. [MDN — Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy): response header configuration and feature-blocking examples.
4. [MDN — HTMLIFrameElement.allow](https://developer.mozilla.org/en-US/docs/Web/API/HTMLIFrameElement/allow): the `allow` attribute and how it narrows header policies.
5. [Chrome for Developers — Control browser features with Permissions Policy](https://developer.chrome.com/docs/privacy-security/permissions-policy): delegation examples and controlling features in iframes.
