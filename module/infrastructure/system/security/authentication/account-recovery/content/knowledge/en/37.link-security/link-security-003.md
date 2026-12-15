# Link leakage in history: Leaking recovery links through browser history

An account recovery link often carries a token that allows continuing a sensitive operation. When the token is in the URL, navigation traces can become a storage place for the secret. Others viewing history on a shared machine or obtaining browser data can find that link before the token expires.

This lesson explains the risks from browser history in password, MFA, passkey, and authenticator device recovery flows. The design goal is to reduce how long a token is present in the URL, avoid creating extra copies, and ensure a used link no longer grants privilege.

## 1. Why can a history entry become a credential?

Consider an illustrative URL:

~~~text
https://accounts.example.com/recovery/start?token=TOKEN_MINH_HOA
~~~

If the server only needs this token to accept the recovery step, whoever holds the URL has a form of bearer privilege: privilege comes from possessing the secret, not necessarily from knowing the old password. The string in the example is an illustrative placeholder, not a usable token.

A common scenario:

1. The user opens the recovery email on a shared computer.
2. The browser navigates to the page with the token in the URL.
3. Without completing the operation, the user closes the tab and leaves the machine.
4. The next person reopens the tab or finds the recovery page in history.
5. If the token is still valid and policy only requires the token, that person can continue recovery.

Impact depends on the privilege the token grants. A link to set a new password, a link to replace an MFA factor, and a link allowing new passkey registration should not be treated as equivalent. An exposed link only leads to account takeover when the remaining conditions of the flow allow it; however, browser history is not an appropriate place to store any secret in these flows.

HTTPS protects transit between legitimate endpoints. It does not make the URL disappear from the browser after the user has opened the page.

## 2. Distinguish between types of traces

The word "history" can refer to several different surfaces. They must be distinguished so the wrong mitigation is not chosen.

| Surface | Data that may appear | What to remember in design |
| --- | --- | --- |
| Tab session history | Entries for Back and Forward | Replacing the current entry does not edit all other entries |
| Profile browsing history | Visited URLs, timestamps, titles depending on browser | Do not treat page navigation APIs as tools to erase all history |
| Tab and session restore | State to reopen pages after closing or restarting | Saving and restoring behavior depends on browser and configuration |
| Browser sync | Part of browsing data synced when that feature is active | Do not assume changing the URL retracts all synced copies |
| Bookmarks, clipboard, screenshots | Copies created by users or software | The application cannot control the full lifecycle of copies |

This table is a risk model to consider, not a claim that every browser always stores all of the data types above.

Besides history, there are HTTP caches, access logs, and Referer data. They are separate data storage or transmission channels. Clearing the query in the address bar does not edit already-written access logs; setting a Referer policy does not delete a tab entry.

### Query, path, and fragment

All of the forms below place the secret into a URL that the user can see or copy:

~~~text
/recovery/start?token=TOKEN_MINH_HOA
/recovery/start/TOKEN_MINH_HOA
/recovery/start#token=TOKEN_MINH_HOA
~~~

Moving the token from query to path does not eliminate history risk. Fragments are typically handled client-side and do not travel in the HTTP request target sent to the server, but they remain part of the client-side URL and can be read by JavaScript. Therefore, fragments do not by themselves solve the problem of secrets stored in history. See [MDN: URI fragment](https://developer.mozilla.org/en-US/docs/Web/URI/Reference/Fragment).

This assessment also applies to encrypted or signed URLs. A hard-to-read string is still a reusable secret if the receiver only needs to submit that exact string.

## 3. Measures that easily create a false sense of security

### Only adding Cache-Control

~~~http
Cache-Control: no-store
~~~

This header instructs caches not to store the response. It is useful for recovery pages, but it is not a command to delete navigation history. `no-cache` has a different meaning: the response may be stored, but must be revalidated before reuse per caching rules. Do not use cache configuration as proof that the URL is no longer in history. See [MDN: Cache-Control](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Cache-Control).

### Creating a clean entry with pushState

~~~javascript
history.pushState(null, "", "/recovery/continue");
~~~

Adding a new entry can leave the entry containing the token behind it in the Back stack. Seeing a clean URL in the present does not mean the previous entry was replaced.

Under the HTML History model, `pushState` and `replaceState` serve different purposes: one adds an entry, the other replaces the current entry. This is a decisive difference when handling URLs containing tokens. See [WHATWG: History interface](https://html.spec.whatwg.org/multipage/nav-history-apis.html#the-history-interface).

### Redirecting and assuming the token disappeared

A redirect can take the user to a clean address. However, one should not conclude from that that every trace of the input URL has been removed across every browser or data store. The original URL was already used to navigate before the server responded.

Similarly, `location.replace()` can be useful when needing a navigation that replaces the current entry, but it is not a token revocation mechanism or a way to delete data outside the affected entry.

### Asking users to use private mode

This can be supplementary usage guidance for shared devices, but the system must not depend on it to protect tokens. Users may open the wrong profile, copy the URL, or leave an active recovery session on the machine. Core protection must still be performed by the application and server.

## 4. Designing a flow that removes secrets from the URL early

One architectural approach is to use a minimal intake page to extract the token from the URL and then transition to a narrowly scoped recovery session. This is a design proposal for the lesson and must be adapted to each system's verification requirements.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant S as Recovery server

    U->>B: Open link received via recovery channel
    B->>S: GET intake page
    S-->>B: Minimal HTML and protection policies
    B->>B: Hold token temporarily in memory, replace current URL
    U->>B: Choose continue
    B->>S: POST token and CSRF proof
    S->>S: Verify token, consume atomically, create restricted session
    S-->>B: Recovery session cookie and token-free result
    B->>S: Continue at clean path
~~~

### Step 1: Receive on a minimal page

This page only has components necessary for recovery. Avoid loading analytics, session replay, support widgets, or unnecessary scripts before processing the URL. If another script has already read the URL, cleaning it afterward does not retract the copy it created.

Do not place the token in the page title, error messages, or DOM attributes for debugging convenience. Avoid letting a general router automatically record the entire incoming URL before the intake code runs.

Opening the page via GET should not directly set a password, delete MFA, or register a passkey. In this approach, GET does not consume the token either; an explicit POST step exchanges it. This avoids having link visits alone break the journey, though it is not conclusive proof distinguishing humans from all types of link scanners.

### Step 2: Replace the current entry

The application reads the token, holds it temporarily in memory, and replaces the URL with a predefined same-origin path:

~~~javascript
history.replaceState(null, "", "/recovery/continue");
~~~

Do not store the token in the `state` argument. That argument is also data attached to the history entry.

`replaceState` replaces the URL and state of the current entry without loading a new document. The replacement URL must be same-origin. Therefore, after that call the browser is still displaying the intake document; the server also needs to handle `/recovery/continue` if the user actually reloads that address. See [MDN: History.replaceState](https://developer.mozilla.org/en-US/docs/Web/API/History/replaceState).

### Step 3: Exchange the token for a restricted recovery session

The server receives the token via a POST body, validates it, and decides whether to create a session. Do not put the token back into the query of the next endpoint, JSON responses, or the `Location` header.

The new session only serves the permitted purpose, such as continuing password reset. It is not a full-privilege login session. For MFA recovery or registering a replacement passkey, policy may require additional independent evidence before permitting authentication factor changes.

Moving the token into a POST body separates it from navigation URLs, but the body can still be logged by observability tools if misconfigured. This changes the data transmission location, not a license to log the secret.

### Step 4: Terminate recovery privilege

When the operation succeeds, the recovery session must lose its usage privilege. The exchanged link must also not create any new sessions. If only the URL is cleared while the server still accepts the old token, anyone holding a copy can still race against the user.

## 5. Browser-side token intake example

The snippet below illustrates URL handling and token exchange POST. It assumes the HTML has elements `continue-recovery`, `recovery-message`, and a server-issued `csrf-token` meta tag.

~~~javascript
(() => {
  const button = document.getElementById("continue-recovery");
  const message = document.getElementById("recovery-message");
  const csrf = document.querySelector('meta[name="csrf-token"]')?.content;
  button.disabled = true;

  let recoveryToken = null;

  try {
    const incoming = new URL(window.location.href);
    const candidates = incoming.searchParams.getAll("token");
    recoveryToken =
      candidates.length === 1 && candidates[0].length > 0
        ? candidates[0]
        : null;

    // Do not copy token into history.state; remove both query and fragment.
    window.history.replaceState(null, "", "/recovery/continue");
  } catch {
    recoveryToken = null;
    message.textContent = "Cannot continue. Please request a new link.";
    return;
  }

  if (!recoveryToken || !csrf) {
    recoveryToken = null;
    message.textContent = "Cannot continue. Please open a valid link.";
    return;
  }

  button.disabled = false;

  button.addEventListener("click", async () => {
    button.disabled = true;

    try {
      const response = await fetch("/recovery/exchange", {
        method: "POST",
        mode: "same-origin",
        credentials: "same-origin",
        cache: "no-store",
        headers: {
          "Content-Type": "application/json",
          "X-CSRF-Token": csrf
        },
        body: JSON.stringify({ token: recoveryToken })
      });

      if (!response.ok) {
        throw new Error("RECOVERY_EXCHANGE_FAILED");
      }

      // Server has issued the restricted recovery session cookie.
      recoveryToken = null;
      window.location.replace("/recovery/continue");
    } catch {
      recoveryToken = null;
      message.textContent =
        "Cannot continue. Please request a new link if needed.";
    }
  }, { once: true });
})();
~~~

Notable decisions in the example:

- Uses a fixed same-origin clean path, not taking arbitrary navigation targets from link parameters.
- Rejects duplicate token parameters, avoiding inconsistent interpretation across components.
- Does not use `localStorage`, `sessionStorage`, or `history.state` to keep the token across reloads.
- Only starts the POST when the user chooses to continue; does not treat a click action as a complete anti-bot control.
- Does not log URLs, tokens, request bodies, or server error details to the console.
- When the exchange result is uncertain, does not put the token back into the URL to retry.

Assigning `null` only drops the application variable reference; JavaScript here does not provide a guarantee of wiping all copies of a secret from memory.

The example does not implement the server, CSRF system, cookies, or identity verification policy. The server must still validate input data; client-side checks do not create recovery privilege.

### Reloading the page mid-flow

There are clear cases to handle:

| Reload timing | What the server has | Behavior to design |
| --- | --- | --- |
| Before token exchange succeeds | May not have a recovery session yet | Show guidance to reopen the email or request a new link; do not restore token from web storage |
| After restricted session is granted | Has a valid recovery session cookie | Continue with the session after the server verifies privilege and expiration |
| After session has ended | Session no longer has privilege | Do not allow old forms to continue performing sensitive operations |

If network drops after the server has exchanged the token but before the client receives the response, the outcome may be unclear to the client. You can route the user to the clean path to check for a session; if no usable session exists, guide them to start over. Do not re-enable a used token merely to smooth over this experience.

## 6. Mandatory protection lives on the server

### Token consumption must be atomic

Do not split "check unused" and "mark used" into two independent operations without concurrency control. Two browsers with the same URL could both pass the check.

An illustrative transaction:

~~~text
BEGIN
  Find record by token hash and lock the appropriate record.
  Verify right purpose, right account, not expired, not used.
  Verify additional verification conditions per policy.
  Mark token as exchanged.
  Create recovery session with restricted scope and expiration.
COMMIT
Only send the session cookie when the transaction has succeeded.
~~~

Conditional updates can be used instead of row locking if the database supports it and the actual count of modified rows is checked. What must be preserved is at most one successful exchange for the same single-use grant.

Tokens must be generated using a cryptographic random source, be sufficiently unpredictable, stored securely, time-limited, and invalidated after use. OWASP states these principles for forgot-password flows; they help limit damage if a copy of a link leaks. See [OWASP: Forgot Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

### A URL-clean session is still a secret

Example cookie for an HTTPS architecture:

~~~http
Set-Cookie: __Host-recovery=OPAQUE_SESSION_ID; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

The `__Host-` prefix name requires corresponding browser conditions, including `Secure`, `Path=/`, and no `Domain`. See [MDN: Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie#cookie_prefixes). `Path=/` does not restrict business privilege: the server must ensure this cookie is only accepted for the granted recovery function.

Choose session lifetime according to risk, implement CSRF protection, and validate origins appropriately for state-changing operations. The `SameSite` attribute is a supporting layer, not a replacement for the entire CSRF defense design.

Another user sitting down at the exact browser profile with a still-valid recovery session can continue the operation even if history is clean of tokens. Thus, the problem has two parts: not storing secrets in URLs and controlling remaining privileges in the session.

### Recovery with different assurance levels

For example, the system may allow an email link to proceed with setting a password but require a backup code or a separate verification process when the user wants to change MFA. Do not automatically give a password reset link the ability to delete all authentication factors.

These examples are policy choices that must be designed according to the account and the consequences of losing control; they are not a guarantee that email is always strong enough for recovery.

## 7. Limits of history cleanup

`replaceState` has an impact scope limited to the current entry. The design must assume copies may exist before the application processes the URL.

Limits to account for:

- The URL may have been copied or screenshotted by the user before code ran.
- Extensions with appropriate permissions or a compromised device can observe data outside the page's protection boundary.
- Browsers or sync services may have their own data storage behavior; the page cannot promise to retract everything.
- Another entry created earlier by the application might still contain the token.
- A page restored from old state might display stale UI; the server must still reject expired or consumed privileges.

Therefore, the security criterion is not "nobody can find any trace at all". The practical criterion is that the application actively limits trace creation, shortens exposure time, and prevents old traces from restoring terminated privileges.

If a still-valid link is suspected of leaking, clearing client-side history is not enough. The system must revoke the related recovery privilege and handle resulting sessions based on evidence, while avoiding putting the token back into incident reports.

## 8. Trade-offs to explain to users

Early URL cleanup can prevent users from continuing after a reload prior to session creation. Messaging should clearly explain how to return to the journey, such as reopening the email or requesting a new link. Do not re-embed the secret into the URL to preserve reload convenience.

For shared devices, the UI should remind users to complete or exit the recovery flow before leaving the machine. An exit button must terminate the session on the server, not merely navigate to another page.

If the system needs to avoid putting secrets into URLs from the start, consider a link that only opens a code-entry page and sends the code via an appropriate channel. This approach changes the UX and code-guessing defense model; the code is still a secret and still needs expiration, attempt limits, and binding to the right transaction.

The desired outcome of the design is: users navigate recovery pages with clean addresses; tokens serve only a controlled exchange step; and old history cannot re-grant privilege after the flow has ended.