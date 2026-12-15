# Lost primary factor

## 1. Losing the Primary Method Does Not Mean Disabling MFA

A user forgets their password yet still has their TOTP app. Another loses the phone holding their usual passkey yet still has a backup security key. Both may say "I lost my primary sign-in method", but the system should not handle both cases with a single "reset all security" button.

**Lost primary factor** in this lesson refers to a situation where a user can no longer use their usual authentication method or the method placed first in the product's sign-in flow. "Primary" describes a role in the sign-in experience; it does not by itself determine the evidence type, assurance level, or authority granted during recovery.

Within the scope of secure account recovery, the system's job is to find the remaining trustworthy evidence, allow replacement of the specific lost method, and keep access within the scope permitted by that evidence. It must simultaneously reduce account lockouts for legitimate users and prevent attackers from abusing recovery to bypass MFA.

After this lesson, learners should know how to:

- Identify which credential the user lost and how they can still authenticate.
- Distinguish between password replacement, MFA device replacement, and full account recovery.
- Design recovery grants with an explicit purpose, single-use semantics, and bounded privileges.
- Handle sessions, revocation, and abuse prevention in both simple loss and suspected compromise scenarios.

## 2. Distinguishing the Lost Factor, Authenticator, and Credential

A **Factor** is a category of evidence, such as something the user knows or something the user has. An **Authenticator** is the means used to prove that evidence. A **Credential** is the data or link the system uses to recognize and verify the authenticator.

NIST distinguishes passwords sent to a verifier from activation secrets used locally, such as a PIN to unlock an authenticator. Therefore, forgetting a device PIN and forgetting an application password need separate classification. [Source: NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/).

Examples in product design:

| User Description | What Needs Clarification | Common Mistake |
|---|---|---|
| "I forgot my password" | Password for the app, email, or passkey manager account? | Resetting the wrong account or unnecessarily disabling MFA |
| "I lost my phone" | Which methods were on the phone; is there a backup device? | Treating a remembered password as sufficient to replace all methods |
| "Fingerprint isn't working" | Is there another valid way to unlock the authenticator? | Immediately requiring re-registration of the account |
| "Authenticator code doesn't work" | Lost app, lost seed, or just clock drift or user error? | Revoking all methods before understanding the cause |
| "I lost my primary key" | Is another registered, policy-accepted credential still available? | Forcing into recovery when valid sign-in is still possible |

The UI can use simple language. The backend needs to retain more specific information: affected method, time reported lost, remaining evidence, and proposed action.

There should not be an attribute `primaryFactorLost=true` used to decide all permissions. That is an incident declaration, not an identity verification result.

## 3. Choosing the Right Branch Before Issuing Recovery Authority

NIST treats replacing a forgotten password while the user can still authenticate with another authenticator as binding a new authenticator. Account recovery applies when there are no longer enough authenticators to meet the required assurance level. For recovering accounts up to AAL2, NIST lists combinations such as two recovery codes from different methods, one recovery code plus a bound single-factor authenticator, or identity re-proofing if the account was previously proofed. One cannot assume any arbitrary code suffices for every account. [Source: NIST SP 800-63B-4 — Authenticator Event Management, Section 4.2](https://pages.nist.gov/800-63-4/sp800-63b/events/#account-recovery).

The following table is a reference branching scheme for an application, not a claim of compliance with a specific AAL:

| Situation | What Remains Usable | Design Branch |
|---|---|---|
| Forgot app password | Accepted reset evidence and existing MFA | Replace password; keep MFA |
| Lost usual authenticator | Registered alternative method meeting policy | Authenticate with alternative method then manage lost credential |
| Still have password, lost only MFA device | Recovery code or appropriate recovery evidence | Recover MFA method; do not rely solely on password |
| Lost both password and MFA | Only pre-prepared recovery evidence remains | Account recovery with narrow authority scope |
| Suspected account control by someone else | Remaining evidence may also be affected | Incident response and verification through an independent domain |

In the first row, "still having TOTP" should not be read as always sufficient to change the password. One must check which purposes that TOTP is accepted for by policy and what other evidence it must be combined with. The table describes preserving MFA when replacing a password, not inflating the value of a single OTP.

## 4. Threat Model: Recovery Is an Authorization Path

A secure recovery flow must consider at least two parties: a legitimate user losing an authenticator and another party holding partial information about them.

| Requester Capability | Risk If Naively Designed | Constraint to Design |
|---|---|---|
| Knows email or username | Account enumeration, notification flooding, locking out user | Separate public requests from security changes |
| Has leaked password | Report device lost to bypass MFA | Password alone does not grant authority to change MFA |
| Controls email | Use reset link to change both password and all factors | Separate password reset purpose from MFA reset |
| Has stolen session | Add attacker's authenticator | Check authority and evidence for binding new methods |
| Has extensive personal info | Persuade support to "confirm account owner" | Support workflow with clear evidence criteria and authority limits |
| Has old recovery token | Reuse after account owner changed configuration | Check expiration, consumption state, and security version |

OWASP regards changing factors as a high-risk operation, recommending re-authentication with a registered method, not trusting an existing session alone, and notifying when factors change. [Source: OWASP — Multifactor Authentication Cheat Sheet, Changing MFA Factors](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#changing-mfa-factors).

From the model above, the design question should shift from "what does this person know about the account?" to "what evidence has been verified, and what specific action does that evidence permit?".

## 5. Inventorying Remaining Evidence

### 5.1. Evidence Existing Prior to the Incident

A design may prioritize evaluating methods or channels established before the questionable event. For example: a registered backup key, issued recovery codes, or a pre-verified recovery channel.

This is not an "old is certainly safe" rule. If an old email was compromised, the age of the address does not make it trustworthy. The value of history is helping detect cases where an attacker recently added a method and then used that very method to legitimize recovery.

Store and cross-check:

- When and through which flow the method was bound.
- Who or which transaction approved the binding.
- Whether email, phone number, or administrative privileges changed near the time of the loss report.
- Whether the evidence was ever revoked, reported exposed, or consumed.
- Whether the evidence being used shares a dependency domain with the suspected method.

### 5.2. Different Methods Are Not Necessarily Independent

Suppose a lost phone holds a TOTP app, a logged-in email client, and a photo of recovery codes. If the device is unlocked unauthorizedly, three methods could be compromised together.

Therefore, a backup plan might choose a separately stored security key or offline-stored recovery codes. What matters is that losing the primary method does not simultaneously lose or expose every backup path.

Do not automatically count "email + OTP" as two independent factors. You must know where the OTP comes from, which domain controls the email, and what kind of evidence policy requires.

### 5.3. An Old Session Is Context, Not Unconditional Authority to Change Factors

A user may still have the app open on their laptop while forgetting their password. That session is useful for displaying guidance, history, or requesting re-authentication. However, the freshness and assurance level of the authentication event must be determined before allowing method changes.

NIST specifies that a session must not be treated as having a higher assurance level than the authentication event that created it. Possessing an access token also does not prove the user is present. [Source: NIST SP 800-63B-4 — Session Management](https://pages.nist.gov/800-63-4/sp800-63b/session/).

## 6. Reference Flow When Password Is Lost While MFA Remains

This is the central branch of the lesson: replacing a lost primary method without accidentally erasing a still-valid protection layer.

Suppose an application uses a password combined with TOTP. Product policy allows a defined combination of recovery evidence to reset the password. Which combination is accepted must be decided beforehand, aligned with the account's risk level.

```mermaid
sequenceDiagram
    participant U as User
    participant R as Recovery Service
    participant E as Evidence Verifier
    participant A as Account Store
    U->>R: Report forgotten password
    R-->>U: Generic response and guidance
    U->>R: Complete required evidence
    R->>E: Verify for password replacement purpose
    E-->>R: Result and accepted scope
    R-->>U: Grant allowing only setting a new password
    U->>R: Confirm new password
    R->>A: Verify grant and update atomically
    A-->>R: Password changed, MFA preserved
    R-->>U: Complete; sign in per MFA policy
```

Application-layer steps:

1. **Intake request.** Do not change password, disable MFA, or lock the account merely because someone knows the email address.
2. **Verify for the exact purpose.** The result permits changing the password only if policy is met; do not share it with authority to change email or delete factors.
3. **Issue narrow grant.** The grant binds the user, recovery case, purpose, expiration, and evidence state.
4. **Finalize change.** Re-check current state before writing; do not trust a result stored too long ago if the account just had another security event.
5. **Send user through normal sign-in.** Existing MFA is still enforced per policy; do not mark MFA as verified merely because the password was just changed.

OWASP recommends unpredictable, expiring, single-use reset tokens and not automatically signing the user in after a password reset. [Source: OWASP — Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html).

Example of a critical bug:

```text
Password reset succeeded
  → set mfaEnabled = false
  → issue full session
```

This flow turns control over the password reset path into authority to strip MFA. The proper design for this branch is to replace the password, preserve the MFA configuration, and continue requiring any missing evidence before granting account usage rights.

## 7. Flow When the Lost Primary Method Is a Device or Passkey

### 7.1. Alternative Method Meets Policy Remains Available

If the user still has a backup key or another accepted credential, they can sign in using that method. After meeting security management conditions, they can report the loss and replace the affected credential.

Which credential is affected should be explicitly represented. "Lost Phone A" does not necessarily mean "every credential on the account must be deleted". Conversely, when there are signs the entire credential vault is exposed, deleting a single device name may be insufficient.

For passkeys, distinguish still being able to use a credential through another environment from the application allowing registration of a replacement credential. These are two distinct actions at the account management layer.

### 7.2. Only Password Remains, Only MFA Device Lost

Knowing the password does not by itself prove the requester is permitted to change MFA. In this case, additional recovery evidence must be evaluated under the published policy.

There must be no shortcuts like "enter the right password three times to drop MFA" or immediately switching to SMS codes sent to a phone number just declared in the request. A new number not bound to the account does not become evidence simply because the requester received a code on that number.

### 7.3. All Accepted Methods Lost

Recovery needs clear termination points: sufficient evidence, insufficient evidence, expired, or escalated to an appropriate support workflow. Do not lower requirements after each user failure until only public information remains.

If identity verification is needed, there must be a way to link the result to the requested account. A valid ID document does not by itself prove ownership of an account registered solely with a pseudonym. Collect only necessary data, restrict access, and define appropriate retention periods.

## 8. State Model for Bounded-Authority Recovery

A reference model can use the following states. This is a lesson-specific design, not mandatory state names from a standard.

| State | Meaning | Maximum Authority in Flow |
|---|---|---|
| `REQUESTED` | Request received | View general guidance |
| `EVIDENCE_PENDING` | Checking evidence | Submit evidence within case scope |
| `REVIEW_REQUIRED` | Not eligible for automatic processing | Track or supplement via support workflow |
| `GRANT_READY` | Eligible for the designated action | Use grant to replace the exact method |
| `COMPLETED` | Change written successfully | Proceed to sign-in or next authentication step |
| `EXPIRED` | Processing window elapsed | No remaining change authority |
| `CANCELLED` | Case cancelled via valid procedure | No remaining change authority |

```mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> EVIDENCE_PENDING
    EVIDENCE_PENDING --> GRANT_READY: Meets policy
    EVIDENCE_PENDING --> REVIEW_REQUIRED: Needs additional handling
    REVIEW_REQUIRED --> GRANT_READY: Approved as eligible
    GRANT_READY --> COMPLETED: Write change and consume grant
    EVIDENCE_PENDING --> EXPIRED
    REVIEW_REQUIRED --> EXPIRED
    GRANT_READY --> EXPIRED
    GRANT_READY --> CANCELLED: Valid cancellation
    COMPLETED --> [*]
    EXPIRED --> [*]
    CANCELLED --> [*]
```

Do not infer authority from the state name alone. The grant also needs to specify `purpose`, target account, and current conditions. A case approved to replace a password does not simultaneously allow changing the recovery email.

If policy includes a waiting period, treat it as an opportunity to detect and handle anomalies. Waiting out the timer does not turn weak evidence into strong evidence. When the waiting period ends, the grant must still be valid and constraints must still be checked.

## 9. Grants and Atomic Updates in Java

### 9.1. Minimum Data for a Grant

A reference grant may contain or reference:

| Attribute | Purpose |
|---|---|
| `grantId` | Record identifier, does not replace secret |
| `accountId` | Account permitted to be changed |
| `recoveryCaseId` | Case that supplied the evidence |
| `purpose` | For example `RESET_PRIMARY_PASSWORD` |
| `tokenDigest` | Secret verification value; do not store plaintext token |
| `expiresAt`, `consumedAt` | Time and usage limits |
| `securityVersion` | Detect security changes that render old grant unsuitable |
| `evidenceReferences`, `policyVersion` | Trace approved decision |

For high-entropy random bearer tokens, a cryptographic random generator can be used and a digest stored to reduce database exposure risk. Short manually entered codes need guessing protection and appropriate verification safeguards; do not mechanically apply long-token storage to every code type.

### 9.2. Pseudocode for Finalizing Password Replacement

The following snippet illustrates a **business transaction**, not complete production code. The repositories, validation functions, and password mechanisms are hypothetical application components.

```java
@Transactional
public void completeLostPasswordReset(ResetPasswordCommand command) {
    Instant now = clock.instant();

    RecoveryGrant grant = grants.lockById(command.grantId());
    grant.requireValidSecret(command.secret());
    grant.requirePurpose(RESET_PRIMARY_PASSWORD);
    grant.requireUnusedAndUnexpired(now);

    Account account = accounts.lockById(grant.accountId());
    grant.requireSecurityVersion(account.securityVersion());

    RecoveryCase recovery = recoveryCases.lockById(grant.recoveryCaseId());
    recovery.requireAccount(account.id());
    recovery.requireState(GRANT_READY);
    recovery.requirePurpose(RESET_PRIMARY_PASSWORD);

    recoveryPolicy.requireCurrentEvidenceSufficient(
        recovery, account, now
    );

    PasswordHash replacement = passwordService.validateAndHash(
        command.newPassword()
    );

    account.replacePassword(replacement);
    // Preserve existing MFA bindings in this branch.
    account.advanceSecurityVersion();

    grant.consume(now);
    recovery.complete(now);
    grants.invalidateOtherGrantsForAccount(account.id());

    outbox.add(primaryPasswordReplacedEvent(account, recovery, now));
}
```

Guarantees needed during implementation:

- The grant secret is verified safely, does not appear in logs; external errors do not leak account state or internal records.
- All concurrent flows use a consistent lock order or equivalent concurrency control. Two requests must never both succeed in using the same grant.
- Replacing the password, consuming the grant, completing the case, and writing the outbox event must commit or roll back together in the chosen transaction model.
- Single-use evidence must be consumed atomically when exchanged for a grant, or at completion per design. It must not be reused to open another case.
- Incrementing `securityVersion` is only effective if all issuers and authorization checkers enforce the version rule. Changing a number in a database does not automatically revoke all tokens.
- Input validation, password policy, CSRF, and processing cost limits belong to the actual endpoint; the pseudocode does not depict them.

If the system spans multiple data stores, do not treat `@Transactional` as sufficient across all services. Explicitly define the authoritative state source and consistency boundaries for revocation.

## 10. Sessions and Revocation After Method Replacement

### 10.1. Distinguishing Simple Loss from Suspected Compromise

Forgetting a password with no signs of exposure differs from losing an unlocked phone. Nevertheless, the decision to keep or revoke sessions needs a consistent policy, which may choose broad revocation to protect the user.

| Illustrative Scenario | Scope to Consider |
|---|---|
| Replace forgotten password | Old password, remaining valid reset grants, and sessions per policy |
| Lost device containing MFA | Related bindings, sessions on the device, and remaining safe backup methods |
| Suspected credential leak | Affected credentials, tokens, and activity after the suspected time |
| Unauthorized security change | Newly added factors, recovery channels, and access permissions |

Do not revoke still-safe MFA just because a password was reset. Also do not merely change a password and conclude an attacker was evicted if they still hold a session or previously bound method.

### 10.2. Recovery Grants and App Sessions Need Separate Privileges

A session serving recovery may only allow viewing progress, submitting evidence, or setting a new password. It does not need permission to read private profiles, transfer funds, export data, or manage all authenticators.

After the user completes policy-compliant authentication, the application issues an appropriate session. OWASP recommends regenerating the session ID upon privilege changes and handling re-authentication after risk events. [Source: OWASP — Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#renew-the-session-id-after-any-privilege-level-change).

For self-contained access tokens, clearly define how to block old tokens: authoritative state checks, revocation lists, or appropriately bounded lifetimes. Revoking refresh tokens usually blocks obtaining new tokens, but does not automatically invalidate already-issued access tokens immediately.

If sign-in is managed by an IdP, recovery of the password or MFA belongs to the IdP. An RP should not create a local fallback password account solely from a support request. Separate RP sessions from IdP sessions and authentication state.

## 11. Abuse Prevention and User Protection During Recovery

### 11.1. Do Not Turn Recovery Initiation into an Account Lockout Tool

OWASP recommends consistent responses for existing and non-existing accounts, and avoiding altering the account solely due to an unverified reset request. [Source: OWASP — Forgot Password Request](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#forgot-password-request).

A response could be: "If the information matches an account, the system will provide instructions via a registered method."

To limit abuse, the design can combine sending limits per account, per request source, and system-wide; separate code-sending limits from wrong-entry counts. Do not rely solely on IP because attackers can distribute sources and many legitimate users share networks.

Do not send an approval push after every failure. A user who lost a method is easily persuaded to tap approve to "help recover".

### 11.2. Separate Loss Reporting from Replacement Authority

The system may need a fast loss-reporting path to limit damage. This path must have appropriate verification and anti-spoofing measures, without necessarily granting immediate permission to enroll a new method.

For example, after a report verified sufficiently to temporarily suspend a device, the system can keep that credential suspended. Issuing a replacement credential still requires meeting separate conditions. Policy must avoid both extremes: being unable to report loss when a device is lost, or allowing anyone to lock a device using only the account email.

### 11.3. Links and Tokens Should Not Cause Changes Just by Being Opened

Email systems may scan links before the user reads them. In a reference design, GET only opens a guidance interface; a confirmation action with proper checks performs the change and consumes authority.

Third-party resources should be restricted on screens containing tokens, secrets excluded from telemetry, and secrets kept out of error messages. Do not send new passwords in emails or instruct users to relay OTPs to support staff.

## 12. Role of Support and Notifications

A support workflow for users who lost a primary method should clearly answer:

- What data staff may view, which purposes they may approve, and who holds exception authority.
- Which evidence is sufficient, and which is only used to look up records.
- Which situations must be escalated to another reviewer or incident response.
- Whether approval authority expires and is recorded with a reason.
- What the user should do if they do not recognize a change.

There should not be a support tool setting `mfaEnabled=false` unattached to a case, decision, and scope. One approach is for support to only approve a case for a specific purpose; the recovery service then issues a narrow grant per policy.

Notifications should describe the action that occurred, timestamp, contact method, and steps if the user did not make the request. For suspected compromised accounts, consider the possibility that the attacker just changed contact channels. Do not automatically restore all old addresses as they too may have been exposed or lost.

A reference operational event:

```json
{
  "eventType": "PRIMARY_PASSWORD_REPLACED",
  "accountRef": "internal-account-reference",
  "recoveryCaseRef": "internal-case-reference",
  "recoveryPurpose": "RESET_PRIMARY_PASSWORD",
  "mfaBindingsChanged": false,
  "nextStep": "NORMAL_SIGN_IN_WITH_MFA",
  "policyVersion": "example-v1"
}
```

Fields must reflect what was actually verified or recorded. Do not log passwords, OTPs, recovery codes, cookies, or tokens in the event. Log read access must align with remaining sensitive data.

## 13. Three Applied Scenarios

### Scenario A — Forgot Password, Still Have MFA

Mai forgets her learning app password, yet still has working TOTP and a verified recovery channel. Suppose this combination satisfies the product's password replacement policy.

The system issues a grant allowing only setting a new password. When Mai completes it, the TOTP configuration is unchanged. Mai signs in via the normal password and MFA flow. If an attacker only has a link for one evidence step, they are not permitted to default-skip the remaining conditions.

### Scenario B — Attacker Knows Password and Reports Lost Phone

Someone enters Huy's correct password and says they cannot use the MFA device. If support disables MFA just because the password was right, the account is immediately taken over at the recovery path.

The design needs evidence matching the lost-MFA branch, such as a defined recovery combination or a controlled support workflow. The password still holds value within an accepted combination, yet does not by itself grant all security-changing authority.

### Scenario C — Lost Primary Device but Has Backup Key

An loses her usual phone and still keeps a registered backup authenticator. If this method meets policy, An can authenticate with it and then handle the lost method.

The application should support that path rather than starting an unnecessarily long identity verification workflow. If An reports the phone may be unlocked, simultaneously review related sessions and credentials; signing in successfully with the backup key does not erase the risk from the lost device.

## 14. Design Self-Check Questions

1. Is the "primary method" a password, a device, or merely what is prioritized in the UI?
2. Does the user still have enough evidence for normal sign-in or must they go through recovery?
3. Does password replacement authority accidentally allow deleting MFA, changing email, or registering new devices?
4. Did the accepted evidence exist prior to the incident and remain independent of the suspected domain?
5. Can two concurrent requests consume the same grant or the same recovery code?
6. Can an old grant continue to be used after the user changed their security configuration?
7. After a successful update, which sessions and tokens remain valid, and does that match policy?
8. Can a public recovery request lock out the legitimate user or flood them with notifications?
9. If evidence is insufficient, does the system have a clear support path without arbitrarily lowering conditions?

The design must preserve the principle: restore the exact capability that was lost, based on verified evidence and granting only the authority needed for each step. Losing a commonly used method does not automatically create authority to bypass the account's remaining layers of protection.
