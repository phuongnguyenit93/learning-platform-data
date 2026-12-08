# Authentication UI — authentication interface between website and browser

> **Chapter:** Authentication browser  
> **Objective:** Distinguish application-built login interfaces from browser/OS-managed authentication interfaces; understand how password managers, autofill, HTTP authentication, passkeys/WebAuthn, and FedCM present choices to users; design browser-compatible forms; mitigate phishing, clickjacking, and UI redressing; test authentication flows in real browsers.

## 1. What is Authentication UI?

Authentication UI is the user interface through which a user interacts with an authentication mechanism. In a web application, this experience can involve several distinct interfaces:

- Login forms built by the website.
- Autofill and password-saving prompts provided by the browser's password manager.
- HTTP authentication dialogs displayed by the browser after a challenge response.
- Passkey pickers or authenticator confirmations mediated by the browser/operating system.
- FedCM account chooser or consent UI in federated login flows via an identity provider.
- OTP entry, device confirmation, or account recovery interfaces built by the application.

These interfaces have different trust boundaries. The website controls the HTML form and page content. The browser controls the address bar, certain credential popups, the password manager, and the WebAuthn flow. The operating system or authenticator may display biometric/PIN confirmation steps.

A secure application must make clear which part is the website's interface and which part is provided by the browser/OS. Never imitate browser UI to trick users into believing a web page is a trusted system dialog.

## 2. Three UI layers in a single sign-in

An authentication flow typically involves three layers:

| Layer | Who controls it? | Examples |
| --- | --- | --- |
| Application UI | Website/app | Username/password form, login button, error messages, MFA page |
| Browser-mediated UI | Browser | Password autofill, save password prompt, passkey picker, HTTP auth dialog, FedCM |
| Platform authenticator UI | OS or authenticator device | Face/fingerprint, device PIN, security key confirmation |

Example with passkeys:

1. The website shows a "Sign in with passkey" button or a username input supporting conditional mediation.
2. The website asks the backend to generate a challenge.
3. The browser locates credentials matching the relying party.
4. The browser/OS displays the passkey selector and user verification UI.
5. The authenticator signs the authentication data.
6. The website sends the assertion to the backend for verification.

The website does not receive raw biometric data. It receives the cryptographic result and required verification details for the server to check.

## 3. UI trust boundaries

Users need to recognize which website they are interacting with and what kind of action is being requested.

Principles:

- The address bar and origin indicator belong under browser control.
- Websites cannot read or modify the address bar contents using JavaScript.
- Browser UI and OS prompts may vary by OS, browser, version, and device.
- A website must not pretend that an HTML modal is a browser security dialog.
- Password managers or passkey pickers should only be triggered via supported API/HTML flows.
- The server must verify credentials; a polished UI or an "authenticated" client-side state is not proof.

Do not place fake padlock icons next to a form to claim a connection is secure. HTTPS and certificate status are indicated by the browser; a website should only clearly explain that the connection is protected by HTTPS.

## 4. Login forms compatible with password managers

Browsers and password managers rely on HTML structure, labels, names, and autocomplete attributes to recognize login forms.

Basic form example:

```html
<form method="post" action="/login">
  <label for="username">Username or email</label>
  <input
    id="username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="password">Password</label>
  <input
    id="password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Log in</button>
</form>
```

Helpful attributes:

- Labels properly associated with inputs.
- Each field has a stable `name` for server submission.
- Username uses `autocomplete="username"`.
- Login password uses `autocomplete="current-password"`.
- The form uses POST over HTTPS and the server handles authentication.
- Do not block pasting or autofill.

Do not rely on hiding fields or constantly randomizing input names to block password managers. Those tricks usually degrade UX and encourage users to choose weak passwords or store them unsafely.

## 5. Commonly used autocomplete tokens

HTML defines autocomplete tokens to help browsers understand field purposes:

| Token | Purpose |
| --- | --- |
| `username` | Account name/email used for login |
| `current-password` | Current password when signing in |
| `new-password` | New password when registering/changing passwords |
| `one-time-code` | Single-use verification code |
| `webauthn` | Hints WebAuthn/passkey credentials in supported flows |

Password change example:

```html
<form method="post" action="/account/password">
  <label for="current-password">Current password</label>
  <input
    id="current-password"
    name="currentPassword"
    type="password"
    autocomplete="current-password"
    required
  >

  <label for="new-password">New password</label>
  <input
    id="new-password"
    name="newPassword"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Update password</button>
</form>
```

Autocomplete tokens do not grant permissions and do not authenticate users on their own. They are semantic hints for browsers, password managers, and assistive technologies.

## 6. Do not use autocomplete=off as a security measure

Some applications attempt to disable password managers with:

```html
<input type="password" autocomplete="off">
```

This is not a reliable protection mechanism. Browsers or password managers may still offer save/autofill capabilities in certain cases, and obstructing password managers can lower password quality.

Protect passwords with:

- HTTPS.
- CSRF protection for session-based forms.
- Proper server-side password hashing.
- Rate limiting and credential stuffing detection.
- MFA/passkeys when appropriate.
- Never logging passwords or sensitive request bodies.
- Session rotation after login.

Autocomplete only describes field semantics. It does not replace server security.

## 7. Password manager UI and password-saving behavior

Browsers/password managers may:

- Suggest saved accounts.
- Fill username/password.
- Prompt the user to save credentials after login.
- Offer to update a saved password after a password change.
- Generate random passwords when users register or change passwords.

Websites do not control the exact timing or appearance of password-saving prompts. Different browsers may recognize forms and display UI differently.

Design to support password managers:

- Use standard HTML forms.
- Keep username/password fields with stable labels and names.
- Use accurate autocomplete tokens.
- Do not split passwords across multiple inputs unless a special evaluated requirement demands it.
- Do not block paste, autofill, or password generation.
- After changing a password, return a clear success response so the browser can detect the update flow.

Never ask users to copy passwords to the clipboard or send passwords over chat/email to complete login.

### Credential Management API

Some browsers support the Credential Management API so websites can interact in a controlled way with saved credentials, such as `navigator.credentials.get()` or `navigator.credentials.store()`. The API may support retrieving a `PasswordCredential` or storing credentials after a successful login, depending on browser and platform.

This is an enhancement integration, not a prerequisite for password managers to work. API support and UI behavior vary unevenly; feature-detect, consult target browser documentation, and always keep a standard HTML form as the baseline. Never demand broad permissions from users just to enable autofill.

## 8. Showing and hiding passwords

A show/hide password button can help users enter passwords accurately, especially on mobile devices. This button must be a real button and not submit the form accidentally:

```html
<label for="login-password">Password</label>
<input
  id="login-password"
  name="password"
  type="password"
  autocomplete="current-password"
>
<button
  type="button"
  id="toggle-password"
  aria-pressed="false"
  aria-controls="login-password"
>
  Show password
</button>
```

```js
const passwordInput = document.querySelector("#login-password");
const toggleButton = document.querySelector("#toggle-password");

toggleButton.addEventListener("click", () => {
  const show = passwordInput.type === "password";
  passwordInput.type = show ? "text" : "password";
  toggleButton.setAttribute("aria-pressed", String(show));
  toggleButton.textContent = show ? "Hide password" : "Show password";
});
```

Never log password values to the console, analytics, telemetry, or unnecessary DOM attributes. The show password button needs accessible state and must not leak passwords via logs.

## 9. OTP and verification code UI

One-time passcodes (OTP) are typically entered in a single field:

```html
<label for="otp">Verification code</label>
<input
  id="otp"
  name="otp"
  type="text"
  inputmode="numeric"
  autocomplete="one-time-code"
  pattern="[0-9]{6}"
  maxlength="6"
  required
>
```

`autocomplete="one-time-code"` helps browsers or operating systems autofill matching codes on supported platforms. It does not prove the code is valid; the server must verify the code, expiration, and attempt count.

OTP UI design:

- Show the code's purpose and delivery channel (email/SMS/authenticator app).
- Do not display the full phone number/email unless needed; mask the details.
- Provide clear expiration times and resend instructions.
- Rate limit resends and verifications on the server.
- Never reveal sent codes in error messages or logs.
- Allow pasting the entire code.
- Avoid forcing users to type into individual single-digit boxes if that breaks autofill and paste.

## 10. HTTP authentication dialog

HTTP authentication is a mechanism where the browser displays an authentication interface based on a challenge response from the server.

Server example:

```http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Basic realm="Internal tools"
```

The browser may display a dialog prompting for username/password. This UI is controlled by the browser; the website cannot directly style or customize it with HTML/CSS.

Key points:

- `401 Unauthorized` accompanied by an appropriate challenge can trigger the browser's authentication UI.
- Basic authentication Base64-encodes `username:password` in a header, which is not cryptographic encryption; use only over TLS.
- Browsers may cache credentials and automatically resend them in subsequent requests.
- Logout and clearing cached credentials behave differently across browsers; do not rely on a redirect to guarantee the browser forgets the password.
- HTTP auth dialogs offer limited UX and can easily be confused with browser prompts.

For general consumer applications, login forms or passkey flows usually provide better UX control than HTTP Basic Auth. If using HTTP authentication for internal tools, ensure TLS, network access policies, and appropriate credential lifecycles.

## 11. Distinguishing 401 and 403 in UI

These two response codes generally have different meanings:

| Status | General meaning | Appropriate UI |
| --- | --- | --- |
| `401 Unauthorized` | Request is not validly authenticated or needs credentials | Prompt to log in/re-authenticate |
| `403 Forbidden` | Server understood the request but denies access permissions | Inform of insufficient permissions or instruct to contact admin |

Do not turn every error into "wrong password". Locked accounts, expired sessions, insufficient permissions, or MFA requirements may need different handling.

At the same time, avoid revealing too much information that lets attackers perform user enumeration. Use generic messages for wrong username/password, while post-authentication UI can give clearer instructions so users can recover access safely.

## 12. Browser-mediated passkey UI

A passkey is a WebAuthn credential bound to a relying party (RP). The browser coordinates with a platform authenticator or security key so the user can select and verify a credential.

The website receives neither passwords nor biometric data. Instead, the website receives a signed assertion to send to the server for verification.

A sign-in flow:

1. User chooses "Sign in with passkey".
2. Client fetches the challenge and request options from the backend.
3. Client calls `navigator.credentials.get({ publicKey })`.
4. Browser/OS displays the passkey picker or authenticator confirmation.
5. Authenticator creates the assertion.
6. Client sends the assertion to the backend.
7. Backend verifies challenge, origin, RP ID, signature, and user verification state.
8. Server creates a new session after authentication succeeds.

Browser/OS UI can vary. Websites should simply explain the action and handle the outcome; never try to mimic biometric confirmation UI.

## 13. Relying Party ID and origin binding

WebAuthn binds credentials to an RP ID and verifies the origin during the ceremony. This makes passkeys far more phishing-resistant than traditional passwords.

Concepts:

- **RP ID:** Relying party domain to which the credential is bound.
- **Origin:** Scheme, host, and port of the page performing the ceremony.
- **Challenge:** Random, single-use value generated by the server.
- **Authenticator data:** Data containing the RP ID hash, flags, and related information.
- **Client data:** Client payload containing challenge, origin, and ceremony type.

The server must verify:

- The challenge matches the pending login session and is unused.
- The origin matches the application's allowlist.
- The RP ID hash matches the expected RP ID.
- The signature is valid against the registered public key.
- The user verification flag complies with policy if required.
- The credential belongs to the identified user/account.

Do not rely merely on the browser displaying a passkey picker. Backend verification is the decisive step.

## 14. Conditional UI for passkeys

Some browsers support conditional mediation: passkeys can appear in autofill suggestions when the user focuses the username field, instead of always opening a separate modal immediately on page load.

HTML:

```html
<label for="passkey-username">Email</label>
<input
  id="passkey-username"
  name="username"
  autocomplete="username webauthn"
>
```

Illustrative JavaScript:

```js
async function startConditionalPasskeyLogin(requestOptions) {
  if (!navigator.credentials || !window.PublicKeyCredential) {
    return null;
  }

  if (!PublicKeyCredential.isConditionalMediationAvailable) {
    return null;
  }

  const available =
    await PublicKeyCredential.isConditionalMediationAvailable();

  if (!available) return null;

  try {
    return await navigator.credentials.get({
      publicKey: requestOptions,
      mediation: "conditional",
    });
  } catch (error) {
    if (error.name === "AbortError" || error.name === "NotAllowedError") {
      return null;
    }
    throw error;
  }
}
```

`requestOptions` must be generated and returned securely by the backend; the example above only illustrates starting the conditional flow. Never generate static challenges in JavaScript.

Conditional mediation is not uniformly supported across all browsers and platforms. Feature-detect, preserve an alternative sign-in path, and test on target browsers.

## 15. User verification and OS interfaces

Authenticators may require user verification via PIN, biometrics, or another local method, depending on device and configuration.

Key points:

- The browser/OS mediates the verification UI.
- The website does not receive fingerprint images, face scans, or device PINs.
- Ceremony results can indicate via flags whether user verification occurred.
- The server must check the flag per system policy.
- User verification does not imply authorization for every business action.

For example, an application may require user verification for sensitive actions such as changing an email or adding a payment method. The server must bind the assertion to the challenge of that exact action, never treating an old login as infinite confirmation.

## 16. FedCM and browser-managed account choosers

Federated Credential Management (FedCM) is an API that lets the browser mediate federated sign-in between a relying party and an identity provider. Instead of relying entirely on iframes or third-party cookies, the browser can display an account chooser and provider details per supported flows.

Goals:

- Clarify which website is requesting sign-in.
- Let users select accounts/providers through browser-controlled UI.
- Reduce certain tracking mechanisms or third-party cookie dependencies.
- Provide an identity-sharing flow with browser participation.

FedCM does not authenticate the user at the relying party's backend on its own. The server must still verify tokens/assertions issued by the identity provider: issuer, audience/client ID, signature, expiry, nonce, and required claims.

FedCM APIs, UI, and browser support evolve over time and across platforms. Consult target browser documentation, feature-detect, and provide safe fallbacks. Do not build production flows assuming every browser displays the exact same account chooser.

## 17. Do not imitate browser or OS authentication UI

A malicious website could build modals imitating:

- Browser password prompt dialogs.
- Biometric confirmation windows.
- Password manager popups.
- Identity provider account choosers.
- Address bars or certificate warnings.

This is UI spoofing/phishing. Legitimate websites should avoid creating experiences mimicking browser chrome or OS prompts.

Principles:

- Use official APIs to trigger passkey, WebAuthn, or FedCM UI.
- Keep brand and app UI clearly identifiable as belonging to the website.
- Never draw fake address bars or fake certificate icons.
- Never ask users to re-enter passwords inside modals mimicking the browser.
- Instruct users to check the domain in browser UI if phishing signs appear.
- Never request passwords, OTPs, or recovery codes via support chat.

## 18. Clickjacking and UI redressing on login pages

Attackers can embed a login page in an iframe and overlay transparent layers or decoy buttons to trick users into misclicking. On authentication pages, clickjacking can cause users to:

- Click sign-in or accept unintended account linking.
- Enable camera/microphone or grant unexpected permissions.
- Add a passkey or alter authentication methods.
- Confirm transactions or account security changes.

If the page does not need embedding, use CSP:

```http
Content-Security-Policy: frame-ancestors 'none'
```

If allowing only a trusted portal:

```http
Content-Security-Policy: frame-ancestors 'self' https://portal.example.com
```

`frame-ancestors` controls which ancestors are allowed to embed the document. This is the right directive against clickjacking; `frame-src` controls frames loaded by the page and does not replace `frame-ancestors`.

`X-Frame-Options` can be used as a compatibility layer for legacy browsers:

```http
X-Frame-Options: DENY
```

Do not rely on JavaScript frame-busting as the sole defense. CSP headers must be sent by the server and verified on the final response.

## 19. Login CSRF and account confirmation

Login CSRF is a situation where an attacker causes a victim's browser to log into an attacker-controlled account. Afterwards, the victim may unknowingly enter personal data into that account.

Defenses for login flows:

- Use CSRF tokens or appropriate login CSRF mitigations.
- Check Origin/Fetch Metadata per server policy.
- Never change state with GET.
- Rotate session ID after authentication.
- Clearly display the currently signed-in account upon success.
- Consider re-confirmation when linking identity providers or switching accounts.

A properly styled login form is not enough to prevent CSRF. The server must verify requests and manage sessions correctly.

## 20. Error feedback without leaking account details

Overly detailed messages can help attackers enumerate emails/usernames:

- "This email exists, but the password is wrong."
- "This account is not registered."
- "This account is locked after 5 wrong attempts."

During sign-in, a generic message can be used:

```text
Unable to sign in with the provided details. Please check and try again or recover your account.
```

Once identity is authenticated to an appropriate level, the UI can offer more specific guidance. Never reveal account status to unauthenticated parties.

Messages should be helpful without creating an oracle for username enumeration. Server-side rate limiting and monitoring remain necessary.

## 21. Accessibility and authentication UI states

Authentication UI often appears when users are stressed or acting quickly. The interface must support keyboards, screen readers, and mobile devices.

Checklist:

- Labels linked to inputs via `for`/`id`.
- Errors associated with fields via `aria-describedby`.
- Focus moves to the error summary or first field needing correction.
- Loading and result states have appropriate live regions.
- Show/hide password buttons have accessible names and states.
- Never use color as the sole indicator.
- Allow pasting passwords, OTPs, and recovery codes.
- Do not clear all fields automatically upon an unrelated error.
- Avoid overly short timeouts that discard what the user is typing.

Example status message:

```html
<p id="login-status" role="status" aria-live="polite"></p>
```

Never announce passwords or OTPs via live regions, titles, tooltips, or console logs.

## 22. Post-login session UI

Authentication UI does not end at the submit button. After logging in, the application needs to reflect session status and provide a safe way to end it.

Include:

- Current account name/details at an appropriate level.
- Logged-in or session-expired status.
- A clear logout button.
- A device/session management page if supported by the product.
- Notifications when re-authentication is required.
- Guidance for account recovery and updating authentication methods.

Logout must be processed on the server to revoke sessions/cookies properly; merely clearing UI content or navigating to the login page is insufficient.

When a session expires, avoid redirect loops or automatically resubmitting old forms. Notify the user, preserve non-sensitive data if possible, and prompt for re-authentication via a safe flow.

## 23. UI for step-up authentication

Certain actions require re-verification even when the user is already logged in:

- Changing recovery email or phone number.
- Creating or removing passkeys.
- Disabling MFA.
- Viewing or generating recovery codes.
- Performing sensitive transactions.

The UI needs to state clearly:

1. Which action is being confirmed.
2. Why re-authentication is needed.
3. Which verification methods are accepted.
4. What the user can do if verification fails.
5. When the action will complete.

The server must bind the challenge/re-authentication result to the exact action and lifetime. Never trust a frontend boolean like `isReauthenticated = true` as proof.

## 24. Example login form with accessible notifications

```html
<form id="login-form" method="post" action="/login">
  <label for="login-user">Email</label>
  <input
    id="login-user"
    name="username"
    type="email"
    autocomplete="username"
    aria-describedby="login-error"
    required
  >

  <label for="login-pass">Password</label>
  <input
    id="login-pass"
    name="password"
    type="password"
    autocomplete="current-password"
    aria-describedby="login-error"
    required
  >

  <p id="login-error" role="alert"></p>
  <p id="login-status" role="status" aria-live="polite"></p>

  <button type="submit">Log in</button>
</form>
```

The server should return appropriate responses and error states. Never put passwords in query strings, URL fragments, or client-side analytics.

If building an SPA, still maintain form semantics, keyboard submission, CSRF tokens, and safe response handling. Never use a JavaScript-only click handler that breaks standard submit behavior relied upon by browsers and password managers.

## 25. Testing Authentication UI

Practice on staging with test accounts. Never use real user passwords or OTPs.

### Step 1 — Check form semantics

Open DevTools → Elements. Verify:

- Labels and inputs are properly associated.
- Field names are stable.
- `autocomplete` tokens are accurate.
- Form `method`/`action` use HTTPS and POST properly.
- No passwords/tokens appear in URLs.

### Step 2 — Check password manager

Using a test browser profile:

- Save a lab credential.
- Reload the login page.
- Verify autofill suggestions.
- Log in successfully and observe save/update prompts if supported by the browser.
- Test pasting passwords and long passwords.

Prompt behavior varies by browser; do not treat the absence of a prompt as an authentication bug.

### Step 3 — Check OTP

Test autofilling/pasting a lab code. Verify the server enforces attempt limits, expiry, and resend limits. Ensure OTPs never appear in console logs or analytics.

### Step 4 — Check passkey UI

On a supporting browser/platform:

- Create a lab credential for the RP ID.
- Trigger the passkey button or conditional mediation.
- Verify the browser/OS picker.
- Cancel the prompt and verify the UI handles `AbortError`/`NotAllowedError`.
- Send the assertion to the test backend to verify challenge/origin/RP ID/signature.

### Step 5 — Check iframe/clickjacking

Embed the login page in a different lab origin. Verify CSP `frame-ancestors` blocks it if embedding is not allowed by the product.

### Step 6 — Check HTTP auth if used

Observe `401` and `WWW-Authenticate` responses. Verify the browser dialog, credential caching, and post-logout behavior on target browsers.

### Step 7 — Check accessibility

Navigate the form, errors, show/hide password, and OTP using only the keyboard. Verify focus, labels, ARIA status, and screen reader output.

## 26. Common error diagnostics

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Password manager fails to detect form | Missing labels/names/autocomplete or unusual markup | Use standard HTML forms and proper tokens |
| Browser shows no save prompt | Browser policy, credential flow, or user settings | Check saved credentials in test profile; do not force prompts |
| Autofill fills wrong field | Ambiguous tokens or field names | Assign `username`/`current-password`/`new-password` accurately |
| OTP does not autofill | Missing `one-time-code` or unsupported platform | Allow pasting and manual entry |
| Passkey picker does not appear | Unsupported API, wrong RP ID/origin, or bad request options | Feature-detect and inspect backend challenge |
| WebAuthn returns `NotAllowedError` | User canceled, timeout, no matching credential, or policy | Offer alternatives and do not loop prompts endlessly |
| Conditional UI does not work | Browser/platform lacks mediation support | Provide a standard passkey button as fallback |
| Unexpected HTTP auth dialog appears | Endpoint returned `401` + `WWW-Authenticate` | Check server challenge and routing |
| Login page gets embedded | Missing `frame-ancestors` or overly broad allowlist | Send appropriate CSP `frame-ancestors` |
| UI says login succeeded yet API still returns 401 | Bad frontend state or cookie/session not set | Inspect responses, cookies, and server sessions |
| Error reveals account existence | Overly detailed user/password messages | Use generic responses and rate limits |
| Logged out yet immediately logged back in | Session not revoked or browser autofilled saved credentials | Revoke session on server and clarify autofill uses saved credentials |

## 27. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "All authentication UI is drawn by the website." | Password managers, HTTP auth, passkey pickers, and FedCM have browser/OS-mediated UI. |
| "A website can control the address bar." | The browser retains control of browser chrome and origin indicators. |
| "`autocomplete="off"` protects passwords." | It is not a reliable security control and can hinder password managers. |
| "Passkeys send fingerprints to the server." | Authenticators perform verification locally; the server receives signed assertions. |
| "Browser showing a passkey means the backend already authenticated." | The backend still has to verify challenge, origin, RP ID, signature, and user binding. |
| "FedCM automatically creates the application session." | The relying party must verify tokens/assertions and create its own session. |
| "CORS protects WebSocket authentication." | WebSocket signaling requires Origin validation, authentication, and CSWSH defense. |
| "Browser-like modals make UI look more trustworthy." | Browser-imitation UI can be phishing; use official browser APIs. |
| "Logout only needs to redirect to the login page." | The server must revoke the session; the browser may still retain saved credentials in the password manager. |
| "One reauth protects every action forever." | Step-up results must be bound to the exact action, challenge, and lifetime. |

## 28. Authentication UI design checklist

- Distinguish application UI, browser-mediated UI, and OS authenticator UI.
- Use HTTPS and HTML forms with clear labels/names/autocomplete.
- Use `current-password`, `new-password`, `username`, `one-time-code`, and `webauthn` appropriately.
- Do not block password managers, autofill, paste, or password generation.
- Do not use `autocomplete="off"` as a security measure.
- Never log passwords, OTPs, recovery codes, access tokens, or sensitive assertions.
- Use POST/HTTPS; never place credentials in URLs.
- Use official browser APIs for WebAuthn/passkeys and FedCM.
- Backend generates challenges and verifies origin, RP ID, signature, and nonce/token.
- Keep fallbacks when browsers/platforms do not support newer features.
- Never imitate browser chrome, password manager popups, or OS biometric prompts.
- Use CSP `frame-ancestors` to prevent clickjacking.
- Protect login forms with CSRF controls and session rotation.
- Balance helpful error messages with user enumeration prevention.
- Design OTPs, errors, focus, and states accessibly.
- Revoke server-side sessions on logout or account security events.
- Bind step-up authentication to the exact action and lifetime.
- Test password managers, passkeys, HTTP auth, iframes, and accessibility on target browsers.

## 29. Self-check questions

1. How does application UI differ from browser-mediated UI?
2. Why can a website not alter or authenticate users via the address bar?
3. Which autocomplete tokens are appropriate for username, current password, new password, and OTP?
4. Why is `autocomplete="off"` not a security measure?
5. How does the browser handle password manager save/autofill UI?
6. Which response triggers an HTTP authentication dialog?
7. Which transport condition does Basic authentication require?
8. Which component mediates the passkey picker?
9. What do RP ID and origin allow the backend to verify?
10. How does conditional mediation differ from a regular passkey button?
11. How does FedCM enable the browser to participate in federated login?
12. Why should browser/OS authentication UI never be imitated?
13. How does `frame-ancestors` protect login UI from clickjacking?
14. Why do login forms still need CSRF protection?
15. How must step-up authentication be bound to actions and lifetimes?

**Takeaway:** Authentication UI consists of website-provided UI and browser/OS-mediated UI. Standard HTML forms enable password managers to function; WebAuthn/passkeys and FedCM use browser-mediated UI to reduce entering credentials on spoofed pages. Websites do not control browser chrome and must never imitate system prompts. The backend must always verify challenges, origins, credentials, and permissions, while protecting logins with HTTPS, CSRF controls, session lifecycle management, clickjacking defenses, and appropriate error messages.
