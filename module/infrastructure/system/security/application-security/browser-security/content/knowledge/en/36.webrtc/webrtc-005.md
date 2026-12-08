# Media permission: access permissions for camera, microphone, and media devices

## Learning objectives

After this lesson, learners will be able to:

1. Explain the browser's process for granting camera and microphone permissions.
2. Use MediaDevices.getUserMedia() with appropriate constraints and handle Promises safely.
3. Distinguish secure context, user permission, Permissions Policy, and application authorization.
4. Configure Permissions-Policy and the allow attribute for iframes requiring media access.
5. Understand origin scope, iframe permissions, and limitations when embedding third-party content.
6. Check permission states using the Permissions API where supported by browsers.
7. Enumerate devices, handle device changes, and manage the MediaStreamTrack lifecycle.
8. Distinguish camera/microphone permissions from screen sharing permissions.
9. Mitigate risks of privacy invasion, XSS, unintended recording, and stream leakage.
10. Test media permissions using DevTools and browser permission settings.

> **Context:** The Browser Security module analyzes security boundaries between the browser, origin, cookies, and web applications to understand Same-Origin Policy, CORS, and isolation mechanisms, while practicing defenses against XSS, CSRF, and clickjacking using CSP, Trusted Types, and security headers. In WebRTC, media permission is a critical boundary between websites and the user's physical hardware. Applications must request only needed permissions, explain the purpose, control iframes, and stop capturing when no longer needed.

## 1. What is media permission?

Browsers do not allow arbitrary pages to turn on the camera or microphone freely. When an application wants to capture media from a device, it calls the Media Capture API, typically MediaDevices.getUserMedia(). The browser checks the environment, policies, and user permissions before deciding whether to allow it.

Common media sources:

- Built-in laptop cameras or USB webcams.
- Built-in microphones, headsets, or USB microphones.
- Multiple cameras or microphones on the same device.
- Audio/video devices recognized by the browser and operating system.

Applications typically request permissions for:

- Video calls or online conferencing.
- Audio/video recording upon explicit user request.
- Speech recognition or on-device media processing.
- Sharing a camera stream with RTCPeerConnection in WebRTC.

### Media permission is not login authorization

Browser permission answers the question: is this document allowed to capture media from a device?

It does not determine whether the user is logged in, permitted to join a meeting room, permitted to record the call, or permitted to send the stream to others. Those business decisions belong to the backend and application.

For example, the browser may allow the camera, yet the server must still reject a user unauthorized to enter the meeting room. Conversely, a valid account user still cannot use the camera if the user or browser denies permission.

### Three layers must all allow

    Document calls getUserMedia()
              |
              v
    Browser supported & valid secure context?
              |
              v
    Permissions Policy allows feature?
              |
              v
    Browser/user permission allows?
              |
              v
    Device available & constraints satisfied?
              |
              v
    MediaStream is returned

Steps may be checked in varying order depending on the browser, but the final outcome must satisfy every relevant condition. No single layer replaces the others.

## 2. Secure context: why is HTTPS required?

MediaDevices.getUserMedia() is only available in a secure context per browser rules. Production must run over HTTPS.

Common cases:

- Valid HTTPS: secure context if the certificate and environment are trusted by the browser.
- localhost: treated as a trustworthy origin for development in many browsers.
- Plain HTTP on a hostname or IP address: not a secure context, and the API may be unavailable.
- HTTPS page embedding insecure resources or frames: may encounter mixed content or other restrictions.

Check:

    console.log(window.isSecureContext);
    console.log(navigator.mediaDevices);

If isSecureContext is false or navigator.mediaDevices is missing, check the URL, certificate, iframe, and browser before investigating camera errors.

HTTPS only protects the transport channel and fulfills one environmental requirement. HTTPS does not grant camera or microphone permissions on its own or prove an application is trustworthy.

## 3. Requesting permission with getUserMedia()

getUserMedia() returns a Promise. The Promise resolves with a MediaStream when the browser grants access and acquires a matching device; the Promise rejects if the request cannot complete.

Example requesting both camera and microphone:

    async function startCallPreview(videoElement) {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: true,
        video: true
      });

      videoElement.srcObject = stream;
      await videoElement.play();
      return stream;
    }

In HTML:

    <video id="local-preview" autoplay playsinline muted></video>

muted prevents the local preview from playing microphone audio back into the speakers, avoiding feedback. playsinline is helpful on mobile devices so video displays inline in the page as expected.

### Request only the devices needed

If a feature only needs the microphone, do not request the camera:

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: false
    });

If a feature only needs the camera:

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: true
    });

Requesting minimal permissions helps users understand the purpose and reduces the sensitive data the application can collect.

### Browser may display a prompt

When no prior permission decision applies, the browser typically displays a prompt for the user to allow or deny. How decisions are persisted varies by browser, operating system, private browsing mode, and site settings.

Do not assume:

- Permissions are always stored permanently.
- Every browser shares the exact same prompt UI.
- Denying once always locks the state to denied across all browsers.
- HTTPS means prompts are automatically accepted.

Users can change permissions in site settings or OS settings. Applications must handle cases where permissions are revoked mid-session.

## 4. Constraints: requesting appropriate media

The constraints parameter describes the track types and media properties the application desires.

Example:

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true
      },
      video: {
        width: { ideal: 1280 },
        height: { ideal: 720 },
        frameRate: { ideal: 30, max: 30 }
      }
    });

### Boolean constraints

- audio: true requests an audio track.
- video: true requests a video track.
- audio: false or video: false means that track type is not requested.

### ideal, min, max, and exact

| Constraint | Meaning |
| --- | --- |
| ideal | Preferred value; the browser may pick the closest supported value |
| min | Minimum acceptable value |
| max | Maximum acceptable value |
| exact | Mandatory value; request fails if not satisfied |

Example:

    video: {
      width: { ideal: 1280 },
      height: { ideal: 720 }
    }

This is a hint. The browser may pick a lower resolution depending on device capabilities.

Example mandatory requirement:

    video: {
      width: { exact: 1920 },
      height: { exact: 1080 }
    }

If no device satisfies it, the request may reject with OverconstrainedError. Use exact only when business logic strictly requires that value.

### Choosing front/rear camera

On devices with front/rear cameras:

    const stream = await navigator.mediaDevices.getUserMedia({
      video: {
        facingMode: { ideal: "environment" }
      },
      audio: false
    });

Common values:

- user: camera facing the user.
- environment: camera facing the surroundings.

Browser and hardware support may vary. Use ideal if fallback is acceptable.

### Selecting a device with deviceId

Once permission is granted or when the browser permits exposing device info, the app can use deviceId to select a specific source:

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        deviceId: { ideal: selectedMicrophoneId }
      },
      video: false
    });

Do not treat deviceId as a persistent or secret device identifier. Browsers may rotate or obfuscate identifiers per origin, profile, permission state, and privacy policy. Do not use deviceId for user fingerprinting.

## 5. Common errors when requesting permissions

The Promise from getUserMedia() can reject with several error types. Do not collapse all errors into a generic "camera not working" message.

| Error name | Common cause | Handling |
| --- | --- | --- |
| NotAllowedError | User denied, browser/site policy blocked, Permissions Policy disallows, or environment conditions unmet | Check permissions, secure context, iframe, and policies |
| NotFoundError | No device matches the requested track type | Let user pick another device or report missing hardware |
| NotReadableError | Hardware exists, but OS, driver, or browser cannot read it; may be locked by another app | Close apps using the device, check OS, and retry |
| OverconstrainedError | No device satisfies mandatory constraints | Relax exact/min/max, use ideal, or fall back |
| AbortError | Hardware or browser could not complete capture due to another error | Allow retry after checking the device |
| InvalidStateError | Document is not in an active state suitable for requests | Call from an active document |
| TypeError | Invalid constraints or API unavailable in current environment | Check parameters and secure context |

### Contextual error handling

    async function requestCameraAndMic() {
      try {
        return await navigator.mediaDevices.getUserMedia({
          audio: true,
          video: true
        });
      } catch (error) {
        switch (error.name) {
          case "NotAllowedError":
            showMessage("Camera or microphone permission was not granted. Please check site permissions.");
            break;
          case "NotFoundError":
            showMessage("No matching camera or microphone was found.");
            break;
          case "NotReadableError":
            showMessage("Unable to open the device. Check other applications or device settings.");
            break;
          case "OverconstrainedError":
            showMessage("Device does not meet the media configuration. Try a lower setting.");
            break;
          default:
            showMessage("Unable to start media. Please try again later.");
        }

        reportMediaError(error.name);
        return null;
      }
    }

Do not send stack traces, device details, or sensitive content to telemetry. Log only the error name and minimal context needed for support.

### Unanswered prompts

Users may leave a prompt pending. The getUserMedia() Promise can remain pending for a long time; it does not always reject while awaiting user choice.

The UI should display a "Waiting for permission access" state and guide the user back to the prompt. If the user clicks cancel in the app UI, the UI can ignore the eventual result, though the browser prompt itself does not necessarily close that way.

## 6. Permissions API and permission state

The Permissions API allows querying the state of certain browser-supported permissions:

    async function readCameraPermission() {
      try {
        const result = await navigator.permissions.query({
          name: "camera"
        });
        return result.state;
      } catch {
        return "unsupported";
      }
    }

Common states:

| State | Meaning |
| --- | --- |
| granted | Browser reports permission is granted in the current context |
| prompt | Browser may ask the user when the app makes a request |
| denied | Permission is denied or blocked by policy/settings |

### Permissions API does not request permission

query() only reads the state reported by the browser. It does not display a prompt and does not grant permission.

Support for querying camera/microphone and how browsers report state can differ. Some browsers may reject with TypeError or not support those descriptors. Always provide fallbacks and error handling.

### Listening for state changes

If the browser returns a PermissionStatus supporting the change event:

    const status = await navigator.permissions.query({
      name: "camera"
    });

    status.addEventListener("change", () => {
      console.log("Camera permission:", status.state);
    });

Do not rely solely on this event to manage streams. User revocation, device unplugging, or OS state changes may surface through track events and device errors differently. Handle track lifecycles and permissions together.

## 7. Origin and media permissions

Media permissions are scoped to the website context as managed by the browser. An origin is the tuple of scheme, host, and port.

For example:

    https://app.example.test
    https://admin.example.test
    http://app.example.test

These three URLs have different origins due to different hosts or schemes. Do not assume subdomains under the same root domain automatically share camera/microphone permissions.

Browsers may offer site-based or origin-based permission UI; storage details and site grouping vary across browsers. Applications should not rely on permissions granted to another origin.

### Media permissions are not CORS

getUserMedia() is not a Fetch/XHR request reading a response from another server. CORS does not grant or deny camera/microphone access.

A page may be allowed to access the camera while disallowed from reading a cross-origin API. Conversely, valid CORS on an API does not mean the page is allowed to access the camera.

### Media permissions are not cookies/sessions

Cookies identify a session with the server. Media permissions are managed by the browser for the document. Logging out of the backend does not automatically stop a MediaStream; the application must actively stop tracks and update the UI.

## 8. Permissions Policy: restricting camera and microphone

Permissions Policy enables websites to control which browser features documents and iframes may use.

Example for a website that does not need camera/microphone:

    Permissions-Policy: camera=(), microphone=()

If a website embeds a meeting service on a separate origin:

    Permissions-Policy: camera=(self "https://meet.example.test"), microphone=(self "https://meet.example.test")

Host page embedding:

    <iframe
      src="https://meet.example.test/room"
      title="Meeting room"
      allow="camera; microphone">
    </iframe>

### Both layers must allow

- The ancestor's Permissions-Policy header must allow the delegated origin.
- The allow attribute on the iframe must grant the needed features to that frame.
- All relevant ancestors in the iframe tree must not block the feature.
- The browser still enforces permission prompts, secure context, and hardware conditions.

If the parent blocks the camera with camera=(), a child iframe cannot re-enable it using allow="camera".

### Default allowlist

Camera and microphone have their own default allowlists per specification and browser, typically self. Do not rely on defaults in production systems. Explicitly declare required features and origins, then verify across target browsers.

### Do not open broad permissions to all frames

Avoid:

    Permissions-Policy: camera=*, microphone=*

Wildcards expand device access to unnecessary browsing contexts. Delegate only to verified origins and iframes whose functionality truly requires capture.

## 9. iframe, sandbox, and media permissions

An application may embed a meeting widget or third-party content in an iframe. Embedding increases the number of origins that can request device access.

Example:

    <iframe
      src="https://meet.example.test/embed"
      title="Meeting"
      allow="camera; microphone">
    </iframe>

With nested iframes, each level must delegate the feature per effective policy. Any ancestor blocking the feature restricts all descendants.

### sandbox does not grant media permissions

The sandbox attribute restricts iframe capabilities. It does not grant camera or microphone access. Evaluate which sandbox tokens are genuinely needed and how they interact with the frame's origin.

Do not mechanically add allow-same-origin or allow-scripts just to "fix" media errors. Those tokens alter the iframe's security boundary and must be evaluated against the embedded content.

### Prefer top-level flows for sensitive operations

If browsers or platforms impose restrictions on nested browsing contexts, design the flow so users open the capture experience in a top-level app or a clearly controlled frame. Do not attempt to bypass prompts or policies by swapping iframes repeatedly.

## 10. enumerateDevices(): listing devices

MediaDevices.enumerateDevices() returns the list of media devices the browser allows the page to see:

    const devices = await navigator.mediaDevices.enumerateDevices();

    for (const device of devices) {
      console.log(device.kind, device.label);
    }

Common kinds:

- audioinput: microphone.
- audiooutput: audio output device.
- videoinput: camera.

### Labels may be hidden before permission is granted

To curb fingerprinting, browsers may return empty labels or expose only partial device info before the user grants permission. The device list may also be restricted by Permissions Policy.

After the user grants permission, browsers may expose labels and deviceIds. Even then, do not collect or transmit device lists to the server unless required for functionality.

### devicechange

Devices can be plugged or unplugged while the application is running:

    navigator.mediaDevices.addEventListener("devicechange", async () => {
      const devices = await navigator.mediaDevices.enumerateDevices();
      refreshDevicePicker(devices);
    });

devicechange support varies across browsers and hardware. Applications should provide a manual refresh button for the device list as a fallback.

Do not automatically open a new camera simply because a device appears. Let the user choose or confirm before switching capture sources.

## 11. MediaStream and MediaStreamTrack lifecycle

getUserMedia() returns a MediaStream containing one or more tracks:

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: true
    });

Retrieving tracks:

    const audioTracks = stream.getAudioTracks();
    const videoTracks = stream.getVideoTracks();
    const allTracks = stream.getTracks();

### Stop tracks when no longer needed

When ending a preview or call, stop all tracks:

    function stopStream(stream) {
      for (const track of stream.getTracks()) {
        track.stop();
      }
    }

Stopping tracks is the explicit way to terminate application-initiated capture. Simply detaching the stream from video.srcObject does not guarantee the device stopped capturing.

### enabled=false differs from stop()

- track.enabled = false temporarily mutes track output at the application level; the track remains live and may keep holding capture hardware.
- track.stop() ends the track and releases the capture source when no other tracks share it.

If the user clicks "Turn off camera", the UI can set enabled=false to pause sending video. When ending the call or no longer needing the device, stop the track.

### ended event

A track can end when a device is unplugged, the browser revokes permission, or the capture source becomes unavailable:

    for (const track of stream.getTracks()) {
      track.addEventListener("ended", () => {
        updateMediaStatus("ended");
      });
    }

Note: calling track.stop() directly does not fire the ended event in the same way external termination does. When code calls stop() itself, update state/UI immediately in that code path.

### Logout and leaving a room

When a user logs out or leaves a room:

1. Stop sending tracks over RTCPeerConnection.
2. Remove senders/tracks from the peer connection per call logic.
3. Stop local MediaStreamTracks.
4. Clear the stream from preview elements.
5. Close the peer connection if the call ends.
6. Clear UI state and related temporary data.

Example:

    function leaveCall(stream, videoElement, peerConnection) {
      if (peerConnection) {
        peerConnection.close();
      }

      if (stream) {
        stream.getTracks().forEach((track) => track.stop());
      }

      if (videoElement) {
        videoElement.srcObject = null;
      }
    }

The backend must also close the session/meeting room. Stopping tracks in the browser does not delete recordings or data already transmitted to the server.

## 12. Camera/microphone differs from screen capture

Screen sharing uses a separate API:

    const displayStream =
      await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: false
      });

getDisplayMedia() does not share camera/microphone permissions. The browser asks the user to choose a window, tab, or screen through a dedicated picker UI. The user must actively choose the share source.

### Key characteristics of getDisplayMedia()

- Runs only in a secure context.
- Typically requires transient user activation, such as clicking a "Share screen" button.
- The browser displays a source picker; the application cannot pick the user's screen on their behalf.
- Should not persist an allow decision to silently capture the screen later.
- Users can stop sharing via browser UI; the track can emit ended.
- Constraints cannot be used to force the browser to bypass user choice.

### Example starting screen share from a click event

    shareButton.addEventListener("click", async () => {
      try {
        const stream = await navigator.mediaDevices.getDisplayMedia({
          video: true,
          audio: false
        });

        const [track] = stream.getVideoTracks();
        track.addEventListener("ended", () => {
          stopDisplayStream(stream);
          updateShareButton(false);
        });

        startSendingScreen(stream);
        updateShareButton(true);
      } catch (error) {
        handleDisplayCaptureError(error);
      }
    });

### Do not confuse camera permission with screen permission

Granting camera permission does not mean the application may share the desktop. Granting microphone permission does not mean the application may capture system audio. Each capture flow must be explained, requested, and stopped separately.

## 13. XSS risks and third-party scripts

If an attacker executes JavaScript in the application's origin, that script can call getUserMedia() within existing policies and permissions. If the user already granted permission to the origin, XSS can exploit that permission to obtain streams or manipulate media.

Risk example:

    const stream = await navigator.mediaDevices.getUserMedia({
      audio: true,
      video: true
    });

This code is valid on an authorized page with permissions. If injected via XSS, the browser cannot inherently distinguish malicious intent from legitimate page code.

### Defense in depth

- Prevent XSS with context-aware output encoding.
- Avoid innerHTML with untrusted data; prefer textContent.
- Use CSP nonces/hashes and restrict third-party scripts.
- Use Trusted Types for applicable DOM sinks.
- Audit dependencies and script execution privileges.
- Restrict camera/microphone via Permissions Policy on pages that do not need them.
- Do not delegate media permissions to untrusted iframes.
- Clearly display active camera/microphone status.
- Stop tracks when exiting business flows.

### CSP does not replace media permission

CSP connect-src controls network connections such as Fetch, XHR, and WebSockets. It is not a directive that grants or revokes camera/microphone access.

Permissions Policy can block features on documents/iframes, while CSP restricts scripts and network connections. Both complement each other.

### Do not trust iframes just because they belong to the same company

Subdomains or partner applications may have separate codebases, dependencies, and operations teams. Delegate camera/microphone only to origins that strictly require it, have been verified, and carry appropriate privacy agreements.

## 14. Privacy and user experience

Cameras and microphones can capture sensitive data. The interface should help users clearly understand what is happening.

Recommended:

- Explain why camera/microphone is needed before calling the API.
- Request permission only when the user initiates the relevant feature.
- Display active camera/microphone indicators.
- Provide controls to mute camera, mute microphone, and end capture.
- Show the active device source where possible.
- Allow users to switch devices explicitly.
- Stop tracks upon leaving a room or logging out.
- Notify the user when browser/OS revokes permission or hardware disconnects.
- Never record audio/video covertly or continue capturing outside the stated purpose.

Do not spam prompts repeatedly to pressure users after denial. Guide users to site settings if they wish to change their choice.

### Browser indicators and OS indicators

Browsers typically show an indicator when the camera/microphone is active; modern operating systems may display their own indicator as well. These are important signals, but do not replace an honest application UI.

Applications must never obscure, spoof, or confuse users about browser/OS indicators.

### Where does media data go?

Capture permission only gives the page access to the stream. Afterward, the application might:

- Display a local preview.
- Send tracks over RTCPeerConnection to a peer.
- Record using MediaRecorder.
- Upload data to a server.

These are distinct actions. Clear notice and appropriate legal/user basis are required for recording, transmitting, or storing media. Never assume that granting camera access implies consent to record the meeting.

## 15. Building a safe permission flow

A sound UI flow should maintain clear states:

1. Idle: permission not yet requested.
2. Requesting: awaiting browser/user.
3. Ready: stream acquired and preview active.
4. Denied: denied by user/browser.
5. Unavailable: no device or device unusable.
6. Stopped: capture stopped.

Example:

    let localStream = null;

    async function startPreview(videoElement) {
      if (!window.isSecureContext ||
          !navigator.mediaDevices?.getUserMedia) {
        showMediaError("Browser or environment does not support media capture.");
        return;
      }

      setMediaState("requesting");

      try {
        const stream = await navigator.mediaDevices.getUserMedia({
          audio: true,
          video: true
        });

        localStream = stream;
        videoElement.srcObject = stream;
        await videoElement.play();

        for (const track of stream.getTracks()) {
          track.addEventListener("ended", () => {
            setMediaState("stopped");
          });
        }

        setMediaState("ready");
      } catch (error) {
        setMediaState("denied");
        showMediaError(mapMediaError(error));
      }
    }

    function stopPreview(videoElement) {
      if (localStream) {
        localStream.getTracks().forEach((track) => track.stop());
        localStream = null;
      }

      videoElement.srcObject = null;
      setMediaState("stopped");
    }

This example only illustrates the structure. Real applications must handle repeated start/stop clicks, component unmounts, pending requests, track ended events, and play() errors to prevent stream leaks.

### Avoiding races when users click repeatedly

If a user clicks Start repeatedly, multiple capture requests may be triggered. Disable the button during the requesting state or track request generations so only the latest stream is kept. If a Promise resolves after the UI has already left the page, immediately stop the newly acquired stream instead of leaving the camera running unintentionally.

## 16. Testing Media permission with DevTools

Test on local/staging HTTPS using test devices. Do not record or upload real media in the lab.

### Step 1 — Check secure context

1. Open the page over HTTPS or localhost.
2. Open Console.
3. Check window.isSecureContext.
4. Check navigator.mediaDevices and getUserMedia.
5. If APIs are missing, verify HTTP, iframe, and browser support.

### Step 2 — Test granting and denying permission

1. Open the preview feature.
2. When the browser shows the prompt, choose Allow.
3. Stop the preview and verify the camera/microphone indicator turns off.
4. Reset site permissions in browser settings.
5. Try again and choose Block.
6. Observe the error name and fallback UI.

### Step 3 — Check Permissions Policy

In staging, serve:

    Permissions-Policy: camera=(), microphone=()

Try calling getUserMedia() and confirm the feature is blocked.

Then test a policy allowing only the meeting origin and matching iframe allow attribute. Check parent, child, and nested iframes.

### Step 4 — Check devices

1. Call enumerateDevices().
2. Observe labels before and after granting permission.
3. Plug/unplug a test camera or microphone.
4. Observe devicechange if supported by the browser.
5. Test selecting a non-existent deviceId and handle the error.

### Step 5 — Check track lifecycle

1. Request camera/microphone.
2. Verify track state and video preview.
3. Set enabled=false and observe mute behavior.
4. Call stop() and confirm capture terminates.
5. Unplug the device to observe ended.
6. Navigate away/logout and confirm the app stops all tracks.

### Step 6 — Check screen capture separately

1. Click Share screen in staging.
2. Choose a test window or tab.
3. Stop sharing from browser UI.
4. Verify track ended fires and the app updates state.
5. Confirm prior camera permission does not auto-grant screen capture.

### Test matrix

| Test case | Condition | Expected result |
| --- | --- | --- |
| HTTPS | Valid secure context | getUserMedia can be called |
| Plain HTTP | Not a secure context | API unavailable or request rejected |
| User allows | Camera/mic available | Promise resolves with MediaStream |
| User denies | Site permission set to Block | Promise rejects, UI provides clear guidance |
| Policy blocks | camera=() or microphone=() | Corresponding feature is blocked by browser |
| Delegated iframe | Matching header and allow | Frame can request permission if user/browser allows |
| Ancestor blocks | Parent policy denies | Child cannot re-enable feature |
| No device | No matching camera/mic | NotFoundError or equivalent error |
| Exact constraint unmet | Device lacks requested resolution | OverconstrainedError |
| Device busy | OS/browser cannot open device | NotReadableError or equivalent error |
| Permissions API unsupported | query descriptor rejected | Fallback gracefully without breaking capture |
| Device unplug | Unplug device mid-capture | Track may emit ended; UI handles |
| Stop track | Call track.stop() | Track capture terminates |
| Logout | User leaves application | Tracks stop, preview cleared |
| Screen capture | User clicks and picks source | getDisplayMedia returns chosen stream |
| User stops share | Stopped from browser UI | Track ended fires and UI updates |

## 17. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking HTTPS auto-grants camera permission | Requests still require browser/user allowance | Treat secure context as a prerequisite, not consent |
| Requesting both audio and video when only one is needed | Over-collection beyond purpose | Request only needed tracks |
| Thinking CORS governs camera permission | Confuses two independent mechanisms | Use Permissions Policy and browser permissions |
| Checking permission only on app startup | Permission can be revoked while streaming | Monitor tracks and handle device errors |
| Using Permissions API to request permission | query() does not show a prompt | Call getUserMedia after appropriate user action |
| Thinking iframe allow overrides parent policy | Ancestor deny still takes precedence | Inspect the full iframe hierarchy |
| Opening camera to all origins via wildcard | Expands device access attack surface | Exact allowlist and minimal delegation |
| Using deviceId as user identifier | Increases fingerprinting risk | Never use deviceId for tracking/identification |
| Clearing srcObject and assuming camera is off | Tracks may still be capturing | Call stop() on all tracks |
| Setting only track.enabled=false at call end | Hardware may stay locked | Stop tracks when no longer needed |
| Ignoring pending Promises | UI may get stuck in waiting state | Show waiting UI and clean up late resolutions |
| Assuming camera permission covers screen share | Overreaches consent scope | Use getDisplayMedia and its separate prompt |
| Thinking logout automatically stops streams | Capture can continue after logout | Stop tracks and close peer connections |
| Believing XSS cannot access media due to HttpOnly cookies | XSS can still call APIs in a granted origin | Prevent XSS and restrict Permissions Policy |
| Recording calls just because user allowed camera | Capture consent does not equal recording consent | Notify and obtain separate consent for recording |

## 18. Review questions

**Question 1.** What is getUserMedia() used for?

**Answer:** Requesting a MediaStream from the browser's camera and/or microphone per constraints after security prerequisites and user permissions are met.

**Question 2.** Does HTTPS mean the user has granted camera access?

**Answer:** No. HTTPS provides a secure context and protects transport; the browser still enforces permissions and policies.

**Question 3.** Does Permissions API querying camera display a prompt?

**Answer:** No. query() only reads browser-supported permission state; getUserMedia() initiates the capture request and may trigger a prompt.

**Question 4.** Does CORS decide whether a page can use the microphone?

**Answer:** No. CORS governs reading cross-origin network responses; media permission is decided by the browser, Permissions Policy, and user consent.

**Question 5.** How does track.enabled=false differ from track.stop()?

**Answer:** enabled=false temporarily mutes track data while the track may retain the capture source. stop() ends the track.

**Question 6.** Can an iframe enable the camera if its parent blocked it?

**Answer:** No. Ancestor policies act as an upper bound; allow on a child cannot widen blocked features.

**Question 7.** Does getDisplayMedia() reuse granted camera permissions?

**Answer:** No. Screen capture has its own API and source-selection flow, typically requiring user activation and a source picker prompt.

**Question 8.** Why is XSS dangerous for media permissions?

**Answer:** Same-origin scripts can call APIs within existing permissions, read streams, and exfiltrate data. HttpOnly cookies do not prevent this behavior.

## 19. Summary

Media permission is the browser mechanism controlling website access to the camera and microphone. getUserMedia() works only in a secure context and must satisfy Permissions Policy, user permissions, and hardware readiness. The Permissions API can report state where supported, but does not request or grant permissions.

Request only needed media types, explain the purpose before calling APIs, handle errors contextually, and manage the MediaStreamTrack lifecycle explicitly. When ending a preview, call, or logout, stop all tracks and close related connections. For iframes, use Permissions-Policy and allow with exact origins; child frames cannot re-enable features blocked by an ancestor.

Screen capture via getDisplayMedia() is a separate flow requiring user interaction and source selection. Capture permission does not imply consent to record or share data. XSS can still exploit granted media permissions, so protect scripts, limit third-party code, restrict iframes, and display capture state transparently.

## References

1. [W3C — Media Capture and Streams](https://www.w3.org/TR/mediacapture-streams/): getUserMedia, MediaStream, MediaStreamTrack, and constraints.
2. [MDN — MediaDevices.getUserMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getUserMedia): secure context, permissions, and common errors.
3. [MDN — MediaDevices.enumerateDevices()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/enumerateDevices): enumerating devices and privacy limits.
4. [MDN — MediaStreamTrack](https://developer.mozilla.org/en-US/docs/Web/API/MediaStreamTrack): state, enabled, stop, and ended.
5. [MDN — Permissions API](https://developer.mozilla.org/en-US/docs/Web/API/Permissions_API): querying and monitoring permission states.
6. [MDN — MediaDevices.getDisplayMedia()](https://developer.mozilla.org/en-US/docs/Web/API/MediaDevices/getDisplayMedia): screen capture and user selection.
7. [MDN — Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy): restricting camera/microphone and iframe delegation.
