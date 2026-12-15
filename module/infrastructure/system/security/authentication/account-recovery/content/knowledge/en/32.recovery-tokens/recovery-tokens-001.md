# Recovery token purpose — Purpose and permissions of recovery tokens

A **recovery token** is a value issued and verified by a system to allow a requester to perform a specific step in an account recovery flow. That step may be proving receipt of a link sent to a recovery channel, continuing an already-verified recovery case, setting a new password, or enrolling a replacement authentication factor.

What matters is not only whether a token is valid, but **what it is valid for, for which account, and under what circumstances**.

For example, a link that allows setting a new password should not simultaneously allow disabling MFA, changing the email address, and obtaining an access token to read all data. A token with a valid signature or unexpired lifetime is not sufficient to grant permissions outside its authorized purpose.

In this lesson, the purpose names, data models, and APIs are illustrative designs. They help describe permission boundaries; they are not a standard recovery protocol shared across all services.

## 1. A token carries a specific permission across recovery steps

A recovery flow usually begins when the user cannot authenticate in the normal way. The service needs to carry a bounded amount of authority across steps without opening the entire account.

A token can be understood as a **scoped capability**:

- The server defines the allowed operation.
- The token represents the ability to request that operation under the defined conditions.
- The endpoint receiving the token must check both validity and scope.
- The permission ends when the token is used, expires, is revoked, or no longer matches the case state.

For a bearer token, whoever possesses the token value can exercise the corresponding permission if the remaining conditions are met. Therefore, the token must be protected as a secret, even if the user interface only displays it as a link.

### What does a token prove?

A token sent via email can provide evidence that the submitter obtained the secret sent to that channel. It does not by itself prove real-world identity or guarantee that the email has not been accessed by someone else.

A token issued after a recovery case has satisfied policy can represent the permission to perform the next step. The assurance of the decision still depends on the evidence and policy prior to issuance.

There should be no blanket rule such as "having any valid token means full authentication has occurred."

NIST describes recovery as a process for regaining the ability to authenticate when control over required authenticators is lost; the process may use multiple types of evidence and lead to binding a new authenticator. Therefore, a token for one step should not be treated as the entire process. [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery)

## 2. Distinguishing common token types

Even when both are random strings or JWTs, tokens still have different purposes:

| Type | Illustrative purpose | Not implicitly allowed |
| --- | --- | --- |
| Access token | Access resources according to granted permissions | Recovering all authentication factors |
| Refresh token | Request new tokens under the corresponding delegation relationship | Replacing recovery when conditions are no longer met |
| New-address confirmation token | Prove ability to receive messages at the new address | Proving ownership of the account whose address is being changed |
| Recovery challenge token | Provide evidence for a challenge in a case | Completing all recovery requests |
| Password reset token | Allow setting a new password within the permitted scope | Disabling MFA, changing contact details, or full sign-in |
| Recovery continuation token | Allow proceeding in the granted case and step | Calling business APIs like a normal session |
| Replacement factor enrollment token | Allow performing an approved authenticator-binding action | Regenerating a lost private key or changing all security settings |

Format does not determine authority. Two values that share a JWT structure must not be substituted for each other merely because they were signed by the same service.

Nor should a pre-issued backup code and a link just sent via email be called the same type merely because the user enters or clicks both. Differences in issuance time, secrecy handling, distribution channel, and usage conditions can give them different roles in policy.

## 3. Defining purpose before issuing a token

A purpose contract needs to answer:

> Which subject does this token allow to request which action, on which target, at which step, and until when?

Examples of application-defined purposes:

| Purpose | Granted permission | Additional conditions to verify |
| --- | --- | --- |
| `VERIFY_RECOVERY_CHALLENGE` | Submit the secret of a challenge | Matching case, channel, expiration, and challenge state |
| `SET_NEW_PASSWORD` | Set a new password for the bound account | Case and policy still permit password change |
| `CONTINUE_RECOVERY` | Continue the listed steps of a case | Next step and required evidence remain valid |
| `ENROLL_REPLACEMENT_AUTHENTICATOR` | Perform the replacement factor enrollment flow | Matching factor type, matching case, and completion of enrollment protocol |
| `CANCEL_RECOVERY_CASE` | Request cancellation of the specific authorized case | Eligible for cancellation under policy, without affecting other cases |

These values are internal examples. A purpose needs clear semantics rather than a broad label like `ACCOUNT_RECOVERY_ALL`.

### Who gets to decide the purpose?

The user may select an intent such as "forgot password" or "lost MFA device." However, the server decides the workflow and the actual permission granted.

Do not take a `purpose` sent by the client and attach it directly to a token with the corresponding permission. Nor should the completion endpoint read `expectedPurpose` from the request body to assert on its own that the token meets the condition.

For example:

```text
Wrong:
    expectedPurpose = request.body.purpose
    accept token if token.purpose == expectedPurpose

Better:
    expectedPurpose = SET_NEW_PASSWORD
    accept token only under the password-reset endpoint policy
```

The expected purpose value comes from the endpoint or server policy already established. The request may provide data for the operation, but it must not define the authority of that operation itself.

## 4. A token needs more bindings than the purpose field

Purpose answers "what can be done," but not "for whom" or "where it can be used."

| Binding | Question | Example failure if missing |
| --- | --- | --- |
| Subject or target account | Which account does the token affect? | A's token is used to change B's password |
| Tenant | Which organizational space does the account belong to? | Confusing accounts with the same display identifier across two tenants |
| Recovery case | Which recovery attempt does the token belong to? | Using a token from an old case for a new request |
| Purpose | Which action is allowed? | An email verification token is used to reset MFA |
| Audience | Which receiving component is allowed to process it? | Another service accepts the token out of context |
| Step and action scope | Which specific operation is being performed? | Changing intent after approval was granted |
| Expiration | Is the token still allowed to be used? | An old link can still change account information |
| Generation or state version | Has the case or account changed? | An unexpired token was issued before recovery was revoked |
| Usage state | Has the permission already been consumed? | Two requests both complete a single-use permission |

Not every binding has to appear inside the token string itself. With an opaque token, bindings can reside in a server-side record looked up using the secret verification value. With a self-contained token, some bindings may reside in claims, but mutable state still needs to be accounted for.

If an action already has an approved target parameter, such as a specific contact address, the permission must be bound to that parameter or a corresponding immutable reference. Do not allow changing the target after receiving the token while retaining the same authority.

Conversely, there is no need to embed the new password into the token before the user chooses a password. The `SET_NEW_PASSWORD` contract allows submitting a new password that satisfies policy for the matching account; it does not require storing the new secret in the URL.

## 5. Example contract of a password reset token

After issuing an opaque token, the server may store metadata like the following:

```json
{
  "tokenRef": "rt_example_opaque",
  "subjectAccountRef": "acc_example_opaque",
  "tenantRef": "tenant_example",
  "recoveryCaseRef": "rc_example_opaque",
  "purpose": "SET_NEW_PASSWORD",
  "audience": "password-reset-service",
  "recoveryGeneration": 4,
  "state": "ISSUED",
  "issuedAt": "2026-11-23T10:00:00Z",
  "expiresAt": "2026-11-23T10:15:00Z"
}
```

This is illustrative metadata, not a real secret or mandatory payload. The 15-minute lifetime is only an example choice, not a standard value for every channel or recovery type.

The actual token value does not need to contain the email address, date of birth, or full case details. If the token has sufficient randomness, the system can store a one-way verification value instead of the plaintext secret. Protecting short codes requires separate evaluation against online and offline guessing.

A completion request may look like:

```http
POST /recovery/password/complete
Content-Type: application/json

{
  "token": "<password-reset-secret>",
  "newPassword": "<new-password>"
}
```

In this approach, the target account is obtained from the verified token record. There is no need to let the client specify an additional `accountId` in the same request.

If the system is multi-tenant, the tenant must be determined and cross-checked from trusted context. An arbitrary client-supplied header must not be used to override the tenant bound to the token.

## 6. Issuing a token and accepting a token are two different decisions

Some tokens are issued before the system has evidence that the requester controls the recovery channel. The link sent to a registered address is itself the challenge used to collect that evidence.

Other tokens are only issued after sufficient evidence has been evaluated and a subsequent action has been authorized.

| Stage | Server decision |
| --- | --- |
| Receiving recovery request | Allow opening a case and sending a challenge within limits? |
| Issuing challenge | To which policy-approved channel is the secret sent? |
| Requester submits secret | Does the secret match, remain valid, and belong to the right case? |
| Evaluating evidence | Is the available evidence sufficient for the requested action? |
| Issuing action grant | Which narrow permission is granted for the next step? |
| Using grant | Does the current state still allow performing that exact action? |

Opening a case or successfully sending an email should not be treated as having verified the requester. Nor should a broad token be issued merely because the system successfully issued a challenge.

For an account with MFA, a password reset token is not necessarily sufficient to replace the second factor. Policy needs to define the required evidence for each action; do not inherit out-of-scope permissions just by sharing the word "recovery."

OWASP requires reset tokens to be securely generated, protected in storage, appropriately time-limited, and single-use. Those properties protect the secret, while restricting to the right action remains the responsibility of authorization design. [OWASP Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

## 7. Verifying token purpose on the server side

A general verification flow:

1. Validate format and input bounds.
2. Look up or verify cryptographic authenticity according to the token type accepted by the endpoint.
3. Determine the account, tenant, and case from a protected source.
4. Match purpose and audience against the endpoint's contract.
5. Check expiration, usage state, and revocation conditions.
6. Check the current state of the case and recovery generation.
7. Evaluate remaining business conditions.
8. Execute the exact action and consume the permission with replay protection.

Pseudocode for an opaque token model:

```text
completePasswordReset(rawToken, newPassword):
    enforceInputLimits()
    enforceRecoveryAttemptBudget()

    tokenRef = deriveLookupReference(rawToken)
    candidate = findRecoveryToken(tokenRef)
    require candidate exists

    validateNewPasswordUnderCurrentPolicy(newPassword)
    preparedPasswordHash = preparePasswordHash(newPassword)

    begin transaction
        account = lockAccount(candidate.subjectAccountRef)
        case = lockRecoveryCase(candidate.recoveryCaseRef)
        token = lockRecoveryToken(candidate.id)

        require token secret matches rawToken
        require token.purpose == SET_NEW_PASSWORD
        require token.audience == PASSWORD_RESET_SERVICE
        require token.subjectAccountRef == account.id
        require token.tenantRef == account.tenantRef
        require token.recoveryCaseRef == case.id
        require case.accountRef == account.id
        require case.tenantRef == account.tenantRef
        require token.state == ISSUED
        require serverNow < token.expiresAt
        require case is eligible for password reset
        require token.recoveryGeneration == case.currentGeneration
        require current policy permits this password change

        set the new password hash for account
        mark token CONSUMED
        apply the configured invalidation for related reset artifacts
        record required session and notification actions
    commit
```

The pseudocode only illustrates permission boundaries and transaction scope; it is not complete implementation code. In actual use, lookup and secret matching must fit the token storage scheme and never log the secret. Critical condition checks must rely on the current records inside the transaction, not solely on the initial lookup.

Changing the password and consuming the token must have a consistent outcome: the password must not be changed while leaving the token usable again. Under concurrent requests, locking or conditional updates must ensure that only a valid permission is executed under the single-use policy.

Notification tasks can go through an outbox to avoid depending on email delivery inside the transaction. If session invalidation lives in another component, appropriate synchronization and security-version enforcement are needed; do not claim sessions are blocked immediately merely because an event was emitted.

## 8. Expiration, consumption, and revocation serve different purposes

| Mechanism | What it controls |
| --- | --- |
| Expiration | Permission does not exist past a defined point in time |
| Consumption | A single-use permission cannot be executed again |
| Revocation | Terminates permission early when context changes |
| Generation or version check | Rejects tokens issued for an older state |
| Purpose restriction | Prevents a valid token from being used for another action |

An unexpired token may already have been consumed. An unused token may already have been revoked. An unexpired, unused token must still be rejected if its purpose does not match.

Examples of policy-driven revocation reasons:

- The user cancels the recovery case.
- A new case supersedes the previous case.
- There is a credible report that the receiving channel was compromised.
- Account or recovery settings change, making the old token no longer applicable.
- The action was completed by another method.

It is not necessary to invalidate every token whenever anyone clicks "forgot password." An outsider could repeat that action to cause disruption. The exact timing and authority that advance token generations must be clearly defined.

### Defining which step consumes a "single-use" token

There are two illustrative designs:

**Direct execution:** the token is consumed together with the operation of setting the new password.

**Exchange for a narrow session:** the token is consumed when exchanged for a short-lived recovery session or grant. The permission to set the password now resides in that new session or grant and still needs its own limits, expiration, and completion mechanism.

Do not allow both the original token and the new grant to repeat the same action without control. Turning a token into a cookie does not automatically reduce privilege if middleware treats that cookie as a full login.

Do not consume sensitive permissions merely because a GET request loads a page. Link previewers or email scanners may visit the link before the user does. Viewing the page must be separated from an intentional confirmation operation; state-changing requests also need CSRF protection appropriate to how credentials are carried.

OWASP describes a restricted session limited to password reset. The key principle to preserve is that the session only holds authority for the granted recovery operation. [OWASP Forgot Password Cheat Sheet, PINs](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#pins)

## 9. Purpose must not exist only on labels or in the UI

An email saying "password reset link" has no limiting effect if the backend API accepts the token for any action.

A path named `/recovery/password` is also insufficient if a shared service merely checks that a token has a valid signature and returns a principal with full permissions.

Boundaries must be maintained across layers:

| Layer | Responsibility |
| --- | --- |
| Token issuance | Select purpose and target according to policy |
| Storage or signing | Protect metadata bound to the secret |
| Endpoint validator | Reject tokens outside the accepted type and context |
| Business service | Check permissions for the exact action and current state |
| Middleware | Do not turn a recovery principal into a full login session |
| Other business APIs | Do not accept recovery credentials to read or modify out-of-scope data |

In a Java application with a shared security layer, having an `Authentication` object marked as authenticated is not enough to prove it has all account permissions. A dedicated principal type or authority for recovery may be needed; business APIs must still require the appropriate authority.

For example, a principal that only has `RECOVERY_SET_PASSWORD` must not automatically receive `ACCOUNT_READ`, `MFA_DISABLE`, or `RECOVERY_CONTACTS_EDIT`.

This is an example authorization model, not a mandatory configuration for any specific framework.

## 10. Both opaque tokens and JWTs must preserve purpose boundaries

### Opaque token

The client holds a non-self-describing value. The server looks up a record to learn its permissions.

An advantage for limiting purpose is that metadata and state can be managed centrally. However, if a shared lookup function returns "valid token" while ignoring purpose, an opaque token can still be used in the wrong context.

### JWT

A JWT can carry subject, audience, expiration, and application-defined claims. If signed, the recipient must verify cryptographic authenticity and the conditions of the token profile accepted by the endpoint.

A claim such as `purpose` is an application contract in this example, not a built-in guarantee that every library will automatically check it.

RFC 8725 recommends explicit typing and requires validation rules that distinguish JWT types to prevent cross-context token confusion. Checking the signature alone is not enough. [RFC 8725, Sections 3.11–3.12](https://www.rfc-editor.org/rfc/rfc8725.html#section-3.12)

Examples of combined safeguards:

- Token type is identified and actually verified.
- Recovery audience is distinct from business API audience.
- Required claim set and purpose match the profile.
- Issuer and keys are selected from trusted configuration.
- Revocation and single-use state are managed if the action requires them.

A self-contained JWT does not inherently provide "unused" state. For single-use permissions or early revocation, a state mechanism or an equivalent protocol with sufficient guarantees is still required.

Adding a prefix like `reset_` can aid classification but does not replace verification. A client can alter a prefix; permissions must rely on protected data, not merely on a naming prefix sent by the client.

## 11. Limiting purpose reduces impact, not token sensitivity

If a token is leaked, limiting purpose can prevent some out-of-scope actions. Yet the permission to set a password or enroll an authenticator remains highly sensitive.

The illustrative design needs to minimize places where the secret can appear:

- Do not write plaintext tokens to application logs, access logs, or audit logs.
- Do not include tokens in analytics tools or error message bodies.
- Do not load unnecessary third-party resources on pages carrying the secret.
- Do not allow arbitrary redirects to forward the secret to another origin.
- Use protected transport channels and appropriate cache settings on recovery pages.

If a token appears in a URL, infrastructure layers must be configured according to real-world logging and redirect behavior. Exchanging the token for a narrow session can shorten the time the secret remains in the URL, while preserving the permission and lifecycle controls described above.

The UI should also state the action clearly: "Set a new password" differs from "Regain full account access." Users need to know which operation a code serves so they are not tricked into entering a recovery code in another context.

Public responses for invalid, expired, or already-used tokens should avoid disclosing unnecessary account data. Internal logs can store reason codes and token references for operations, without storing the secret.

## 12. Three scenarios to determine the right purpose

### 12.1. Forgot password, MFA factor still available

Minh can still use his MFA factor but forgot his password. The service runs the appropriate flow to allow setting a new password.

A token with purpose `SET_NEW_PASSWORD` affects only the matching account. Once set, it does not become evidence permitting MFA removal or recovery contact changes. On subsequent sign-in, the account's authentication requirements continue to apply.

### 12.2. Lost MFA device

Minh remembers his password but lost his phone. A token from the forgot-password flow does not establish eligibility to replace an MFA factor.

The service must evaluate the appropriate recovery method. If sufficient evidence is provided, it may grant `ENROLL_REPLACEMENT_AUTHENTICATOR` for the defined flow. The requester must still complete enrollment and prove control of the new factor under the corresponding mechanism.

### 12.3. Lost all methods or suspected compromise

The case may require multiple verification steps, a waiting period, or support intervention under policy. A `CONTINUE_RECOVERY` token only advances the requester through permitted steps.

It does not by itself prove that all evidence is sufficient, does not grant full data read access, and does not automatically invalidate old sessions. Once the recovery decision is approved, action grants and the session-handling plan are applied with their proper scope.

If a passkey's private key or a decryption key is truly lost, a token authorizing new enrollment does not regenerate the old key. Recovering authentication capability and recovering cryptographic key material are two distinct problems.

## 13. Design mistakes to avoid

| Design | Consequence |
| --- | --- |
| Sharing one token across email verification, password reset, and MFA reset | Authority from a weaker flow spills into another sensitive action |
| Checking only signature and expiration | Ignores purpose, audience, and case state |
| Taking target account from request without matching token | One account's token can affect another account |
| Letting client declare the allowed purpose | Requester chooses their own authority |
| Converting a recovery token into a normal session | Temporary permission turns into broad access |
| Treating `exp` as a single-use mechanism | Token can be reused before expiration |
| Completing changes first and marking used in a later job | Concurrent requests can reuse the permission |
| Restricting only via URL path or email text | Backend still accepts out-of-purpose actions |
| Allowing scope edits after token issuance | Old permission is applied to a new intent |
| Labeling every token "account verified" | Downstream layers misinterpret the level of evidence |

The essential boundary is: **a token valid for one purpose is valid only within that purpose's contract**. Every endpoint and recovery step must enforce this contract using trusted data, current state, and clearly scoped authority.
