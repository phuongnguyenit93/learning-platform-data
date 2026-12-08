# Microphone: microphone access permissions in the browser

## 1. What is microphone permission?

Microphone permission is the permission managed by the browser that allows a web page to capture audio from the device's microphone. The common API is `navigator.mediaDevices.getUserMedia()` configured with `audio`. When the page requests access, the browser may display a dialog for the user to allow or deny access.

Basic example:

```js
async function requestMicrophone() {
  const stream = await navigator.mediaDevices.getUserMedia({
    audio: true,
    video: false
  });

  return stream;
}
```

The result is a `MediaStream` containing one or more `MediaStreamTrack`s. The application can process audio, send tracks over WebRTC, or record audio with `MediaRecorder` if the user actively starts that feature.

Microphone permission is sensitive because audio can reveal conversations, identity, surrounding environments, and private information. Therefore, browsers require the page to run in a secure context, enforce user permission, and can restrict access via Permissions Policy.

**Principle:** request the microphone only when the user starts a feature that needs audio; clearly display the active recording status, provide an obvious stop control, and stop all tracks when no longer needed.

This article belongs to the **Permissions** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The content connects microphone permission to secure contexts, origins, iframes, Permissions Policy, browser permission prompts, privacy, and the `MediaStream` lifecycle. These layers control whether a web page can request and use the device; they do not replace server-side authentication, authorization, or data protection.

After this lesson, you will be able to:

- Explain how `getUserMedia()` requests microphone permission.
- Distinguish permission state from the actual state of an audio track.
- Identify secure context requirements and restrictions when running inside an iframe.
- Use the Permissions API to observe permission state when supported by the browser.
- Choose appropriate audio constraints and handle common errors.
- Stop tracks properly when ending an audio session.
- Design a transparent UI, handle permission denial, and protect audio data.
- Verify behavior on `localhost` using DevTools.

## 2. Conditions for a page to request the microphone

### 2.1. Secure context is a foundational requirement

`getUserMedia()` is only provided in a secure context. The common case is an HTTPS page with a valid certificate. Local addresses like `http://localhost` and loopback addresses like `http://127.0.0.1` are typically treated by browsers as potentially trustworthy for development.

A plain HTTP website such as `http://app.example.com` cannot rely on a user clicking a button to bypass the secure context requirement. In an insecure environment, `navigator.mediaDevices` may not exist or the API call may be unavailable depending on the browser.

Check before exposing the feature:

```js
function canRequestMicrophone() {
  return Boolean(
    window.isSecureContext &&
    navigator.mediaDevices &&
    typeof navigator.mediaDevices.getUserMedia === "function"
  );
}

if (!canRequestMicrophone()) {
  console.warn("Microphone requires a secure context and getUserMedia support.");
}
```

Do not determine secure context solely via `location.protocol === "https:"`, because that misses `localhost`/loopback and ignores the iframe ancestor chain. Use `window.isSecureContext` to query the browser for the current document.

### 2.2. Page origin matters for permissions

Browsers tie permissions to a website/origin according to each browser's implementation and settings. Users can typically view or change microphone permissions in Site settings. Permission granted to `https://app.example.com` does not mean other websites are also allowed to use the microphone.

If an application runs on multiple hostnames, test each actual origin, for example:

- `https://app.example.com`
- `https://staging.example.com`
- `https://preview.example.net`

Do not treat staging or subdomains as trusted merely because their names resemble production. Device permissions must be evaluated per origin and per deployment environment.

### 2.3. Secure context does not automatically grant permission

An HTTPS page can be a secure context and still fail to acquire the microphone if:

- The user denies permission.
- The user blocked the microphone in site settings.
- Permissions Policy disallows the feature.
- No suitable microphone device is present.
- The operating system or browser does not grant access to the device.
- The device has an error or is exclusively occupied by another application.

Secure context is a baseline condition; permission and device availability are separate conditions.

## 3. Requesting the microphone with getUserMedia

### 3.1. Requesting audio-only

An application that only needs a microphone should request audio and disable video:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: true,
  video: false
});
```

Do not request the camera if the feature does not need video. Device access permissions should be minimally scoped so users understand what the application is requesting.

`getUserMedia()` returns a Promise. The Promise resolves or rejects only after the browser processes the request; the user may take time to decide or ignore the dialog. Do not block the entire UI while waiting.

### 3.2. Request only after a clear action

A good UI pattern is having the user click an **Enable microphone** button after reading a short description of the purpose:

```js
const startButton = document.querySelector("#start-mic");
const status = document.querySelector("#status");

startButton.addEventListener("click", async () => {
  status.textContent = "Waiting for microphone permission...";

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: false
    });

    status.textContent = "Microphone is active.";
    // Store stream to manage and stop it at the right time.
  } catch (error) {
    status.textContent = "Unable to enable microphone: " + error.name;
  }
});
```

Calling the API after a user action gives the permission prompt clear context. Do not automatically request the microphone on page load, when the user merely opens the page to read, or before the feature has been explained.

Not every browser enforces transient user activation under the exact same rules for `getUserMedia()`. Even so, an explicit action button remains good UX and privacy design.

### 3.3. Permission prompt

The browser may display a prompt asking the user whether to allow the page to use the microphone. Prompt UI, persistence of choices, and permission lifetime vary by browser, operating system, private browsing mode, and user settings.

Applications must not assume that:

- A prompt will definitely appear on every call.
- A granted permission will last forever.
- A denied permission can be re-prompted immediately.
- Device names and device lists are always visible before permission is granted.

If the user denies permission, explain how they can change the permission in browser settings if they wish. Do not loop calls to pressure the user or try to bypass the user's choice.

## 4. Permissions API and microphone state

### 4.1. Three common states

The Permissions API can report microphone permission state in browsers supporting the corresponding descriptor:

| State | Meaning |
|---|---|
| `granted` | Browser reports permission has been granted |
| `denied` | Permission was denied or blocked by policy/settings |
| `prompt` | No permission decision recorded yet; an API call may need to handle a prompt |

`prompt` does not guarantee the browser will show a prompt in all cases. A policy, device setting, or document state can still cause the request to fail.

### 4.2. Querying permission state

You can attempt to query:

```js
async function readMicrophonePermission() {
  if (!navigator.permissions?.query) {
    return "unsupported";
  }

  try {
    const result = await navigator.permissions.query({
      name: "microphone"
    });

    return result.state;
  } catch (error) {
    // Browser may not support the microphone descriptor yet.
    return "unsupported";
  }
}

console.log(await readMicrophonePermission());
```

Support for the `microphone` descriptor in the Permissions API is inconsistent across browsers. Handle errors and treat this as supplementary information. `getUserMedia()` is the API that actually requests the stream; querying permission does not open the microphone and does not trigger a prompt.

### 4.3. Monitoring state changes

If the browser supports querying, the `PermissionStatus` object can fire an event when `state` changes:

```js
async function watchMicrophonePermission() {
  if (!navigator.permissions?.query) return;

  try {
    const permission = await navigator.permissions.query({
      name: "microphone"
    });

    const update = () => {
      console.log("Microphone permission:", permission.state);
    };

    permission.addEventListener("change", update);
    update();
  } catch {
    console.log("Cannot watch microphone permission on this browser.");
  }
}
```

The application must still manage running tracks separately. A change in permission state and the stream state are not the same signal; the browser may change permissions, the device may disconnect, or the track may end for another reason.

### 4.4. Do not use permission state as sole proof

A `granted` state does not prove:

- The microphone is currently recording.
- There is a live audio track.
- The device has not been disconnected.
- The user agreed to every data processing purpose of the application.
- The application is allowed to upload audio to the server.

Verify the actual stream, tracks, and processing workflow. Permission only answers whether the browser allows access to the feature.

## 5. Permissions Policy and microphone in iframes

### 5.1. Default policy

Microphone is a feature controllable via **Permissions Policy**. This policy restricts which documents/origins are permitted to use the microphone.

A response header can allow only the page's own origin:

```http
Permissions-Policy: microphone=(self)
```

Or block the microphone completely:

```http
Permissions-Policy: microphone=()
```

If the policy does not allow the document to use the microphone, the browser can reject the request even if the user previously granted browser-level permission.

### 5.2. Same-origin iframes

By default, the allowlist for `microphone` is typically `self`. A same-origin iframe can inherit an allowing policy from the parent, but remains subject to sandbox restrictions, inherited policies, and browser permissions.

Example:

```html
<iframe
  src="/voice-widget"
  title="Voice widget">
</iframe>
```

Do not infer solely from an iframe being same-origin that the microphone will definitely work. Check response headers, iframe attributes, secure context inside the frame, and permission state.

### 5.3. Cross-origin iframes require delegation

If a widget on another origin needs the microphone, the parent can explicitly grant permission via the `Permissions-Policy` header and the `allow` attribute:

```http
Permissions-Policy: microphone=(self "https://voice.example.net")
```

```html
<iframe
  src="https://voice.example.net/recorder"
  allow="microphone"
  title="Voice recorder">
</iframe>
```

All conditions must be satisfied together:

1. Parent policy allows the widget's origin to use the microphone.
2. Iframe delegation does not omit that permission.
3. Child is in a secure context.
4. Browser and operating system support the device.
5. User grants permission via the browser's prompt/settings.

The `allow` attribute cannot relax a response policy that has already forbidden the microphone. Permissions in an iframe are the intersection of policies from ancestors down to the child.

### 5.4. Do not grant microphone to every frame

Avoid overly broad configurations when only a single widget needs audio capture. Do not use `microphone=(*)` unless there is a specific reason and clear risk assessment. Specify exact origins, limit embedded frames, and review where frame content is served from.

For untrusted content, consider a separate origin, sandboxing, and withholding microphone permission. Allowing scripts to run in an iframe does not automatically mean granting device access.

## 6. Audio constraints and device selection

### 6.1. Constraints are requirements or preferences

`getUserMedia()` allows describing desired audio quality and type:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: {
    echoCancellation: true,
    noiseSuppression: true,
    autoGainControl: true,
    channelCount: 1
  },
  video: false
});
```

Properties such as echo cancellation, noise suppression, and auto gain control can improve voice call experiences. Browsers may not support all properties or meet every request precisely.

### 6.2. Ideal and exact

Constraints can express a preferred or mandatory value:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: {
    channelCount: { ideal: 1 },
    sampleRate: { ideal: 48000 },
    echoCancellation: { ideal: true }
  },
  video: false
});
```

`ideal` is a preference; the browser can choose a close configuration. `exact` requires a specific value; if it cannot be satisfied, the Promise may reject with `OverconstrainedError`.

Do not set unnecessary `exact` constraints. Overly strict constraints reduce compatibility across different devices and can leak extra details about device capabilities before the user grants permission.

### 6.3. Selecting a microphone by deviceId

Once permission is granted or under browser conditions allowing device enumeration, the application can retrieve the list:

```js
const devices = await navigator.mediaDevices.enumerateDevices();

const microphones = devices.filter((device) => {
  return device.kind === "audioinput";
});

console.table(
  microphones.map((device) => ({
    label: device.label || "Microphone",
    deviceId: device.deviceId
  }))
);
```

Before permission is granted, browsers may hide labels or limit device information. Do not assume labels are always available. Avoid writing `deviceId` or device lists into unnecessary logs.

You can request a specific device:

```js
const stream = await navigator.mediaDevices.getUserMedia({
  audio: {
    deviceId: { exact: selectedDeviceId }
  },
  video: false
});
```

If the device is unplugged or the ID is no longer valid, the request may fail. Provide an option to fall back to the default microphone.

### 6.4. Inspecting settings and capabilities

After obtaining a track, you can inspect the actual configuration:

```js
const track = stream.getAudioTracks()[0];

console.log("Settings:", track.getSettings());

if (typeof track.getCapabilities === "function") {
  console.log("Capabilities:", track.getCapabilities());
}
```

`getSettings()` reflects the active configuration. `getCapabilities()` shows the capabilities reported by the browser for the track. Not all browsers/devices return the same set of fields.

## 7. MediaStream and audio track lifecycle

### 7.1. Permission and stream are two separate things

When `getUserMedia()` succeeds, the application receives a stream. The stream may contain audio tracks with their own states:

- `readyState === "live"`: the track is still active.
- `readyState === "ended"`: the track has ended.
- `muted`: the source is temporarily not providing data.
- `enabled`: whether the application allows the track to output data.

A user may hold browser-level permission while the application does not yet have a stream. Conversely, a created stream must be explicitly stopped when the feature ends.

### 7.2. Stopping the microphone properly

Call `stop()` on every track to end stream usage:

```js
function stopStream(stream) {
  if (!stream) return;

  for (const track of stream.getTracks()) {
    track.stop();
  }
}
```

When the application no longer needs the microphone:

1. Stop every track in the stream.
2. Remove the stream reference from application state.
3. Detach the stream from audio/video elements if assigned to `srcObject`.
4. Update the UI so the user knows the microphone has stopped.

Do not rely on garbage collection to release the microphone. A lingering reference or a component that failed to unmount cleanly can keep a track active longer than intended.

### 7.3. Monitoring track events

Tracks can become muted/unmuted or end due to the device, browser, or OS:

```js
const [track] = stream.getAudioTracks();

track.addEventListener("mute", () => {
  console.log("Audio source temporarily has no data.");
});

track.addEventListener("unmute", () => {
  console.log("Audio source is active again.");
});

track.addEventListener("ended", () => {
  console.log("Audio track ended.");
});
```

The `mute` event does not necessarily mean the user revoked permission. It may reflect the device temporarily providing no data. When a track ends, update UI state and let the user actively retry if appropriate.

Calling `track.stop()` sets the track to `ended`; the application should update its UI inside the stop handler rather than waiting for an `ended` event from its own `stop()` call.

### 7.4. enabled and stop are different

`track.enabled = false` makes the track output silence, commonly used for mute buttons in calls. The track remains alive and the device may still be held by the capture session.

`track.stop()` terminates the track and releases the underlying source when no other tracks are using it. If the user clicks **Turn off microphone**, stop the track when the goal is to end capture. If only temporary muting during a call is needed, `enabled` can be used while clearly displaying the status.

## 8. Handling getUserMedia errors

The call may reject with different `DOMException`s. Do not display raw stack traces or internal details to users.

| Error name | Common causes | How to handle |
|---|---|---|
| `NotAllowedError` | User denied, browser/OS settings or Permissions Policy disallow | Explain how to check site settings/policy; do not loop prompts |
| `NotFoundError` | No device matches the request | Report no microphone found and allow selecting another device |
| `NotReadableError` | Device or OS cannot open the audio source | Check OS permissions, other apps using the device, and hardware connection |
| `OverconstrainedError` | Mandatory constraint cannot be met | Relax constraints, prefer `ideal` over `exact` |
| `AbortError` | Capture startup aborted due to system/browser error | Allow retry after checking the device |
| `InvalidStateError` | Document is not in an appropriate active state | Request only from an active page |
| `TypeError` | Invalid constraints or API unavailable in current environment | Check configuration and secure context |

Error names and how browsers map causes can vary by implementation. For example, permission denial, policy blocking, or privacy settings may all manifest as `NotAllowedError`. In an insecure context, `navigator.mediaDevices` is often unexposed; applications should check secure context and API availability before calling.

Handling pattern:

```js
async function acquireAudio() {
  try {
    return await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: false
    });
  } catch (error) {
    switch (error.name) {
      case "NotAllowedError":
        showMessage("Microphone permission has not been granted.");
        break;
      case "NotFoundError":
        showMessage("No matching microphone found.");
        break;
      case "NotReadableError":
        showMessage("Unable to open microphone. Please check your device.");
        break;
      case "OverconstrainedError":
        showMessage("Audio configuration is incompatible with the device.");
        break;
      default:
        showMessage("Unable to start microphone.");
    }

    console.error("Microphone request failed:", error.name);
    return null;
  }
}
```

Log only error names or necessary technical information. Do not log audio, transcripts, device names, or conversation content in default telemetry.

## 9. Recording and processing audio data

### 9.1. MediaRecorder is a separate step

Having a microphone stream does not mean the application should record audio. If the product needs recording, explain the purpose, duration, storage location, and who has access before starting.

Example using `MediaRecorder` after the user clicks **Start recording**:

```js
function createRecorder(stream) {
  if (!window.MediaRecorder) {
    throw new Error("Browser does not support MediaRecorder");
  }

  const chunks = [];
  const recorder = new MediaRecorder(stream);

  recorder.addEventListener("dataavailable", (event) => {
    if (event.data.size > 0) {
      chunks.push(event.data);
    }
  });

  recorder.addEventListener("stop", () => {
    const blob = new Blob(chunks, {
      type: recorder.mimeType || "audio/webm"
    });

    // Pass blob to the storage flow consented to by the user.
    console.log("Recording size:", blob.size);
  });

  return recorder;
}
```

Start and stop recording with explicit actions:

```js
const recorder = createRecorder(stream);

// Call only when the user clicks record.
recorder.start();

// When the user clicks stop.
recorder.stop();
```

Stopping `MediaRecorder` does not replace stopping the microphone tracks. After a session ends, stop the recorder if running and stop all tracks in the stream.

### 9.2. Choosing a supported MIME type

Recording capability and formats depend on the browser:

```js
const candidates = [
  "audio/webm;codecs=opus",
  "audio/ogg;codecs=opus",
  "audio/mp4"
];

const mimeType = candidates.find((type) => {
  return MediaRecorder.isTypeSupported(type);
});

const recorder = mimeType
  ? new MediaRecorder(stream, { mimeType })
  : new MediaRecorder(stream);
```

Do not assume every browser produces the same format or quality. If the application needs to upload, the server must validate file type, size, duration, and treat the data as untrusted input.

### 9.3. Protecting audio in transit and at rest

Audio is personal data. When transmitting to a server:

- Use HTTPS.
- Authenticate the user and verify authorization to access the recording.
- Limit size, duration, and content type.
- Verify ownership before playing or downloading a recording.
- Set retention limits and support deletion per product policy.
- Do not use guessable URLs as an authorization mechanism.
- Do not write blobs, audio chunks, or transcripts to unnecessary logs.

If sending audio over WebRTC, configure signaling, peer identity, and session join permissions properly. Transport encryption does not replace authenticating participants and protecting recorded data.

## 10. Privacy and UI design

### 10.1. Explain before requesting permission

Before calling the API, the interface should clearly state:

- Which feature the microphone is used for.
- Whether audio is transmitted to a server or processed only on-device.
- When audio capture starts and stops.
- Whether data is stored and for how long.
- How the user can turn off the microphone or leave the session.

Avoid generic buttons like **Continue** to request device permissions without stating the purpose.

### 10.2. Display capture status

When a track is active, display a clear indicator such as **Microphone is on** alongside a **Turn off microphone** button. Browsers and OSes usually show their own indicators as well, but the application UI still needs to inform the user of the state within the product.

Do not conceal ongoing capture in a background tab. If the product allows capture while switching tabs, explain that behavior and provide an easily accessible way to stop.

### 10.3. Do not treat permission as consent for all purposes

A user granting browser microphone permission does not mean they consent to:

- Continuous recording.
- Uploading all audio to a server.
- Sharing recordings with others.
- Using audio for analytics or training.
- Indefinite retention.

The Permission API only controls device access capability. Consent for data processing purposes must be designed and managed separately per product requirements and applicable laws.

### 10.4. Do not try to bypass the user's choice

If the user denies or revokes permission:

- Stop active streams if tracks ended or are no longer permitted.
- Show the state and how to open site settings if the user wants to try again.
- Provide a path to use the product without a microphone if available.
- Do not automatically re-call the API periodically.
- Do not use another iframe or origin to bypass a denial decision.

## 11. Distinguishing microphone permission from other security mechanisms

| Mechanism | Question addressed |
|---|---|
| Secure context | Is the document trustworthy enough to use `getUserMedia`? |
| Microphone permission | Do the browser/user allow the page to access the device? |
| Permissions Policy | Is the document or iframe allowed to use the microphone? |
| SOP | Is a script allowed to read DOM/data from another origin? |
| CORS | Is JavaScript allowed to read a cross-origin response? |
| CSP | Which content types is the document allowed to load and execute? |
| Authentication | Who is using the application? |
| Authorization | Is the user permitted to join the session or read the recording? |
| CSRF protection | Are cookie-authenticated state-changing requests verified from a valid source? |

CORS does not grant microphone permission. HTTPS does not automatically allow capture. SOP does not replace device controls. Browser permission also does not replace server-side authorization.

If the application sends audio to an endpoint, the server still needs to authenticate the user, verify session permissions, enforce data limits, and protect state-changing requests.

## 12. Local lab: requesting and stopping the microphone

The lab below builds a simple page. Learners click buttons to request the microphone, view permission state if supported by the browser, inspect tracks, and stop capture.

### 12.1. Create mic-permission-lab.html

```html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Microphone permission lab</title>
</head>
<body>
  <h1>Microphone permission lab</h1>
  <p id="secure"></p>
  <p id="permission">Permission: not checked yet</p>
  <p id="status" aria-live="polite">Microphone is off.</p>

  <button id="check">Check permission</button>
  <button id="start">Enable microphone</button>
  <button id="stop" disabled>Disable microphone</button>

  <pre id="details"></pre>

  <script>
    let activeStream = null;

    const secureOutput = document.getElementById("secure");
    const permissionOutput = document.getElementById("permission");
    const statusOutput = document.getElementById("status");
    const detailsOutput = document.getElementById("details");
    const startButton = document.getElementById("start");
    const stopButton = document.getElementById("stop");

    secureOutput.textContent =
      "Secure context: " + window.isSecureContext;

    async function checkPermission() {
      if (!navigator.permissions?.query) {
        permissionOutput.textContent =
          "Permission API is not supported.";
        return;
      }

      try {
        const result = await navigator.permissions.query({
          name: "microphone"
        });
        permissionOutput.textContent =
          "Microphone permission: " + result.state;
      } catch {
        permissionOutput.textContent =
          "Browser does not support microphone permission query.";
      }
    }

    startButton.addEventListener("click", async () => {
      if (!window.isSecureContext ||
          !navigator.mediaDevices?.getUserMedia) {
        statusOutput.textContent =
          "Requires a secure context and getUserMedia support.";
        return;
      }

      startButton.disabled = true;
      statusOutput.textContent =
        "Waiting for browser to process microphone permission.";

      try {
        activeStream = await navigator.mediaDevices.getUserMedia({
          audio: true,
          video: false
        });

        const tracks = activeStream.getAudioTracks();
        detailsOutput.textContent = tracks.map((track, index) => {
          const settings = track.getSettings();
          return [
            "Track " + index,
            "label: " + (track.label || "Microphone"),
            "state: " + track.readyState,
            "enabled: " + track.enabled,
            "muted: " + track.muted,
            "settings: " + JSON.stringify(settings)
          ].join("\n");
        }).join("\n\n");

        statusOutput.textContent =
          "Microphone is active. Click Disable microphone when finished.";
        stopButton.disabled = false;

        for (const track of tracks) {
          track.addEventListener("ended", () => {
            statusOutput.textContent =
              "Audio track ended.";
            stopButton.disabled = true;
            startButton.disabled = false;
          });
        }

        await checkPermission();
      } catch (error) {
        statusOutput.textContent =
          "Unable to enable microphone: " + error.name;
        detailsOutput.textContent =
          "Check site settings, Permissions Policy, and device.";
        startButton.disabled = false;
        await checkPermission();
      }
    });

    stopButton.addEventListener("click", () => {
      if (activeStream) {
        for (const track of activeStream.getTracks()) {
          track.stop();
        }
        activeStream = null;
      }

      detailsOutput.textContent = "";
      statusOutput.textContent = "Microphone is off.";
      stopButton.disabled = true;
      startButton.disabled = false;
    });

    document.getElementById("check").addEventListener(
      "click",
      checkPermission
    );

    window.addEventListener("pagehide", () => {
      if (activeStream) {
        for (const track of activeStream.getTracks()) {
          track.stop();
        }
        activeStream = null;
      }
    });
  </script>
</body>
</html>
```

### 12.2. Run over localhost

Save the file in your working directory and serve it with a local static server. For example, if you have Node.js installed, create `mic-lab-server.mjs`:

```js
import { createServer } from "node:http";
import { readFile } from "node:fs/promises";

const html = await readFile(
  new URL("./mic-permission-lab.html", import.meta.url)
);

createServer((req, res) => {
  if (req.url !== "/" && req.url !== "/index.html") {
    res.writeHead(404).end("Not found");
    return;
  }

  res.writeHead(200, {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store"
  });
  res.end(html);
}).listen(8080, "127.0.0.1", () => {
  console.log("Open http://127.0.0.1:8080");
});
```

Run:

```bash
node mic-lab-server.mjs
```

Open `http://127.0.0.1:8080`. Loopback is typically treated by browsers as potentially trustworthy, so it can be used to test APIs requiring a secure context.

### 12.3. Verification steps

1. Open the page and observe `Secure context`.
2. Click **Check permission**; the browser may return `granted`, `denied`, `prompt`, or report that the descriptor is unsupported.
3. Click **Enable microphone**; if no decision exists yet, the browser may display a prompt.
4. Allow access and inspect the track state in the details area.
5. Open DevTools to inspect the Console and the site's microphone permissions.
6. Click **Disable microphone**; verify the track transitioned to `ended` and the browser's device indicator stopped.
7. Try denying permission or revoking it in Site settings, then reload and verify how the application handles it.
8. Try opening the page over HTTP on a LAN hostname in a test environment to compare with `localhost`; the API may be unavailable because it is not a secure context.
9. If embedding the page in a cross-origin iframe, configure an appropriate Permissions Policy and check both the response header and the `allow` attribute.

The lab does not record audio, does not upload audio, and does not send data to any external server. Grant permission to the local page only when actively testing.

## 13. Microphone review checklist

Before releasing a feature that uses the microphone, verify:

1. **Purpose:** Does the feature truly need the microphone?
2. **UX:** Does the user click an explicit action after the purpose has been explained?
3. **Secure context:** Does the page have valid HTTPS or a local environment trusted by the browser?
4. **Origin:** Is permission requested from the expected origin?
5. **Iframe:** If running in a frame, have Permissions Policy and the `allow` attribute granted only the right origin?
6. **Constraints:** Are only `audio` and genuinely needed constraints requested?
7. **Permission state:** Are unsupported Permissions API or query failures handled?
8. **Errors:** Are permission denial, missing device, and hardware errors distinguished?
9. **Track lifecycle:** Do all page exit paths, session ends, and turn-off actions stop the tracks?
10. **Indicator:** Does the UI have an active microphone indicator and an easy-to-find stop button?
11. **Recording:** Does recording have explicit start/stop actions and clear disclosures?
12. **Data handling:** Does audio have HTTPS, authorization, retention limits, and proper deletion rights?
13. **Logging:** Do logs avoid recording audio, transcripts, device labels, and sensitive data?
14. **Fallback:** Does the product work in a microphone-free mode if the user denies permission?
15. **Testing:** Has it been tested across different browsers, OSes, devices, and permission states?

## 14. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| "HTTPS means the microphone can be used immediately." | Secure context is only a prerequisite; user and policy still determine permission. |
| "`localhost` HTTP is never secure." | `localhost` and loopback are typically treated as potentially trustworthy. |
| "Permissions API `query` will open a prompt." | `query` only observes state; `getUserMedia` requests the stream. |
| "`granted` means the microphone is recording." | Permission state does not prove a track is `live`. |
| "Granting permission equals consenting to recording." | Device access permission does not replace consent for each data processing purpose. |
| "Clicking mute releases the microphone." | `enabled=false` usually only mutes track data; `stop()` terminates the track. |
| "Stopping `MediaRecorder` is enough." | Both the recorder and all `MediaStreamTrack`s must be stopped when ending a session. |
| "Same-origin iframes can always use the microphone." | Permissions Policy, `allow`, secure context, and browser permission still apply. |
| "The `allow` attribute can override any policy." | Delegation cannot relax an ancestor response policy that forbids the feature. |
| "If there is no microphone, just retry." | Check devices, OS permissions, constraints, and browser state. |
| "CORS grants microphone permission." | CORS controls reading cross-origin responses; microphone is a separate device permission. |
| "Local audio needs no protection." | Audio data can still contain personal information and must be handled securely. |

## 15. Review questions

1. Which API is typically used to request the microphone in a browser?
2. Why does `getUserMedia` require a secure context?
3. Why can `localhost` HTTP use the microphone while an ordinary HTTP website cannot?
4. Does a Permissions API `query` for `microphone` automatically display a prompt?
5. What do the three states `granted`, `denied`, and `prompt` mean?
6. Why does a `granted` permission state not prove an audio track is active?
7. What does the `microphone` Permissions Policy control in iframes?
8. How do you grant microphone access to a cross-origin iframe?
9. What is the difference between `ideal` and `exact` constraints?
10. When can `getUserMedia` return `NotAllowedError` or `NotFoundError`?
11. Why must `stop()` be called on all `MediaStreamTrack`s upon finishing?
12. How does `track.enabled=false` differ from `track.stop()`?
13. Does `MediaRecorder` automatically stop microphone tracks?
14. Why is browser permission not synonymous with consent to record or upload?
15. How do secure context, Permissions Policy, and user permission work together?

**Guided answers:** (1) `navigator.mediaDevices.getUserMedia()`. (2) The microphone is a powerful feature capable of capturing private data; browsers allow it only in trustworthy environments. (3) `localhost`/loopback is a potentially trustworthy exception for development. (4) No; `query` only reads state. (5) `granted` is permitted, `denied` is blocked/rejected, `prompt` means no decision has been recorded yet. (6) A stream may not have been created yet, the track may have `ended`, or the device may not be working. (7) It determines whether a document/frame is permitted to use the microphone. (8) Parent response policy allows the child origin and the iframe uses `allow="microphone"`; secure context and user permission conditions still apply. (9) `ideal` is a preference, `exact` is mandatory. (10) `NotAllowedError` is typically due to permission/policy/context; `NotFoundError` is due to no matching device. (11) To end capture and release the source when no other track uses it. (12) `enabled=false` silences track data while keeping the track `live`; `stop()` ends the track. (13) No. (14) Device access permission does not dictate purpose, storage location, or data sharing. (15) The document must be trustworthy, policy must allow it, and the browser/user must grant permission under the corresponding conditions.

## 16. References

- [W3C — Media Capture and Streams](https://www.w3.org/TR/mediacapture-streams/): Specification for `getUserMedia`, `MediaStream`, `MediaStreamTrack`, and constraints.
- [MDN — MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia): How to request audio/video and common errors.
- [MDN — Microphone permissions](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia#privacy_and_security): Secure context and privacy requirements.
- [MDN — Permissions API](https://developer.mozilla.org/en-US/docs/Web/API/Permissions_API): Querying and observing permission state.
- [MDN — Permissions-Policy: microphone](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Permissions-Policy/microphone): Controlling the `microphone` feature in documents and iframes.
- [MDN — MediaStreamTrack.stop()](https://developer.mozilla.org/en-US/docs/Web/API/MediaStreamTrack/stop): Stopping a track and ending source usage.
- [MDN — MediaRecorder](https://developer.mozilla.org/en-US/docs/Web/API/MediaRecorder): Recording data from a `MediaStream`.
- [MDN — MediaDevices.enumerateDevices()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/enumerateDevices): Enumerating media devices and privacy restrictions.
- [W3C — Permissions Policy](https://www.w3.org/TR/permissions-policy-1/): Allowlist and feature delegation model.

**Connection to the web security model:** Microphone permission is a device-access permission managed by the browser. Secure context determines whether the environment is trustworthy enough to request the API; Permissions Policy limits which frames/origins can use the microphone; user permission determines whether the browser allows capture. After receiving a stream, the application must manage tracks, display status, stop capture, and protect audio as personal data. These mechanisms work alongside origin, CSP, CSRF, and authorization without replacing one another.
