# One Time Password Presentation

## 1. How Is an OTP Presented in Account Recovery?

In an account recovery flow, *one time password presentation* covers how a one-time code is delivered to the user, how they are guided to enter it, and how it is sent to the verification server. This design must help a user who has lost access complete the right action while limiting code exposure, input errors, excessive resends, and account takeover.

Three locations must be distinguished:

- **Receiving channel:** email, SMS, or an authenticator device controlled by the user.
- **Recovery screen:** explains what the code is for and accepts the value entered by the user.
- **Verification server:** decides whether the code is still valid, which request it belongs to, and which step may proceed next.

A public screen must never receive the valid code from an API and compare it in JavaScript. If someone who only knows an account name can read the code from a network response, they already possess the very proof the system is asking for.

**"One-time use" is a server-enforced property.** Clearing the input field, masking the code, or running a countdown timer does not invalidate the code on the server.

In this lesson, a valid code is treated as proof of control over a method attached to the account. Recovery policy must still decide whether that proof is sufficient to reset a password, replace MFA, or register a new passkey.

## 2. Distinguish Code Types Before Designing the UI

Not every six-digit string has the same origin or the same handling rules.

| Code type | Where does the user get the code? | What should the UI clarify? | Key distinction |
| --- | --- | --- | --- |
| On-demand recovery code | Email or SMS to a registered address | Purpose, expiration, how to request another code | The server generates the code and manages request lifecycle |
| TOTP | Registered authenticator app or device | Enter the code currently displayed on the device | Code changes over time; there is no "resend TOTP" action |
| HOTP | Counter-based device or app | Enter the code according to device instructions | Do not mechanically apply a TOTP-style expiration timer |
| Backup recovery code | Saved copy previously stored by the user | Enter an unused code from the stored set | May be long and alphanumeric; do not force into a six-digit OTP form |

TOTP uses time as its moving factor; HOTP uses a counter. With TOTP, the same value may still appear within a time window, yet the server must not accept the same code again after a successful verification. See [RFC 6238, Introduction and Section 5.2](https://www.rfc-editor.org/rfc/rfc6238.html#section-5.2).

If a user loses their TOTP app, prompting them to enter a code from that same app does not provide a viable recovery path. The UI must route them to an available method, such as a backup code or another pre-designed verification workflow.

## 3. Clarify Purpose Before Prompting for a Code

Consider a scenario: Lan forgot her password, still has access to her registered email, but lost the phone containing her MFA app.

A screen that merely says "Enter OTP to continue" leaves Lan unsure whether she is:

- Confirming email access.
- Resetting her password.
- Requesting an MFA factor replacement.
- Or signing in to the entire account.

Instead, the current step should have a specific title: **"Verify your email to continue password recovery"**. After verification, the next screen must reflect the exact permission just granted.

If an email OTP is only sufficient to proceed with resetting a password, the server must not simultaneously remove Lan's MFA. To replace MFA, the system must apply a dedicated policy for that action. Likewise, an OTP does not recover the private key of a lost passkey; an eligible flow can only allow registering a new method or managing old methods according to policy.

Manually entered OTPs can be captured via a lookalike page and relayed to the real service. NIST clearly distinguishes OTPs from phishing-resistant methods; warning text in the UI does not change this limitation. See [NIST SP 800-63B-4, Section 3.2.5](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing).

## 4. Illustrative Flow from Code Request to Recovery Grant

The diagram below shows one design option for a code delivered over a registered channel. The steps and state names are illustrative, not a mandatory protocol.

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Recovery Screen
    participant S as Server
    participant C as Registered Channel

    U->>UI: Enter account identifier
    UI->>S: Request to start recovery
    S-->>UI: Neutral notice and flow context
    opt Account exists and is eligible to send
        S->>C: Send code with purpose and expiration
    end
    U->>UI: Enter received code
    UI->>S: Submit code within recovery context
    S->>S: Check binding, expiration, attempts, and code
    alt Evidence valid and sufficient per policy
        S->>S: Consume code, create restricted recovery grant
        S-->>UI: Proceed to permitted action
    else Additional evidence required
        S-->>UI: Proceed to additional verification step
    else Cannot verify
        S-->>UI: Appropriate notice and next guidance
    end
~~~

At the public initiation step, a message might be:

> If the details match an eligible account, we will send a recovery code to your registered channel.

This message must be paired with consistent response handling and timing behavior to limit account enumeration. Do not merely reword the text while returning different error codes or payload fields for existing versus non-existing accounts. This principle is described in [OWASP Forgot Password Cheat Sheet, Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

### Displaying the Delivery Destination Without Leaking Information

In this illustrative approach:

- Before adequate proof exists, the UI does not disclose stored email addresses or phone numbers based solely on a public username.
- If repeating the email address the user just entered, you may mask the value they supplied and keep the notice conditional.
- Once an authorized disclosure context exists, you may display forms like "Email ending in @example.com" or a masked phone number per privacy policy.
- Do not allow changing the delivery target to a new phone number and treating that as proof of ownership of the old account.

A masked address can still leak data. Therefore, decide deliberately when it may be shown rather than assuming asterisks solve every risk.

## 5. Presenting the Code in Email or SMS

The delivery message should answer: which service sent it, what the user is doing, which code to enter, and until when the code remains valid.

The example below uses placeholder data for illustration:

~~~text
Example Service — Password Recovery

Your verification code: 004281

This code is for this password recovery request.
Expires at 14:35 on 23/11/2026, Vietnam time.

Enter this code only on the official Example Service recovery page.
Never read or forward this code to anyone claiming to be support staff.

If you did not request recovery, do not use this code.
~~~

Several design choices for the message:

- Place the code in real text so it can be read, selected, and copied; do not embed the code only as an image.
- Use readable digits and spacing. If formatted as "004 281", the input field must support pasting that format under published formatting rules.
- Avoid placing the code in the email subject line because subject lines are often exposed in inbox previews and notifications.
- Do not include a new password, other backup codes, or unnecessary personal data.
- Clearly state the expiration time and time zone when using absolute timestamps.
- Content must reflect the exact action: a password recovery code must not be labeled as a payment confirmation code.

Warnings not to share the code help users recognize scams, yet server-side attempt limits and post-verification permission scopes are still required. An attacker may read the OTP while it remains valid.

## 6. Designing the OTP Input Form

### A Single Input with Clear Semantics

A single text input is usually the easiest starting point for keyboard navigation, pasting, and assistive technologies. If the UI wants a six-box visual appearance, it can present that visually while keeping one semantically clear input field.

Example for a policy requiring exactly six digits:

~~~html
<form method="post" action="/account-recovery/verify">
  <h1>Verify to continue password recovery</h1>

  <p id="otp-help">
    Enter the 6-digit code from the recovery message.
    You can paste the entire code into the box below.
  </p>

  <input type="hidden" name="challengeId"
         value="{{serverRenderedChallengeId}}">
  <input type="hidden" name="csrfToken"
         value="{{serverRenderedCsrfToken}}">

  <label for="recovery-otp">Verification code</label>
  <input id="recovery-otp"
         name="otp"
         type="text"
         inputmode="numeric"
         autocomplete="one-time-code"
         minlength="6"
         maxlength="6"
         pattern="[0-9]{6}"
         aria-describedby="otp-help otp-feedback"
         required>

  <p id="otp-feedback" role="status" aria-live="polite"></p>

  <button type="submit">Verify code</button>
</form>
~~~

Values in curly braces are placeholders for the server to populate with HTML-attribute-escaped data. The server must generate and validate a session-bound CSRF token; a hidden input by itself does not protect a request.

The `autocomplete="one-time-code"` attribute signals a one-time code field in the [HTML Standard, autocomplete attribute table](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#attr-fe-autocomplete-one-time-code). Whether a browser suggests or autofills the code also depends on the device, delivery channel, and platform support.

The attributes in the example serve distinct roles:

| Element | Role in form |
| --- | --- |
| `type="text"` | Keeps the OTP as a string, preserving leading zeros |
| `inputmode="numeric"` | Suggests a numeric keypad; does not validate input on its own |
| `minlength`, `maxlength`, `pattern` | Assists browser-side format entry |
| `label` | Provides the field name for users and assistive technologies |
| `aria-describedby` | Associates the field with guidance and feedback |
| Verify button | Lets the user explicitly submit the code |

HTML constraints can be bypassed with a crafted HTTP request. The server must still perform full validation.

### Allow Pasting and Autofill

Do not block paste, and do not force users to memorize and retype digits one by one. If using multiple visual boxes, pasting the full code must work and focus order must be predictable.

WCAG 2.2 covers supporting copy, paste, and assistive mechanisms to reduce memory or transcription demands in authentication; the guidance also includes account recovery. See [W3C, Understanding Accessible Authentication (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/accessible-authentication-minimum.html).

When verification fails, messages must be accessible to assistive technology without causing infinite announcement loops. Set `aria-invalid="true"` on the relevant field where appropriate and manage focus deliberately. Do not rely on red color alone to communicate errors.

Do not announce a countdown timer every second via a live region. Announce only meaningful changes, such as when the code has expired or when resending becomes available.

### Show or Mask the Code?

Showing the code helps catch input mistakes; masking can help when onlookers are nearby. This is a UX trade-off to weigh based on the usage environment.

If a show/hide toggle is provided, the button must have a clear label and state, work via keyboard, and preserve the entered value. Masking characters does not stop malicious scripts from reading the field's value.

## 7. Preserving the Exact Code Value from UI to Server

With the example `004281`, the code must be handled as a string across all layers: form, JSON or form data, DTO, and verifier. Converting to an integer drops the two leading zeros.

Formatting rules should be decided upfront. An illustrative approach is:

1. Accept exactly six ASCII digits from 0 to 9.
2. Strip only permitted ASCII whitespace when supporting copy-paste of grouped codes.
3. After normalization, re-verify that the entire string has exactly six digits.
4. Reject other characters; do not take the first six digits and discard the rest.

Examples under this approach:

| Received input | Formatting result |
| --- | --- |
| `004281` | Preserved as-is |
| `004 281` | May be normalized to `004281` if supported by the product |
| `0042819` | Rejected for having extra digits |
| `00428A` | Rejected for containing a disallowed character |
| `4281` | Rejected; do not pad leading zeros to guess user intent |

The minimal HTML form above targets a contiguous six-digit string. If spaced formats are supported, add paste handling and adjust browser length limits accordingly before browser validation runs; do not fix only the server while leaving the browser blocking valid input.

Do not automatically accept all Unicode digit-like characters without defining rules. The UI and server must agree on how input is accepted, normalized, and explained when invalid.

## 8. Screen States, Expiration, and Resend Actions

### Separate Three Kinds of Limits

Code expiration, resend cooldown, and overall flow expiration are three distinct concepts.

| Limit | Question answered | Illustrative example |
| --- | --- | --- |
| Code expiration | Until when can this code still be verified? | 5 minutes from issuance |
| Resend cooldown | When may another send be requested? | After 60 seconds |
| Flow expiration | Until when can this recovery context still be used? | 15 minutes from start |

These numbers are for illustration only. Do not treat them as a universal standard for every account or channel.

The UI may calculate remaining time from server-returned timestamps. The server must check expiration when receiving requests; altering the device clock or refreshing the page must not extend validity.

### State-Based Feedback

| State | Illustrative presentation | Required behavior |
| --- | --- | --- |
| Awaiting input | "Enter the code from the recovery message" | Allow pasting and discovering another method |
| Verifying | "Checking code…" | Prevent duplicate UI submissions, preserve context |
| Cannot verify | "Could not verify the code. Check the latest code or request another when allowed." | Do not reveal whether the account exists |
| Rate-limited | "Unable to try again right now. Please wait as instructed." | Enforce server decision |
| Disconnected | "Verification result not received yet" | Do not claim the code was wrong or increment client-side attempt counts |
| Sufficient proof | "Verified. Continue resetting your password" | Transition to the exact permitted action |
| More proof needed | "One more verification step is required" | Explain the next available step |

Context-specific wording can leak information. Internal reasons such as code already used, wrong, expired, or superseded can be logged as distinct event codes; they do not necessarily need to be echoed verbatim to a public screen.

### Consistent Resend Policy

For on-demand codes, one option is maintaining only one active code per purpose within a flow. When issuing a replacement code, the server invalidates the old code and the UI reminds the user to use the code from the latest message.

That option must be handled consistently under concurrent requests. Two resend clicks must not accidentally create two simultaneously valid codes when policy permits only one.

Consider delivery latency: an older message may arrive after a newer one. Showing the issuance time or request context in the message helps the user tell them apart.

Resending must not become a way to reset accumulated wrong-attempt counts. In this design, flow-wide or account-wide limits remain in effect after replacing a code. Likewise, send rate limits must be enforced on the server; disabling a button for 60 seconds is only a UX aid.

## 9. Contract Between UI and Verification Server

### Data Allowed to Reach the UI

A screen-preparation response might contain:

~~~json
{
  "challengeId": "opaque-random-challenge-id",
  "purpose": "PASSWORD_RECOVERY",
  "codeLength": 6,
  "expiresAt": "2026-11-23T07:35:00Z",
  "serverTime": "2026-11-23T07:30:00Z",
  "resendAvailableAt": "2026-11-23T07:31:00Z"
}
~~~

This is an illustrative contract. If the same response structure is used for public requests, design these fields so they do not become an account-existence oracle. For example, a public context may be created for any syntactically valid request, while whether a code is actually sent remains an internal decision.

Never return `expectedOtp`, a hash of the OTP, or a "debug" field containing the code. A challenge's random identifier also must not be treated as proof of verification.

The `purpose` field in the response only describes the step to the UI. The server must rely on the stored purpose and never trust a client-supplied value to switch from password recovery to MFA removal.

### Server Data to Bind Together

In this design, a challenge record binds at minimum:

- Internal account reference and recovery purpose.
- Initiating context or session authorized to use the challenge.
- Protected code verification data.
- Issuance time, expiration time, and consumed or superseded status.
- Attempt budget and required resend-limiting metadata.

Codes sent over channels must be generated by a cryptographic random generator. Because short codes have a small guessing space, storage design must also consider offline brute-force risk: an unkeyed fast hash of six digits can be exhaustively searched. One implementation option is a MAC with a separately managed server key binding the challenge context into the verifier; the exact choice must be evaluated alongside key-management practices.

### Verifying and Consuming the Code

The pseudocode below illustrates responsibility ordering, not production-ready code:

~~~text
verifyRecoveryCode(flowSession, challengeId, submittedCode):
    enforceServerSideRateLimits(flowSession, challengeId)
    validateInputFormat(submittedCode)

    atomically:
        challenge = loadForUpdate(challengeId)
        requireBoundFlow(challenge, flowSession)
        requireExpectedPurpose(challenge)
        requireActiveAndNotExpired(challenge)
        requireRemainingAttemptBudget(challenge)

        recordVerificationAttemptDurably(challenge)

        if not verifyProtectedCode(challenge, submittedCode):
            persistAttemptEvenWhenRejected()
            return CANNOT_VERIFY

        markChallengeConsumed(challenge)
        recordRecoveryEvidence(challenge)

        if recoveryPolicyIsSatisfied(challenge):
            createScopedRecoveryGrant(challenge)
            return ALLOWED_RECOVERY_ACTION

        return NEXT_REQUIRED_VERIFICATION
~~~

"Atomically" expresses the concurrency requirement: two requests using the same challenge must not both succeed in consuming it and granting two independent permissions. Use transactions, locks, or conditional updates appropriate to the storage engine.

Failed attempts must be persisted even when the business outcome is rejected; do not throw an error that rolls back the counter. Account-wide or flow-wide attempt limits must also be updated consistently under concurrent requests.

With a uniformly distributed six-digit code, there are one million possibilities. If only five independent guesses are permitted against a single valid code, the guessing probability is approximately:

~~~text
5 / 1,000,000 = 0.000005 = 0.0005%
~~~

This calculation excludes stolen codes, phishing, multiple valid code windows, or multiple challenges. It shows why code length must be paired with limits broader than a single request.

## 10. After the OTP: Grant Only Permissions Justified by Evidence

For password recovery, a restricted session may be granted that permits only setting a new password. OWASP describes using PINs to establish this kind of restricted session in [Forgot Password Cheat Sheet, PINs section](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#pins).

In the illustrative design, a recovery grant has these properties:

- Bound to the account, purpose, and accepted evidence.
- Short-lived, enforced server-side.
- Cannot be used to read account data or change other methods outside its allowed scope.
- Consumed once the approved action completes.
- In browsers, may be represented by a random session cookie protected with HTTPS, Secure, HttpOnly, and an appropriate SameSite policy; state-changing actions still require CSRF protection.

If the verification response is lost in transit, the user may not know the code was already consumed. Provide a way to check progress via the bound recovery session rather than letting the old code be reused or minting extra grants on every retry.

Upon completion, the system must determine which existing login sessions and refresh tokens must be revoked according to the risk scenario. Password changes, MFA replacements, and passkey replacements do not necessarily share the same revocation policy. The UI should explain when an action affects signed-in devices where necessary.

NIST describes recovery via codes, recovery contacts, or identity re-proofing, and requires notifying the account owner of recovery events. See [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery). These options must be tailored to the service's target assurance level.

## 11. Preventing Code Leakage Through Surrounding Components

A well-built form can still leak codes if surrounding systems capture sensitive data. Implementation must define clear data boundaries:

| Component | Design consideration |
| --- | --- |
| URL | Send OTP in the request body; do not place it in query strings or fragments |
| HTTP logs, APM, traces | Mask or omit OTPs, cookies, recovery grants, and unnecessary identifiers |
| Analytics and session replay | Do not record input field values; consider excluding recovery pages entirely from session recording |
| Browser storage | Do not store OTPs or recovery grants in localStorage |
| Cache | Set policies such as `Cache-Control: no-store` for responses containing sensitive context |
| Third-party scripts | Minimize scripts capable of reading forms; apply appropriate content security policies |
| Internal support tools | Show processing status without providing a feature to view the valid code |

Operational events can record action type, timestamp, overall outcome, and an access-controlled correlation ID. There is no need to log the code the user entered in order to measure error rates.

Useful metrics for the flow include send success rate, code delivery latency, verification completion rate, and rate-limit hits. Analyzing these metrics helps detect delivery failures or abuse without collecting authentication secrets.

## 12. Applying the Design to Recovery Scenarios

| Scenario | Appropriate presentation and handling in design |
| --- | --- |
| Forgot password, registered recovery channel available | Explain channel verification to proceed with password reset; keep other steps required by policy |
| Lost phone containing TOTP | Allow switching to a pre-prepared method; stop prompting for codes from the lost device |
| Lost passkey on one device | Guide user to try another available method; allow registering a new passkey only when evidence is sufficient |
| No access to any registered channel | Route to another approved recovery process; do not send a code to a new address and treat it as verified |
| Received a code without requesting it | Advise not to use or share the code and to use official support channels if needed |
| Old code arrives after new code | Clarify the policy to use the latest code if code-replacement mode is used |
| User relies on a screen reader | Provide labels, instructions, feedback, and paste support; do not rely solely on color to indicate state |
| Attacker calls API directly | Enforce format, expiration, attempt limits, and challenge bindings on the server |

Returning to Lan's scenario: verifying email can let her proceed with the password recovery portion if policy permits. The lost MFA phone still requires a separate recovery decision. A good UI helps Lan understand each step and find an available path; the server ensures each step unlocks only its corresponding permission.

A complete OTP presentation design must answer four questions: **what the code proves, how the user receives and enters it, how the server restricts its use, and what the user is allowed to do after verification**.
