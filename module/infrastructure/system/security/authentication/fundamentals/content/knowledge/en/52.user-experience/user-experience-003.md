# Password manager support: designing compatible and secure sign-in flows

A password manager is a tool that helps users generate, store, fill, and sync sign-in credentials. It may be built into a browser, operating system, or mobile device, or run as a standalone application or extension. When properly supported, password managers help users adopt long, unique passwords per service, reduce password reuse, and minimize typing errors.

For authentication systems, supporting password managers is part of a secure sign-in experience. A form without clear labels, dynamically recreated inputs, disabled autocomplete, blocked paste, or multi-step sign-in flows lacking semantics can prevent the tool from recognizing fields. Users then tend to pick easier-to-remember passwords, reuse passwords, or store secrets in less secure places.

This lesson explains how to design forms and flows for registration, sign-in, password change, MFA, and passkeys so common password managers work smoothly. The focus is on helping browsers and credential managers recognize context accurately while protecting trust boundaries, credentials, and sessions in **SECURITY_AUTHENTICATION_FUNDAMENTALS**.

## Learning Objectives

After this lesson, learners can:

- Explain the role and limitations of password managers in the credential lifecycle.
- Design sign-in, registration, password change, and recovery forms with proper HTML semantics.
- Use `autocomplete`, `name`, `type`, and `label` attributes for their intended purposes.
- Allow generating, pasting, autofilling, and using long, complex, or Unicode passwords.
- Integrate password manager experiences with MFA, OTP, and passkeys.
- Identify designs that break autofill or cause users to expose secrets.
- Test compatibility across browsers, mobile devices, and different authentication flows.
- Evaluate the experience based on task completion and user protection rather than detecting which tool users run.

## 1. What is a password manager?

A password manager is software that manages authentication secrets instead of relying on user memory. Depending on the product, it can:

- Generate random passwords of appropriate length and character sets.
- Store usernames, passwords, website addresses, and account metadata.
- Fill sign-in credentials into forms.
- Sync password vaults across devices.
- Warn about weak, reused, or breached passwords.
- Store passkeys, OTP codes, recovery codes, or secure notes.
- Support controlled credential sharing within teams or families.

A password manager can be a built-in feature of a browser, OS, or mobile device, or a third-party application. Some tools use extensions to recognize form fields; others rely on platform autofill mechanisms. Implementations vary, so websites should provide standard semantics rather than depending on vendor-specific behaviors.

### 1.1. Where do password managers sit in the trust boundary?

A typical flow:

1. The user opens the official website or application.
2. The browser or OS identifies the origin and the form.
3. The password manager selects credentials matching the website and fills the fields.
4. The user confirms sign-in.
5. The app sends credentials over TLS to the server.
6. The server verifies the credentials and creates a session or returns the authentication result.

Password managers generally store secrets in the user’s private vault or the provider’s sync service. The website does not need to know which product the user uses and must never request access to that vault.

Key boundaries:

- The password manager controls saving and filling credentials on the user side.
- The website controls the origin, forms, transport, credential verification, and session creation.
- An identity provider may perform authentication on a separate origin.
- The browser and OS decide how to display, suggest, and fill information.
- The server must assume all submitted data is untrusted until verified.

There is no reliable standard mechanism for a website to accurately identify which password manager a user uses. Do not build security policies based on extension detection, user-agent sniffing, or autofill behavior.

### 1.2. Which risks do password managers reduce?

| Risk | How password managers help | Limitations to understand |
|---|---|---|
| Password reuse | Generate and store unique passwords per service | Users may still pick duplicate passwords manually or skip the tool |
| Weak passwords | Generate long random strings | Server policy must still accept good passwords without truncation |
| Forgotten passwords | Store and retrieve credentials | Losing vault access still requires the service’s recovery flow |
| Phishing | Can bind credentials to website/origin and refuse to fill elsewhere | Not all tools offer equal protection; users can still type into fake pages |
| Entry errors | Autofill and paste support | Non-semantic forms or unusual flows can break autofill |
| Password breaches | Some tools warn about exposed or duplicate passwords | Does not replace breach monitoring, MFA, server hardening, or incident response |

### 1.3. Password managers do not replace server-side authentication

The server must still:

- Protect stored passwords using dedicated password hashing, unique salts, and appropriate parameters.
- Rate-limit login attempts and defend against credential stuffing.
- Verify MFA or passkeys according to policy.
- Protect session cookies, tokens, and CSRF defenses.
- Support secure password changes, session revocation, and account recovery.
- Never write raw passwords or tokens to logs.

Having a browser autofill a password does not make that password more trustworthy. Every credential must be verified under the same server-side policy.

## 2. Design principles for compatibility

Websites that support password managers well typically share these traits:

1. Use standard HTML elements for username and password.
2. Provide visible labels, stable `name` attributes, and context-accurate `autocomplete`.
3. Keep inputs inside clearly structured forms.
4. Allow pasting, autofill, and long passwords.
5. Do not alter user-entered values by trimming, truncating, or changing characters outside published policy.
6. Do not use JavaScript to hide fields or masquerade another input type.
7. Keep the sign-in origin stable and recognizable.
8. Allow password managers to work alongside MFA and passkeys.
9. Provide helpful error messages without revealing whether an account exists.
10. Test with real tools and platforms.

### 2.1. Semantics matter more than tool-specific tricks

Password managers may use several signals to recognize fields:

- The `type` attribute.
- The `name` and `id` attributes.
- Labels bound to the input.
- Placeholders and surrounding text.
- The `autocomplete` attribute.
- Field position within the form.
- Origin, action, and navigation context.
- History of saved credentials for the website.

Never rely on a single signal. For example, setting only a “Password” placeholder without a label hurts accessibility and can confuse autofill. A generic field name like `field1` likewise fails to convey role to the browser.

## 3. Designing sign-in forms

### 3.1. Use context-accurate autocomplete

Common values for sign-in forms:

| Field | Suggested attribute | Purpose |
|---|---|---|
| Username or email | `autocomplete="username"` | Indicates this is the identifier used to sign in |
| Current password | `autocomplete="current-password"` | Indicates the field accepts an existing password |
| OTP code | `autocomplete="one-time-code"` | Allows the platform to suggest one-time codes |

Example:

~~~html
<form action="/login" method="post">
  <label for="login-username">Email or username</label>
  <input
    id="login-username"
    name="username"
    type="text"
    autocomplete="username"
    required
  >

  <label for="login-password">Password</label>
  <input
    id="login-password"
    name="password"
    type="password"
    autocomplete="current-password"
    required
  >

  <button type="submit">Sign in</button>
</form>
~~~

If the identifier must be an email, `type="email"` with `autocomplete="username"` can be used. If users can sign in with either a username or an email, `type="text"` is usually more appropriate so email formatting is not enforced unnecessarily.

### 3.2. Keep forms and input fields stable

- Each input needs a stable, meaningful `id` and `name`.
- Labels must bind to inputs via `for` and `id`.
- Use `type="password"` for password fields.
- Use a clear sign-in form with a real submit button.
- Do not rotate `name` or `id` on every render.
- Do not create decoy password fields to trick autofill.
- Do not store password copies in hidden inputs.
- Do not detach inputs from the form via JavaScript unnecessarily.
- Do not replace the input value with a client-encoded string before submission, unless part of a specifically designed and analyzed authentication protocol.

Consistent form structure helps tools identify fields and reduces errors when users sign in with keyboards, screen readers, or autofill.

### 3.3. Do not block paste or autofill

Do not disable the following behaviors:

- Pasting a password from a password manager.
- Pasting a password from the clipboard.
- Selecting and filling credentials suggested by the browser.
- Using OS keyboards or autofill mechanisms.

Do not use JavaScript events to block paste, clear autofilled values, or force character-by-character typing. These behaviors do not make passwords stronger and may push users toward memorable, weaker passwords.

### 3.4. Avoid disabling autocomplete

Do not set `autocomplete="off"` on username and password fields to block password managers. Browsers may still allow saving or filling passwords, but that configuration strips semantic signals and can harm accessibility.

Use specific values such as `username`, `current-password`, `new-password`, or `one-time-code` depending on the field. Disable autocomplete only for data that genuinely should not be autosuggested, after evaluating requirements and browser behavior.

### 3.5. Do not truncate passwords

Common mistakes:

- Setting `maxlength` too low.
- Truncating strings on the server under legacy limits.
- Allowing only a small character subset.
- Silently stripping leading or trailing whitespace.
- Converting uppercase to lowercase.
- Inconsistently normalizing Unicode.
- Blocking characters generated by password managers.

If a length limit is needed to protect resources, choose a sufficiently generous limit, publish it clearly, and enforce it consistently on client and server. Never silently truncate passwords; users may assume the system stored the full string while the server verifies a different one.

## 4. Designing registration and new password creation

When users register or change passwords, password managers must recognize that the fields create a new credential so they can suggest a strong password and save it upon submission.

### 4.1. Use autocomplete="new-password"

Example:

~~~html
<form action="/register" method="post">
  <label for="new-username">Email</label>
  <input
    id="new-username"
    name="username"
    type="email"
    autocomplete="username"
    required
  >

  <label for="new-password">Create password</label>
  <input
    id="new-password"
    name="password"
    type="password"
    autocomplete="new-password"
    required
  >

  <label for="confirm-password">Confirm password</label>
  <input
    id="confirm-password"
    name="passwordConfirmation"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Create account</button>
</form>
~~~

`autocomplete="new-password"` tells the browser that this field is for creating or setting a new password. It helps password managers distinguish a new password from an existing one.

### 4.2. Avoid obstructive password rules

A good policy should:

- Accept long passwords and passphrases.
- Allow printable characters and spaces with consistent handling.
- Avoid arbitrary character-composition rules without a clear risk basis.
- Check against common or breached passwords using an appropriate blocklist.
- Avoid periodic password rotation without evidence of compromise or specific policy requirements.
- Not set an overly low maximum length.
- Not silently modify user-entered strings.

If the system handles Unicode, clearly define how length is measured and how encoding is processed. Do not normalize in one layer and skip normalization in another. The exact user-entered string must be processed consistently across registration, sign-in, password change, and re-verification.

### 4.3. Show requirements before the user creates a password

Inform users of requirements before the password manager generates a password. If the system has special character or length limits, state them right next to the field. Do not wait until after form submission to display errors.

Ideally, avoid unnecessary restrictions so password managers can generate strong strings using standard defaults. If technical constraints force limits, test with very long passwords and special characters to ensure client and server behave identically.

### 4.4. Password confirmation fields

Some password managers can fill the same new password into both fields when they have proper semantics. A confirmation field should not act as an anti-bot test or force manual re-entry.

If using a confirmation field:

- Use `autocomplete="new-password"` on both fields.
- Provide a separate label and a clear error when values do not match.
- Never echo the password in error messages.
- Do not submit or store the confirmation separately.
- Do not use JavaScript to block autofill.

A confirmation field can be omitted if the UX, password visibility toggle, and error recovery are already solid.

## 5. Password changes and credential updates

Password change flows usually include both the current password and a new password. Autocomplete semantics must reflect this accurately:

~~~html
<form action="/account/password" method="post">
  <label for="current-password">Current password</label>
  <input
    id="current-password"
    name="currentPassword"
    type="password"
    autocomplete="current-password"
    required
  >

  <label for="replacement-password">New password</label>
  <input
    id="replacement-password"
    name="newPassword"
    type="password"
    autocomplete="new-password"
    required
  >

  <button type="submit">Update password</button>
</form>
~~~

The server should re-verify the current password or require step-up authentication based on risk. After changing the password:

- Update the password verifier securely.
- Consider revoking other sessions and refresh tokens per policy.
- Send a security notification via a verified channel.
- Never include the new password in emails or notifications.
- Let users review active devices and sessions.
- Keep recovery paths available if the user loses their password manager.

Changing a password does not automatically guarantee all sessions are terminated. The session store and token service must perform the corresponding revocation.

## 6. Account recovery and password managers

Password managers help prevent forgotten passwords, yet services must still support users who lose devices, forget their master password, lose access to synced vaults, or no longer have stored credentials.

### 6.1. Distinguish lost account passwords from lost password vaults

These are two separate incidents:

- **Lost account password:** the user must verify account control under the service’s recovery policy.
- **Lost password manager access:** the user must recover their vault using the password manager provider’s mechanism.

A website cannot recover an external password manager’s master password. Nor should a website ask users to submit their master password, export their vault, or share their entire credential store to prove identity.

### 6.2. Design vendor-independent recovery

- Let users authenticate with registered, policy-accepted verification methods.
- Provide recovery codes or backup methods that can be stored safely.
- Do not require a specific password manager.
- Do not use guessable security questions as the sole factor.
- Apply a waiting period or notifications for high-risk factor changes.
- Revoke recovery tokens after use.
- Log audit events and notify the account owner.
- Review sessions and MFA factors after recovery completes.

### 6.3. Recovery codes and password managers

Users can save recovery codes in a password manager, but the system should offer safe download or recording options per policy. Recovery codes must have high entropy, be shown once at creation, have verifiers stored securely on the server, and be invalidated upon use.

Do not force users to store recovery codes in a specific product. Explain that recovery codes are high-privilege secrets requiring protection like credentials.

## 7. Supporting MFA and OTP autofill

Password managers and operating systems can store or suggest OTP codes. On supported platforms, `autocomplete="one-time-code"` helps identify one-time code fields.

Example:

~~~html
<form action="/mfa/verify" method="post">
  <label for="otp-code">Verification code</label>
  <input
    id="otp-code"
    name="oneTimeCode"
    type="text"
    inputmode="numeric"
    autocomplete="one-time-code"
    pattern="[0-9]{6}"
    required
  >
  <button type="submit">Verify</button>
</form>
~~~

The example illustrates a six-digit code; length and alphabet must match the actual OTP method. Do not force every MFA code type into six numeric digits if the protocol or provider uses a different format.

### 7.1. Avoid OTP UIs that break autofill

- For multi-digit codes, prefer a single input field over six separate boxes.
- If using multiple boxes for UX reasons, support pasting the whole code and distributing characters in order.
- Do not auto-submit as autofill populates characters one by one if partial submission could occur.
- Do not clear values on focus or during browser fill.
- Do not block keyboard input or paste.
- Allow entering codes via keyboard, paste, and autofill.
- Display code expiration and how to request a new code.
- Never write OTPs to logs, analytics, or error messages.

### 7.2. MFA must still be verified on the server

Autofill is merely an input convenience. The server must still verify:

- The code matches the account and transaction.
- The code is valid within the time window.
- The code has not been used if policy requires one-time use.
- Attempt counts and resend rates are limited.
- Enrollment and recovery states are valid.
- The challenge is bound to the right session or transaction.

Do not treat the fact that a password manager filled an OTP as proof the user passed MFA. Only server-side verification results count.

## 8. Password managers and passkeys

Passkeys are public-key cryptographic credentials typically created and stored in a platform authenticator or credential manager. Passkeys can sync across devices via provider mechanisms or reside on security keys.

Modern password managers may support both passwords and passkeys. Websites should let these methods coexist when supported by policy.

### 8.1. Designing sign-in method selection

- Clearly display choices to use a passkey or a password.
- Use the WebAuthn API and handle results per the standard.
- Allow platform authenticators, security keys, and cross-device authentication if supported.
- Do not lock users into a specific password manager brand or operating system.
- Provide fallbacks aligned with the assurance policy.
- Do not silently downgrade to a weaker password when a passkey fails.
- Explain errors with actionable user guidance.

### 8.2. Passkey semantics and experience

Passkeys are not password fields. Never put a passkey inside a password input or ask users to copy a private key. Browsers and operating systems manage authenticator selection, user verification, and returning assertions.

Websites must:

- Invoke the proper WebAuthn flow and verify the challenge.
- Validate origin, RP ID, signature, and user verification per policy.
- Bind the credential to the right account during enrollment.
- Allow users to manage and revoke passkeys.
- Support multiple authenticators or suitable recovery methods.
- Never treat a “used passkey” UI label as proof if the assertion is not verified.

### 8.3. Password manager does not equal passkey provider

A password manager might store passkeys, yet not every tool supports all platforms or sync mechanisms. The experience must rely on browser/platform API capabilities and clear error messaging rather than assuming users have a specific product.

## 9. Origin, phishing, and website identification

One benefit of origin-scoped autofill is that password managers suggest credentials only for saved websites. This helps users spot phishing pages when the tool refuses to fill on a different origin.

Still, websites should be designed so users can easily confirm the right origin:

- Use a stable, clearly published sign-in domain.
- Avoid hopping across multiple unnecessary domains.
- Do not embed password forms inside iframes from unclear origins.
- If using an external identity provider, clearly explain which domain the user is being sent to.
- Maintain proper TLS and hostname verification.
- Never ask users to enter Website A’s password into a form on Website B.
- Never ask users to copy credentials across pages to continue signing in.

### 9.1. Federated identity flows and IdP domains

In federated login, users may traverse the application origin, identity provider, and callback. Password managers usually bind credentials to the origin where the user enters them. Therefore:

- If users create credentials on the IdP domain, they may see credentials saved under the IdP domain.
- Do not try to force password managers to store the same credential across multiple origins with JavaScript.
- Domain instructions must be accurate and avoid confusion.
- Never accept credentials directly at the RP when the design requires IdP authentication.
- Verify `state`, `nonce`, `redirect_uri`, and `issuer` in the callback.

### 9.2. Avoid iframes containing sign-in forms

Autofill inside iframes may be restricted by browsers, permissions policies, or origins. Cross-origin iframes further complicate trust boundaries.

Whenever possible, redirect to the IdP’s official sign-in page instead of embedding password fields from another domain. If architecture forces iframe usage, evaluate origin, sandbox, permissions policy, clickjacking, and autofill behavior, and test on target platforms.

## 10. Compatibility on mobile devices and native apps

On mobile devices, autofill may be provided by the OS, browser, or a password manager. Good experiences leverage standard platform APIs.

### 10.1. Websites on mobile browsers

- Keep standard labels and autocomplete attributes.
- Use appropriate input types so the right virtual keyboard appears.
- Avoid layouts where fields are obscured when the keyboard or autofill suggestions open.
- Ensure the submit button is neither covered nor too small.
- Do not drop focus when the user selects a suggestion.
- Test across screen rotations, zoom, and large font sizes.
- Do not rely on hover or mouse interactions.

### 10.2. Native applications

Native apps must declare semantic content types or autofill hints for username, password, new password, and one-time codes. Exact API names depend on the OS and framework.

Principles:

- Use official platform autofill APIs.
- Tag fields with the proper type rather than only changing placeholder text.
- Do not block paste or accessibility actions.
- Do not build custom WebViews to replace platform credential managers without clear justification.
- Test on real devices and supported OS versions.
- Protect sensitive data in logs, crash reports, and analytics.

### 10.3. Hybrid apps and WebViews

WebViews may not share the same autofill behavior as full browsers. Before choosing a solution:

- Check autofill capabilities on target platform versions.
- Determine which origin receives the credentials.
- Audit JavaScript/native bridges to ensure passwords are not inadvertently read or logged.
- Never pass passwords through deep links, query strings, or the clipboard to bridge screens.
- Prefer platform-supported system sign-in or browser-based flows when appropriate.

## 11. Accessibility and user experience

Password manager support must go hand in hand with accessibility. Users may rely on keyboards, screen readers, zoom, switch controls, or other assistive technologies.

### 11.1. Labels and announcements

- Use visible labels for every field.
- Never use placeholders alone as labels.
- Bind errors to fields using accessibility mechanisms such as `aria-describedby`.
- Maintain logical focus when errors occur.
- Never announce passwords or OTPs inside live regions.
- Use clear, concise language with instructions for fixing errors.
- Ensure the show/hide password state has an accessible name.

### 11.2. Password reveal button

A show/hide button helps users verify what they typed. Use a real `<button>`, give it a clear label, and prevent accidental form submission.

Example:

~~~html
<label for="password">Password</label>
<div class="password-field">
  <input
    id="password"
    name="password"
    type="password"
    autocomplete="current-password"
  >
  <button type="button" aria-pressed="false">
    Show password
  </button>
</div>
~~~

This example illustrates structure only. Type-switching logic must preserve input value, focus, and accessibility state. Never send password values to analytics when users toggle visibility.

### 11.3. Avoid surprises on autofill

Some forms apply custom background colors or styles to autofilled fields. Ensure text remains legible and does not cover buttons, labels, or messages. Never use scripts that clear values simply because a field is in an autofilled state.

## 12. Protecting the clipboard and entered data

The clipboard is a convenient channel but carries risks. Systems should allow users to paste credentials while avoiding unintended copying or retention of secrets.

- Do not block pasting passwords, OTPs, or recovery codes.
- Do not automatically copy passwords to the clipboard without user action.
- If offering a copy button for recovery codes, explain it clearly and require explicit activation.
- Never log clipboard contents or send them to telemetry.
- Do not keep credential copies in global variables or local storage unnecessarily.
- Clear sensitive data from state/UI when a task finishes if appropriate for the architecture.
- Never ask users to paste passwords into support chat or forms outside the official origin.

For native apps, clipboard behavior varies by OS. If providing copy features, evaluate clipboard retention, OS notifications, and whether other apps can read clipboard data.

## 13. Server and protocol protection when supporting autofill

Supporting password managers does not relax server-side security requirements. Key principles:

### 13.1. Data transport

- Send credentials only over HTTPS/TLS.
- Use POST for login forms and never place passwords in URLs.
- Never place passwords, OTPs, recovery codes, or tokens in query strings.
- Never send credentials to unverified origins.
- Enforce CSRF protection suited to the session and cookie architecture.
- Never let redirects forward Authorization headers or sensitive data to unintended hosts.

### 13.2. Verification and storage

- Use dedicated password hashing with managed parameters.
- Apply rate limiting, credential stuffing detection, and credential protection.
- Handle errors generically to prevent account enumeration.
- Never log login request bodies.
- Never return password hashes, salts, or secrets in APIs.
- Manage session rotation, idle timeout, absolute lifetime, and logout.
- Support token/session revocation when credentials change or compromise is suspected.

### 13.3. Brute-force and credential stuffing defense

Do not use blocking paste, autofill, or password managers as an anti-bot measure. Appropriate defenses belong on the server and abuse-prevention layer:

- Rate limit by account, source, device, or risk signals.
- Detect high-volume credential attempts across multiple accounts.
- Monitor IP/ASN and behavioral signals without relying on a single signal.
- Apply risk-based MFA or step-up.
- Limit information in error responses.
- Maintain procedures for handling compromised accounts and revoking sessions.

Never lock accounts permanently based solely on failed attempt counts, as attackers can exploit this to cause denial of service.

## 14. UX flaws that commonly break password managers

| Design flaw | Consequence | Fix |
|---|---|---|
| `autocomplete="off"` on password | Loses semantic hints, may hinder autofill in some environments | Use `current-password` or `new-password` |
| Blocking paste | Users cannot paste strong passwords | Allow paste and autofill |
| Too-low `maxlength` | Manager-generated passwords get truncated or rejected | Set a generous, consistent, published limit |
| Missing labels | Poor accessibility and poor field detection | Add labels bound to inputs |
| Constantly changing `name`/`id` | Tools struggle to recognize fields across renders | Use stable, meaningful `name`/`id` |
| Dynamically created or replaced inputs after autofill | Filled values are wiped | Keep inputs stable and avoid overwriting state arbitrarily |
| Multi-box OTP without paste support | Incomplete autofilled codes | Use a single field or distribute full pasted codes |
| Cross-origin iframe for password form | Restricted autofill, complex trust boundaries | Redirect to official auth origin when appropriate |
| Forcing character-by-character typing | Increases errors and hinders managers | Allow paste and autofill |
| Auto-trimming or altering passwords | Stored password differs from user-intended string | Process strings consistently without silent mutation |
| Supporting only one password manager | Excludes users on other platforms | Rely on standard HTML and platform APIs |
| Not supporting long passwords | Diminishes value of random passwords | Accept large lengths and test limits |

## 15. Testing password manager support

Testing must verify real behavior, not merely inspect whether HTML contains `autocomplete` attributes.

### 15.1. Platform matrix

At minimum, test:

- Major desktop browsers within your support scope.
- Mobile browsers on iOS and Android.
- Built-in browser or OS password managers.
- At least one popular standalone password manager if the team has access.
- Native or hybrid apps if the product ships them.
- Private browsing or fresh profiles if those environments are supported.

You do not need to test every product on the market. Pick a representative matrix matching your user base and document compatibility limits.

### 15.2. Flows that must be tested

1. Sign in with saved credentials.
2. Sign in with autofilled username/email and password.
3. Create an account and suggest a new password.
4. Change password with `current-password` and `new-password`.
5. Recover password and save new credentials.
6. Fill OTP or TOTP codes.
7. Sign in with a passkey.
8. Sign in via an external IdP and return to callback.
9. Switch between multiple accounts on the same origin.
10. Sign out and sign back in after credentials change.
11. Paste long, Unicode, and special-character passwords.
12. Complete flows via keyboard and assistive technologies.

### 15.3. Test cases and expected results

| ID | Scenario | Expected result |
|---|---|---|
| PM-01 | Username field has proper autocomplete | Browser recognizes identifier field |
| PM-02 | Login field has `current-password` | Manager can suggest saved credentials |
| PM-03 | Registration form has `new-password` | Manager can suggest a new password |
| PM-04 | Password is pasted | Value is neither blocked nor cleared |
| PM-05 | Password longer than 64 chars | Not truncated if within published policy limit |
| PM-06 | Password with Unicode or spaces | Client/server handle consistently |
| PM-07 | OTP is autofilled | Value preserved and verified properly by server |
| PM-08 | Full OTP is pasted | Code entered in exact order without losing characters |
| PM-09 | Manager fills before JS hydration | App does not overwrite filled values |
| PM-10 | Multiple accounts on same origin | User can pick the intended credential |
| PM-11 | Sign in via cross-origin IdP | User understands which domain receives credentials |
| PM-12 | User toggles show password | Focus, value, and accessibility preserved |
| PM-13 | Password change succeeds | Manager gets a chance to update the credential |
| PM-14 | Sign out after password change | Old sessions handled per server policy |
| PM-15 | Autofill unavailable | User can still enter manually and paste |

### 15.4. Additional security testing

- Confirm forms submit credentials only to the official origin.
- Verify no passwords/OTPs appear in URLs, referrers, logs, or analytics.
- Test that XSS cannot read credentials outside design boundaries.
- Test CSRF and session fixation.
- Verify rate limiting does not depend on typing vs. autofill.
- Test account enumeration and error messages.
- Verify tokens, cookies, and recovery codes are excluded from telemetry.
- Test that autofill does not bypass MFA or step-up steps.
- Verify redirects and iframes do not leak credentials.

## 16. Automated form check example

DOM tests or browser automation can verify basic attributes. The JavaScript example below illustrates a simple check in a test environment:

~~~javascript
const username = document.querySelector('input[name="username"]');
const password = document.querySelector('input[name="password"]');

if (!username || username.autocomplete !== "username") {
  throw new Error("Username field is missing expected autocomplete");
}

if (!password || password.type !== "password" ||
    password.autocomplete !== "current-password") {
  throw new Error("Password field is missing expected semantics");
}
~~~

For registration forms, verify the password field has `autocomplete="new-password"`. For MFA, check `one-time-code` when appropriate.

DOM tests alone cannot prove all password managers work. Combine them with real browsers, real devices, and end-to-end flows. Never hardcode real secrets into test environments; use mock accounts and credentials.

## 17. Monitoring quality without invading privacy

Sign-in quality can be monitored via aggregate metrics:

- Login completion rate.
- Validation error rate by error type.
- Rate of users forced to re-enter due to form resets.
- Registration and password change completion rates.
- OTP error or timeout rates.
- Fallback method switch rates.
- Incident counts of credentials sent to wrong origins or logged.
- Compatibility test outcomes by browser/version.

Do not record which password manager a user uses. Avoid extension fingerprinting, enumerating installed extensions, or collecting vault information. Never record password, OTP, recovery code, or token values for UX analysis.

If investigating an autofill bug, collect only non-sensitive metadata such as browser version, OS version, form type, error state, and request ID. Collect only necessary data in compliance with privacy policies.

## 18. Password manager support review process

### Step 1 — Inventory credential flows

List all pages and screens accepting usernames, passwords, OTPs, recovery codes, or passkeys. Record origin, client type, authentication method, and owner.

### Step 2 — Inspect form semantics

Verify `type`, `name`, `id`, `label`, `autocomplete`, form `action`, and submission method. Identify dynamically created fields, iframe usage, or fields modified after autofill.

### Step 3 — Audit password policy

Check length limits, character sets, Unicode, whitespace, paste, password blocklists, and client/server string handling. Confirm there is no silent truncation or inconsistent normalization.

### Step 4 — Inspect MFA, passkey, and recovery flows

Ensure OTPs use suitable autocomplete, passkeys follow standard WebAuthn, and recovery does not depend on one password manager vendor.

### Step 5 — Test on target platforms

Execute the matrix of browsers, OSes, native apps, and password managers. Record reproduction steps, expected results, actual results, and limitations.

### Step 6 — Check security and privacy

Verify origin, TLS, CSRF, sessions, log redaction, rate limits, redirects, and error handling. Confirm autofill data is not sent to telemetry.

### Step 7 — Remediate and re-verify

Prioritize fixing HTML semantics, stabilizing fields, enabling paste/autofill, and fixing password limits. After changes, re-run end-to-end tests and security regression tests.

## 19. Scenario example: login form fails to trigger password manager

A team builds a login form in JavaScript. On every render, the app recreates the inputs, sets `autocomplete="off"`, and blocks paste events to prevent typos. Users report that password managers do not suggest credentials; others see passwords filled and then vanish when the UI updates.

How to review:

1. Inspect the DOM after full page render, not just the source template.
2. Verify inputs have stable `id`, `name`, and bound labels.
3. Verify username uses `autocomplete="username"`.
4. Verify password uses `autocomplete="current-password"`.
5. Check whether the app replaces inputs or overwrites state after autofill.
6. Check whether paste handlers block input data.
7. Check length limits and Unicode handling.
8. Retest with browser autofill and a standalone password manager.
9. Verify credentials are sent only to the official sign-in origin.
10. Confirm the server still enforces password verification, rate limits, and session rules.

The fix is to keep inputs stable, use proper HTML semantics, remove paste blocks, and avoid disabling autocomplete. Then verify across login, password change, and MFA flows. Detecting password manager names is unnecessary to resolve the issue.

## 20. Scenario example: password manager fills on the wrong domain

Users are redirected from an application to an identity provider on a different domain. They notice their password manager does not suggest credentials saved for the original application and think autofill is broken.

Investigation points:

- On which origin were the credentials created and saved?
- Is the current page the official origin of the identity provider?
- Is the user entering the password on the actual credential-issuing party?
- Is there an unexpected redirect or a phishing page?
- Does the federated flow clearly communicate the domain and provider name?

If the IdP is the authenticating party, credentials usually belong to the IdP’s origin. User instructions must explain this accurately. Never tell users to copy the application’s password into another form to “sync” their password manager.

## 21. Anti-patterns to eliminate

- Blocking paste or autofill to force manual password entry.
- Setting `autocomplete="off"` on all login fields.
- Using placeholders instead of labels.
- Setting low length limits or silently truncating strings.
- Forcing passwords to be alphanumeric only.
- Automatically trimming or changing password casing.
- Using JavaScript to copy passwords into hidden fields before submit.
- Replacing inputs continuously so autofilled values disappear.
- Splitting OTPs into multiple boxes without full-code paste support.
- Asking users to reveal master passwords or export vaults.
- Detecting extensions or fingerprinting users to permit sign-in.
- Embedding credential forms in cross-origin iframes without a clear trust model.
- Sending credentials in URLs, referrers, analytics, or logs.
- Treating successful autofill as proof of MFA or completed authentication.
- Supporting only a single password manager product.

## 22. Reviewer checklist

### Forms and semantics

- [ ] Username has a label, stable `name`/`id`, and `autocomplete="username"`.
- [ ] Login password has `type="password"` and `autocomplete="current-password"`.
- [ ] New password has `autocomplete="new-password"`.
- [ ] OTP has `autocomplete="one-time-code"` when appropriate.
- [ ] Form `action` and credential submission origin are official.
- [ ] Inputs are not replaced or cleared after autofill.
- [ ] Placeholders are not used instead of labels.

### Policy and input handling

- [ ] Paste and autofill are allowed.
- [ ] No overly low `maxlength` or silent truncation.
- [ ] Long passwords, Unicode, special characters, and spaces are handled consistently.
- [ ] No arbitrary trimming, case folding, or inconsistent normalization.
- [ ] Password requirements are shown prior to creation.
- [ ] Show/hide button is accessible and leaks no data to telemetry.

### MFA, passkeys, and recovery

- [ ] OTP autofill and paste work.
- [ ] OTPs remain verified and replay-protected on the server.
- [ ] Passkeys use WebAuthn and validate challenge/origin/RP ID.
- [ ] Users can manage and revoke authenticators.
- [ ] Recovery does not depend on a specific password manager.
- [ ] Recovery codes are protected and used per policy.
- [ ] Password changes handle sessions and refresh tokens per policy.

### Security and testing

- [ ] Credentials travel only over TLS and never appear in URLs.
- [ ] Logs, tracing, and analytics exclude passwords, OTPs, and recovery codes.
- [ ] Tested across browsers, mobile, native/hybrid, and representative tools.
- [ ] Tested with multiple accounts, long passwords, Unicode, and autofill before/after JS hydration.
- [ ] Tested for CSRF, XSS, session fixation, rate limits, and account enumeration.
- [ ] Compatibility limits and test evidence are documented.

## 23. Knowledge self-check

**Q1.** Why should a login password field use `autocomplete="current-password"`?

**Hint:** This attribute tells the browser it is an existing password, helping password managers distinguish it from new-password creation fields.

**Q2.** Why is blocking paste not a security improvement?

**Hint:** It makes it harder for users to adopt long, random, unique passwords. Brute-force and credential stuffing defenses belong on the server.

**Q3.** Which `autocomplete` should new-password creation fields use?

**Hint:** Use `new-password` so browsers can suggest new passwords and update credentials after registration or password changes.

**Q4.** Why should the server never silently truncate passwords?

**Hint:** Password managers may save the full string while the server verifies only the truncated portion, causing sign-in failures and breaking credential consistency.

**Q5.** Does password manager OTP autofill replace MFA verification?

**Hint:** No. Autofill only assists data entry. The server must still verify the code, expiration, transaction, and replay state.

**Q6.** When signing in via an IdP on a different domain, which origin should store the credentials?

**Hint:** Credentials belong to the origin where the user actually authenticates. The RP site should explain the IdP domain clearly and never ask users to copy credentials to another origin.

**Q7.** Why should you avoid detecting password managers by probing extensions?

**Hint:** There is no reliable standard mechanism; extension fingerprinting violates privacy and causes compatibility failures. Support standard HTML and platform APIs instead.

## 24. Key principles to remember

1. Password managers are part of a secure authentication experience because they enable strong, unique credentials.
2. Use HTML semantics, labels, and context-accurate autocomplete so browsers recognize forms.
3. Allow paste, autofill, and long passwords; never silently alter or truncate strings.
4. Support OTPs and passkeys via platform standards, while always verifying on the server.
5. Keep sign-in origins clear to reduce confusion and help counter phishing.
6. Recovery must work even when users lose access to their password manager.
7. Do not detect or fingerprint password managers; never collect secrets to measure UX.
8. Test real flows across browsers, mobile devices, and supported authentication methods.

A system with strong password manager support helps users sign in easily with strong credentials, keeps them in control of their secret vault, and preserves server-side authentication checks. Convenient UX and clear trust boundaries must be designed together.
