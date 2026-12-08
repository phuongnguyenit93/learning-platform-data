# Persistent permission: lifecycle and management of granted browser permissions

A website can request permission to use location, camera, microphone, notifications, or other sensitive features. When a user chooses Allow, the browser may store that decision so the website can continue using the feature on subsequent visits without asking again every time.

Stored permissions are often called persistent permissions (long-lived permissions). However, "persistent" does not mean the permission lasts forever or that the website can freely access resources at any time. The browser may restrict permissions by origin, profile, API type, duration, usage status, system policies, and new user decisions.

Three layers must be distinguished: the permission state managed by the browser, the ability to use the API in the current context, and permissions at the operating system or device level. A `granted` state is only one part of the verification chain.

## Learning objectives

After this lesson, you will be able to:

- Explain persistent permissions and the lifecycle of a permission decision.
- Distinguish the Permissions API states: `prompt`, `granted`, and `denied`.
- Recognize that permissions are stored per origin, profile, and feature type.
- Distinguish persistent, one-time, session-scoped, and auto-revoked permissions.
- Use the Permissions API to query state and monitor changes.
- Call sensitive APIs in the proper context and handle cases where the user denies permission.
- Understand how browser permission interacts with Permissions Policy, iframes, and OS permissions.
- Design intentional permission request flows that are easy to revoke and do not pressure users.
- Test permissions across reloads, browser restarts, profile switches, and permission revocation.

## 1. What is persistent permission?

A persistent permission is a grant decision remembered by the browser so an origin can continue requesting a feature on subsequent visits. For example, a user allows a maps app to use location. On later visits to the page, the browser may retain the `granted` state and not show the dialog again.

Some browsers may offer options such as:

- Allow once: allow only once or for a limited time window.
- Allow while visiting: allow while visiting the website or during the current session.
- Always allow: remember the choice for subsequent visits.
- Ask every time: require the user to decide each appropriate time.
- Block: deny or block permission for the origin.

Option names and storage behavior depend on the browser, version, operating system, and permission type. Not every API offers all of the options above.

### 1.1 Persistent does not mean permanent

A granted permission can change or expire when:

- The user revokes the permission in site settings.
- The user changes browser-wide permission settings.
- The browser automatically resets permissions for websites unused for a long period.
- One-time or session-scoped permissions expire.
- The user closes a private browsing session.
- An administrator applies an enterprise policy.
- The OS revokes the browser app's access to the camera, microphone, or location.
- The browser changes permission management after an update.
- The origin changes due to a change in scheme, hostname, or port.

Therefore, applications must check permissions at the moment the API is needed and always handle cases where permission is no longer available.

### 1.2 Permissions are bound to an origin

An origin is defined by the tuple:

~~~text
scheme + hostname + port
~~~

Examples:

| URL | Relationship to `https://app.example.test` |
|---|---|
| `https://app.example.test/home` | Same origin |
| `https://app.example.test:443/settings` | Same origin because `443` is the default port for HTTPS |
| `http://app.example.test` | Different origin because the scheme differs |
| `https://media.example.test` | Different origin because the hostname differs |
| `https://app.example.test:8443` | Different origin because the port differs |

If an application switches from HTTP to HTTPS or changes hostname, permissions stored for the old origin do not automatically transfer to the new origin. Re-test permissions after changing domains, subdomains, ports, or deployment environments.

Some permissions and embedding mechanisms also consider the top-level site or embedding origin. Storage and partitioning details can vary across browsers; do not assume one decision always applies identically inside every iframe.

## 2. Permission states: prompt, granted, and denied

The Permissions API represents permission state using three standard values:

| State | Meaning | Application behavior to prepare |
|---|---|---|
| `granted` | Browser reports permission is currently granted | Can attempt to call the API, but still must handle API or OS errors |
| `denied` | Permission is currently denied or blocked in the current context | Explain how the user can open site settings to change the permission if desired |
| `prompt` | No permission decision applied yet or the browser may need to ask | Call the API only when the user performs an action with clear context |

`prompt` does not guarantee a dialog will appear. The browser may not ask if the permission is blocked by Permissions Policy, enterprise policy, user settings, secure context requirements, or API-specific conditions.

Similarly, `granted` does not guarantee the API call will succeed. Hardware may be missing, the OS may block the browser application, the document may not be allowed to use the feature, or the API may fail for other reasons.

### 2.1 State does not specify duration

The Permissions API only provides the current state of a permission. It does not expose a standard field indicating:

- When the permission was granted.
- Whether the user chose Allow once or Always allow.
- When the permission will expire.
- How long the permission is kept in the profile.
- Whether the browser plans to auto-revoke the permission.

Do not build logic assuming `granted` means permanent permission. Treat the state as a current snapshot of the browser's decision.

## 3. How do browsers store and enforce permissions?

Browsers typically maintain a permission store recording user decisions or administrative policies. This store belongs to the profile or browsing environment and is consulted by the browser when a page calls sensitive APIs.

A conceptual model:

~~~text
User opens website
        |
        v
Document calls sensitive API
        |
        v
Browser checks:
- Secure context?
- Permission state?
- Permissions Policy?
- Context and user activation?
- API-specific conditions?
        |
        v
May prompt user if needed
        |
        v
Browser permission store records decision
        |
        v
API proceeds or is denied
~~~

The browser can persist the decision to the profile for future visits. When the API is invoked, the browser process and relevant components check permissions before granting access to the device or feature.

Internal details differ across Chrome, Firefox, Safari, and other browsers. What matters on the application side is never trying to read the permission store or guess the browser's storage internals. Use standard APIs and the permission settings UI provided by the browser.

### 3.1 Permissions differ from site data

Permission decisions and website data are two separate kinds of state. Cookies, `localStorage`, IndexedDB, Cache Storage, and camera permission can be managed in different settings sections.

Clearing cookies or cache does not necessarily revoke permissions. Conversely, revoking camera permission does not necessarily delete login cookies or application data.

When instructing users how to reset a website, state clearly whether they need to clear site data, revoke permissions, or both. Exact options and behavior vary by browser.

### 3.2 Persistent permission is not persistent storage

Persistent permission is a decision allowing a feature such as location or camera. Persistent storage is a separate Storage API mechanism that can be requested via `navigator.storage.persist()` to reduce the chance that origin data is automatically evicted by the browser under storage pressure.

The two mechanisms have different goals and lifecycles. Calling `navigator.storage.persist()` does not grant camera, microphone, or location permission; granting a permission does not guarantee IndexedDB or Cache Storage will be preserved when the browser needs to reclaim storage.

### 3.3 Profiles and private browsing mode

Permissions are typically managed per browser profile. Two different profiles can hold different decisions for the same origin.

In private or incognito mode:

- Decisions may apply only for the duration of the private session.
- The browser may prompt more often.
- Some permissions may not be granted or may be restricted.
- Closing all private windows may erase temporary data and decisions.

Exact behavior depends on the browser. Do not use private mode as the sole environment to confirm a permission is persistent.

## 4. Long-lived, temporary, and auto-revoked permissions

Not every time a user selects Allow does it create a long-lived permission.

### 4.1 Long-lived permissions

For persisted permissions, the browser can retain the decision across page reloads or browser restarts. For example, a user allowed notifications for a website and the browser remembers that choice.

Permissions can still be manually revoked, automatically reset, or restricted by other policies.

### 4.2 One-time or session-scoped permissions

Some browsers offer options to allow only once or for a single session. Upon expiration, the state may revert to `prompt` or another browser-determined state.

Applications have no universal API to tell whether a current permission is one-time or long-lived. Always check state before invoking the feature.

### 4.3 Automatic revocation of unused permissions

Some browsers automatically reset permissions for websites the user has not visited for an extended period. The goal is to minimize stale permissions that are no longer needed.

After a reset, the website may see the state change or the next API call may require the user to decide again.

Never treat a past grant as a promise that the next visit will remain permitted.

### 4.4 Permissions may be controlled by administrators

On enterprise, school, or kiosk devices, administrators can use enterprise policies to automatically grant, deny, or lock certain permissions. Users may be unable to alter those decisions in the regular UI.

Applications should handle the `denied` state uniformly and safely regardless of whether the denial came from the user, the browser, or an administrative policy.

## 5. What is the Permissions API used for?

The Permissions API lets you query the state of a permission and listen for state changes.

Example querying geolocation:

~~~js
async function readGeolocationPermission() {
  if (!navigator.permissions) {
    return { supported: false, state: "unknown" };
  }

  try {
    const status = await navigator.permissions.query({
      name: "geolocation"
    });

    return {
      supported: true,
      state: status.state
    };
  } catch (error) {
    return {
      supported: false,
      state: "unknown",
      error
    };
  }
}

readGeolocationPermission().then(result => {
  console.log(result);
});
~~~

The returned `state` is `granted`, `denied`, or `prompt`. This example does not request permission and does not trigger a permission dialog.

### 5.1 Query is not a request

This is an easy point of confusion:

- `navigator.permissions.query()` reads permission state.
- Specific APIs such as `getCurrentPosition()`, `getUserMedia()`, or `Notification.requestPermission()` perform the flow to request or use permission per that API's rules.
- There is no universally supported `navigator.permissions.request()` method to request every kind of permission.

Do not call `query` and lead users to think they have already granted permission. Use buttons and UI copy that clearly state which feature will be used.

### 5.2 Monitoring when a permission changes

`PermissionStatus` fires a `change` event. An application can update the UI if the user revokes permission while the page is open:

~~~js
async function watchGeolocationPermission() {
  if (!navigator.permissions) return;

  try {
    const status = await navigator.permissions.query({
      name: "geolocation"
    });

    function renderPermissionState(state) {
      const label = document.querySelector("#location-permission");
      if (label) {
        label.textContent = "Location permission: " + state;
      }
    }

    renderPermissionState(status.state);

    status.addEventListener("change", () => {
      renderPermissionState(status.state);
    });
  } catch (error) {
    console.warn("Permission query is unavailable", error);
  }
}
~~~

This event reflects only changes the browser delivers to `PermissionStatus`. The application must still catch errors when calling APIs because state can change between query time and usage time.

### 5.3 Inconsistent permission descriptor support

Not all browsers support querying every permission name or descriptor option. For example, support for querying `camera`, `microphone`, `clipboard-read`, or descriptors with extra properties can vary.

Always use `try/catch`, check feature support, and provide a path when `query` is unsupported. Do not conclude the browser does not support an API merely because querying a specific permission descriptor was rejected.

## 6. Requesting permission at the right time

Applications should request permission when the user clearly understands the feature and actively chooses to use it.

An appropriate flow:

1. Explain which permission the feature needs and for what purpose.
2. User clicks a button to start the feature.
3. Application calls the appropriate API.
4. Browser shows a decision UI if needed.
5. Application handles success, denial, or errors.
6. If denied, continue providing an alternative way to use the app if possible.

Do not request camera, microphone, location, or notifications on page load without necessary context.

### 6.1 User activation

Some permission requests or sensitive features are subject to user activation rules, meaning a direct user interaction such as a click or tap is required. Even when an API does not mandate user activation across all browsers, calling it from an explicit action helps users understand why a dialog appeared and aligns with browser anti-spam heuristics.

Example requesting notifications from a button:

~~~html
<button id="enable-notifications">
  Enable notifications
</button>
~~~

~~~js
const button = document.querySelector("#enable-notifications");

button.addEventListener("click", async () => {
  if (!("Notification" in window)) {
    showMessage("Browser does not support notifications.");
    return;
  }

  try {
    const result = await Notification.requestPermission();

    if (result === "granted") {
      showMessage("Notifications have been allowed.");
    } else if (result === "denied") {
      showMessage("Notifications are blocked in browser settings.");
    } else {
      showMessage("You have not granted notification permission.");
    }
  } catch (error) {
    showMessage("Unable to request notification permission right now.");
  }
});
~~~

The `showMessage` function in this example is an application-defined UI helper. `Notification.requestPermission()` is the Notifications-specific API; do not replace it with a generic request call on the Permissions API.

### 6.2 Do not repeat dialogs after user denial

If the user denies permission, do not keep calling the API automatically. Browsers may block repeated prompts, show quiet UI, or transition the permission to `denied`.

Explain how users can open site settings themselves if they want to change their decision. Never build pressuring UI or spoof system dialogs.

## 7. Persistent permissions with common APIs

### 7.1 Geolocation

Geolocation lets a website request the device's location. Permission may be stored per origin, though browsers can offer one-time, temporary, or long-lived permissions depending on the version.

~~~js
function locateUser() {
  if (!("geolocation" in navigator)) {
    showMessage("Device or browser does not support location.");
    return;
  }

  navigator.geolocation.getCurrentPosition(
    position => {
      const { latitude, longitude, accuracy } = position.coords;
      showLocation({ latitude, longitude, accuracy });
    },
    error => {
      handleLocationError(error);
    },
    {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 30000
    }
  );
}
~~~

A few notes:

- Geolocation requires a secure context in modern browsers, typically HTTPS.
- The browser may prompt the user if no decision exists.
- `granted` does not guarantee the device has accurate coordinates or GPS signal.
- Users may restrict precision or provide approximate location.
- `watchPosition()` creates continuous tracking; stop it with `clearWatch()` when the feature ends.
- Stopping tracking does not necessarily revoke stored permission.

Do not keep tracking location once the feature no longer needs it.

### 7.2 Camera and microphone

`getUserMedia()` allows requesting camera or microphone streams in a secure context, subject to browser permission, Permissions Policy, and OS controls.

~~~js
async function startCamera() {
  if (!navigator.mediaDevices?.getUserMedia) {
    showMessage("Camera is unavailable in the current context.");
    return;
  }

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      video: true,
      audio: false
    });

    const video = document.querySelector("#preview");
    video.srcObject = stream;
    await video.play();

    return stream;
  } catch (error) {
    handleMediaError(error);
  }
}
~~~

When the user finishes:

~~~js
function stopMediaStream(stream) {
  if (!stream) return;

  for (const track of stream.getTracks()) {
    track.stop();
  }
}
~~~

Stopping tracks ends usage of that stream. It does not necessarily erase the permission decision stored in the browser.

Even when browser permission is `granted`:

- The operating system can still block the browser app from using the camera or microphone.
- The device may be disconnected or in use by another app.
- Permissions Policy can forbid the current document from using the feature.
- The user can change permissions while the page is open.
- The browser still displays an indicator while the camera or microphone is active.

### 7.3 Notifications

The Notifications API has its own permission state. Websites typically need to call `Notification.requestPermission()` inside an intentional user action.

If permission is stored as `granted`, the browser may not ask again. However, notifications remain subject to browser policies, OS settings, focus modes, site settings, and platform limits.

Notification permission does not mean the website is allowed to send notifications at any time without limits. Send only valuable, contextually relevant content and respect user choices.

### 7.4 Clipboard

Clipboard operations like reading data generally face stricter controls than writing. They can depend on secure context, permission, user activation, and browser-specific policies.

Do not assume a `granted` permission state allows reading the clipboard at all times. Call the API inside an appropriate user action and handle `NotAllowedError` or corresponding errors.

### 7.5 Other APIs

Other features may use the Permissions API or their own permission mechanisms, such as MIDI, Bluetooth, USB, Serial, HID, and other device APIs.

Each API has its own requirements for:

- Secure context.
- User activation.
- Device type and support.
- Permission descriptor.
- Permissions Policy.
- OS or browser policies.

Do not lump all permissions into a single status like "the website has been granted full permissions". Permissions are always bound to specific features and specific contexts.

## 8. Persistent permissions in iframes

An embedded document may need camera, microphone, geolocation, or another feature. In that case, permissions are also governed by Permissions Policy.

The parent page can restrict or delegate features to an iframe via an HTTP header:

~~~http
Permissions-Policy: camera=(self "https://meeting.example.test"), microphone=(self "https://meeting.example.test"), geolocation=(self)
~~~

and the `allow` attribute on the iframe:

~~~html
<iframe
  src="https://meeting.example.test/room"
  title="Meeting room"
  allow="camera; microphone">
</iframe>
~~~

The two mechanisms have distinct roles:

- The parent page's Permissions Policy sets boundaries for documents in the frame tree.
- The `allow` attribute can delegate a feature to an iframe within the limits allowed by the parent policy.
- User permission is still checked separately by the browser.
- The API must still meet secure context and API-specific requirements.

`allow` does not automatically grant camera permission. It only permits the child document to request the feature if all other conditions are satisfied.

### 8.1 Not every iframe can request every permission

A cross-origin iframe may need explicit feature delegation. Browsers may also require user interaction in a top-level context or restrict prompt display inside frames.

If an embedded app fails to work:

1. Check the parent page's `Permissions-Policy` response header.
2. Check the iframe's `allow` attribute.
3. Check the origins of both parent and child pages.
4. Check secure context.
5. Check permission state and actual errors from the API.
6. Check OS permissions and hardware.

Do not broaden policy to all origins just to make one iframe work. Delegate features only to trusted sources that need those permissions.

## 9. Browser permission differs from OS permission

Some features must be allowed by both the browser and the operating system.

Example with the camera:

~~~text
Web application
    |
    v
Browser permission for origin
    |
    v
Secure context / Permissions Policy rules
    |
    v
OS permission for browser
    |
    v
Camera device and driver
~~~

If one layer denies access, the API can fail even if other layers allow it.

For example:

- The user allowed camera access for the website in Chrome.
- However, the operating system disabled camera access for Chrome.
- The website still does not receive a stream.

Applications should handle API errors and offer general instructions for the user to check browser or OS permission settings. Do not try to guess the exact layer that denied access from a single error message if the API does not provide enough information.

## 10. Revoking permissions and handling state changes

Users can revoke permissions from the browser's site settings or privacy settings UI. Applications have no general web API to revoke a user's permission decision by themselves.

Certain application actions only stop using the current resource:

- Stopping media tracks.
- Calling `clearWatch()` for geolocation.
- Closing connections or stopping feature-dependent tasks.
- Clearing cached data managed by the application itself.

These actions do not mean revoking permission in the browser permission store.

### 10.1 UI when permission is revoked

If a permission transitions from `granted` to `denied` or `prompt` while the page is open:

- Stop the permission-dependent feature if the API errors or stops working.
- Update the UI state.
- Do not automatically re-call the API repeatedly to re-prompt.
- Keep features that do not require the permission working.
- Explain how the user can change the permission in settings if they wish.

### 10.2 Do not assume permission state updates instantaneously

The `change` event is helpful, but it is not the sole mechanism to guarantee correctness. Applications should check for errors on every API call and handle race conditions between query time and usage time.

## 11. UX design for persistent permissions

A website that retains long-lived permissions must demonstrate clear responsibility when using them.

### 11.1 Explain before calling the API

Messages should clearly state:

- Which feature needs permission.
- What data will be accessed.
- Why the data is needed.
- When the data is used.
- Where the user can disable the feature or revoke permission.

Example:

~~~text
Allow location to display delivery points near you.
Location is only requested when you select find delivery points.
You can turn off this permission in your browser's website settings.
~~~

Avoid vague wording like "Allow to continue" when the user does not yet know which permission will be requested.

### 11.2 Request permission per action

Place buttons close to the feature needing permission, such as "Use current location", "Start call", or "Enable order notifications".

Avoid requesting multiple permissions simultaneously if the feature does not need them yet. A video conferencing app can request camera and microphone when the user clicks to join a room, rather than on home page load.

### 11.3 Provide alternative paths

If the user denies location, allow entering an address manually. If notifications are not granted, still display order statuses in-app. If the camera is not granted, allow joining the meeting audio-only.

Denying a permission should not break functionality unrelated to that permission.

### 11.4 Do not treat permission as consent for all purposes

A user allowing the camera to join a call does not mean they consent to recording, storing, or analyzing video beyond the explained purpose.

Browser permission is a technical control over feature access. Notice, consent, storage, and data processing obligations must still be designed separately according to the purpose and applicable regulations.

## 12. Testing the persistent permission lifecycle

Permission testing must cover multiple states and browser lifecycles.

| Scenario | What to verify |
|---|---|
| First visit | State is usually `prompt`; API may request a decision |
| After Allow | API works and state may be `granted` |
| Page reload | Long-lived permissions may persist; temporary permissions depend on browser |
| Close and reopen browser | Determine whether the decision persists across sessions |
| Choose Allow once | Check when the permission expires per browser behavior |
| Choose Block | State and API errors reflect denial |
| Revoke in site settings | App detects the change or handles errors on the next call |
| Clear cookies/site data | Verify separately whether clearing data affects permissions |
| Another profile | Confirm permissions are managed independently |
| Private mode | Check whether permissions are restricted or reset on session close |
| Disable OS permission | API fails even though browser permission may still show `granted` |
| Embedded in iframe | Check Permissions Policy and delegation |

### 12.1 Inspecting in DevTools

DevTools helps observe APIs and runtime errors, though it does not always provide full UI to modify the permission store.

Use:

- Console to read `navigator.permissions.query()`.
- Application or Security panel if the browser surfaces relevant details.
- Network to inspect the `Permissions-Policy` header.
- Elements to inspect the iframe's `allow` attribute.
- Browser site settings to view and revoke permissions.
- OS privacy settings to verify permissions for the browser application.

Record the browser, version, profile, browsing mode, and permission type when writing test reports.

## 13. Example: managing location state in the UI

The following example queries permission, watches changes, and retrieves location only when the user clicks the button.

~~~html
<p id="permission-state">Checking location permission...</p>
<button id="use-location">Use current location</button>
<p id="location-result"></p>
~~~

~~~js
const stateLabel = document.querySelector("#permission-state");
const resultLabel = document.querySelector("#location-result");
const useLocationButton = document.querySelector("#use-location");

let geolocationPermission = null;

function renderState(state) {
  stateLabel.textContent = "Location permission: " + state;
}

async function setupPermissionStatus() {
  if (!navigator.permissions) {
    renderState("cannot query on this browser");
    return;
  }

  try {
    geolocationPermission = await navigator.permissions.query({
      name: "geolocation"
    });

    renderState(geolocationPermission.state);

    geolocationPermission.addEventListener("change", () => {
      renderState(geolocationPermission.state);
    });
  } catch (error) {
    renderState("descriptor unsupported or cannot be queried");
  }
}

useLocationButton.addEventListener("click", () => {
  if (!navigator.geolocation) {
    resultLabel.textContent = "Browser does not support location.";
    return;
  }

  navigator.geolocation.getCurrentPosition(
    position => {
      const { latitude, longitude } = position.coords;
      resultLabel.textContent =
        "Location: " + latitude + ", " + longitude;
    },
    error => {
      resultLabel.textContent =
        "Unable to get location: " + error.message;
    }
  );
});

setupPermissionStatus();
~~~

In this example:

- Query only displays state; it does not request permission.
- The button invokes the Geolocation API.
- The application listens to `change` to update the UI.
- The API still has an error callback because permission may be denied or runtime conditions may not be met.

In a real product, avoid logging exact coordinates unless necessary. Limit retention time and process location data only for the explained purpose.

## 14. Common mistakes

### 14.1 Thinking granted means forever

`granted` reflects only the current state. The user, browser, OS, or administrator can change the permission.

### 14.2 Thinking query will show a prompt

`navigator.permissions.query()` only queries state. Specific APIs execute the flow to request or use the permission.

### 14.3 Thinking clearing cookies revokes all permissions

The permission store and website data may be managed separately. Check the browser's site settings.

### 14.4 Thinking stopping the camera revokes permission

Stopping tracks ends the current stream, but the granted decision may still be stored.

### 14.5 Thinking browser permission granted is sufficient

OS permissions, Permissions Policy, secure context, hardware, and API conditions can still block the operation.

### 14.6 Thinking an iframe is granted permission solely by the allow attribute

`allow` delegates a feature within the bounds of the parent policy. The user still must grant permission when needed.

### 14.7 Thinking all browsers store permissions the same way

Lifetime, one-time grants, auto-reset, UI, and storage differ. Test across your target browser matrix.

### 14.8 Thinking permission is consent for every data processing purpose

Permission lets the API access a feature. Collection, recording, storage, and sharing purposes must be explained and managed separately.

## 15. Practice exercises

Perform these on an HTTPS website you control. Use test data and your own device.

### Exercise 1: Observe the three permission states

Create a lab page with a button to check geolocation permission. In turn, keep the `prompt` state, grant permission, and deny permission in site settings. Record the returned state and corresponding API errors.

### Exercise 2: Check permission after reload

Grant location permission using the browser's option. Reload the page, close the tab, restart the browser, and visit again. Compare persisted vs. temporary permissions.

### Exercise 3: Revoke while the page is open

Open the lab page, grant permission, and leave the page active. From site settings, revoke the permission. Observe the `PermissionStatus.change` event if the browser fires it, and test the next API call.

### Exercise 4: Compare profiles

Use two different browser profiles to visit the same origin. Grant permission in the first profile and keep `prompt` in the second profile. Record the difference.

### Exercise 5: Test browser and OS permissions

Grant camera permission for the website, then disable camera access for the browser in OS settings. Call `getUserMedia()` and record the error. Re-enable OS permission and test again.

### Exercise 6: Test iframe delegation

Create a parent page and a cross-origin iframe. Try using the camera with a blocked Permissions Policy, then delegate the feature using the header and the `allow` attribute. Confirm the user still needs to grant browser permission if required by the browser.

## 16. Persistent permission review checklist

- [ ] Identified the exact APIs and permission names needed.
- [ ] Requests permission only when the user understands the feature and actively starts it.
- [ ] UI explains purpose, data types, and how to revoke.
- [ ] Does not treat `granted` state as permanent permission.
- [ ] Permission queries are separated from permission requests.
- [ ] Handles `prompt`, `granted`, `denied`, and cases where the API does not support `query`.
- [ ] Handles API errors even if the state was previously `granted`.
- [ ] Monitors `PermissionStatus` `change` where appropriate.
- [ ] Stops streams, watches, or tasks when the user finishes the feature.
- [ ] Checked secure context and Permissions Policy.
- [ ] Iframes delegate features only to necessary origins.
- [ ] Verified OS permissions for the device.
- [ ] Tested reload, restart, private profile, and auto-reset.
- [ ] Distinguished permissions from cookies, site data, and persistent storage.
- [ ] Provides fallback paths when the user denies permission.
- [ ] Does not use permission as blanket consent for all data processing purposes.

## 17. Self-check questions

**1. What is a persistent permission?**

It is a grant decision that the browser can save so an origin can continue using a feature on subsequent visits without asking again every time.

**2. Does `granted` mean the permission lasts forever?**

No. The user, browser, OS, or administrator can revoke, reset, or limit the permission.

**3. What are the three standard states of the Permissions API?**

`granted`, `denied`, and `prompt`.

**4. Does `navigator.permissions.query()` show a permission prompt dialog?**

No. It only queries the current permission state.

**5. Does the Permissions API report how long a permission lasts?**

No. The API does not provide a standard grant timestamp or expiration duration.

**6. Does stopping a `MediaStream` revoke camera permission?**

No. Stopping tracks ends the current stream; the decision stored in the browser may remain.

**7. Why can an API fail even when the state is `granted`?**

Because OS controls, Permissions Policy, secure context, hardware, or API-specific conditions can still block the operation.

**8. Does an iframe's `allow` attribute automatically grant user permission?**

No. It only delegates the feature within Permissions Policy bounds; browser permission is still checked separately.

**9. Does clearing cookies definitely clear permissions?**

No. Website data and the permission store can be managed separately in browser settings.

**10. What should an application do when the user denies a permission?**

Respect the decision, do not repeat prompts, provide instructions to change settings if the user wants, and keep features that do not depend on that permission working normally.

## Key takeaway

Persistent permission is a browser-managed decision that can be stored across multiple visits. It can always change depending on the user, profile, browser, operating system, and embedding policy. Query state instead of guessing expiration, request permission upon an explicit action, handle errors on every API call, and provide ways to revoke or use fallback features.

## References

- [MDN: Permissions API](https://developer.mozilla.org/en-US/docs/Web/API/Permissions_API)
- [MDN: Permissions](https://developer.mozilla.org/en-US/docs/Web/API/Permissions)
- [MDN: PermissionStatus](https://developer.mozilla.org/en-US/docs/Web/API/PermissionStatus)
- [MDN: Permissions Policy](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Permissions_Policy)
- [W3C: Permissions](https://www.w3.org/TR/permissions/)
