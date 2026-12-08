# Permission prompt

## 1. What is a permission prompt?

A **permission prompt** is a dialog or UI displayed by the browser to ask the user whether to allow a website to access a sensitive device capability. Examples include using the camera, microphone, location, notifications, or certain clipboard data. The prompt is part of the security boundary between websites, the browser, the operating system, and the user.

A website cannot unilaterally turn on the camera simply by adding an HTML tag. The website must call the appropriate API; the browser checks secure context, permission state, embedding policies, and other conditions. If consent is needed, the browser may show a prompt for the user to allow or deny.

For example, a page needing location can call the Geolocation API after the user clicks a button:

```js
const button = document.querySelector("#share-location");

button.addEventListener("click", () => {
  navigator.geolocation.getCurrentPosition(
    position => {
      console.log(position.coords.latitude, position.coords.longitude);
    },
    error => {
      console.error(error.message);
    }
  );
});
```

Calling the API is the action that requests permission. The Permissions API can help an application ask the browser about the current state, but merely querying state neither displays a prompt nor grants permission.

In the `SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY` module, permission prompts relate to browser security boundaries, origins, secure contexts, iframes, and data protection policies. This lesson focuses on the permission lifecycle, how browsers decide when to display prompts, how applications handle grants/denials, and how to design transparent permission requests.

### Learning outcomes

After this lesson, learners can:

1. Explain permission prompts and the browser's role in granting permissions.
2. Distinguish the Permissions API from APIs that actually request permissions.
3. Understand the `granted`, `prompt`, and `denied` states.
4. Identify secure context, origin, and user activation requirements for each API.
5. Handle cases where users allow, deny, or revoke permissions.
6. Understand how Permissions Policy restricts permissions in iframes.
7. Design UX that requests permissions at the right time, for the right purpose, and with minimal data collection.
8. Inspect permission states in browser DevTools and website settings.

## 2. The browser enforces permission decisions

A website can request to use a feature, but the browser decides whether the request meets all requirements and may proceed. Depending on the API, the browser may:

- Allow immediately because the user granted permission previously.
- Display a prompt to ask the user.
- Deny because the user blocked the permission.
- Deny because the document is not in a secure context.
- Deny because the iframe or document is restricted by Permissions Policy.
- Require user activation or other interaction conditions.
- Not support the API or queried permission type.

A permission decision is typically bound to the requesting document's origin. Camera permission for `https://app.example.com` does not automatically mean `https://other.example.com` is also allowed to use the camera.

### 2.1. Participating components

| Component | Role |
| --- | --- |
| Website/document | Calls the API and explains to the user why the permission is needed |
| Browser | Checks origin, secure context, policy, and permission state; displays prompt |
| User | Allows, denies, or changes the decision in settings |
| Operating system | May require device-level grants or block the browser application |
| Device/service | Provides the camera, microphone, location, or corresponding capability |

Consequently, `granted` in the browser is not always enough for the feature to work. For example, the OS might have disabled microphone access for the browser, the device may lack a camera, or the camera may be in use by another app.

### 2.2. Permission is not business authorization

A permission prompt answers: does the browser allow the website to use a capability? It does not answer: is the user authorized to view a profile, make a payment, administer resources, or access an account's data?

For example, camera permission does not prove a user is an employee. Geolocation permission does not prove a user is physically at a location permitted to execute a transaction. The server still must authenticate identity and verify authorization for every business action.

## 3. Permission lifecycle

### 3.1. Three common states

The Permissions API represents permission state with three main values:

| State | Meaning | Application behavior |
| --- | --- | --- |
| `granted` | Browser allows the API to use the capability | Call the required API and handle device/runtime errors |
| `prompt` | No decision recorded yet; the API may need to ask the user | Explain the purpose, then call the appropriate API |
| `denied` | Permission is denied or blocked by policy | Show appropriate remediation steps; do not loop annoying prompts |

Exact meanings and how states are stored can vary across browsers, APIs, and platforms. `prompt` does not guarantee the browser will show a dialog; a request can still be blocked by Permissions Policy, secure context, or other conditions.

### 3.2. Lifecycle diagram

```mermaid
flowchart TD
    A["User opens feature"] --> B["Application checks API and environment"]
    B --> C["Query state if supported"]
    C --> D{"Permission state"}
    D -->|granted| E["Call API and use capability"]
    D -->|prompt| F["Explain purpose, wait for user action"]
    F --> G["Call API requesting permission"]
    G --> H{"Browser decision"}
    H -->|Allow| E
    H -->|Deny| I["Notify denial and offer fallback"]
    D -->|denied| I
    E --> J["Monitor errors and state changes"]
```

Not every API goes through an identical prompt. Some APIs prompt when invoked, some have dedicated pickers/dialogs, some require user activation, and some only expose state via the Permissions API. Check the behavior of each specific API rather than assuming all permissions behave the same.

### 3.3. Permissions can change after the page has loaded

Users can open the browser's site settings, revoke permission while the tab remains open, or change OS-level permissions. Applications must handle API errors at usage time and, when supported, listen for `PermissionStatus` changes.

Never store a boolean like `cameraAllowed = true` and treat it as a permanent truth. State must be checked again when the feature is used, and actual errors from the browser/device API must be handled.

## 4. Permissions API: query state, do not open prompt

### 4.1. `navigator.permissions.query()`

The Permissions API lets you query the state of certain permission descriptors:

```js
const status = await navigator.permissions.query({
  name: "geolocation"
});

console.log(status.state); // "granted", "prompt", or "denied"
```

Key point: `query()` does not request permission on the user's behalf. If the state is `prompt`, no dialog automatically appears simply because the application called `query()`.

The Permissions API does not uniformly support all permission descriptor types. An unsupported descriptor can reject the Promise, often with `TypeError`. Therefore, provide a fallback and still handle errors from the actual API.

### 4.2. Monitoring changes

`PermissionStatus` can fire a `change` event when the state changes:

```js
async function watchGeolocationPermission(renderState) {
  if (!navigator.permissions) {
    renderState("unknown");
    return null;
  }

  try {
    const status = await navigator.permissions.query({
      name: "geolocation"
    });

    renderState(status.state);

    status.addEventListener("change", () => {
      renderState(status.state);
    });

    return status;
  } catch {
    renderState("unknown");
    return null;
  }
}
```

Not all browsers/APIs offer the same level of observability. `change` is a signal to update UX; it does not replace catching errors when calling the Geolocation API or device APIs.

### 4.3. Calling the API that actually requests permission

Example with geolocation:

```js
function requestCurrentPosition() {
  if (!("geolocation" in navigator)) {
    showMessage("Browser does not support location.");
    return;
  }

  navigator.geolocation.getCurrentPosition(
    position => {
      showMessage(
        "Location received with accuracy around " +
        Math.round(position.coords.accuracy) + " meters."
      );
    },
    error => {
      switch (error.code) {
        case error.PERMISSION_DENIED:
          showMessage("Location permission was denied.");
          break;
        case error.POSITION_UNAVAILABLE:
          showMessage("Current location could not be determined.");
          break;
        case error.TIMEOUT:
          showMessage("Location request timed out.");
          break;
        default:
          showMessage("Unable to get location.");
      }
    },
    {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 60000
    }
  );
}
```

The application calls the API during an action suited to the UX flow. For APIs requiring user activation, call directly from the user action's handler instead of waiting on a long asynchronous task first.

## 5. Secure context and user activation

### 5.1. Secure context

Many sensitive APIs work only in a **secure context**, usually an HTTPS page with a valid certificate. Certain local origins such as `http://localhost` and loopback addresses are treated by browsers as potentially trustworthy for development.

For example, camera/microphone via `getUserMedia`, the Geolocation API, and the Clipboard API generally require a secure context. A plain HTTP page should not expect these APIs to work.

You can check:

```js
if (!window.isSecureContext) {
  showMessage("This feature requires an HTTPS page.");
}
```

Secure context is a baseline condition, not proof that the user has granted permission. An HTTPS page can still be denied by permission state or Permissions Policy.

### 5.2. User activation

Some APIs require or are constrained by browser user activation (recent user interaction), preventing websites from opening prompts or performing sensitive actions without user initiative.

Recommended design pattern:

```js
const button = document.querySelector("#enable-camera");

button.addEventListener("click", async () => {
  const stream = await navigator.mediaDevices.getUserMedia({
    video: true,
    audio: false
  });

  document.querySelector("#preview").srcObject = stream;
});
```

Do not automatically call all permission-requesting APIs on page load. The browser may suppress prompts, block requests, or leave users confused about why the site is demanding permissions.

Specific user activation requirements depend on the API and browser. Do not claim every permission API strictly requires a click; check documentation and test on target browsers. Even so, binding a permission request to an explicit user action is safe and understandable UX.

### 5.3. Checking API availability before calling

Besides secure context and permission state, verify the API exists:

```js
const canUseCamera =
  window.isSecureContext &&
  !!navigator.mediaDevices &&
  typeof navigator.mediaDevices.getUserMedia === "function";

if (!canUseCamera) {
  showMessage("Camera is unavailable in this environment.");
}
```

Do not use this check to infer the user has granted permission. It only confirms whether the browser exposes the API in the current environment.

## 6. Common APIs and permissions

| Capability | Common API | Key considerations |
| --- | --- | --- |
| Location | `navigator.geolocation` | Secure context; permission may be denied; location is sensitive data |
| Camera/microphone | `navigator.mediaDevices.getUserMedia()` | Secure context; may involve browser prompt and OS permissions |
| Notifications | `Notification.requestPermission()` | Browsers may restrict requests to user gestures and top-level contexts |
| Clipboard read | `navigator.clipboard.readText()` | Secure context; usually subject to user activation and permission policy |
| Clipboard write | `navigator.clipboard.writeText()` | Secure context; browser may require user activation |
| MIDI/USB/Bluetooth | Corresponding APIs like Web MIDI, WebUSB, Web Bluetooth | Often have their own pickers or prompts; not always queryable via Permissions API |
| Screen capture | `navigator.mediaDevices.getDisplayMedia()` | Typically requires user gesture and screen picker; not a simple long-lived permission grant |

Not every capability has a unified permission descriptor. Some APIs use browser pickers where the user selects a specific device or resource. Do not rely on `navigator.permissions.query()` to fully predict outcomes for these APIs.

### 6.1. Camera and microphone

Example:

```js
async function startCamera() {
  if (!window.isSecureContext) {
    throw new Error("Camera requires a secure context.");
  }

  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("getUserMedia is unavailable.");
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    video: true,
    audio: true
  });

  const video = document.querySelector("#preview");
  video.srcObject = stream;
  await video.play();

  return stream;
}
```

When camera/microphone are no longer needed, stop the tracks:

```js
function stopStream(stream) {
  for (const track of stream.getTracks()) {
    track.stop();
  }
}
```

Stopping the stream is an essential step to release hardware and clearly signal to the user when the application is no longer capturing data. Do not leave the camera running in the background once the feature has finished.

### 6.2. Geolocation

Request location only when the feature needs it, such as finding nearby stores or showing position on a map. Do not request exact location if approximate data suffices for the purpose.

Options such as `maximumAge`, `timeout`, and `enableHighAccuracy` affect how the browser locates the device. Choose values per need; high accuracy can increase wait time, battery usage, or data sensitivity.

### 6.3. Notifications

A basic flow:

```js
async function requestNotifications() {
  if (!("Notification" in window)) {
    showMessage("Browser does not support notifications.");
    return;
  }

  const permission = await Notification.requestPermission();

  if (permission === "granted") {
    showMessage("Notifications enabled.");
  } else if (permission === "denied") {
    showMessage("Notifications are blocked in browser settings.");
  } else {
    showMessage("Notification permission not granted yet.");
  }
}
```

The Notification permission API returns string states such as `granted`, `denied`, or `default`. `default` corresponds to the user not having made an explicit decision yet and should be treated as ungranted.

### 6.4. Clipboard

Example writing text:

```js
async function copyInviteLink() {
  try {
    await navigator.clipboard.writeText(location.href);
    showMessage("Link copied.");
  } catch (error) {
    showMessage("Unable to access clipboard.");
  }
}
```

Reading the clipboard is more sensitive than writing. Request reading only when the user actively selects a paste/import-from-clipboard action and explain how the data will be used. Do not read the clipboard continuously or silently to hunt for tokens, passwords, or personal information.

## 7. Permissions in iframes and Permissions Policy

A page can embed an iframe from another origin. The parent page being allowed to use a capability does not automatically mean the iframe is allowed. **Permissions Policy** lets a document restrict which features can be used by itself and by child frames.

### 7.1. Permissions-Policy header

Example allowing geolocation only within the document's own origin:

```http
Permissions-Policy: geolocation=(self)
```

Example blocking camera and microphone across the entire document tree:

```http
Permissions-Policy: camera=(), microphone=()
```

This policy is sent in the document's response header. Allowlist syntax and feature support depend on the browser; verify supported directives in target browsers.

### 7.2. iframe allow attribute

A parent page can grant feature usage to an iframe via the `allow` attribute:

```html
<iframe
  src="https://meet.example.com/room"
  allow="camera; microphone"
  title="Meeting room">
</iframe>
```

This is a Permissions Policy allowance mechanism, not an act of granting permission on behalf of the user. The browser can still show a prompt, deny due to settings, or enforce other limits.

For cross-origin iframes, the parent page's response header must also allow that origin. For example:

```http
Permissions-Policy: camera=(self "https://meet.example.com"), microphone=(self "https://meet.example.com")
```

The header restricts allowed origins; the `allow` attribute on the iframe further narrows which features are delegated to that specific frame. Add only origins that genuinely need camera/microphone to the allowlist.

### 7.3. Both layers must allow

For an iframe to use a feature, you must account for the parent document's policy, the iframe's `allow`, the child document's policy, and permission/browser rules. `allow` cannot override a parent policy that forbids the feature.

Therefore, when the camera fails to work inside an iframe, check:

1. Is the top-level page in a secure context?
2. Does the parent's `Permissions-Policy` header allow the feature?
3. Does the iframe have the appropriate `allow` attribute?
4. Is the child document restricted by its own policy?
5. Do browser permission and OS permissions allow it?

### 7.4. Do not over-grant permissions

Do not use `*` for every feature when only one iframe needs permission. Allow only specific origins, exact features, and only while needed. An ad or analytics widget typically does not need camera, microphone, geolocation, or clipboard.

## 8. Grant, deny, and revoke

### 8.1. When the user allows

Even when permission is granted, calling the API can still fail due to the device, OS, hardware, connectivity, or runtime conditions. Always catch API errors and present clear statuses.

Never assume `granted` means the camera is guaranteed to open or location is guaranteed to be available.

### 8.2. When the user denies

If the user denies:

- Stop the current permission request flow.
- Explain which feature is affected.
- Provide a way to continue without the permission if available.
- Show instructions to open browser settings only when the feature truly requires the permission.
- Do not repeat prompts or display pressuring popups.

Some browsers remember a denial and will not show prompts again on subsequent calls. Applications cannot reset that decision via JavaScript.

### 8.3. When the user revokes permission

Users can change permissions from the site settings icon beside the address bar, the site settings page, or OS settings. When permission is revoked, the API may throw errors on the next use; for some permissions, `PermissionStatus` may fire `change`.

Applications should:

- Stop or release resources currently in use if the API reports an error/revocation.
- Update the UI and let the user retry via an explicit action.
- Not hold sensitive data longer than necessary for the purpose.
- Not treat an old cached permission state in memory as the current state.

### 8.4. How long are permissions stored?

Grant/deny retention duration depends on the browser, API, platform, and privacy settings. Some permissions exist only for the session, some persist longer, and some auto-reset or expire. Do not design systems assuming all browsers store permissions permanently.

## 9. Designing safe permission prompt UX

A permission prompt is a user decision. Applications need to explain the purpose before calling the API, rather than asking for multiple permissions right as the page loads.

### 9.1. Request at the right moment

A good flow:

1. The user opens a feature needing a capability.
2. The application explains which permission the feature needs and why.
3. The user clicks an intentional button such as "Enable camera" or "Use location".
4. The application calls the appropriate API.
5. If the browser displays a prompt, the user decides.
6. The application displays the result and fallback options.

Do not request camera, microphone, location, and notifications all at once when the user first opens the page without knowing why.

### 9.2. Clearly state how data is used

Prompts and pre-prompt explanations should be specific:

- "Allow location to find stores near you."
- "Enable camera to scan QR codes."
- "Allow microphone to join the call."
- "Allow notifications to receive reminders you subscribed to."

Avoid generic text like "Permission required to continue" when the purpose can be clearly explained.

### 9.3. Provide alternative options

If the user denies location, allow entering a street address or postal code. If camera is denied, allow uploading an image. If notifications are off, still allow viewing updates in-app.

Do not mislead users into thinking they must grant device permissions to use an unrelated function.

### 9.4. Minimize collection

Request only the capabilities truly needed. Choose appropriate precision and duration. Stop streams when done, avoid storing exact coordinates if an approximate region suffices, and do not send data to a server if the feature can run locally.

### 9.5. No dark patterns

Do not hide deny controls, do not re-prompt on every render, and do not penalize denial on unrelated features. Users must have a clear way to revoke permissions and understand the impact of their choice.

## 10. Hands-on: checking permission state and requesting geolocation

This lab runs on `localhost` or HTTPS. Create an HTML page with a button that explicitly requests location, displays the queried state if supported by the browser, and handles grant/deny.

### 10.1. HTML page

Create `permission-lab.html`:

```html
<!doctype html>
<meta charset="utf-8">
<title>Permission prompt lab</title>
<h1>Geolocation permission lab</h1>
<p id="state">State: not checked yet</p>
<button id="check" type="button">Check permission state</button>
<button id="request" type="button">Use current location</button>
<pre id="result">No result yet</pre>

<script>
  const state = document.querySelector("#state");
  const result = document.querySelector("#result");

  async function checkPermission() {
    if (!navigator.permissions) {
      state.textContent = "Permissions API is unavailable.";
      return;
    }

    try {
      const status = await navigator.permissions.query({
        name: "geolocation"
      });

      state.textContent = "State: " + status.state;

      status.addEventListener("change", () => {
        state.textContent = "State: " + status.state;
      });
    } catch (error) {
      state.textContent =
        "Unable to query permission: " + error.name;
    }
  }

  function requestPosition() {
    if (!navigator.geolocation) {
      result.textContent = "Geolocation API is unavailable.";
      return;
    }

    navigator.geolocation.getCurrentPosition(
      position => {
        result.textContent =
          "Accuracy: " +
          Math.round(position.coords.accuracy) +
          " meters.";
      },
      error => {
        result.textContent =
          "Geolocation error " + error.code + ": " + error.message;
      },
      {
        enableHighAccuracy: false,
        timeout: 10000,
        maximumAge: 60000
      }
    );
  }

  document.querySelector("#check").addEventListener("click", checkPermission);
  document.querySelector("#request").addEventListener("click", requestPosition);
</script>
```

### 10.2. Verification steps

1. Open the page over HTTPS or `localhost`.
2. Click "Check permission state"; note `granted`, `prompt`, `denied`, or cases where the browser does not support `query`.
3. Click "Use current location"; if needed, the browser shows a prompt.
4. Choose Allow and observe the location result or system error.
5. Reload and verify the state remembered by the browser.
6. Revoke permission in browser Site settings.
7. Return to the tab, try using location again, and observe the state/error.
8. Test inside an iframe blocked by Permissions Policy to distinguish policy denial from user denial.

Note: there is no need to log real coordinates or share them externally. This lab only needs to verify API success/failure and permission state.

## 11. Testing matrix

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| PERM-01 | API supported, permission `granted` | API is called; runtime errors still handled |
| PERM-02 | State `prompt`, user selects Allow | API proceeds if other conditions are valid |
| PERM-03 | State `prompt`, user selects Deny | API reports permission denied |
| PERM-04 | Stored `denied` state | App does not loop prompts; points to site settings |
| PERM-05 | Permissions API missing | Fallback exists; primary API still handled |
| PERM-06 | Permission descriptor unsupported | Query rejects; app handles gracefully |
| PERM-07 | Document not in secure context | APIs requiring secure context unavailable/blocked |
| PERM-08 | Feature blocked by Permissions Policy | Iframe/document cannot use the feature |
| PERM-09 | Browser `granted` but OS denied | API may still fail; appropriate guidance shown |
| PERM-10 | User revokes in settings | App updates state or handles error on next call |
| PERM-11 | User denies camera | Alternative such as image upload offered if appropriate |
| PERM-12 | Iframe lacks required `allow` | Feature is not granted to the frame |
| PERM-13 | Request permission on page load | UX does not auto-spam prompts; requests only on action |
| PERM-14 | Camera no longer needed | Stream tracks are stopped and device released |

## 12. Common misconceptions

| Misconception | Correct understanding |
| --- | --- |
| `navigator.permissions.query()` opens a prompt | `query` only reads state when the descriptor is supported |
| `granted` means the API definitely works | Device, OS, policy, and runtime can still reject |
| `prompt` guarantees the browser will ask | Other conditions may block the request before a prompt appears |
| Every permission requires a click | User activation depends on API/browser; explicit clicks remain recommended UX |
| HTTPS automatically grants camera/location permission | HTTPS satisfies only one environmental requirement |
| Parent page permissions automatically pass to iframes | Permissions Policy and frame allowlists determine scope |
| Granting permission to this origin grants it to other subdomains | Permissions are generally bound to origin and API-specific rules |
| `denied` can be reset via JavaScript | Users generally must change their decision in browser settings |
| Browser grant bypasses OS permissions | OS-level privacy controls can still block access |
| Permission prompt is business authorization | The server must still authenticate and authorize business actions |
| Requesting all permissions on page load is good | Request only when the feature needs it and explain the purpose |
| A camera stream can stay running indefinitely | Stop tracks when no longer in use |

## 13. Permission prompt implementation checklist

- [ ] Identify capabilities and data genuinely needed for the feature.
- [ ] Verify the API exists and the document has a secure context.
- [ ] Use the Permissions API to observe state when the descriptor is supported.
- [ ] Do not treat `query()` as granting permission or opening a prompt.
- [ ] Call permission-requesting APIs from a clear UX flow; satisfy user activation if required by the API.
- [ ] Explain the purpose before the browser shows a prompt.
- [ ] Handle `granted`, `prompt`, `denied`, unsupported, and runtime errors.
- [ ] Do not loop prompts or pressure users when they deny.
- [ ] Verify Permissions Policy and iframe `allow` when embedding.
- [ ] Distinguish browser permission from OS permissions.
- [ ] Provide alternatives that do not require the capability when possible.
- [ ] Collect minimal data, for the appropriate duration, and for the stated purpose.
- [ ] Stop camera/microphone tracks when finished.
- [ ] Allow users to change choices and handle revocation.
- [ ] Server still authenticates and authorizes business actions.

### Key takeaway

**A permission prompt is where the browser asks the user before a website uses a sensitive capability.** The Permissions API helps observe `granted`, `prompt`, or `denied` states; the feature's own API is what actually requests permission. Secure context, origin, user activation, Permissions Policy, browser settings, and OS permissions can all affect the outcome. Request at the right time, explain the purpose, minimize data collection, handle denial/revocation, and keep business authorization on the server.
