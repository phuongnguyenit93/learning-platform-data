# Permission review

## Lesson objectives

After this lesson, you will be able to:

- Inventory permissions used by browser applications, websites, iframes, extensions, and backends.
- Distinguish user-granted browser API permissions from application authorization and server-side resource access control.
- Review camera, microphone, geolocation, notifications, clipboard, sensor, and other sensitive API permissions.
- Audit `Permissions-Policy`, iframe-delegated permissions, and browser extension host permission scopes.
- Verify that cookies, credentials, CORS, and CSP are not mistaken for business-level authorization mechanisms.
- Design just-in-time permission requests, revocation, denial handling, and permission reduction when features no longer need them.
- Perform periodic permission reviews, record evidence, and detect overly broad permissions.

## 1. What is a permission review?

A permission review is the systematic audit of permissions held by an application and its related components. In a browser environment, permissions may be granted by the user via browser prompts, restricted via response headers, declared in an extension manifest, or decided by the backend through roles and scopes.

An application might request the camera to scan codes, the microphone for voice calls, geolocation to display nearby places, notifications for calendar reminders, or clipboard access to support copy actions. If permissions are granted too broadly, retained too long, or no longer needed, risk increases when the site suffers XSS, a dependency is compromised, an extension has a bug, or an account is taken over.

A permission review must answer:

- Which feature needs the permission and why?
- Which origin, frame, extension, or principal receives the permission?
- Is the permission requested right when the user needs the feature?
- If the user denies or revokes permission, does the application degrade safely?
- Are permissions bounded by time, resources, actions, and data?
- Who owns the permission, re-audits it, and revokes it when no longer needed?
- What evidence proves the permission is enforced as designed?

Permission review is not merely checking a list of prompts that appeared. It is part of security operations: inventorying, approval, monitoring, periodic review, change management, and permission revocation.

## 2. Distinguishing permission layers in browser security

Many mechanisms share names or appearances resembling "permission" yet answer different questions.

| Layer | Who decides? | Question answered | Examples |
| --- | --- | --- | --- |
| Browser permission | User and browser, sometimes alongside organizational/OS policies. | May an origin or document use a device/browser capability? | Camera, microphone, geolocation, notifications. |
| Permissions Policy | Parent document server and frame embedding policy. | Which document/frame is allowed to use certain browser features? | `camera=()`, `geolocation=(self)`. |
| Application authorization | Backend and identity/access management systems. | Is the authenticated user allowed to perform this action on this resource? | View profile, export report, administer tenant. |
| OAuth/OIDC scope | Authorization server and resource server. | Which APIs or scopes may a client/token call? | `profile:read`, `files:download`. |
| Extension host permission | User, browser, and extension manifest/permission flow. | Which hosts may an extension inject content scripts into or access? | `https://portal.example.com/*`, `activeTab`. |
| Cookie policy | Server sets attributes; browser applies cookie/privacy rules. | May cookies be stored, sent, or read in the current context? | `Secure`, `HttpOnly`, `SameSite`, `Partitioned`. |
| CORS | Server declares; browser enforces when JavaScript reads cross-origin responses. | Which origins may read the response from JavaScript? | `Access-Control-Allow-Origin`. |
| CSP | Server sets policy; browser enforces. | Which resource types or scripts may the page load/run? | `script-src`, `frame-ancestors`. |

These layers complement one another. A user granting camera permission does not mean the account is authorized to access every call. CORS allowing an origin to read a response does not mean that origin is authenticated. Sending a cookie does not mean the backend must accept the request. CSP permitting a script to run does not mean that script is authorized to read every server resource.

A sound review process always identifies the exact permission layer under review before drawing conclusions.

## 3. Building a permission inventory

You cannot review permissions without knowing where they are used. Build an inventory by feature, principal, origin, and owner.

A record should include:

| Field | Information to record |
| --- | --- |
| Permission/capability | Name of the permission or API required. |
| Feature | Business feature using the permission. |
| Principal | User, role, service account, extension, or frame granted the permission. |
| Origin/host | Website, API, or host where the permission applies. |
| Scope | Permitted resources, methods, actions, data, or frames. |
| Justification | Business rationale and impact if not granted. |
| Grant mechanism | Browser prompt, manifest, policy header, role, OAuth scope, or org config. |
| Lifetime | One-time, session, until revoked, or token expiration. |
| Owner | Technically/business-accountable team. |
| Evidence | Tests, manifests, response headers, logs, or configs proving enforcement. |
| Review date | Last review date and next scheduled review date. |
| Revocation path | How to revoke the permission and verify post-revocation. |

Example condensed inventory:

| Feature | Permission | Scope | Justification | Review |
| --- | --- | --- | --- | --- |
| Video call | Camera, microphone | App origin; only when user starts a call | Capture video/audio for an ongoing call | Every release modifying media flow and per operational cycle |
| Map | Geolocation | Location search screen only | Suggest places near the user | Whenever provider or location API changes |
| Calendar reminders | Notifications | App origin | Display subscribed schedule reminders | Whenever notification flow changes |
| Report sharing | Clipboard write | After user clicks copy | Copy share link or reference code | Whenever export/share feature changes |
| Portal support extension | Host permission | Specific portal routes | Highlight links and display support tools | Whenever hosts or extension APIs are added |
| Tenant administration | Backend role/scope | Assigned tenant | Manage users within the tenant | Whenever roles, staff, or tenant structure changes |

The inventory must reflect actual permissions in production. Source code may declare a permission for a retired feature; conversely, dependencies or extensions may request new permissions unrecorded by the feature owner.

## 4. Browser Permissions API

Browsers expose APIs requesting user or device capabilities. Common examples include:

- Geolocation: retrieve device location.
- Camera and microphone: access media devices via `getUserMedia()`.
- Notifications: display origin notifications.
- Clipboard: read or write clipboard contents under browser conditions.
- MIDI, Bluetooth, USB, Serial, HID, and certain sensors: access specialized devices or capabilities.

Not every API uses the same prompt, lifetime, or query mechanism. `Permissions API` support also differs across browsers and permission descriptors.

### 4.1. `granted`, `prompt`, and `denied` states

`navigator.permissions.query()` can return a `PermissionStatus` with state:

| State | General meaning | How the app should handle it |
| --- | --- | --- |
| `granted` | The browser currently permits the capability per policy and permission state. | Use only when the user actually triggers the feature; still handle errors if the capability is unavailable. |
| `prompt` | No explicit allow/deny decision exists yet, or the browser may prompt the user. | Explain the need first, then call the API at the right moment; never prompt on initial page load. |
| `denied` | Permission was denied by the user, browser, policy, or administrative control. | Provide appropriate guidance and fallbacks; do not re-prompt repeatedly or attempt workarounds. |

Example querying geolocation:

```js
async function getGeolocationPermissionState() {
  if (!navigator.permissions?.query) {
    return "unsupported";
  }

  try {
    const status = await navigator.permissions.query({ name: "geolocation" });
    return status.state;
  } catch {
    // Permission descriptor may not be supported by the browser.
    return "unsupported";
  }
}
```

Querying a permission does not trigger a prompt itself and does not guarantee the API will succeed. The browser might return `granted` while the device has no camera, no device is connected, or the OS denies access. Conversely, some APIs do not support a corresponding descriptor even though the main API can still be called under its own rules.

### 4.2. Watching permission changes

`PermissionStatus` can emit a `change` event when the permission state changes:

```js
async function watchGeolocationPermission() {
  if (!navigator.permissions?.query) return null;

  try {
    const status = await navigator.permissions.query({ name: "geolocation" });
    const update = () => {
      document.dispatchEvent(new CustomEvent("app:location-permission-change", {
        detail: { state: status.state }
      }));
    };

    status.addEventListener("change", update);
    update();

    return () => status.removeEventListener("change", update);
  } catch {
    return null;
  }
}
```

This example uses an internal custom event to update the UI. If a page contains untrusted scripts or XSS, events/DOM are not confidential channels; do not put tokens or sensitive data in `detail`. Clean up listeners when the component or feature unmounts.

### 4.3. Permission does not equal availability

Applications must handle these cases separately:

- The API does not exist in the current browser.
- The permission descriptor is unsupported.
- Permission is in `prompt` or `denied` state.
- The user granted permission, but no device exists or another application holds it.
- OS-level privacy settings block the device.
- The page is not in a secure context.
- Permissions Policy blocks the document or iframe.
- The browser changes or revokes permission while the feature is running.

Never display "camera enabled" based solely on `permissions.query()`. Verify the actual result of `getUserMedia()` and track states.

## 5. Requesting permissions at the right moment

Prompts should appear when users clearly understand the action and benefit. Requesting permissions immediately on page open, before explaining, or before the user engages with the feature erodes trust and increases denial rates.

An appropriate flow:

1. The user clicks "Start video call".
2. The UI explains why camera and microphone access is needed to transmit video/audio.
3. The application checks API support and calls `getUserMedia()`.
4. If the browser displays a prompt, the user decides freely.
5. If granted, the application indicates active device status and provides a mute/disable control.
6. If denied, the application allows continuing in audio-only mode or offers guidance to open site settings.

Do not:

- Request camera/microphone when the user merely opens an informational landing page.
- Repeatedly invoke the API to force prompts after user denial.
- Obscure context or pressure users into granting permissions.
- Misrepresent purpose, such as requesting geolocation for an unrelated reason.
- Treat clicking "Allow" as consent for unrelated downstream data processing.

Browser permissions only authorize capability access under browser policy. Recording, transmitting, storing, or sharing captured data must still comply with application purpose, authorization, and data policies.

## 6. Reviewing common sensitive permissions

### 6.1. Camera and microphone

Audit:

- Requested only when the user initiates a media-requiring feature.
- Page runs over HTTPS or a valid secure context.
- `Permissions-Policy` permits only necessary origins/frames.
- Camera/microphone are not automatically re-enabled after navigation without explicit user action and valid basis.
- Stop `MediaStreamTrack` when the user finishes or leaves the feature.
- Do not keep live streams running in the background unnecessarily.
- Do not record or upload media outside stated purposes.
- Account for OS and browser permissions changing mid-session.

Example stopping media:

```js
function stopMediaStream(stream) {
  for (const track of stream?.getTracks?.() ?? []) {
    track.stop();
  }
}
```

Tests must verify that camera/microphone are stopped upon call end, logout, or component unmount. Stopping tracks releases hardware usage for that stream; it does not delete already-uploaded recordings or revoke granted browser permissions.

### 6.2. Geolocation

Audit:

- Request location only when the user triggers a location-dependent feature.
- Choose `enableHighAccuracy`, `timeout`, and `maximumAge` based on need; do not default to high accuracy.
- Fetch location once if continuous tracking is unnecessary.
- When using `watchPosition()`, always call `clearWatch()` when no longer needed.
- Do not store precise coordinates or send them to analytics without a clear purpose.
- Provide manual address entry when users deny permission.

Example managing a location watch:

```js
let watchId;

function startLocationWatch(onPosition, onError) {
  if (!navigator.geolocation) {
    onError(new Error("Geolocation is unavailable"));
    return null;
  }

  watchId = navigator.geolocation.watchPosition(onPosition, onError, {
    enableHighAccuracy: false,
    maximumAge: 30_000,
    timeout: 10_000
  });
  return watchId;
}

function stopLocationWatch() {
  if (watchId !== undefined) {
    navigator.geolocation.clearWatch(watchId);
    watchId = undefined;
  }
}
```

### 6.3. Notifications and Push

Notifications allow an origin to display notifications via browser/OS mechanisms. Push may require a service worker and a subscription with a push service.

Audit:

- Prompt only after the user enables reminders or notification features.
- Do not request permission solely to send ads or unexpected engagement messages.
- Handle `default`, `granted`, and `denied` states of the Notifications API.
- Provide an in-app mute/disable option and unsubscribe when the user turns off the feature.
- Do not include sensitive data on lock screens or notification previews.
- Do not treat `Notification.permission === "granted"` as guaranteeing notifications will always render; the OS/browser may suppress or delay them.

When unsubscribing from Push, check both client and backend state. Delete the subscription from the database and retire the old endpoint as designed; never keep sending data to an unused push endpoint.

### 6.4. Clipboard

Clipboard read/write can expose user data from outside the page. Audit:

- Read clipboard only upon explicit user action and when permitted by the browser.
- Write only the exact content the user asked to copy.
- Never automatically read the clipboard on page load or poll clipboard changes.
- Never copy tokens, passwords, or sensitive data to the clipboard unless required by the feature with appropriate warnings.
- Check secure context, permission/user activation, and browser support.

Do not assume `navigator.permissions.query({ name: "clipboard-read" })` works uniformly across all browsers. The Clipboard API may rely on user activation or dedicated rules even when the Permissions API lacks a corresponding descriptor.

### 6.5. Bluetooth, USB, Serial, HID, and sensors

Device APIs can grant access to a specific device or session, typically via a browser-controlled picker. Audit:

- Open pickers only after clear, intentional user interaction.
- Select only required devices and services/characteristics.
- Do not scan or connect to devices in bulk unnecessarily.
- Handle disconnection, device removal, and permission revocation.
- Do not exfiltrate device data to servers beyond stated purposes.
- Check secure context, browser support, and enterprise policies.

Do not treat permission for one device as permission to access all devices of that type. Verify the permitted device list and connection state in target browsers.

## 7. Permissions Policy and iframe permissions

Permissions Policy allows a website to restrict which browser features documents and frames may use. This is a document-level restriction, distinct from user-granted prompts.

Example response header:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(self), payment=()
```

In this example:

- `camera=()` and `microphone=()` disable those features in the document/frames under policy.
- `geolocation=(self)` permits only the same-origin context per the allowlist.
- `payment=()` disables the Payment API if unused by the application.

Configure only features supported by browsers and verify current syntax for each feature. Never copy a long allowlist from another project without understanding its effects.

### 7.1. Selective delegation to iframes

A parent document can restrict features in its header and use the `allow` attribute to delegate specific features to necessary iframes.

Example:

```http
Permissions-Policy: camera=(), microphone=(), geolocation=(self "https://maps.example.test")
```

```html
<iframe
  src="https://maps.example.test/embed"
  title="Map"
  allow="geolocation">
</iframe>
```

The parent document header must permit the delegated origin; the iframe's `allow` attribute further scopes features for that frame. Browsers also apply user permissions and other conditions. `allow` cannot expand permissions beyond an ancestor's policy.

Review each iframe:

- Which origin owns the frame?
- Which features does the frame need and for which actions?
- Can features be removed from `allow`?
- Does the frame redirect to another origin?
- Do dynamic or third-party scripts create frames outside the inventory?
- Does the frame have an appropriate `sandbox` without excessive privileges?

Never apply `allow="camera; microphone; geolocation; ..."` to every iframe when a widget only displays content. If an iframe does not need camera, microphone, geolocation, or payment, do not delegate those features.

### 7.2. Permissions Policy and sandboxed iframes

`Permissions-Policy` controls browser features; the `sandbox` attribute restricts iframe capabilities such as scripts, forms, popups, and origin behavior. Both mechanisms serve distinct purposes and can be combined.

Example for an untrusted content iframe:

```html
<iframe
  src="https://usercontent.example.test/preview"
  sandbox
  referrerpolicy="no-referrer"
  title="Content preview">
</iframe>
```

Do not add `allow-scripts`, `allow-same-origin`, `allow-forms`, or `allow-popups` unless required by functionality. Combining `allow-scripts` and `allow-same-origin` on an iframe sharing the parent's origin can undermine the sandbox purpose. Test required behaviors rather than merely asserting attribute presence.

## 8. Permissions Policy does not replace CORS, CSP, or authorization

Browser policies may coexist, yet enforce different boundaries:

| Mechanism | Boundary | Does not solve |
| --- | --- | --- |
| Permissions Policy | Which browser features a document/frame may use. | Access rights to business APIs or backend data. |
| CSP | Resource/script sources and certain document behaviors. | User permissions on server-side resources. |
| CORS | Which JavaScript origins may read cross-origin responses. | Blocking all cross-site requests or replacing CSRF protection. |
| SOP | Read access across browsing contexts/origins. | Business authorization and request side effects. |
| Cookie attributes | When cookies are stored/sent/read. | Verifying principal permissions on the backend. |
| Backend authorization | What a principal may do on which resource. | Browser access to camera, clipboard, or devices. |

For example, if an API returns `Access-Control-Allow-Origin: https://partner.example`, partner JavaScript can read the response under CORS. That does not mean the partner is authorized to read every account. The backend must still validate tokens/sessions and check scopes/tenants for each resource.

Similarly, if a browser grants geolocation to an origin, the server must not assume the user consented to long-term coordinate storage or partner sharing. Consent and data processing purposes are separate decisions.

## 9. Reviewing browser extension permissions

Extensions can hold broader privileges than ordinary websites because they receive dedicated APIs. Review manifests and actual permissions after installation/updates.

Items to audit:

- `permissions`: which extension APIs are requested, e.g., `storage`, `scripting`, `tabs`, or `downloads`.
- `host_permissions`: which hosts the extension can access via host-gated APIs.
- `content_scripts.matches`: which websites receive content scripts.
- `optional_permissions` and `optional_host_permissions`: permissions requested only when the user activates a feature.
- `activeTab`: can permanent host permissions be replaced with temporary user-invoked access?
- `web_accessible_resources`: which resources can websites load; do they contain internal data?
- Message handlers: which privileged actions can content scripts/pages request from the service worker?
- Extension updates: were new permissions added and are users notified per browser mechanisms?

Do not grant `<all_urls>` or `cookies`, `webRequest`, `debugger`, or `nativeMessaging` if features do not require them. Every permission should have an owner, justification, and tests proving actual scope.

### 9.1. Optional permissions and just-in-time grants

If an extension only needs access to a page after the user clicks a button, consider `activeTab` or optional host permissions. When requesting new permissions, explain which host/API will be accessed and which feature needs it.

Service workers must still validate `sender.id`, URL, tab/frame, and message schemas. Having host permissions does not mean every message from a content script should be permitted to call every extension API.

## 10. Backend roles, OAuth scopes, and service permissions

A browser security permission review must also cross-check backend permissions because browsers typically hold cookies or tokens representing a principal.

Audit:

- Do roles match job functions and tenants?
- Are OAuth scopes minimized to required APIs/resources?
- Do access tokens carry the right audience for the resource server?
- Do refresh tokens have appropriate rotation, expiration, and revocation paths?
- Do APIs enforce object-level authorization rather than checking only broad roles?
- Do service accounts and API keys have clear owners, expirations, and network/resource scopes?
- When users are removed, change teams, or switch tenants, are old permissions revoked?

For example, browser permission to read the clipboard does not mean the user is authorized to export every profile. The export endpoint must check roles, scopes, tenants, and per-resource permissions. Never trust `userId`, `tenantId`, role, or scope values sent by JavaScript in the request body.

## 11. Permission revocation and handling user denial

Applications cannot override user choices in the browser. Browsers expose site settings UIs for users to modify permissions; OS permissions may be managed separately. Not every API provides a JavaScript method to revoke grants.

When permission is denied:

- Stop the action requiring that capability.
- Explain which feature is affected and provide a fallback.
- Do not loop prompts endlessly or switch APIs to bypass the decision.
- Allow the user to continue using features that do not require the permission.
- Guide users to open site settings only when they want to re-enable it.

When the user disables a feature or logs out:

- Stop media streams with `track.stop()`.
- Stop geolocation watches with `clearWatch()`.
- Cancel Push subscriptions if the user disables push as designed.
- Clean up stored state and data per retention policy.
- Revoke server-side sessions/tokens on logout or access revocation.
- Remove extension permissions through the browser UI or appropriate administrative controls if the permission belongs to an extension.

Do not rely on `navigator.permissions.revoke()` as a universal solution; API support has changed and is not uniformly available across modern browsers. For many permissions, users must revoke via browser/OS settings UIs. Applications must detect state changes and handle them safely.

## 12. Permission reviews across the operational lifecycle

Permission reviews should occur periodically and whenever changes alter the attack surface.

Triggers requiring review:

- Before releases adding browser APIs, iframes, extension permissions, or third-party integrations.
- When adding origins, subdomains, CDNs, analytics SDKs, or vendor scripts.
- When changing roles, OAuth scopes, service accounts, or API authorization.
- When modifying login, SSO, cookie, token, or session flows.
- When browsers change privacy policies or deprecate an API.
- Following incidents, XSS, dependency compromise, or suspected permission abuse.
- When staff, vendors, tenants, or service owners change.
- On the organization's scheduled periodic review cadence.

### 12.1. Review workflow

1. **Collect:** gather permission inventories from manifests, code, response headers, IAM, OAuth providers, and deployment configs.
2. **Reconcile:** compare declared permissions against actually used APIs/features and telemetry.
3. **Assess:** evaluate scope, data access, lifetime, abuse potential, and impact if compromised.
4. **Confirm owners:** require owning teams to provide business justification and approvers.
5. **Narrow:** remove excess permissions and restrict origins, frames, scopes, roles, methods, or durations.
6. **Test:** verify legitimate permissions still work and out-of-scope actions are denied.
7. **Deploy:** roll out changes through controlled release/configuration workflows.
8. **Monitor:** watch for errors, newly appearing permissions, denied requests, and anomalous behavior.
9. **Document:** store results, exceptions, owners, and next review dates.

Do not delete a permission solely because no requests appeared over a short window. Check rare flows, fallbacks, feature flags, and legal/business requirements before revoking.

### 12.2. Handling exceptions

Broad permissions are occasionally needed for specialized features. Exceptions require:

- Specific rationale and exact scope.
- Approver and accountable owner.
- Compensating controls.
- Expiration or review date.
- Revocation conditions once the feature/vendor is retired.
- Tests proving the permission is only used in the approved context.

Never allow exceptions to become permanent ownerless permissions.

## 13. Logging, monitoring, and abuse detection

Applications should log permission-related events at the minimal necessary level:

- Feature initiates a permission request and grant/deny outcome if exposed by browser/API.
- User enables/disables features using camera, microphone, location, or notifications.
- Backend authorization denials, scope mismatches, or tenant boundary violations.
- Extension permission changes or newly introduced hosts per release.
- CSP/Permissions Policy violations where appropriate reporting exists.
- Push subscription creation, rotation, cancellation, or errors.
- Service account/API key permission grants, changes, or revocations.

Never log precise coordinates, clipboard contents, audio/video, tokens, cookies, or sensitive payloads merely to prove permission usage. Usually only event codes, permission names, normalized origins, features, outcomes, and correlation IDs are needed.

### 13.1. Operational metrics

Track:

- Aggregate grant/deny rates by feature and browser family.
- Permissions requested where the feature goes unused after grant.
- New iframes or hosts appearing in the inventory.
- API denial rates from authorization/scope mismatches.
- Extension permission changes per release.
- Overdue or ownerless tokens/service accounts.
- Time from revocation request to verified revocation.

Never use grant/deny metrics to pressure users or automatically re-prompt. Permission data can reveal device traits and user behavior; apply appropriate aggregation, access controls, and retention.

## 14. Testing permission reviews

Testing must cover granted, denied, unsupported, and mid-session revoked states.

| Scenario | How to test | Expected outcome |
| --- | --- | --- |
| Permission not yet prompted | Open feature for the first time with no prior grant. | App explains need and calls API only after appropriate user action. |
| Permission granted | Grant permission in browser test context or site settings. | Feature works properly and uses capability only while needed. |
| Permission denied | Deny in browser or use denied state fixture. | App shows fallback without re-prompting or crashing. |
| Permission revoked | Revoke from site settings while app is open. | App detects error/change, stops feature, and updates UI. |
| API unsupported | Run on browser lacking API/descriptor. | App falls back safely; never treats unsupported as granted. |
| OS/device denied | Browser reports error when hardware is unavailable. | App handles error distinctly from permission denied. |
| Un-delegated iframe | Embed widget under policy blocking camera/geolocation. | Feature is blocked in frame even if user granted elsewhere. |
| Delegated iframe | Header and `allow` restrict to exact origin. | Only designated frame can request feature per browser policy. |
| Extension host scope | Open pages inside and outside match patterns. | Content scripts execute only on granted hosts. |
| Backend role | User lacking role calls endpoint directly. | Server denies even if browser UI shows button or cookie is valid. |
| OAuth scope | Token lacking scope calls scope-gated API. | Resource server returns authorization error; does not rely on CORS. |
| Logout/revoke | Log out then replay API call with old session. | Server rejects; browser state and feature streams are cleaned up. |

### 14.1. Testing browser permissions with Playwright

Playwright can grant certain permissions to a browser context to test the allowed branch. Supported permissions vary by browser engine.

```ts
import { test, expect } from "@playwright/test";

test("location feature works when geolocation is granted", async ({ browser }) => {
  const context = await browser.newContext({
    permissions: ["geolocation"],
    geolocation: { latitude: 10.7769, longitude: 106.7009 }
  });

  const page = await context.newPage();
  await page.goto("https://app.example.test/location");
  await page.getByRole("button", { name: "Use my location" }).click();

  await expect(page.getByTestId("location-status")).toHaveText("Location available");
  await context.close();
});
```

These coordinates are a synthetic fixture. Never use a tester's real location. This test verifies the grant branch; it does not prove prompt UI or denial behavior. Use unit tests for the denied branch, and manual/cross-browser tests when real prompts or site settings must be verified.

### 14.2. Testing Permissions Policy

Create an iframe fixture calling the feature API under test. Configure the parent response header to block the feature, then verify the frame cannot use the API. Run the corresponding test in a browser supporting that feature.

Example test server configuration:

```http
Permissions-Policy: geolocation=()
```

For permitted iframes, configure the allowlist for the specific origin and the corresponding `allow` attribute. Negative tests must confirm frames outside the allowlist remain blocked. Do not assert only header strings; verify API outcomes and UI states.

### 14.3. Testing backend authorization

Call APIs directly with a test client using:

- A user lacking the role.
- A token lacking the scope.
- A user from another tenant.
- A revoked session.
- A valid resource ID not belonging to the principal.

The server must reject all of them. These are integration/API tests; browser permissions cannot substitute for these checks.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Requesting every permission on page load | Users are prompted before understanding the need and often deny. | Request upon explicit user action for the specific feature. |
| Assuming `granted` guarantees the API always works | OS, hardware, policy, or runtime state can still block access. | Handle real API errors and unavailable hardware. |
| Treating CORS as authorization | Allowed origins may be overly broad; APIs still need authz. | Verify identity, roles, scopes, and resources server-side. |
| Assuming `Permissions-Policy` grants user permission | Header only restricts features; it does not replace browser prompts. | Check policy, user grants, and API results. |
| Delegating every feature to every iframe | Third-party frames gain unnecessary capabilities. | Allowlist frame origins and minimal features. |
| Not stopping media/geolocation on completion | Hardware stays active or location polling continues. | Call `track.stop()` and `clearWatch()` on completion. |
| Not handling permission revocation | UI assumes the feature is still active. | Monitor changes where supported and handle runtime errors. |
| Treating `HttpOnly` as API access control | Scripts can still issue requests carrying cookies. | Protect CSRF, authorization, and XSS independently. |
| Granting overly broad extension host permissions | Extension can read or act across unnecessary websites. | Use narrow hosts, optional permissions, or `activeTab`. |
| Not reviewing OAuth/service scopes | Services or clients retain long-lived excess privileges. | Inventory owners, minimize scopes, set expiries, and revoke. |
| Lacking fallbacks when users deny | Feature breaks or app pressures users to grant permission. | Design degraded modes and manual input where appropriate. |
| Logging data captured from permissions | Exposes location, clipboard, media, or sensitive identifiers. | Log minimal event metadata, never raw payloads. |

## 16. Periodic permission review checklist

### Browser APIs and user grants

- [ ] Every browser permission has a feature owner and business rationale.
- [ ] Permissions are requested only when the user triggers the feature needing them.
- [ ] Application handles `granted`, `prompt`, `denied`, and `unsupported`.
- [ ] Fallbacks exist when users deny or revoke permissions.
- [ ] Camera/microphone streams and geolocation watches are stopped promptly.
- [ ] Captured data is neither stored nor transmitted outside defined purposes.

### Documents, iframes, and extensions

- [ ] `Permissions-Policy` is configured according to actually used features.
- [ ] Iframes receive only delegated features with explicit origin allowlists.
- [ ] Untrusted iframes have appropriate `sandbox` attributes.
- [ ] Extension `permissions`, `host_permissions`, and `matches` are minimized.
- [ ] Optional permissions/`activeTab` are used where appropriate.
- [ ] Message handlers validate senders, frames, schemas, and actions.

### Backend and credentials

- [ ] Roles, OAuth scopes, audiences, and tenant permissions have owners.
- [ ] APIs enforce server-side authorization per resource/action.
- [ ] Cookies have proper attributes and sessions have revocation paths.
- [ ] CORS does not grant origins broader than needed and is never treated as authorization.
- [ ] Tokens/service accounts/API keys have expiration, rotation, and revocation processes.

### Operations and evidence

- [ ] Inventory records review dates, owners, and evidence.
- [ ] New permissions are reviewed before releases or vendor integrations.
- [ ] Exceptions specify approver, rationale, compensating controls, and expiration/review date.
- [ ] Monitoring never logs tokens, cookies, coordinates, clipboard contents, or media payloads.
- [ ] Tests for grant, deny, revoke, unsupported, and cross-browser behavior have run.
- [ ] Post-revocation verification and related data cleanup are confirmed.

## 17. Hands-on exercise

Conduct a permission review on a staging app featuring a map, video calls, notifications, a third-party map iframe, and a portal support extension. Use test accounts and synthetic data.

1. Inventory browser, iframe, extension, cookie, and backend role/scope permissions.
2. Identify feature owner, origin, scope, lifetime, and justification for each permission.
3. Verify the app requests geolocation only when the user clicks "Use my location".
4. Verify camera/microphone turn on only when a call starts and tracks are stopped when it ends.
5. Configure `Permissions-Policy` to block unused features and delegate geolocation only to the approved map iframe.
6. Test permission denied, unsupported, and revoked states; confirm the application provides fallbacks.
7. Review the extension manifest, narrow host permissions, and audit message handlers.
8. Call APIs with a user lacking the role or a token lacking the scope; confirm the server denies access.
9. Check cookies, CORS, and CSP to ensure none are used in place of authorization.
10. Verify logs/telemetry contain no coordinates, clipboard data, media payloads, tokens, or cookies.
11. Document excess permissions, propose narrowing, assign owner, approver, and next review date.
12. Run regression tests for grant, deny, revoke, and target browsers.

The exercise is complete when every permission has a purpose, owner, scope, and revocation path; the browser grants capabilities only to necessary documents/frames; the backend enforces authorization independently; and the application handles user denial or revocation safely.
