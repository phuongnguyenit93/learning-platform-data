# Password Reset Confirmation

## 1. Purpose and Meaning of "Confirmation"

**Password reset confirmation** is the step of confirming and finalizing a password reset after the requester already holds appropriate recovery proof or authority. The design must ensure the password changes only for the right account, for the right purpose, exactly once, and that the interface accurately reflects the persisted outcome.

Within the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, password reset is one branch of account recovery. A user may simultaneously have lost MFA, a passkey, or an authentication device, yet completing the password branch does not automatically resolve those losses.

The word "confirmation" is commonly used for several distinct operations:

| Type of Confirmation | Question Answered | Limit of Meaning |
| --- | --- | --- |
| Recovery authority verification | Is the requester permitted to reset this account's password? | Requires appropriate proof and policy |
| Re-entering the new password | Do the two inputs match? | Helps reduce typos; does not prove identity |
| Intent confirmation | Did the user submit the final action to change the password? | Requires a valid request and server-side checks |
| Transaction confirmation | Have the new password and related state been committed? | Cannot be inferred merely from receiving a request |
| Post-reset notification | Was the account owner notified of the change? | Provider acceptance does not mean the user has read it |

OWASP recommends that users enter the new password twice, receive notification after reset, and return to sign in via normal mechanisms. [OWASP — User Resets Password](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#user-resets-password).

This lesson focuses on connecting these confirmation layers into one consistent flow. Endpoints, states, and pseudocode below are illustrative designs and must be adapted to the product's risk level and architecture.

After this lesson, learners will be able to:

- Design confirmation screens and APIs without treating opening a link as consent to change the password.
- Bind tokens or temporary grants to the account and reset purpose.
- Update the password and consume reset authority atomically.
- Handle double clicks, two tabs, timeouts, and post-processing tasks.
- Write truthful completion messages and appropriate next steps.

## 2. Invariants of the Confirmation Step

A secure design must protect these conditions:

| Invariant | Bad Example to Avoid |
| --- | --- |
| Right account and tenant | Token belongs to A, but client sends `accountId=B` and B's password is changed |
| Right purpose | Email verification token is used to reset a password |
| Reset authority valid at write time | Token was valid when form opened, expired by submission, yet is still accepted |
| One grant cannot create two changes | Two parallel requests both use one grant to write two passwords |
| Password and reset authority stay consistent | Token consumed while password not saved, or password saved while token remains usable |
| New password obeys shared policy | Reset endpoint accepts a password that change-password endpoint rejects |
| Success response stems from commit result | Frontend shows success immediately on click |
| Recovery authority never becomes full access | After reset, client receives a session bypassing MFA |
| Notification and revocation have clear states | Displays "signed out all devices" when revocation was only queued |

The confirmation password field is not an additional authentication factor. Anyone holding a leaked token can enter two matching strings. The basis for reset authority must be verified independently.

## 3. Confirmation Flow from Link to Committed Change

### 3.1. Opening the Link Is Not a Password-Change Action

Do not design:

```text
GET /password-reset/confirm?token=...
    -> set temporary password
    -> change password
    -> mark reset successful
```

A link scanner, previewer, or prefetch mechanism can open a URL without representing user intent. Even without changing the password, consuming reset authority on GET can invalidate the link before the user acts.

RFC 9110 defines safe methods, including GET, with essentially read-only semantics; designs must permit automated actions such as following links without causing unintended business changes. [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1).

In this lesson's design:

- GET displays the page and instructions without changing the password or consuming the reset token.
- A controlled POST converts the proof into a scoped reset grant, when using that model.
- Only the final confirmation POST submits the new password and performs the change.
- Opening the page or clicking "Continue" must never be recorded as "password has been reset."

Requiring POST reduces impact from systems that only issue GET. It does not guarantee automated programs cannot send POST, nor does it replace authorization checks.

### 3.2. Two Ways to Carry Authority to the Confirmation Step

| Approach | Behavior | Points to Control |
| --- | --- | --- |
| Use reset token directly | Final form submits token with new password | Token is verified and consumed inside the password-change transaction |
| Exchange token for scoped reset grant | POST exchanges token for temporary grant; final form uses that grant | Token is exchanged only once; grant is scoped by purpose, expiry, and use count |

This lesson uses the second approach to separate the emailed link from the final form. The first approach can still be designed securely if the invariants are preserved.

Reference flow:

```mermaid
sequenceDiagram
    participant U as User
    participant B as Browser
    participant R as Recovery Service
    participant D as State Store
    participant W as Post-Processing Worker
    U->>B: Open reset link
    B->>R: GET intake page
    R-->>B: Continue page, do not consume token
    U->>B: Choose continue
    B->>R: POST exchange token, with CSRF protection
    R->>D: Verify and consume token, create scoped grant
    D-->>R: COMMIT
    R-->>B: Reset context and token-free form URL
    U->>B: Enter and confirm new password
    B->>R: POST confirm password reset
    R->>D: Verify grant, save password, consume authority, audit and outbox
    D-->>R: COMMIT
    R-->>B: Persisted outcome and next step
    W->>D: Read outbox after commit
    W->>W: External revocation and send notification
```

Both the token-exchange POST and the final POST are sensitive operations. Cookie-based reset contexts require CSRF protection from creation or attachment onward to avoid binding someone else's grant into the user's browser.

### 3.3. Reset Grants Must Have Narrow Scope

A grant created from a token should contain or reference:

- Account and tenant determined by the server from the token.
- Purpose `RESET_PASSWORD`.
- Corresponding reset request or recovery case.
- Expiration, usage state, and validity version.
- Authorized browser context, per the product's session model.
- Policy version or satisfied additional verification requirements.

Never take the target account from a hidden input as a source of truth. Both hidden inputs and URL paths can be modified.

Grant lifetime must be bounded by policy and never infinitely extend the original token's authority. Illustrative example: a token with two minutes left does not yield a new grant with an extra hour of validity just because the user exchanged the token.

The reset cookie should be separate from a full login session, carry appropriate security attributes, and only be accepted by middleware on necessary recovery endpoints. Cookie `Path` limits help scope cookie transmission; server-side authorization decides what the grant can do.

## 4. Designing the New-Password Confirmation Form

### 4.1. Minimal Form Pattern

Illustrative HTML example for a server-rendered form in a valid reset context:

```html
<form method="post" action="/account/password-reset/confirm">
  <input type="hidden" name="csrfToken" value="{{csrfToken}}">
  <input type="hidden" name="operationId" value="{{operationId}}">

  <label for="newPassword">New password</label>
  <input id="newPassword"
         name="newPassword"
         type="password"
         autocomplete="new-password"
         required>

  <label for="confirmPassword">Confirm new password</label>
  <input id="confirmPassword"
         name="confirmPassword"
         type="password"
         autocomplete="new-password"
         required>

  <p id="resetEffects">
    After resetting, please sign in with your new password.
    Sessions within revocation scope will be handled per account policy.
  </p>

  <button type="submit" aria-describedby="resetEffects">
    Confirm password reset
  </button>
</form>
```

Placeholders must be properly encoded for HTML attribute context. CSRF tokens and operation IDs must be server-issued, verified, and bound; merely having two hidden inputs does not make a request secure.

The interface should allow password managers, pasting passwords, and an intentional show-password option. Error messages should point to the specific problematic field and be readable by assistive technologies.

### 4.2. Client Assists Input, Server Decides

The server must independently check:

1. Both fields are present and within input length limits.
2. Both inputs match under the defined password representation rule.
3. The new password satisfies the policy applicable to the account.
4. The reset grant remains valid and authorized to make the change.
5. Any additional case verification requirements have been met.

Never submit `passwordsMatch=true` from the frontend and trust that result. Never truncate strings before comparing or hashing. Never automatically trim, strip diacritics, or alter letter casing outside consistently applied password-processing rules.

If the product applies Unicode normalization, normalization must be explicitly defined and identical across creation, change, reset, and password authentication. "Re-entering" is not an occasion to introduce a different normalization rule.

### 4.3. New Passwords Must Follow the Same Policy

Reset must not become a bypass around password policy. Rules should be shared on the server rather than duplicated separately inside the reset controller.

NIST SP 800-63B-4 differentiates minimum lengths based on password usage, requires checking against appropriate blocklists, and avoids imposing character-composition rules. Check the system's exact requirement scope when setting policy. [NIST — Password Verifiers](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

Within confirmation, maintain these practices:

- Policy guidance appears before the user submits the form.
- Policy checks actually run on the server.
- Never send the new password in plaintext to external services.
- Passwords go into a suitable password-storage hashing algorithm; never store in readable form.
- The confirmation input serves only for input checking and is never stored as a separate field.

## 5. Protecting Confirmation Requests

### 5.1. CSRF and Reset Authority Are Two Separate Checks

If the reset grant is sent automatically via cookies, another website could try to make the browser submit a password-change request. Therefore, state-changing endpoints require anti-CSRF protection suited to the framework and application model.

OWASP recommends using the framework's built-in CSRF protection, validating tokens on the server, and avoiding GET for state-changing operations. `SameSite` is a supporting layer with limitations to consider. [OWASP — CSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html).

In the illustrative model:

- The CSRF token is bound to the reset context, not a shared static string.
- The server checks request origin against the application's origin policy.
- Cookies carry `Secure`, `HttpOnly`, and `SameSite` chosen for the actual flow.
- The token-to-grant exchange step is protected too, not only the final form.
- Invalid origin, wrong CSRF token, or invalid grant all block password changes.

A CSRF token does not prove the user has authority to reset the account. A reset grant does not implicitly prove the request originated from a legitimate form. The two layers serve different purposes.

### 5.2. Limiting Secret Leaks on Reset Pages

Design measures for intake and final-form pages include:

```http
Cache-Control: no-store
Referrer-Policy: no-referrer
Content-Security-Policy: default-src 'self'; form-action 'self'; frame-ancestors 'none'
```

This is an example configuration to adjust per actual resources. CSP does not replace output encoding or authorization checks.

Key points to watch:

- Never put passwords, tokens, or grants into the confirmation form's URL.
- After exchanging a token for a grant, redirect to a token-free path.
- Never embed screen recording, session replay, or third-party scripts on pages holding reset secrets.
- Disable logging sensitive bodies at API gateways, APM, traces, and error logs.
- Control query strings at proxies even for the initial link-intake endpoint.
- Never allow post-reset redirects to arbitrary caller-supplied URLs.

Redirecting to a clean URL only stops the token from appearing onward. It does not erase records already captured in infrastructure or earlier history; limiting collection must start right at the intake endpoint.

### 5.3. Curb Abuse Before Resource-Intensive Operations

Password hashing is intentionally expensive. The confirmation endpoint must check input size, source rate limits, preliminary reset authority, and concurrency before running costly hashing.

Preliminary checks reduce load but do not replace authoritative checks at the write step. Between precheck and update, the token may expire or be consumed by another flow.

Formatting mistakes or passwords failing policy should not automatically consume valid reset authority. However, failed attempts still face abuse controls to prevent using a valid grant as a load-amplification vehicle.

## 6. What Must the Confirmation Transaction Change?

### 6.1. Binding Tokens and Grants with Validity Versions

A `reset_epoch` can be maintained on the account. Each issued token and grant records the epoch at issuance time.

When reset succeeds:

1. Store the new password hash.
2. Mark the current grant as used.
3. Increment `reset_epoch`.
4. Increment the password version or security version per the system model.
5. Record the commit event and post-processing tasks.

Once the epoch increments, older tokens and grants carrying the prior epoch are rejected on use, even if their records have not yet been purged.

This mechanism works only when every place using tokens and grants checks the epoch. Checking only the signature or expiration of a self-contained token while ignoring this state can allow old tokens to keep working.

Token issuance, token-to-grant exchange, and reset confirmation must coordinate through the same authoritative account state. If issuance reads the epoch from a lagging replica, it may produce state inconsistent with a recently completed reset.

### 6.2. Changes That Must Be Atomic in the Same Data Store

In a model using a single transactional database, the confirmation transaction should include:

| Change | Why Must It Be in the Same Transaction? |
| --- | --- |
| Update password hash | Primary business effect |
| Consume current grant | Prevents the grant from making a second change |
| Increment reset epoch | Invalidates old reset rights of the same scope |
| Update security version | Provides basis for enforcing session policy |
| Store operation outcome | Distinguishes commit from client-side timeout |
| Persist audit record | Avoids losing evidence if process dies after commit |
| Write outbox | Ensures external tasks can be resumed |

If the transaction rolls back, these changes roll back together. The old password and reset grant remain valid per prior state unless another transaction independently mutated them.

Never consume the grant in one transaction and update the password in another without an appropriate guarantee protocol. A failure window in between could cost the user their reset authority without changing the password.

### 6.3. Java Pseudocode for the Commit Step

The snippet below illustrates transaction ordering and boundaries, not an implementation to copy directly into production.

```java
ResetResult confirm(
        AuthorizedResetContext context,
        ResetForm form) {

    transportPolicy.requireValidCsrfAndOrigin(context, form);
    abuseLimits.requireAllowed(context);
    inputPolicy.requireBounded(form);

    if (!passwordInput.matches(
            form.newPassword(), form.confirmPassword())) {
        return ResetResult.invalidInput("PASSWORD_CONFIRMATION_MISMATCH");
    }

    // Grant not consumed yet; avoids hashing clearly invalid requests.
    ResetPreview preview = grants.precheck(context, form.operationId());

    // Server-built, sharing policy with other password flows.
    // No network calls or expensive hashing while holding locks.
    PreparedPassword prepared = passwordPolicy.prepareAndHash(
            preview.accountPolicy(), form.newPassword());

    return transaction.required(() -> {
        // Server-verified context; never take accountId from form.
        Account account = accounts.lock(
                context.tenantId(), context.accountId());

        ResetGrant grant = grants.lock(context.grantReference());

        grant.requireBoundTo(
                account.id(), context.flowId(), "RESET_PASSWORD");
        grant.requireActiveAt(clock.instant());
        grant.requireEpoch(account.resetEpoch());

        recoveryPolicy.requireResetAllowed(account, grant);
        passwordPolicy.requirePreparedPolicyStillApplicable(
                prepared, account);

        operations.requireNewAndBoundTo(
                form.operationId(), context.flowId(), grant.id());

        account.replacePasswordHash(prepared.encodedHash());
        grant.markConsumed();

        account.incrementResetEpoch();
        long securityVersion = account.incrementSecurityVersion();

        ResetOperation operation = operations.recordPasswordUpdated(
                form.operationId(), account.id(), context.flowId());

        audit.appendPasswordResetCommitted(
                operation, grant.id(), securityVersion);

        outbox.enqueueSessionPolicy(
                operation.id(), account.id(), securityVersion);
        outbox.enqueueResetNotification(
                operation.id(), account.notificationPlanReference());

        return ResetResult.passwordUpdated(operation.id());
    });
}
```

Important conditions of the example:

- `AuthorizedResetContext` is created by the server after verifying the reset context; the client cannot self-declare authorization.
- `PreparedPassword` is an internal value; client-supplied password hashes are never accepted.
- Expiration checks are re-executed after acquiring locks, right next to the write decision point.
- If password policy changes during preparation, the server must re-evaluate or require resubmission under the new policy.
- All write paths must follow the same lock ordering and uniqueness constraints.
- Outcomes may be returned as success only after the transaction wrapper has actually committed; commit failures must be handled as unconfirmed or failed appropriately.
- The code does not automatically issue access tokens, disable MFA, or delete passkeys.

If sessions reside in the same database, part of invalidation can happen directly in the transaction. If sessions live in another system, the outbox only records work to do; it must not be interpreted as proof that all sessions are already blocked.

### 6.4. When Credentials Are Managed by an External Identity Provider

A local database transaction does not make an external provider's password-change API atomic with a local grant.

In that architecture, a different protocol is needed: operations have stable identifiers, reset authority is held for that exact operation, external calls support replay protection or outcome reconciliation, and timeout states handle ambiguity. Never mark a grant "unused" and allow arbitrary retries without knowing whether the earlier call already changed the password.

If external state cannot be verified, the response should indicate processing is underway or needs rechecking. Do not fabricate a success message simply because the request was dispatched.

## 7. Double Clicks, Two Tabs, and Ambiguous Outcomes After Timeout

### 7.1. Two Competing Requests Using the Same Authority

Suppose two tabs hold the same reset grant open. The user submits password P1 in tab A and P2 in tab B almost simultaneously.

With the locks and epoch in the example:

1. Request A acquires locks on the account and grant.
2. A confirms the grant is valid, writes P1, consumes the grant, and increments the epoch.
3. A commits.
4. B acquires the lock after A and reads the new state.
5. B is rejected because the grant is used or the epoch no longer matches.

The result is at most one change from that grant. Never let B write P2 and only then notice the grant was already consumed.

Disabling the submit button helps avoid accidental clicks, but does not enforce that invariant. Other browsers, API clients, or network retries can still create concurrent requests.

### 7.2. Replay Protection and Idempotency Have Different Roles

- **Replay protection:** one reset grant cannot produce a new change after being used.
- **Idempotency:** resending the exact same operation causes no additional side effects and may retrieve the prior operation's status.

The pseudocode in section 6 protects against writing twice; it does not automatically return success to every duplicate request. A product may add controlled status lookup or idempotency.

Never reuse one operation ID to accept a different new password. If the server simply returns the old outcome, the UI must express "the previous operation was saved" to avoid misleading the user into thinking the newly submitted inputs took effect.

Never store plaintext passwords or simple password hashes as idempotency keys. If distinguishing payloads is necessary, design dedicated protection for sensitive data; a separate status-lookup flow is usually easier to manage.

### 7.3. Commit Succeeded but Response Was Lost

For example:

```text
Server commits password change successfully.
Network connection drops before response reaches browser.
Browser sees a timeout.
```

A client-side timeout does not prove the password did not change. The UI should show:

> Operation result not received yet. The system is checking status; you may also return to the sign-in page.

A recommended pattern is creating the operation ID and result-reading context when rendering the form. The status endpoint only allows reading the outcome of operations belonging to that context; it never permits continuing a reset once the grant is used.

An operation ID is not proof of account ownership. Permission to read status must be checked separately using a bound, unpredictable context or receipt. Never provide a public API saying "enter an email to see if the password just changed."

Once the server confirms commit, the client must not automatically resend a new password-change operation. The user can sign in with the chosen password. If they forgot that value or cannot determine which password is active, they start a new reset flow per normal policy.

## 8. Confirmation Responses Must Reflect True State

### 8.1. Separating Password Result from Post-Processing Tasks

A result model might include two status dimensions:

```json
{
  "operationId": "reset_op_demo_104",
  "credentialStatus": "PASSWORD_UPDATED",
  "followUpStatus": "PENDING",
  "nextAction": "SIGN_IN"
}
```

This example is returned only in a context authorized to read results. It indicates the password committed while post-processing tasks are not yet confirmed complete. `SIGN_IN` is the next step when policy permits; it is not a guarantee that every account is immediately granted access.

Do not use a single `success=true` flag to simultaneously mean:

- The server received the request.
- The new password was saved.
- All old reset tokens expired.
- All sessions across related systems were blocked.
- The notification reached the user.

These conditions may be reached at different times.

### 8.2. Message Patterns by Outcome

| Authoritative State | Appropriate Message |
| --- | --- |
| Two inputs do not match | "The two passwords do not match. Please enter them again." |
| Password fails policy | State requirements to meet without repeating the entered password |
| Link or grant no longer usable | "This link is no longer available. You can request a new link." |
| Submitting request | "Processing your password reset request…" |
| Password committed | "Your new password has been saved. Please sign in to continue." |
| Committed, revocation pending | "Your new password has been saved. Ending older sessions is in progress." |
| Commit uncertain | "Unable to confirm result yet. Please check status or return to sign in." |
| Rolled back and confirmed unchanged | "Unable to save the new password. Please try again per instructions." |

Error messages on public endpoints must avoid disclosing whether an account exists. Within an authorized reset context, more specific guidance may be provided without returning full account records merely because the caller holds an operation ID.

After a successful POST in server-rendered apps, Post/Redirect/Get can prevent browsers from resubmitting the form on refresh. The target page reads state from the server rather than trusting parameters like `?success=true` as proof of a successful reset.

### 8.3. Distinguishing Rollback from Post-Commit Failure

If email delivery fails after the password is saved, never report "password unchanged" and never automatically restore the old password.

If session revocation fails, the status must indicate the password changed while follow-up measures remain incomplete. Depending on risk, restrict sensitive access, retry, or escalate to incident handling. History must record each step clearly.

Once a valid commit has occurred, changing the password again is a new security operation requiring new authority. Never use notification retry mechanisms to replay the password-change transaction.

## 9. Sessions, MFA, and Access After Confirmation

### 9.1. Choose the Session Plan Before the User Submits

Policy must identify which artifacts are affected:

| Artifact | Question to Decide |
| --- | --- |
| Application sessions | Terminate all sessions created before the reset? |
| Refresh tokens | Revoke which tokens, which token families, at which providers? |
| Self-contained access tokens | Is there an early-blocking mechanism, or must a remaining validity window be accepted? |
| Remembered devices | Cancel remember-me or MFA-bypass trust on old devices? |
| SSO sessions | Does a change at the application affect sessions at the identity provider? |
| API keys or application passwords | Within compromise scope, and what separate workflow is required? |
| Current reset grant | Exhausted password-change authority; retains receipt-reading right only if designed |
| Other reset tokens and grants | Are rights issued prior to the change invalidated by epoch? |

OWASP treats recovery as a risk event warranting re-authentication review and appropriate session lifecycle management. [OWASP — Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#reauthentication-after-risk-events).

In this lesson's example, after resetting through the recovery branch, pre-reset sessions fall under automatic revocation. This is an illustrative design choice. If a product offers users a choice in certain routine scenarios, the choice must be presented clearly and still obey compromise-handling policies.

When evidence of session compromise exists, never let a default-checked "keep me signed in" checkbox bypass mandatory controls.

### 9.2. Incrementing Security Version Does Not Automatically Block Tokens

If an account moves from security version 8 to 9, old sessions or tokens are blocked only when the authorization point actually checks the version or receives an equivalent revocation signal.

Resource servers checking only JWT signatures and expiration may keep accepting old access tokens. Revoking refresh tokens also does not automatically invalidate already-issued access tokens.

Therefore:

- `session_revocation_requested` means requested.
- `session_revocation_confirmed` must rely on authoritative outcomes within a specific scope.
- The UI should only say "signed out all devices" when corresponding evidence exists.
- If the architecture has a remaining validity window, identify, measure, and reflect it in policy.

Testing old sessions after a reset must occur at critical applications or resource servers, not merely by inspecting logs of the dispatching service.

### 9.3. Password Reset Does Not Bypass MFA

An account with MFA must still pass MFA checks when signing in after a reset, unless a separate recovery workflow handled that change per policy.

Never automatically perform any of the following merely because a new password was confirmed:

- Delete TOTP secrets or security keys.
- Change the recovery email address.
- Add a passkey submitted along with the final request.
- Unlock an account held for compromise investigation.
- Issue a session with an assurance level higher than actual proof.

If the user lost both password and MFA, subsequent messaging should guide them to the appropriate MFA recovery branch. Never promise "once you reset your password you can get right in" when other authentication conditions remain.

Users are routed back to normal sign-in. New sessions are issued based on current authentication outcomes, with new identifiers and current account policy.

## 10. Post-Reset Notifications

### 10.1. Distinguish Grant-Issuance Emails from Notification Emails

Emails containing reset tokens deliver bounded recovery authority. Post-commit emails help the account owner notice changes and object if necessary.

Notification emails should not contain:

- The new password, temporary password, or part of a password.
- Used tokens or grants.
- A link allowing undo via GET.
- A mechanism to restore the old password.
- Unnecessary personal data.

Illustrative content:

```text
Subject: Your account password has been reset

Your password was updated at 10:15 on 23/11/2026, Vietnam time.

If you performed this action, please sign in from the application
or service address you normally use.

If you did not perform this action, please open Security Help
for the service to report it and review account activity.

This notice does not contain passwords and does not ask you to reply
with verification codes or recovery codes.
```

In a real product, timestamps, service names, support paths, and session-impact descriptions must come from trusted data and configuration.

### 10.2. Delivery Channel Must Have a Trusted Basis

Notifications should go to an established channel aligned with the account profile. Never send exclusively to a new email passed in by the confirmation request.

If the account shows signs of recent unauthorized recovery-channel changes, evaluate safe channels and independent proof. Never automatically revert to an old address solely because it is older: that address may have been replaced after losing control of it.

NIST describes notification requirements for account recovery and clear instructions for recipients objecting to an event. Align with the exact event types and system account configurations. [NIST — Account Notifications](https://pages.nist.gov/800-63-4/sp800-63b/events/).

### 10.3. Post-Commit Dispatch and Independent Retries

The outbox is written in the same transaction as the password change. Workers process only committed records, sending with stable identifiers and deduplicating per operation.

States may include:

```text
QUEUED -> PROVIDER_ACCEPTED -> DELIVERY_REPORTED
                              or DELIVERY_FAILED
```

Do not equate provider acceptance with the user having read the message. If the provider lacks reliable delivery receipts, record only the confirmation level actually available.

Email errors trigger retries and operational alerts, never password rollback. Email retries must also never issue new reset tokens or send secrets to recipients.

An "I did not perform this action" path should route into a controlled reporting and verification workflow. Never let anyone holding an email link immediately lock an account permanently or revert it to an old password.

## 11. Auditing, Operations, and Verification Criteria

### 11.1. Events to Distinguish

| Illustrative Event | Meaning |
| --- | --- |
| `password_reset.token_exchanged` | Token was exchanged for a scoped grant |
| `password_reset.confirmation_rejected` | Final request rejected, with internal reason code |
| `password_reset.password_updated` | New password hash and related state committed |
| `password_reset.session_revocation_requested` | Revocation task dispatched or queued |
| `password_reset.session_revocation_confirmed` | Target system confirmed outcome within specific scope |
| `password_reset.notification_provider_accepted` | Provider accepted notification send request |
| `password_reset.follow_up_failed` | Post-processing task incomplete; requires retry or intervention |

Events should include operation ID, case or reset request ID, account and tenant references, timestamp, policy version, and producer. Retries must not emit an additional password-updated event without a new commit.

Audits must never store raw tokens, cookies, passwords, confirmation inputs, or password hashes. Password hashes are credential storage data in a protected store; copying them to logs expands exposure unnecessarily for investigations.

Useful alerts include rising replay rates, many grants rejected after epoch shifts, overdue revocation tasks, and mismatches between credential mutations and audit events. Comparisons should start from the authoritative credential store so missing logs are not overlooked.

### 11.2. Scenarios to Verify During Implementation

These are criteria for implementers; the table does not claim a specific system has already been tested.

| Scenario | Required Outcome |
| --- | --- |
| Only opening GET from reset link | Password and token usability unchanged |
| POST token exchange missing CSRF or wrong context | No usable grant issued |
| Token belongs to A while payload specifies B | B unchanged; server does not trust account from form |
| Using token with wrong purpose or wrong tenant | Reset denied |
| Grant expires between precheck and lock acquisition | Rejected before update |
| Two passwords do not match | No update; grant not consumed by this input error |
| Password fails policy | Cannot bypass via reset API |
| Two concurrent requests using the same grant | At most one change takes effect |
| Two older grants competing on the same account | Epoch and locks prevent old grant from writing after committed reset |
| Error between saving hash and writing outbox in same transaction | Entire transaction rolls back |
| Commit succeeds but response lost | Mechanism to check outcome without resetting twice |
| Email delivery or external revocation fails | Committed password neither misdescribed nor auto-reverted |
| Attempting to use old sessions and tokens | Outcome matches policy scope and expiration |
| Signing back into an account with MFA | MFA remains enforced |
| Back, reload, or opening crafted success URL | Causes no change and confirms no false success |
| Inspecting logs, traces, caches, and analytics tools | No reset or credential secrets exposed |

Transaction verification must inject faults at boundaries that can actually occur, such as pre-commit, post-commit before response, and during worker retries. Testing only the happy path does not prove confirmation consistency.

## 12. Scenario: Password Changed While User Sees Timeout

A user opens a valid link, exchanges the token for a grant, and enters matching new passwords twice.

Illustrative timeline:

| Time | Event |
| --- | --- |
| 03:15:00 UTC | Final form submitted with operation `reset_op_demo_104` |
| 03:15:01 UTC | Server re-checks grant and policy |
| 03:15:02 UTC | Transaction saving hash, consuming grant, incrementing epoch, and writing outbox commits |
| 03:15:02 UTC | Connection to browser drops |
| 03:15:03 UTC | Browser displays result not yet received |
| 03:15:04 UTC | Authorized status page confirms `PASSWORD_UPDATED` |
| 03:15:05 UTC | Worker confirms session revocation within scope |
| 03:15:06 UTC | Provider accepts notification delivery |
| Later | User signs in with new password and completes MFA |

The decision point is the commit at 03:15:02, not whether the browser received the response. If the frontend assumes failure and initiates another reset request, the user may lose track of which password is active.

A proper confirmation flow communicates the authoritative outcome, prevents duplicate changes with the old grant, and guides the user through normal sign-in. If post-processing tasks are still pending, the system maintains that state clearly for continued processing and auditing.

## 13. References

- [OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html): reset steps, password re-entry, and post-reset notifications.
- [OWASP — CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html): protecting state-changing requests.
- [OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and risk events.
- [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/): requirements for passwords and verifiers.
- [NIST SP 800-63B-4 — Authenticator Event Management](https://pages.nist.gov/800-63-4/sp800-63b/events/): recovery and related notifications.
- [RFC 9110 — Safe Methods](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): safe semantics of HTTP methods.
