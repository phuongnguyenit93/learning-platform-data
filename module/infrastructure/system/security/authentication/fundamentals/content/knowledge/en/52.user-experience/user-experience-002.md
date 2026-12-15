# Accessible authentication — Designing authentication accessible to all users

A service requires users to sign in with a password and then enter an OTP code within 30 seconds. The code field has no label for screen readers, focus jumps automatically across six boxes making error correction difficult for keyboard users, the resend button is hidden when zooming the screen, and the CAPTCHA is image-only. Users with visual, motor, or cognitive impairments cannot complete login even though their credentials are completely valid. Support proposes disabling MFA for these cases, unintentionally creating a weaker and harder-to-audit access path.

**Accessible authentication** is designing and operating authentication flows so that users with diverse abilities and interaction methods can sign in, perform step-up verification, enroll factors, recover accounts, and end sessions independently, understandably, and safely. Accessibility encompasses UI, content, interaction, timing, authentication methods, error messages, and support procedures.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, this lesson connects the authentication experience with credentials, passwords, MFA, passkeys, tokens, sessions, and account recovery. Learners will design for screen readers, keyboards, switch control, voice input, zoom, contrast, and cognitive needs; support password managers and passkeys; provide MFA/recovery options with appropriate assurance; and test with real users. The goal is to reduce barriers without creating security bypasses or requiring users to disclose sensitive information.

## 1. Accessibility is a property of the entire authentication journey

A login page may meet color and label requirements while the overall process remains inaccessible if:

- Users cannot complete a CAPTCHA.
- The OTP expires before a screen reader user finishes listening and entering it.
- The submit button does not receive keyboard focus.
- Passkeys work only on a device the user does not own.
- Recovery requires a phone call during business hours with no alternative.
- Error messages are conveyed only via red color or unlabeled icons.
- Users are forced to memorize a secret or solve a puzzle.
- Support procedures require reading an OTP or recovery code to staff.

Therefore, the entire journey must be evaluated:

1. Finding and opening the sign-in page.
2. Entering an identifier or selecting an identity provider.
3. Entering a password or choosing a passwordless method.
4. Completing MFA/step-up if needed.
5. Handling errors, timeouts, retries, and session continuation.
6. Registering, changing, or removing authenticators.
7. Recovering the account when credentials or devices are lost.
8. Signing out and managing sessions.

### 1.1. Accessibility is not a security exception

Users with disabilities have the right to use the same service with appropriate protection. Never assume that someone needing accommodation should skip MFA, use a weaker password, or share credentials with support. Provide multiple ways to fulfill the same security purpose with commensurate assurance and auditing.

### 1.2. Design for capabilities, not user labels

Not every screen reader user has the same needs; not everyone with motor impairments is unable to use a phone; and needs can change depending on environment, device, or temporary conditions. Design multiple interaction methods and let users choose what fits them without requiring them to disclose medical diagnoses.

## 2. Foundational principles

- **Perceivable:** information, states, and instructions can be perceived through multiple senses or assistive technologies.
- **Operable:** all actions can be performed using suitable methods, especially keyboards and switches.
- **Understandable:** content, sequencing, and action outcomes are clear and consistent.
- **Robust:** the interface works with common browsers, screen readers, and assistive technologies.
- **Predictable:** focus, navigation, and states do not change unexpectedly.
- **Recoverable:** errors can be corrected without restarting the entire process.
- **Secure by design:** alternatives do not weaken identity verification or open bypass paths.

WCAG 2.2 defines **Accessible Authentication (Minimum) 3.3.8** at Level AA and **Accessible Authentication (Enhanced) 3.3.9** at Level AAA. These criteria focus on avoiding requiring users to perform a cognitive function test during authentication, subject to the conditions and exceptions specified in the standard. When designing, read the applicable WCAG version carefully and evaluate the entire flow, not only the password entry screen.

## 3. Understanding common barriers

| Need or situation | Potential barriers | Supportive design |
| --- | --- | --- |
| Low vision or blindness | Missing labels, unclear focus, image CAPTCHAs | Semantic HTML, screen reader labels, text alternatives |
| Color vision deficiency | Status shown only in red/green | Labeled text/icons, sufficient contrast |
| Motor impairments | Small targets, drag-only actions, short timeouts | Adequately sized targets, keyboard/switch support, flexible timing |
| Hearing loss | Audio-only OTP/challenge | Equivalent text channel |
| Cognitive/memory differences | Puzzles, password memorization, long instructions | Password managers, passkeys, short and clear copy |
| Reading difficulty or different language | Vague errors, hard jargon | Plain language, translations, examples |
| Motion sensitivity | Shifting focus/constant animations | Respect reduced motion, stable states |
| Older devices/assistive tech | Incompatible custom controls | Native controls, semantics, progressive enhancement |
| Temporary situations | One hand busy, poor lighting, weak network | Multiple methods, retries, and continuation |

One person may face multiple barriers simultaneously. Never assume a single solution such as an audio CAPTCHA resolves every need.

## 4. Cognitive function tests and WCAG requirements

A cognitive function test is a task requiring the user to remember, calculate, solve a puzzle, recognize, or transcribe information to prove who they are. Examples:

- Remembering a password without a password manager or assistive mechanism.
- Memorizing a code and switching screens to enter it.
- Solving arithmetic or puzzles.
- Recognizing distorted characters in a CAPTCHA.
- Transcribing codes from images or audio.
- Answering personal knowledge questions.

WCAG 2.2 criterion 3.3.8 prohibits requiring a cognitive function test during authentication unless one of the criterion's conditions/exceptions is met—such as providing an alternative method, an assistive mechanism, object recognition/personal content within allowed scope, or when the task is essential. Criterion 3.3.9 at Level AAA narrows those exceptions further. Product teams should consult the official criterion text and technical guidance rather than inventing interpretations of exceptions.

### 4.1. Ways to reduce cognitive load

- Allow password managers to autofill and generate passwords.
- Allow pasting into password, OTP, and recovery inputs.
- Use autocomplete tokens for their intended purpose.
- Do not force users to memorize or transcribe information across screens.
- Show progress and the current step.
- Retain entered data when safely correctable errors occur.
- Use direct, short, consistent phrasing.
- Provide accessible alternatives to CAPTCHA.
- Support passkeys and suitable verification methods.

### 4.2. CAPTCHA and bot defense

CAPTCHAs can create significant barriers for users. If bot defense is needed:

- Prioritize server-side risk signals and rate limiting before forcing users to solve a challenge.
- Do not offer image-only CAPTCHAs; provide an accessibility-equivalent alternative.
- Do not require an audio-only challenge since users may be deaf/hard of hearing or in a noisy/quiet environment.
- Do not force users to solve complex puzzles or rely on color perception.
- Provide a support option when a challenge cannot be completed.
- Evaluate the abuse potential of every fallback; do not allow unlimited bypasses.

## 5. Semantic HTML and sign-in form structure

Native HTML controls generally have better semantics and keyboard behavior than custom controls. Every input needs a properly bound label, clear description, and announced error state.

### 5.1. Labels, instructions, and autocomplete

Illustrative form example:

~~~html
<form action="/login" method="post">
  <div>
    <label for="username">Email or username</label>
    <input
      id="username"
      name="username"
      type="text"
      autocomplete="username"
      required
      aria-describedby="username-help"
    />
    <p id="username-help">
      Enter your registered email or username.
    </p>
  </div>

  <div>
    <label for="password">Password</label>
    <input
      id="password"
      name="password"
      type="password"
      autocomplete="current-password"
      required
    />
  </div>

  <button type="submit">Sign in</button>
</form>
~~~

This is a structural example; production requires CSRF protection, server-side validation, rate limiting, and error handling. Never use placeholders as the sole label because placeholders disappear upon typing and often have low contrast.

Autocomplete tokens help password managers and browsers understand fields:

- `username` for the identifier used to sign in.
- `current-password` for the current password.
- `new-password` for a new password.
- `one-time-code` for a one-time code.
- `email` or `tel` when the field specifically requires an email address or phone number.

Do not set semantically incorrect autocomplete tokens just to force or block password managers.

### 5.2. Grouping related fields

For multi-character OTPs, use a single clearly labeled input if possible. If the UI uses multiple boxes:

- Announce the total number of characters and current position.
- Support pasting the full code.
- Do not clear data when focus moves.
- Allow editing individual characters via keyboard.
- Do not require drag or touch gestures.
- Provide an accessible name for each box.

Avoid splitting into six boxes unless there is a clear benefit; a single input is usually simpler for screen readers, pasting, and password managers.

## 6. Screen readers and status announcements

Screen readers rely on semantics, labels, roles, states, and focus order. A visually clear interface can still be unusable if information is not programmatically exposed.

### 6.1. Items to verify

- Every input has an accessible name describing its exact purpose.
- Headings reflect structure and hierarchy.
- Buttons/links have unique, understandable names.
- Required states and format instructions are announced.
- Error messages are associated with the corresponding field.
- Status messages are announced when needed without stealing focus unnecessarily.
- Focus order follows a logical sequence.
- Modals/dialogs trap focus appropriately and return focus to the triggering control.
- Newly appearing content is announced without causing loss of context.

### 6.2. Error summaries and field errors

When submission fails:

1. Display a summary at the top of the form.
2. Describe the error count and how to fix them.
3. Link to each erroneous field.
4. Mark fields with `aria-invalid`.
5. Associate error descriptions with `aria-describedby`.
6. Move focus to the summary or first erroneous field using a consistent pattern.

Example:

~~~html
<div id="login-errors" role="alert" tabindex="-1">
  Unable to sign in. Please check your details and try again.
</div>

<label for="otp">Verification code</label>
<input
  id="otp"
  name="otp"
  inputmode="numeric"
  autocomplete="one-time-code"
  aria-invalid="true"
  aria-describedby="otp-error"
/>
<p id="otp-error">This code has expired. Please request a new code.</p>
~~~

Error content must avoid account enumeration. For example, login can use a generic message when identifier/password is invalid; an expired OTP can be reported specifically because the user has already passed the transaction identification step, provided no sensitive data is exposed. Balance usability, privacy, and the threat model.

### 6.3. Live regions

Use live regions for status messages such as “Verifying”, “Code sent”, or “Unable to connect”. Do not wrap the entire form in a live region causing screen readers to re-read everything constantly. Avoid overly chatty announcements on every keystroke.

## 7. Keyboards, switch controls, and focus

Users may navigate using Tab, Shift+Tab, Enter, Space, and assistive technology controls.

- All functionality must be operable by keyboard.
- No keyboard traps.
- Focus indicators are clear and not obscured by sticky headers/modals.
- Focus order matches content order.
- Do not require drag-only interactions; provide buttons or alternative controls.
- Do not move focus automatically without explicit user action.
- Do not auto-submit as soon as the last character is typed if that prevents reviewing/editing.
- Allow showing/hiding passwords via a button with an accessible name and state.
- Interactive targets have appropriate sizes; WCAG 2.2 includes a Target Size (Minimum) criterion with specific exceptions.

### 7.1. Focus after errors

If submission fails, focus should take users where they can understand and fix the error. Never let focus drop to the document body or jump to the top of the page without reason.

### 7.2. Do not rely on hover

Important instructions must not appear only on hover. Tooltips must be reachable by keyboard and touch; essential instructions should be visible directly.

## 8. Vision, contrast, and zoom

- Text and controls meet contrast requirements of the applicable WCAG standard.
- Do not use color as the sole indicator for success/error.
- Support zoom and text resizing without loss of functionality.
- Layout reflows properly at narrow viewports or high zoom.
- Do not clip labels, errors, OTP timers, or submit buttons.
- Focus indicators are sufficiently visible on both light and dark themes.
- Do not convey status solely through animations or unlabeled icons.
- Support high contrast/forced colors where provided by the platform.

Authentication screens usually have concise content, yet users may still need high zoom to read OTPs, recovery instructions, or device details. Test forms under high zoom, text spacing adjustments, and small viewports.

## 9. Timing, timeouts, and OTPs

Short timeouts can cause screen reader users, switch control users, or people needing more time to fail even when entering correct data.

### 9.1. Session timeouts

- Warn before session expiration whenever possible.
- Allow extending the session with an explicit action when policy permits.
- Preserve unsubmitted content if safe.
- When a session expires, explain how to sign in again and retain non-sensitive context.
- Never cause data loss simply because a form timed out.
- For privileged actions, require reauthentication instead of keeping sessions alive indefinitely.

### 9.2. OTP expiry

- Choose TTL based on the threat model and realistic entry time.
- Show remaining time in plain text if a countdown is present.
- Do not rely solely on a spinner or color to indicate expiry.
- Provide a resend path with rate limiting and abuse detection.
- Do not issue multiple concurrent valid OTPs if the server accepts only one; explain that a new code replaces the old one.
- Support paste and autofill.
- Do not clear inputs or shift focus too quickly.
- When a code expires, allow requesting a new one without restarting the entire login.

### 9.3. Countdowns and motion

Countdowns should not fire live announcements every second. Announce helpful milestones such as “Code valid for about one minute” and “Code expired”. Respect reduced motion settings and avoid distracting animations.

## 10. Password managers and password UX

Password managers help users generate and store long, unique passwords, reducing memorization and password reuse. Blocking password managers typically degrades both accessibility and security.

- Allow pasting into password fields.
- Do not block autofill or browser credential managers.
- Use `autocomplete="username"` and `current-password` semantically.
- Use `new-password` for registration/password changes.
- Allow long passwords and passphrases.
- Do not enforce hard-to-remember character-complexity rules without justification; prioritize length and breached-password screening.
- Do not silently truncate passwords.
- Do not automatically trim or normalize passwords in ways that alter the secret the user entered.
- Provide an accessible show/hide password button.
- Do not force users to type passwords twice unnecessarily.

### 10.1. Paste and clipboard

Do not disable paste just to prevent password copy/pasting. Users of password managers, switch controls, or assistive technologies may rely on this action. To defend against credential theft, use phishing-resistant MFA, rate limiting, device security, and detection rather than banning paste.

### 10.2. Password reveal

The show/hide button must:

- Have clear names such as “Show password” and “Hide password”.
- Announce its current state.
- Not lose focus or clear the password.
- Not be enabled by default on public devices where risk exists.
- Preserve the label and autocomplete behavior.

## 11. Accessible MFA UX

MFA takes many forms, and each creates different barriers. Offer security-evaluated choices suited to users’ devices and needs.

| Method | Potential barriers | Improvements |
| --- | --- | --- |
| TOTP app | App switching, transcribing codes, expiry | Paste/autofill, single input, clear timer, alternative factors |
| Push notification | Hard to hear/see prompts, fatigue | Display context, clear approve/deny, rate limit |
| SMS/voice OTP | Network dependency, hearing/accessibility, SIM swap | Provide other methods, do not treat SMS as the strongest factor |
| Security key | USB/NFC ports, physical touch | Support multiple connectors and alternative methods |
| Passkey | Incompatible device/OS/provider | Cross-device flow and assured fallbacks |
| Recovery code | Must save/remember/enter code | Password manager/secure storage and controlled regeneration |

### 11.1. TOTP

- Use a single input box for the code if possible.
- Allow pasting the full code.
- Use numeric input mode without forcing incompatible keyboard layouts across locales.
- Provide clear labels, instructions, and errors.
- Do not auto-advance focus or auto-submit before the user is ready.
- Provide a suitable alternative method; TOTP has no resend, but time-sync/help flows can assist.
- Do not display the TOTP seed after enrollment.

### 11.2. Push MFA

- Display app, location/device context at an appropriate level.
- Approve and Deny buttons have clear labels and adequate touch targets.
- Do not rely solely on green/red colors.
- Limit prompt frequency and apply cooldowns.
- Never ask users to approve “just to test”.
- Allow reporting unsolicited prompts.

### 11.3. Fallback MFA

Fallbacks must not be so weak that they become bypasses. For instance, if the primary factor is a passkey, an SMS fallback can introduce SIM-swap risk; consider account sensitivity and recovery assurance. Multiple independent factors can be offered, rather than forcing users into a single unsuitable method.

## 12. Passkey and WebAuthn UX

Passkeys reduce password memorization and provide phishing resistance through credentials bound to RP ID/origin. However, enrollment and sign-in experiences must support diverse devices, platforms, and assistive technologies.

### 12.1. Enrollment

- Explain what a passkey is in plain language.
- Clarify where the passkey will be stored/synced according to the platform.
- Do not require users to understand private/public key terminology.
- Allow cancelling without locking the account.
- Re-verify the user before adding a credential.
- Name credentials by device/date or let users choose a name.
- Provide ways to manage, view, and remove passkeys.
- Notify when a new passkey is registered.

### 12.2. Sign-in

- “Sign in with a passkey” button has a clear accessible name.
- Support conditional mediation/autofill when supported by platform/browser.
- Do not assume the device has biometrics or a touchscreen.
- Offer cross-device authentication via QR/Bluetooth when supported, along with text instructions.
- Provide a way back to another method without resetting the whole form.
- Explain errors such as “No passkey found for this account” without disclosing account existence where enumeration protection is required.

### 12.3. Biometric UX

Biometrics are typically verified locally on the authenticator/device; the server receives a WebAuthn assertion rather than fingerprints or facial scans. The interface should explain this accurately and never claim the website stores biometrics. Alternatives must also be available when users cannot or prefer not to use biometrics.

### 12.4. Fallbacks and account recovery

Passkeys do not eliminate the need for recovery. Users can lose devices, lose access to a cloud account, or switch platforms. Provide a verified, audited recovery process with notifications and reviews of old sessions/factors. Never use a weak email link as fallback for high-assurance accounts.

## 13. Error messages and privacy

Error messages must be helpful without leaking data to attackers.

### 13.1. Login errors

For identifier/password, a generic message like “Unable to sign in with these details” helps reduce account enumeration. Still, give clear troubleshooting guidance: check keyboard layout, try a password manager, use recovery, or contact support. Never display error codes alone.

### 13.2. MFA errors

Specific messages may be appropriate once the user has started a challenge:

- “Incorrect code. Check the latest code in your authenticator app.”
- “Code expired. Request a new code.”
- “Verification prompt expired. Restart to receive a new request.”
- “This device does not support this method. Choose another verification option.”

Never display seeds, tokens, recovery codes, or detailed policy reasons that could help attackers bypass controls.

### 13.3. Do not blame the user

Avoid messages like “You typed it wrong” or “You followed the wrong steps”. Use sentences describing status and the next action. Users may fail due to network issues, device clock drift, server errors, or authenticator problems.

## 14. Recovery UX and support-assisted authentication

Recovery is often the weakest link in authentication. An accessible flow with weak identity proofing allows attackers to take over accounts.

### 14.1. Recovery journey

1. Inform users of available recovery methods.
2. Explain what information to prepare and the expected timeframe.
3. Allow choosing a method suited to their abilities/devices.
4. Verify identity with assurance commensurate with the account.
5. Display pending status and how to continue.
6. Notify via previously verified channels.
7. After recovery, revoke sessions/factors/tokens according to policy.
8. Provide ways to re-enroll passkeys/MFA and review security history.

### 14.2. Do not rely on a single channel

If SMS does not work or the user cannot hear phone calls, provide alternatives with appropriate assurance. If email is compromised, do not rely on that email alone as independent proof. Combine recovery codes, trusted devices, identity proofing, or support workflows with dual control.

### 14.3. Support agents

- Support interfaces have clear, accessible guidance.
- Never ask users to read OTPs or send recovery codes.
- Agents must not view passwords, private keys, or secrets.
- Factor resets require verifying the actor/subject and approval.
- Support actions are audited.
- Users are notified after security changes.
- Provide escalation paths when users cannot complete standard methods.

## 15. Localization and plain language

- Use the user’s selected language and preserve it throughout the flow.
- Avoid unreviewed machine translation of critical security terms.
- Use short sentences, direct verbs, and step-by-step instructions.
- Do not rely on idioms, colors, or cultural symbols.
- Format dates, times, numbers, and phone numbers by locale.
- Do not assume all personal names or emails follow one specific format.
- Allow text resizing and do not truncate longer translated strings.
- Explain terms like passkey, authenticator, and recovery code with examples.

Do not pack excessive technical detail into login errors. Offer a “Learn more” link to accessible help documentation.

## 16. Mobile, responsive, and assistive technology

### 16.1. Mobile

- Sufficiently large targets with adequate spacing.
- Support OS screen readers and switch controls.
- Do not rely on complex gestures.
- Support paste/autofill and appropriate keyboards.
- Do not require switching apps repeatedly in ways that lose transaction state.
- Cross-device QR flows include text instructions and alternatives.
- Orientation changes do not lose data.
- Opening the keyboard does not obscure the continue button or errors.

### 16.2. Desktop

- Entire flow operable by keyboard.
- Browser password managers/autofill work properly.
- Zoom/reflow does not drop buttons or information.
- Dialogs, popups, and external identity providers have proper focus management.
- Do not open new tabs unexpectedly without warning.

### 16.3. Assistive technologies

Test with representative combinations:

- NVDA/JAWS with common desktop browsers.
- VoiceOver on macOS/iOS.
- TalkBack on Android.
- Keyboard-only.
- Switch control or voice control where supported by the platform.
- Browser zoom and OS text scaling.
- High contrast/forced colors and reduced motion.

You do not need to claim support for every conceivable combination. Define a support matrix, test across real user groups, and document known limitations.

## 17. Security and accessibility together

Accessibility does not require lowering assurance. You can often improve both by reducing error-prone interactions, increasing options, and using stronger verification.

| Issue | Barrier-creating practice | Better design |
| --- | --- | --- |
| Password manager | Blocking paste/autofill | Allow managers, breached-password screening, and MFA |
| CAPTCHA | Image-only puzzles | Risk-based defense and accessible alternatives |
| OTP | Six hard-to-paste boxes, too-short timeout | Single input, autofill, retries/rate limits |
| MFA | Single unsuitable factor | Multiple assurance-evaluated factors |
| Recovery | Single email link | Multiple recovery paths with identity proofing |
| Session | Unexpected timeout | Warnings, controlled extension, and reauth |
| Passkey | Mandating one platform | Support cross-device and safe fallbacks |
| Support | Agent reads/receives OTP | Agent verifies via workflow without viewing secrets |

### 17.1. Alternative methods must have commensurate assurance

When providing an alternative:

- Define the threat model and required assurance.
- Evaluate possession, user verification, phishing resistance, and replay.
- Bind the alternative to the right account/transaction.
- Limit rate, TTL, and attempt counts.
- Audit enrollment, use, reset, and recovery.
- Require step-up/approval for sensitive accounts or actions.

Never create shared accessibility bypasses or easily guessed questions. An alternative method must be a separately designed and tested authentication flow.

### 17.2. Do not turn accessibility into device fingerprinting

Do not track or profile users based on inferred disabilities. Device signals may serve security with appropriate purpose and consent/policy, but must not be used to deny service because a user uses assistive technology, browser extensions, or uncommon devices.

## 18. Example: accessible OTP form

A good OTP form needs clear labels, paste/autofill support, error association, and status announcements.

~~~html
<form id="verify-form" action="/verify" method="post">
  <h1>Verify sign-in</h1>
  <p id="otp-instructions">
    Enter the 6-digit code from your authenticator app. You can paste the entire code.
  </p>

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
    aria-describedby="otp-instructions otp-error"
  />
  <p id="otp-error" hidden></p>

  <button type="submit">Verify</button>
  <button type="button" id="use-another-method">
    Use another method
  </button>
  <p id="status" role="status" aria-live="polite"></p>
</form>
~~~

This illustrative example needs server-side validation, CSRF protection, throttling, and transaction binding. If the code is invalid, remove `hidden`, set `aria-invalid=true`, update the error text, and move focus consistently. Do not auto-submit the form simply because six characters were entered; users need an opportunity to review and confirm deliberately.

### 18.1. Server-side validation

~~~java
public VerificationResult verifyOtp(
        AuthTransaction transaction,
        String submittedCode,
        PrincipalContext principal) {

    if (!transaction.belongsTo(principal.accountRef())) {
        return VerificationResult.genericFailure();
    }
    if (transaction.isExpired(clock.instant())) {
        return VerificationResult.expired();
    }
    if (!rateLimiter.allow(principal.accountRef(), transaction.id())) {
        return VerificationResult.tryLater();
    }

    boolean valid = otpVerifier.verify(
        transaction.factorRef(),
        submittedCode
    );
    if (!valid) {
        audit.recordOtpFailure(principal.safeRef(), transaction.safeRef());
        return VerificationResult.invalid();
    }

    transactionStore.consumeOnce(transaction.id());
    audit.recordOtpSuccess(principal.safeRef(), transaction.safeRef());
    return VerificationResult.success();
}
~~~

This is pseudocode. Production requires race-condition protection when consuming transactions, retry limits, TOTP secret protection, policy-compliant clock drift handling, and ensuring audits never record codes. An accessible UI does not replace server-side checks or replay protection.

## 19. Design and testing workflow

A practical workflow:

1. **Map journey:** list login, step-up, enrollment, recovery, logout, and error paths.
2. **Identify barriers:** assess visual, auditory, motor, cognitive, language, and device barriers.
3. **Threat model:** define assurance, attacker paths, and fallback risks.
4. **Design alternatives:** select multiple methods with commensurate security.
5. **Build semantic UI:** native controls, labels, instructions, focus, and error states.
6. **Automated checks:** axe/linter/accessibility tree, HTML validation, and unit tests.
7. **Manual tests:** keyboard, screen reader, zoom, contrast, mobile, and timeouts.
8. **User testing:** invite users with diverse needs and compensate them fairly.
9. **Security testing:** rate limits, enumeration, replay, session binding, and recovery abuse.
10. **Release and monitor:** track completion/drop-off, support cases, and security signals.

### 19.1. Do not measure only login success rate

Useful metrics:

- Completion rate per step and method.
- Drop-off at password, MFA, passkey enrollment, and recovery.
- Error/retry rates and timeout rates.
- Alternative method usage rates.
- Time to complete per flow without unnecessary sensitive classification.
- Support contact and recovery failure rates.
- MFA bypass/exception rates.
- Account takeover/fraud rates.
- Accessibility defect severity and time to remediate.

Do not infer disabilities from analytics. If group-level analysis is required, use voluntary research, privacy reviews, and minimal data.

## 20. Accessible authentication test matrix

| Scenario | Expected result |
| --- | --- |
| Keyboard-only login | All fields, buttons, and links work; focus is clear |
| Screen reader reading password form | Labels, required states, instructions, and errors are announced |
| Password manager autofill | Username/password fill properly without being blocked |
| Paste password | Works normally |
| Zoom 200–400% | No loss of content or functionality; layout reflows cleanly |
| High contrast/forced colors | Focus, controls, and errors remain perceivable |
| Color disabled | Error/success still have text/icons/semantics |
| Screen reader receiving OTP error | Error bound to input and announced |
| Paste full OTP | Single paste enters the entire code properly |
| OTP expired | Clear message and way to request a new code |
| Running countdown | Does not spam live announcements every second |
| Keyboard navigation in MFA modal | Proper focus trapping and return of focus |
| Switch control selecting passkey | Controls have proper labels and targets |
| Voice control activating button | Accessible name matches visible text |
| Uncompletable CAPTCHA | Accessible alternative with anti-abuse controls |
| User unable to use SMS | Assurance-evaluated alternative factor/recovery |
| Passkey absent on device | Cross-device/fallback explained without resetting flow |
| Passkey enrollment cancelled | Account can still use existing methods |
| Recovery contact recently changed | Recovery has appropriate step-up/delay/verification |
| Session nearing expiration | Warning announced with valid options |
| Session expires during entry | Safe data preserved or continuation path provided |
| Identifier/password error | Does not reveal account existence |
| MFA error | Explains how to fix without revealing secrets |
| Reduced motion user | No animation required to understand state |
| Locale with longer text | Labels, errors, or buttons not clipped |
| Mobile keyboard open | Continue button and errors not covered |
| Orientation change | Form state not unexpectedly lost |
| Support-assisted recovery | Never asks for OTP/password; actor/approval audited |
| Alternative MFA | Commensurate assurance, rate limiting, and replay protection active |
| Wrong WebAuthn origin | Server rejects assertion even if UI is accessible |
| OTP replay | Server rejects already-consumed transaction |

## 21. Common design mistakes

| Mistake | Impact | Improvement |
| --- | --- | --- |
| Placeholder instead of label | Screen readers and users easily forget field purpose | Persistent label properly bound to input |
| Image-only CAPTCHA | Excludes blind/low-vision users | Accessible alternative and risk-based bot defense |
| Blocking paste/autofill | Hinders password managers and assistive technology | Allow paste/autofill, strengthen server defenses |
| Multi-box OTP without paste support | Slow entry and hard to correct | Single input or solid paste/focus support |
| Too-short OTP timeout | Users needing extra time fail | Reasonable TTL, resend, and alternatives |
| Color-only errors | Users who cannot distinguish colors miss errors | Text, labeled icons, and field association |
| Unexpected focus jumping | Disorientation and hard navigation | Deliberate focus management |
| Push-only MFA | Unsuitable for some devices and prone to fatigue | Multiple factors, context, and rate limits |
| Platform-locked passkey | Locks out users outside that platform | Cross-device flow and safe fallbacks |
| Email-only recovery | Compromised mailbox can compromise account | Independent channels and identity proofing |
| Support receiving OTPs | Creates credential exposure channel | Agents never view secrets, audit and approval |
| Unwarned timeout | Data loss and repeated work | Warnings, continuation, and reauth |
| Custom controls lacking semantics | Screen readers miss roles/states | Native HTML and accessibility tree testing |
| Weak accessibility bypass | Attackers pick the least protected path | Commensurate assurance for all alternatives |
| Testing only with automated scanners | Misses focus, timing, and cognitive barriers | Manual and user testing |

## 22. Practical scenario

A service portal requires password login, then an image CAPTCHA, then SMS OTP. The CAPTCHA has no alternative; the OTP uses six auto-advancing boxes, expires after 20 seconds, and blocks paste. Users can call support to remove MFA, but agents only ask for date of birth and email. After login, the session expires abruptly after 5 minutes with no warning.

**Task:** redesign the flow to be more accessible while preserving assurance.

**Analysis approach:**

1. Replace the image-only CAPTCHA with risk-based bot defense, rate limiting, and a challenge with accessible alternatives.
2. Allow password managers, paste, and semantically accurate autocomplete; offer passkeys if appropriate.
3. Replace the six-box OTP with a single input with label, input mode, `one-time-code` autocomplete, paste, and error association.
4. Adjust TTL to match the threat model and usability; provide rate-limited resend without spamming countdown announcements.
5. Add alternative factors such as TOTP/passkey/security key per assurance and supported devices; do not treat SMS as the sole fallback.
6. Replace date-of-birth/email questions with identity proofing/support workflows carrying proper assurance, dual control when needed, and auditing.
7. Warn before session timeout, allow controlled extension, and preserve safe content.
8. Test keyboard, screen reader, zoom, mobile, reduced motion, recovery abuse, replay, and account enumeration.
9. Invite users with diverse needs to usability tests; fix errors prioritized by impact.

## 23. Self-check questions

1. **What is accessible authentication?** Authentication flows that users with diverse abilities and interaction methods can complete safely and independently.
2. **Why must accessibility cover recovery?** Recovery may be the only path to regain an account and is often a security weak point.
3. **What does WCAG 2.2 3.3.8 address?** Avoiding requiring cognitive function tests in authentication unless conditions/exceptions defined by the criterion are met.
4. **Should password paste be blocked to prevent theft?** No; allow password managers and protect with MFA, rate limiting, phishing resistance, and detection.
5. **Why is a single OTP input usually better than six boxes?** Easier to label, paste, autofill, edit errors, and navigate with a screen reader.
6. **Do passkeys automatically solve all accessibility barriers?** No; enrollment, devices, cross-device flows, fallbacks, and recovery still require design.
7. **Should MFA be waived for assistive technology users?** No; provide alternative methods with commensurate assurance.
8. **How should error messages behave?** Clearly state how to fix, be announced by assistive technology, and not reveal information aiding enumeration.
9. **Why must timeouts be carefully evaluated?** Users may need extra time to read, listen, switch apps, or enter data.
10. **How do you verify accessibility?** Combine automated checks, keyboard/screen reader/manual testing, and research with real users.

**Takeaway:** Accessible authentication is the ability to complete the full journey of sign-in, MFA, enrollment, and recovery via diverse interaction methods. Use semantic controls, clear labels and errors, allow password managers/paste, design usable OTPs and passkeys, manage timeouts reasonably, and provide alternatives with commensurate assurance. Never solve accessibility by waiving MFA or weakening recovery; test alongside assistive technologies and users with diverse needs.
