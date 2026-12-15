# Backup code purpose: Purpose of backup codes

## 1. What scenario do backup codes solve?

A backup code, commonly called a *backup code* or *recovery code*, is a pre-issued secret that gives a user a path to continue accessing or recovering an account when their regular authentication method is no longer usable.

For example, Lan still remembers her password but loses the phone containing her TOTP generator app. If the system keeps demanding a code from the lost phone, Lan is stuck. A previously saved backup code can be used in the appropriate fallback step, according to the service's policy.

The core idea is **preparing a backup proof before an incident occurs**, rather than trying to bypass identity verification after an incident.

Backup codes typically have the following characteristics:

- Issued by the system for a specific account.
- Have a hard-to-guess secret value.
- Stored by the user for use when needed.
- Each code is accepted successfully only once.
- Can be revoked when a new set is issued or when risk is detected.
- Only unlock permissions permitted by the authentication or recovery policy.

In this lesson, "backup code" refers to a pre-issued code that is saved and retained. It differs from a new recovery code sent via email or SMS after the user initiates a request.

NIST distinguishes *saved recovery codes* from *issued recovery codes* among account recovery methods. See [NIST SP 800-63B-4, Account Recovery Methods](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery-methods).

## 2. Primary purpose: providing a fallback path while maintaining access control

### Avoiding dependence on a single device

A device can be lost, damaged, out of battery, wiped, or unusable at the time login is needed. If every authentication path depends on that device, account protection comes with the risk of locking out the legitimate user.

Backup codes create a path that can be separated from the primary device. The user does not need to retrieve a code from a lost authenticator or wait to receive SMS on a number they no longer control.

However, if the only copy of the codes is stored on the very phone that was just lost, the backup benefit is virtually gone.

### Reducing the need for ad-hoc exception handling

When no prepared method exists, the user may have to contact support. Support staff can easily be put in a position where they must make decisions based on verbal claims, public information, or pressure to "unlock the account immediately."

Backup codes provide proof that the system bound to the account beforehand. They do not eliminate all other verification requirements, but they help reduce reliance on arbitrary decisions.

OWASP lists one-time recovery codes issued during MFA setup as an option for handling the loss of an authentication factor, while emphasizing that recovery paths must be evaluated so they do not create opportunities for account takeover. See [OWASP Multifactor Authentication Cheat Sheet, Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

### Maintaining control when replacing methods

A backup code can support a fallback sign-in step or grant limited privileges so the user can re-establish their authentication method. The ultimate goal is to return the account to a state with an active primary method.

Backup codes should not be turned into an excuse to permanently disable MFA or allow changing all security details without considering intent and purpose.

## 3. Distinguishing backup codes from other secrets

| Component | How it is obtained | Primary role | Difference from a backup code |
| --- | --- | --- | --- |
| Password | Created by the user or issued by policy | Authentication in the daily flow | Usually reused multiple times until changed |
| TOTP code | Computed by the authenticator from seed and time | Provides a code in the corresponding authentication step | User still needs the code-generating method |
| On-demand SMS or email code | Sent by the server when an operation begins | Verifies ability to receive messages at that channel | Depends on receiving the message at the time of use |
| Saved backup code | Pre-issued and stored | Fallback path when the regular method is unavailable | Does not require receiving a new code to obtain the stored value |
| Authenticator seed | Issued when setting up an OTP app | Generates multiple OTP codes based on time or counter | A long-lived secret, not a code consumed after a single use |
| Passkey | Created and registered via a public-key mechanism | Authenticates using a credential on a supported device or ecosystem | Not a code string to type in as an arbitrary substitute |
| Password reset link | Issued for a specific request | Allows setting a new password within the granted scope | Does not automatically replace all MFA requirements |
| Session or refresh token | Issued after an authentication or authorization event | Maintains access | Not a backup code set that the user is instructed to store |

A set of backup codes is also not an account data backup. It does not contain files, transaction history, or configurations to restore.

In particular, a backup code does not recover the private key of a lost passkey. If eligible, the recovery flow may allow registering a new method; that is an authorized action, not decryption to retrieve the old key.

## 4. When are backup codes useful?

| Scenario | Possible role of a backup code | Additional checks needed |
| --- | --- | --- |
| Remembers password but lost TOTP app | Replaces the proof step that the authenticator can no longer provide | Does policy accept a backup code in that step? |
| Primary phone or security key is broken | Uses the prepared fallback path | Is another usable and more suitable method available? |
| Unable to receive SMS | Avoids depending on delivery at that moment | Was the code issued for the corresponding account and purpose? |
| Forgot password and lost MFA | Provides part of the recovery proof | Is one code sufficient, or is additional proof required? |
| Lost passkey on one device | May support the workflow to register a new method | Is another passkey still usable? |
| Lost both primary method and backup codes | This path is no longer available | Must follow another permitted recovery method |
| Suspected that someone copied the code set | The code set may have lost confidentiality | Must revoke, reissue, and assess impact |

A practical example is GitHub, which describes recovery codes as one-time codes to assist when 2FA methods cannot be accessed, while providing instructions for safe storage. See [GitHub Docs, About the recovery codes file](https://docs.github.com/en/authentication/securing-your-account-with-two-factor-authentication-2fa/configuring-two-factor-authentication-recovery-methods#about-the-recovery-codes-file).

This is a product example, not a guarantee that every service grants backup codes the same privileges or usage flow.

### Do not use backup codes to solve the wrong problem

If a phone is only temporarily out of sight while another strong method is still available, the user can choose that method through the service's interface. There is no need to consume a backup code for every minor inconvenience.

If a user wants to restore deleted data, backup codes do not solve that problem.

If someone wants to access another person's account or a shared administrative account, personal backup codes do not replace an organization's delegation, handover, or break-glass account management procedures.

## 5. What does a valid code prove?

A valid code shows that the requester knows a backup secret that was issued to the account and is still accepted by the system. It does not by itself prove real-world identity, user intent, or the security posture of the device being used.

Therefore, it is necessary to distinguish:

- **Valid code:** the submitted input matches a still-valid code.
- **Sufficient proof:** the requirements for the current action have been met.
- **Authorized:** the system has permitted a specific action within a defined context.

These three outcomes do not always occur together.

For example, one service might accept a password plus a backup code to complete a sign-in step in place of TOTP. Another service might only use a backup code to continue an authenticator-replacement flow, then require additional verification.

In account recovery, this can be modeled as:

~~~text
Existing proof
    + Valid backup code
    + Action policy check
    = Decision to proceed, require more proof, or deny
~~~

Do not assume that any backup code is always sufficient to reset a password, remove MFA, change an email, and revoke all passkeys in a single action.

### Multiple codes in one set are not automatically independent factors

If a user enters two codes from the same sheet of paper, the system has received two secret values. That does not automatically turn them into two independent factors or two recovery methods with isolated risk.

If the entire code set was copied, the holder of the copy may know multiple codes at once. Determining sufficient proof must be based on policy, not merely on the number of input boxes filled.

## 6. Backup codes must be prepared before losing access

An illustrative lifecycle includes:

1. The user meets the requirements to set up or manage security methods.
2. The system issues a backup code or a set of backup codes.
3. The user stores them in an appropriate place and knows how to retrieve them.
4. When needed, the user chooses the right flow to use a code.
5. The server verifies and consumes the accepted code.
6. The user completes the permitted step, restores their primary method, and replenishes fallback options.

The value of backup codes lies in the preparation stage. An API that allows an unverified caller to download a code set using only a username defeats the entire purpose of account protection.

### Why is a sufficiently strong random secret required?

Backup codes can sit unused for a long time before being needed. If they are easy to guess or derived from personal information, an attacker can gain entry without controlling the primary device.

Strength depends on the actual secret portion generated, not on the number of hyphens or pretty formatting. Grouping characters aids reading and entry; it does not increase randomness.

NIST requires saved recovery codes to have at least 64 bits from an approved random number generator, be stored in hashed form, be rate-limited against attempts, and be invalidated after use; the guidance also requires issuing a replacement code after use. See [NIST SP 800-63B-4, Saved Recovery Codes](https://pages.nist.gov/800-63-4/sp800-63b.html#saved-recovery-codes). This is a requirement within the scope of that guideline; service design still needs to consider all applicable policies.

For this lesson, the key takeaway is that codes must be hard to guess and managed as authentication secrets rather than customer-support reference numbers.

### Validity is unlike short-lived OTPs

Saved backup codes do not need to rotate continuously like TOTP. They can remain valid until used, revoked, replaced, or expired if policy defines an expiration period.

Accordingly, an old code must never be assumed safe to post publicly. If not invalidated, a copy saved months ago can still carry authentication value.

A simple state model:

~~~mermaid
stateDiagram-v2
    [*] --> UNUSED: Issue code
    UNUSED --> USED: Verified and consumed successfully
    UNUSED --> REVOKED: Revoked or code set replaced
    UNUSED --> EXPIRED: Expired if policy specifies
    USED --> [*]
    REVOKED --> [*]
    EXPIRED --> [*]
~~~

State names illustrate the data model. A used code must never revert to UNUSED simply because the user closes the browser.

## 7. Storing codes so they remain usable during an incident

Backup codes must be both secret and retrievable when the primary method fails. Satisfying only one of these requirements is not enough.

| Storage method | Points to evaluate |
| --- | --- |
| Printed copy in a controlled location | Is it protected from others reading it and retrievable when needed? |
| Trusted password manager | Can it be accessed if the primary phone is lost? |
| Protected file on another medium | Who can read it, and does the user know its location and how to open it? |
| Screenshot only on the primary phone | May be lost along with the very device needing recovery |
| Saved only inside the account being protected | Risk of needing to sign in to the account just to read the codes |
| Sent to someone else over a chat channel | Creates additional people and copies who can use the secret |

"Stored elsewhere" does not necessarily mean just using another physical device. The **actual dependency chain** must be examined.

For example, codes kept in an encrypted vault on another computer still cannot help if the key to unlock the vault resides only on the lost phone. Conversely, a password manager with an independent access path and appropriate protection can be a viable choice.

If both the password and backup codes reside in the same location, compromising that location can expose both. This impact should be understood when deciding how to store them, rather than assuming all data stored together constitutes independent proof.

### User instructions need to be specific

Instructions might state:

> Use these codes when you cannot use your regular authentication method. Each code can only be used once. Store them in a safe place you can still access if you lose your primary device. Do not share them with anyone.

Users need to know which service or account the codes belong to, but the saved copy should not bundle unnecessary passwords and personal data.

Do not ask users to enter a real code into a survey form or send their entire code set to support to prove they saved it.

## 8. A single use must lead to a controlled outcome

The flow below illustrates a service allowing backup code usage in a verification step. Initial proof may vary depending on policy.

~~~mermaid
flowchart TD
    A[Start sign-in or recovery] --> B[Initial proof per policy]
    B --> C[Choose to use backup code]
    C --> D[Enter an unused code]
    D --> E[Server checks code, account, and context]
    E --> F{Code still valid?}
    F -- No --> G[Appropriate response and attempt limit]
    F -- Yes --> H[Consume code and record proof atomically]
    H --> I{Action conditions met?}
    I -- Not yet --> J[Perform additional verification step]
    I -- Sufficient --> K[Grant properly scoped privilege or session]
    J --> L[Complete policy requirements]
    L --> K
    K --> M[Restore primary method and review security]
~~~

### Single-use must be enforced by the server

Hiding a code in the UI or letting the user cross it off on paper is not enough. Two copies of the same sheet still contain the same value.

Once a code is accepted, the server must update its state so the same code is never accepted again. If two requests arrive concurrently, they must not both read "unused" and both succeed.

At the responsibility level, this can be described as:

~~~text
When accepting a backup code:
    verify the code belongs to the right account and is still valid
    within an atomic update:
        consume the code if still unused
        record proof in the right flow
        record the outcome needed to proceed per policy
    allow the next step only based on the saved outcome
~~~

This description does not replace concrete transaction design. It shows that code consumption and proof recording must not be separated in a way that could allow double acceptance.

If the network drops after a code has been consumed, the user can be allowed to recheck the status via the bound session. Never re-enable an old code just to work around a lost response.

### Attempt limits and privilege scope

The system must rate-limit guessing across appropriate scopes, such as account, flow, and request source. Do not rely solely on disabling a button in the browser.

Error messages at public entry points should not disclose whether an account exists, how many codes are in a set, or whether the entered value was previously used. Necessary details may be reserved for internal processing and authorized viewers.

Once conditions are met, the granted privilege might be completing a sign-in step or allowing replacement of a specific authenticator. There is no need to grant full account privileges just so the user can start fixing their authentication method.

## 9. Protection limits: single-use codes can still be stolen

Backup codes do not depend on receiving SMS at the time of use, but they carry their own risks.

### Someone else can use a code before the account owner

If another party photographs or captures the code set, an unused code can serve as proof for them. Single-use enforcement prevents subsequent uses; it does not distinguish who used the code first.

Therefore, discovering or suspecting code exposure is grounds for revoking the set and assessing impact. Do not wait until a code is actually used before acting.

### Codes can be captured via phishing

A fake site can prompt a user to enter a backup code and immediately replay that code in the real flow. A code string typed by the user is not cryptographically bound to the domain like a proper phishing-resistant authentication mechanism.

Warnings and clear UI reduce confusion, but they do not change the nature of a copyable secret.

Services should instruct users to enter codes only on the official page of an action they initiated themselves, and never to read codes aloud to someone claiming to be support staff.

### Exposing the entire set loses multiple fallback opportunities

During normal use, only the required value should be requested—typically one code per policy. Never collect the entire set for a "quick check."

If an attacker obtains the entire saved copy, single-use enforcement per code does not stop them from using the remaining unrevoked codes.

### Backup codes do not fix a compromised device

If a computer has malware or a tampered browser, entering a backup code can leak additional secrets and grant access to someone else.

When a device is suspected to be untrusted, the usage context and choice of device must be addressed. Consuming more codes on the same compromised device will not solve the incident.

## 10. After use, the goal is restoring a sustainable security posture

Using a backup code is a transitional step. Afterward, the user and system need to examine why the primary method was unavailable.

### Primary method only temporarily unavailable

If the phone simply ran out of battery and there is no sign of loss of control, the user can resume using the primary method once it is available. The consumed backup code must still remain unusable.

### Lost device or authentication secret

If a phone containing TOTP was stolen, it may be necessary to rotate the seed and revoke the old binding through an authorized workflow. If a security key or passkey on a device was lost, the affected credential must be managed properly and a new method set up when eligible.

Using a backup code does not automatically perform these steps.

### Existing sessions must be evaluated separately

Revoking an authenticator or consuming a code does not necessarily terminate existing sessions. If the incident involves a lost or suspected-compromised device, policies must be applied to active sessions, refresh tokens, and remembered devices.

Likewise, a limited recovery privilege does not automatically turn into a full session just because the user reached the final page of the UI.

### Maintaining usable fallback options

After recovery, the user should be informed whether they need to replenish codes or issue a new set. When very few codes remain, the service can remind them to prepare replacements within a verified context.

Do not display the entire remaining code set in an uncontrolled location merely for convenience when counting them.

A notification that a backup code was just used or that the code set was replaced can help detect abuse. The notification must not contain the code itself and should be sent via a channel appropriate to the situation.

## 11. Reissuing a code set differs from viewing or reusing old codes

In a design that stores codes using a one-way representation, the server verifies submitted values without keeping plaintext to read back later. If the user loses their saved copy, a new set may need to be issued after meeting security requirements, rather than attempting to recover old values from a hash.

The policy for issuing a new set must clearly state the impact:

| Operation | Question that must be answered |
| --- | --- |
| Issuing a new set | Are all remaining unused old codes invalidated? |
| Replenishing a single replacement code | Which codes remain valid, and how can the user tell them apart? |
| Revocation due to secret exposure | Are all codes in the affected set invalidated? |
| Losing access before saving the new set | Is there an already-controlled continuation path? |

An easy-to-understand policy is issuing a new set and revoking the old set. If this approach is chosen, the state transition must be consistent and the user must know that old printed copies are no longer valid.

Do not simply add new codes and leave old sets active indefinitely by accident. Conversely, do not destroy the active set before the design addresses the risk of the user abandoning the reissuance flow midway.

The permission to issue new codes is itself sensitive. Someone who hijacks a session should not automatically be able to generate a code set for themselves without passing checks appropriate for the action.

Products may have different display, re-download, and storage policies. What matters is evaluating plaintext protection, access control, and validity lifecycle, rather than assuming every feature named "recovery codes" behaves identically.

## 12. End-to-end scenario

Lan enabled MFA, stored her backup codes in an independently accessible place, and later lost her phone. She still remembers her password.

In an illustrative policy:

1. Lan goes to the official site and completes the password step.
2. Lan chooses to use a backup code.
3. The system accepts an unused code, consumes it, and completes the permitted step.
4. Because her phone is lost, Lan goes through the workflow to replace her authenticator or register an appropriate new method.
5. The system handles the affected credentials and sessions according to the situation.
6. Lan prepares her fallback option again and stores the new copy according to the new policy.

If Lan also forgot her password, step 1 cannot be treated as completed. The backup code may then serve as one piece of proof in a different recovery flow; the system must decide what else is required.

If Lan never saved her codes, no safe operation turns a public username into a previously issued code set. She must use another still-valid method or a designed support workflow.

If Lan suspects her code set was photographed, the priority is addressing the exposure risk. Using one code and leaving the remaining codes active without a risk assessment can leave an access path open for someone else.

**The purpose of backup codes is to help a prepared user overcome a failure of their primary authentication method within designed privilege boundaries.** To achieve that purpose, codes must stay secret, remain retrievable when needed, be accepted only once, and lead to an appropriate recovery step.
