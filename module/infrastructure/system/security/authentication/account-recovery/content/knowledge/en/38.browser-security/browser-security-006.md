# Recovery page navigation

## 1. Navigation determines what the user is currently allowed to do

A recovery flow typically spans multiple pages: requesting help, receiving a link, verifying proof, setting a new password, re-enrolling authentication factors, and displaying completion notices. Users might open links in another browser, click Back, reload, duplicate tabs, or return after a transaction has expired.

Therefore, recovery navigation is not merely choosing the next URL. It must accurately reflect the transaction's current authority and avoid carrying secrets to unauthorized places.

Consider this scenario:

1. The user verifies email in Tab A.
2. Tab A navigates to the set-password page.
3. The user reopens the verification page using the Back button.
4. The stale UI still displays the "Continue" button, even though the token was already exchanged for a different privilege.

If the backend trusts whichever page is displayed or a `step=verified` parameter, the user might bypass required steps or repeat an already-completed action. If the backend checks state properly, the stale page is merely an outdated presentation; it does not restore lost authority.

The core invariant is: **URLs and UI present state; the server decides authority and state transitions**.

## 2. Separating three types of state

| State type | Examples | Security value |
| --- | --- | --- |
| Presentation state | Active tab, progress bar, selected screen | Helps users understand position; grants no authority |
| Recovery transaction state | Accepted proof, purpose, expiration, permitted step | Managed by server and checked before actions |
| Authentication state | User session, authentication level, whether session was revoked | Kept separate from limited recovery privileges |

A recovery session authorized to reset a password is not yet a full login session. Likewise, proving ability to receive email is not inherently sufficient to remove MFA or register a replacement passkey.

Do not use the following values as proof that a step was completed:

```text
/recovery/change?verified=true
/recovery/complete?success=1
history.state = { identityVerified: true }
localStorage["recoveryStep"] = "MFA_VERIFIED"
```

Users or scripts running in the browser can modify them. The backend must load the corresponding transaction from an appropriate handle, verify session privileges, and decide which page or action is accepted.

## 3. Building a navigation map from server-side state

Example of an illustrative flow:

```mermaid
flowchart TD
    A[Start page] --> B[Request link]
    B --> C[Generic notice: check delivery channel]
    D[Open recovery link] --> E[Minimal ingestion page]
    E --> F[Submit explicit confirmation action]
    F --> G{Server checks transaction}
    G -->|Missing proof| H[Next verification page]
    G -->|Sufficient privilege for purpose| I[Credential replacement page]
    H --> G
    I --> J[Valid change POST]
    J --> K[Completion page]
    K --> L[Sign in via normal flow]
    G -->|Expired or revoked| M[Unable-to-continue page]
    M --> A
```

Arrows changing business state must be performed via intentional requests, typically POST, with appropriate CSRF and authorization checks. GET only loads pages or reads state; never reset passwords, consume tokens, or remove authentication factors simply because a page was opened.

A server-side routing table might look like this:

| Transaction state | GET page that may be presented | Action considered |
| --- | --- | --- |
| No continuable transaction | Start page or generic notice | Submit controlled recovery request |
| Awaiting confirmation or proof | Confirmation page, proof entry page | Purpose-scoped verification POST |
| Limited change privilege granted | Set-password page or permitted factor registration step | Exact permitted change POST |
| Completed | Appropriate result page or sign-in | Do not repeat the change |
| Expired, revoked, or invalid | Generic explanation page and start over | Never restore authority via navigation |

This is an illustrative model; exact states depend on recovery policy. What matters is that every mutating endpoint checks current preconditions itself. A GET request having returned a valid form does not guarantee that form still holds submission authority minutes later.

## 4. Keeping tokens out of subsequent navigation steps

The entry link may have to carry a token:

```text
https://accounts.example.test/recovery/entry?token=DEMO_TOKEN_NOT_VALID
```

After ingestion, a temporary reference can be held server-side and the user moved to a clean URL such as `/recovery/continue`. Cookies carry only a short-lived random handle, with `Secure`, `HttpOnly`, and an appropriate `SameSite` policy.

Temporary state created on page load is not yet verified recovery authority. Do not consume the token or bind it exclusively to the first browser solely upon a GET; email scanners may also open the URL.

Do not carry tokens forward via:

- `next`, `returnTo` parameters, or help page URLs.
- `href` attributes of Back buttons or "Sign in" links.
- `history.state`, localStorage, or router state.
- Image URLs, assets, error messages, or analytics payloads.
- Messages sent to other windows.

Redirecting to a clean URL reduces how many times secrets are copied. It does not erase the original URL from emails, ingress logs, or all browser history records.

`history.replaceState` can replace the URL of the current history entry without loading a new document. It is not an operation that clears all history or revokes already-sent data. Do not use it to replace protecting entry requests and token lifecycles. [Source: MDN — History.replaceState](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState).

## 5. Use Post/Redirect/Get for appropriate step transitions

After a successful POST, returning a redirect to a GET page ensures Refresh on the result page does not automatically resubmit the form.

Example:

```http
POST /recovery/change-password
Content-Type: application/x-www-form-urlencoded

csrf=DEMO_CSRF&newPassword=DEMO_PASSWORD_NOT_REAL
```

After the backend checks privileges and completes the transaction:

```http
HTTP/1.1 303 See Other
Location: /recovery/complete
Cache-Control: no-store
Referrer-Policy: no-referrer
```

Typical browsers proceed to fetch the result page via GET. Under RFC 9110, 303 points to a resource retrievable to represent the result indirectly; 307 preserves the HTTP method when clients automatically follow redirects. Therefore, do not arbitrarily substitute 307 or 308 for a POST-to-GET transition. [Source: RFC 9110, sections 15.4.4, 15.4.8, and 15.4.9](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.4.4).

If a POST contains a new password or verification proof, a method-preserving redirect to an unchecked target could forward the body to the wrong endpoint. Redirect targets must be fixed or chosen from trusted policy.

Post/Redirect/Get does not guarantee a POST executes only once. Double clicks, network retries, or two tabs can still produce duplicate requests. The backend needs atomic token consumption, state-version checks, or suitable idempotency protections.

## 6. Do not let return URLs control trust boundaries

An endpoint like the following risks open redirect:

```text
/recovery/complete?next=https://untrusted.example.test/sign-in
```

Immediately after a sensitive recovery action, users are inclined to trust that the next page still belongs to the service. Redirects controlled by untrusted input can send them to a phishing site. OWASP describes this phishing risk and recommends avoiding arbitrary user-supplied targets, or mapping selections to controlled destinations. [Source: OWASP — Unvalidated Redirects and Forwards](https://cheatsheetseries.owasp.org/cheatsheets/Unvalidated_Redirects_and_Forwards_Cheat_Sheet.html).

For recovery, an easily controlled option is using meaningful destination identifiers:

```text
destination = "SIGN_IN"

resolveDestination(destination):
    if destination == "SIGN_IN":
        return "/sign-in"
    if destination == "RECOVERY_HELP":
        return "/help/account-recovery"
    otherwise:
        return "/sign-in"
```

Requests must not supply URLs replacing these values. Beyond target validity, the backend must still verify whether the user has permission to reach that page.

If the product strictly must accept URLs, parse and normalize them using consistent rules, verifying exact scheme, origin, and permitted routes. Simply checking whether a string starts with `/` is insufficient because `//host/path` can reference another host; checking substring containment of a trusted domain is also easily confused with other domains or URL components.

Same-origin restriction alone does not solve everything either: a same-origin route might redirect further or perform actions outside recovery. Prefer a small, fixed set of targets aligned with transaction state.

## 7. Back, Forward, and Refresh must not restore old authority

| User action | What can happen in the browser | Recovery behavior to preserve |
| --- | --- | --- |
| Back after token already used | Stale form appears | Resubmission must still be checked against fresh state |
| Forward to completion screen | Stale page is redisplayed | Never treat seeing the page as proof the transaction just succeeded |
| Refresh after POST | Browser may prompt to resubmit if not redirected | Use PRG and backend duplicate-execution protection |
| Opening bookmark of mid-flow page | No matching recovery session exists | Return continuable step or instruct starting over |
| Returning after expiration | UI still holds old data | Never extend or grant privileges just because user returned |
| Closing tab or network loss | Unknown whether last request committed | Allow querying status or controlled retry |

Do not try to protect the flow by disabling the Back button, repeatedly calling `pushState`, or trapping `popstate` to lock users on the page. Those tactics hurt usability, do not prevent direct requests, and do not replace authorization checks.

"Back" buttons in the UI should express their meaning clearly. "Edit request info" differs from "Cancel transaction" and from "Start over". If cancelling changes state, use a protected intentional action—never attach revocation to a GET link.

## 8. Bfcache and pages restored from memory

Browsers can keep document state for quick restoration on Back or Forward navigation, known as the back/forward cache (bfcache). In that case, DOM, in-memory data, and form state can return without going through a normal page load.

Do not assume `Cache-Control: no-store` always eliminates this across all browsers. Chrome has implemented bfcache support for some pages using no-store under browser safety conditions. HTTP cache and bfcache are two mechanisms that must be distinguished. [Source: Chrome for Developers — bfcache and no-store](https://developer.chrome.com/docs/web-platform/bfcache-ccns).

Approach:

- Keep `Cache-Control: no-store` for sensitive responses and status endpoints.
- Minimize sensitive data stored in the DOM or frontend state.
- When a page is restored, re-verify the continuable step before allowing sensitive actions.
- All POSTs still validate independently on the backend, even if UI sync code does not run.

`pageshow` covers returning via Back or Forward; the `persisted` property indicates the page is being restored from memory. [Source: MDN — pageshow](https://developer.mozilla.org/en-US/docs/Web/API/Window/pageshow_event).

Minimal example for applications choosing to resync via navigation:

```javascript
window.addEventListener("pageshow", (event) => {
  if (event.persisted) {
    window.location.replace("/recovery/resume");
  }
});
```

`/recovery/resume` must be a safe GET endpoint: load state from the session, pick an allowed fixed route, and never consume tokens or alter credentials. It must also avoid redirect loops.

This supports UI consistency, not an authorization control. JavaScript handlers can run after part of the restored content has appeared; do not put secrets into the page expecting this event to guarantee they were never seen.

Do not use `unload`, `beforeunload`, or tab-close events as the sole condition for cancelling a transaction. Devices can power off, processes can be killed, and events may fail to fire. Server-side expiration and state must enforce lifecycle on their own.

## 9. Multiple tabs, account changes, and in-flight requests

### 9.1. Two tabs acting concurrently

Recovery cookies are usually shared across tabs within scope. If Tab A completes a transaction, Tab B may still display the stale form. If a cookie is overwritten by another flow, Tab B might even be showing the UI of an earlier transaction.

The backend must bind actions to the exact purpose, exact transaction, and accepted proof. A non-secret transaction identifier or version in the form can help detect mismatched context, though it grants no authority itself; the server must compare it against the session and current privileges.

Never infer the target account from an email displayed on the page or a user-editable query parameter. On mismatch, halt the operation and direct to a resync step rather than silently changing the password of a different account.

### 9.2. Clicking a button multiple times

Submit buttons can be disabled while a request is in flight to reduce accidental clicks and announce "Processing" status to assistive technologies. The backend must still withstand duplicate requests and races across tabs.

If a request committed but its response was lost, a well-designed retry can return the outcome of the same operation within the authorized context. Never put raw passwords, tokens, or proof into idempotency keys or status-query URLs.

### 9.3. Out-of-order responses

In SPAs, an older status-read request can arrive after a newer request and push the UI back to an earlier step. The frontend can discard stale responses via request sequence numbers or request cancellation. The backend still determines real state.

Closing a modal, switching routes, or aborting a fetch does not prove the server cancelled the action. If you need to know whether an operation finished, read state back through a safe endpoint bound to the exact session.

## 10. Opening from email, embedded browsers, and other devices

Links may open inside an email app's webview while the user wants to continue in their primary browser. Cookies across environments may not be shared.

The design should:

- Explain clearly when no continuable transaction is found in the current environment.
- Provide a way to reopen the link or start over per policy, without lowering proof requirements.
- Never put recovery sessions into URLs merely to transfer across browsers.
- Never treat matching IP or User-Agent as sufficient to transfer authority from one device to another.
- Never grant authority based on which browser opened the link first.

If the product supports cross-device handoff, it requires a dedicated protocol with linked transactions, expiration, confirmation, and replay protection. A parameter `continueOnOtherDevice=true` does not create those properties.

For passkey re-enrollment, the service's exact origin and WebAuthn scope must also be preserved. Navigating to another domain or a differently behaving webview must never become a reason to skip verification or loosen recovery privileges.

## 11. Help links, new tabs, and other windows

A recovery page should have a clear path to help without sending tokens to the target page. When opening external docs in a new tab, use:

```html
<a href="https://support.example.test/account-recovery"
   target="_blank"
   rel="noopener noreferrer">
  Open recovery guide in a new tab
</a>
```

The URL in the example contains no token or transaction data. Do not use `document.referrer` as a trusted source to determine the "back" path.

Prefer completing recovery in a top-level document on the official origin; avoid default designs requiring popups to control parent windows. If `postMessage` is strictly necessary, the receiver must verify origin, source window, and payload structure; the sender must specify the exact target origin. Never send tokens, passwords, or recovery sessions via messages to "sync navigation". [Source: MDN — postMessage and security concerns](https://developer.mozilla.org/en-US/docs/Web/API/Window/postMessage#security_concerns).

Even a "completed" notice from another window should only prompt the receiving window to re-query the backend in a valid context, never grant login authority on its own.

## 12. Ending and starting over without confusing state

The completion page must reflect outcomes confirmed by the server. It should not reveal detailed account info simply because a user visited a public URL named `complete`.

For password resets, a safe and clear approach is directing users to the standard sign-in mechanism after completion, while applying the service's session revocation and security notification policies. OWASP advises against automatically logging users in right after a reset because it increases authentication and session handling complexity. [Source: OWASP — Forgot Password, User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

Limited recovery authority must end or be revoked when no longer needed. If you want to keep showing the result, use a minimal, short-lived result state holding no remaining authority to modify credentials.

For "Start over", make clear whether the action merely returns to the first screen or cancels the current transaction. If truly cancelling, perform a CSRF-protected POST with authorization checks; do not use a GET redirect to silently wipe state.

A usable navigation flow tolerates users going back, losing connectivity, or switching tabs without resurrecting old authority. That is achieved through server-side state, controlled navigation targets, and treating browser behavior as potentially stale.
