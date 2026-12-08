# Permission test: testing browser access permissions for sensitive features

> **Chapter:** Advanced Testing  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing XSS, CSRF, and clickjacking defenses using CSP, Trusted Types, and security headers, and verifying real behavior.

**Permission testing** verifies how an application requests, uses, reacts to denials of, and handles changes in permissions for browser features. Commonly tested features include geolocation, camera, microphone, notifications, clipboard, fullscreen, screen capture, Bluetooth, USB, and other device-access APIs.

A complete permission test must distinguish at least four layers: whether the API exists in the browser; whether the origin is allowed to use the feature under Permissions Policy; whether the browser has granted permission to the origin; and whether the operating system/device permits the operation. Permission state is only one part of the decision, not proof that the API will definitely succeed.

This lesson builds a state- and context-driven testing workflow: using the Permissions API to observe state where supported, invoking real APIs to verify behavior, checking user activation, secure context, iframe delegation, and OS permissions. The automation section uses Playwright to grant permissions in browser contexts and CDP for certain Chromium-specific cases; manual testing confirms real prompts, revocation, and behavior on browsers/mobile devices that automation cannot fully emulate.

## Learning objectives

After this lesson, learners will be able to:

1. Distinguish API availability, Permissions API state, Permissions Policy, browser grant, and OS/device permission.
2. Explain the three common states: `granted`, `denied`, and `prompt`.
3. Use `navigator.permissions.query()` without confusing it with requesting permission.
4. Test real APIs rather than checking only permission state.
5. Classify `NotAllowedError`, `SecurityError`, `NotFoundError`, `NotReadableError`, `AbortError`, and API-specific errors.
6. Test secure context, user activation, and focus state when required by an API.
7. Test permissions in top-level documents, same-origin iframes, and cross-origin iframes.
8. Evaluate the impact of the `Permissions-Policy` header and iframe `allow` attribute.
9. Test the permission lifecycle: prompt, grant, deny, reload, revoke, and changing browser profiles.
10. Design a test matrix for desktop browsers, mobile browsers, and WebViews.
11. Automate stable test cases with Playwright and recognize browser-specific limitations.
12. Ensure applications request permissions at the right time, with minimal scope, and provide safe fallbacks.

## 1. The browser permission model

### 1.1 Permission is not a single boolean

An API succeeds only when multiple conditions are simultaneously satisfied:

~~~text
Application wants to call a browser API
              |
              v
Is the API supported by the runtime?
              |
              v
Does the document have a secure context?
              |
              v
Does Permissions Policy allow the feature for this origin/frame?
              |
              v
What is the browser permission state?
   +----------+-----------+
   |          |           |
 granted    prompt      denied
   |          |           |
   |          v           v
   |      User decision   API rejected
   |          |
   +----------+
              |
              v
User activation / focus / API-specific preconditions?
              |
              v
Are OS permission and hardware device available?
              |
              v
API executes or returns an error
~~~

For instance, camera browser permission may be `granted`, yet the API still fails because the OS has not granted camera access to the browser, another application is using the camera, or no camera exists. Conversely, an API may be absent because the browser does not support it even when the permission state is not `denied`.

### 1.2 Four layers to separate

| Layer | Testing question | Example |
|---|---|---|
| API capability | Does the runtime expose the API? | `navigator.mediaDevices.getUserMedia` exists |
| Permissions Policy | Is the document/frame allowed to use the feature? | Camera blocked by response header |
| Browser permission | Has the user granted the origin permission? | Camera permission is `granted`/`denied`/`prompt` |
| OS and device | Can the browser/OS access the hardware device? | OS blocks camera or no microphone is attached |

CORS is a separate mechanism. CORS determines whether scripts can read cross-origin responses; it does not grant camera, geolocation, or clipboard permissions.

### 1.3 Permissions generally bind to origin and browser profile

Browsers generally store permission decisions per origin and profile; in certain embedded contexts, the permission key also considers the top-level origin alongside the frame's origin. An origin consists of scheme, host, and port. The following addresses are distinct origins:

- `http://localhost:3000`
- `http://localhost:3001`
- `https://app.example.com`
- `http://app.example.com`

Do not infer permissions from hostname alone. Permissions in one profile do not automatically carry over to another profile, private window, different browser, or WebView. Enterprise policies and user settings can also alter behavior.

### 1.4 Grant does not mean authorization

Camera permission allows a page to request camera usage under browser policy. It does not prove the user is authorized to access an application account, profile, or resource.

The server must still authenticate and authorize every operation. Never use browser permission state as a basis for server-side business privileges.

## 2. Permissions API and the three states

### 2.1 query() only reads state

The Permissions API provides a way to query the state of a permission descriptor:

~~~js
async function readPermission(name) {
  if (!navigator.permissions?.query) {
    return { supported: false, reason: "Permissions API unavailable" };
  }

  try {
    const status = await navigator.permissions.query({ name });

    return {
      supported: true,
      state: status.state
    };
  } catch (error) {
    return {
      supported: false,
      reason: error.name
    };
  }
}

readPermission("geolocation").then(console.log);
~~~

`query()` neither displays a prompt nor grants permission. Some browsers support only a subset of descriptors; unfamiliar or unimplemented descriptors can cause `query()` to reject. Handle errors gracefully rather than treating a failed query as a `denied` state.

### 2.2 granted, denied, and prompt

| State | Meaning | Behavior to test |
|---|---|---|
| `granted` | Browser allows the feature per current permission state | Invoke the real API and check device/OS conditions |
| `denied` | Browser reports the feature is denied in the current context | UI explains how to change permissions; API is not assumed to succeed |
| `prompt` | Browser may prompt the user when the API is called | Request only at an appropriate moment, typically after explicit user action |

`prompt` does not guarantee the browser will show a dialog. A prompt can be suppressed by Permissions Policy, missing user activation, browser settings, prior denials, or API-specific rules.

### 2.3 PermissionStatus and onchange

`PermissionStatus` exposes `state` and a `change` event. Applications can update the UI when the browser signals a state change:

~~~js
async function watchPermission(name, onChange) {
  if (!navigator.permissions?.query) return null;

  try {
    const status = await navigator.permissions.query({ name });

    onChange(status.state);

    status.addEventListener("change", () => {
      onChange(status.state);
    });

    return status;
  } catch {
    return null;
  }
}

watchPermission("geolocation", state => {
  console.log("Geolocation permission:", state);
});
~~~

Do not assume every browser fires `change` identically or immediately whenever a user alters settings in every context. For critical tests, return to the page, re-query the state, and invoke the real API.

### 2.4 Uneven descriptor support

Common descriptors include `geolocation`, `notifications`, `camera`, `microphone`, `clipboard-read`, and `clipboard-write`. Permissions API support varies across browsers and versions; some APIs lack uniformly implemented descriptors.

Separate two tests:

1. Does the browser support querying the descriptor?
2. Does the browser execute the API and enforce permissions properly?

If querying `camera` rejects because the descriptor is unsupported, do not conclude the camera API is blocked. Check `navigator.mediaDevices` and invoke `getUserMedia` in a test with user interaction.

### 2.5 Notifications have their own interface

The Notification API provides `Notification.permission` with values `granted`, `denied`, or `default`. `default` generally means the user has not made a decision yet and the application does not have permission to display notifications.

Notifications is a powerful permission, yet it is not a policy-controlled feature of Permissions Policy. Therefore, do not add a `notifications` directive to the `Permissions-Policy` header; check `Notification.permission` and `requestPermission()` per the API's own rules. This illustrates how a permission can belong to the Permissions API without having a corresponding Permissions Policy directive.

~~~js
async function requestNotificationsFromClick() {
  if (!("Notification" in window)) {
    return "unsupported";
  }

  if (Notification.permission === "granted") {
    return "granted";
  }

  if (Notification.permission === "denied") {
    return "denied";
  }

  const result = await Notification.requestPermission();
  return result;
}
~~~

Call `requestPermission()` after an explicit user action. Browsers may throttle or block prompts if an application asks immediately on page load or repeatedly.

## 3. Preparing the test environment

### 3.1 Use HTTPS or localhost

Sensitive APIs typically require a secure context. Production should use HTTPS. Browsers treat `localhost` and certain loopback addresses as potentially trustworthy for development, but the test environment must still use the proper host and scheme.

~~~js
console.log({
  secureContext: window.isSecureContext,
  origin: window.location.origin,
  serviceWorker: "serviceWorker" in navigator,
  geolocation: "geolocation" in navigator,
  mediaDevices: Boolean(navigator.mediaDevices)
});
~~~

Do not use a plain HTTP LAN address and assume behavior matches `localhost`. A page at `http://192.168.x.x` may not be a secure context.

### 3.2 Create clean profiles

Permission state can persist across page loads. To test initial prompts:

- Use a fresh browser profile or new automation context.
- Clear origin permissions in Site settings.
- Remove enterprise policies if the environment permits.
- Verify the browser is not running in a private mode with different policies.
- Record browser and OS versions.

Do not use a profile that has previously granted camera access to test first-time permission prompts.

### 3.3 Record the environment

Every test run should record:

- Browser family and version.
- Engine/version if known.
- OS and version.
- Origin, scheme, and port.
- Top-level page or iframe.
- API/feature tested.
- Initial permission state.
- `Permissions-Policy` header and iframe `allow`.
- Real device or fake/emulated device.
- Whether user activation was triggered by real input.

### 3.4 Avoid real device data in unnecessary tests

For geolocation, use mocked coordinates. For camera/microphone, prefer fake devices in automation. When real hardware must be tested, do not store video, audio, or coordinates; record only pass/fail and normalized errors.

## 4. Testing permissions across their lifecycle

### 4.1 State transition matrix

| Step | Prior state | Action | Outcome to observe |
|---|---|---|---|
| P01 | Undecided | Open page | UI does not request permission prematurely |
| P02 | `prompt`/`default` | User clicks feature button | Browser may show prompt |
| P03 | `prompt` | User clicks Allow | State may become `granted`; API is retried |
| P04 | `prompt` | User clicks Block | State becomes `denied`; UI shows guidance |
| P05 | `granted` | Reload | Verify whether permission persists per profile/origin |
| P06 | `granted` | Revoke in Site settings | State/API reflects change after browser updates |
| P07 | `denied` | Reload | Does not re-prompt repeatedly |
| P08 | `denied` | User changes setting to Allow | UI updates when returning or re-querying |
| P09 | `granted` | Close tab/open new tab in same profile | Check persistence per browser |
| P10 | `granted` | Use private profile or different profile | Do not assume permissions are shared |
| P11 | `granted` | Change origin scheme/port | Permissions must not carry over to the new origin |
| P12 | `granted` | OS revokes device permission | API can fail even though browser state still reports `granted` |

### 4.2 Testing timely prompts

Applications should explain why permission is needed beforehand and invoke the API only after an explicit action. Test these cases:

- No prompt appears on initial page load.
- Prompt appears only after clicking a button clearly labeled for the feature.
- Users can cancel or dismiss the prompt.
- Users who deny are not bombarded with repeated prompts.
- Guidance is provided to open Site settings when the state is `denied`.
- The application still works in a degraded mode without the feature.

Never build fake UI mimicking a browser permission prompt. That misleads users and tricks them into granting unintended permissions.

### 4.3 Testing grant and calling the real API

A `granted` permission state is insufficient on its own. Call the real API with appropriate hardware and conditions. Geolocation example:

~~~js
function testGeolocation() {
  return new Promise((resolve, reject) => {
    if (!navigator.geolocation) {
      reject(new Error("Geolocation API unavailable"));
      return;
    }

    navigator.geolocation.getCurrentPosition(
      () => resolve({ result: "success" }),
      error => reject(error),
      {
        enableHighAccuracy: false,
        timeout: 5000,
        maximumAge: 0
      }
    );
  });
}
~~~

In security tests, there is no need to save latitude/longitude. Simply confirm the API succeeds or record the error type.

### 4.4 Testing deny and fallback

When a user denies permission, the application must:

- Not crash or produce unhandled rejections.
- Not keep calling the API in a loop.
- Not pretend the feature succeeded.
- Display clear status and appropriate instructions.
- Allow using an alternative workflow if available.
- Not force the user to enable permission to continue a task that does not require that feature.

### 4.5 Testing revocation while the page is open

Permission revocation can happen from browser settings or OS settings. Depending on the API and browser, the page might receive a `PermissionStatus` `change` event, subsequent API calls may fail, or an active stream may end.

Test separately:

- Revoking while the page is idle.
- Revoking while a camera/microphone stream is active.
- Revoking while a geolocation watch is running.
- Revoking and then calling the API again.
- Returning to the tab after changing settings.
- Checking cleanup: stop `MediaStream` tracks, clear watches, and update the UI.

Do not assume every API fires identical events when permissions are revoked.

## 5. Testing by individual browser API

### 5.1 Geolocation

APIs: `navigator.geolocation.getCurrentPosition()` and `watchPosition()`.

Test:

- API availability and secure context.
- `prompt`/`granted`/`denied`.
- User Allow, Block, dismiss, and timeout.
- Position unavailable and timeout.
- `watchPosition` is cleared when the component unmounts or the user disables the feature.
- Permission revoked while watch is running.
- Whether cross-origin iframes are properly delegated.
- Do not log real coordinates.

Geolocation errors have specific codes:

| Code | Constant | Meaning |
|---|---|---|
| 1 | `PERMISSION_DENIED` | Browser denied permission or policy blocked access |
| 2 | `POSITION_UNAVAILABLE` | Unable to determine position |
| 3 | `TIMEOUT` | No result within the requested timeout |

`PERMISSION_DENIED` does not always prove the user clicked Block; Permissions Policy or browser settings can also block access.

### 5.2 Camera and microphone

API: `navigator.mediaDevices.getUserMedia()`.

~~~js
async function testCamera() {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("MediaDevices API unavailable");
  }

  let stream;

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: true
    });

    return { result: "success", tracks: stream.getVideoTracks().length };
  } finally {
    stream?.getTracks().forEach(track => track.stop());
  }
}
~~~

Test:

- Camera and microphone are requested separately according to need.
- Denying camera does not automatically cause the application to request microphone.
- Users can choose among devices if multiple are attached.
- Missing device returns `NotFoundError`.
- Busy device or OS block can return `NotReadableError`.
- Unsatisfiable constraints can return `OverconstrainedError`.
- User denial or policy block can return `NotAllowedError`.
- Stop all tracks after testing so the camera indicator light turns off.
- Do not save streams or record audio outside test objectives.

Do not call `getUserMedia` on page load. Trigger it from an explicit user action and explain why.

### 5.3 Notifications

Test:

- `Notification` API exists.
- Initial `Notification.permission`.
- `requestPermission` runs only after a user action.
- Allow, deny, and default.
- Browser blocks prompts or requires PWA installation on certain platforms.
- Do not send notifications with sensitive content visible on lock screens.
- Service Worker notifications and Push permissions are tested separately.

Notification permission does not prove the Push API or service worker is ready.

### 5.4 Clipboard

APIs: `navigator.clipboard.readText()`, `writeText()`, `read()`, and `write()`.

Test:

- Secure context.
- User activation/focus if required by the browser.
- Permission descriptors `clipboard-read`/`clipboard-write` if querying is supported.
- Reading and writing with explicit user actions.
- Browsers may allow write while restricting read.
- User-triggered `paste` events differ from calling `clipboard.readText()`.
- Permission state does not guarantee every clipboard operation succeeds.

Never read the clipboard automatically on page load or send clipboard contents to the server for debugging.

### 5.5 Fullscreen

APIs: `Element.requestFullscreen()` and `document.exitFullscreen()`.

Test:

- API exists.
- `requestFullscreen` is called after transient user activation.
- Document is not blocked by Permissions Policy.
- iframes require `allow="fullscreen"` when appropriate.
- Escape, tab switching, and navigation exit fullscreen.
- `fullscreenchange` event updates the UI.
- Do not treat fullscreen as a typical permission prompt; user activation and policy are the key conditions.

### 5.6 Screen capture

API: `navigator.mediaDevices.getDisplayMedia()`.

Test:

- API and secure context.
- Called after user activation.
- Browser displays a chooser to pick screen/window/tab.
- User cancels the chooser.
- Track ends when the user clicks Stop sharing.
- Listen for track `ended` and update the UI.
- Do not store or transmit screen captures without a clear purpose.

Do not assume Playwright `grantPermissions` can bypass the chooser. Screen capture typically uses a dedicated source-selection UI; automation requires browser- and environment-specific mechanisms.

### 5.7 Bluetooth, USB, Serial, and HID

Device APIs generally require a secure context, user activation, a device picker, and may persist permissions per device. They do not necessarily have corresponding Permissions API descriptors or uniform support.

Test:

- Feature detection.
- Browser/OS compatibility.
- User activation before opening the picker.
- User canceling the picker.
- Unsupported device or disconnection.
- Origin accesses only the device selected by the user.
- Revoking device permissions in site settings.
- Do not enumerate or access devices outside intended scope.

Do not use generic permission-mocking automation to conclude that real hardware pickers behave properly.

## 6. Permissions Policy and iframes

### 6.1 Browser permission and Permissions Policy are two different layers

Browser permission reflects the user's or browser profile's decision. Permissions Policy restricts which documents and frames are allowed to use a feature.

Example response header:

~~~http
Permissions-Policy: geolocation=(self), camera=(), microphone=(), fullscreen=(self "https://video.example.net"), display-capture=(self)
~~~

In this example:

- Geolocation is permitted for same-origin.
- Camera and microphone are disabled for all origins.
- Fullscreen is permitted for same-origin and the specified video origin.

If the policy blocks a feature, a user having granted browser permission does not override the policy.

When Permissions Policy blocks a powerful feature, the Permissions API may reflect the state as `denied`. Therefore, a `denied` state does not always prove the user clicked Block; cross-check response headers, iframe policies, and browser settings. Notifications are an exception because they are not a policy-controlled feature.

### 6.2 iframes require proper delegation

Example parent allowing a widget origin to use geolocation:

~~~http
Permissions-Policy: geolocation=(self "https://maps.example.net")
~~~

~~~html
<iframe
  src="https://maps.example.net/embed"
  allow="geolocation"
  title="Map">
</iframe>
~~~

Both the ancestor's policy and the iframe's `allow` attribute must permit it. A child cannot re-enable a feature disabled by an ancestor.

### 6.3 Frame test matrix

| Case | Parent policy | iframe `allow` | Child origin | Outcome to verify |
|---|---|---|---|---|
| F01 | Allows `self` and child | Feature included | Listed cross-origin | API can proceed to browser permission check |
| F02 | Allows `self` only | Feature included | Unlisted cross-origin | Feature remains restricted by policy |
| F03 | Disables feature | Broad `allow` | Same/cross-origin | Child cannot re-enable it |
| F04 | Allows child | Missing `allow` | Cross-origin | Container policy may block delegation |
| F05 | Allows child | Includes `allow` | Same-origin child | Check inheritance and effective policy |
| F06 | Allows child | Includes `allow` | Redirects to another origin | Check destination origin and delegation |

### 6.4 Test response headers, not just server config

Use DevTools Network to inspect the final HTML response of the parent and each iframe. CDNs, proxies, or middleware can strip or overwrite `Permissions-Policy`. Record post-redirect URLs and exact origins including scheme, host, and port.

### 6.5 Sandbox and policy both take effect

Iframe `sandbox` can change the origin to an opaque origin if `allow-same-origin` is absent, while restricting scripts and navigation. Permissions Policy does not replace `sandbox`, CSP `frame-src`, or `frame-ancestors`. Test each mechanism independently and in combination per design.

## 7. User activation, focus, and API preconditions

### 7.1 Granting permission does not create user activation

Some APIs require transient user activation, such as fullscreen, `getDisplayMedia`, and clipboard reads in many browsers. Granting permission does not substitute for user interaction.

~~~js
button.addEventListener("click", async () => {
  try {
    await document.documentElement.requestFullscreen();
  } catch (error) {
    showError(error.name);
  }
});
~~~

Calling `requestFullscreen` from a timer or automatically after page load may reject even if the feature is allowed by policy.

### 7.2 Automation must generate user-like input

In Playwright, use `locator.click()` to generate an interactive action:

~~~js
await page.getByRole("button", { name: "Enable fullscreen" }).click();
~~~

Do not use `page.evaluate()` to call an activation-gated API and conclude that real users are also blocked. `evaluate` runs script inside the page and does not represent trusted user input.

### 7.3 Focus and visibility

Clipboard, notifications, and certain other APIs have conditions tied to the active tab, document focus, or visibility. Test:

- Tab active and in foreground.
- Tab in background.
- Window unfocused.
- Document hidden.
- Browser permission granted while focus requirements are unmet.

Record the actual error rather than inferring the cause solely from permission state.

## 8. Classifying errors in permission testing

### 8.1 Common DOMExceptions

| Error name | Possible causes | Next check |
|---|---|---|
| `NotAllowedError` | User denied, policy blocked, missing activation, or browser rejected | Check permission, Permissions Policy, user gesture, and Console |
| `SecurityError` | Secure context or security restriction | Check scheme, origin, and policy |
| `NotFoundError` | No matching device/track | Check devices and constraints |
| `NotReadableError` | Device exists but unreadable, possibly busy or OS blocked | Check OS settings, hardware, and other apps |
| `AbortError` | Operation canceled or could not complete | Check lifecycle and device |
| `OverconstrainedError` | Constraints cannot be satisfied | Inspect failing constraint and relax requirements |
| `TypeError` | Invalid API/descriptor/argument or missing precondition | Check feature detection and parameter structure |

Error names and messages can vary by API/browser. Do not display raw internal browser error messages as authoritative explanations of root cause.

### 8.2 Distinguishing denial from missing hardware

Camera denied and camera missing are two distinct situations:

- Denied: user or policy prohibits access.
- `NotFoundError`: no matching device/track exists.
- `NotReadableError`: device exists but cannot be read.
- `OverconstrainedError`: requested constraints cannot be satisfied.

The UI should provide tailored guidance instead of merely displaying “Cannot open camera.”

### 8.3 Do not classify mechanically by error message text

Message strings can vary by browser and locale. Rely on `error.name`, `error.code` where defined by the API, permission state when supported, and request context. Never parse message strings to make authorization or security decisions.

## 9. Designing a manual test suite

### 9.1 Per-feature checklist

For each feature, run these cases:

1. API unsupported.
2. Secure context unmet.
3. Permission state `prompt`/`default`.
4. User grants.
5. User denies.
6. User dismisses/cancels.
7. Permission previously granted.
8. Permission previously denied.
9. Revoked while page is open.
10. Revoked then reloaded.
11. Fresh browser profile.
12. OS permission disabled.
13. Device does not exist.
14. Device busy or unreadable.
15. API invoked without user activation.
16. Blocked by Permissions Policy.
17. Valid iframe delegation.
18. Missing iframe delegation or wrong origin.
19. Mobile browser/WebView.
20. Fallback UI and cleanup.

### 9.2 Testing without granting permission

A well-built application still provides a useful path when users decline. Check:

- Users can skip the feature.
- Core content is not unreasonably locked.
- Prompts are not displayed repeatedly.
- Instructions exist for re-enabling permissions in browser settings.
- No requests are sent to device APIs after denial.
- Stale data is not cached and presented as fresh data.
- Sensitive contents are not logged.

### 9.3 Testing least-privilege requests

Assess whether the application requests permissions too early or too broadly:

- Request camera only when the user enables the camera feature.
- Request microphone only if the task requires audio.
- Do not request geolocation on pages that do not use location.
- Do not request clipboard read when only write is needed.
- Do not use camera/microphone as a substitute for functionality that works with standard inputs.
- Do not request permissions for an entire widget if only one frame requires the feature.

### 9.4 Testing multi-tab and account switching

Browser permissions generally belong to an origin/profile rather than an application account. When a user logs out and logs into another account, camera permission may remain `granted` for that same origin.

Tests must verify the application:

- Does not treat permission as session authentication.
- Does not keep old streams running after logout.
- Stops tracks and releases resources.
- Clears user data from the UI.
- Does not share permission results or device data across accounts.
- Does not transmit data from an old session after switching accounts.

## 10. Automating with Playwright

### 10.1 Which cases suit automation?

Playwright is effective for verifying:

- UI when API permission state is already granted.
- Geolocation API with mocked coordinates.
- Fallback UI when permission is explicitly set to denied in Chromium.
- Permissions scoped by origin/context.
- No permission requests fired on page load.
- Stream cleanup and UI state reset.
- Flow regressions across reloads.

Automation does not replace manual testing for real prompts, OS permission dialogs, browser pickers, real hardware, enterprise profiles, and WebViews. Automation grant APIs vary across engines/browsers.

### 10.2 Setup

In a dedicated test directory:

~~~bash
npm init -y
npm install --save-dev @playwright/test
npx playwright install chromium
~~~

The examples below use Chromium. If running Firefox or WebKit, check descriptor and emulation support in your Playwright version.

### 10.3 Minimal test page

The app page needs a geolocation button with ID `geo` and a result area `result`. On click, the page calls `getCurrentPosition` and displays only success/error, never coordinates:

~~~js
const result = document.querySelector("#result");

document.querySelector("#geo").addEventListener("click", () => {
  if (!navigator.geolocation) {
    result.textContent = "UNSUPPORTED";
    return;
  }

  navigator.geolocation.getCurrentPosition(
    () => {
      result.textContent = "SUCCESS";
    },
    error => {
      result.textContent = "ERROR:" + error.code;
    },
    {
      timeout: 5000,
      maximumAge: 0
    }
  );
});
~~~

### 10.4 Testing geolocation grant

~~~ts
import { test, expect } from "@playwright/test";

test("geolocation succeeds when permission is granted", async ({ browser }) => {
  const origin = "http://localhost:3000";
  const context = await browser.newContext();

  await context.grantPermissions(["geolocation"], { origin });
  await context.setGeolocation({
    latitude: 21.0285,
    longitude: 105.8542
  });

  const page = await context.newPage();
  await page.goto(origin);

  await page.locator("#geo").click();
  await expect(page.locator("#result")).toHaveText("SUCCESS");

  await context.close();
});
~~~

Coordinates are mock test data. The application confirms only API success and neither displays nor transmits coordinates.

### 10.5 Testing denied in Chromium via CDP

Playwright provides grant/clear permissions APIs; to set an explicit `denied` state in Chromium, you can use Chrome DevTools Protocol. This is a Chromium-specific test, not a portable cross-engine API:

~~~ts
import { test, expect } from "@playwright/test";

test("geolocation is denied in Chromium", async ({ browser, browserName }) => {
  test.skip(browserName !== "chromium", "Browser.setPermission is Chromium-specific");
  const origin = "http://localhost:3000";
  const context = await browser.newContext();
  const page = await context.newPage();

  const cdp = await context.newCDPSession(page);

  await cdp.send("Browser.setPermission", {
    permission: { name: "geolocation" },
    setting: "denied",
    origin
  });

  await page.goto(origin);
  await page.locator("#geo").click();

  await expect(page.locator("#result")).toHaveText("ERROR:1");

  await context.close();
});
~~~

If your browser/Playwright version does not support this CDP command, skip the automation case and test denial manually via Site settings. Do not substitute an assumption that `grantPermissions([])` means `denied` on every browser.

### 10.6 Testing permission query

~~~ts
import { test, expect } from "@playwright/test";

test("permission query is observable when descriptor is supported", async ({ page }) => {
  await page.goto("http://localhost:3000");

  const result = await page.evaluate(async () => {
    if (!navigator.permissions?.query) {
      return "api-unsupported";
    }

    try {
      const status = await navigator.permissions.query({
        name: "geolocation"
      });

      return status.state;
    } catch (error) {
      return "descriptor-unsupported:" + error.name;
    }
  });

  const normalized = result.startsWith("descriptor-unsupported:")
    ? "api-unsupported"
    : result;

  expect(["granted", "denied", "prompt", "api-unsupported"])
    .toContain(normalized);
});
~~~

This test verifies only query behavior. It does not prove the geolocation API will succeed; call the real API as in the two tests above.

### 10.7 Testing no permission request on page load

~~~ts
import { test, expect } from "@playwright/test";

test("page load does not invoke geolocation", async ({ page }) => {
  await page.addInitScript(() => {
    const original = navigator.geolocation.getCurrentPosition.bind(
      navigator.geolocation
    );

    let calls = 0;

    Object.defineProperty(window, "__geoCalls", {
      get: () => calls
    });

    Object.defineProperty(navigator.geolocation, "getCurrentPosition", {
      configurable: true,
      value: (...args: Parameters<Geolocation["getCurrentPosition"]>) => {
        calls += 1;
        return original(...args);
      }
    });
  });

  await page.goto("http://localhost:3000");
  await expect.poll(() => page.evaluate(
    () => (window as Window & { __geoCalls?: number }).__geoCalls
  ))
    .toBe(0);
});
~~~

This checks application code behavior rather than simulating a browser prompt. In a TypeScript test suite, you can declare types for `__geoCalls` or use a dedicated fixture to avoid unnecessary type assertions.

### 10.8 Clearing permissions between tests

Each test should use a new `BrowserContext` to isolate cookies, storage, and permission overrides. You can use:

~~~js
await context.clearPermissions();
await context.close();
~~~

`clearPermissions` removes automation overrides; it does not clear all OS settings or enterprise policies. Closing the context after each test prevents state from leaking into the next test.

### 10.9 Camera and microphone with fake devices

Chromium can run with fake media devices to test `getUserMedia` flows without a physical camera. Example launch args config:

~~~ts
import { defineConfig } from "@playwright/test";

export default defineConfig({
  use: {
    launchOptions: {
      args: [
        "--use-fake-device-for-media-stream",
        "--use-fake-ui-for-media-stream"
      ]
    }
  }
});
~~~

Grant permissions in the context:

~~~ts
await context.grantPermissions(
  ["camera", "microphone"],
  { origin: "http://localhost:3000" }
);
~~~

These flags are specific to Chromium and may vary across browser builds. Fake-device tests confirm only application flow; manual tests with real hardware and OS permissions are still needed.

### 10.10 Automation and user activation

Use `page.click()`/`locator.click()` for actions requiring activation. Never use `evaluate` to invoke APIs directly and claim user activation was simulated.

Different browser automation tools may handle activation differently. If fullscreen, clipboard, or display capture fails in automation, cross-check with manual tests and browser documentation before filing an application bug.

## 11. Manual lab: testing permissions on localhost

### 11.1 Directory structure

~~~text
permission-test-lab/
  server.mjs
  public/
    index.html
    app.js
~~~

### 11.2 Create server.mjs

~~~js
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const root = new URL("./public/", import.meta.url);
const files = new Map([
  ["/", ["index.html", "text/html; charset=utf-8"]],
  ["/index.html", ["index.html", "text/html; charset=utf-8"]],
  ["/app.js", ["app.js", "text/javascript; charset=utf-8"]]
]);

const server = createServer(async (req, res) => {
  const url = new URL(req.url || "/", "http://localhost:3000");

  if (req.method !== "GET" && req.method !== "HEAD") {
    res.writeHead(405, { "Allow": "GET, HEAD" });
    return res.end();
  }

  const entry = files.get(url.pathname);

  if (!entry) {
    res.writeHead(404, {
      "Content-Type": "text/plain; charset=utf-8",
      "X-Content-Type-Options": "nosniff"
    });
    return res.end("Not found");
  }

  try {
    const body = await readFile(new URL(entry[0], root));

    res.writeHead(200, {
      "Content-Type": entry[1],
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
      "Permissions-Policy":
        "geolocation=(self), camera=(self), microphone=(self), fullscreen=(self)",
      "Content-Security-Policy":
        "default-src 'self'; script-src 'self'; style-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'"
    });

    if (req.method === "HEAD") return res.end();
    return res.end(body);
  } catch {
    res.writeHead(500);
    return res.end("Cannot read lab file");
  }
});

server.listen(3000, "localhost", () => {
  console.log("Permission test lab: http://localhost:3000");
});
~~~

### 11.3 Create public/index.html

~~~html
<!doctype html>
<html lang="vi">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Permission test lab</title>
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <h1>Permission test lab</h1>
    <p id="environment"></p>

    <section>
      <h2>Queryable states</h2>
      <button id="inspect" type="button">Read permission state</button>
      <pre id="states">Not checked yet.</pre>
    </section>

    <section>
      <h2>Geolocation</h2>
      <button id="geo" type="button">Try reading location</button>
    </section>

    <section>
      <h2>Camera</h2>
      <button id="camera" type="button">Try camera</button>
    </section>

    <section>
      <h2>Microphone</h2>
      <button id="microphone" type="button">Try microphone</button>
    </section>

    <section>
      <h2>Notifications</h2>
      <button id="notification" type="button">Request notification permission</button>
    </section>

    <section>
      <h2>Result</h2>
      <pre id="result">No action taken yet.</pre>
    </section>
  </main>
</body>
</html>
~~~

### 11.4 Create public/app.js

~~~js
const environment = document.querySelector("#environment");
const states = document.querySelector("#states");
const result = document.querySelector("#result");

environment.textContent = JSON.stringify({
  secureContext: window.isSecureContext,
  origin: location.origin,
  geolocationApi: Boolean(navigator.geolocation),
  mediaDevicesApi: Boolean(navigator.mediaDevices?.getUserMedia),
  notificationApi: "Notification" in window,
  permissionsApi: Boolean(navigator.permissions?.query)
}, null, 2);

async function queryPermission(name) {
  if (!navigator.permissions?.query) {
    return { state: "unsupported-api" };
  }

  try {
    const status = await navigator.permissions.query({ name });

    status.addEventListener("change", () => {
      console.info("Permission changed:", name, status.state);
    });

    return { state: status.state };
  } catch (error) {
    return { state: "descriptor-unsupported", error: error.name };
  }
}

document.querySelector("#inspect").addEventListener("click", async () => {
  const names = [
    "geolocation",
    "camera",
    "microphone",
    "notifications",
    "clipboard-read"
  ];

  const entries = await Promise.all(
    names.map(async name => [name, await queryPermission(name)])
  );

  states.textContent = JSON.stringify(Object.fromEntries(entries), null, 2);
});

document.querySelector("#geo").addEventListener("click", () => {
  if (!navigator.geolocation) {
    result.textContent = "Geolocation API unavailable";
    return;
  }

  navigator.geolocation.getCurrentPosition(
    () => {
      result.textContent = "Geolocation SUCCESS; coordinates are not displayed.";
    },
    error => {
      result.textContent = JSON.stringify({
        result: "Geolocation ERROR",
        code: error.code,
        message: error.message
      }, null, 2);
    },
    {
      timeout: 8000,
      maximumAge: 0,
      enableHighAccuracy: false
    }
  );
});

async function testMedia(kind) {
  if (!navigator.mediaDevices?.getUserMedia) {
    result.textContent = "MediaDevices API unavailable";
    return;
  }

  let stream;

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      audio: kind === "audio",
      video: kind === "video"
    });

    result.textContent = kind + " SUCCESS";
  } catch (error) {
    result.textContent = kind + " ERROR: " + error.name;
  } finally {
    stream?.getTracks().forEach(track => track.stop());
  }
}

document.querySelector("#camera").addEventListener("click", () => {
  void testMedia("video");
});

document.querySelector("#microphone").addEventListener("click", () => {
  void testMedia("audio");
});

document.querySelector("#notification").addEventListener("click", async () => {
  if (!("Notification" in window)) {
    result.textContent = "Notification API unavailable";
    return;
  }

  try {
    const permission = await Notification.requestPermission();
    result.textContent = "Notification permission: " + permission;
  } catch (error) {
    result.textContent = "Notification ERROR: " + error.name;
  }
});
~~~

### 11.5 Run the lab

~~~bash
node server.mjs
~~~

Open:

~~~text
http://localhost:3000
~~~

Verify `secureContext` is `true`. Open DevTools → Network and confirm the HTML response includes `Permissions-Policy`. The lab does not request permissions automatically on page load.

### 11.6 Run manual cases

1. Click Read permission state and note which descriptors the browser supports.
2. Click Try reading location; choose Allow, Block, or dismiss across separate runs.
3. Reset permissions in Site settings and reload to check the initial prompt.
4. Click Try camera and Try microphone separately; confirm tracks are stopped after testing.
5. Click Request notification permission after reading the explanation.
6. Revoke permissions in Site settings, return to the tab, and invoke the API again.
7. Disable browser camera access in OS settings and retry to distinguish browser from OS permissions.
8. Repeat the same tests on another browser or private profile and record differences.

Do not use real locations or devices for production data; the lab stores no coordinates, video, audio, or notification payloads.

### 11.7 Test Permissions Policy blocking a feature

Change the geolocation directive in the server header to:

~~~http
Permissions-Policy: geolocation=(), camera=(self), microphone=(self), fullscreen=(self)
~~~

Restart the server, reload the page, and test geolocation. The API may be blocked even if browser permission was previously `granted`. Specific results and error names can vary by browser; cross-check Console and response headers.

### 11.8 Clean up the lab

Stop the Node server with Ctrl+C. Revoke permissions for `localhost` in Site settings if needed. Do not wipe profile permissions used for other work.

## 12. Compatibility matrix and automation scope

### 12.1 There is no universal permission matrix for every API

Support varies by browser, version, OS, API, and descriptor. A browser may support camera capture without supporting querying the `camera` descriptor via the Permissions API. An API may exist yet be restricted by policy or user activation.

Record support by specific capability rather than simply marking a browser supported/unsupported.

### 12.2 Recommended test matrix

| Runtime | Permissions API | Geolocation | Camera/mic | Notifications | Notes |
|---|---|---|---|---|---|
| Chromium desktop | Queries many common descriptors; feature detection still required | Supported in secure context | Supported with hardware and OS permission | Supported; prompts may be throttled | Playwright/CDP has broad automation capabilities |
| Firefox desktop | Descriptor support differs from Chromium | Supported in secure context | Supported depending on OS/device | Supported with distinct policies | Check permission UI and automation per version |
| Safari macOS | More limited descriptor support depending on version | Supported in secure context | Depends on WebKit, OS privacy settings, and device | Supported per Safari policy | Test on real Safari |
| Chrome Android | Both browser and OS permissions apply | Supported | Depends on Android permission and device | Supported per browser/PWA context | Test both tabs and installed PWAs if relevant |
| Safari iOS | Support and prompts follow WebKit/iOS rules | Supported per secure context and settings | Camera/mic governed by OS and WebKit | Restricted by version and PWA context | Test on real devices |
| Android WebView | Depends on WebView and host app | Host app must handle permissions appropriately | Host app must declare and grant OS permissions | Depends on WebView/host app | Test native bridge and `WebChromeClient` |
| Embedded browser | May be restricted | Depends on host | Depends on host and OS | May differ from primary browsers | Do not extrapolate from desktop browsers |

This is a testing scope matrix, not a minimum-version guarantee. Before release, verify current browser support for each API and descriptor, as well as supported devices/OSes.

### 12.3 Playwright does not replace a browser matrix

Playwright can run Chromium, Firefox, and WebKit, but permission-grant APIs do not guarantee identical semantics across engines. CDP applies only to Chromium-based browsers. Automated tests should log engine and version in results.

Use automation for stable regressions, and manual tests for real prompts, OS settings, hardware, and embedded browsers.

### 12.4 WebDriver and browser-specific permission controls

WebDriver can drive user actions and browser sessions, yet permission prompts/OS pickers are not fully standardized into a single portable API across all browsers. Selenium, Playwright, and CDP differ in capabilities.

If a test must verify real dialogs, use a clean browser profile and manual/OS-specific procedures. Never simulate clicking a prompt once and claim all browsers behave identically.

## 13. Troubleshooting permission tests

| Symptom | Possible cause | Resolution |
|---|---|---|
| `navigator.permissions.query` rejects | Unsupported descriptor or invalid argument | Feature-detect, catch errors, and test the API directly |
| State is `granted` yet API fails | OS/device, user activation, policy, or API condition | Inspect error name, OS settings, and policy |
| State is `prompt` yet no prompt appears | API not called, missing activation, or browser throttled prompt | Call from user gesture and check Console |
| Geolocation returns code 1 | User denied or Permissions Policy blocked | Check Site settings and response headers |
| Camera returns `NotFoundError` | No matching device | Check attached hardware and constraints |
| Camera returns `NotReadableError` | Device busy or OS denies browser access | Close other apps, check OS privacy settings |
| API fails on an HTTP page | Not a secure context | Use HTTPS or `localhost` |
| iframe blocked despite user grant | Ancestor policy or `allow` attribute mismatch | Inspect the entire frame chain |
| Playwright differs from real browser | Permission emulation and user activation differ | Record engine/version and run manual regression |
| Permission stays `granted` after logout | Permission binds to origin/profile, not account | Stop streams and decouple permissions from session |
| Permission revoked yet UI doesn't update immediately | Browser doesn't fire `change` or component doesn't re-query | Re-query on tab focus/visibility return |
| OS granted permission yet browser denied | Separate browser-level permission | Check Site settings |
| Browser granted yet OS denied | Separate OS permission | Enable browser access in OS settings |
| Fullscreen fails | Missing user activation or policy | Call from click and check `allow`/headers |
| Screen capture picker doesn't open in test | Automation does not emulate picker | Run manual test or browser-specific mechanism |

## 14. Comprehensive test case matrix

| ID | Feature | State/Context | Outcome to verify |
|---|---|---|---|
| PT01 | Geolocation | Secure + granted | API succeeds with mocked coordinates |
| PT02 | Geolocation | Denied | Error code 1 and fallback |
| PT03 | Geolocation | Policy disabled | API blocked; do not assume definite user denial |
| PT04 | Geolocation | Insecure context | API unavailable or blocked |
| PT05 | Geolocation | Timeout | UI stops waiting and does not leave a spinner stuck |
| PT06 | Camera | Granted + fake device | `getUserMedia` succeeds, tracks stopped |
| PT07 | Camera | Denied | `NotAllowedError` or appropriate error; UI shows guidance |
| PT08 | Camera | No device | `NotFoundError` |
| PT09 | Camera | Device busy/OS denied | `NotReadableError` or browser-specific error |
| PT10 | Microphone | Camera denied, microphone granted | Permissions handled independently |
| PT11 | Notifications | Default | Prompt appears only after user action |
| PT12 | Notifications | Denied | No repeated prompts; UI guides to settings |
| PT13 | Clipboard | No user activation | API rejected per browser policy |
| PT14 | Clipboard | User gesture + granted | Matching operation succeeds |
| PT15 | Fullscreen | Click activation | Enters fullscreen if policy allows |
| PT16 | Fullscreen | Timer/no activation | Request fails |
| PT17 | Screen capture | User cancels picker | UI returns to idle state |
| PT18 | Screen capture | User stops sharing | Track `ended` fires and UI updates |
| PT19 | iframe | Child origin delegated | API can proceed to permission check |
| PT20 | iframe | Child not on allowlist | Feature restricted by policy |
| PT21 | iframe | Ancestor disables feature | Child cannot re-enable it |
| PT22 | Lifecycle | Grant then reload | Check persistence in profile |
| PT23 | Lifecycle | Revoke while active | UI cleans up and subsequent calls fail |
| PT24 | Account | Logout/login different account | Old streams or session data not retained |
| PT25 | Browser profile | Fresh profile | Does not unexpectedly inherit grants |
| PT26 | OS | Browser grant, OS deny | API must not be treated as succeeding |
| PT27 | Automation | New context | State isolated across tests |
| PT28 | Automation | CDP denied | Chromium-only; results record engine explicitly |

## 15. Self-check questions

**Question 1.** Does `navigator.permissions.query()` display a prompt?

**Answer:** No. `query()` only reads the state of a permission descriptor if supported by the browser. Only invoking the real API can trigger a prompt.

**Question 2.** Does a `granted` permission state guarantee the camera will open?

**Answer:** No. OS permissions, hardware availability, user activation, Permissions Policy, and API preconditions can still cause the operation to fail.

**Question 3.** Does CORS grant geolocation or camera permissions?

**Answer:** No. CORS controls cross-origin response reading; browser permissions and Permissions Policy govern browser features.

**Question 4.** Why test secure contexts?

**Answer:** Many sensitive APIs are exposed only in secure contexts. Plain HTTP LAN addresses are not necessarily treated by browsers as trustworthy like `localhost`.

**Question 5.** Why not call `requestPermission` immediately on page load?

**Answer:** Unexpected prompts make it hard for users to understand why access is needed, may be throttled by browsers, and encourage unnecessary permission grants. Request only after an intentional user action.

**Question 6.** How does Permissions Policy differ from browser permission?

**Answer:** Browser permission reflects the user's/browser's decision; Permissions Policy restricts which documents and frames may use a feature. A child cannot re-enable a feature disabled by an ancestor.

**Question 7.** Does `NotAllowedError` always mean the user clicked Block?

**Answer:** No. Policy, missing user activation, or browser/OS restrictions can also result in a denial error.

**Question 8.** Why must camera tests stop `MediaStream` tracks?

**Answer:** To release the hardware device, stop capture, and avoid leaving the camera/microphone active after the test finishes.

**Question 9.** Why are Playwright CDP permission tests non-portable?

**Answer:** CDP is a Chromium protocol. Firefox, WebKit, Safari, WebViews, and OS pickers have separate mechanisms.

**Question 10.** Do permissions belong to an application account?

**Answer:** Permissions are normally managed per origin and browser profile. Logout does not automatically revoke browser permissions; the application must clean up streams and session data separately.

## 16. Pre-release checklist

### Design and UX

- [ ] Request only features that are genuinely needed.
- [ ] Explain the purpose before triggering a prompt.
- [ ] Request permissions after an explicit user action.
- [ ] Provide a useful path when the user denies or dismisses.
- [ ] Do not repeat prompts endlessly.
- [ ] Do not spoof browser permission prompt UI.

### Browser and API

- [ ] Check API availability.
- [ ] Check secure context.
- [ ] Wrap Permissions API queries in `try/catch`.
- [ ] Do not treat unsupported descriptors as `denied`.
- [ ] Call the real API after checking state.
- [ ] Verify user activation/focus when required by the API.
- [ ] Classify error names/codes per API.
- [ ] Never log coordinates, video, audio, or clipboard data.

### Policy and frames

- [ ] Inspect `Permissions-Policy` on actual HTML responses.
- [ ] Check the full ancestor policy chain.
- [ ] Check iframe `allow` attributes and exact origins.
- [ ] Test `sandbox` independently from Permissions Policy.
- [ ] Test redirects and destination origins if iframes navigate.
- [ ] Never use CORS as a permission-granting mechanism.

### Automation and operations

- [ ] Use a fresh browser context for each test.
- [ ] Explicitly grant/revoke permissions by origin.
- [ ] Record engine/version for CDP-specific tests.
- [ ] Use fake devices and mocked coordinates where appropriate.
- [ ] Manually test real prompts and OS settings.
- [ ] Test target private profiles, mobile browsers, and WebViews.
- [ ] Stop streams, clear watches, and clean up when tests finish.
- [ ] Do not treat automation as proof of compatibility across all browsers.
- [ ] Record results and errors without sensitive data.

**Key takeaway:** Permission testing must verify the entire path from API capability, secure context, and Permissions Policy down to browser grant, user activation, OS, and hardware. Combine state inspection with real API calls, test grant/deny/revoke flows, keep permissions least-privilege, and use automation strictly within the scope each browser supports.

## References

- [W3C — Permissions](https://www.w3.org/TR/permissions/)
- [W3C — Permissions Registry](https://www.w3.org/TR/permissions/#permissions-registry)
- [W3C — Permissions Policy](https://www.w3.org/TR/permissions-policy/)
- [MDN — Permissions API](https://developer.mozilla.org/en-US/docs/Web/API/Permissions_API)
- [MDN — Permissions Policy guide and relationship with Permissions API](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)
- [MDN — Permissions.query()](https://developer.mozilla.org/en-US/docs/Web/API/Permissions/query)
- [MDN — PermissionStatus](https://developer.mozilla.org/en-US/docs/Web/API/PermissionStatus)
- [MDN — Geolocation API](https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API)
- [MDN — MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia)
- [MDN — Notification.requestPermission()](https://developer.mozilla.org/en-US/docs/Web/API/Notification/requestPermission_static)
- [MDN — Permissions-Policy header](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy)
- [Playwright — BrowserContext.grantPermissions()](https://playwright.dev/docs/api/class-browsercontext#browser-context-grant-permissions)
- [Playwright — BrowserContext.clearPermissions()](https://playwright.dev/docs/api/class-browsercontext#browser-context-clear-permissions)
- [Chrome DevTools Protocol — Browser.setPermission](https://chromedevtools.github.io/devtools-protocol/tot/Browser/#method-setPermission)
