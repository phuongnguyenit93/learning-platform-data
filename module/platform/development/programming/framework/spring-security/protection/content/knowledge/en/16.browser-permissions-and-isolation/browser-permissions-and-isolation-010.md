# Browser Support and Testing Graceful Degradation

## 1. The Problem: One Security Header, Multiple Browsers, Multiple Outcomes

In the **SPRING_SECURITY_HTTP_PROTECTION** module, learners implement Spring Security's HTTP and browser defense layers: CSRF, CORS, security headers, CSP, HSTS, HTTP firewall, and session management. In the **Browser Permissions and Isolation** chapter, this lesson focuses on two tasks often overlooked after configuring headers: **verifying that browsers actually support the policy** and **testing that the application degrades safely** when a capability is unavailable.

A training platform at `https://learn.example.com` has:

- A simulation page `/isolated/simulator` using parallel processing, potentially requiring `SharedArrayBuffer` and **cross-origin isolation**.
- `/auth/popup-launcher` opening a login popup with an external identity provider.
- `/classroom/live` using a partner iframe to stream video/audio.
- Content page `/courses/42` with images and videos from a CDN.
- Private API `/api/me` requiring a valid session and server-side permission checks.

The engineering team enables:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
Permissions-Policy: camera=(), microphone=(), geolocation=()
Referrer-Policy: strict-origin-when-cross-origin
```

Afterward, some machines on newer browsers run multi-threaded simulations, some run only the basic version, OAuth popups miss callbacks, and the classroom iframe renders yet cannot access the microphone. This **cannot be explained solely by whether a header is present or absent**.

We must distinguish:

1. **Did the server send the right policy?**
2. **Does the browser/version/context understand and enforce the policy?**
3. **Are the feature's preconditions met?** For example HTTPS, matching origin, user permissions, hardware, cookies, ancestor policies.
4. **Does the application handle missing capabilities properly?** Which cases can degrade legitimately and which must deny?
5. **Do tests prove real-world behavior**, or merely check response header strings?

### Learning Objectives

After this lesson, you will be able to:

- Build a **support matrix and behavior contract** for target browsers without relying on unverified claims of "supported since version X".
- Draw boundaries between **graceful degradation**, **progressive enhancement**, and **fail closed**.
- Write proper JavaScript **feature detection** for isolation and browser APIs; handle cases where policy introspection is unavailable.
- Configure per-route headers with **Spring Security Servlet and Reactive/WebFlux**.
- Build two-tier testing: **MockMvc/WebTestClient** for HTTP and **browser E2E** for behavior.
- Design rollouts, telemetry, and scoped rollbacks when changing COOP/COEP/CORP/CORS, Permissions-Policy, and Referrer-Policy.

## 2. "Supported" Has at Least Four Meanings

Never write in a security report: "`Cross-Origin-Embedder-Policy` is supported, so the system is secure" without specifying **what is supported**.

| Level | Question | Evidence |
| --- | --- | --- |
| **Header emission** | Do Spring Security/proxies send the expected value on the right responses? | MockMvc, WebTestClient, DevTools Network, final HTTP response. |
| **Syntax recognition** | Does the browser understand this header name, value, and directive? | Compatibility docs per browser/version; live checks on target browsers. |
| **In-context enforcement** | Does the browser enforce the policy on the specific resource type, iframe, popup, origin, and request mode? | Browser trials with positive/negative controls, Console, and Network. |
| **App remains usable** | Does the UI/flow fall back properly without losing security or data? | E2E, business tests, accessibility, error handling, and telemetry. |

For example, `Permissions-Policy: camera=()` may be sent accurately while an older browser **does not enforce the directive**. That is a **client-side control gap**, not proof the policy works. Conversely, a browser understanding `camera` might still deny opening the camera because the user declined, the OS disabled the device, or the page is not a secure context.

Similarly, `COOP: same-origin` may be enforced flawlessly by the browser while **breaking OAuth callbacks** because the app relies on `window.opener`. That is a **behavioral compatibility** issue, not evidence the header is unsupported.

### A Result Classification Rule

```text
Is header present?
  ├─ No → config / chain / proxy / response bug
  └─ Yes
      ├─ Browser unsupported → browser-side defense ineffective
      │                        or needs UI fallback / fail closed
      └─ Browser supported
          ├─ Preconditions unmet → HTTPS / permission /
          │                        origin / CORP / CORS / iframe issue
          └─ Conditions met
              ├─ Feature works → PASS
              └─ Feature broken → inspect app logic / SDK /
                                  session / redirects / other policies
```

**Do not treat every "not working" outcome as a successful security barrier.** An image failing to load with `404` does not prove CORP is blocking it; a popup failing to open due to a popup blocker does not prove COOP severed the opener.

## 3. Compatibility Matrix: Do Not Confuse Header Support with Feature Support

Support levels also depend on **browser engine**, specific version, user settings, mobile/desktop, private browsing modes, and embedding context. Never hard-code a table saying `Chrome = yes`, `Safari = no` for all time; policies and APIs evolve independently.

| Mechanism | What to check on real clients | Consequence if missing / divergent behavior |
| --- | --- | --- |
| **`Referrer-Policy`** | Is header enforced on navigations, subresource loads, and HTTPS downgrades? Is the chosen value recognized? | Source URLs may leak more detail than expected, or analytics lack data. |
| **`Permissions-Policy`** | Support for each directive like `camera`/`microphone`; header, iframe `allow`, policy inheritance. | Feature-blocking layer may be absent; or valid iframes cannot use APIs. |
| **`X-Permitted-Cross-Domain-Policies`** | Relevant only to certain legacy Adobe clients/plugins; not a modern web browser mechanism. | Has no effect on modern `fetch`/CORS; legacy policy file risks require separate handling. |
| **COOP** | `same-origin`, `same-origin-allow-popups`, popup/redirect/opener behavior. | May retain unintended window relationships or break login popups. |
| **COEP** | `require-corp`; `credentialless` if used; workers/iframes/resource graph. | Cross-origin resources get blocked, or browser never achieves isolation. |
| **CORP** | `same-origin`/`same-site`/`cross-origin` on `no-cors` requests; schemeful site distinctions. | Resources exposed to unintended embedding or blocked unexpectedly. |
| **CORS** | Preflight, ACAO responses, credentials, `Vary: Origin` caching, request modes. | Cross-origin APIs unreadable; or overly broad policy leaks data if backend authorization is flawed. |
| **CSP / frame policies** | `script-src`, `connect-src`, `frame-src`, `frame-ancestors`, XFO; directive support. | Widgets, SDKs, or iframes break; untrusted scripts may not be constrained as designed. |
| **`SharedArrayBuffer` / cross-origin isolation** | `isSecureContext`, `crossOriginIsolated`, API presence, and frame environment. | Multi-threaded simulation fails to run; requires basic mode or feature denial. |

### Data Sources and How to Record Findings

Before release, consult **MDN Browser Compatibility Data**, browser vendor documentation, and SDK compatibility notes; treat them as a **starting point**, not a substitute for testing on browser versions in your product's support matrix.

A verification record should contain:

```text
Feature: COEP require-corp + cross-origin isolation
Browser engine: Chromium / Firefox / WebKit / other browser
Browser version: <actual tested version>
OS/device: <actual test environment>
Context: top-level HTTPS, iframe, private browsing... (if applicable)
Expected policy: COOP same-origin; COEP require-corp
Expected behavior: basic mode or parallel mode per real capability
Observed headers: <exact response>
Observed behavior: <PASS/FAIL and evidence>
Owner/date: <owner / test date>
```

**Never assert specific versions without verifying.** In particular, Playwright running WebKit **is not identical** to testing actual Safari across all macOS/iOS versions; test real Safari whenever the product commits to supporting it.

## 4. Progressive Enhancement, Graceful Degradation, and Fail Closed

These three strategies are **not equivalent**.

### 4.1. Progressive Enhancement — Baseline Functionality First

The application is designed with a **safe baseline** execution path; advanced capabilities appear only when the browser meets requirements.

Simulation page example:

- **Basic mode:** runs sequentially or uses a non-shared-memory worker with an appropriate algorithm.
- **Parallel mode:** uses a multi-threaded algorithm requiring `SharedArrayBuffer` when the context satisfies cross-origin isolation.

Users can still complete lessons in basic mode when advanced capabilities are absent, yet the UI must never falsely claim the multi-threaded engine is running.

### 4.2. Graceful Degradation — Controlled Fallback

If an optional component (analytics, enhanced charts, camera on a regular study page) is unavailable, the application can:

- Keep primary content/functionality working.
- Display a clear message stating which feature is unavailable.
- Provide a verified alternative, such as loading a data table instead of an interactive chart.
- Emit telemetry containing no tokens/sensitive data so operations teams see impact.

**Degrading never means disabling security controls** just to stop UI error banners.

### 4.3. Fail Closed — When a Control Is Missing, Do Not Proceed

Certain functions **have no safe fallback**:

- Endpoints holding personal data must never drop authentication/authorization if a browser does not support CORP.
- State-changing APIs must never skip CSRF just because a client fails to send proper preflights.
- Features requiring isolation for security constraints must never silently re-enable when `crossOriginIsolated` is `false`.
- Pages requesting microphone access must never try to open hardware via workarounds bypassing policy/browser permissions.

In those cases, **block that specific feature**, explain why, and guide the user toward a supported environment or a secure alternative workflow.

| Missing capability | Acceptable degradation | What must never be done |
| --- | --- | --- |
| `SharedArrayBuffer` for advanced simulation | Run a basic-mode algorithm **not needing** `SharedArrayBuffer` if available and accurate. | Pretend parallel mode is running; enable sensitive APIs by bypassing safety gates. |
| Camera/microphone denied by user | Allow reading content, chatting, or passive listening if business logic permits. | Auto-reprompt endlessly; bypass permission checks. |
| OAuth popup loses opener | Use top-level redirect or protected server-side completion. | Drop `state`/PKCE, send tokens via `postMessage("*")`. |
| Optional CDN image or chart blocked by COEP | Serve same-origin images/assets or an approved static fallback. | Set `CORP: cross-origin` across all private APIs. |
| Third-party analytics breaks | Disable analytics alone while learning features continue running. | Turn off all CSP/COEP on sensitive pages. |
| Browser does not understand a mandatory security directive | Block sensitive workflow or restrict supported clients; preserve server permissions. | Rely on an unenforced header as proof of protection. |

## 5. Standardizing a Per-Feature "Behavior Contract"

Each feature needs a testable **behavior contract**. For example:

| Feature | Preconditions | When full capabilities exist | When missing | Security invariants to keep |
| --- | --- | --- | --- | --- |
| Parallel simulation | Secure context, cross-origin isolation, required APIs | Parallel mode; accurate results | Basic mode if valid alternative algorithm exists | Never run isolation-requiring features in non-isolated contexts. |
| OAuth login | IdP available, callback, cookies, `state`/PKCE | Session verified by backend | Top-level redirect or retry prompt | Never blindly trust popup payloads; never leak codes/tokens. |
| Video meeting | HTTPS, matching camera/mic policy, user consent, hardware | Media streaming with user consent | Audio-only/chat/view-only if supported by product | Never bypass device policies. |
| CDN charts | Matching CSP, COEP, CORP/CORS | Interactive chart | Table/text/same-origin asset | Never widen policies for private data. |
| Cross-origin API | Valid CORS, session/server permissions | Response readable by permitted origin | Error notice / fallback scenario | Never switch `fetch` to `no-cors` to read JSON; never loosen ACAO casually. |
| Outbound link referrer | Browser enforces policy and link metadata | `Referer` follows policy | Design URLs free of secrets; use `rel=noreferrer` where suitable | Never put tokens in URLs. |

In acceptance criteria, state clearly **what may degrade** (performance tier, charts, video option) and **what must never degrade** (authorization, CSRF, session confidentiality, OAuth validation).

## 6. Feature Detection for Cross-Origin Isolation

Never sniff `User-Agent` to guess whether code may use `SharedArrayBuffer`. **Inspect live capabilities and current context.**

JavaScript example usable inside `/isolated/simulator`:

```javascript
function detectParallelCapability() {
  const secureContext = window.isSecureContext === true;
  const isolated = window.crossOriginIsolated === true;
  const sabAvailable = typeof SharedArrayBuffer === "function";
  const workerAvailable = typeof Worker === "function";

  return {
    secureContext,
    isolated,
    sabAvailable,
    workerAvailable,
    parallelReady:
      secureContext && isolated && sabAvailable && workerAvailable
  };
}

const capabilities = detectParallelCapability();
console.table(capabilities);
```

**Avoid wrong inferences:**

- Having `COOP: same-origin` on a response is **insufficient** to conclude isolation was achieved.
- `crossOriginIsolated === true` is an essential live signal; still check specific APIs and engine requirements.
- `SharedArrayBuffer` is not a drop-in type substitute for `ArrayBuffer` in every algorithm; fallbacks must be **purpose-built execution paths**.
- Workers may be blocked by CSP `worker-src`, URL/script mode, or browser policy even when the `Worker` constructor exists.

### Choosing the Execution Path Explicitly

```javascript
const cap = detectParallelCapability();

async function startSimulation(input) {
  if (cap.parallelReady) {
    return startParallelEngine(input); // App-implemented function.
  }

  return startBasicEngine(input);      // Independent fallback algorithm.
}

const mode = cap.parallelReady ? "parallel" : "basic";
document.getElementById("engine-mode").textContent = mode;
```

This snippet **illustrates selecting the execution branch**, without implementing both engines. `startParallelEngine` and `startBasicEngine` must genuinely exist, be tested for **result correctness**, and be performance-monitored.

If no safe/equivalent basic mode can be built, the application should display a notice such as:

```text
Advanced simulation is unavailable in this browser or context.
Please use a supported browser version or select an alternative lesson.
```

Never silently run an isolation-requiring engine in a context missing prerequisites.

## 7. Do Not Confuse Policy Checks with Actual Granted Permissions

For camera/microphone, there are at least three layers:

1. **Permissions-Policy** permits the feature in the document/iframe at policy level.
2. **APIs and context** meet prerequisites: `navigator.mediaDevices`, secure context, browser conditions.
3. **User, OS, and hardware permissions** grant access and are available.

Some browsers provide:

```javascript
const policy = document.permissionsPolicy ?? document.featurePolicy;

function policyAllows(featureName) {
  if (policy && typeof policy.allowsFeature === "function") {
    return policy.allowsFeature(featureName);
  }
  return null; // Cannot be determined via this inspection API.
}

console.log("camera policy:", policyAllows("camera"));
console.log("microphone policy:", policyAllows("microphone"));
```

**`null` means neither "allowed" nor "blocked".** It means this inspection API is **unavailable or inconclusive** in this browser. Even `true` only indicates the policy **does not block** the feature; it does not prove the user granted permission.

### Safe Degradation Patterns

If a classroom has optional video:

- Request `getUserMedia` only after an explicit user action.
- Check whether the browser exposes the API; if missing, present chat/view-only options.
- When `NotAllowedError` occurs, do not assume a policy bug: the user may have denied, the OS may block, or the browser may have saved a decision.
- When a stream succeeds, stop all tracks upon leaving the room or finishing tests; never keep mic/camera running unexpectedly in the background.
- Never activate real cameras/mics solely to test **response headers** in CI.

Guard example:

```javascript
async function requestLocalMedia() {
  if (!window.isSecureContext ||
      !navigator.mediaDevices?.getUserMedia) {
    return { ok: false, reason: "unsupported-or-insecure" };
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: true
    });
    return { ok: true, stream };
  } catch (error) {
    return { ok: false, reason: error.name };
  }
}

// Call requestLocalMedia() only from a user-consented action.
// When no longer needed: stream.getTracks().forEach(track => track.stop()).
```

When a feature is unsupported, **never try to bypass browser permissions via alternative requests**. Clearly display the missing device/permission state and let the user continue in a supported mode.

## 8. Popups, COOP, and Login Flow Degradation

An application may need `COOP: same-origin` to reduce interactions between top-level windows. However, older OAuth popup SDKs often rely on `window.opener` or `WindowProxy.closed` to detect login completion.

Opener page example:

```javascript
let authPopup = null;

function openLogin() {
  authPopup = window.open(
    "/oauth2/authorization/partner",
    "partnerLogin",
    "width=520,height=660"
  );
  return authPopup !== null;
}
```

When the page emits:

```http
Cross-Origin-Opener-Policy: same-origin
```

a supporting browser can **split the browsing context group** with a cross-origin IdP. The popup may see `window.opener === null`; the opener's reference may appear closed even while the popup remains open. Note `window.open()` returning `null` can also stem from **popup blockers** or `noopener`.

### Two Alternative Paths

**Option 1 — Switch to top-level redirect.** The browser leaves the main page to complete OAuth/OIDC and returns to the callback without communicating via `window.opener`. Continue protecting `state`, PKCE, redirect URI, sessions, and backend permissions.

**Option 2 — Keep popup without relying on opener.** The popup completes authentication at the backend; the main page queries a same-origin endpoint for time-bounded transaction status bound to the session, unguessable, and rate-limited. Same-origin event channels may be used where suitable, yet **never treat a client-side signal as proof of login**.

If keeping opener callbacks is unavoidable, consider:

```http
Cross-Origin-Opener-Policy: same-origin-allow-popups
```

**only on the page genuinely acting as opener** and only when the IdP/popup has a compatible policy. An IdP emitting `COOP: same-origin` itself can still sever the reference. Never relax COOP across all `/admin/**` or `/account/**` just to keep one popup working.

### Validating Popup Messages

When `postMessage` is used, validate `event.origin`, `event.source` (when still identifiable), message schema, transaction state, and server-side session. Never pass access/refresh tokens in arbitrary messages; never use `targetOrigin: "*"` for sensitive data.

**Fallback contract:** when a popup loses its opener or is blocked, the user still has a **Sign in via redirect** button. The application **never** skips OAuth/CSRF checks to "preserve UX".

## 9. COEP/CORP/CORS: Degrading Properly When Resources Fail to Load

`/isolated/simulator` sends:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

It loads a CDN image:

```html
<img
  src="https://cdn.partner.example/public/chart.png"
  alt="Chart"
  id="chart-image">
```

Cross-origin images typically load in `no-cors` mode. With `COEP: require-corp`, the image response may need:

```http
Cross-Origin-Resource-Policy: cross-origin
```

If the CDN omits CORP, the image can be blocked even though the request returns `200 OK`. Another solution, where the resource type supports it, is requesting CORS mode:

```html
<img
  src="https://cdn.partner.example/public/chart.png"
  crossorigin="anonymous"
  alt="Chart"
  id="chart-image">
```

with the CDN response:

```http
Access-Control-Allow-Origin: https://learn.example.com
```

**Mode changes have no magic:** if the image remains `no-cors`, adding ACAO alone does not replace CORP; if switched to `cors` while the CDN lacks CORS, the image still fails. `CORP: cross-origin` on HTML **does not replace** CORP on the image response.

### Image Diagnostic Matrix

| Page COEP | Cross-origin image response | `<img>` no-cors | `<img crossorigin="anonymous">` |
| --- | --- | --- | --- |
| `require-corp` | No CORP, no ACAO | Blocked by COEP | Blocked by CORS. |
| `require-corp` | `CORP: cross-origin` | Can load | Still needs CORS. |
| `require-corp` | Valid ACAO, no CORP | May be blocked by COEP | Can load. |
| `credentialless` | Public asset without CORP/ACAO | Can load **without credentials** in supporting browsers | Still needs CORS. |
| `unsafe-none` or no strict COEP | No CORP/ACAO | Usually loads if other policies allow | Still needs CORS. |

**Restrictive CORP on resources must still be respected.** Never use `COEP: credentialless` as a technique to bypass an explicit `CORP: same-origin` on a resource; also inspect impacts when requests omit cookies.

### Where Does Graceful Degradation Add Value?

For logos, charts, or illustrative media:

- Try public resources from the **same origin** or an asset served through a compliant pipeline.
- Display a data table/text alternative instead of an interactive chart.
- Never quietly open `CORP: cross-origin` on **account APIs or private documents**.
- If a resource is mandatory for a high-risk decision, **display an explicit error** rather than presenting incomplete results.

### Workers, Fonts, Modules, and Iframes Are Not Like `<img>`

Module scripts/fonts often have distinct CORS rules; workers are governed by related policies/URLs/`worker-src`; iframes have **child document** policies, CSP `frame-ancestors`/XFO, cookies, sandboxing, and COEP conditions. Never extrapolate an image-loading path into a universal algorithm for all resources.

## 10. Iframes and Camera Permissions: Three-Layer Matrix

An embedded meeting widget:

```html
<iframe
  src="https://meeting.partner.example/room/42"
  title="Online Classroom"
  allow="camera; microphone; fullscreen"
  width="960"
  height="600">
</iframe>
```

It can hit three distinct failure categories:

| Layer | What to verify | Symptoms |
| --- | --- | --- |
| **Can the document be embedded?** | Parent CSP `frame-src`; child `frame-ancestors`/XFO; redirects, sandboxing. | Blank iframe or browser refuses to display it. |
| **Can subresources load?** | COEP, CORP/CORS of scripts/images/fonts/workers; widget CSP. | Iframe loads HTML yet lacks scripts/UI, Console/Network errors. |
| **Can devices be used?** | Parent/child `Permissions-Policy`, iframe `allow`, HTTPS, user consent, OS, and hardware. | Meeting UI loads yet camera/mic cannot turn on. |

If the parent page's policy is `camera=()`, **iframe `allow="camera"` cannot re-enable a capability prohibited by an ancestor**. Even if the parent permits the partner origin, the frame can still be restricted by the child document's own policy or user permissions.

Example when an exception is approved:

```http
Permissions-Policy: camera=(self "https://meeting.partner.example"), microphone=(self "https://meeting.partner.example"), geolocation=()
```

**This header only places the origin inside policy scope**; it does not grant user consent. Browser support for directives and iframe inheritance must be tested; if a required defense is unsupported, do not assume the page is protected.

## 11. Referrer-Policy and Legacy Headers: Not Every Degradation Is UI

### 11.1. Referrer-Policy Requires Observing Live Outgoing Data

```http
Referrer-Policy: strict-origin-when-cross-origin
```

For outbound navigations, the policy can reduce `Referer` granularity. However, an older browser or unsupported value may apply a different policy, sending more source URL information than expected.

**Do not rely solely on the header for defense:**

- Avoid placing access tokens, secret codes, or sensitive info in URLs/queries whenever possible.
- Use `rel="noreferrer"` on outbound links when per-action referrer protection is needed.
- Test navigations, image/script requests, and HTTPS-to-HTTP downgrades where applicable.
- Use a receiver endpoint you own to **record `Referer` headers** during tests; never send real data to external services.

A `curl` check reading only `Referrer-Policy` on an HTML response **does not prove** browsers send `Referer` as designed.

### 11.2. X-Permitted-Cross-Domain-Policies Is Not a Fallback for Modern Browsers

```http
X-Permitted-Cross-Domain-Policies: none
```

This header pertains to the meta-policy of certain **legacy Adobe clients** regarding files like `crossdomain.xml`. It does not replace `fetch` CORS and does not directly guard modern browser cameras or iframes.

In products without legacy clients:

1. Do not assume modern browsers enforce this header in the CORS model.
2. Inventory/remove unneeded `crossdomain.xml` and `clientaccesspolicy.xml` files; evaluate Silverlight policies separately.
3. Keep `X-Permitted-Cross-Domain-Policies: none` as defense in depth where appropriate.
4. Evaluate CORS, CSRF, and server permissions independently.

This is a key example of the **difference between a header existing in HTTP and a header taking effect in the user's browser**.

## 12. Designing a Test Matrix by Engine, Version, and Feature

At minimum, cover the browser engine families supported by the product, for example:

- **Chromium** (Chrome/Edge equivalents).
- **Firefox** (Gecko).
- **WebKit**, combined with testing **real Safari** on supported macOS/iOS releases.

This is a **coverage recommendation**, not a requirement that every application support all browsers/versions or that Playwright WebKit equals all of Safari.

### Feature and Environment Matrix

| Test case | Chromium | Firefox | WebKit | Real Safari/iOS |
| --- | --- | --- | --- | --- |
| COOP/COEP/CORP headers received properly | HTTP smoke | HTTP smoke | HTTP smoke | Network/remote inspector where appropriate |
| `crossOriginIsolated` and basic/parallel mode | E2E + fallback | E2E + fallback | E2E + fallback | E2E/manual on device |
| OAuth popup / opener / callback | E2E | E2E | E2E | Real IdP and redirect test |
| `no-cors` image with CORP | Positive + negative | Positive + negative | Positive + negative | Inspect assets/Console |
| CORS API / preflight / credentials | E2E + HTTP | E2E + HTTP | E2E + HTTP | Cookie/tracking rules |
| Permissions-Policy camera/mic | API/policy + simulated | API/policy + simulated | API/policy + simulated | User consent/hardware |
| Referrer-Policy on links | Server logs `Referer` | Server logs `Referer` | Server logs `Referer` | Real HTTPS/site check |
| Iframe + third-party cookies | E2E | E2E | E2E | Key platform divergence area |

"Smoke" is not a PASS label; record **actual outcomes of each run**. Even when a browser falls outside official support, define how the app displays an **unsupported browser** notice or a valid fallback.

### Three Additional Test Dimensions

1. **Top-level vs. iframe:** capabilities inside an iframe depend on sandboxing, permissions inheritance, ancestor COEP, and cookies.
2. **HTTPS vs. local:** `localhost` is typically treated as potentially trustworthy, which does not substitute for production HTTPS testing with real scheme/host/port.
3. **Standard vs. private/tracking-restricted browsers:** cookie partitioning, third-party cookie blocking, and permission prompts can differ.

Never rely on one local machine and one browser to claim "cross-platform compatibility".

## 13. Spring Security Servlet: Scoped Policies per Page Group

To avoid unnecessary impact, the Servlet example below emits **strict COOP+COEP** only for `/isolated/**`; the OAuth popup launcher has a different COOP; the rest retains a baseline policy. The code illustrates **modern Spring Security using component-based `SecurityFilterChain`**; check your resolved dependency version.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.header.writers.StaticHeadersWriter;

@Configuration
@EnableWebSecurity
public class BrowserCompatibilitySecurityConfig {

    @Bean
    @Order(1)
    SecurityFilterChain isolated(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/isolated/**")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain loginLauncher(HttpSecurity http)
            throws Exception {
        return http
            .securityMatcher("/auth/popup-launcher")
            .authorizeHttpRequests(auth -> auth
                .anyRequest().permitAll())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain remaining(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .anyRequest().authenticated())
            .headers(headers -> headers
                .addHeaderWriter(new StaticHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin"))
                .addHeaderWriter(new StaticHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

### Limitations of the Example

1. `securityMatcher` selects the **chain emitting headers**; `@Order` must place specific matchers ahead of the fallback.
2. `authorizeHttpRequests` controls server permissions; it **does not alter COOP/COEP**.
3. `authenticated()` only illustrates a login requirement. Real projects require `oauth2Login`/login, role/tenant authorization, CSRF, sessions, and proper entrypoints.
4. `permitAll()` on `/auth/popup-launcher` **does not implement OAuth itself**, nor guarantee the IdP keeps `opener`. If you copy only this configuration, OAuth authorization/callback handling must still live in the application's security infrastructure.
5. The `isolated` chain **does not inherit `Permissions-Policy`** from `remaining`. Chains do not stack headers from one another; if a baseline is needed on every HTML response, add it explicitly to each chain or a clearly designed shared layer.
6. COEP on HTML **does not replace** CORP/CORS on **resource responses** served by a CDN.
7. Never disable all headers to fix a browser issue: `headers(headers -> headers.disable())` can strip XFO, HSTS, `nosniff`, and other protections.

### Public/Private Resources Needing Dedicated CORP

If the application **actually serves** images/scripts at `/assets/public/**`, add an ordered chain ahead of the fallback and use:

```java
// Inside .headers(...) of the public assets chain.
.addHeaderWriter(new StaticHeadersWriter(
    "Cross-Origin-Resource-Policy", "cross-origin"))
```

Apply only to **public assets designed for cross-origin embedding**. For personalized resources, `CORP: same-origin` can serve as defense in depth while authorization, cache-control, sessions, and anti-leakage controls **remain mandatory**. If a CDN or proxy serves images directly, configure the **CDN's response**, not only the HTML app.

## 14. Spring Security Reactive/WebFlux: Same Policy, Different Writer

For Reactive, use `ServerHttpSecurity`, `SecurityWebFilterChain`, `StaticServerHttpHeadersWriter`, and matchers for `ServerWebExchange`. **Alternative** to the Servlet configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;
import org.springframework.security.web.server.header.StaticServerHttpHeadersWriter;
import org.springframework.security.web.server.util.matcher.PathPatternParserServerWebExchangeMatcher;

@Configuration
@EnableWebFluxSecurity
public class ReactiveBrowserCompatibilityConfig {

    @Bean
    @Order(1)
    SecurityWebFilterChain isolated(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher("/isolated/**"))
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy", "same-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Embedder-Policy", "require-corp"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }

    @Bean
    @Order(2)
    SecurityWebFilterChain loginLauncher(ServerHttpSecurity http) {
        return http
            .securityMatcher(
                new PathPatternParserServerWebExchangeMatcher(
                    "/auth/popup-launcher"))
            .authorizeExchange(auth -> auth
                .anyExchange().permitAll())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Cross-Origin-Opener-Policy",
                    "same-origin-allow-popups"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin")))
            .build();
    }

    @Bean
    @Order(3)
    SecurityWebFilterChain remaining(ServerHttpSecurity http) {
        return http
            .authorizeExchange(auth -> auth
                .anyExchange().authenticated())
            .headers(headers -> headers
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Referrer-Policy",
                    "strict-origin-when-cross-origin"))
                .addWriter(new StaticServerHttpHeadersWriter(
                    "Permissions-Policy",
                    "camera=(), microphone=(), geolocation=()")))
            .build();
    }
}
```

**Differences to remember:**

- Servlet `StaticHeadersWriter` and WebFlux `StaticServerHttpHeadersWriter` are **not interchangeable**.
- Dedicated DSLs for specific headers may or may not exist in a given Spring Security version; static writers emit exact required strings when APIs permit.
- CORS requires configuring the appropriate Servlet or Reactive processor/`CorsConfigurationSource`; **never fix CORS by emitting only static ACAO**.
- A route that misses a chain will not receive expected headers; test matchers and `@Order`.
- Browsers **do not know** whether a response came from Servlet or WebFlux; they simply receive HTTP headers and enforce them per context.

## 15. HTTP Testing with MockMvc: Verifies Only the Server Side

Assume test endpoints return `200 OK` per fixture, and user `learner` has access:

```java
mockMvc.perform(get("/isolated/simulator").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin"))
    .andExpect(header().string(
        "Cross-Origin-Embedder-Policy", "require-corp"))
    .andExpect(header().string(
        "Referrer-Policy", "strict-origin-when-cross-origin"));

mockMvc.perform(get("/auth/popup-launcher"))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Cross-Origin-Opener-Policy", "same-origin-allow-popups"))
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"));

mockMvc.perform(get("/courses/42").with(user("learner")))
    .andExpect(status().isOk())
    .andExpect(header().string(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()"));
```

These are illustrative test bodies; they require `MockMvc`, controller/handler fixtures, `spring-security-test`, and static imports `get`, `user`, `status`, and `header`.

### Testing Scope and Default Headers

An endpoint outside `/isolated/**` must not accidentally receive `COEP: require-corp` under the design above:

```java
mockMvc.perform(get("/courses/42").with(user("learner")))
    .andExpect(header().doesNotExist(
        "Cross-Origin-Embedder-Policy"))
    .andExpect(header().string(
        "X-Content-Type-Options", "nosniff"));
```

The `nosniff` assertion assumes default headers remain enabled in your actual config/version. If a proxy adds COEP outside Spring, MockMvc **cannot see the proxy**; add infrastructure tests too.

### Do Not Treat HTTP Tests as Proof of Browser Enforcement

The tests above can pass even when a browser:

- Does not support a `Permissions-Policy` directive.
- Fails to achieve `crossOriginIsolated`.
- Breaks OAuth popups due to COOP.
- Blocks a CDN asset due to COEP/CORP.
- Rejects third-party cookies, causing an iframe to lose its session.

Hence MockMvc is only the **response-contract verification layer**, not complete functional verification.

## 16. WebTestClient: Equivalent Checks for Reactive

```java
webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/isolated/simulator")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin")
    .expectHeader().valueEquals(
        "Cross-Origin-Embedder-Policy", "require-corp");

webTestClient.get().uri("/auth/popup-launcher")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Cross-Origin-Opener-Policy", "same-origin-allow-popups")
    .expectHeader().doesNotExist(
        "Cross-Origin-Embedder-Policy");

webTestClient.mutateWith(mockUser("learner"))
    .get().uri("/courses/42")
    .exchange()
    .expectStatus().isOk()
    .expectHeader().valueEquals(
        "Permissions-Policy",
        "camera=(), microphone=(), geolocation=()");
```

`mockUser` can be imported from `SecurityMockServerConfigurers` in `spring-security-test`. When live responses are login redirects, errors, or unmapped URLs, tests should reflect the true flow rather than forcing `200 OK`.

**Do not run both Servlet and Reactive configs in the same application just to boost coverage.** Use the config matching your architecture, paired with browser E2E and business tests.

## 17. Playwright: Testing Three Engines and Fallback Paths

Playwright can run browser tests on **Chromium, Firefox, and WebKit**. It is a strong regression tool, yet **does not replace** real Safari/iOS testing when the product commits to supporting those environments.

### 17.1. Configuring Projects

Example `playwright.config.ts` in a **dedicated test project managed by the learner**:

```typescript
import { defineConfig, devices } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  use: {
    baseURL: "http://localhost:8080",
    trace: "retain-on-failure"
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } }
  ]
});
```

`Desktop Safari` here selects Playwright's **WebKit device/browser profile**, which does not prove it matches every released Safari build across OS versions. Record **Playwright version, browser binary versions, and CI image** when reporting results.

### 17.2. E2E Asserting the App Selects Mode Based on Capability

Assume `/isolated/simulator` sets `#engine-mode` to `parallel` or `basic` per the capability detection example in Section 6:

```typescript
import { test, expect } from "@playwright/test";

test("selects engine matching live capabilities", async ({ page }) => {
  await page.goto("/isolated/simulator");

  const cap = await page.evaluate(() => {
    const secure = window.isSecureContext === true;
    const isolated = window.crossOriginIsolated === true;
    const sab = typeof SharedArrayBuffer === "function";
    const worker = typeof Worker === "function";

    return { secure, isolated, sab, worker };
  });

  const expectedMode =
    cap.secure && cap.isolated && cap.sab && cap.worker
      ? "parallel"
      : "basic";

  await expect(page.locator("#engine-mode")).toHaveText(expectedMode);
});
```

This test only verifies **mode selection matches detected capability**; it **does not prove** staging isolation is configured properly or that both algorithms yield equivalent outputs.

### 17.3. Add Strict Tests for Environments Required to Have Isolation

If staging contracts declare a specific browser must achieve isolation, write a dedicated assertion:

```typescript
test("isolated environment returns expected response policy", async ({ page }) => {
  const response = await page.goto("/isolated/simulator");
  expect(response).not.toBeNull();
  expect(response!.headers()["cross-origin-opener-policy"])
    .toBe("same-origin");
  expect(response!.headers()["cross-origin-embedder-policy"])
    .toBe("require-corp");
});
```

If the test browser and environment **are committed to supporting isolation**, also assert `crossOriginIsolated === true` in the same test context; if missing, the test must **FAIL** rather than silently accepting basic fallback as good enough. For browsers **not committed** to advanced features, tests should verify safe fallback instead.

**Avoid blanket "skip if feature missing" tests**: skipping leaves fallback paths untested and can hide configuration bugs. Document why a browser is outside the supported set while still testing its degraded UI.

### 17.4. Testing Forced Fallback Cases

To test fallbacks without maintaining hard-to-manage old browser versions, a test app may expose a **test-environment-only feature flag** forcing basic mode:

```typescript
test("basic mode still completes simulation", async ({ page }) => {
  await page.goto("/isolated/simulator?testMode=basic");
  await expect(page.locator("#engine-mode")).toHaveText("basic");

  await page.locator("#run").click();
  await expect(page.locator("#simulation-result"))
    .toContainText("Completed");
});
```

**Warning:** `testMode=basic` is merely a hypothetical test-interface example, **not built into Spring Security**. If implemented, such a parameter may only **downgrade algorithm capability**, never alter authentication, access permissions, header policies, or enable isolation-gated features. Never let test flags bypass security controls in production.

In real tests, compare **business outputs/accuracy** between basic and parallel modes, not merely a `"Completed"` message.

## 18. COEP/CORP/CORS Lab: Positive and Negative Controls

To test security header effects in browsers, create two origins **you own**:

- Page A `http://localhost:8080/isolated/lab`.
- Image/API server B `http://localhost:9090`.

Two ports are **cross-origin**. `localhost` is usually considered potentially trustworthy by browsers for many APIs, yet **production must test real HTTPS** and real origins.

Page A:

```html
<!doctype html>
<html lang="en">
<head><meta charset="utf-8"><title>Cross-origin fallback lab</title></head>
<body>
  <img id="plain" src="http://localhost:9090/public/logo.png"
       alt="no-cors image">
  <img id="cors" src="http://localhost:9090/public/logo.png"
       crossorigin="anonymous" alt="CORS image">
  <button id="fetchApi" type="button">Call API</button>
  <pre id="result"></pre>
  <script>
    document.getElementById("fetchApi").addEventListener("click", async () => {
      const output = document.getElementById("result");
      try {
        const response = await fetch(
          "http://localhost:9090/api/public/catalog");
        if (!response.ok) throw new Error("HTTP " + response.status);
        output.textContent = JSON.stringify(await response.json());
      } catch {
        output.textContent = "Could not fetch API data";
      }
    });
  </script>
</body>
</html>
```

Page A's response:

```http
Cross-Origin-Opener-Policy: same-origin
Cross-Origin-Embedder-Policy: require-corp
```

Scenarios:

| Case on server B | `plain` (no-cors) | `cors` (cors) | API `fetch` |
| --- | --- | --- | --- |
| Valid PNG and JSON yet missing CORP/CORS | Blocked by COEP | Blocked by CORS | Blocked by CORS |
| PNG has `CORP: cross-origin`; no ACAO | Can load | Blocked by CORS | Blocked by CORS |
| PNG/API only have valid ACAO | Blocked by COEP if `plain` remains no-cors | Can load | Can read JSON |
| PNG has CORP and ACAO; API has ACAO | Can load | Can load | Can read JSON |

**Negative evidence requires positive controls:**

1. Confirm server B is running and the image URL returns a **valid PNG**, not `404`.
2. Record `Content-Type`, HTTP status, and **actual response headers** of images and APIs.
3. Inspect **Network/Console** to distinguish COEP, CORP, CORS, CSP, and network errors.
4. Run at least one variant **allowing successful loading** of the same resource, avoiding false conclusions from blank UI.
5. Never treat `curl` as a browser: `curl` does not enforce CORS/COEP/CORP like a browser.

### `credentialless` Is a Separate Test Branch

If using `COEP: credentialless` on supporting browsers, test a public `no-cors` asset **sent without credentials** and observe whether it loads. Cookie-dependent assets may return altered data or fail. `cors` requests still require CORS; `credentialless` must never be used to bypass explicit restrictive CORP.

## 19. Testing Popups, Iframes, and Device Permissions by Observable Outcomes

### 19.1. OAuth Popups

On page A `http://localhost:8080/auth/popup-launcher`, create a button calling `window.open("http://localhost:9090/popup.html")` from a user click. Popup B prints `window.opener === null`.

| A's COOP | B's COOP | Expectation |
| --- | --- | --- |
| `same-origin` | `unsafe-none` | Opener may be severed. |
| `same-origin-allow-popups` | `unsafe-none` | Opener may be kept when policies are compatible. |
| `same-origin-allow-popups` | `same-origin` | Opener is not kept by default; B may force separation. |

Confirm the popup genuinely opened, response B succeeded, and `noopener` was not set. `window.open()` returning `null` does not prove COOP by itself. For real OAuth, verify final redirects and callbacks, `state`/PKCE, sessions, and server permissions.

### 19.2. Iframes

Test separately:

1. Does the iframe **render**? If not, inspect parent CSP `frame-src`, child `frame-ancestors`/XFO.
2. Does the iframe **load scripts/images/fonts**? If not, inspect COEP/CORP/CORS/CSP and redirects.
3. Does the iframe **use camera/mic**? If not, inspect parent/child `Permissions-Policy`, `allow`, HTTPS, user consent, and OS permissions.

A blank iframe due to XFO is not proof that `Permissions-Policy` blocked the microphone. A user-denied microphone is not proof that COEP is wrong.

### 19.3. Never Automatically Activate Real Devices in CI

CI should test headers, policy introspection (where supported), and fallback UI. To test deeper media flows, use **fake media devices / test browser flags** inside isolated, controlled environments; avoid relying on real hardware or prompting unexpectedly on user machines.

## 20. Testing Accessibility, UX, and Fallback Correctness

Graceful degradation is more than **not crashing**. Properly degraded systems inform users which capability is unavailable while still letting them complete primary goals where alternatives exist.

| Case | UX and accessibility criteria |
| --- | --- |
| Parallel engine unavailable | Announce basic mode in text; simulation results remain accurate, not just relabeled. |
| Video not permitted | State required permissions, provide a **user-triggered** retry button; offer chat/view-only if available. |
| OAuth popup fails | Provide redirect-login button, avoid popup loops; keep login state clear. |
| CDN chart fails | Provide title/alt text, data table, or missing-data notice; avoid decisions from empty charts. |
| Iframe unsupported | Provide a link to open the valid service in a new tab if provider permits; state browser/session requirements. |
| Unsupported browser | Friendly compatibility message without generically blaming the user. |

Test keyboard navigation, focus management after popups/login, screen-reader announcements via `aria-live` regions when content changes, and ensuring page reloads do not lose unsaved user input.

**An inaccurate fallback can be more dangerous than a display error:** for example, a simulation missing a critical calculation step while the UI still prints "success", or marking login successful before the server validates the session.

## 21. Telemetry, Phased Rollout, and Narrow Rollback

### 21.1. Collecting Signals Without Leaking Data

Useful metrics include:

- Browser engine/version, OS, route **at an aggregate level**.
- Whether `crossOriginIsolated`, `isSecureContext`, and `SharedArrayBuffer` are available.
- Selection counts for **basic/parallel mode**, resource failures caused by COEP/CORP/CORS/CSP.
- Counts of blocked popups, callback failures, and fallbacks to redirect.
- Iframe render success rates and media permission denials **without capturing audio/video content**.
- Fallback success/failure rates by browser, version, and release.

**Never log OAuth tokens, cookies, verification codes, camera/microphone data, or URLs with sensitive queries** into telemetry. When reporting URL parameters, strip or minimize user-identifying data.

### 21.2. Report-Only Helps, Yet Does Not Replace Browser Tests

In some browsers, monitoring headers exist such as:

```http
Cross-Origin-Embedder-Policy-Report-Only: require-corp
```

COEP Report-Only **is not equivalent** to enforced COEP, and reporting depends on the Reporting API, endpoints, browser support, and configuration. CSP also has its own Report-Only mechanism for applicable policies.

Never equate "no reports arrived" with "no violations exist": browsers may not support reporting, endpoints may fail, or traffic may not have exercised affected assets yet.

### 21.3. Rollout Workflow

1. **Lock supported browser matrix:** state exact minimum engines/versions and mobile environments rather than a vague "modern browsers" assumption.
2. **Inventory routes + dependencies:** popups, iframes, CDNs, APIs, workers, fonts, camera/mic, redirects, and cookies.
3. **Define fallback contracts:** where basic mode is valid, and where features must fail closed with clear notices.
4. **Write HTTP regressions:** headers on exact responses and chains, no duplicates, default headers preserved.
5. **Test browser matrix:** Chromium/Firefox/WebKit plus real Safari/devices if in product scope; include positive/negative cases.
6. **Monitor policy before enforcing** where supported and appropriate, while still testing enforced headers in staging.
7. **Canary by route/user cohort** where infrastructure allows; monitor functional errors and data correctness.
8. **Scoped rollback:** fix `/isolated/**` or offending CDN resources rather than turning off COOP/COEP/CSP/HSTS site-wide.
9. **Pin results by version** and re-run when upgrading Spring Security, browsers, or third-party SDKs.

### Rollback Rules

If a CDN does not yet satisfy `COEP: require-corp`:

- Add **valid CORP on public assets** or switch requests to **CORS mode** with matching CORS.
- If infeasible, temporarily revert **non-isolation-critical pages** on that exact scope after approval.
- If a **feature strictly requires isolation**, never roll back by dropping COEP while keeping the feature active; disable the **advanced feature** and use a safe fallback or unsupported notice.

## 22. Common Anti-Patterns

### "Once headers are right, every browser protects identically"

False. Headers must be browser-supported, in the right context, and on the right response. For example, `X-Permitted-Cross-Domain-Policies` does not replace modern CORS; a `Permissions-Policy` directive may not yet be implemented by all browsers.

### "Seeing `window.crossOriginIsolated === false`, add CORP to every URL"

False. Check COOP/COEP, secure context, browser support, frames/ancestors, capabilities, and specific resources. `CORP: cross-origin` on private data can also open unnecessary embedding surfaces.

### "On CORS error, change `fetch` to `mode: no-cors`"

False. Responses are typically opaque; JavaScript cannot read JSON. Configure CORS properly on the API and preserve authentication/authorization/CSRF.

### "Widget lacks camera, so disable Permissions-Policy"

False. Verify whether the iframe renders, the origin is allowlisted, `allow` matches, secure context holds, and user/OS/hardware permissions exist. Opening camera site-wide is not a solution.

### "Popup broke, so set `COOP: unsafe-none` on every page"

Inappropriate. Isolate the opener page or remove `window.opener` reliance; pages needing isolation should retain appropriate policies.

### "CI skips unsupported browsers so all tests PASS"

An all-`skip` report proves nothing about fallbacks. Test at least **basic mode and degraded notices**, and fail tests when a required browser in your committed matrix lacks a promised capability.

### "Image did not show, so CORP blocked it"

It could be `404`, `401`, MIME mismatch, CSP, mixed content, redirect, CORS, or network failure. Proving enforcement requires **a valid resource, inspected response headers, and a positive control that loads**.

### "Playwright WebKit is iOS Safari"

Inaccurate. Playwright WebKit is helpful for engine testing, yet real Safari, OS versions, and iOS permission/cookie rules can differ; add device testing when product scope requires it.

## 23. Scenario Exercises

**Exercise A — Browser lacking isolation.** A simulation page can only use `SharedArrayBuffer` in an isolated environment. Write the feature-detection check and describe a basic-mode fallback. When must it fail closed instead of falling back?

**Exercise B — Browser matrix.** A development team tested only on desktop Chrome. Design a matrix covering Chromium, Firefox, WebKit, and Safari/iOS, adding variables for top-level/iframe, HTTPS, and private browsing. State the evidence to store for each test cell.

**Exercise C — Camera and policy introspection.** A browser returns `document.permissionsPolicy === undefined`. Can you conclude camera access is blocked? If video is optional, what degradation path should you offer without activating hardware unexpectedly?

**Exercise D — OAuth popup.** After enabling `COOP: same-origin`, popups still open yet callbacks find `window.opener` missing. Distinguish popup blocker, COOP, and `noopener` failures. Propose two ways to preserve login without dropping `state`/PKCE.

**Exercise E — COEP/CORP/CORS.** An isolated page loads `<img src="...">` from a CDN returning only ACAO without CORP. Explain why the `no-cors` image can be blocked and propose fixes on either the right response or the request mode.

**Exercise F — CI false positives.** A test asserts `naturalWidth === 0` and concludes CORP is active. Add HTTP/Console evidence and a positive control to prevent broken URLs/404s from causing false passes.

**Exercise G — Infrastructure.** MockMvc confirms `COEP: require-corp` on `/isolated/**`, yet production also shows this header on the OAuth popup page. Inspect chains, proxy/CDN, cache, and redirects, and propose a narrow rollback.

**Exercise H — Fail-closed security.** A browser lacks support for a `Permissions-Policy` directive required by a sensitive workflow. Can CORS or CSP be treated as substitutes for that policy? Identify when the workflow must be restricted and which server checks must never be relaxed.

**Exercise I — Referrer privacy.** An older browser does not follow `strict-origin-when-cross-origin` as expected. How will you test `Referer`, improve URL design, and when should `rel="noreferrer"` be used?

### Solution Hints

- **A:** check `isSecureContext`, `crossOriginIsolated`, `SharedArrayBuffer`, and supporting APIs; fall back to an accurate separate algorithm or fail closed when isolation is security-mandatory.
- **B:** test across engines/versions/OS, HTTP headers, popups, iframes, resource requests, and degradation behavior; real Safari needs separate verification.
- **C:** `undefined` only means **undetermined via that API**; offer chat/view-only and request user consent when media is needed.
- **D:** COOP governs BCG; `noopener` is set at open time; popup blockers block earlier; consider redirects or backend-mediated completion.
- **E:** `no-cors` images under `require-corp` need matching CORP on the **image response**, or `crossorigin` with valid CORS.
- **F:** verify the resource exists / is a valid PNG, status, headers, Console, and an allowed loading scenario.
- **G:** MockMvc does not see proxies; inspect final responses and fix policy on the exact route/layer rather than disabling protection headers globally.
- **H:** browser-side defenses are not interchangeable; authorization, CSRF, and sessions remain mandatory, and the workflow may need to be disabled in non-compliant environments.
- **I:** use an endpoint you control to observe live navigation `Referer`; keep secrets out of URLs; use `noreferrer` where needed.

## 24. Pre-Release Operational Checklist

| Question | Passing criteria |
| --- | --- |
| Is browser support evidence-based? | Engine/version/OS list and real test results, not User-Agent guesswork. |
| Are headers on the right responses? | COOP/COEP on documents; CORP on resources; CORS on target APIs/resources. |
| Do HTTP tests guard scope? | MockMvc/WebTestClient assert headers on right routes, absent where inapplicable, defaults intact. |
| Do browser tests measure behavior? | Popup opener, iframes, `crossOriginIsolated`, camera policies, resource loading, and CORS APIs. |
| Are fallbacks tested? | Basic engine, OAuth redirect, camera-less UI, fallback data work per contract. |
| Is correctness verified? | Outputs of basic/parallel modes and login state verified by backend. |
| Does mandatory security fail closed? | Sensitive features never run when required isolation or permissions are absent. |
| Are failure causes distinguished? | Negative cases have Network/Console evidence and positive controls. |
| Is mobile/Safari covered if needed? | Tested on real devices/browsers within the committed support scope. |
| Are proxies/CDNs consistent? | Final responses free of conflicting headers; caches/redirects do not emit wrong policies. |
| Does telemetry avoid leaking data? | Never logs tokens, cookies, sensitive URLs/queries, or media contents. |
| Is there a rollback plan? | Scoped by route/feature; never disables CSRF/CSP/HSTS/authorization globally. |

## 25. Conclusion

**Browser support and graceful degradation are mandatory parts of security header design, not post-deploy afterthoughts.** A response carrying syntactically valid COOP, COEP, CORP, Permissions-Policy, Referrer-Policy, or CORS only proves the server **emitted the policy**; you must verify whether browsers understand it, enforce it in context, and whether the application behaves safely when prerequisites are missing.

With **Spring Security Servlet and Reactive/WebFlux**, the sustainable workflow is **emit headers on the exact routes/responses → verify via MockMvc/WebTestClient → test on target browser engines/versions → detect live capabilities instead of sniffing User-Agent → test fallbacks and fail-closed paths → monitor production and roll back narrowly**.

At any support level, **never weaken authentication, authorization, CSRF, sessions, or data-security rules just to make a popup, iframe, or CDN library work**. Capabilities can degrade from parallel to basic, video to chat, or interactive charts to data tables; access rights and business correctness must stay intact.

### References for Deployment and Maintenance

- [MDN — Browser compatibility tables](https://developer.mozilla.org/en-US/docs/MDN/Writing_guidelines/Page_structures/Compatibility_tables): reading and comparing compatibility data across browsers/versions.
- [MDN — Cross-Origin-Opener-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Opener-Policy): COOP, popups, and browsing context groups.
- [MDN — Cross-Origin-Embedder-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Embedder-Policy): `require-corp`, `credentialless`, and embedding conditions.
- [MDN — Cross-Origin-Resource-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cross-Origin-Resource-Policy): `no-cors` resource usage scope.
- [MDN — Permissions-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy): directives, syntax, and support levels.
- [MDN — Referrer-Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Referrer-Policy): `Referer` behavior under each policy.
- [MDN — Cross-Origin Resource Sharing](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/CORS): request modes, preflight, and credentials.
- [MDN — Window.crossOriginIsolated](https://developer.mozilla.org/en-US/docs/Web/API/Window/crossOriginIsolated): confirming isolation status in the running context.
- [Playwright — Projects](https://playwright.dev/docs/test-projects): running the same test suite across multiple browser engines/profiles.
- [Spring Security — Servlet HTTP Response Headers](https://docs.spring.io/spring-security/reference/servlet/exploits/headers.html): configuring security headers for Servlet.
- [Spring Security — Reactive HTTP Response Headers](https://docs.spring.io/spring-security/reference/reactive/exploits/headers.html): corresponding configuration for WebFlux.
