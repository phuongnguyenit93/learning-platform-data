# Notifications: requesting permission and displaying notifications safely in the browser

## 1. What is the Notifications API?

The **Notifications API** allows a website to ask the browser to display notifications outside the page's content area, typically in the operating system's notification center or the browser's notification UI. Applications can use notifications to alert users about new messages, order statuses, calendar reminders, or updates the user has actively subscribed to.

Example of a page displaying a notification:

~~~js
const notification = new Notification("New message", {
  body: "You have just received a message.",
  icon: "/icons/notification.png"
});
~~~

This snippet works only when the browser supports the Notifications API, the page runs in a secure context, and the origin has been granted notification permission by the user. An application must not turn on notifications unilaterally just because the user opened the page.

Notification permission is a **permission managed by the browser and the user**. A website can query its state, request permission during an appropriate interaction, and react to the result. Users can deny, revoke permission, or block notifications in browser or operating system settings.

This lesson belongs to the **Permissions** chapter of the **SECURITY_APPLICATION_SECURITY_BROWSER_SECURITY** module. The module analyzes security boundaries between the browser, origin, cookies, and web applications; and practices Same-Origin Policy, CORS, XSS, CSRF, clickjacking, CSP, Trusted Types, and security headers. This lesson focuses on notification permissions, the permission request lifecycle, foreground/service worker notifications, the Push API, and privacy risks.

### Learning objectives

After this lesson, learners can:

1. Explain the Notifications API and the role of permissions.
2. Distinguish `Notification.permission` states from Permissions API states.
3. Request permission at the right time after an explicit user action.
4. Check secure context and browser support before using the API.
5. Create a notification from an open page and understand the limits of the `Notification` constructor.
6. Use a service worker registration to display persistent notifications.
7. Distinguish the Notifications API from the Push API and push subscriptions.
8. Understand notification permissions in iframes and Permissions Policy.
9. Design notification content that does not expose sensitive data.
10. Handle permissions that are denied, revoked, or blocked by the browser/OS.
11. Debug notification behavior using DevTools and site/browser settings.

## 2. What does the permission protect?

Notifications appear outside the web page. They can show up while the user is working in another app, on the lock screen, or in the device's notification area. Therefore, allowing a website to send notifications is a permission that affects user experience and privacy.

If any website could freely send notifications, users could suffer from:

- Annoyance from ads or repetitive alerts.
- Deception via content spoofing system warnings.
- Exposure of message contents, verification codes, or personal data on the lock screen.
- Redirection to phishing pages by clicking a notification.
- Activity tracking via push infrastructure or interaction behavior.

The browser requires permission so the user decides which origins may display notifications. This permission is not general access to an account, does not grant file read access, and does not prove the website is trustworthy in all respects.

### 2.1. Permissions are typically bound to an origin

Notification permission is typically stored per origin or site scope managed by the browser. An origin consists of scheme, host, and port. Therefore, the following addresses can have different permission states:

~~~text
https://app.example.test
https://admin.example.test
http://app.example.test
https://app.example.test:8443
~~~

Do not assume granting permission to one subdomain automatically grants it to all other subdomains. Browser profiles, private browsing modes, enterprise policies, and device settings can also affect the outcome.

### 2.2. Permission is not business authorization

If a user grants notification permission, the website is only allowed to ask the browser to display notifications subject to relevant APIs and policies. It does not mean the user is authorized to view an order, account, or private data.

The server must still authenticate the user, verify resource access authorization, and send only appropriate content to registered devices. Do not use notification permission as a substitute for authentication or authorization.

## 3. Three states of Notification.permission

The property:

~~~js
Notification.permission
~~~

returns one of three values:

| Value | Meaning | How the application should respond |
| --- | --- | --- |
| `"default"` | The user has not made an explicit decision yet or the browser has no stored permission. | Explain the benefit and wait for the user to actively request it. |
| `"granted"` | The browser allows the origin to display notifications. | Can display notifications for legitimate needs. |
| `"denied"` | Permission has been denied or blocked. | Do not keep calling prompts; guide the user to open settings if they want to change it. |

Note that `"default"` does not mean `"granted"`. Applications must not assume they can display notifications while the state is still `default`.

### 3.1. Distinguishing from Permissions API state

The Permissions API can return `PermissionStatus.state`:

- `"prompt"`: the browser may need to ask the user.
- `"granted"`: permission has been granted.
- `"denied"`: permission was denied or blocked.

For the Notifications API, `Notification.permission` uses the string `"default"` for the undecided state, whereas the Permissions API typically represents the corresponding state as `"prompt"`.

The two APIs use different representations. Do not compare their strings as though they share the same enum.

### 3.2. Permissions can change

Users can revoke permissions in site settings or OS settings. Browsers can also automatically reset permissions for low-activity sites, use quiet UI, or adjust prompting behavior based on engagement.

Do not permanently store a `granted` state in `localStorage` and assume it remains valid. Check the current state before performing notification-dependent actions and handle cases where the permission has changed.

## 4. Notifications API requires a secure context

The Notifications API is designed for secure contexts. In production environments, serve the page over HTTPS with a valid certificate.

Some loopback addresses like `localhost` may be treated by browsers as trustworthy origins for development. This exception does not mean arbitrary internal network addresses or HTTP in production are secure.

Basic check:

~~~js
if (!window.isSecureContext) {
  console.warn("Notifications require a secure context.");
}
~~~

Check whether the API exists:

~~~js
if (!("Notification" in window)) {
  console.warn("This browser does not support the Notifications API.");
}
~~~

Both conditions must be checked before displaying a permission request UI. If the browser does not support the API or the page is not in a secure context, the application needs to offer an alternative.

## 5. Requesting permission after an explicit user action

Do not call `Notification.requestPermission()` immediately when the page loads. An unexpected prompt makes it hard for users to understand why the website needs permission and often leads to denial.

A good UX flow:

1. The user uses a valuable feature such as tracking an order or receiving messages.
2. The application explains what types of notifications will be sent and their expected frequency.
3. The user clicks a clear button such as "Enable notifications".
4. The application calls `requestPermission` inside that action's handler.
5. The UI responds appropriately to `granted`, `denied`, or `default`.

HTML example:

~~~html
<button id="enable-notifications" type="button">
  Enable notifications
</button>
<p id="notification-status" role="status" aria-live="polite"></p>
~~~

JavaScript:

~~~js
const button = document.querySelector("#enable-notifications");
const status = document.querySelector("#notification-status");

button.addEventListener("click", async () => {
  if (!("Notification" in window)) {
    status.textContent = "Browser does not support notifications.";
    return;
  }

  if (!window.isSecureContext) {
    status.textContent = "Please open the application over HTTPS.";
    return;
  }

  const permission = await Notification.requestPermission();

  if (permission === "granted") {
    status.textContent = "You have enabled notifications.";
  } else if (permission === "denied") {
    status.textContent = "Notification permission is blocked.";
  } else {
    status.textContent = "You have not decided on enabling notifications.";
  }
});
~~~

### 5.1. User gesture and browser prompt

Modern browsers generally require or prefer a direct user interaction before showing a permission prompt. Some browsers may reject, delay, or suppress the prompt if the request does not originate from an appropriate interaction.

Do not assume calling `requestPermission` from a timer, page load, background task, or arbitrary callback will always display a dialog. Call it directly from the handler of the button the user just clicked.

### 5.2. Do not re-prompt repeatedly

If the user chooses `denied`, calling `requestPermission` repeatedly will not reverse the decision. The browser may suppress subsequent prompts or place the site into a quiet permission UI.

Display brief instructions showing how the user can open site/browser settings if they want to re-enable it. Do not create prompt loops, pressuring popups, or block core functionality just because the user did not grant notification permission.

## 6. Notification.requestPermission()

API:

~~~js
const permission = await Notification.requestPermission();
~~~

returns a Promise that resolves to `"granted"`, `"denied"`, or `"default"`.

Example function with condition checks:

~~~js
async function askForNotificationPermission() {
  if (!("Notification" in window)) {
    return "unsupported";
  }

  if (!window.isSecureContext) {
    return "insecure-context";
  }

  if (Notification.permission === "granted") {
    return "granted";
  }

  if (Notification.permission === "denied") {
    return "denied";
  }

  return await Notification.requestPermission();
}
~~~

This function does not synthesize a user gesture. Call it from an appropriate event handler:

~~~js
enableButton.addEventListener("click", async () => {
  const result = await askForNotificationPermission();
  renderPermissionState(result);
});
~~~

### 6.1. Legacy callback

Some legacy code uses a callback:

~~~js
Notification.requestPermission((permission) => {
  console.log(permission);
});
~~~

The Promise-based form is the right approach for new code. Support for the legacy callback and compatibility details can vary across browsers; do not write new applications depending on the callback signature.

### 6.2. Catching errors and unsupported states

A permission request may fail to run if the browser lacks support, the context is insecure, a policy blocks it, or the browser disallows prompts in the current context.

~~~js
async function requestPermissionSafely() {
  if (!("Notification" in window)) {
    return { state: "unsupported" };
  }

  if (!window.isSecureContext) {
    return { state: "insecure-context" };
  }

  try {
    const state = await Notification.requestPermission();
    return { state };
  } catch (error) {
    return {
      state: "error",
      reason: error.name
    };
  }
}
~~~

Do not display stack traces or lengthy technical details to end users. Log minimal diagnostics without logging personal data.

## 7. Checking permission with the Permissions API

The Permissions API allows querying permission state via a descriptor:

~~~js
const status = await navigator.permissions.query({
  name: "notifications"
});

console.log(status.state);
~~~

If the browser supports this descriptor, `state` is typically `"granted"`, `"denied"`, or `"prompt"`.

Example watching changes:

~~~js
async function watchNotificationPermission() {
  if (!navigator.permissions?.query) {
    return null;
  }

  try {
    const status = await navigator.permissions.query({
      name: "notifications"
    });

    status.addEventListener("change", () => {
      console.log("Notification permission:", status.state);
      updateNotificationUI(status.state);
    });

    return status;
  } catch {
    // Browser may not support the notifications descriptor.
    return null;
  }
}
~~~

### 7.1. Permissions API does not grant permission

`query` only reads permission state. It does not display a prompt and does not turn `prompt` into `granted`.

To request Notifications API permission, use `Notification.requestPermission()` inside an appropriate user interaction. Do not confuse the Permissions API with a self-granting API.

### 7.2. Inconsistent support

The Permissions API and individual permission descriptors are not supported identically across all browsers. Always use feature detection and `try/catch`. If `query` fails, fall back to `Notification.permission` when the Notifications API is present.

Example state-reading helper:

~~~js
async function getNotificationState() {
  if (!("Notification" in window)) {
    return "unsupported";
  }

  if (navigator.permissions?.query) {
    try {
      const result = await navigator.permissions.query({
        name: "notifications"
      });
      return result.state;
    } catch {
      // Use fallback below.
    }
  }

  if (Notification.permission === "default") {
    return "prompt";
  }

  return Notification.permission;
}
~~~

The fallback maps `default` to `prompt` so the UI uses a unified model. Do not overwrite the real state of `Notification.permission`.

## 8. Creating notifications from an open page

Once permission is `granted`, a page can create a notification:

~~~js
const notification = new Notification("Order confirmed", {
  body: "Your order is being prepared.",
  icon: "/icons/notification.png",
  tag: "order-status"
});
~~~

Common options:

| Option | Meaning |
| --- | --- |
| `body` | Short text displayed below the title. |
| `icon` | URL of the notification icon. |
| `badge` | Small badge icon on some platforms. |
| `tag` | Groups notifications so the browser can replace notifications with the same tag. |
| `data` | Structured data attached to the notification object. |
| `silent` | Requests display without sound if supported by the platform. |
| `renotify` | Controls whether to alert again when replacing a notification with the same tag where supported. |

Not every option is supported identically across all browsers or operating systems. Treat options as hints to the platform rather than guarantees of specific appearance or sound.

### 8.1. Limitations of the Notification constructor

`new Notification()` creates a notification from an open page. This API is not suitable for every browser or mobile platform; some environments require using service worker notifications instead of calling the constructor directly.

If you need notifications independent of a tab's lifecycle or supporting push/background delivery, use `ServiceWorkerRegistration.showNotification()` where supported by the browser.

### 8.2. Displaying after permission is granted

Example helper that only displays when permission has been granted:

~~~js
function showForegroundNotification(title, body) {
  if (!("Notification" in window)) {
    return false;
  }

  if (Notification.permission !== "granted") {
    return false;
  }

  try {
    new Notification(title, {
      body,
      icon: "/icons/notification.png"
    });
    return true;
  } catch {
    return false;
  }
}
~~~

This helper does not replace platform error handling. The operating system may have disabled notifications for the browser, enabled Focus/Do Not Disturb mode, or suppressed banners; `granted` permission does not guarantee the user will immediately see the notification.

## 9. Click and close events

A `Notification` object exposes events such as `click`, `close`, `show`, and `error` depending on the implementation.

Example:

~~~js
const notification = new Notification("New update available", {
  body: "Open the application to view details."
});

notification.addEventListener("click", () => {
  window.focus();
  notification.close();
});

notification.addEventListener("close", () => {
  console.log("Notification closed.");
});
~~~

Do not assume `show`/`error` events are supported identically across all browsers. Core functionality should not depend on a poorly supported event.

### 9.1. Do not treat a click as transaction confirmation

Clicking a notification only indicates the user interacted with the alert. It does not replace in-app confirmation, does not authenticate identity, and does not prove the user read the entire message.

For sensitive actions, open the application, display full details, and require an appropriate confirmation step. The server still must verify session, permissions, and transaction state.

### 9.2. Navigation from notifications must be validated

If a notification includes a URL in `data`, do not assign an arbitrary URL to `location`. Parse the URL and restrict origin/path:

~~~js
function getSafeNotificationUrl(value) {
  const url = new URL(value || "/inbox", window.location.origin);

  if (url.origin !== window.location.origin) {
    throw new TypeError("Invalid notification URL");
  }

  return url.href;
}
~~~

Navigate only to application-controlled routes. Never trust a notification payload merely because it came from a service worker or backend.

## 10. Service workers and persistent notifications

The `Notification` constructor is tied to an open page. If an application needs to display notifications from a service worker, use:

~~~js
self.registration.showNotification("New message", {
  body: "You have an unread message.",
  icon: "/icons/notification.png"
});
~~~

A service worker can be woken by a `push` event or certain browser-supported background events. It has no DOM `window` like a web page and does not use `new Notification()` the way a foreground page does.

Registering a service worker:

~~~js
if ("serviceWorker" in navigator && window.isSecureContext) {
  const registration = await navigator.serviceWorker.register("/sw.js");
  console.log("Service worker scope:", registration.scope);
}
~~~

Once registered, you can obtain the ready registration:

~~~js
const registration = await navigator.serviceWorker.ready;
await registration.showNotification("Calendar reminder", {
  body: "Your appointment is about to begin.",
  icon: "/icons/notification.png"
});
~~~

### 10.1. showNotification still requires permission

A service worker has no shortcut to bypass notification permission. The browser still checks the origin's permission and relevant policies. If permission has been revoked, the call can fail.

~~~js
try {
  await registration.showNotification("Notification", {
    body: "Updated content."
  });
} catch (error) {
  console.error("Unable to display notification:", error.name);
}
~~~

Do not retry infinitely when the browser rejects. Update application state and inform the user that notifications are currently unavailable.

### 10.2. Handling notificationclick in a service worker

A service worker can handle clicks and open or focus an application window:

~~~js
self.addEventListener("notificationclick", (event) => {
  event.notification.close();

  const path = event.notification.data?.path || "/inbox";
  const target = new URL(path, self.location.origin);

  if (target.origin !== self.location.origin) {
    return;
  }

  event.waitUntil(
    self.clients.matchAll({
      type: "window",
      includeUncontrolled: true
    }).then((clients) => {
      for (const client of clients) {
        if (new URL(client.url).origin === self.location.origin) {
          return client.focus();
        }
      }

      return self.clients.openWindow(target.href);
    })
  );
});
~~~

This example allows only same-origin routes. In a real application, also allowlist paths, verify the user session when the page opens, and never let the notification payload pick an arbitrary URL.

## 11. Notifications API and Push API are different

The two APIs are often used together, but they are not synonymous:

| Mechanism | Role |
| --- | --- |
| Notifications API | Requests permission and displays notifications. |
| Service Worker API | Runs background code under browser-managed lifecycle and displays persistent notifications. |
| Push API | Receives messages from a push service even when the application is not necessarily open. |
| Permissions API | Queries permission states supported by the browser. |

Granting notification permission does not automatically create a push subscription. The application must register a service worker, request a subscription via `PushManager`, and send the subscription to the backend in a separate flow.

### 11.1. Creating a push subscription

General example after the user actively enabled notifications and permission is `granted`:

~~~js
const registration = await navigator.serviceWorker.ready;

if (Notification.permission !== "granted") {
  throw new Error("Notification permission not granted.");
}

const subscription = await registration.pushManager.subscribe({
  userVisibleOnly: true,
  applicationServerKey: vapidPublicKey
});

await saveSubscriptionOnServer(subscription);
~~~

`vapidPublicKey` is the configured public application server key. `saveSubscriptionOnServer` must transmit data over HTTPS and associate the subscription with an authenticated account.

Browser support, user-visible notification requirements, and push service integration details can vary. Do not treat this example as a complete Push API implementation.

### 11.2. Revoking a push subscription

When a user turns off notifications in the app or signs out of their account, consider deleting the subscription on the backend and calling `unsubscribe` where appropriate:

~~~js
const registration = await navigator.serviceWorker.ready;
const subscription = await registration.pushManager.getSubscription();

if (subscription) {
  await removeSubscriptionOnServer(subscription);
  await subscription.unsubscribe();
}
~~~

Ordering and error handling should suit the backend. The `endpoint` inside a `PushSubscription` is sensitive capability-like data; do not log full endpoints or keys to public logs.

### 11.3. Push permission and notification permission

Push subscriptions generally depend on notification display permission and the `userVisibleOnly` requirement under the Push API. Yet the two concepts remain distinct: permission allows displaying notifications; subscription registers an endpoint to receive push messages. When either changes, the application must synchronize state with the backend.

## 12. Notification permission in iframes

Do not assume an iframe can freely display a permission prompt. Browsers may restrict or deny permission requests from iframes, especially in cross-origin contexts, to prevent third-party widgets from requesting permissions on behalf of the host page.

A suitable design is typically:

1. The top-level page explains the feature and requests permission during direct user interaction.
2. If a widget needs to request something, the parent validates origin/source and schema via `postMessage`.
3. The parent decides whether to perform the action within the application's authority.
4. Do not pass credentials or broad permissions to an iframe solely to enable notifications.

### 12.1. Permissions Policy

Some browsers support a Permissions Policy directive for notifications. For example:

~~~http
Permissions-Policy: notifications=()
~~~

can be used to restrict the current document from using the Notifications API in supporting implementations. A specific allowlist can be declared when the product genuinely needs it:

~~~http
Permissions-Policy: notifications=(self "https://widget.example.test")
~~~

Permissions Policy only restricts feature usage within a document/frame. It **does not grant notification permission by itself** and does not replace the user's decision. Verify browser support and header syntax in the target environment before relying on this directive.

## 13. Notification content and privacy

Notifications can appear on lock screens, shared devices, or while the user is screen-sharing. Therefore, content should be minimal and avoid leaking sensitive data.

Recommended example:

~~~js
new Notification("You have an account update", {
  body: "Open the application to view details.",
  icon: "/icons/notification.png"
});
~~~

Avoid putting directly into `body`:

- OTP codes or recovery codes.
- Access tokens, refresh tokens, or session IDs.
- Card numbers, balances, or full transaction details.
- Private message contents unless the user explicitly opted into previews.
- Home addresses or unnecessary personally identifiable data.

If a product needs to show message previews, give users an option to hide sensitive content on notifications. Use neutral text and prompt opening the app for details.

### 13.1. Do not treat notifications as an authentication channel

Notifications can have their content spoofed by any website holding permission, displayed on insecure devices, or seen by bystanders. Never use notifications to deliver a sole OTP or replace a properly designed authentication channel.

### 13.2. Preventing phishing and spoofed deep links

Notifications should clearly identify the brand/app according to browser and OS design, but never assume every platform always displays the origin. On click, open the application via a validated internal route and verify the session. Never redirect the user to a URL taken directly from an unvalidated payload.

## 14. XSS and notification permission

If a website has an XSS vulnerability, malicious script can execute inside the origin and use APIs for which the origin has been granted permission. If notification permission is `granted`, XSS can create misleading alerts or direct users to malicious content.

Therefore:

- Notification permission is not an XSS defense.
- CSP and Trusted Types help reduce certain DOM XSS vectors.
- Output encoding, safe DOM APIs, and source-to-sink audits remain essential.
- The server must authenticate and authorize APIs callable by scripts.
- Notification payloads must be treated as data, never as HTML or code.

Never inject `title`/`body` from untrusted sources into page HTML. The Notification API renders text using platform mechanisms, but whenever the application re-renders the payload in the DOM, appropriate DOM handling rules must be applied.

## 15. Granted state does not guarantee notifications appear

Even when:

~~~js
Notification.permission === "granted"
~~~

a notification may still fail to appear as expected because:

- The browser or OS has disabled notifications for the app/browser.
- Focus Assist, Do Not Disturb, or a focus mode is enabled.
- The user is in battery saver mode or restricting background activity.
- The browser is running in an environment that does not support that notification type.
- The notification was replaced due to the same `tag` or grouped by the OS.
- The page or service worker encountered an error creating the notification.
- The user changed settings after the previous check.

Applications should separate the "permission enabled" status from the "subscribed to updates" status. Do not claim the user definitely saw the notification simply because the API returned without throwing.

## 16. Quiet UI, permission abuse, and responsible prompting

Browsers may apply quiet permission UI, automatically throttle prompts, or block permission requests if a website exhibits annoying behavior. Some browsers may also automatically reset permissions for infrequently visited sites.

To avoid eroding trust:

- Request permission only after the user understands the value.
- Clearly state notification types and frequency.
- Do not attach permission requests to unrelated buttons.
- Do not repeat prompts after `denied`.
- Provide an easy-to-find way to disable notifications in the app.
- Respect unsubscribes and per-category notification preferences.
- Do not send promotional notifications if the user only opted into transaction updates.
- Do not spawn multiple identical notifications to grab attention.

A permission prompt is a user decision, not a mandatory gate to complete an unrelated task.

## 17. Managing preferences and unsubscribing in-app

Browser permission tells you whether the origin is allowed to show notifications. It does not fully represent business preferences such as which notification categories the user wants.

Separate two layers (and delivery states):

| Layer | Example states |
| --- | --- |
| Browser permission | `default`, `granted`, `denied`. |
| App preference | orders enabled, marketing disabled, reminders enabled. |
| Push subscription | endpoint registered, not registered, expired subscription. |
| Device/OS delivery | browser/OS can display notifications or notifications are muted. |

Provide an in-app settings page to toggle each notification category. If the user disables notifications in the app, stop sending corresponding push messages and update the backend. If permission is revoked in the browser, do not continue attempting delivery as though the device can still receive them.

## 18. Browser support and graceful fallback

Not every browser supports the same set of APIs or presentation behavior. Check:

- Whether `Notification` exists on `window`.
- Whether the page is in a secure context.
- Whether `requestPermission` works in a top-level context.
- Whether the Permissions API supports the `notifications` descriptor.
- Whether service workers and `showNotification` are supported.
- Whether `PushManager` and the Push API are available.
- Whether the OS/browser allows notification delivery.

Fallbacks can include:

- In-app badges or banners.
- An internal notification inbox.
- Email or another channel the user subscribed to.
- Polling while the page is open, if appropriate for system load.

Do not break core functionality when the user denies notifications. Do not require users to switch browsers just to keep using the app if reasonable alternatives exist.

## 19. Complete example: enable notifications button

HTML:

~~~html
<button id="enable-notifications" type="button">
  Enable notifications
</button>
<p id="permission-state" role="status" aria-live="polite"></p>
~~~

JavaScript:

~~~js
const enableButton = document.querySelector("#enable-notifications");
const stateText = document.querySelector("#permission-state");

async function refreshPermissionUI() {
  if (!("Notification" in window)) {
    stateText.textContent = "Browser does not support notifications.";
    enableButton.disabled = true;
    return;
  }

  if (!window.isSecureContext) {
    stateText.textContent = "Please open the application over HTTPS.";
    enableButton.disabled = true;
    return;
  }

  const permission = Notification.permission;

  if (permission === "granted") {
    stateText.textContent = "Notifications are allowed.";
    enableButton.textContent = "Test notification";
  } else if (permission === "denied") {
    stateText.textContent = "Permission is blocked in browser settings.";
    enableButton.disabled = true;
  } else {
    stateText.textContent = "You have not enabled notifications yet.";
  }
}

enableButton.addEventListener("click", async () => {
  if (!("Notification" in window) || !window.isSecureContext) {
    return;
  }

  if (Notification.permission === "default") {
    await Notification.requestPermission();
  }

  await refreshPermissionUI();

  if (Notification.permission === "granted") {
    try {
      new Notification("Notifications are ready", {
        body: "You can manage notification types in settings.",
        icon: "/icons/notification.png",
        tag: "permission-confirmation"
      });
    } catch {
      stateText.textContent =
        "Permission was granted, but the browser could not display this notification.";
    }
  }
});

refreshPermissionUI();
~~~

In a real product, display a test notification only after the user understands what the button will do. Also handle permission changes while the page remains open, such as via the Permissions API if supported by the browser.

## 20. Debugging the Notifications API

When a notification does not appear:

1. Open DevTools Console and check whether `Notification` exists.
2. Check `window.isSecureContext`.
3. Read `Notification.permission`.
4. If needed, query `navigator.permissions.query({name: "notifications"})` and catch unsupported errors.
5. Check whether the browser showed a permission prompt or used quiet UI.
6. Check site settings for the current origin.
7. Check notification settings for the browser in the operating system.
8. If using a service worker, check its registration, scope, and active state.
9. Check for errors from `showNotification` or notification events.
10. If using the Push API, check the subscription and backend delivery separately.
11. Check if the notification was replaced by `tag` or grouped by the OS.
12. Test on another browser/OS to identify platform limits.

### 20.1. Distinguishing failure layers

| Symptom | Where to check |
| --- | --- |
| API missing | Browser support and secure context. |
| Permission is `default` | No decision yet or prompt not accepted. |
| Permission is `denied` | Site settings / browser permission. |
| `showNotification` rejects | Service worker, permission, and API support. |
| Push does not arrive | Subscription, VAPID, backend, and Push service. |
| API reports `granted` but no banner appears | OS settings, focus mode, browser notification center, and UI policy. |

Do not debug push delivery solely by calling `new Notification` in the page. The two display paths have different lifecycles and conditions.

## 21. Lab A — Observing permission states

On an HTTPS page you control, open the Console:

~~~js
console.log({
  supported: "Notification" in window,
  secureContext: window.isSecureContext,
  permission: "Notification" in window
    ? Notification.permission
    : "unsupported"
});
~~~

If the Permissions API supports it:

~~~js
navigator.permissions.query({ name: "notifications" })
  .then((status) => console.log(status.state))
  .catch((error) => console.log("Descriptor unsupported:", error.name));
~~~

Compare the state before a decision, after granting permission, and after revoking permission in site settings. Note the difference between `default` and `prompt`.

## 22. Lab B — Requesting permission via a user gesture

Create an "Enable notifications" button. Attach `Notification.requestPermission` to its click handler. Test these scenarios:

1. User clicks and chooses Allow.
2. User chooses Block.
3. User dismisses the prompt or lets the browser handle it by default.
4. Reload the page and check the state.
5. Revoke permission in settings and return to the page.

Observe the Console and UI. Do not call `requestPermission` automatically on page load and do not repeat prompts after the user denies.

## 23. Lab C — Foreground and service worker notifications

First, when permission is `granted`, create a foreground notification using the `Notification` constructor on a supporting browser.

Next, register a service worker over HTTPS and use `registration.showNotification()`. Compare:

- Foreground notifications are tied to an open page.
- Service worker notifications can be created from the worker context under supported APIs.
- Notification clicks in a service worker are handled via the `notificationclick` event.
- Permission remains a prerequisite in both paths.

Do not use real user data in the lab. Use public content and fixed internal routes.

## 24. Lab D — Distinguishing notifications from push subscriptions

In a staging environment:

1. Request notification permission after a click action.
2. Register a service worker.
3. Check whether `PushManager` exists.
4. Create a subscription with `userVisibleOnly` and a test VAPID public key.
5. Send the subscription to the staging backend over HTTPS.
6. Send a test push and observe the `push` event in the service worker.
7. Call `showNotification` from the worker.
8. Test unsubscribing and removing the subscription from the backend.

Record permission, subscription, and delivery errors at each layer. Never include subscription endpoints or private keys in public reports.

## 25. Notifications review checklist

- [ ] Check `Notification` API support before use.
- [ ] Request notification permission only in a secure context.
- [ ] Request permission after an explicit user action.
- [ ] Explain notification types and benefits before opening the prompt.
- [ ] Do not call `requestPermission` automatically on page load.
- [ ] Do not repeat prompts after `denied` or `default`.
- [ ] Distinguish `Notification.permission` `"default"` from Permissions API `"prompt"`.
- [ ] Catch errors when querying an unsupported Permissions API descriptor.
- [ ] Handle permission changes or revocation.
- [ ] Create foreground notifications only when permission is `granted`.
- [ ] Use `serviceWorkerRegistration.showNotification` for appropriate persistent/background flows.
- [ ] Distinguish the `Notification` constructor from service worker notifications.
- [ ] Do not treat notification permission as authentication or authorization.
- [ ] Separate notification permission, app preferences, and push subscriptions.
- [ ] Protect `PushSubscription` endpoints and bind subscriptions to authenticated accounts.
- [ ] Provide an unsubscribe flow when users turn off notifications or log out.
- [ ] Check Permissions Policy and iframe limits where supported by the browser.
- [ ] Never send OTPs, tokens, session IDs, or sensitive data in notifications.
- [ ] Validate URLs/deep links when a notification is clicked.
- [ ] Never trust push payloads blindly; validate schema and business state.
- [ ] Do not rely on notification clicks to confirm transactions.
- [ ] Provide in-app fallbacks when the browser/OS lacks support or the user denies permission.
- [ ] Debug permission, service worker, push delivery, and OS notification settings separately.
- [ ] Respect user preferences and unsubscribes.

## 26. Common misconceptions

| Claim | Verdict | Explanation |
| --- | --- | --- |
| "Opening a website lets it send notifications." | **False** | Requires API support, secure context, and appropriate permission. |
| "`Notification.permission` defaults to `prompt`." | **False** | This API's value is `"default"`; the Permissions API may use `"prompt"`. |
| "Calling `requestPermission` on page load is best." | **False** | Request after a meaningful user action. |
| "Permissions API `query` will display a prompt." | **False** | `query` only reads state; `requestPermission` requests permission. |
| "`granted` guarantees the notification appears on screen." | **False** | OS/browser may disable banners or group/hide notifications. |
| "If denied once, keep prompting repeatedly." | **False** | Browsers may block prompts; the user must change site settings themselves. |
| "Granting notification permission automatically creates a push subscription." | **False** | `PushManager` subscription is a separate step. |
| "`new Notification()` works inside any service worker." | **False** | Workers use `registration.showNotification()` under supported APIs. |
| "An iframe can request permission just like a top-level page." | **False** | Browsers may restrict permission requests from iframes, especially cross-origin. |
| "`Permissions-Policy: notifications` grants permission to a widget." | **False** | Policy only restricts the feature; user permission is still required. |
| "Notifications are a safe channel for sending OTPs or tokens." | **False** | Content can be exposed on lock screens or shared devices. |
| "A notification click proves the user confirmed a transaction." | **False** | Click is only an interaction; server and UI must still verify the business action. |
| "XSS cannot create notifications if permission was previously granted." | **False** | Scripts running in the same origin can use that origin's permissions. |
| "The Push API and Notifications API are the same thing." | **False** | Push receives background messages; Notifications displays content to the user. |
| "If the page doesn't see a notification, permission must be `denied`." | **False** | It could be due to OS, browser, service worker, `tag`, or push delivery. |

## 27. Summary

The Notifications API enables websites to show alerts outside the page, but requires permission managed by the browser and the user. Applications should verify secure context and browser support, explain benefits, and request permission during an explicit action. The `default`, `granted`, and `denied` states must be handled differently; never repeat prompts once the user has denied.

The Notifications API can display notifications from an open page; service workers can use `showNotification` for persistent/background flows. The Push API is a separate step for receiving messages from a push service and requires securely managed subscriptions. Granted permission does not guarantee the OS will display a banner, nor does it replace authentication, authorization, or privacy controls.

Three principles to remember:

1. **Request permission responsibly:** ask only when the user understands the feature, after a clear action; respect `denied` and permission changes.
2. **Separate permission from push and preferences:** browser permission, in-app notification settings, push subscription, and OS delivery capability are distinct states.
3. **Protect content and actions:** never send secrets or sensitive data, validate deep links, validate payloads, and verify business logic when the user opens the app.

When reviewing a notification feature, ask: **does the browser support it and is the page in a secure context, has the user actively granted permission, what is the current permission state, is the notification created from a page or service worker, is the push subscription still valid, and could the content expose data or send users to an untrusted destination?** Answering these questions clearly ensures the Notifications API is used appropriately and respects user control.
