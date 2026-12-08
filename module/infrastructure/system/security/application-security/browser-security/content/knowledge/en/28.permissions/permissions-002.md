# Geolocation: requesting permission and obtaining the user's location

The Geolocation API allows a web page to ask the browser for the device's current location. The browser may combine information from GPS, Wi-Fi, cellular networks, or other positioning sources depending on the device and operating system. Because location can reveal home addresses, workplaces, travel habits, and other private information, browsers require the page to run in a secure context and must enforce the user's permission decision.

Applications access the API via `navigator.geolocation`. The two primary operations are `getCurrentPosition()` to obtain a single position and `watchPosition()` to track updates. Applications must handle cases where the user denies permission, the device cannot determine its location, the request times out, or the API is unsupported.

This lesson belongs to the **Permissions** chapter within **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY**: analyzing security boundaries between the browser, origin, cookies, and web applications to understand the Same-Origin Policy, CORS, and isolation mechanisms; practicing defense against XSS, CSRF, and clickjacking using CSP, Trusted Types, security headers, and verifying real-world behavior.

## 1. Learning objectives

After this lesson, learners can:

1. Explain the Geolocation API and the security requirements for using it.
2. Describe the location permission lifecycle: `prompt`, `granted`, and `denied`.
3. Distinguish checking permission via the Permissions API from actually requesting location.
4. Use `getCurrentPosition()` and `watchPosition()` with appropriate options.
5. Handle the `PERMISSION_DENIED`, `POSITION_UNAVAILABLE`, and `TIMEOUT` error codes.
6. Explain the meaning and limitations of `latitude`, `longitude`, `accuracy`, `altitude`, `heading`, `speed`, and `timestamp`.
7. Restrict location permissions for iframes using Permissions Policy.
8. Design a privacy-respecting permission request flow with fallbacks and stop tracking when no longer needed.
9. Verify behavior over HTTPS/`localhost` using DevTools and browser permission settings.

## 2. How does the Geolocation API work?

A web page does not read GPS or positioning chips directly. The page calls the Geolocation API, the browser checks environment conditions and permissions, and then asks the operating system or location service to provide a result if allowed.

General flow:

```mermaid
flowchart TD
    A["User opens feature needing location"] --> B["Page checks secure context and API"]
    B --> C{"API available?"}
    C -->|No| D["Show manual location entry option"]
    C -->|Yes| E["Call Geolocation API"]
    E --> F{"Current permission"}
    F -->|Prompt| G["Browser prompts user"]
    F -->|Granted| H["Query location source"]
    F -->|Denied| I["Notify and provide fallback"]
    G -->|Allow| H
    G -->|Deny| I
    H --> J{"Result available?"}
    J -->|Yes| K["Receive coordinates and accuracy"]
    J -->|No / timeout| L["Handle error, allow retry"]
```

The browser decides how to display the prompt and how to obtain the position. Results do not necessarily come from GPS; desktops may use Wi-Fi or other sources, while mobile devices may combine multiple sources.

### Geolocation is not IP geolocation

IP geolocation estimates a region from an IP address on the server side or via an external service. The Geolocation API is a browser-managed location request that can use the device's positioning sources. The two approaches differ in accuracy, privacy, and permission mechanisms.

Do not use IP-inferred location to assume the user has granted Geolocation API permission. Conversely, do not assume coordinates from the Geolocation API are always as accurate as GPS.

## 3. Security requirements and support

The Geolocation API is only exposed in a **secure context**. For production websites, use HTTPS with a valid certificate. `localhost` is typically treated by browsers as potentially trustworthy for development and testing; an arbitrary LAN address or HTTP hostname is not automatically treated as such.

Check:

```js
console.log({
  secureContext: window.isSecureContext,
  geolocationAvailable: 'geolocation' in navigator
});
```

Two conditions to consider:

- `window.isSecureContext` indicates whether the document is in a secure context.
- `navigator.geolocation` indicates whether the API is provided in the current environment.

If the API is unavailable, display an appropriate fallback such as entering an address, choosing a region, or using a saved location actively chosen by the user. Never ask users to downgrade to HTTP to enable location.

### Permissions are bound to an origin

Permission decisions are managed by the browser per website/origin and according to browser-specific rules. Scheme, host, and port form an origin; switching from HTTP to HTTPS, changing hostname, or changing port can cause the page to be treated as a different origin and require re-requesting permission.

Users can change or revoke permissions in the browser's site settings. Applications must handle permission changes after the page has loaded, even if an earlier location lookup succeeded.

## 4. Location permission lifecycle

The Permissions API typically represents permission state with three values:

| State | Meaning | Application behavior |
| --- | --- | --- |
| `prompt` | No current decision applied; the browser may prompt when the API is called. | Explain the reason before requesting location. |
| `granted` | Permission is currently granted under current decisions and policies. | Can call the Geolocation API; must still handle device errors and timeouts. |
| `denied` | Permission is denied or blocked by a relevant policy. | Do not repeatedly prompt; guide the user to check settings or use a fallback. |

A `prompt` state does not guarantee the browser will definitely show a prompt. The browser may apply its own permission UX, restrict by profile, or block due to Permissions Policy.

### The user decides; the page cannot grant itself permission

A web page cannot set permission to `granted` via JavaScript. The application can only explain the purpose, call the API when the feature needs location, and handle the result according to the browser's decision.

Do not automatically request location as soon as the page opens if the user does not yet understand what the feature needs. Pair the explanation with an explicit action, such as a "Use current location" button.

### Permissions can be revoked

Users can change permissions while the page is open. With `watchPosition()`, the application needs to handle the error callback and stop tracking when permission is no longer granted or when the feature ends. Do not assume one grant means the permission lasts forever.

## 5. Checking state with the Permissions API

The Permissions API allows reading the permission state reported by the browser:

```js
async function readGeolocationPermission() {
  if (!navigator.permissions?.query) {
    return 'unknown';
  }

  try {
    const status = await navigator.permissions.query({
      name: 'geolocation'
    });

    return status.state;
  } catch {
    return 'unknown';
  }
}

readGeolocationPermission().then((state) => {
  console.log('Geolocation permission:', state);
});
```

The result is typically `granted`, `prompt`, or `denied`. This function **does not show a prompt and does not retrieve coordinates**. It only reads the current permission state exposed by the browser.

### Observing permission changes

```js
async function observeGeolocationPermission(onChange) {
  if (!navigator.permissions?.query) return null;

  try {
    const status = await navigator.permissions.query({
      name: 'geolocation'
    });

    status.onchange = () => {
      onChange(status.state);
    };

    onChange(status.state);
    return status;
  } catch {
    return null;
  }
}
```

Support for the Permissions API and permission descriptors can vary between browsers or webviews. Therefore, treat this as an optional UI enhancement; do not treat it as a mandatory prerequisite for calling the Geolocation API.

### Why not rely solely on permission state?

Even when the state is `granted`, the request can still fail because the device lacks a location source, the OS has disabled location services, a timeout occurred, or the environment changed. If the state is `denied`, the cause may be the user's decision or a Permissions Policy. The state does not provide full business context for the application to self-correct.

Call the API at the right moment when the feature needs the data and handle both success and error callbacks.

## 6. Getting a single position with getCurrentPosition()

Method:

```js
navigator.geolocation.getCurrentPosition(
  successCallback,
  errorCallback,
  options
);
```

Two callbacks:

- `successCallback(position)`: receives a `GeolocationPosition` object.
- `errorCallback(error)`: receives a `GeolocationPositionError` if the position could not be obtained.

Example:

```js
function showCurrentPosition() {
  if (!window.isSecureContext || !navigator.geolocation) {
    showMessage('The current browser or connection does not support geolocation.');
    return;
  }

  navigator.geolocation.getCurrentPosition(
    (position) => {
      const { latitude, longitude, accuracy } = position.coords;

      showMessage(
        'Location received. Estimated accuracy: ' + Math.round(accuracy) + ' m.'
      );

      console.log({
        latitude,
        longitude,
        accuracy,
        timestamp: position.timestamp
      });
    },
    (error) => {
      handleGeolocationError(error);
    },
    {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 60000
    }
  );
}
```

Do not display exact coordinates in the UI if the feature only needs to indicate that an area was determined. Store or transmit only the fields actually needed for the explained purpose.

### PositionOptions

| Option | Default | Meaning |
| --- | --- | --- |
| `enableHighAccuracy` | `false` | Hints to the browser to prefer a more accurate result if the device supports it. May consume more battery, time, or resources. |
| `timeout` | `Infinity` | Maximum time to wait for a result, in milliseconds. |
| `maximumAge` | `0` | Maximum age of a cached position that may be accepted, in milliseconds. |

`enableHighAccuracy` is only a hint; the browser or operating system may not honor it. Do not enable it by default for every feature.

`maximumAge: 0` requires not using an old cached position. A larger value allows the browser to use a recent result, reducing wait time and positioning activity. `maximumAge: Infinity` allows accepting any cached position per API rules; use it only when the feature can tolerate potentially stale data.

`timeout` limits how long to wait for a result. Choose a value suited to the UX, and provide a way to retry or enter a location manually.

## 7. Reading GeolocationPosition and coordinates

The success callback receives a `GeolocationPosition` containing `coords` and `timestamp`.

| Field | Unit/type | Meaning |
| --- | --- | --- |
| `coords.latitude` | Decimal degrees | Latitude, from -90 to 90. |
| `coords.longitude` | Decimal degrees | Longitude, from -180 to 180. |
| `coords.accuracy` | Meters | Estimated accuracy of latitude/longitude. |
| `coords.altitude` | Meters or `null` | Altitude above sea level if available. |
| `coords.altitudeAccuracy` | Meters or `null` | Estimated accuracy of altitude. |
| `coords.heading` | Degrees or `null` | Direction of travel, clockwise from true north when available. |
| `coords.speed` | Meters/second or `null` | Speed of movement if available. |
| `position.timestamp` | Milliseconds since Unix epoch | Time when the position was determined. |

### Accuracy is not a GPS guarantee

`accuracy` is an error estimate in meters provided by the positioning source. Smaller values generally indicate a more precise position, but applications should not treat it as an absolute guarantee. Accuracy can vary by indoor/outdoor environment, device, OS permissions, and positioning source.

Example:

```js
function summarizePosition(position) {
  const { latitude, longitude, accuracy } = position.coords;

  return {
    latitude,
    longitude,
    accuracyMeters: Math.round(accuracy),
    measuredAt: new Date(position.timestamp).toISOString()
  };
}
```

Do not round coordinates and claim the user is at a specific street address without using a reverse geocoding service and disclosing how that data is processed.

### Some fields may be null

`altitude`, `altitudeAccuracy`, `heading`, and `speed` may be `null` if the browser cannot determine them. Do not write logic assuming these fields are always numbers.

## 8. Handling Geolocation errors

The error callback receives an object with `code` and `message`. Standard codes:

| Code | Constant | Meaning | Recommended handling |
| --- | --- | --- | --- |
| `1` | `PERMISSION_DENIED` | User or policy disallowed geolocation. | Explain how to enable permission in site settings or provide a fallback. |
| `2` | `POSITION_UNAVAILABLE` | Position could not be determined. | Check location services, signal, or try again later. |
| `3` | `TIMEOUT` | Result was not obtained within the allowed time. | Allow retrying or increase timeout in a controlled way. |

Example:

```js
function handleGeolocationError(error) {
  switch (error.code) {
    case error.PERMISSION_DENIED:
      showMessage(
        'Location permission was not granted. You can enter an address manually.'
      );
      break;

    case error.POSITION_UNAVAILABLE:
      showMessage(
        'The device could not determine its location right now. Please try again later.'
      );
      break;

    case error.TIMEOUT:
      showMessage(
        'The location request timed out. You can try again.'
      );
      break;

    default:
      showMessage('Unable to retrieve location at this time.');
  }
}
```

Do not display the raw `error.message` as user-facing instructions. Messages vary across browsers, contain technical details, and fail to accurately explain the business cause. Use `code` to classify the error and provide friendly messages.

### Permission denied is not always caused by the user clicking Deny

A request may be blocked by Permissions Policy, browser configuration, device management, or embedding environment policy. Do not conclude the user actively clicked deny based solely on error code `1`.

## 9. Continuous tracking with watchPosition()

`watchPosition()` registers to receive updates whenever the browser has a new position. It returns a watch ID so tracking can be stopped with `clearWatch()`.

Example:

```js
let watchId = null;

function startLocationTracking() {
  if (!navigator.geolocation) {
    showMessage('Device does not support geolocation.');
    return;
  }

  if (watchId !== null) return;

  watchId = navigator.geolocation.watchPosition(
    (position) => {
      updateMapMarker({
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        accuracy: position.coords.accuracy
      });
    },
    (error) => {
      handleGeolocationError(error);
      if (error.code === error.PERMISSION_DENIED) {
        stopLocationTracking();
      }
    },
    {
      enableHighAccuracy: true,
      timeout: 15000,
      maximumAge: 5000
    }
  );
}

function stopLocationTracking() {
  if (watchId === null) return;

  navigator.geolocation.clearWatch(watchId);
  watchId = null;
}

window.addEventListener('pagehide', stopLocationTracking);
```

### Track only while the feature actively needs it

`watchPosition()` can continue receiving updates as long as the page remains active. Continuous tracking increases data collection and can affect battery life. Applications need to:

- Start only after the user enables the feature requiring tracking.
- Clearly display that tracking is active and how to stop it.
- Call `clearWatch()` when the user disables the feature, leaves the screen, or no longer needs the data.
- Stop sending coordinates to the server once tracking has stopped.
- Handle errors and permission changes while a watch is active.

Do not use `watchPosition()` to silently track users when they only need a single location result. In that case, `getCurrentPosition()` is more appropriate.

## 10. Permissions Policy and iframes

Geolocation can be restricted using **Permissions Policy**. For a top-level document, the header can allow only the current origin:

```http
Permissions-Policy: geolocation=(self)
```

To block the Geolocation API across the entire document tree governed by the policy:

```http
Permissions-Policy: geolocation=()
```

To allow the current origin and a specific widget origin:

```http
Permissions-Policy: geolocation=(self "https://maps.example.com")
```

The feature name is `geolocation`. This header limits which contexts are allowed to use the feature; it does not grant permission on behalf of the user and does not bypass browser prompts or permissions.

### Delegating to an iframe

A cross-origin iframe must be allowed via the parent page's Permissions Policy and the `allow` attribute on the iframe:

```html
<iframe
  src="https://maps.example.com/embed"
  title="Map"
  allow="geolocation">
</iframe>
```

The parent page must have a policy allowing the iframe's origin. The `allow` attribute cannot expand beyond limits set by an ancestor policy. The document inside the iframe must still satisfy secure context and browser permission decisions.

For example, if the parent page's response is:

```http
Permissions-Policy: geolocation=(self)
```

then the iframe `https://maps.example.com` is not granted permission simply by adding `allow="geolocation"`. That origin must be included in the allowlist if the application truly needs to delegate it.

### Permissions Policy and user permission are two different layers

For Geolocation to work in an iframe, both conditions must align:

1. Permissions Policy allows the frame to use the feature.
2. The browser allows the origin/frame to make the request according to user permission and browser policy.

If either layer blocks it, the page cannot bypass it via JavaScript.

## 11. Privacy and secure design

Location is sensitive data. The browser showing a prompt does not replace the application's responsibility to explain the purpose and handle data responsibly.

### Request permission at the right time

- Clearly state why the feature needs location before calling the API.
- Call it only when the user selects a relevant action, such as "Find stores near me".
- If only a city or region is needed, do not request higher precision than necessary.
- Provide an option to enter an address or pick a location on a map.
- Do not repeat prompts or pressure the user when they deny permission.

### Data minimization

- Fetch a single position if the feature does not require tracking.
- Store coordinates only if truly necessary; consider converting to an approximate area and discarding raw coordinates.
- Do not include coordinates in URLs, analytics events, or unnecessary logs.
- Do not send location to third-party services without explanation and an appropriate basis.
- Define clear retention limits, access controls, and data deletion mechanisms.

### Coordinates are not authentication proof

Location provided by the browser is input data for user experience. Do not use it as the sole proof to:

- Authenticate identity.
- Grant access to accounts or resources.
- Confirm a financial transaction.
- Prove with absolute certainty that the user is physically present at a location.

Positioning sources can be wrong, imprecise, or spoofed in test environments or controlled devices. For security decisions, proper server-side authentication and verification mechanisms are required.

### Avoid unintended display or sharing

Do not print exact coordinates into production console logs, centralized logs, or error messages. If displaying a position on a map, consider zoom level and precision; do not publicly expose markers or movement history to others unless the user has explicitly chosen to share them.

## 12. Hands-on: testing Geolocation on localhost

Practice on a local application controlled by the learner. Use test locations; do not store or send real personal coordinates.

### 12.1. Prepare an HTTPS/localhost page

Create a page with a button that requests location:

```html
<!doctype html>
<html lang="en">
<meta charset="utf-8">
<title>Geolocation permission lab</title>
<h1>Geolocation lab</h1>
<button id="locate">Use current location</button>
<p id="status">Location not requested yet</p>
<script src="/geolocation.js"></script>
</html>
```

In `geolocation.js`:

```js
const statusElement = document.querySelector('#status');
const locateButton = document.querySelector('#locate');

locateButton.addEventListener('click', () => {
  if (!window.isSecureContext || !navigator.geolocation) {
    statusElement.textContent =
      'Geolocation is not available in this environment.';
    return;
  }

  statusElement.textContent = 'Requesting location...';

  navigator.geolocation.getCurrentPosition(
    (position) => {
      statusElement.textContent =
        'Location received with estimated accuracy of ' +
        Math.round(position.coords.accuracy) + ' m.';
      console.log({
        latitude: position.coords.latitude,
        longitude: position.coords.longitude,
        accuracy: position.coords.accuracy
      });
    },
    (error) => {
      statusElement.textContent =
        'Unable to obtain location (code ' + error.code + ').';
    },
    {
      enableHighAccuracy: false,
      timeout: 10000,
      maximumAge: 30000
    }
  );
});
```

Open the page over `http://localhost:<port>` or valid HTTPS. Click the button and observe the browser prompt. Tying the request to a clear action helps users understand why the application is asking for permission.

### 12.2. Test the three permission states

In the browser's site settings, test:

1. **Ask/Prompt:** clear the previous decision or reset permissions; click the button and choose Allow.
2. **Granted:** reload the page, call the API again, and observe that a new prompt does not necessarily appear.
3. **Denied:** set the permission to Block, call the API, and observe the error callback with code `PERMISSION_DENIED`.

Setting names and locations vary by browser. You may need to reload the page after changing permissions.

### 12.3. Check the Permissions API

Run in the Console:

```js
const permission = await navigator.permissions.query({
  name: 'geolocation'
});
console.log(permission.state);
```

Observe `prompt`, `granted`, or `denied`. Confirm that querying does not open a prompt or return coordinates.

### 12.4. Test timeout and cache

Try a short `timeout` and `maximumAge: 0`, then compare with a larger `maximumAge`. Results depend on the device and browser cache; the goal is to observe wait times and the ability to use a recent position, not to assume every attempt produces identical results.

### 12.5. Test watchPosition and stopping tracking

Create Start and Stop buttons. Start watching, observe callbacks when the device provides updates, then call `clearWatch()` and confirm no further updates arrive from that watch. If testing on a mobile device, move within a safe environment and use only dummy data for the lab.

### 12.6. Test Permissions Policy in an iframe

Create a parent and an iframe on different local origins. On the parent's response, try:

```http
Permissions-Policy: geolocation=()
```

Then allowlist the iframe origin and add:

```html
<iframe
  src="https://maps.example.test/embed"
  allow="geolocation">
</iframe>
```

Observe the Console and frame callbacks. Replace the example host with the actual lab origin; verify both the parent header and the `allow` attribute. Adding `allow` alone cannot bypass a blocking policy from the parent.

### 12.7. Evidence to record

| Evidence | What to verify |
| --- | --- |
| Secure context | The page runs in a secure context and the API is available. |
| Permission prompt | The browser prompts for permission when the feature is invoked in the right state. |
| Permission states | `prompt`/`granted`/`denied` can be observed via the Permissions API if supported by the browser. |
| Success callback | Valid coordinates, `accuracy`, and `timestamp` are received. |
| Error callback | Distinguishes `denied`, `unavailable`, and `timeout`. |
| Watch lifecycle | Can start, receive updates, and stop via `clearWatch`. |
| Permissions Policy | Header and iframe `allow` determine whether the frame can use the feature. |

## 13. Common issues

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `navigator.geolocation` missing | Not a secure context or unsupported browser | Check `isSecureContext` and feature detection. |
| No prompt shown | Permission already remembered, browser blocked, policy disallows, or different browser UX | Check site settings, Permissions API, and Console. |
| `PERMISSION_DENIED` | User denied, policy blocked, or device administration restricted | Check Permissions Policy and site settings; provide fallback. |
| `POSITION_UNAVAILABLE` | OS/location service has no result | Check location services, signal, and retry. |
| `TIMEOUT` | Location source responded slowly or timeout too short | Adjust timeout reasonably and allow retry. |
| Stale coordinates | `maximumAge` allows using old cache | Lower `maximumAge` if the feature needs a fresh position. |
| Battery drain | Unnecessary high accuracy or continuous watch | Switch to single lookup, disable high accuracy, and call `clearWatch`. |
| Iframe cannot locate | Parent policy did not delegate or missing `allow` | Check parent header, `allow` attribute, and browser permission. |
| Query reports `denied` | Browser reports permission denied or blocked by policy | Do not guess the cause from state alone; check Console and policy. |

## 14. Production checklist

| Item | Review question | Expected outcome |
| --- | --- | --- |
| Purpose | Does the user understand why the feature needs location? | Brief explanation right before the permission action. |
| Timing | Is permission requested immediately on page load? | Requested only when the user uses the relevant feature. |
| Secure context | Does the page have valid HTTPS? | API runs in a secure context. |
| Feature detection | Are unsupported browsers handled? | Fallback to entering address or selecting region. |
| Permission state | Are `prompt`, `granted`, and `denied` distinguished? | Permissions API is used only as an optional signal. |
| Error handling | Are all three standard error codes handled? | Friendly messages and clear next steps. |
| Accuracy | Is higher precision requested than necessary? | Choose `enableHighAccuracy` and `maximumAge` per use case. |
| Watch lifecycle | Is watch stopped when no longer needed? | `clearWatch` is called when disabling feature or leaving flow. |
| Permissions Policy | Are frames allowed to use geolocation restricted? | Narrow allowlist; iframes delegated intentionally. |
| Data minimization | Are exact coordinates stored/sent unnecessarily? | Process only required fields and retention period. |
| Authorization | Are coordinates used as sole authentication proof? | No; security decisions are verified server-side. |
| Logging | Are coordinates written to logs/analytics? | Do not log exact location without a clear need. |
| Revocation | Is permission revocation handled? | Stop tracking and switch to fallback. |

## 15. Self-check questions

1. Where does the Geolocation API obtain location from, and why is the result not necessarily GPS?
2. Why does the Geolocation API require a secure context?
3. How do the three states `prompt`, `granted`, and `denied` differ?
4. Does a Permissions API `query` open a prompt or retrieve coordinates on its own?
5. How do `getCurrentPosition()` and `watchPosition()` differ in usage lifecycle?
6. How do `enableHighAccuracy`, `timeout`, and `maximumAge` affect a request?
7. What does `accuracy` mean, and why is it not an absolute position guarantee?
8. What are the three standard error codes of the Geolocation API, and how should they be handled?
9. Why does a cross-origin iframe need to be allowed by both Permissions Policy and the `allow` attribute?
10. Why should browser coordinates never be used as the sole proof for authentication or authorization?

**Completion criteria:** learners can verify secure context and Geolocation permission conditions, obtain a single position or perform controlled tracking, explain coordinate fields and error codes, configure Permissions Policy for iframes, and design a transparent permission request flow with data minimization, fallbacks, and mechanisms to stop tracking.
