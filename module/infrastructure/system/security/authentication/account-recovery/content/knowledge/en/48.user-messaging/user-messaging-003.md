# Success message wording

## 1. A success message must confirm exactly what happened

In account recovery, “success” can mean a request was received, a code was verified, a password was changed, or a recovery workflow was completed. Those outcomes have different scopes.

Success message wording is how you phrase a message so the user knows **which operation completed, what it means, and what they need to do next**. Wording must be based on server-confirmed state, rather than inferred from the user clicking a button or receiving an HTTP response without network error.

For example:

> Password updated. Please sign in with your new password and complete the required verification steps.

This message is more specific than “Success!”, while not claiming the user is already signed in, MFA was reset, or all old sessions have ended.

In password, MFA, passkey, and authentication device recovery modules, an accurate message also helps users detect unintended changes. However, it must not disclose secrets or confirm account details to viewers without permission.

**Illustrative scope:** state names, message keys, sample sentences, and Java code in this lesson are educational designs. They must be bound to the actual workflow and states of each service.

## 2. Distinguishing step success from full recovery completion

| Confirmed event | What can be stated | What must not be inferred |
| --- | --- | --- |
| Public request received | Request received; instructions will be sent if eligible | Account exists or email was sent successfully |
| Code accepted for one step | This verification step is complete | Identity is fully verified for all operations |
| New password saved | Password updated | User is signed in or all other factors changed |
| New authentication method linked | New authentication method added | Old method was removed if not performed |
| New passkey registered | New passkey added | All old passkeys are invalidated |
| Required recovery requirements met | Recovery process completed | All prior data or activity is safe |
| Session termination request queued | Processing termination of sessions in the selected scope | All sessions are invalidated system-wide |

Each message should tie to a meaningful milestone for the user. Avoid having the exact same sentence “Account recovered” appear after sending the email, entering an OTP, and changing the password.

### 2.1. Public request intake does not confirm the account

At the email or username entry step, you can use:

> Request received. If the information matches an account and an available recovery method exists, instructions will be sent via the registered channel.

Do not write “We sent a code to your email” before confirming delivery or when that message creates a difference between existing and non-existing accounts.

OWASP recommends consistent forgot-password initiation responses for existing and non-existing accounts, while avoiding timing differences that can easily be used to enumerate accounts. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request)

### 2.2. Verifying one piece of evidence does not open all permissions

An accepted email code may only allow continuing a password reset in the current case. The sentence “Your identity has been verified” can cause users or support staff to over-interpret.

Narrower phrasing:

> This verification step is complete. Follow the instructions to handle your recovery request.

If additional required steps remain, state them clearly rather than giving the impression the process is finished.

## 3. Structure of an easy-to-understand success message

A message typically needs three components, plus a fourth when security-relevant:

~~~text
Primary outcome: What has been completed?
Next step: What action should the user take?
Scope to note: Is anything still processing or unchanged?
Incident support: What to do if the user did not perform this?
~~~

Not every screen needs all four parts. An intermediate screen may only need the outcome and a continue button; credential-change notifications should provide a path to handle unauthorized changes.

Example screen after password reset:

> **Password updated.**  
> Sign in with your new password and complete the required verification steps.  
> If you did not make this change, open the account protection workflow.

Add “Previous sign-in sessions have ended” only when the backend has sufficient grounds regarding the scope and effectiveness of that termination.

### 3.1. State actions with specific verbs

Phrases like “Password updated”, “New passkey added”, or “Verification step completed” help users understand the outcome better than “Processed successfully” or “Everything is set”.

Use terminology suitable for the audience learning or using the service. In the UI, “sign-in session” is often easier to understand than “session”, and “authentication method” is easier to understand than “authenticator binding”.

### 3.2. Do not let praise obscure information

A brief congratulatory word is fine if the outcome remains clear. However, a message like “Great! You are completely safe!” makes an overly broad guarantee.

After a change, the system typically only knows that a set of operations succeeded. It cannot guarantee from that alone that no compromised sessions remain, no recovery email was altered, or no malware is on the device.

## 4. Sample phrasing by recovery scenario

| Scenario | Suitable phrasing | Precondition before display |
| --- | --- | --- |
| Verification step completed | Verification step completed. Continue following the instructions. | Evidence accepted for that step |
| Password changed | Password updated. Sign in with your new password. | Change committed and appropriate sign-in path available |
| New MFA method added | New authentication method added. | Binding confirmed |
| Old MFA method replaced | New authentication method configured; selected old method removed. | Both operations in the selected scope completed |
| Passkey added | New passkey added to your account. | Server verified and saved the new credential binding |
| Session termination choice saved | Request to end selected sessions received. | Request only received or queued |
| Recovery completed | Required recovery steps completed. Sign in as instructed. | All workflow completion criteria met |
| Recovery after compromise incident | Recovery changes completed. Review your security settings and recent activity. | Stated changes executed, with appropriate review guidance |

These templates must be adapted to the product's actual capabilities. If there is no recent activity page, do not direct users to a non-existent feature.

### 4.1. MFA may still be required after a password change

Changing a password does not mean removing MFA. If the account still requires a second factor, the next step should state that sign-in still includes required verification steps.

OWASP recommends that after setting a new password, users sign in through the normal mechanism rather than being automatically logged in from the reset flow. [OWASP Forgot Password Cheat Sheet, User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password)

If the user is recovering both password and MFA, do not take them to a sign-in button promising completion while the workflow is still waiting to set up a new factor.

### 4.2. Adding is different from replacing

“Passkey added” does not say that all old passkeys were revoked. If policy allows multiple passkeys, this is the accurate description.

Use “Old passkey removed” only for the exact credential the backend successfully removed. Do not infer account-wide status from an operation on a single credential.

Similarly, setting up a new TOTP does not by itself prove old recovery codes were invalidated. If the code set was replaced, confirm it separately based on the state of that code set.

## 5. Success must be based on server state

Do not display success solely because:

- Browser validation passed.
- The request was sent.
- A job was queued.
- The server returned 202 Accepted for an operation still processing.
- The browser navigated to a URL containing success=true.
- The request timed out, yet the user clicked the button earlier.

A synchronous flow might go through:

~~~mermaid
sequenceDiagram
    participant U as User
    participant F as UI
    participant R as Recovery Service
    participant D as Data Store
    U->>F: Confirm change
    F->>R: Send request with recovery context
    R->>R: Verify permissions, evidence, and state
    R->>D: Save change and complete related step
    D-->>R: Confirm commit
    R-->>F: Confirmed result within permitted scope
    F-->>U: Message exact operation and next step
~~~

The message does not replace one-time token checks, expiration checks, or authorization checks. Those checks occur on the backend before the change is applied.

### 5.1. When a request times out, the outcome may be unknown

A client timeout does not prove the operation failed. The backend may have committed, but the response did not reach the user.

You can use:

> Unable to confirm the result of this request yet. Check the status as instructed before trying again.

The system needs a way to reconcile the outcome in an authorized context and an appropriate deduplication mechanism. Do not let a retry button automatically create another credential change without checking the prior outcome.

An idempotency key, if used, needs to be bound to the appropriate subject or case and operation. Knowing an operation ID is not permission to read the outcome or change credentials.

### 5.2. Separating primary success from side tasks

After a password change, sending a notification may be an asynchronous task. If the password changed but the email is waiting to send, do not say “Password not changed” just because the mail system is slow.

The presentation must reflect each outcome:

~~~text
Password: updated.
Security notification: processing.
Session termination: status per selected scope.
~~~

Do not put technical details like queue names, outbox, or provider error codes in the UI when they do not help the user decide the next step.

## 6. Expressing session and sign-in scope accurately

Saying “Signed out of all devices” requires understanding the actual execution scope. An application might manage local sessions without automatically ending every session at the identity provider or every linked app.

Distinguish:

| Actual state | Appropriate phrasing |
| --- | --- |
| Current session ended | You have signed out of this session |
| Service-managed sessions in a defined scope invalidated | Sessions in the stated scope have been invalidated |
| Revocation command only sent to another system | Request to end sessions is processing |
| Propagation delay remains or unconfirmed | Do not announce that all sessions have ended |
| Sessions not yet handled | Confirm only that the credential change completed |

Changing a password does not automatically guarantee that access tokens or refresh tokens are invalidated. The message must stick to the enforced mechanism, not the copywriter's expectations.

If restricting sessions is a mandatory security condition of the workflow, the backend must enforce that condition before granting further usage rights. Do not use “processing” to mask granting permissions too early.

Do not display “You are signed in” if the system only created a restricted recovery session. A restricted session may only be usable for certain verification steps or credential setup.

## 7. Protecting privacy in screens and outbound notifications

The level of detail depends on whether the viewer has permission for the case. Before showing change results, the backend must verify view permission for the right subject, not merely see an operationId in the URL.

Success messages should not contain:

- The new password or part of the password.
- OTPs, TOTP seeds, recovery codes, or private keys.
- Reset tokens, cookies, or links that can still grant privileges beyond the needed purpose.
- Full ID document details, phone numbers, or unnecessary email addresses.
- Internal fraud detection weights, thresholds, and signals.

A success screen typically only needs the outcome, next step, and a path to report unauthorized changes. Do not include a list of registered authentication methods just for reassurance.

### 7.1. Security notifications must enable detecting unauthorized changes

NIST SP 800-63B-4 requires notification when account recovery occurs and requires clear instructions on how to make contact if the recipient repudiates the event, within the scope of applicability of the guidance. [NIST SP 800-63B-4, Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b.html#account-notifications)

A sample message sent via a policy-selected channel:

> Your account password was updated at the recorded time. If you did not make this change, open the official app or security page to report it and get instructions.

Do not send passwords in emails. OWASP also recommends notifying of the reset without sending the password value. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password)

Do not automatically send all notifications to a new address the person recovering just entered. Recipient selection must follow policy and channel state, especially when compromise is suspected.

On lock screens or notification previews, use an appropriate level of detail. Full content may require opening the app and authenticating within the necessary scope.

## 8. Java example: mapping outcomes to message keys

The following example only builds presentation content from a normalized business outcome. It does not verify tokens, change passwords, or issue sessions. Records require Java 16 or later.

~~~java
import java.util.Objects;

public final class RecoverySuccessMessages {
    public enum Outcome {
        PENDING,
        COMMITTED,
        UNKNOWN,
        REJECTED
    }

    public enum Effect {
        PASSWORD_UPDATED,
        AUTHENTICATOR_ADDED,
        PASSKEY_ADDED,
        RECOVERY_COMPLETED
    }

    public record Result(
            Outcome outcome,
            Effect effect) {
        public Result {
            Objects.requireNonNull(outcome);
            Objects.requireNonNull(effect);
        }
    }

    public record Message(
            String titleKey,
            String nextStepKey,
            boolean showSuccessStyle) {}

    public static Message renderAuthorizedResult(Result result) {
        Objects.requireNonNull(result);

        if (result.outcome() == Outcome.PENDING) {
            return new Message(
                    "recovery.request.processing",
                    "recovery.check.status",
                    false);
        }

        if (result.outcome() == Outcome.UNKNOWN) {
            return new Message(
                    "recovery.result.not.confirmed",
                    "recovery.check.before.retry",
                    false);
        }

        if (result.outcome() == Outcome.REJECTED) {
            return new Message(
                    "recovery.action.not.completed",
                    "recovery.follow.current.instructions",
                    false);
        }

        return switch (result.effect()) {
            case PASSWORD_UPDATED -> new Message(
                    "recovery.password.updated",
                    "recovery.sign.in.with.required.factors",
                    true);
            case AUTHENTICATOR_ADDED -> new Message(
                    "recovery.authenticator.added",
                    "recovery.follow.next.required.step",
                    true);
            case PASSKEY_ADDED -> new Message(
                    "recovery.passkey.added",
                    "recovery.follow.next.required.step",
                    true);
            case RECOVERY_COMPLETED -> new Message(
                    "recovery.required.steps.completed",
                    "recovery.follow.sign.in.instructions",
                    true);
        };
    }

    private RecoverySuccessMessages() {}
}
~~~

Result must be created by the backend from the actual outcome after state verification. Do not accept outcome=COMMITTED from the client and use it to build messages.

renderAuthorizedResult does not check permissions itself. Its caller must verify that the viewer has permission for the exact case or operation before retrieving the result.

Message keys are content identifiers, not authorization conditions. The backend must not treat showSuccessStyle=true as grounds to allow sign-in or change another factor.

The example intentionally asserts nothing about sessions or removing old authenticators. If the UI needs that information, add clearly scoped, confirmed outcomes rather than inferring from effect.

RECOVERY_COMPLETED is produced only when the workflow's completion requirements have been met. It does not guarantee the account is free of all kinds of risk.

## 9. Displaying so users actually perceive the outcome

An accurate message that disappears too quickly or is indicated only by color remains hard to use.

Presentation principles:

- Place the primary outcome in a noticeable spot near the step just completed.
- Use clear text, not only a checkmark icon or green color.
- Name buttons after actions such as “Sign in” or “Continue verification”.
- Keep instructions visible long enough for users to read and act.
- Avoid auto-redirecting before the user has time to perceive the outcome.
- Do not use a small toast popup as the sole place containing instructions for handling unauthorized changes.

W3C explains that dynamic status messages not receiving focus need a role or attribute so assistive technologies can recognize and announce them to users. role=status is a suitable technique for many success messages. [W3C Understanding WCAG 2.2, Status Messages](https://www.w3.org/WAI/WCAG22/Understanding/status-messages.html)

Example status region pre-placed on the page and updated after receiving the result:

~~~html
<div id="recovery-status" role="status" aria-atomic="true"></div>
<a id="next-step" href="/login" hidden>Sign in</a>
~~~

~~~javascript
// authorizedResult comes from a server response for this recovery context.
if (
  authorizedResult.outcome === "COMMITTED" &&
  authorizedResult.effect === "PASSWORD_UPDATED"
) {
  document.getElementById("recovery-status").textContent =
    "Password updated. Please sign in and complete " +
    "the required verification steps.";

  document.getElementById("next-step").hidden = false;
}
~~~

The /login path is only an example. The application needs to use an official route and must not take arbitrary navigation URLs from untrusted data.

Using textContent for text that does not need HTML helps avoid unintended markup injection. Do not insert user-entered values into messages as unescaped HTML.

The example above does not replace handling processing, undetermined outcome, and rejected states. Each state needs an appropriate message; switch to success wording only when a corresponding outcome exists.

For a new page or context change, focus management and page titles may differ from an in-place status message update. Do not apply role=alert by default to every success message.

## 10. Localization and cross-channel consistency

Keep message keys stable and separate translations from business logic. When translating, do not broaden the scope of confirmations.

| Original meaning | Phrasing that preserves scope | Phrasing that distorts meaning |
| --- | --- | --- |
| Password updated | Password updated | Account fully recovered |
| Request received | Request received | Code sent successfully |
| Passkey added | New passkey added | All passkeys replaced |
| Verification step completed | Verification step completed | Identity fully verified |
| Session revocation pending | Processing session termination request | All devices signed out |

If displaying a timestamp, state the timezone or format appropriate to the user. Avoid having the same event appear with ambiguous times between emails and the case screen.

Do not put email or phone number into a template simply because it is an available variable. Each variable needs a purpose and visibility level appropriate for the viewer.

In-app messages and outbound notifications should agree on the action that occurred. They may differ in detail level due to different privacy contexts.

## 11. Handling history, repeated operations, and subsequent changes

A success page can be reopened from browser history. Credential changes must not be re-executed simply because the page is loaded.

A GET displaying an outcome should not itself change a password, remove MFA, or consume a token to produce a change. Sensitive operations must go through separate confirmation and verification mechanisms.

If an outcome is revisited, distinguish two statements:

~~~text
History: Password was updated at time T.
Current: Current status after checking permissions and latest data.
~~~

A past success event does not prove the account is currently still in that state. After the event, other changes, revocations, or incident handling may have occurred.

Do not rely on public caching to return private outcome details. When a case expires or the viewer no longer has permission, the endpoint must re-check rather than continuing to disclose data from an old success page.

For repeated requests, a message can state the operation completed only if the backend determines it is the outcome of that exact operation in the right context. Do not use the same success screen to mask all cases of invalid, expired, or cross-case tokens.

## 12. Phrases to avoid and how to fix them

| Phrase to avoid | Problem | Fix based on actual state |
| --- | --- | --- |
| Success! | Unclear what finished | State the specific operation |
| Your account is completely safe | Guarantees beyond evidence | Confirm only the change and guide next checks |
| Code correct, you are the account owner | Grants overly broad authority to one piece of evidence | This verification step is complete |
| Code sent successfully | Might only be queued or leak the account | Request received; instructions will be sent if eligible |
| Signed out of all devices | May not cover all sessions or systems | State the exact scope and confirmed status |
| MFA changed | Ambiguous between adding new, removing old, and completing setup | State precisely which method was added or replaced |
| You don't need to do anything else | Verification or review steps may remain | Point out the actually required next step |
| Password change failed because email wasn't sent | Mixes primary outcome with notification task | Distinguish password changed from notification processing |

A good success message helps users understand a confirmed event, creates no extra privileges, and promises no protection beyond what the system actually performed. Wording must align with business state, view access control, and appropriate next-step guidance.
