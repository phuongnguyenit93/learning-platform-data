# Permissions-Policy for Camera, Microphone, and Browser Features

## 1. The Problem: Applications Need Browser Features While Restricting Permissions

In the **SPRING_SECURITY_HTTP_PROTECTION** module, we implement multiple Spring Security HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session protection for both **Servlet** and **Reactive/WebFlux**. In the **Browser Permissions and Isolation** chapter, the **Permissions-Policy** topic focuses on the question: *which web documents are allowed to use sensitive browser APIs, and can they be used inside iframes?*

Suppose an online learning platform has:

- `/courses/42` which only displays content and **needs neither camera nor microphone**.
- `/meeting/room` where learners join live classes and **may need camera and microphone**, after the user consents.
- `/meeting/embedded` which embeds an iframe calling a conferencing service at `https://call.partner.example`.
- `/admin/reports` which does not need geolocation, camera, or microphone.

Without clear classification, JavaScript loaded on a page could attempt to call sensitive APIs that the product does not need at all. This is especially concerning when a page integrates scripts, widgets, or iframes from external systems. **Permissions-Policy** helps the server set an **upper bound** on which browser capabilities may be provided to the document and child frames.

Example policy blocking three feature groups:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

This is an **HTTP response header**. In browsers supporting the relevant directives, a document within the policy's scope is disallowed from using camera, microphone, or geolocation, even if JavaScript attempts to call the API.

**Permissions-Policy is not a user permission prompt.** A policy allowing a feature **does not mean** the user has consented, the operating system has granted permission, the device exists, or the API can be called from any context.

### Learning Objectives

After this lesson, you will be able to:

1. Understand the feature-restriction model of `Permissions-Policy` and how it works alongside user permissions.
2. Write the correct syntax for `camera`, `microphone`, `geolocation`, and other feature directives.
3. Distinguish **page-level** policies, **iframe inheritance conditions**, and the `allow` attribute.
4. Configure **Spring Security Servlet** and **Reactive/WebFlux**, denying by default and opening narrow per-route exceptions.
5. Test HTTP headers, verify API availability in the browser, and diagnose issues when integrating video-conferencing widgets.

## 2. What Does Permissions-Policy Actually Control?

`Permissions-Policy` (previously commonly known through the **Feature-Policy** mechanism) allows a document to specify which **browser features** may be used in certain contexts. Manageable features include:

| Directive | Commonly related capability | Example use case |
| --- | --- | --- |
| `camera` | Using the camera via APIs such as `getUserMedia` | Video classes, QR scanning with camera. |
| `microphone` | Using the microphone via APIs such as `getUserMedia` | Audio recording, video conferencing. |
| `geolocation` | Accessing geographic location via the Geolocation API | Maps or location-based services. |
| `display-capture` | Screen capture/sharing capability via related APIs | Presenting in meetings, where the browser supports the policy. |
| `fullscreen` | Switching content into fullscreen mode | Lecture players, embedded videos. |
| `autoplay` | Autoplaying media content under applicable conditions | Videos / media materials. |
| `clipboard-read`, `clipboard-write` | Clipboard-related capabilities | Copy/paste via security-gated APIs. |
| `payment`, `usb`, `serial` | Specialized APIs | Payments, hardware devices, specialized business apps. |

**The list of directives, default values, and support levels vary across browsers and versions.** A directive not yet supported by a browser may be ignored; a single header should not be treated as proof that every feature is locked down on all clients. When deploying, select only the features that truly apply and **check compatibility tables for the supported browser set**.

Permissions-Policy supports the principle of **document-level least privilege**: pages that do not need the camera are not granted camera capability; meeting pages that need it open it with limits. However, this policy **cannot eliminate XSS risks** or guarantee that same-origin scripts are always trustworthy. If a page is allowed to use the camera and malicious script runs in that exact context, other script protections, access controls, and behavioral controls are still needed.

## 3. Three Layers Required Before Camera/Microphone Work

For a conferencing page to successfully call `navigator.mediaDevices.getUserMedia(...)`, at least the following must be satisfied:

1. **Permissions-Policy** allows the feature in the document executing the code.
2. **API and browser rules** permit use from the current context. For example, camera/microphone via `getUserMedia` require a **secure context**; HTTPS is mandatory in real deployments, while `localhost` is typically treated by browsers as potentially trustworthy for development.
3. **The user and operating system** grant permission. The browser may display a prompt, remember a previous decision, block due to privacy settings, or report that no device is available.

```mermaid
flowchart TD
    A["Page calls getUserMedia()"] --> B{"Does Permissions-Policy<br/>allow camera/mic?"}
    B -- "No" --> X["API is not permitted"]
    B -- "Yes" --> C{"Secure context and<br/>API conditions met?"}
    C -- "No" --> Y["API unavailable<br/>or request fails"]
    C -- "Yes" --> D{"User/OS grant permission<br/>and device ready?"}
    D -- "No" --> Z["Denied or device error reported"]
    D -- "Yes" --> E["Can receive media stream"]
```

A policy is a **maximum limit**, not an action that automatically turns on the camera. A permission prompt **failing to appear** may be because the policy blocked it, browser settings blocked it, the page is insecure, or the API is unavailable. Conversely, `camera=(self)` does not make the browser skip asking the user.

### Distinguishing Easily Confused "Permission" Groups

| Mechanism | Primary concern | Cannot replace |
| --- | --- | --- |
| `Permissions-Policy` | Which documents/origins may use browser features | User and OS consent. |
| Browser camera/microphone prompt | Whether the user allows the app to access the device | Policy boundaries for iframes and documents. |
| `Content-Security-Policy` (CSP) | Restricting sources for scripts, frames, resources, and related behaviors | User camera/microphone permissions. |
| CORS | Whether cross-origin JavaScript may read certain responses | Camera/microphone access rights. |
| `X-Frame-Options` / CSP `frame-ancestors` | Who may embed a document in a frame | API usage permissions of the document once embedded. |
| Spring Security authentication/authorization | Whether a user may access URLs and business actions | Browser hardware permissions. |

A successful API request or an HTTP `200` response does not prove the camera can be turned on. Conversely, an application cannot "grant camera permission from the backend" merely by returning an extra header.

## 4. Header Syntax: Allowed Origin Lists

`Permissions-Policy` uses a syntax based on **Structured Fields**. Each directive has the form `feature=allowlist`; directives are separated by commas.

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

| Syntax | Interpretation |
| --- | --- |
| `camera=()` | Disallows documents/contexts within policy scope from using the camera. |
| `camera=(self)` | Allows camera for sources matching the document's `self`, subject to inheritance constraints. |
| `camera=("https://call.partner.example")` | Specifies an origin allowed to use the camera; the main document itself might not be in this allowlist if it has a different origin. |
| `camera=(self "https://call.partner.example")` | Allows the same-origin document and one listed partner origin. |
| `microphone=(self)` | Allows microphone within `self` scope, while still requiring API conditions and user permission. |
| `geolocation=()` | Blocks the Geolocation API under policy when the directive is supported. |
| `camera=*` | Opens camera capability to origins within scope without restricting via an origin allowlist; **should not be used as a default**. |

**Different syntax from CSP:** for Permissions-Policy, use `camera=()` or `camera=(self)`, **not** `camera 'none'` or `camera 'self'` like CSP source expressions. In this header, specific origins are enclosed in double quotes, e.g., `"https://call.partner.example"`.

A few notes:

- `self` is a keyword without double quotes in `Permissions-Policy` header examples.
- An allowlist does not automatically mean "all subdomains". List only verified origins; `https://call.partner.example` differs from `https://chat.call.partner.example`.
- The origin of an HTTP(S) URL is determined by **scheme, host, and port**. During testing, `localhost:8080` and `localhost:9090` are different origins even though the host matches.
- If a directive is omitted, the browser applies the **default corresponding to that feature**. There is no single universal default for all features; do not assume that configuring `camera` automatically blocks `microphone`.
- Not every device-related API falls under the same directive: screen sharing uses its own mechanism and directive in supporting browsers; `camera=()` cannot be assumed to ban all screen recording/capture capabilities.

## 5. Designing Policies for an Online Learning Application

Suppose the application runs at `https://learn.example.com`, with an external video conferencing service at `https://call.partner.example`.

### 5.1. Pages Not Needing Camera and Microphone

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Apply to HTML documents such as regular course pages, account pages, or dashboards that do not use those features. When enforced in a supporting browser, even JavaScript attempting to call the camera in this document is denied access to the API.

### 5.2. Meeting Pages Using Camera/Microphone on the Same Origin

```http
Permissions-Policy: camera=(self), microphone=(self), geolocation=()
```

The policy allows documents of the current origin to use camera/microphone when other conditions are met. **It does not tell the browser to turn on the camera automatically**, nor does it grant permission to arbitrary cross-origin iframes.

### 5.3. Meeting Pages Containing a Partner Iframe

The `/meeting/embedded` page needs to embed:

```html
<iframe
  src="https://call.partner.example/rooms/42"
  title="Online Classroom"
  allow="camera; microphone"
  width="960"
  height="620">
</iframe>
```

The policy configured on the **parent page** response could be:

```http
Permissions-Policy: camera=(self "https://call.partner.example"), microphone=(self "https://call.partner.example"), geolocation=()
```

**For a cross-origin frame to use camera/microphone**, you must not only list the partner origin in the parent page's header, but also configure appropriate delegation via the **iframe's `allow` attribute**. Constraints in the partner frame's own response (if any), inherited policies, HTTPS, browser settings, and user permissions must still all be satisfied.

For instance, adding an origin to the parent header while forgetting `allow`, or adding `allow` while the parent sends `camera=()`, can both cause the feature to fail. **The header and iframe attribute cooperate to restrict permissions, not to let one side override a prohibition from the other.**

### 5.4. Three Comparison Cases

| Header sent by parent page | What does the iframe have? | Policy restriction outcome |
| --- | --- | --- |
| `camera=()` | `allow="camera"` | Blocked by parent header; `allow` cannot unlock a prohibited capability. |
| `camera=(self)` | **Cross-origin** iframe with `allow="camera"` | External origin is not in the allowlist; still blocked. |
| `camera=(self "https://call.partner.example")` | Iframe from `call.partner.example` with `allow="camera; microphone"`, microphone also declared appropriately | Policy-wise permitted; still depends on browser, user permission, and API conditions. |

Do not confuse `allow="camera; microphone"` with auto-enabling devices or bypassing permission prompts. It is **delegating permission to use APIs inside the frame** subject to existing constraints.

## 6. Policy Inheritance Between Top-Level Pages and Iframes

`Permissions-Policy` on the top-level page sets the ceiling of features that can propagate down to frames. A child document's policy can **restrict further**, but cannot unlock a feature prohibited by an ancestor.

```mermaid
flowchart TD
    A["Parent response:<br/>Permissions-Policy camera=(self partner)"] --> B["Iframe container policy:<br/>allow='camera; microphone'"]
    B --> C["Child document response:<br/>own policy if present"]
    C --> D{"Inherited limits and<br/>child's own policy allow?"}
    D -- "No" --> E["Camera/mic unavailable<br/>by policy"]
    D -- "Yes" --> F["Proceed to check secure context,<br/>user permission, and device"]
```

Common error example:

```http
Permissions-Policy: camera=(), microphone=()
```

If this is the parent page's response, a nested iframe **cannot fix it** by adding:

```html
<iframe src="https://call.partner.example/room"
        allow="camera; microphone"
        title="Video call"></iframe>
```

To allow selectively, **adjust the policy of the specific parent page designed for meetings**; do not delete `Permissions-Policy` across the whole app, and do not use allowlist `*` when only one valid partner origin exists.

If frames are nested across multiple levels, inspect **every inherited policy across each level**. An outer shell blocking the camera can also prevent an inner meeting widget from accessing the camera, even if the immediate iframe wrapping the widget has the right `allow` attribute.

### Permissions-Policy Does Not Replace Anti-Framing Policies

A document at `https://call.partner.example/room` may simultaneously:

- Allow camera when delegated.
- Refuse to be embedded in an iframe by origins not in CSP `frame-ancestors`.
- Require a valid session or be affected by third-party cookie rules.

If an iframe **does not render**, first check XFO/CSP `frame-ancestors` and CSP `frame-src`, routes/redirects; only then check camera/microphone. **Do not adjust device permissions to fix clickjacking or frame-blocking issues.**

## 7. Spring Security Servlet: Configuring Permissions-Policy

Spring Security Servlet uses `HttpSecurity` and `SecurityFilterChain`. Spring Security's default security headers typically **do not automatically add Permissions-Policy with a specific allowlist**; the application must choose an appropriate policy and configure it explicitly.

With Spring Security supporting the `permissionsPolicy` DSL:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class SecurityConfig {

    @Bean
    SecurityFilterChain webSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .permissionsPolicy(policy -> policy
                    .policy("camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

Response for pages passing through the chain:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

`authenticated()` only illustrates an access rule; a real application still needs login and authorization. These configuration examples use the **modern Spring Security** API; when a project uses a different version, verify what API/header writer the pinned version actually provides instead of blindly copying a DSL snippet.

### Separating Meeting Pages and the Rest with Two Chains

Do not allow camera across the entire website if only `/meeting/**` needs the feature. The following example **replaces** the single-chain example above; do not register overlapping chains from both patterns simultaneously in the same application:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableWebSecurity
public class ScopedPermissionsPolicyConfig {

    @Bean
    @Order(1)
    SecurityFilterChain meetingPages(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/meeting/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .permissionsPolicy(policy -> policy.policy(
                    "camera=(self \"https://call.partner.example\"), " +
                    "microphone=(self \"https://call.partner.example\"), " +
                    "geolocation=()")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain otherPages(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .permissionsPolicy(policy -> policy
                    .policy("camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

Here:

1. `securityMatcher("/meeting/**")` determines **the chain that writes different headers** for meeting responses.
2. `@Order(1)` places the specific chain before the path-unrestricted default chain.
3. `.authorizeHttpRequests(...)` decides access permissions, **it does not automatically create a Permissions-Policy exception**. A `requestMatchers(...)` used purely for authorization is not equivalent to a chain selecting different headers.
4. The meeting chain **only opens camera/microphone** for `self` and the partner origin. `geolocation` remains denied.
5. The default chain blocks those three features, including for any new URLs outside the `/meeting/**` group.

**Design note:** If only `/meeting/embedded` needs the partner iframe, you do not have to set the permissive policy across all of `/meeting/**`. You can use a narrower matcher, such as `/meeting/embedded`, or split internal meeting pages from iframe-based meeting pages into separate chains. Each exception should match actual need.

## 8. Spring Security Reactive / WebFlux

In WebFlux, `ServerHttpSecurity` and `SecurityWebFilterChain` produce response headers. The policy received by the browser **is still the exact same HTTP header** as on Servlet.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfig {

    @Bean
    SecurityWebFilterChain webSecurity(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .permissionsPolicy(policy -> policy
                    .policy("camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

If per-path exceptions are needed, use two ordered chains with specific matchers:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ScopedReactivePermissionsPolicyConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain meetingPages(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/meeting/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .permissionsPolicy(policy -> policy.policy(
                    "camera=(self \"https://call.partner.example\"), " +
                    "microphone=(self \"https://call.partner.example\"), " +
                    "geolocation=()")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain otherPages(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .permissionsPolicy(policy -> policy
                    .policy("camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

This is an **alternative** to the single-chain Reactive example. As in Servlet, the configuration API must be compatible with the Spring Security version in use; if a version lacks the `permissionsPolicy` DSL, choose the header writer mechanism provided by that version and test the response rather than removing headers completely or broadening default permissions.

## 9. Hands-on: Comparing Blocking and Allowing Policies

Run this in a test environment you control, without using real data or recording video/audio without the user's knowledge.

Suppose the application runs at `http://localhost:8080` and serves two pages:

| URL | `Permissions-Policy` response |
| --- | --- |
| `/courses/demo` | `camera=(), microphone=(), geolocation=()` |
| `/meeting/demo` | `camera=(self), microphone=(self), geolocation=()` |

Locally, `localhost` is typically treated by browsers as **potentially trustworthy** for certain security APIs, but **production must use HTTPS** and be tested against a real HTTPS origin.

### 9.1. Inspecting Policy via JavaScript (Without Turning On Devices)

In the DevTools Console on each page:

```javascript
const policy = document.permissionsPolicy ?? document.featurePolicy;
if (policy && typeof policy.allowsFeature === "function") {
  console.log("Camera:", policy.allowsFeature("camera"));
  console.log("Microphone:", policy.allowsFeature("microphone"));
  console.log("Geolocation:", policy.allowsFeature("geolocation"));
} else {
  console.log("Policy inspection API is unavailable in this browser");
}
```

The API names reflect the evolution from Feature Policy to Permissions Policy, and **not all browsers support this inspection method**. A result of `allowsFeature("camera") === true` only signals that **the policy does not block the feature**; it does not mean the user granted permission or the camera can be turned on.

On `/courses/demo`, if the browser enforces the policy, camera and microphone should be restricted. On `/meeting/demo`, the policy can permit both features; granting permission remains independently controlled.

### 9.2. Attempting Camera Access on Explicit User Action

The following test button **must only be clicked by a participant who has consented to testing**. On success, stop all tracks immediately so the camera/microphone are not kept active:

```html
<button id="testMedia" type="button">
  Test camera/microphone permission
</button>
<pre id="result" aria-live="polite"></pre>

<script>
document.getElementById("testMedia").addEventListener("click", async () => {
  const result = document.getElementById("result");
  if (!navigator.mediaDevices?.getUserMedia) {
    result.textContent = "getUserMedia is unavailable or context is not secure";
    return;
  }

  let stream;
  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: true
    });
    result.textContent = "Permitted; test stream stopped";
  } catch (error) {
    result.textContent = "Could not obtain stream: " + error.name;
  } finally {
    if (stream) {
      stream.getTracks().forEach(track => track.stop());
    }
  }
});
</script>
```

**Do not treat `NotAllowedError` as sole proof of a Permissions-Policy failure.** This error can reflect a policy block, user denial, OS permissions, browser settings, or other mechanisms. Always combine checking the policy, response headers, and Console. The absence of a device can also lead to other errors such as `NotFoundError`.

If automated tests are needed in CI, prefer checking **headers and policy state via browser APIs**, or using fake media devices in an isolated test environment. Avoid automatically activating real user cameras/microphones.

## 10. Testing Same-Origin and Cross-Origin Iframes

In a development environment, create two parent pages:

- **Same-origin parent page** at `http://localhost:8080/meeting/embedded`.
- **Cross-origin parent page** at `http://localhost:9090/host.html`, wishing to embed a widget at `http://localhost:8080/meeting/demo`.

For the parent page on 8080, if the widget is same-origin and the parent allows camera by policy:

```html
<iframe
  src="/meeting/demo"
  title="Internal Meeting"
  allow="camera; microphone">
</iframe>
```

For the parent page on 9090, to delegate to the widget on 8080, **page 9090 itself must allow origin 8080 in the parent page's Permissions-Policy**, while the iframe has the matching `allow`:

```http
Permissions-Policy: camera=("http://localhost:8080"), microphone=("http://localhost:8080")
```

```html
<iframe
  src="http://localhost:8080/meeting/demo"
  title="Cross-Origin Meeting"
  allow="camera; microphone">
</iframe>
```

The child page on 8080 is still subject to **the child response's own policy** and inheritance constraints. If the child page itself returns `camera=()`, it still cannot use the camera. If the browser refuses to display the iframe due to CSP `frame-ancestors`, the camera test is meaningless until the embedding issue is resolved.

### Testing Matrix

| Parent response / iframe | Child response | Policy expectation |
| --- | --- | --- |
| Parent `camera=()`, iframe `allow="camera"` | Child allows camera | Still blocked by parent. |
| Parent allows only `self`, cross-origin iframe | Child allows camera | Blocked because external origin is not in parent's allowlist. |
| Parent allows child origin, iframe has `allow="camera"` | Child does not block camera | Valid policy-wise, though HTTPS/permissions/device are still required. |
| Parent allows child origin, but iframe lacks proper delegation | Child does not block camera | May be blocked due to missing container delegation. |
| Parent allows child origin and iframe has `allow` | Child `camera=()` | Child further restricts; camera remains blocked. |

In supporting browsers, use the policy-inspection API **inside the child document** to verify the effective restriction there. Do not infer purely from the presence of `allow` in the parent HTML.

## 11. MockMvc and WebTestClient: Testing Response Headers

Server-side tests should confirm that **routes not needing devices always return a blocking policy**, while meeting routes receive the intentional policy. The examples assume controllers/handlers return `200 OK` and user `learner` has access; `spring-security-test` and appropriate test fixtures are required.

### 11.1. Servlet — MockMvc

```java
mockMvc.perform(get("/courses/42").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()"));

mockMvc.perform(get("/meeting/room").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Permissions-Policy",
        "camera=(self \"https://call.partner.example\"), " +
        "microphone=(self \"https://call.partner.example\"), " +
        "geolocation=()"));
```

This is an illustrative test body, requiring static imports `get`, `user`, `status`, and `header`. If the application configures extra headers at a proxy, MockMvc tests only observe what Spring Security produces in the test environment.

### 11.2. Reactive — WebTestClient

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/courses/42")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()");

webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/meeting/room")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Permissions-Policy",
        "camera=(self \"https://call.partner.example\"), " +
        "microphone=(self \"https://call.partner.example\"), " +
        "geolocation=()");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. In both Servlet and Reactive, also test routes **outside the exception matcher** such as `/meeting-old` or `/admin/users` to ensure camera/microphone permissions are not accidentally opened in the wrong area.

### 11.3. Checking HTTP Headers via curl

```bash
curl -i https://learn.example.com/courses/42
curl -i https://learn.example.com/meeting/room
```

When a request is unauthenticated, the server may return `302` or `401` instead of the target HTML. In that case, inspect the final response with a valid authenticated session via DevTools or an authorized test request. **`curl` only checks headers; it cannot verify permission prompts or browser enforcement of Permissions-Policy**.

## 12. Diagnosing Common Deployment Errors

### "Meeting page is allowed camera, yet no prompt appears"

Check whether the response has `camera=()` or another CSP/header added by a proxy; if it is an iframe, check **the policy of all ancestors** and the iframe's `allow` attribute. Next verify HTTPS/secure context, whether the user previously denied permission, OS permissions, and hardware devices. Do not infer solely from the `getUserMedia` error message.

### "Added `allow="camera; microphone"`, yet the widget does not work"

The `allow` attribute cannot override the parent page's header. If the parent sends `camera=()`, adding `allow` will not help. Permit the widget's origin in the **parent page's Permissions-Policy** with an appropriately narrow scope, and check `iframe.src` and the child page's policy.

### "Main app can use the camera itself, but an external iframe cannot"

`camera=(self)` primarily allows matching same-origin contexts; cross-origin iframes are not automatically allowed. Identify the widget's exact scheme/host/port and add the trusted origin in the parent page's policy if business requirements permit. Then use `allow="camera; microphone"` on the iframe and check the frame's own policy.

### "Blank iframe, no video visible"

Do not modify Permissions-Policy right away. First distinguish whether the iframe is not **rendering** due to CSP `frame-ancestors`/XFO or is rendering but unable to **acquire the camera**. Inspect the parent's `frame-src`, the child's `frame-ancestors`, post-redirect routes, session cookies, and the Console.

### "Works on localhost, fails on HTTPS production"

The production origin differs from the local source; an allowed origin must match the actual scheme/host/port. A proxy might add or override Permissions-Policy; an iframe might be wrapped by an extra shell page with a restrictive policy. Inspect **the final response reaching the browser** and the entire frame chain.

### "Sent Permissions-Policy, yet the feature still works in one browser"

Not every directive is implemented identically across all browsers. Identify the browser and version, check header syntax, how the policy is received, the API being used, and feature support status. If a directive is not yet supported by a browser, do not claim the barrier is enforced in that browser. You may need to restrict support and add other risk mitigations.

### "Blocked microphone and meeting audio stopped working completely"

This may be the **intended result of an overly broad configuration**. If `microphone=()` is applied to all pages, meeting pages are blocked too. Separate policies by route or verified iframe origin rather than degrading to `microphone=*` application-wide.

### "Only want to block camera in an external widget while keeping it for the main app"

Setting `camera=(self)` on the parent page can allow same-origin contexts to use the camera while withholding delegation from cross-origin iframes; however, verify which document the code and libraries actually invoke the API in. A third-party script running directly in the **same-origin parent document** is not automatically isolated like an iframe merely because it was loaded from another host. Combine CSP script restrictions, script supply-chain review, appropriate sandboxing/iframes, and authorization.

## 13. Designing Safely Together with Other HTTP Layers

Permissions-Policy is a **browser capability restriction** layer. A well-secured web application also needs other layers:

| Goal | Related measure | Role |
| --- | --- | --- |
| Prevent untrusted scripts | CSP `script-src`, dependency review, XSS defense | Reduces the chance of malicious code running in a capability-granted document. |
| Prevent unauthorized embedding | XFO, CSP `frame-ancestors` | Limits which websites may embed the document. |
| Restrict where a parent page loads iframes from | CSP `frame-src` | Controls frame sources created by the page. |
| Protect navigation metadata | `Referrer-Policy` | Limits source URL details sent via `Referer`. |
| Protect state-changing requests | CSRF tokens, authentication, authorization, `SameSite` cookies | Independent of camera/microphone permissions. |
| Protect connections and cookies | HTTPS, HSTS, `Secure`/`HttpOnly`, session management | Protects transport and sessions; camera/mic require a secure context. |
| Restrict device API rights | `Permissions-Policy` + user/OS permissions | Sets limits for documents and browser features. |

A page with `camera=()` **can still** contain XSS, CSRF, or data exposure bugs. A page with `camera=(self)` **must still** check user permissions, maintain transparent UI, and manage media streams properly. Do not view Permissions-Policy as a replacement for other controls in `SPRING_SECURITY_HTTP_PROTECTION`.

## 14. Scenario Exercises

**Exercise A — Public page not needing devices.** A static course page only renders articles and images. Write a `Permissions-Policy` withholding camera, microphone, and geolocation. If the page still loads videos from a CDN, why does blocking camera not mean blocking video playback?

**Exercise B — Internal meeting page.** The page `https://learn.example.com/meeting/room` needs to call `getUserMedia` from that document itself. Write an appropriate policy and explain why the browser might still deny access even when the policy permits it.

**Exercise C — Partner iframe.** The page `https://learn.example.com/meeting/embedded` embeds `https://call.partner.example/rooms/42`. The parent is sending `camera=(self), microphone=(self)`; the iframe has `allow="camera; microphone"`. Why might the widget fail? Propose adjustments to **both the parent header and the iframe attribute**, and list additional conditions that still must be checked.

**Exercise D — Error during testing.** A `getUserMedia({video:true})` call fails with `NotAllowedError`. Propose a diagnostic sequence to distinguish a policy block from user denial, an insecure context, lack of browser support, and OS permissions.

**Exercise E — Overly broad exception.** A project team set `Permissions-Policy: camera=*` site-wide just to fix the meeting page. Redesign two security chains for Servlet or WebFlux, add tests for routes outside `/meeting/**`, and describe how to inspect headers behind a reverse proxy.

**Hints:** A — use `camera=(), microphone=(), geolocation=()`; ordinary video playback does not require MediaDevices camera access. B — `camera=(self), microphone=(self)`, yet HTTPS, permission, and a device are still needed. C — include origin `"https://call.partner.example"` in the parent policy, keep `allow`, and check child response, frame ancestors, secure context, and user consent. D — combine `document.permissionsPolicy`/`featurePolicy`, Network, Console, browser, and OS permissions; do not conclude from the error name alone. E — use a narrow matcher for meeting pages, defaulting to `camera=(), microphone=()` on remaining routes.

## 15. Deployment Checklist and Conclusion

Before releasing a policy, confirm:

1. **Inventory of needed features:** which pages genuinely require camera, microphone, geolocation, or other features?
2. **Restrictive default:** do pages not needing devices have an explicit policy, without accidentally opening the entire site?
3. **Permitted origins:** if an iframe is cross-origin, does the allowlist specify the partner's exact scheme/host/port and include only approved origins?
4. **Iframe delegation:** are the `allow` attribute on the iframe, the child document's policy, and all ancestors compatible?
5. **HTTPS and user consent:** is production a secure context, is the consent flow transparent, are denials handled, and are streams stopped when unused?
6. **Verify at the right layer:** inspect `Permissions-Policy` headers on parent and child responses, CSP framing, and post-proxy requests.
7. **Multi-layer testing:** MockMvc/WebTestClient verify headers; browsers verify enforcement; do not activate real devices during automated tests without consent.
8. **Compatibility review:** supported browsers/versions must enforce the relevant directives; re-verify when upgrading Spring Security or browsers.

**Conclusion:** `Permissions-Policy` is the mechanism enabling Spring Security applications to set a **ceiling on browser feature access** at the document and iframe levels. For camera and microphone, `camera=(), microphone=()` denies where unnecessary; `camera=(self), microphone=(self)` or an explicit origin allowlist gives legitimate meeting pages **the opportunity to request permission**, rather than granting access automatically. Configuring per endpoint for Servlet and WebFlux, coordinating iframe `allow`, HTTPS, user consent, CSP/XFO, and testing in browsers yields a controlled defense model.

### References

- [MDN — Permissions-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy): header syntax, allowlists, and supported directives.
- [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): application across documents and iframes.
- [MDN — MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia): secure context, user permissions, and common errors.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring security headers for Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): security headers for WebFlux.
