# Browser permission — managing access permissions for sensitive features

> **Chapter:** Permissions  
> **Objective:** Understand the browser permission model, permission granting lifecycle, and the `granted`, `denied`, and `prompt` states; distinguish the Permissions API from APIs that actually request permissions; safely use camera, microphone, geolocation, notifications, and clipboard; control iframes with Permissions Policy; handle permission denial, revocation, and test in a real browser.

## 1. What is a browser permission?

A website may need to use sensitive device or browser features, such as:

- Camera and microphone for video calls.
- Location to find places near the user.
- Notifications to send alerts.
- Clipboard to read or write copied content.
- Other features such as fullscreen, MIDI, USB, Bluetooth, or device access.

A browser permission is the mechanism by which the browser prompts the user or applies a previously saved decision before allowing a document to use a feature. The goal is to give the user control over how websites access sensitive data or hardware.

For example, when an application calls `getUserMedia()` to open the camera, the browser may display a prompt for the user to allow or deny access. If permission was previously granted or denied, the browser may apply the current decision without showing a new prompt.

**Permission is not business authorization.** The browser may allow a website to use the camera, but the server still must authenticate the user and verify permission to join the meeting room. Similarly, permission to read location does not mean the user is authorized to view all data associated with that location.

## 2. Distinguishing browser permission, application authorization, and OS permission

An operation may depend on multiple permission layers:

| Layer | Question |
| --- | --- |
| Browser permission | Does the browser allow the website to use the feature? |
| Permissions Policy | Is this document/iframe allowed to request the feature in the current context? |
| Operating system | Does the OS allow the browser to access the camera, microphone, location, or clipboard? |
| Application authorization | Does the current user have permission to perform the business action? |

For example, a video call may require:

1. HTTPS or a secure context.
2. Permissions Policy allowing camera and microphone in the document.
3. The user granting permission to the browser.
4. The operating system allowing the browser to access the device.
5. The application authenticating the user and authorizing them to join the room.

If one layer denies access, the feature may not work even if the other layers allow it. Do not use a single permission state to infer the user's entire access rights.

## 3. Permission lifecycle and states

The Permissions API represents permission state using three common values:

| State | Meaning |
| --- | --- |
| `granted` | The browser currently allows the feature in the current context |
| `denied` | Permission is currently denied or blocked by policy |
| `prompt` | No decision has been applied yet; an operation requesting the feature may need to prompt |

`prompt` does not mean the browser has already displayed a dialog. It only indicates that no final allow/deny state has been applied according to the browser's permission model.

General lifecycle:

```mermaid
stateDiagram-v2
  [*] --> prompt
  prompt --> granted: User allows
  prompt --> denied: User denies
  granted --> denied: Permission revoked / policy changed
  denied --> prompt: User resets permission
  denied --> granted: User changes decision
  granted --> [*]: Session / context ends
```

The duration of a decision depends on the browser, feature, user settings, and the choice made in the prompt. Some browsers support one-time permissions or permissions only for the duration of the visit; other decisions are stored longer. Applications must not assume that any permission persists permanently.

## 4. Permissions API is for checking state, not requesting permission

The Permissions API provides `navigator.permissions.query()` to query the state of a permission descriptor supported by the browser:

```js
async function inspectCameraPermission() {
  if (!navigator.permissions?.query) {
    return { supported: false, state: "unknown" };
  }

  try {
    const status = await navigator.permissions.query({
      name: "camera",
    });

    return {
      supported: true,
      state: status.state,
    };
  } catch (error) {
    // The descriptor may not be supported by the browser yet.
    return {
      supported: false,
      state: "unknown",
      reason: error.name,
    };
  }
}
```

Not all browsers support every descriptor. Some calls may reject if the descriptor is not implemented. Use feature detection and error handling.

The Permissions API **does not display a prompt and does not grant permissions by itself**. To use a feature, the application must call the corresponding API, for example:

- Camera/microphone: `navigator.mediaDevices.getUserMedia()`.
- Geolocation: `navigator.geolocation.getCurrentPosition()` or `watchPosition()`.
- Notifications: `Notification.requestPermission()`.
- Clipboard: `navigator.clipboard.readText()` or `writeText()`, subject to browser conditions.

Do not call `query()` and interpret `prompt` as "the user has denied permission". It is the state where no active decision has been made yet.

## 5. Monitoring permission state changes

The result from `query()` is a `PermissionStatus`. The browser may fire a `change` event when the state is updated:

```js
async function watchGeolocationPermission() {
  if (!navigator.permissions?.query) return;

  try {
    const status = await navigator.permissions.query({
      name: "geolocation",
    });

    function renderState() {
      console.log("Geolocation permission:", status.state);
    }

    status.addEventListener("change", renderState);
    renderState();

    // When the component is destroyed:
    return () => {
      status.removeEventListener("change", renderState);
    };
  } catch (error) {
    console.warn("Cannot watch permission:", error.name);
  }
}
```

Do not rely on the `change` event as the sole source of truth for state. Handle API errors and re-check state when the user returns to the application or when a feature operation fails.

## 6. Secure context and user activation

Many sensitive APIs only work in a **secure context**, usually HTTPS. Some development environments such as `localhost` are treated as secure contexts by browsers under specific rules.

Example check:

```js
if (!window.isSecureContext) {
  showMessage("This feature requires a secure HTTPS connection.");
}
```

Some APIs also require **user activation** — a direct user action such as a click or key press. This reduces the risk of websites automatically opening prompts or reading data unexpectedly.

Design the flow as follows:

1. Explain what permission the feature needs and why.
2. Have the user actively click a button to enable the feature.
3. Inside that action's handler, call the required API.
4. Display the result, denial state, and how to proceed.

Do not automatically request camera, microphone, geolocation, or notification permission on page load if the user does not yet understand the reason.

## 7. Camera and microphone

Camera/microphone are accessed via the MediaDevices API:

```js
async function startVideoPreview(videoElement) {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("Browser does not support getUserMedia.");
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    video: true,
    audio: false,
  });

  videoElement.srcObject = stream;
  await videoElement.play();

  return stream;
}
```

This function should be called after the user clicks an "Enable camera" button. When the camera is no longer needed, stop all tracks:

```js
function stopMediaStream(stream) {
  for (const track of stream.getTracks()) {
    track.stop();
  }
}
```

A common bug is only hiding the video element without stopping the tracks. In that case, the camera/microphone may remain active. Stop tracks when the user turns off the device, leaves the room, or when the component unmounts.

### Request only the devices actually needed

If only the camera is needed, do not request audio:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  video: true,
  audio: false,
});
```

If the microphone is needed but the camera is not:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  video: false,
  audio: true,
});
```

Do not request both camera and microphone out of habit. Narrowing the permission scope helps users understand the request and reduces the data that could be collected.

## 8. Geolocation

The Geolocation API requires location permission and typically only works in a secure context:

```js
function locateUser() {
  if (!navigator.geolocation) {
    showMessage("Browser does not support geolocation.");
    return;
  }

  navigator.geolocation.getCurrentPosition(
    (position) => {
      const { latitude, longitude, accuracy } = position.coords;
      showLocation({ latitude, longitude, accuracy });
    },
    (error) => {
      showLocationError(error.code);
    },
    {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 30000,
    },
  );
}
```

Call `locateUser()` after an explicit action such as "Find places near me". The options mean:

- `enableHighAccuracy`: requests higher accuracy when possible; may consume more battery or take longer.
- `timeout`: limits the wait time.
- `maximumAge`: allows using a recently cached position within the specified time window.

Do not request the highest accuracy by default. If you only need to select a city or nearby region, you may not need the highest precision coordinates the device supports.

### Handling geolocation errors

Common error codes:

| Code | Meaning |
| --- | --- |
| `1` | User or policy denied permission |
| `2` | Position could not be determined |
| `3` | Request timed out |

Do not display a "you denied permission" message when the actual error is a timeout or the device could not determine the position.

## 9. Notifications

The Notifications API allows a website to display notifications via the browser/OS when supported and permitted by the user.

Check support and state:

```js
if (!("Notification" in window)) {
  showMessage("Browser does not support notifications.");
} else {
  console.log(Notification.permission);
}
```

Common values of `Notification.permission`:

- `"granted"`: allowed to display notifications.
- `"denied"`: denied.
- `"default"`: no explicit decision has been made yet; the application should treat it as not yet granted.

Request permission only after the user understands the benefit, such as clicking "Enable order notifications":

```js
async function enableNotifications() {
  if (!("Notification" in window)) return "unsupported";

  const permission = await Notification.requestPermission();
  return permission;
}
```

Do not call `requestPermission()` immediately on page load. Unexpected prompts easily cause users to deny permission and create an annoying experience. Some browsers only allow requesting permission inside a user gesture or have specific rules for notification prompts.

For background notifications, applications typically need a Service Worker and the Push API; Notification permission does not automatically register a push subscription and does not authenticate notification content. The server must control subscriptions, permission to receive notifications, and the content sent.

## 10. Clipboard

The Clipboard API can read from or write to the clipboard. This is sensitive data because the clipboard may contain passwords, verification codes, private URLs, or content the user just copied.

Writing text usually requires a secure context and user activation:

```js
async function copyInviteLink(inviteUrl) {
  await navigator.clipboard.writeText(inviteUrl);
  showMessage("Link copied.");
}
```

Reading the clipboard:

```js
async function readClipboardText() {
  const text = await navigator.clipboard.readText();
  return text;
}
```

Reading the clipboard is more strictly controlled than writing; browsers may require permission, user activation, or other contextual conditions. Behavior varies by browser and platform.

Do not read the clipboard automatically as soon as the user opens the page. Bind the read action to a clearly labeled button such as "Paste verification code", and read only the data needed.

Do not assume every browser supports the `clipboard-read` or `clipboard-write` Permissions API descriptors. Try the actual API and handle errors rather than relying on permission queries.

## 11. Permissions Policy: restricting features in a document

Permissions Policy (formerly Feature Policy) allows a document's response to restrict which features can be used and in which contexts.

Example disabling camera, microphone, and geolocation:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=()
```

Example allowing only the same-origin document:

```http
Permissions-Policy: camera=(self), microphone=(self), geolocation=(self)
```

This policy restricts feature usage at the document level. It does not grant browser permission by itself and does not replace the user prompt.

A feature can be blocked by Permissions Policy even when the user has already granted permission in the browser. In that case, calling the API may fail and the Console may log a policy warning.

### Scope and allowlists

Directives have different default allowlists depending on the feature and browser. Explicitly declare the required features instead of relying on default allowlists.

Some examples:

| Directive | Purpose |
| --- | --- |
| `camera` | Camera |
| `microphone` | Microphone |
| `geolocation` | Location |
| `fullscreen` | Fullscreen |
| `payment` | Payment Request API in supporting browsers |

Not every browser feature has a Permissions Policy directive. Check support before designing a policy around a specific directive.

## 12. Allowing iframes to use features with allow

A parent page can delegate certain features to an iframe via the `allow` attribute:

```html
<iframe
  src="https://meet.partner.example/room"
  title="Meeting room"
  allow="camera; microphone"
></iframe>
```

For cross-origin iframes, delegation must be permitted by the parent document's policy and other browser conditions. The `allow` attribute cannot expand permissions beyond the limits set by an ancestor's response header.

Example header allowing only the application's origin and a partner origin:

```http
Permissions-Policy: camera=(self "https://meet.partner.example"), microphone=(self "https://meet.partner.example"), geolocation=()
```

Iframe:

```html
<iframe
  src="https://meet.partner.example/room"
  allow="camera https://meet.partner.example; microphone https://meet.partner.example"
  title="Meeting room"
></iframe>
```

Check syntax and support on target browsers. If the top-level response sets `camera=()`, an iframe cannot re-enable the camera using the `allow` attribute.

### Do not delegate broadly

Grant only the features the widget actually needs. An ad iframe or content widget should not be granted camera, microphone, or geolocation without a clear business requirement.

## 13. Sandbox and permissions in iframes

An iframe sandbox restricts the capabilities of the child document. It can affect origin, scripts, forms, popups, and other APIs:

```html
<iframe
  src="https://widget.example.net/"
  sandbox="allow-scripts"
  title="Isolated widget"
></iframe>
```

A sandboxed iframe without `allow-same-origin` typically has an opaque origin. This can affect how the browser handles permissions and communication with the parent.

Do not add `allow-same-origin` or other sandbox tokens just to make an API work. Evaluate each permission, origin, and capability of the iframe content; if sensitive features are required, use a separate origin and minimal policy delegation.

Permissions Policy and sandbox address different layers:

- Permissions Policy restricts which features are allowed to be used.
- Sandbox restricts the capabilities of the child browsing context.
- Browser permission records the user's decision.

All relevant conditions must be satisfied.

## 14. Permission prompts and user experience

A prompt is a security decision made by the user, not an onboarding step to be forced through at all costs.

A good flow:

1. Explain what the feature will do.
2. State why the permission is needed and what data will be used.
3. Let the user actively click a button to enable the feature.
4. Request permission only at the moment it is needed.
5. If denied, provide an alternative way to use the functionality.
6. Allow turning off the feature and stopping device access.

Avoid:

- Showing prompts immediately on page load without context.
- Repeatedly prompting after the user denies permission.
- Using fake buttons or pressuring copy to force the user to grant permission.
- Hiding audio recording, video recording, or location collection.
- Requesting multiple permissions at once when only one is currently needed.

Do not use "please enable permissions in Settings" as the only feedback. Explain why the feature does not work and allow continuing with another option.

## 15. Permissions can be revoked or changed

Users can change their decision in browser settings or operating system settings. Browsers may also automatically revoke certain permissions over time, based on usage policies or when the user has not interacted with the site for a long time.

Applications need to:

- Handle API failures at any time, even after permission was previously granted.
- Monitor `PermissionStatus.change` if supported by the browser.
- Stop streams when the user turns off the camera/microphone.
- Never assume permissions are stored permanently.
- Provide a retry button or instructions to open site settings when appropriate.
- Never automatically reopen the device after the user has actively turned it off.

There is no universal web API that allows a website to revoke all browser permissions on its own. Users control revocation through browser/OS settings; the application should only clean up resources and react to the new state.

## 16. Handling API and permission errors

Do not lump every error into "user denied". For example, with `getUserMedia()`:

| Error name | Possible cause |
| --- | --- |
| `NotAllowedError` | User denied, browser/OS blocked, or Permissions Policy disallowed |
| `NotFoundError` | No matching device found |
| `NotReadableError` | Device cannot be read, possibly already in use or system error |
| `OverconstrainedError` | Requested constraints cannot be satisfied |
| `AbortError` | Device access was aborted or failed |
| `SecurityError` | Context or security policy does not allow it |

Error names and details may vary by browser. Log only necessary metadata, and do not log camera/audio data or sensitive information.

Example handling:

```js
async function requestCamera(videoElement) {
  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false,
    });

    videoElement.srcObject = stream;
    await videoElement.play();
    return stream;
  } catch (error) {
    switch (error.name) {
      case "NotAllowedError":
        showMessage("Camera is not permitted in the browser or on this device.");
        break;
      case "NotFoundError":
        showMessage("No suitable camera was found.");
        break;
      case "NotReadableError":
        showMessage("Camera is in use or cannot be accessed.");
        break;
      default:
        showMessage("Unable to start camera. Please try again.");
    }
    return null;
  }
}
```

User-facing messages should be concise and must not expose stack traces or unnecessary system details.

## 17. Browser permissions do not replace data protection

Once permission is granted, the application must manage the collected data:

- Collect only the data fields needed for the feature.
- Retain data only for as long as necessary.
- Do not send audio/video/location to the server without a clear reason and explicit notice.
- Protect data in transit and at rest.
- Verify authorization before allowing other users to view or download data.
- Provide mechanisms to stop capture, delete data, and revoke subscriptions when requested by the user.

Browser permission only controls client-side access to the feature. It does not determine whether data may be stored, shared, or processed for business purposes.

## 18. Example: controlled camera activation flow

HTML:

```html
<button id="enable-camera" type="button">Enable camera</button>
<button id="disable-camera" type="button">Disable camera</button>
<video id="preview" autoplay muted playsinline></video>
<p id="camera-status" role="status"></p>
```

JavaScript:

```js
const enableButton = document.querySelector("#enable-camera");
const disableButton = document.querySelector("#disable-camera");
const preview = document.querySelector("#preview");
const status = document.querySelector("#camera-status");

let cameraStream = null;

enableButton.addEventListener("click", async () => {
  if (!window.isSecureContext || !navigator.mediaDevices?.getUserMedia) {
    status.textContent = "Camera requires a supported browser and an HTTPS connection.";
    return;
  }

  try {
    cameraStream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false,
    });
    preview.srcObject = cameraStream;
    status.textContent = "Camera is on.";
  } catch (error) {
    status.textContent =
      error.name === "NotAllowedError"
        ? "Camera permission was not granted."
        : "Unable to enable camera.";
  }
});

disableButton.addEventListener("click", () => {
  if (cameraStream) {
    for (const track of cameraStream.getTracks()) {
      track.stop();
    }
  }

  cameraStream = null;
  preview.srcObject = null;
  status.textContent = "Camera is off.";
});
```

This example requests only the camera after a click, does not request the microphone, and stops tracks when the user turns it off. A production application should also add cleanup when the component unmounts, when leaving the room, and when the business workflow ends.

## 19. Testing browser permissions with DevTools and site settings

Practice in a lab application over HTTPS or `localhost`. Use test devices and do not collect other people's data.

### Step 1 — Check secure context

Open Console:

```js
console.log(window.isSecureContext);
```

Verify the page runs in a secure context before testing APIs.

### Step 2 — Check Permissions API support

```js
console.log("permissions" in navigator);
console.log("mediaDevices" in navigator);
console.log("geolocation" in navigator);
```

Do not assume APIs have the same level of support across browsers.

### Step 3 — Check state

Try querying `camera` or `geolocation` if the browser supports the descriptor. Note `granted`, `denied`, `prompt`, or cases where the query rejects.

### Step 4 — Request the feature from a user action

Click the button to enable the camera or find location. Observe the browser prompt and API result. If a prior decision exists, the browser may not display a prompt.

### Step 5 — Revoke permission

Open browser site settings, change camera/geolocation to Block or reset permissions. Return to the application and try again. Verify that the application handles the error and does not assume the previous permission still holds.

### Step 6 — Test iframes

Embed the lab page in both same-origin and cross-origin iframes. Test the `Permissions-Policy` header together with the `allow` attribute. Verify that the iframe can use the feature only when both the ancestor policy and browser permission allow it.

### Step 7 — Check OS permissions

If the browser reports permission is granted but the device still does not work, check the browser's permission in operating system settings and the device status.

## 20. Troubleshooting common issues

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| API does not exist | Browser unsupported or not in a secure context | Use feature detection and provide fallback |
| Permissions API query rejects | Descriptor not supported | Catch error; call feature API and handle result |
| State is `prompt` but no dialog appears | Query does not show prompt; prompt appears only when calling feature API | Call API after appropriate user activation |
| Camera denied even though browser permission is `granted` | OS permission, iframe policy, or hardware | Check Permissions Policy, OS settings, and device |
| Iframe cannot use camera | Ancestor policy does not delegate or header blocks | Check `Permissions-Policy` and iframe `allow` |
| Geolocation timeout | GPS/network did not return position in time | Increase timeout reasonably or allow retry |
| Notification prompt does not appear | Browser policy, user gesture, or already decided state | Request after an explicit action and check site settings |
| Clipboard API denied | Missing secure context, activation, or permission | Bind operation to a button and handle errors |
| Camera stays active after hiding preview | MediaStream tracks not stopped | Call `stop()` on all tracks |
| Permission changes after a long time | Browser auto-revoked or user changed settings | Watch `change` and handle again when calling API |

## 21. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| "Permissions API query will show a prompt." | Query only reads state; the feature API triggers permission requests. |
| "`granted` means the camera definitely works." | OS, device, Permissions Policy, and runtime state can still block it. |
| "`prompt` means the user denied permission." | `prompt` means no current decision has been applied yet. |
| "HTTPS automatically grants camera permission." | Secure context is a technical prerequisite, not user consent. |
| "`Permissions-Policy camera=(self)` grants camera permission." | It only restricts/delegates the feature; browser permission is separate. |
| "iframe `allow` can override parent headers." | The `allow` attribute cannot expand beyond ancestor policy. |
| "Granted permissions last forever." | The browser or user can revoke, scope to session, or automatically reset them. |
| "Being allowed to use geolocation means allowed to store coordinates." | Storing/sharing data requires separate purpose, authorization, and controls. |
| "Hiding the video turns off the camera." | MediaStream tracks must be stopped. |

## 22. Browser permission design checklist

- Determine the exact feature and data needed before requesting permission.
- Call permission-requesting APIs only after a clear user action.
- Run in a secure context and check feature support.
- Use the Permissions API to observe state when the descriptor is supported; do not treat `query` as a request.
- Handle `granted`, `denied`, `prompt`, and API errors separately.
- Do not assume permissions last forever; support revocation and changes.
- Stop camera/microphone tracks when no longer needed.
- Use Permissions Policy to restrict features in documents and iframes.
- Delegate camera/microphone/geolocation only to iframes that truly need them.
- Do not use sandbox tokens or broad allowlists just to bypass permission errors.
- Provide explanations, alternatives, and appropriate site settings guidance.
- Minimize data collected, retention duration, and sharing scope.
- Separate browser permission from authentication, authorization, and OS permissions.
- Test across browsers, OSes, iframes, secure contexts, and denial/revocation states.

## 23. Self-check questions

1. How does browser permission differ from business authorization?
2. What are the three common states of the Permissions API?
3. Why does `query()` not cause a prompt to appear?
4. What roles do secure context and user activation play?
5. Why is it necessary to stop every `MediaStream` track when turning off the camera?
6. How do the geolocation options `enableHighAccuracy`, `timeout`, and `maximumAge` affect behavior?
7. How does `Notification.permission` differ from the Permissions API state?
8. Why should clipboard reading be tied to an explicit user action?
9. How does Permissions Policy differ from browser permission?
10. Why can an iframe `allow` attribute not override an ancestor's policy header?
11. Which layers can prevent the camera from working even when browser permission is `granted`?
12. How should an application respond when the user revokes a permission?

**Key takeaway:** Browser permission is a browser/user decision about whether a website can use a sensitive feature. The Permissions API helps observe state; APIs like `getUserMedia`, Geolocation, Notifications, or Clipboard perform the operation and may trigger a prompt according to browser rules. Secure context, user activation, Permissions Policy, OS permissions, and business authorization are separate layers. Request permissions at the right time, clearly explain the purpose, handle denial/revocation, and collect only the data you need.
