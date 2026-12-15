# Secure Password Reset Form Design

## Objectives and Scope

In the **Password Reset** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, the password reset form is where the user chooses a new sign-in secret after completing a verification step accepted by policy.

This form sits within the account recovery journey for a forgotten password. It must coordinate with risk evaluation, single-use tokens, abuse prevention, and session controls. If the user has also lost MFA, a passkey, or an authentication device, permission to set a new password does not implicitly include permission to alter those methods.

After this lesson, learners should be able to:

- Distinguish between the recovery-request form, the change-password form, and the password-reset form.
- Design input fields, messages, password manager support, and accessibility.
- Keep password policy consistent between the UI and the server.
- Bind the form to recovery authority for the exact account, purpose, and validity window.
- Handle duplicate submissions, expired tokens, multiple tabs, and network errors without setting the password twice.
- Define criteria for transitioning to the success screen and handling sessions after the change.

Paths, states, policies, and code in this lesson are design examples. They are not reports about a deployed or tested system.

## 1. Distinguishing Three Forms with Different Purposes

| Form | What Is the User Doing? | Basis for Authorizing the Action |
| --- | --- | --- |
| Recovery request | Entering an identifier to request instructions or a link | Not yet sufficient to change the password |
| Change password | Changing the password in an already signed-in context | Active session and appropriate re-authentication requirements |
| Password reset | Choosing a new password after a recovery flow | Server-verified reset authority |

The reset form normally does not ask for the old password because the user may have forgotten it. The absence of the old password must be compensated by valid reset authority, not by trusting that the user opened the right page.

The form should also not allow entering an arbitrary email or accountId to choose which account gets modified. The subject of the operation must be derived from server-managed recovery authority.

If the browser is signed into account A while opening a reset link for account B, the server must operate on the link's true principal. Never substitute the account from an ordinary login session for the principal of the recovery grant.

## 2. Security Contract of the Form

Before building the interface, define the invariants that must always hold:

1. Only authority scoped to password reset may open the corresponding operation.
2. Target account and tenant are obtained from authoritative server-side data.
3. Every submission must re-check authority status and expiration.
4. Violating password policy does not modify login credentials.
5. Two competing requests cannot both consume one grant.
6. Success is reported only after the change has been durably committed.
7. Passwords, tokens, and CSRF tokens must not be placed in URLs, logs, or analytics systems.
8. Completing the form does not automatically grant a full login session.
9. Resetting a password does not automatically disable MFA or add a passkey.

OWASP recommends re-entering the password to confirm, applying the same application password policy, storing the password securely, notifying about the change, and returning the user to the normal login flow. See [OWASP Forgot Password: User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

It is crucial to distinguish **whether a page can be displayed** from **whether the operation is permitted to execute**. Rendering the form is not the final authorization check.

## 3. From Recovery Link to Form

The examples in this lesson use a reset context: short-lived server-side state dedicated solely to resetting the password. The browser holds a cookie containing a random identifier referencing that state.

~~~mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Recovery Service
    participant D as Data Store

    U->>B: Open recovery link
    B->>R: GET link with token
    R->>D: Verify token and scope
    D-->>R: Current state
    R-->>B: Create reset context, redirect to clean form URL
    U->>B: Enter and confirm new password
    B->>R: POST form with context and CSRF token
    R->>D: Re-check authority, update, and consume atomically
    D-->>R: Commit succeeded
    R-->>B: Navigate to result
    U->>B: Sign in through normal flow
~~~

### 3.1. Opening the Link Must Not Change the Password

Email may be visited by link scanners before the user opens it. Browsers may also prefetch or reopen the page.

Therefore, GET or HEAD must never change the password, disable MFA, or mark the reset authority as successfully consumed. Temporary state may be checked and created to display the form, but exercising the authority must be tied to a valid confirmation action.

This design aligns with the semantics of safe HTTP methods; see [RFC 9110, Section 9.2.1](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

### 3.2. Do Not Keep the Token in the Form URL

An illustrative flow:

~~~text
GET  /account/password-reset/start?token=<reset-token>
     -> validate token
     -> create new reset context, do not reuse client-chosen ID
     -> redirect to /account/password-reset/form

POST /account/password-reset/complete
     -> submit password, confirmation, and CSRF token
     -> cookie references reset context
     -> no need to submit email or accountId to select account
~~~

The reset context references the original grant; it does not extend that grant's lifetime. If the token only had one minute left, creating a new context must not turn its lifetime into ten minutes.

Redirecting to a clean URL reduces the chance of the token appearing in subsequent links and resources. It does not erase copies already present in email, history, or logs from the initial request. Data redaction must be configured directly at proxies, applications, and tracing.

### 3.3. The Context Has Narrow Scope Only

A valid context may be bound to:

| Attribute | Meaning |
| --- | --- |
| Account and tenant | Identifies a unique principal |
| Original recovery grant | Checks actual status upon form submission |
| Purpose PASSWORD_RESET | Cannot be used for changing email, MFA, or passkeys |
| Expiration | Disallows use after the expiry timestamp |
| CSRF token | Binds the request to the corresponding form and context |
| Completion state | Prevents the context from continuing to write after success |

The context cookie must not be treated by the authentication system as a login cookie. After completion, the context's write capability must end; if a read-only receipt is kept for handling network errors, that receipt must not reopen password-reset permission.

## 4. UI States That Must Be Designed Upfront

| State | Content Shown to User | Form Behavior |
| --- | --- | --- |
| Checking | Checking link | Submission disabled |
| Ready to reset | Two password fields and instructions | Allows input and submission |
| Invalid input | Specific error at the field needing correction | Do not consume authority solely due to input errors |
| Submitting | Updating password | Limit duplicate submissions in UI |
| Link unusable | Instructions to request a new link | Disallow continuing update |
| Unknown outcome | Guidance to check status or retry safely | Do not assert success or failure |
| Success | Password has been reset, button to sign in | Do not redisplay the password |

Example messages:

- "The two passwords do not match. Please check again."
- "This password is too common or has appeared in leaked data. Please choose another password."
- "This link is no longer usable. You can request a new link."
- "Update result not yet received. Please check status before submitting again."

Do not use a generic "An error occurred" message for every situation. Users need to distinguish errors fixable inside the form from cases where they must start a new recovery request.

There is also no need to publicly disclose details such as whether the token exists in the database or which operation revoked it. Invalid states can be grouped into appropriate user-facing messages.

## 5. Components of a Clear Form

A basic form includes:

| Component | Purpose |
| --- | --- |
| Heading "Set a new password" | Identifies this as the step to create a new login secret |
| Policy instructions | States requirements before the user types |
| New password field | Captures the password to be stored |
| Confirmation field | Reduces typos and mismatched values |
| Show password control | Lets users verify input themselves where appropriate |
| Per-field error regions | Indicates clearly what needs fixing |
| "Reset password" button | Confirms a specific action |
| Request new recovery link | Next step when context expires |

Do not add security questions, date of birth, or old addresses onto the form to automatically allow proceeding when the token is invalid. Those facts do not replace the reset authority required by policy.

If displaying the target account is necessary to avoid confusion, display only information commensurate with the current verification level, such as a partially masked identifier. Displayed values must come from the server; never take an account label from the query string.

### Password Manager Support

Both the new password and confirmation fields should declare `autocomplete="new-password"`. Do not use `current-password` for a password being newly created. The HTML standard defines `new-password` for creating or changing a password; see [HTML Standard: autofill](https://html.spec.whatwg.org/multipage/form-control-infrastructure.html#autofill).

Allow pasting into both fields and support password-manager-generated passwords. Blocking the clipboard does not prove users remember better; it may push them toward shorter or easier-to-type passwords.

Do not automatically save in-progress input into `localStorage`, `sessionStorage`, the URL, or session replay tools. Having the user's password manager operate is distinct from the application saving password drafts itself.

## 6. Password Policy Must Come from the Server

The reset form must use the same password contract as the corresponding creation, change, and sign-in flows. Never let the recovery branch have a weaker policy or transform strings differently.

NIST SP 800-63B-4 requires a minimum of 15 characters when a password is used as a single factor; when used only within MFA, shorter passwords may be allowed, with a minimum of eight characters. The document recommends supporting a maximum length of at least 64 characters and not imposing character-composition rules. See [NIST, Section 3.1.1.2](https://pages.nist.gov/800-63-4/sp800-63b.html#passwordver).

This lesson's example chooses a product policy of **15 to 128 Unicode code points**, checking common or breached values and supporting passphrases. The 128 limit is an illustrative choice, not a general NIST requirement.

Distinguish clearly:

| Rule | Role |
| --- | --- |
| Minimum and maximum length | Defines the supported input domain |
| Blocklist of disallowed values | Rejects common, easily guessed, or breached passwords per policy |
| Strength meter | Guides the user; does not decide in place of the server |
| Request size limits | Controls resource usage before deep processing |
| Unicode and encoding rules | Ensures registration, reset, and sign-in use the same value |
| Confirmation check | Detects when the two fields do not represent the same password per contract |

OWASP also outlines strength controls, support for long passwords, and blocking compromised passwords in the [Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html#implement-proper-password-strength-controls).

### Do Not Silently Alter Passwords

Do not automatically trim whitespace, lowercase, strip diacritics, or truncate to meet limits. Users may intentionally include those characters.

If the password contract uses NFC normalization, apply it consistently during reset and sign-in. Comparing the two fields must follow the same published rule; never normalize one field while leaving the other untouched.

UI limits do not replace server validation. In particular, do not assume browser string length, Unicode code point count, and UTF-8 byte length are always identical.

### Do Not Send Passwords to Analytics Services

Do not send keystroke-by-keystroke passwords to analytics systems or strength-checking endpoints not designed to handle secrets.

If checking breached values via an external service, a dedicated data-protection design is required; never send the plaintext password to an arbitrary service. Checking must also never put secrets into a query string.

## 7. Accessible HTML Example

This is a structural sample for a valid form state. The value `{{csrfToken}}` is a placeholder for a server-side template to render using appropriate HTML attribute encoding; it is not a hardcoded value for real use.

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Set a new password</title>
  <script src="/assets/password-reset.js" defer></script>
</head>
<body>
  <main>
    <h1>Set a new password</h1>

    <p id="password-policy">
      Use 15 to 128 characters per system policy.
      You may use a long passphrase or a password
      generated by a password manager.
    </p>

    <div id="error-summary" role="alert" tabindex="-1" hidden>
      <p>Unable to reset password yet. Please check the items marked with errors.</p>
      <ul>
        <!-- Server renders links to fields with errors. -->
      </ul>
    </div>

    <form method="post"
          action="/account/password-reset/complete"
          accept-charset="UTF-8">
      <input type="hidden"
             name="_csrf"
             value="{{csrfToken}}">

      <div>
        <label for="new-password">New password</label>
        <input id="new-password"
               name="newPassword"
               type="password"
               autocomplete="new-password"
               autocapitalize="none"
               spellcheck="false"
               aria-describedby="password-policy new-password-error"
               required>
        <p id="new-password-error"></p>
      </div>

      <div>
        <label for="confirm-password">Confirm new password</label>
        <input id="confirm-password"
               name="confirmPassword"
               type="password"
               autocomplete="new-password"
               autocapitalize="none"
               spellcheck="false"
               aria-describedby="confirm-password-error"
               required>
        <p id="confirm-password-error"></p>
      </div>

      <button id="toggle-passwords"
              type="button"
              aria-controls="new-password confirm-password"
              aria-pressed="false">
        Show password
      </button>

      <button type="submit">Reset password</button>
    </form>

    <p>
      Link no longer usable?
      <a href="/account/recovery">Request new recovery instructions</a>
    </p>
  </main>
</body>
</html>
~~~

The policy displayed in the example must be rendered from the exact same configuration the server uses for validation, rather than copying numbers into multiple places and updating them manually.

The sample omits fixed `minlength` or `maxlength` attributes to avoid turning browser character counting into the source of truth. Early validation may be added if counting rules and policy are synchronized; the server must still validate independently.

When rendering errors:

- Remove `hidden` from the summary region and move focus there when appropriate.
- Link each error to the field needing correction.
- Set `aria-invalid="true"` on the corresponding field.
- Describe errors in text, not only by changing border color.
- Do not re-render the password the user just submitted into the `value` attribute.

WCAG requires identifying errored inputs and describing errors in text when automatically detected. See [W3C: Error Identification](https://www.w3.org/WAI/WCAG22/Understanding/error-identification.html).

### Show Password Control

Illustrative JavaScript for the same-origin script referenced above:

~~~javascript
const toggle = document.getElementById("toggle-passwords");
const fields = [
  document.getElementById("new-password"),
  document.getElementById("confirm-password")
];

toggle.addEventListener("click", () => {
  const reveal = toggle.getAttribute("aria-pressed") !== "true";

  for (const field of fields) {
    field.type = reveal ? "text" : "password";
  }

  toggle.setAttribute("aria-pressed", String(reveal));
});
~~~

The button label stays stable; the pressed state indicates reveal mode. Do not transmit the contents of the two fields when toggling this state.

If JavaScript does not run, the form still submits via POST and the server can still process it. The show-password feature is an input aid, not a requirement to complete the operation.

## 8. Protecting Form Submission Requests

### 8.1. Client Validation Serves UX

The client can catch empty fields, mismatched fields, or inputs failing basic requirements. However, a sender can bypass JavaScript and submit requests directly.

The backend must still verify:

1. The request has a supported structure, encoding, and size.
2. The reset context is still valid and has the right purpose.
3. The CSRF token or equivalent protection mechanism is valid.
4. The operation budget has not been exceeded.
5. Both passwords match per contract.
6. The password satisfies current policy.
7. The recovery grant is still unused, unexpired, and unrevoked.
8. The account remains eligible for this operation.

Never trust client-supplied flags such as `tokenVerified=true`, `passwordStrong=true`, or `mfaRecovered=true` as proof.

### 8.2. CSRF Still Matters Even Without a Login Session

In this design, the browser automatically sends the reset-context cookie. That cookie carries narrow authority, yet it still governs a sensitive operation.

Use the framework's built-in CSRF mechanism where available, or implement an appropriate pattern such as a synchronizer token. The token in the hidden field must be bound to the context and verified on the backend. `SameSite` and `Origin` checks are complementary layers by design; do not assume a `SameSite` cookie alone suffices in every scenario. See [OWASP CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

If the browser opens another link that changes the context, the old form's CSRF token must be rejected when it no longer matches. Never combine a password from an old form with the account of a new context.

CSRF protection does not solve stolen recovery tokens. Someone holding a bearer token can open a new context themselves; that is why tokens, verification flows, and transport must still be protected.

### 8.3. Curb Abuse Before Expensive Hashing

Cheap checks such as structure, context, CSRF, and rate limits must occur before costly password hashing.

Rate limits should coordinate across context, recovery grant, account, request source, and service-wide capacity. Never limit solely by IP or solely by a regenerable cookie.

Failing password policy does not need to consume the reset authority. Users can fix typos within the remaining window. However, attempts must be limited to prevent abuse; do not extend the expiry window just because the user keeps typing.

Unverified requests must also never automatically lock out all valid sign-in methods on the account.

## 9. Password Update and Authority Consumption Must Be Unified

A common bug is checking the token, updating the password, and marking the token used as three independent operations.

~~~text
Request A: sees token unused
Request B: sees token unused
Request A: writes password X
Request B: writes password Y
Request A/B: marks token used
~~~

Both requests may report success while only the last-written password remains effective.

The design must ensure the password update and authority consumption take effect together. Transactions with locks or conditional updates can be used depending on the data store. Invalidating other reset grants on the same account must also be considered under the same policy.

### Java-Style Pseudocode

The following example assumes the account, grant, context, and outbox can coordinate in the same transaction. The APIs describe responsibilities, not ready-made library classes.

~~~java
ResetResult completeReset(ResetRequest request, HttpRequest http) {
    ResetContext context = contexts.requireFromCookie(http);

    csrf.requireValid(context, request.csrfToken(), http);
    limits.requireAllowed(context, http);

    // Read-only receipt does not reopen write authority.
    if (context.hasCompletionReceipt()) {
        return context.completedResult();
    }

    ResetSnapshot snapshot = recovery.requirePasswordReset(context);

    PasswordCandidate candidate = passwordPolicy.requireAcceptable(
            request.newPassword(),
            request.confirmPassword(),
            snapshot.passwordPolicyId());

    // Hash beforehand to avoid holding DB locks during expensive work.
    EncodedPassword encoded = passwordHasher.hash(candidate);

    return transaction.run(() -> {
        Account account = accounts.lock(snapshot.accountId());
        ResetGrant grant = grants.lock(snapshot.grantId());

        // Re-check using authoritative state and time.
        recovery.requireStillAllowed(
                context, grant, account,
                database.currentTime(),
                snapshot.passwordPolicyId());

        account.replacePassword(encoded);
        account.incrementCredentialVersion();

        grant.consume();
        grants.invalidateOtherPasswordResetGrants(account.id());

        ResetResult result = context.completeWithReadOnlyReceipt();

        // Must not contain password, token, or password hash.
        outbox.appendPasswordResetCompleted(account.id());

        return result;
    });
}
~~~

The in-transaction check should cover account, tenant, purpose, expiration, unconsumed status, account state, and relevant policy conditions. Do not treat the pre-hash snapshot as permanently valid data.

If authority expires while the user is typing or during hashing, the write must be rejected per policy. Do not extend the window automatically simply because the form was opened earlier.

If the transaction fails, it must never leave the password changed with the grant still reusable, or the grant lost while the password remained unchanged.

The new password must be stored using a salted password-hashing mechanism with appropriate parameters via a maintained library; do not use plain fast hashes or reversible encryption as normal storage. See [OWASP Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html).

## 10. Duplicate Submissions, Multiple Tabs, and Network Errors

### Double Clicking the Button

Disabling the submit button while processing can reduce confusion, while announcing status to assistive technologies. This is only a UI improvement.

The backend must still guarantee that one grant produces only one change. A later request may receive the receipt of the same operation or be rejected because the grant is no longer valid; it must not write the password a second time.

### Opening Two Tabs with the Same Link

If both tabs can display the form, the first valid submission consumes the grant. The other tab must re-check state upon submission.

Never auto-issue a new token or reopen the grant to "help the second tab work." If the second tab is submitting a different password, it must not overwrite the committed result.

### Opening Another Account's Link in the Same Browser

Shared cookies can overwrite the current context. The old form must be rejected if the binding no longer matches.

Supporting multiple concurrent flows requires dedicated flow IDs and bindings. A hidden field containing `accountId` does not solve the problem because the client can alter that field.

### Timeout After Server Commit

Not receiving a response does not mean the update failed. The request may have committed before the connection dropped on the way back.

One approach is providing a read-only status endpoint bound to that context or receipt:

~~~text
GET /account/password-reset/status
    -> retrieves status of the exact operation in that context
    -> does not resend the password
    -> does not extend authority
    -> does not provide arbitrary account-status lookup
~~~

If status cannot be determined, guide the user to sign in through the normal flow or request new recovery instructions. Do not automatically resubmit a password stored in long-lived storage.

After a successful POST, a 303 redirect to a results page can help prevent the browser from resending the body on reload. A redirect does not replace server-side transactions and replay protection.

## 11. HTTP, Cookies, and Preventing Secret Leakage

The token-intake page, form page, error responses, and result page need appropriate data-protection policies.

Example headers for an illustrative application:

~~~http
Cache-Control: no-store
Referrer-Policy: no-referrer
X-Content-Type-Options: nosniff
Content-Security-Policy: default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'
~~~

The CSP policy must be compatible with actual resources and verified upon deployment. Never add broad third-party sources just to keep an analytics widget running on the password-setting page.

These headers help restrict caching, referrer leaks, page embedding, and resource origins; they do not replace XSS controls or log redaction. See [OWASP HTTP Headers](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html).

The context-reference cookie can use an illustrative structure:

~~~http
Set-Cookie: __Host-reset_ctx=<opaque-random-value>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=600
~~~

The `__Host-` prefix requires `Secure`, `Path=/`, and no `Domain` attribute. Even though the cookie is sent to multiple paths on the same host, the server only accepts it in the corresponding recovery function, never for sign-in. The 600-second value is an example; actual lifetime must still be bounded by the original grant's expiration.

Also ensure:

- Serve only over HTTPS and generate redirects on trusted origins.
- Never derive form submission targets or redirect targets from arbitrary parameters.
- Never store request bodies containing passwords in access logs, APM, tracing, or error reports.
- Never log tokens on the initial request, including at proxies.
- Never embed session-recording tools or ad scripts on this page.
- Never send passwords via GET, query string, or fragment.
- Never include the new password in notification emails or the result page.

`Cache-Control: no-store` is not a command to erase all history or copies already created by users or other software. The entire path of the secret must be designed carefully, rather than just adding a header on the form page.

## 12. Error Contract Between UI and Server

An illustrative contract for a form that already has a context:

| Outcome | Suggested HTTP | Application Code | Handling |
| --- | --- | --- | --- |
| Invalid password or confirmation | 422 | PASSWORD_INPUT_INVALID | Display field error for correction |
| Context no longer usable | 400 | RESET_CONTEXT_INVALID | Stop submitting, instruct to request a new link |
| Invalid CSRF | 403 | REQUEST_NOT_ALLOWED | Do not update; instruct to reopen the flow |
| Attempt budget exceeded | 429 | RESET_RATE_LIMITED | Inform appropriate wait time |
| Temporary error before outcome known | 503 | RESET_TEMPORARILY_UNAVAILABLE | Do not assert success; support checking status |
| Durable completion | 303 | Redirect to result page | Display success, link to sign in |

HTTP status codes are a design choice, not a mandatory set for every system. What matters is that the client does not have to guess state from free-form error text.

Example error response after the context has been validated:

~~~json
{
  "code": "PASSWORD_INPUT_INVALID",
  "fieldErrors": {
    "confirmPassword": "The two passwords do not match."
  }
}
~~~

Never return the password value in JSON. Never include tokens, hashes, full emails, or data-store internals.

Before a context is valid, do not provide per-field errors that could help distinguish accounts or recovery branches. Requesting a new link in an earlier step still needs responses tailored to prevent account enumeration.

If policy changes while the form is open, the server must enforce the authoritative rules and return updated guidance. Do not accept an old policy just because the client sent an old `passwordPolicyId`.

## 13. Success Screen and Session Controls

The success screen must be displayed only based on a commit outcome or trustworthy receipt. Never use a query string like `success=true` as proof that the password was changed.

Content may include:

~~~text
Your password has been reset.

Please sign in with your new password.
If your account has MFA, you will still need to complete that verification step.

[Go to sign-in page]
~~~

Do not automatically sign in using the reset context. When the user signs in afterward, the system creates a new session via the normal mechanism, rather than upgrading the recovery cookie in-place into an authenticated session.

### Old Sessions Do Not Vanish When the Hash Changes

Changing the password hash does not automatically invalidate existing sessions or refresh tokens. An explicit post-reset revocation policy is needed.

In the example, incrementing `credentialVersion` inside the transaction records the change point. This mechanism only works if authentication components actually inspect and enforce the version. If caches or self-contained access tokens are still accepted, design corresponding revocation mechanisms or lifetime limits.

Do not display "all devices have been signed out immediately" if the system only emitted an asynchronous event without guaranteeing enforcement.

For recovery after suspected compromise, old reset grants, unauthorized changes to recovery channels, and authentication methods must also be reviewed. The password-setting form must not handle all of that by disabling MFA or restoring a previously replaced phone number.

### Post-Change Notification

Send a notification via an appropriate registered channel, along with instructions to report if the user did not perform the action. Content must not include the password or a token that can continue resetting.

If sending the notification fails after the transaction has committed, do not report that the password was not changed. An outbox can be used to retry the event in a controlled manner; notification-system failures are an operational issue separate from the password update outcome.

## 14. End-to-End Example

Minh forgot his password but still has his MFA method. He opens the recovery link on his phone, enters a password generated by his password manager, and pastes it into the confirmation field.

The correct flow proceeds as follows:

1. GET validates the link and opens the form without changing the password or consuming the authority.
2. The form supports pasting, displays the policy, and lets Minh toggle password visibility himself.
3. The first submission is rejected because the two fields do not match; authority is not consumed solely due to this error.
4. Minh fixes it and submits again. The backend checks context, CSRF, policy, and rate limits.
5. One transaction writes the new password, consumes the grant, handles other reset grants, and records the completion event.
6. The connection drops before the phone receives the response.
7. The page checks status via the read-only context and confirms the operation completed; it does not reset a second time.
8. Minh goes to the sign-in page, enters the new password, and still completes MFA.

If Minh also lost his MFA device, the screen must route him to the appropriate authentication-method recovery workflow. Do not add a "Disable MFA because I reset my password" checkbox to the form.

If Minh's email shows signs of compromise, merely opening the link in email may not satisfy the recovery policy for that account. The system may need to require additional proof before permitting the password-reset operation.

## 15. Verification Scenarios During Implementation

The table below states design verification requirements, not executed test results.

| Scenario | Expected Outcome |
| --- | --- |
| Email scanner accesses GET or HEAD | Password unchanged, authority unconsumed |
| User submits directly, bypassing JavaScript | Backend still performs full validation |
| Two password fields differ | No update; clearly indicates error to fix |
| Password fails policy | Allows fixing within remaining window; does not auto-extend authority |
| User pastes password from manager | Not blocked merely for pasting |
| User uses keyboard or screen reader | Labels, states, and errors are readable; errored field is reachable |
| Token expires after form is opened | Submission rejected before write |
| Modifying email or accountId in request | Target account of recovery grant does not change |
| Missing or wrong CSRF token | No update |
| Calling password-reset endpoint with email-change grant | Rejected due to wrong purpose |
| Two requests consume the same grant | Only one change takes effect |
| Two tabs submit different passwords | Later tab does not overwrite committed result |
| Context switches to a different account | Old form does not update the new account |
| Timeout after commit | Way to observe result without resetting a second time |
| Transaction fails mid-way | No half-updated, half-consumed state |
| Notification email fails to send | Does not alter conclusion of committed transaction |
| Reset succeeds while account has MFA | MFA continues to be required upon sign-in |
| Inspecting proxy logs, APM, and error reports | No passwords, reset tokens, or CSRF tokens present |
| Using Back, reload, or resending old request | Does not restore consumed write authority |
| Using old session after revocation point | Handled strictly per published enforcement policy |

A complete password reset form connects the input experience to a credential-changing transaction with clearly scoped authority. The two password inputs and submit button are only the visible part; security depends on recovery-grant binding, checks at write time, single-use consumption, and subsequent session policy enforcement.
