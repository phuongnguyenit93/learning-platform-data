# Recovery page autofill

## 1. Autofill assists input, not verification of recovery authority

**Recovery page autofill** refers to browsers, operating systems, or password managers helping fill in data on recovery pages. That data may be an account name, a newly generated password, or a verification code just received.

This feature reduces friction when users are in trouble: forgotten passwords, lost authenticator devices, or completing recovery on mobile. However, fast filling does not mean the data matches the record currently being processed.

For example, Lan has personal and work accounts. The password manager suggests credentials for her personal account, while the server's recovery session belongs to her work account. If the application chooses the target account based on whichever field was just filled, browser assistance can turn into changing the wrong account.

A clear boundary must be maintained:

```text
Browser suggests or fills a value
    → User can review and edit according to field type
    → Form submits the value to the server
    → Server verifies record, proof, and execution authority
```

No HTML attribute replaces the final verification step. Autofilled passwords, OTPs, or recovery codes remain inputs requiring validation.

## 2. Declaring the exact purpose of each field

The `autocomplete` attribute describes the semantic meaning of the data a field expects. HTML distinguishes usernames, current passwords, new passwords, and one-time codes. These types are defined in [HTML Standard: Autofill](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#autofill).

| Field in recovery flow | Semantically appropriate value | What to avoid |
| --- | --- | --- |
| Identifier used to sign in | `username` | Treating every email box as the same purpose |
| New password | `new-password` | Marking it as the password currently in use |
| Confirm new password, if present | `new-password` | Using `current-password` for the confirmation box |
| Current password in a separate re-auth step | `current-password` | Adding this requirement to lost-password flows without an alternative branch |
| Verification OTP | `one-time-code` | Treating OTPs as long-term passwords |
| New contact email address | `email` when truly contact data | Automatically switching the account being recovered to the newly filled address |

An email address may double as a username, yet attributes must reflect the **role of the field at the current step**. For instance, an identifier input starting recovery differs from an input proposing a replacement contact email after verification.

Actual suggestion behavior also depends on browsers, password management tools, and user settings. Do not design flows that only work when autofill triggers.

## 3. Password reset forms must use new-password

A password reset page asks the user to create a new credential. Marking this input as `current-password` misstates its meaning and can cause password managers to offer inappropriate suggestions.

`new-password` is used for both the new password box and the confirm new password box if the product includes a confirmation field. This usage is described in [MDN: autocomplete](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/autocomplete#new-password).

Markup example for a step already holding valid recovery context:

```html
<form id="reset-password-form"
      action="/recovery/password"
      method="post">
  <input type="hidden"
         name="csrf_token"
         value="{{ csrf_token }}">

  <label for="recovery-username">Account being recovered</label>
  <input id="recovery-username"
         name="username"
         type="text"
         autocomplete="username"
         value="{{ verified_username }}"
         readonly>

  <label for="new-password">New password</label>
  <input id="new-password"
         name="new_password"
         type="password"
         autocomplete="new-password"
         required>

  <label for="confirm-new-password">Confirm new password</label>
  <input id="confirm-new-password"
         name="new_password_confirmation"
         type="password"
         autocomplete="new-password"
         required>

  <button type="submit">Reset password</button>
</form>
```

Values inside `{{ ... }}` are placeholders for server-side templates to populate and escape properly for HTML context. This is a form-structure example, not a complete endpoint.

Several limitations of the example must be understood clearly:

- `verified_username` is included on the page only when verification level and privacy policy allow displaying that identifier. Do not stuff a real email into a hidden input on a public page just to aid autofill.
- `readonly` supports presenting a fixed account; the server must still ignore any attempt to change the target account via this field.
- `required` helps input UX, while the server still checks the password, confirmation match, and reset policy.
- Never echo the user's submitted password back into the `value` attribute when rendering an error message.
- The CSRF token in the example does not substitute for server-established recovery authority.

If the product uses a single password input with visibility toggle instead of a confirmation field, that field's semantics remain `new-password`. The lesson does not require every product to have two boxes.

## 4. Do not use autocomplete=off as a security barrier

The following example does not prove password managers will stop intervening:

```html
<form autocomplete="off">
  <input type="password" name="password">
</form>
```

Browsers may ignore `autocomplete="off"` on login fields in order to continue supporting password management. Even a properly declared value is a hint to the browser, not an enforcement power over every tool. See [MDN: Managing autofill for login fields](https://developer.mozilla.org/en-US/docs/Web/Security/Practical_implementation_guides/Turning_off_form_autocompletion#managing_autofill_for_login_fields).

In the reference design:

- New passwords are declared accurately as new passwords.
- Secret fields are useful only within a carefully considered interaction.
- Fields lacking a matching standard purpose must not be given a made-up token and treated as protected.
- The server never lowers verification requirements based on whether the page enabled or disabled autofill.

Do not use names like `autocomplete="recovery-password-never-fill"` to create the impression of a standard data semantic.

Another risky example is using multiple decoy inputs to "catch" filled passwords. Within this lesson's scope, that structure is not chosen: it makes the relationship between visible fields, submitted data, and UI state harder to understand. Forms should accurately describe the data the user is actually supplying.

## 5. OTPs are code strings, not numbers for arithmetic

Suppose the product issues six-digit OTPs. A reference input field:

```html
<form id="recovery-otp-form"
      action="/recovery/verify-code"
      method="post">
  <input type="hidden"
         name="csrf_token"
         value="{{ csrf_token }}">

  <label for="recovery-otp">6-digit verification code</label>
  <input id="recovery-otp"
         name="otp"
         type="text"
         inputmode="numeric"
         autocomplete="one-time-code"
         pattern="[0-9]{6}"
         maxlength="6"
         aria-describedby="otp-help"
         required>

  <p id="otp-help">
    Enter the code sent for the current recovery request.
  </p>

  <button type="submit">Verify code</button>
</form>
```

Pairing `type="text"` and `inputmode="numeric"` fits when data is a digit string and a numeric keypad is desired. The [SMS OTP form best practices](https://web.dev/articles/sms-otp-form#use_the_input_element) guide demonstrates this pattern alongside `autocomplete="one-time-code"`.

The code `004271` has six characters. If application code casts it to a number, it can turn into `4271`. Hence, the example keeps OTPs as strings from form receipt through comparison.

`pattern` and `maxlength` in the markup above hold only under a six-digit assumption. If a product uses different lengths or includes letters, the data contract must change accordingly; never truncate a valid code to fit an off-the-shelf component.

In this design, the product uses one input for the entire code to keep typing and pasting simple. If the UI renders multiple boxes, it must still consistently handle entering the whole code, editing one character, and using assistive tools.

## 6. Autofilling a code does not mean it belongs to the right record

Lan might have just requested recovery in two tabs. Both old and new codes may appear on the device. An input tool suggesting a code does not prove that code:

- Belongs to the current account.
- Belongs to the currently active issuance.
- Has not expired.
- Has not already been used.
- Authorizes the requested action.

The server must match against the recovery record's context. Pseudocode example:

```text
verifyRecoveryCode(recoverySession, submittedCode):
    requireValidRequestProtection()
    requireAttemptBudget(recoverySession.challengeId)

    challenge = loadChallenge(recoverySession.challengeId)
    require challenge.accountId == recoverySession.accountId
    require challenge.purpose == recoverySession.purpose
    require challenge is active and not expired
    require submittedCode matches challenge

    atomically consume challenge and advance permitted recovery state
```

This describes the responsibility boundary, not full production implementation code. Comparison, code storage, and race protections must suit the real system.

When resending a code, policy must clearly state whether the previous code remains accepted or was revoked. The UI should explain that in plain language. Never let the screen say "use the latest code" while the server cannot distinguish between issuances.

SMS autofill is also not guaranteed to work identically across all platforms. Manual typing or pasting must remain available. When codes expire, resend requests must face the same anti-abuse limits as other request paths.

## 7. SMS OTP hints and domain binding

When using SMS OTP, products can adopt a domain-bound format so assistive tools recognize context better.

Illustrative example:

```text
Your recovery code is 004271.
Do not share this code with anyone.

@accounts.example.com #004271
```

The final line binds domain and code per [WICG: Origin-bound one-time codes delivered via SMS](https://wicg.github.io/sms-one-time-codes/#authoring). This is a community proposal document; support depends on the platform.

This is a helper layer for receiving and suggesting codes. It does not make SMS OTP immune to all phishing forms, nor does it replace checks at the verification endpoint.

The lesson's design does not auto-submit the form simply because the code box reached full length. Users can review the active step and explicitly confirm. In flows that do auto-advance, the product must clearly decide which actions only verify the code and which actually change credentials.

Never treat selecting a code from suggestions as consent to remove MFA, change recovery email, or create a new passkey. Each permission must stay within the scope granted to the record.

## 8. Backup recovery codes must be distinguished from passwords and fresh OTPs

Pre-issued backup codes may contain letters, digits, and separators. Their experience differs from freshly issued short SMS codes.

An illustrative UI choice:

```html
<label for="backup-code">Backup recovery code</label>
<input id="backup-code"
       name="backup_code"
       type="text"
       autocomplete="off"
       autocapitalize="off"
       spellcheck="false"
       aria-describedby="backup-code-help"
       required>

<p id="backup-code-help">
  Enter an unused backup code you saved previously.
</p>
```

In the example, `autocomplete="off"` expresses the intent not to suggest previously entered values. It does not guarantee browsers, extensions, or external tools will not save or fill data.

Do not force a numeric keypad if codes contain letters. Also do not automatically change case, strip punctuation, or substitute lookalike characters unless the issuance rules allow normalizing in that manner.

Backup codes can be single-use evidence even though they are not newly sent OTPs. If a product chooses to support filling codes from secret-management tools, describe the interaction clearly. Never label backup codes as `current-password` just to leverage an existing prompt.

The server still determines whether a code is valid, which account it belongs to, and whether it has been used. Values displayed in the input cannot select the target account by themselves.

## 9. Supporting password managers and pasting

Users may need to paste new passwords or recovery codes from saved tools. Blocking paste does not prove the typist is the legitimate owner and can make using long, random secrets harder.

OWASP recommends permitting paste into username, password, and MFA fields alongside proper HTML form controls. See [Authentication Cheat Sheet: Password Managers](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#password-managers).

For the example recovery form:

- Submit buttons must not depend on the user generating a certain number of keystrokes.
- Pasting or autofill must not automatically be classified as bot behavior.
- The UI must not clear a valid value simply because it was filled without the keystroke events the app expected.
- Show-password buttons, if present, use `type="button"` so they do not accidentally submit the form.
- Input state and error messages must reflect the actual value the form will submit.

If the application uses a framework to manage form state, do not assume every input path resembles a sequence of keystrokes. Reading and validating data on submit must match the current input, rather than relying solely on a frontend-inferred "typed" flag.

A manual typist can still enter a stolen code. Conversely, a password manager user can still be the legitimate account owner. Verification decisions must rest on evidence and appropriate risk policies.

## 10. Maintaining the right account across steps and reporting accurate outcomes

In the lesson's example, the server determines the target account from the verified recovery session or grant. The `username` field on the form helps users recognize context and assists credential managers; it is not an authorization source.

If Lan is recovering her work account yet sees personal account suggestions, there must be a way to notice the difference. Never automatically switch recovery records just because the user picked an item from a suggestion list.

If switching accounts is needed, the flow can require returning to initiation and building the appropriate record. Never let a token issued for account A affect account B by editing an email input.

After the password is genuinely updated, the UI transitions to a clear completion state. Navigating or removing the password form upon success can help password managers detect the change; this guidance is noted in [web.dev: Sign-in form best practices](https://web.dev/articles/sign-in-form-best-practices#ensure_successful_form_submission).

Two outcomes must be distinguished:

```text
Server accepted and updated the password
    ≠
Password manager successfully saved the new value
```

Applications do not control every credential-saving decision made by browsers or extensions. Notices should describe outcomes the server actually knows, rather than claiming every copy stored on the device has been synchronized.

## 11. Protecting filled data and preserving assurance levels

New passwords, OTPs, and backup codes in forms are all sensitive data. The `type="password"` attribute masks visual display, but is not an encryption layer shielding data from scripts running on the page.

In the reference design:

1. Never send secret field values to analytics, session replay, or error reports.
2. Never save password or recovery-code drafts in localStorage merely to auto-restore forms.
3. When requests fail, never write secrets into error messages or logs.
4. Never submit forms to endpoints dictated by arbitrary URL parameters.
5. When a recovery session expires, data still filled on screen does not make the session valid again.
6. Upon completion or cancellation, close the recovery record's authority per policy; clearing inputs in the UI does not replace this step.

For someone who lost MFA, a passkey, or an authenticator device, autofill can make entering remaining recovery proof easier. It creates no extra proof, replaces no identity verification, and permits skipping no requirements of sensitive actions.

The value of autofill lies in helping users supply the right data more easily. The value of recovery lies in the server accepting that data only for the exact account, exact purpose, and exact scope of authority.
