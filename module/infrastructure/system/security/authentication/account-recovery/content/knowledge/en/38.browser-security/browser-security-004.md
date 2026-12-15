# Recovery page storage

## 1. Why is recovery page storage a security boundary?

An account recovery page handles data that can lead to setting a new password, changing MFA, or registering a new passkey. An unexpectedly persisted recovery token can continue to exist after the user closes the screen. A UI state restored from cache can make the browser show stale proof even after the server has revoked privileges.

**Recovery page storage** covers how recovery page data is classified, stored, used, and cleared in the browser. Its scope is broader than calling `localStorage.setItem()`: it encompasses cookies, Web Storage, IndexedDB, Cache API, service workers, URL history, JavaScript state, form data, and page snapshots in the back/forward cache.

The design goal is to minimize secret copies in the browser and keep authorization decisions on the server. Users may need to continue the process after a refresh; that does not require persisting tokens or passwords in durable storage.

Paths, cookie names, and lifetimes in this article are architectural examples for an account recovery module. They are not mandatory values for every system.

## 2. Classify data before choosing where to store it

You cannot decide between "cookies or localStorage" without knowing what authority the data holds. A meaningless-looking random string is still a secret if whoever holds it can replace MFA.

| Data | Role and risk | Reference handling |
| --- | --- | --- |
| Token in recovery link | May prove authorization to start or continue recovery | Exposed only during the necessary ingestion step; do not copy to Web Storage |
| OTP or backup code | Verification proof, replayable | Hold only in the input field and short-lived memory during submission |
| New password and confirmation | Credential secret | Do not auto-save drafts; send only to the required endpoint over HTTPS |
| Recovery session identifier | Server-issued limited authority | Suitably protected cookie; state and TTL managed by the server |
| `identityVerified=true` flag | Tamperable UI state | Never use as authorization proof |
| Email, phone number, identity profile | Personal data, can aid account enumeration | Return and retain minimally; avoid unnecessary persistent copies |
| Currently displayed step, language | Primarily for UI | Can be stored if containing no secrets; must be treated as untrusted input |
| "Completed" result | Can become stale when returning to a tab | Read server state when deciding subsequent actions |
| Newly generated backup codes | Secrets for future use if factors are lost | Display under control; do not auto-save into application storage |

Publicly displayed identifiers and bearer-like identifiers are two different categories. If knowing a `recoveryId` alone is enough to change a password, it must be protected like a token, even if the field name does not contain `secret`.

Another core principle: all data submitted by the browser must be re-verified by the server. Deleting a storage entry or modifying a flag in DevTools must not alter the identity assurance level.

## 3. Understanding each browser storage mechanism accurately

### 3.1. `localStorage`: convenient for preferences, risky for proof

`localStorage` is scoped to an origin and accessible to JavaScript within that origin. It typically persists across closing and reopening the browser. The `/recover` path does not get an isolated store separate from `/dashboard` if they share the same origin.

OWASP warns against storing session identifiers in local storage because JavaScript can read them; XSS can also read or alter data stored there. For recovery pages, privileges equivalent to tokens or sessions should be viewed under the same risk. [Source: OWASP HTML5 Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/HTML5_Security_Cheat_Sheet.html).

Examples to avoid:

```javascript
localStorage.setItem("recoveryToken", tokenFromEmail);
localStorage.setItem("newPasswordDraft", passwordInput.value);
localStorage.setItem("identityVerified", "true");
```

The first two lines create persistent copies of secrets. The last line becomes an authorization flaw if the server or frontend relies on it to allow skipping a verification step.

Less sensitive data such as language may be acceptable, but an entire `recoveryState` object should not be dumped into an auto-persisted entry. A future change adding a token to that object could silently write the token to disk.

### 3.2. `sessionStorage`: shorter lifetime does not confer secrecy

`sessionStorage` is still readable by JavaScript. It is tied to a per-tab, per-origin page session and can survive reloads and page restores. When an `opener` is present, the new page's initial storage may be copied from the opening page; afterward the two copies diverge. [Source: MDN sessionStorage](https://developer.mozilla.org/en-US/docs/Web/API/Window/sessionStorage).

Thus, moving tokens from localStorage to sessionStorage only alters certain persistence characteristics without eliminating XSS risk. Do not treat "closing the tab ends it" as server-side privilege revocation.

One acceptable case is storing a UI step name like `enter-code`, provided it discloses no protected data. Upon reading it back, the frontend uses it only to suggest a screen; the server still returns the step actually permitted.

### 3.3. IndexedDB and state-library caches

IndexedDB suits structured data, not a secret store isolated from same-origin JavaScript. Renaming a token as an IndexedDB record does not improve the trust boundary.

Indirect storage sources are often easier to miss than explicit storage calls:

- Middleware that automatically persists Redux or similar stores.
- Plugins syncing query caches down to IndexedDB.
- Form-draft saving or session-recovery mechanisms.
- Offline background-sync queues.
- User action and application error recording tools.

Recovery feature stores should be excluded from default persistence mechanisms. Allowlisting benign UI fields is usually easier to control than trying to strip a sensitive-field denylist that grows over time.

### 3.4. JavaScript memory and the DOM

Keeping data in memory usually shortens lifetime compared to durable storage, but does not defend against malicious scripts executing on the page. Input values, JavaScript variables, and DOM attributes all remain within the executing application's scope.

Do not place tokens in `data-*`, HTML comments, hidden attributes, or global variables merely for component convenience. `type="password"` masks characters on screen; it does not prevent JavaScript from reading the value.

When no longer needed, dropping references and clearing input values helps minimize retention. JavaScript provides no general guarantee that a string has been overwritten across every memory copy, crash dump, or browser-managed buffer.

## 4. Preferred model: server state, limited authority in cookies

A reference model separates data into three layers:

```mermaid
flowchart LR
    A[Recovery link or code] --> B[Proof ingestion step]
    B --> C[Server validates and binds workflow]
    C --> D[Limited recovery session cookie]
    C --> E[Server-side state and TTL]
    D --> F[Next page with clean URL]
    F --> G[API checks permitted state]
    G --> E
```

The server can store the target account, purpose, satisfied proof, expiration, attempt counts, revocation state, and next step. The cookie carries only an unpredictable identifier, not the entire recovery record.

Illustrative cookie:

```http
Set-Cookie: __Host-recovery=<opaque-random-id>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
Cache-Control: no-store
```

`HttpOnly` prevents JavaScript from reading the cookie via standard APIs; the cookie is still sent by the browser on matching requests, including script-initiated ones. `Secure` restricts transmission to secure connections. The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` on browsers supporting prefix rules. [Source: MDN Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

The example chooses `Lax` to illustrate a flow navigating from email; `Strict` may fit when navigation behavior allows. Specify explicitly rather than relying on browser defaults. The 600-second value is an example and does not replace server-side TTL or revocation.

Limitations that must still be understood accurately:

- A recovery session cookie is not a full login session.
- `Path` controls cookie transmission, not an authorization boundary between applications.
- `HttpOnly` does not stop XSS from using the victim's browser to send authenticated actions carrying the cookie.
- `SameSite` does not replace full CSRF protections.
- Client-side cookie expiration is not the source of truth for active authority.

Credential-changing endpoints must check the recovery session, verification step, target account, and appropriate request-forgery protections, such as a CSRF token paired with origin verification. Do not allow a cookie scoped to "set new password" to change an email address or disable MFA outside policy.

## 5. Ingesting tokens without creating extra copies

An ingestion flow can be structured as follows:

1. The user opens the link over HTTPS to the recovery endpoint.
2. The endpoint processes the proof per design, creates or binds a restricted workflow, and returns a non-HTTP-cached response.
3. The browser is moved to a clean URL with no token left in the query string.
4. Subsequent steps read permitted state from the server using the limited cookie.
5. Credential-changing actions occur only after explicit confirmation and re-verification of proof and single-use status.

Do not treat a single GET as sufficient to change a password, replace MFA, or irreversibly consume the sole piece of evidence. Email link scanners may visit URLs before the user does. Token exchange and consumption timing must be designed to avoid turning passive link opening into an account-altering action.

If a token appears in the initial URL, redirecting or calling `history.replaceState()` reduces how long the token stays in the URL of later steps, but does not retroactively erase requests that already passed through proxies, logs, or components that read it.

Example frontend replacing the current URL after successful ingestion:

```javascript
history.replaceState(null, "", "/recover/continue");
```

Do not pass the token in the `state` argument to "hide it from the address bar". History state remains a data store readable by scripts. Do not treat the URL fragment as a secret vault either: fragments are not sent as query parameters to the server, but scripts on the page can read them.

The ingestion page should avoid analytics, chat widgets, or unnecessary third-party scripts. A `Referrer-Policy: no-referrer` header helps curb leaking the page address via the Referer header, but does not stop scripts from actively collecting the URL.

## 6. HTTP cache, Cache API, and service workers are three separate issues

### 6.1. HTTP cache policy

HTML containing recovery data, status-check responses, and responses with sensitive information require an explicit caching policy. Example:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
```

For HTTP caches, `no-store` instructs caches not to store the response. `no-cache` allows storing but requires revalidation before reuse; `private` prevents shared caches from storing while still allowing private caches. These meanings are not interchangeable. [Source: MDN Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control).

Apply the policy on error branches and personalized responses, not just success pages. CDN or reverse proxy configurations must also respect the recovery endpoint scope; no generic caching rule should accidentally override that policy.

Public assets like CSS or images carrying no personal state can have their own cache policies. There is no need to put tokens into JavaScript file URLs or serve personalized bundles containing tokens to bootstrap the application.

### 6.2. Cache API does not automatically obey all HTTP cache headers

The application-managed Cache API does not automatically follow HTTP cache headers. Hence, a service worker calling `cache.put()` can create copies that merely adding `Cache-Control: no-store` on the server does not prevent. [Source: MDN Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache).

For applications with offline modes, explicitly exclude recovery pages, APIs, and responses from:

- Precaching during service worker installation.
- Runtime caching strategies like cache-first or stale-while-revalidate.
- Offline fallbacks containing personal state.
- Background queues that replay credential-changing requests.

Conceptual policy pattern:

```text
if request belongs to recovery flow:
    send to network only with no-store policy
    do not read recovery responses from Cache API
    do not write response or request body to offline storage
    on network failure: display unable-to-continue status
else:
    use caching strategy of corresponding public asset
```

This rule must be integrated into the actual router and service worker, not pasted verbatim into every project. `fetch(..., { cache: "no-store" })` does not bypass a service worker branch returning a copy from the Cache API.

When fixing a configuration that previously cached sensitive data, consider existing stale data too. Shipping a new service worker does not automatically prove every open client has stopped running the old version or that every copy has been purged.

## 7. Back/Forward and page restoration are not fresh authentication

The back/forward cache, abbreviated bfcache, can retain a snapshot of a page along with JavaScript state for instant restoration when the user hits Back or Forward. It is distinct from the HTTP cache. Chrome has implemented support for placing certain `Cache-Control: no-store` pages into bfcache under eligible conditions; this header should not be treated as a guarantee that every Back navigation reloads the page. [Source: Chrome for Developers on bfcache and no-store](https://developer.chrome.com/docs/web-platform/bfcache-ccns).

This leads to two separate requirements:

1. Never let a stale screen re-grant authority to perform an action.
2. Minimize unnecessary redisplay of sensitive data when a page is restored.

At the UI layer, actions can be disabled and current state requested upon receiving `pageshow`. The following pseudocode illustrates only the sequence:

```text
when page is shown or restored:
    disable credential-changing buttons
    clear any remaining OTP and password from inputs
    request current recovery state from server, uncached
    if session is valid and at expected step:
        display permitted step, do not repopulate old secrets
    if session expired, completed, or revoked:
        display corresponding status
    if status cannot be retrieved:
        keep actions locked and allow controlled retry
```

This is a UI management measure, not a replacement for API checks. A request to a credential-changing endpoint must always be re-verified, regardless of whether the UI enabled a button.

Do not wait for `unload` to clear tokens or revoke sessions. The event may not fire if the app is closed, the process is killed, or the device changes power state. Page lifecycle signals can help reduce retention, but expiration and revocation must still work when no signal arrives from the browser.

Nor should you promise that a `pageshow` handler will prevent every stale frame from appearing before JavaScript executes. If security requirements strictly prohibit redisplay, minimize rendering sensitive data from the outset and design around supported browsers' behavior.

## 8. Forms, password managers, and user-initiated saving

Refraining from saving passwords to application storage is distinct from letting users use a password manager. Browser password managers or user-chosen tools have their own retention and interaction models.

A set-new-password form should accurately describe field purposes:

```html
<label for="new-password">New password</label>
<input
  id="new-password"
  name="newPassword"
  type="password"
  autocomplete="new-password"
  required
/>

<label for="confirm-password">Confirm new password</label>
<input
  id="confirm-password"
  name="confirmPassword"
  type="password"
  autocomplete="new-password"
  required
/>
```

One-time code inputs can use `autocomplete="one-time-code"` when appropriate. This is a hint to the browser about field semantics, not a promise that data will never be retained by any mechanism. Many browsers also ignore `autocomplete="off"` for disabling password managers on login fields. [Source: MDN autocomplete](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete).

Do not implement password autosave "to avoid losing it on refresh". If refreshing loses an unsubmitted password, explain the need to re-enter it or let the user rely on a password manager. Limiting secret storage is an intentional design choice, not a bug to patch by persisting the entire form.

For new backup codes, if the product allows downloading or copying, the user is actively creating an off-page copy. Explain that it is sensitive information and do not automatically stuff a second copy into localStorage, the clipboard, or event-tracking libraries. Copy functionality should run only on user request; do not assume the application can wipe clipboards synced to other devices.

When registering a passkey after recovery, the application does not need to save passkey private keys in the page's IndexedDB. Managing private keys belongs to the authenticator and underlying platform. The frontend only needs minimal protocol data during the operation, while authority to register a new credential remains determined by the server.

## 9. Lifecycle cleanup with proper scoping

### 9.1. Moments requiring cleanup of a recovery attempt's data

Temporary data for a recovery attempt should be handled when:

- Credential replacement finishes.
- The user cancels the workflow or starts another one.
- The session or proof expires.
- The server revokes privileges due to policy or risk.
- The UI transitions to a step that no longer needs the prior OTP, password, or document.

The server must terminate or restrict the session before the UI treats cleanup as security-complete. Deleting a cookie in the browser does not prove the session identifier was revoked on the server; a stolen copy of the identifier can still be sent from elsewhere.

Illustrative cookie to end the client session:

```http
Set-Cookie: __Host-recovery=; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=0
Cache-Control: no-store
```

Scope attributes during deletion must match the cookie being deleted. JavaScript cannot use `document.cookie` to delete an `HttpOnly` cookie; the server must send the appropriate header. If the system issues a new login session, keep it clearly distinct from the recovery cookie being cleared.

### 9.2. Do not clean up by wiping all storage by default

Calling `localStorage.clear()` can wipe data belonging to other applications on the same origin. Deleting all of IndexedDB or all caches can break offline features and unrelated drafts.

If data left over from an older version must be cleaned up, identify the exact item names, databases, caches, and migration point. A narrowly scoped example:

```javascript
function removeLegacyRecoveryDraft() {
  const keys = ["legacyRecoveryDraft", "legacyRecoveryToken"];

  for (const key of keys) {
    for (const storageName of ["localStorage", "sessionStorage"]) {
      try {
        window[storageName].removeItem(key);
      } catch {
        // Do not read or write more secrets to work around storage errors.
        // Authorization state is still terminated server-side.
      }
    }
  }
}
```

This function illustrates removing known application keys; it grants no access and makes no claim of erasing every copy. In production, cleanup errors should be recorded via minimal events containing no secret content; avoid telemetry systems that automatically capture the values of failing storage items.

`Clear-Site-Data` is a stronger tool with broad reach. The `"storage"` directive can clear origin storage types and service worker registrations; the `"cookies"` directive can affect cookies across the registered domain, including subdomains. Do not attach a broad wipe header to every recovery response without assessing its impact. [Source: MDN Clear-Site-Data](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data).

### 9.3. Encrypting before storing does not solve the problem on its own

The pattern "encrypt the token then save in localStorage" is only meaningful with an appropriate key management model. If malicious script can read the key or invoke decryption functions, storing ciphertext does not eliminate the threat at hand.

Even a non-exportable Web Crypto key does not prevent scripts in the same context from using the key when they share sufficient access. Do not treat a cryptographic library option as enough to turn page storage into a safe vault for bearer tokens.

If there is no clear business need to hold sensitive data offline, the more direct risk reduction is not persisting that data to durable application storage at all.

## 10. Refresh, network loss, multiple tabs, and shared devices

### 10.1. Refresh or blocked storage

The page can still function when localStorage is unavailable if primary state lives on the server. When the user refreshes, the frontend queries the status endpoint using the limited recovery session and reconstructs the valid step. Unsubmitted passwords or OTPs may need to be re-entered.

If required cookies are blocked and a session cannot be established, display clear guidance or provide an evaluated alternative design. Do not move session identifiers into query strings or localStorage just to dodge a cookie failure.

Non-critical UI preferences can fall back to defaults if storage throws an exception. Failures saving a language setting must not alter how evidence is checked.

### 10.2. Network loss during submission

Do not queue password-reset requests offline to replay automatically when connectivity returns. The token may have expired, the request may already have committed, or the user may have changed their mind.

When outcomes are uncertain, show an appropriate message and query state using the granted limited authority. Idempotency mechanisms must be designed server-side; they are not achieved by stashing passwords and tokens in IndexedDB and resending them.

### 10.3. Multiple tabs do not create multiple independent authorities

Cookies are typically shared across tabs matching their scope. Tab B starting another recovery flow can overwrite the cookie Tab A was using. Therefore, every action must be bound to the right workflow, account, and purpose—not just a cookie with the same name and whatever screen happens to be visible.

A non-authoritative identifier can be used to help detect when a tab is showing the wrong workflow. The server must still verify that identifier belongs to the current session and operation. Do not turn a "flow ID for UI sync" into a second bearer token.

`BroadcastChannel` or sync events can signal "reload state" when one tab finishes, but must not transmit tokens, OTPs, or passwords across that channel. Signals from other tabs are only UI refresh prompts; APIs still enforce single-use invariants.

### 10.4. Shared devices

Finishing the flow should return the page to a state free of populated inputs and unnecessary account data. You can remind users to close the page on public devices, but do not treat that action as the primary revocation mechanism.

An application cannot guarantee protection against overly privileged extensions, local malware, or screenshots taken by another user. Storage design minimizes copies and secret lifetimes, working alongside single-use tokens and session controls, rather than promising that cleaning the DOM erases all traces on the device.

## 11. End-to-end scenario: recovering MFA after losing a phone

A user opens a recovery email on a shared computer. The goal is to verify enough evidence to enroll a new MFA factor.

**Ingestion step:** the link is handled over HTTPS; the endpoint applies a no-store HTTP cache policy and excludes the ingestion page from offline mechanisms. After proper handling, the browser navigates to a clean URL while holding a limited recovery session cookie. Opening the URL has not yet disabled the old MFA.

**Code entry step:** the additional code resides only in the input field for as long as needed. The UI store is not persisted; error-tracking tools do not capture form contents. Refreshing makes the user re-enter an unsubmitted code, while the server still knows which step the workflow is on.

**Completion step:** the server verifies current privileges, replaces the credential per policy, and terminates the spent recovery authority. The frontend clears form values, drops temporary state, and displays a minimal result. If sign-in is required, it follows the designed flow rather than reusing the recovery cookie as a full session.

**Pressing Back:** the UI may be restored by the browser. The page locks actions, clears inputs, and fetches fresh state; the server reports the workflow has ended. An old request re-submitted also cannot enroll another MFA factor just because a `verified` flag lingered in memory.

Protection here comes from the combination: minimizing client-side data retention, controlling cache layers, scoped privileges, and final server-side decisions. No single `removeItem()` call replaces the remaining layers.

## 12. Decisions to specify explicitly in the design

| Question | Decision required |
| --- | --- |
| What must the browser remember across refreshes? | Minimal data, primary source of truth, and how steps reconstruct |
| Which data carries authority? | Tokens, session handles, and all bearer identifiers must be identified |
| Which scripts can read the data? | Origin, third-party scripts, widgets, and persistence libraries |
| Which cache layers are involved? | HTTP cache, CDN, service worker, Cache API, and bfcache |
| What happens on expiration or completion? | Server-side revocation, properly scoped cookie deletion, UI cleanup |
| What if storage or network fails? | Never downgrade to weaker storage; never replay secrets offline |
| What if the user opens two tabs? | Bind each action to the exact workflow and handle stale screens |
| What if data is downloaded or copied? | Explicit user action and clear limits on revoking copies |

For an account recovery page, browser-side data should suffice only for the immediate interaction, while authority to change credentials must continue to be confirmed on the server. This separation ensures refreshes, storage errors, or stale screens never become reasons to extend or resurrect recovery privileges.
