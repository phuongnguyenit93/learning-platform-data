# Camera

> **Chapter:** Permissions  
> **Topic:** Camera  
> **Module:** SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY — analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms. Practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## Learning objectives

After this lesson, you will be able to:

1. Explain the conditions required for a web page to request camera access.
2. Use `navigator.mediaDevices.getUserMedia()` to request permission and receive a video stream.
3. Distinguish requesting access from querying permission state via the Permissions API.
4. Restrict camera access using Permissions Policy and understand how permissions are granted to iframes.
5. Select a camera and configure appropriate video constraints.
6. Release the camera cleanly according to its lifecycle by stopping `MediaStreamTrack`s.
7. Diagnose errors from user permissions, browser, operating system, hardware, and embedding configuration.
8. Design a privacy-respecting camera experience and test it in a local environment.

## 1. What is camera permission in the browser?

Web APIs allow a web page to ask the browser for access to video capture devices, typically a phone's front or rear camera or a computer's webcam. The primary API is `navigator.mediaDevices.getUserMedia()`.

Example of a page requesting the camera:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: false,
  video: true,
});

document.querySelector('video').srcObject = stream;
```

The browser enforces security and privacy conditions before providing a stream. Depending on the browser and permission state, the user may see a permission dialog, or the request may be denied immediately due to policy, site settings, or unmet environmental requirements.

A camera is a sensitive device: video can reveal faces, living spaces, documents, screens, or other people appearing in the frame. Therefore, applications must explain why the camera is being used, request permission only when the user actively initiates the feature, and stop the stream when no longer needed.

### 1.1. Permission and stream are two different concepts

- **Permission** is the browser/user decision on whether the origin is allowed to request access to the device.
- **MediaStream** is the media stream provided after a successful request.
- **MediaStreamTrack** represents a video or audio track within the stream. Each track has its own state, settings, and lifecycle.

Having a `granted` permission does not guarantee a camera exists or can be opened. The device may be unplugged, in use by another application, or blocked by the operating system. Conversely, the `prompt` state does not mean a request will definitely display a dialog; the browser may enforce additional policies.

## 2. Conditions for requesting the camera

### 2.1. Secure context

`getUserMedia()` is only available in a **secure context**. Typically, the page must be loaded over HTTPS with a valid certificate. Loopback addresses like `http://localhost` are treated by modern browsers as trustworthy sources during development.

| URL | Camera availability |
|---|---|
| `https://app.example.test` | Yes, if the certificate is valid and other conditions are met |
| `http://localhost:3000` | Usually treated as a secure context for local development |
| `http://192.168.1.20` | Typically not a secure context |
| `http://app.example.test` | Does not meet the secure context requirement |

If `navigator.mediaDevices` or `getUserMedia` does not exist, verify the URL, secure context, and browser support before investigating hardware.

### 2.2. Document and embedding permissions

Top-level pages can usually request the camera after user consent. For content running inside an iframe, the browser also checks the parent document's **Permissions Policy** and the iframe's `allow` attribute.

A cross-origin iframe can be denied camera permission even if the user previously granted permission to the iframe's origin, if the parent does not permit the feature. Conversely, the parent allowing the camera via Permissions Policy does not automatically grant user permission; the browser still applies its permission prompt mechanism for the origin requesting access.

### 2.3. The user holds the decision

There is no valid way for JavaScript to silently bypass the user's choice. The browser may remember the decision for an origin, but the user can still revoke it in Site Settings or in the operating system's privacy settings.

Applications should call `getUserMedia()` after an explicit action such as clicking an "Enable camera" button. Do not automatically turn on the camera on page load or when the user is merely viewing content unrelated to the camera.

## 3. Calling getUserMedia and displaying video

`getUserMedia()` takes a `constraints` object. Each media type can be enabled or disabled with a boolean or detailed configuration.

Example requesting video only:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: false,
  video: true,
});
```

Attach the stream to a video element:

```html
<video id="preview" autoplay playsinline muted controls></video>
```

```js
const video = document.querySelector('#preview');
video.srcObject = stream;
await video.play();
```

- `autoplay` asks the element to start playing when ready.
- `playsinline` keeps the video displayed inline within the layout on mobile devices that support this attribute.
- `muted` is appropriate for local preview to avoid unintended audio feedback; this lab requests only video, not the microphone.
- `srcObject` directly accepts a `MediaStream`.

Some browsers enforce autoplay policies; calling `play()` may be rejected. Catch Promise errors from `play()` and provide a playback action when needed.

### 3.1. Requesting permission after an intentional action

Example:

```html
<button id="start-camera" type="button">Enable camera</button>
<button id="stop-camera" type="button">Disable camera</button>
<video id="preview" autoplay playsinline muted></video>
<p id="status" role="status"></p>
```

```js
const startButton = document.querySelector('#start-camera');
const stopButton = document.querySelector('#stop-camera');
const preview = document.querySelector('#preview');
const status = document.querySelector('#status');
let activeStream = null;

startButton.addEventListener('click', async () => {
  status.textContent = 'Requesting camera permission...';

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: true,
    });

    activeStream = stream;
    preview.srcObject = stream;
    try {
      await preview.play();
    } catch (playError) {
      status.textContent =
        'Camera is open; click play if the browser blocked autoplay.';
      return;
    }
    status.textContent = 'Camera is active.';
  } catch (error) {
    status.textContent = 'Unable to open camera: ' + error.name;
  }
});

stopButton.addEventListener('click', () => {
  if (activeStream) {
    activeStream.getTracks().forEach((track) => track.stop());
    activeStream = null;
  }
  preview.pause();
  preview.srcObject = null;
  status.textContent = 'Camera disabled.';
});
```

This example illustrates the basic flow. Production applications also need to handle clicking Enable multiple times, pending requests, components unmounting from the DOM, and streams being replaced by newer requests.

### 3.2. Handling pending requests

Users may not immediately click Allow or Block in the permission dialog. The Promise returned by `getUserMedia()` can remain pending indefinitely if the user ignores the prompt.

Applications should not assume the request will resolve within a few seconds. You can display a "Waiting for your permission choice" status, allow the user to cancel the UI flow, and discard late-arriving results. If a request resolves with a stream after the UI has closed, immediately stop those tracks.

One way to manage request generations:

```js
let requestGeneration = 0;
let activeStream = null;

async function startCamera() {
  const generation = ++requestGeneration;
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: false,
    video: true,
  });

  if (generation !== requestGeneration) {
    stream.getTracks().forEach((track) => track.stop());
    return;
  }

  activeStream?.getTracks().forEach((track) => track.stop());
  activeStream = stream;
  preview.srcObject = stream;
}

function cancelCameraRequest() {
  requestGeneration++;
}
```

`cancelCameraRequest()` does not dismiss the browser's permission dialog or cancel the browser Promise; it only marks the pending result as stale so the application does not use a stream returned later.

## 4. Reading permission state with the Permissions API

The Permissions API lets you query the permission state exposed by the browser:

```js
async function readCameraPermission() {
  if (!navigator.permissions?.query) {
    return 'unknown';
  }

  try {
    const result = await navigator.permissions.query({
      name: 'camera',
    });
    return result.state;
  } catch {
    return 'unknown';
  }
}
```

Common states:

| State | Meaning |
|---|---|
| `granted` | Browser reports permission has been granted |
| `denied` | Permission was denied or blocked by policy/configuration |
| `prompt` | Browser may need to prompt the user when the application requests access |

Permissions API support varies across browsers and versions. The `camera` descriptor may not be implemented; `query()` may reject even though `getUserMedia()` works. Therefore, catch errors and treat unreadable states as `unknown`, rather than inferring that the user denied access.

Querying state does not show a prompt and does not prove the device can be opened. Only `getUserMedia()` performs the actual access request.

You can monitor state changes:

```js
const permission = await navigator.permissions.query({
  name: 'camera',
});

permission.addEventListener('change', () => {
  console.log('Camera permission:', permission.state);
});
```

The `change` event reflects only changes exposed by the browser via the Permissions API. Not every browser supports the `camera` descriptor or immediately detects all operating system changes.

## 5. Permissions Policy restricts camera access

Permissions Policy allows a document owner to restrict which browser features the page and its child frames can use. The directive for the camera is `camera`.

Example allowing only same-origin documents:

```http
Permissions-Policy: camera=(self), microphone=()
```

- `camera=(self)` allows camera usage in same-origin documents under the policy.
- `microphone=()` disallows microphone usage in the document and child frames under that policy.

If the application does not need the camera, it can explicitly forbid it:

```http
Permissions-Policy: camera=()
```

This header restricts API capability. It does not grant user permission and does not replace the permission dialog.

### 5.1. Granting camera access to a cross-origin iframe

Suppose a parent at `https://app.example.test` embeds a meeting app at `https://meet.example.test`. The parent needs to allow the child origin via its response header:

```http
Permissions-Policy: camera=(self "https://meet.example.test")
```

The iframe also needs to declare the delegated permission:

```html
<iframe
  src="https://meet.example.test/room"
  title="Meeting room"
  allow="camera">
</iframe>
```

These two conditions work together:

1. The parent's policy must allow the child origin.
2. The iframe's container policy must delegate the `camera` feature.
3. The child document must be in a secure context and the user must grant permission for the origin requesting access.
4. Policies set by the child document or other ancestors must not block that feature.

The `allow` attribute cannot override the parent's policy. If the parent sends `camera=()`, the iframe cannot enable access on its own by adding `allow="camera"`.

### 5.2. Permissions Policy and sandbox

Sandboxed iframes can be restricted further. When combining `sandbox` with camera access, verify the actual origin and sandbox tokens; a document with an opaque origin or restricted scripts may not behave like a normal iframe.

Do not add `allow-same-origin` or other sandbox tokens solely to make the camera work. Determine the minimum required permissions, isolate untrusted content on a separate origin, and check the Console to see which layer is blocking the feature.

## 6. Selecting a camera and configuring video constraints

Constraints describe the desired media type and quality. The browser attempts to pick a suitable device, though not every device supports every constraint.

Example preferring the front camera and HD resolution:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: false,
  video: {
    facingMode: { ideal: 'user' },
    width: { ideal: 1280 },
    height: { ideal: 720 },
  },
});
```

Common constraints:

| Constraint | Example | Meaning |
|---|---|---|
| `facingMode` | `{ ideal: 'environment' }` | Prefer rear camera on multi-camera devices |
| `width` | `{ ideal: 1280 }` | Prefer video width |
| `height` | `{ ideal: 720 }` | Prefer video height |
| `frameRate` | `{ ideal: 30, max: 30 }` | Prefer frame rate |
| `deviceId` | `{ exact: selectedId }` | Require the exact selected device |

`ideal` is a preferred value; the browser can pick the closest configuration. `exact`, `min`, or `max` impose stricter requirements and can cause the request to fail if the device cannot satisfy them.

### 6.1. Enumerating devices

`enumerateDevices()` lists media devices:

```js
const devices = await navigator.mediaDevices.enumerateDevices();
const cameras = devices.filter((device) => device.kind === 'videoinput');

for (const camera of cameras) {
  console.log(camera.label, camera.deviceId);
}
```

Before the user grants permission, the browser may hide labels or restrict device details to reduce fingerprinting. After permission is granted, device details may be more complete. Do not treat an empty list or blank labels as definitive proof that the machine lacks a camera.

### 6.2. Switching cameras

To switch to another camera, the application can choose a `deviceId` from the list exposed by the browser, then call `getUserMedia()` with the corresponding constraint. Once the new stream is active, stop the old stream so two cameras are not kept open simultaneously.

Do not store `deviceId` as a persistent device identifier or send it to the server without a clear need. IDs can vary across browsers, origins, privacy states, and devices.

## 7. MediaStream lifecycle and releasing the camera

When the camera is no longer needed, stop all tracks:

```js
function stopStream(stream) {
  if (!stream) return;
  stream.getTracks().forEach((track) => track.stop());
}
```

Calling `video.pause()` or clearing `video.srcObject` does not replace stopping tracks. Tracks can keep the camera active if the application does not call `stop()`.

A cleanup routine:

```js
function stopCamera() {
  if (activeStream) {
    activeStream.getTracks().forEach((track) => track.stop());
    activeStream = null;
  }

  preview.pause();
  preview.srcObject = null;
}

window.addEventListener('pagehide', stopCamera);
```

In SPA applications, run cleanup when the component unmounts or when the user leaves the camera feature. Do not rely solely on page unload because routes can change while the document remains alive.

### 7.1. Track state and the ended event

Tracks have a `readyState` such as `live` or `ended`. The `ended` event can occur when the device is unplugged, permission is revoked, or the media source terminates:

```js
const [videoTrack] = activeStream.getVideoTracks();

videoTrack.addEventListener('ended', () => {
  status.textContent = 'Camera stopped or is no longer available.';
});
```

Actively calling `track.stop()` transitions the track to the `ended` state, but does not necessarily fire the `ended` event on that track itself. Therefore, active cleanup code should update the UI itself rather than waiting for the event.

### 7.2. Turning off the camera does not revoke permission

`track.stop()` releases usage of the current stream. It does not erase the permission decision the user granted to the origin. If the user wants to revoke permission, they do so via the browser's or operating system's privacy UI.

JavaScript cannot silently clear a granted permission or force the browser to show the prompt again.

## 8. Common errors when opening the camera

| Error | Common causes | How to check |
|---|---|---|
| `NotAllowedError` | User denied, site setting blocked, Permissions Policy blocked, OS did not grant permission, or environment conditions not met | Check prompt, Site Settings, OS privacy settings, secure context, and policy headers |
| `NotFoundError` | No device matching the constraints | Check if the camera is recognized by the OS and try `video: true` |
| `NotReadableError` | Device cannot be opened, held by another app, or driver error | Close other apps using the camera, check OS/driver, and retry |
| `OverconstrainedError` | Required constraint cannot be satisfied | Read the `constraint` property; relax `exact`, `min`, or `max` |
| `AbortError` | Browser or system could not finish opening the device | Check browser logs, drivers, and retry once the device stabilizes |
| `TypeError` | Invalid/empty constraints or API unavailable in current environment | Check constraints structure and `navigator.mediaDevices` |
| `SecurityError` | Media permissions disabled in document/browser by configuration | Check browser settings and deployment policies |
| `play()` rejected | Autoplay policy or video element state prevents playback | Call `play()` after user action and show a play button |

Do not display raw stack traces or device details to end users. The UI can present a friendly message, while technical logs record only the error name, relevant constraint, and route; avoid collecting image data.

### 8.1. Distinguishing denial layers

When the camera fails to open, investigate in order:

1. **API:** Does `navigator.mediaDevices?.getUserMedia` exist?
2. **Secure context:** Is `window.isSecureContext` true?
3. **Embedding policy:** Does the Console report that `camera` was blocked by Permissions Policy?
4. **Browser permission:** Is Site Settings set to Allow, Ask, or Block?
5. **OS permission:** Does the operating system allow the browser to use the camera?
6. **Hardware:** Does the device appear in the OS and is it free from exclusive use by another application?
7. **Constraints:** Try minimal configuration `video: true` to rule out overly strict constraints.

`NotAllowedError` can originate from multiple layers. Do not conclude the user clicked Block solely from the error name.

## 9. Privacy and UI design

The camera can capture personal data and surrounding environments. Applications must minimize data collection and clearly indicate camera status.

Design principles:

- Explain what the camera will be used for before calling the API.
- Request permission only after an explicit user action.
- Request only `video: true` if the microphone is not needed; do not ask for both audio and video out of habit.
- Show a preview and an active camera indicator.
- Provide an easy-to-find disable button that works even while another request is pending.
- Stop tracks when finishing a call, scanning a code, taking a photo, or leaving the feature.
- Do not upload frames or streams to the server if the feature does not require it.
- If upload is needed, explain the purpose, retention period, and who can access it.
- Do not save images/frames to local storage or analytics outside the stated purpose.
- Respect browser and OS privacy policies; never attempt to hide camera indicators.

You cannot rely on whether a camera hardware LED is lit to determine if a stream is active on all devices. Manage `MediaStreamTrack`s in the application and display clear status.

## 10. Hands-on: camera permission lab with Node.js

This lab runs a local page at `http://localhost:3000`. Modern browsers treat `localhost` as a secure context for development, so `getUserMedia()` can be tested without setting up TLS for the lab. If your browser or managed environment does not accept `localhost`, run the lab over HTTPS with a trusted certificate.

Lab capabilities:

- Check `isSecureContext` and API availability.
- Query permission state if the browser supports the `camera` descriptor.
- Request camera permission after the user clicks a button.
- Display the video preview and track details.
- Stop all tracks and clear the preview.
- Display errors by `DOMException` name.

### Step 1 — Create camera-permission-lab.cjs

```js
const http = require('node:http');

const html = [
  '<!doctype html>',
  '<html lang="en"><head><meta charset="utf-8">',
  '<meta name="viewport" content="width=device-width, initial-scale=1">',
  '<title>Camera permission lab</title></head><body>',
  '<h1>Camera permission lab</h1>',
  '<p id="environment"></p>',
  '<p id="permission">Permission: not checked yet</p>',
  '<button id="check" type="button">Check permission</button>',
  '<button id="start" type="button">Enable camera</button>',
  '<button id="stop" type="button">Disable camera</button>',
  '<video id="preview" autoplay playsinline muted controls></video>',
  '<p id="status" role="status">Camera not requested yet.</p>',
  '<pre id="details"></pre>',
  '<script>',
  "const environment = document.querySelector('#environment');",
  "const permissionText = document.querySelector('#permission');",
  "const status = document.querySelector('#status');",
  "const details = document.querySelector('#details');",
  "const preview = document.querySelector('#preview');",
  'let activeStream = null;',
  'let requestGeneration = 0;',
  'let permissionStatus = null;',
  "environment.textContent = 'Secure context: ' + window.isSecureContext +",
  "  ' | getUserMedia: ' + Boolean(navigator.mediaDevices?.getUserMedia);",
  'async function checkPermission() {',
  '  if (permissionStatus) {',
  "    permissionText.textContent = 'Permission state: ' + permissionStatus.state;",
  '    return;',
  '  }',
  '  if (!navigator.permissions?.query) {',
  "    permissionText.textContent = 'Permission API is not supported.';",
  '    return;',
  '  }',
  '  try {',
  "    permissionStatus = await navigator.permissions.query({ name: 'camera' });",
  "    permissionText.textContent = 'Permission state: ' + permissionStatus.state;",
  "    permissionStatus.addEventListener('change', () => {",
  "      permissionText.textContent = 'Permission state: ' + permissionStatus.state;",
  '    });',
  '  } catch (error) {',
  "    permissionText.textContent = 'Cannot query camera descriptor: ' + error.name;",
  '  }',
  '}',
  'async function startCamera() {',
  '  if (!navigator.mediaDevices?.getUserMedia) {',
  "    status.textContent = 'getUserMedia unavailable. Check secure context and browser.';",
  '    return;',
  '  }',
  '  const generation = ++requestGeneration;',
  "  status.textContent = 'Waiting for browser and user camera permission decision...';",
  '  details.textContent = "";',
  '  try {',
  '    const stream = await navigator.mediaDevices.getUserMedia({',
  '      audio: false,',
  '      video: {',
  "        facingMode: { ideal: 'user' },",
  '        width: { ideal: 1280 },',
  '        height: { ideal: 720 }',
  '      }',
  '    });',
  '    if (generation !== requestGeneration) {',
  '      stream.getTracks().forEach((track) => track.stop());',
  '      return;',
  '    }',
  '    activeStream?.getTracks().forEach((track) => track.stop());',
  '    activeStream = stream;',
  '    preview.srcObject = stream;',
  '    try {',
  '      await preview.play();',
  '    } catch (playError) {',
  "      status.textContent = 'Camera opened; click play if browser blocked autoplay.';",
  '    }',
  '    const track = stream.getVideoTracks()[0];',
  '    details.textContent = JSON.stringify({',
  '      label: track?.label,',
  '      readyState: track?.readyState,',
  '      settings: track?.getSettings()',
  '    }, null, 2);',
  '    if (track) {',
  "      track.addEventListener('ended', () => {",
  "        status.textContent = 'Camera track ended.';",
  '      }, { once: true });',
  '    }',
  "    if (status.textContent.startsWith('Waiting')) {",
  "      status.textContent = 'Camera is active.';",
  '    }',
  '  } catch (error) {',
  "    status.textContent = 'Unable to open camera: ' + error.name;",
  '    details.textContent = error.message || "";',
  '  }',
  '}',
  'function stopCamera() {',
  '  requestGeneration++;',
  '  if (activeStream) {',
  '    activeStream.getTracks().forEach((track) => track.stop());',
  '    activeStream = null;',
  '  }',
  '  preview.pause();',
  '  preview.srcObject = null;',
  "  status.textContent = 'Camera stopped and stream released.';",
  '  details.textContent = "";',
  '}',
  "document.querySelector('#check').addEventListener('click', checkPermission);",
  "document.querySelector('#start').addEventListener('click', startCamera);",
  "document.querySelector('#stop').addEventListener('click', stopCamera);",
  "window.addEventListener('pagehide', stopCamera);",
  'checkPermission();',
  '</script>',
  '</body></html>',
].join('\n');

const server = http.createServer((req, res) => {
  const url = new URL(req.url, 'http://localhost:3000');
  if (req.method !== 'GET' || url.pathname !== '/') {
    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    return res.end('Not found');
  }
  res.writeHead(200, {
    'Content-Type': 'text/html; charset=utf-8',
    'Cache-Control': 'no-store',
    'X-Content-Type-Options': 'nosniff',
    'Permissions-Policy': 'camera=(self), microphone=()'
  });
  res.end(html);
});

server.listen(3000, 'localhost', () => {
  console.log('Open http://localhost:3000');
});
```

### Step 2 — Run the lab

```sh
node camera-permission-lab.cjs
```

Open `http://localhost:3000` in your browser. If port 3000 is already in use, change the port in `server.listen()` and update the URL accordingly.

### Step 3 — Check permission state

Click **Check permission**:

- If the browser supports the `camera` descriptor, the page displays `granted`, `denied`, or `prompt`.
- If the browser does not support it, the page displays a message indicating the API/descriptor is unavailable.
- This query does not trigger a dialog or open the camera.

### Step 4 — Request permission and view preview

Click **Enable camera**:

1. The browser may ask for permission if the current state requires a prompt.
2. Choose Allow to open the camera.
3. The video preview appears and the details section displays `label`/`settings` if the browser permits it.
4. Choose Block to test the error branch; the page displays the error name rather than assuming no camera exists.

If the browser already remembered a decision, no prompt may appear. You can change the permission in Site Settings to test again.

### Step 5 — Stop the camera and verify lifecycle

Click **Disable camera**:

- The preview is cleared.
- Tracks in the stream are stopped.
- The status shows confirmation that the stream was released.
- The origin's permission may still be `granted`; this is normal because stopping the stream does not revoke permission.

Reopen the camera and then close the tab to verify cleanup on `pagehide`.

### Step 6 — Test Permissions Policy

In the server code, replace the header:

```http
Permissions-Policy: camera=(self), microphone=()
```

with:

```http
Permissions-Policy: camera=(), microphone=()
```

Restart the server and reload the page. When clicking Enable camera, the browser should block the camera feature per policy. The specific result may manifest as `NotAllowedError` and a Console message.

Restore `camera=(self)` when finished testing.

## 11. Testing the camera in a real application

When reviewing a camera feature, verify across these layers:

1. **Secure context:** Do the URL and certificate meet requirements?
2. **User intent:** Does the request start only after an informed user action?
3. **Permission:** Does the app handle `granted`, `denied`, `prompt`, and unqueryable states?
4. **Policy:** Do response headers, iframe `allow`, and ancestor policies allow the camera?
5. **Constraints:** Are constraints overly strict or hardcoded to a device ID?
6. **Lifecycle:** Are all tracks stopped on finish, unmount, stream replacement, or feature close?
7. **Error UX:** Do errors explain appropriate remediation steps without wrongly blaming the user?
8. **Privacy:** Does it request the microphone or upload streams unnecessarily?
9. **Embedding:** Are cross-origin iframes explicitly delegated permissions?
10. **Compatibility:** Has it been tested on target browsers, OSes, mobile devices, and camera hardware?

| Symptom | Possible cause | How to check |
|---|---|---|
| `navigator.mediaDevices` missing | Page is not in a secure context or unsupported browser | Check `isSecureContext`, HTTPS/`localhost`, and browser |
| No prompt shown | Permission saved, API blocked by policy, or browser cannot prompt | Check Site Settings, Console, and Permissions Policy |
| Permission is `granted` but camera errors | Device busy, unplugged, or blocked by OS | Check `NotReadableError`, OS privacy settings, and other apps |
| Rear camera not selected | `facingMode` is only `ideal` or device lacks rear camera | Enumerate video inputs after permission is granted and select suitable device |
| Iframe does not open camera | Parent policy or iframe `allow` missing | Check parent response header, `allow` attribute, and Console |
| Camera remains on after leaving component | Tracks were not stopped | Check `getTracks()` and cleanup/unmount |
| Permission query rejected | Browser does not support `camera` descriptor | Treat as `unknown`; still try `getUserMedia` after user action |
| Video has stream but does not play | Autoplay policy or video element not ready | Catch `play()` error and let user trigger playback |

## 12. Camera permission implementation checklist

- [ ] Application requests camera only in a secure context.
- [ ] Clear explanation of why permission is requested is shown before opening the camera.
- [ ] Request starts only after an active user action.
- [ ] Requests only `video` if microphone is not needed.
- [ ] Does not rely on the Permissions API as a substitute for `getUserMedia()`.
- [ ] Supports browsers that do not implement the `camera` descriptor.
- [ ] Permissions Policy restricts only the permitted documents and iframes.
- [ ] Cross-origin iframes have appropriate `allow` attributes and parent delegation.
- [ ] Constraints have reasonable fallbacks; do not enforce `exact` unless required.
- [ ] Handles `NotAllowedError`, `NotFoundError`, `NotReadableError`, and `OverconstrainedError`.
- [ ] Stops all `MediaStreamTrack`s on completion or component unmount.
- [ ] Handles pending requests and late-returning streams.
- [ ] Does not upload or store frames beyond the stated purpose.
- [ ] Provides a clear camera active indicator and an easy-to-find off button.
- [ ] Tested on target browsers, devices, OSes, and actual embedding flows.

## 13. Self-check questions

**1.** What is the primary API to request the camera in a browser?  
**Answer:** `navigator.mediaDevices.getUserMedia()` with a `video` constraint.

**2.** Why does the camera usually work only on HTTPS or `localhost`?  
**Answer:** `getUserMedia()` requires a secure context to protect access to sensitive devices.

**3.** Does querying the `camera` permission via the Permissions API automatically show a prompt?  
**Answer:** No. It only queries the state if the browser supports the descriptor; prompts are handled when the app requests media.

**4.** Does `granted` guarantee the camera can be opened?  
**Answer:** No. The device might not exist, be busy, be unplugged, or be blocked by the OS.

**5.** Why does a cross-origin iframe need both Permissions Policy and the `allow` attribute?  
**Answer:** The parent policy determines which origins may be delegated; the `allow` attribute enables the feature for the iframe container. The user still must grant permission for the child origin.

**6.** How does `ideal` differ from `exact` in constraints?  
**Answer:** `ideal` is a preference that can be adjusted; `exact` is a mandatory requirement that can cause the request to fail.

**7.** Why must `track.stop()` be called?  
**Answer:** To terminate track usage and release the camera; pausing the video or clearing `srcObject` does not replace stopping the track.

**8.** Does `track.stop()` revoke the origin's permission?  
**Answer:** No. It stops the current stream; users manage permission revocation through the browser or OS.

**9.** Does `NotAllowedError` always mean the user clicked Block?  
**Answer:** No. The error can come from browser permission, Permissions Policy, OS privacy settings, or security conditions.

**10.** Why should an application handle pending `getUserMedia` requests?  
**Answer:** A user might ignore the prompt; if the stream returns after the UI has closed, the app must stop the tracks rather than keeping the camera running.

## Summary

Camera permission combines secure context, user permission decisions, Permissions Policy, and actual device availability. Use `getUserMedia()` to request a stream after a clear user action; use the Permissions API only as a browser-dependent state signal; restrict iframe access via headers and the `allow` attribute; choose constraints with fallbacks; and always stop all tracks when done. Applications must handle errors per layer, be transparent about usage purpose, and minimize image collection or storage.
