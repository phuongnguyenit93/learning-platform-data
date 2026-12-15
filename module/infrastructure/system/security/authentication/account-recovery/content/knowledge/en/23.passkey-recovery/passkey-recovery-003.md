# Roaming Authenticator Recovery — Restoring Access When a Portable Authenticator Is Lost

## 1. Objectives and Scope

In the **Passkey Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, a roaming authenticator is an authentication means capable of connecting to multiple client devices. A common example is a FIDO2 security key used over USB or NFC. Losing this key can prevent users from signing in even when they still remember their password, still have their computer, and have not lost their email account.

This lesson focuses on **roaming authenticator recovery**: maintaining or regaining access when a portable authenticator is no longer usable, while limiting the ability of someone who finds the key or abuses the support workflow to take over the account.

Objectives include:

- Distinguishing authenticator loss from connection errors or client loss.
- Understanding the role of pre-registered backup keys.
- Designing a recovery branch when no usable key remains.
- Registering and verifying replacement authenticators under explicitly granted authority.
- Revoking credentials of the lost key, handling sessions, and avoiding unintended restoration of old privileges.

The states, APIs, options, and timeouts below are illustrative designs. They must be tailored to the protocol, account type, and assurance level of the product, and do not by themselves establish a specific AAL level.

## 2. What Is a Roaming Authenticator?

### 2.1. Authenticator and Client Are Two Distinct Components

In a WebAuthn authentication ceremony:

- **Relying Party (RP)** is the service that needs to authenticate the user.
- **Client** is typically the browser and operating system on a computer or phone.
- **Authenticator** creates or uses a credential to perform cryptographic proof.

A roaming authenticator can connect to a client over a transport supported by both sides. A user can bring the same security key to another computer to sign in, provided the credential is registered for that exact service and authentication conditions are met.

WebAuthn separates characteristics such as attachment modality, user verification capability, and discoverable credential support. Therefore, the label “roaming” or the `cross-platform` option does not by itself state that the key supports passwordless sign-in or user verification. [W3C WebAuthn, Authenticator Types](https://www.w3.org/TR/webauthn-3/)

### 2.2. Not All Roaming Keys Play the Same Role

| Case | Role of the key | Remaining conditions to satisfy |
| --- | --- | --- |
| Key used only as a second factor | Proves possession of credential after another authentication step | For example, password and corresponding MFA policy |
| Key holding a passkey with user verification | Can participate in passkey sign-in | Verifier must check actual requirements |
| Multi-protocol key | May hold FIDO, OTP, certificates, or other functions | Each application has its own lifecycle and workflow |
| Phone acting as authenticator for another client | Can authenticate via supported cross-device flow | Credential must already be established; not granted authority by QR alone |

Touching a button on a key may only indicate **user presence**, i.e., a physical presence action. It is not automatically equivalent to **user verification**, such as protocol-level verification via PIN or biometrics.

Therefore, never declare “having a roaming key satisfies all factors” or automatically drop the password on an account where the key was registered as a second factor.

### 2.3. Distinguishing from Synced Passkeys

A security key may hold credentials bound to the authenticator without providing an export or sync mechanism for those keys. When the authenticator is lost, the service has no private key to download again for the user.

Synced passkeys have recovery mechanisms through their own managed ecosystem. A copy restored from a passkey provider is not automatically a new credential.

Do not assume that every `cross-platform` means is non-synced, or that every passkey can be retrieved from the cloud. The actual credential type and policy must be known.

## 3. Triaging the Incident Before Opening a Recovery Branch

### 3.1. Lost Client, Roaming Key Still Available

The user loses their phone or computer but still holds the registered security key. They can use that key on a trusted, compatible client.

This can be a normal authentication using the existing credential, without needing to reset the key or reissue a private key. If sufficient policy-compliant means remain, prioritize authenticating through established mechanisms.

However, the lost client might still hold sessions, email, or other passkeys. The roaming key still working does not automatically handle privileges residing on the lost client.

### 3.2. Key Still Available, Unable to Connect

Possible causes include:

- Incompatible USB port, adapter, or reader.
- Current client does not support the required transport.
- NFC is not ready or key placement is incorrect.
- Browser, operating system, or organizational policy blocks the operation.
- The user is selecting the wrong method in the UI.
- The credential belongs to a different RP or another account.
- The key does not support the current ceremony's requirements.

A timeout or cancelled operation does not prove the private key was lost or an attack occurred. The UI should assist retrying a suitable connection on a trusted client before directing the user into account recovery.

Do not automatically delete bindings or downgrade authentication policy merely because a connection attempt failed.

### 3.3. Forgotten PIN or Blocked Key

An authenticator PIN is not the RP account password. The service does not know the PIN and should not ask users to enter their PIN into a support form for verification.

Distinguish changing a PIN while the current PIN is still known, handling temporary lockouts, and resetting the FIDO application per device documentation. Do not repeatedly guess the PIN to “try until it works.”

For example, Yubico documentation states that resetting the FIDO2 application deletes associated credentials and returns the application to a state without a PIN. This is an action that can destroy usability of old credentials, not merely changing a PIN for one website. [Yubico, FIDO2 Reset](https://docs.yubico.com/yesdk/users-manual/application-fido2/fido2-reset.html)

Exact procedures depend on the device. This lesson does not perform resets and does not treat a reset as the default step when a user fails to sign in.

### 3.4. Lost or Stolen Key

If a key is genuinely lost, the user needs to address credentials that someone else might use. Do not assume a key is always safe merely because it has a PIN: protection depends on credential type, authentication requirements, and incident conditions.

NIST SP 800-63B-4 requires timely handling of lost, stolen, or suspected-compromised authenticators through appropriate suspension or revocation measures. Responding to a substantiated loss report should not wait until replacement key enrollment finishes. [NIST SP 800-63B-4, Section 4.3](https://pages.nist.gov/800-63-4/sp800-63b.html#loss-theft-damage-and-compromise)

Loss reports must also be authenticated through an appropriate workflow. An outsider who merely knows a username must not be authorized to revoke all of a victim's credentials.

### 3.5. No Policy-Compliant Method Remains

If no primary key, backup key, other passkey, or evidence matching a supported branch remains, the user must go through a dedicated account recovery workflow.

There is no basis to promise that support can always recover every account. Some accounts with high protection policies may not support an access recovery path if all established means are lost.

## 4. Backup Keys Must Be Registered Before an Incident

### 4.1. Owning Two Physical Keys Does Not Mean Having Two Access Means

A backup key that has not been registered with an RP does not know how to authenticate to the account at that RP.

Example:

```text
Account A at RP R:
    C1 -> physical key K1
    C2 -> physical key K2

C1 and C2 are two separate credentials.
K2 is not a private key copy of K1.
```

If a user merely buys K2 and stores it away without registering it, K2 does not automatically become a recovery method when K1 is lost. They still need authorization to register K2 through an accepted mechanism.

FIDO Alliance describes a security key as a means that can be used for recovery when a user loses access to devices holding other passkeys. In product design, that capability must be realized by registering the credential and granting appropriate authority beforehand. [FIDO Alliance, Passkeys](https://fidoalliance.org/passkeys/)

### 4.2. Independent Registration at Each RP

A key can be used across many services, but the binding at each RP is separate. Adding K2 at service X does not automatically add K2 at service Y.

Similarly, registering the same key for two accounts within the same service typically creates separate credentials per account. Never transfer a credential belonging to A over to B merely because the user is holding the same physical device.

### 4.3. Verifying Backups with an Actual Authentication

After registration, test the backup key with an actual authentication under controlled conditions:

1. Ensure the primary means or a valid access path still remains.
2. Select the right account and RP.
3. Test the backup key's credential.
4. Verify server-side that the authentication satisfies policy.
5. Record that the backup means has been tested.

Do not delete the primary key just to test the backup key. A “registration succeeded” record does not resolve all compatibility issues or future usability concerns.

### 4.4. Independence in Physical Storage as Well

Two keys on the same keyring, in the same bag, or in the same safe can be lost in a single event. Recovery codes kept in the same bag as the primary key share the same physical risk.

Credential independence and storage-condition independence are two different dimensions. Policy should guide storing and testing backup means without requiring users to disclose sensitive storage locations to the service.

## 5. Selecting the Appropriate Handling Branch

| Remaining means | Usable branch | Conditions that must not be skipped |
| --- | --- | --- |
| Primary key still usable, only client changed | Normal sign-in | Trusted client, authentication requirements still met |
| Registered backup key | Re-authenticate then manage lost credential | Backup key must fulfill its granted role |
| Another established passkey | Authenticate per account policy | Do not assume all passkeys achieve the same assurance level |
| Valid recovery code or recovery contact | Corresponding recovery branch | Correct combination, validity window, scope, and anti-replay |
| Only an active session remains | May be used to continue permitted steps | A session is not sufficient on its own to add a key or remove MFA |
| Only a newly self-entered email or number is verified | Proves access to the new channel only | Does not prove authority over the account |
| No supported evidence | Review or conclude per policy | Do not lower standards because the user has a plausible story |

For a key providing only a second factor, authenticating with that key may still require a password step. For a passkey with appropriate user verification, the authentication branch may differ. Decisions must rely on verifier results and policy, not the key's form factor or commercial brand label.

If the recovery process sets overly weak conditions, the system can be compromised through recovery even though WebAuthn resists phishing well on the sign-in path. This is an authorization risk in the recovery flow, not evidence that the WebAuthn protocol is broken.

## 6. Invariants to Uphold

1. **An unregistered new key does not automatically have authority over the account.**
2. **Never request private keys, PINs, or raw recovery codes through support staff.**
3. **Credentials are managed within the exact RP and account-owner scope.**
4. **Key name, form factor, transport, or model do not replace cryptographic verification.**
5. **Loss-reporting authority and add-credential authority are verified separately.**
6. **Suspended or revoked credentials must not approve new out-of-policy changes.**
7. **A replacement key only becomes active after verification and commit.**
8. **Each challenge belongs to the exact case, account, purpose, and version.**
9. **Cancelling enrollment does not automatically re-enable a credential reported lost and processed.**
10. **Revocation at one RP must not be described as resetting the entire physical key.**
11. **Credential revocation does not automatically terminate already issued sessions.**
12. **Finding a lost key does not automatically restore privileges of a revoked credential.**

These invariants must apply to user APIs, support tools, and administrative tasks alike.

## 7. Designing the Recovery Case

### 7.1. Do Not Use a Single Generic “Lost Device” Flag

An account can have multiple credentials across multiple authenticators. The case record should explicitly capture:

```text
recovery_case_id
account_id
rp_scope
reported_problem
affected_credential_refs
remaining_authentication_evidence
allowed_actions
candidate_revision
expected_security_version
policy_version
expires_at
status
```

`reported_problem` can distinguish connection failure, forgotten PIN, lost key, or suspected compromise. However, the user's statement is an input for evaluation, not self-granting authority.

`affected_credential_refs` are determined from server data and verified scope. Do not allow the client to send an arbitrary list of IDs and revoke all of them without validation.

### 7.2. Credential Records

Data that may be required:

| Field | Meaning |
| --- | --- |
| Credential ID | Protocol-scoped credential identifier |
| Account ID and RP scope | Subject and acceptance domain |
| Public key and algorithm | Protocol verification data |
| Status and version | Current authority and stale-decision prevention |
| Registration date, last used | Operational context |
| Required or verified UV outcome | Information needed for policy |
| Transport hints | Assist selecting connection method |
| Verified metadata if any | Support authenticator policy |
| User-defined label | Recognition aid, not evidence |

AAGUID primarily helps identify authenticator type or model within a metadata ecosystem; it must not be used as a unique serial number of an individual or a single key. Two authenticators of the same model can share the same AAGUID.

Without reliable device linkage, the server cannot know which credentials across different accounts reside on the same physical key. Revocation must rely on actual data and authority, not bulk-deleting by scanning models.

### 7.3. Main Lifecycle

```mermaid
stateDiagram-v2
    [*] --> TRIAGE
    TRIAGE --> NORMAL_AUTHENTICATION: Key still usable
    TRIAGE --> AUTHORITY_CHECK: Lost or no longer usable
    NORMAL_AUTHENTICATION --> MANAGE_CREDENTIALS: Authentication meets criteria
    AUTHORITY_CHECK --> LIMITED_RECOVERY: Meets recovery branch
    LIMITED_RECOVERY --> ENROLLMENT_PENDING
    ENROLLMENT_PENDING --> CANDIDATE_PROVED
    CANDIDATE_PROVED --> READY_TO_COMMIT
    READY_TO_COMMIT --> COMPLETED
    MANAGE_CREDENTIALS --> COMPLETED
    COMPLETED --> [*]
```

Incomplete cases may also be held for review, rejected, cancelled, or expired. Disabling a lost credential is a separate decision and must not be automatically reversed based on enrollment status.

## 8. Flow When a Registered Backup Key Remains

### Step 1: Use a Suitable and Trusted Client

The user opens the right service on a client supporting the backup key's transport. Do not direct them to a stranger-sent page to enter a PIN or “sync the key.”

If the client only supports NFC while the key only supports USB, a compatible connection means or another existing authentication branch is needed. Do not lower user verification requirements to compensate for incompatibility.

### Step 2: Authenticate with the Backup Credential

The server generates an authentication challenge and verifies the response per WebAuthn. The business branch must know which credential produced the evidence, which account it belongs to, and whether it is still allowed.

A valid assertion for credential C2 does not mean C1 is still safe. It only helps verify authority according to C2's role and policy.

### Step 3: Confirm Lost Key Scope

The UI displays helpful information such as the user-defined label, registration date, and last-used time. Avoid guaranteeing that the label definitively identifies a physical device.

The user selects the credential to handle within the granted scope. If they cannot identify it, a support branch or broader policy-based control may be necessary.

### Step 4: Suspend or Revoke the Lost Credential

Execute according to an authorized decision, increment the version, and block across all authentication paths. Do not merely remove the row from the UI.

If the lost key holds credentials at multiple RPs, the user must handle each relevant service separately. One RP has no authority to revoke credentials at other RPs.

### Step 5: Re-Establish Redundancy

After handling the lost key, the user may have only one remaining authenticator. Registering a replacement and testing it restores redundancy.

Adding a new key remains a sensitive action. Re-authentication or transaction-bound approval may be required even if the user just signed in.

```mermaid
sequenceDiagram
    participant U as User
    participant B as Backup key
    participant R as RP
    participant D as Credential store
    U->>R: Choose authentication with registered key
    R-->>U: Challenge
    U->>B: Perform authentication
    B-->>U: Assertion
    U->>R: Submit assertion
    R->>D: Verify C2, status, and policy
    U->>R: Report C1 lost, approve authorized handling
    R->>D: Suspend or revoke C1
    U->>R: Request to register C3 as backup replacement
    Note over U,R: C3 works only after registration, verification, and commit
```

## 9. Flow When No Usable Key Remains

### 9.1. Issuing Limited Recovery Capability

After passing an accepted recovery branch, the user receives limited capability, such as:

```json
{
  "caseId": "rr_opaque",
  "accountId": "acc_42",
  "allowedActions": [
    "ENROLL_REPLACEMENT_AUTHENTICATOR",
    "REVOKE_APPROVED_LOST_CREDENTIALS"
  ],
  "affectedCredentialRefs": ["credential_1"],
  "policyVersion": "roaming-recovery-v3",
  "expiresAt": "2026-11-23T06:15:00Z"
}
```

This is server-generated data. It is not a request allowing the client to choose its own privileges.

Recovery capability should not permit reading all account data, transferring assets, changing email, changing phone numbers, or deleting other factors outside the approved scope.

### 9.2. Evidence Must Not Form a Trust Loop

Dangerous branch:

```text
Requester enters a new email themselves
    -> receives code at the new email
    -> allowed to register their key to the victim's account
```

A code at a new channel only proves access to the new channel. A new key only proves ability to use the new key. Neither establishes a link to the old account.

The recovery branch must rely on policy-accepted evidence and combinations. Required assurance depends on the account and how identity was originally established.

### 9.3. Do Not Force the Lost Key to Participate in Approval

If the workflow always requires a signature from the lost C1 to register C3, the user cannot complete it. An independent recovery branch designed beforehand is needed.

Conversely, do not allow a session originating from C1 after its suspension time to self-approve C3. Credential status and related session privileges must be evaluated under incident policy.

### 9.4. Waiting Periods and Support

Waiting periods or reviewers may be needed for high-risk accounts. Waiting periods do not automatically turn insufficient evidence into sufficient evidence. Reviewers must not use key photos, order numbers, or serial numbers as sole evidence of account authority.

A new device with valid attestation also does not prove the holder is the account owner. Attestation informs authenticator conclusions under a trust model; it does not grant recovery authority.

## 10. Registering a Replacement Authenticator

### 10.1. Choosing the Right Policy

If a product intends to register a passkey on a roaming key, illustrative partial options could be:

```json
{
  "authenticatorSelection": {
    "authenticatorAttachment": "cross-platform",
    "residentKey": "required",
    "userVerification": "required"
  },
  "attestation": "none"
}
```

These are partial options only, not a complete WebAuthn request. The server still needs to generate RP, user handle, challenge, accepted algorithms, and appropriate fields.

In this example:

- The product requires a credential capable of acting as a passkey with user verification.
- Keys failing to meet requirements must be replaced with a compliant authenticator or routed through an approved branch.
- Do not silently change `required` to `discouraged` just to let enrollment finish.
- The `cross-platform` option guides attachment selection, not certification that the private key is non-exportable.
- `attestation: none` in the example provides no basis to assert hardware model or satisfy a policy accepting only attested devices.

If the product supports keys as a second factor, options and flows may differ. Do not label every credential created on a roaming key as the same passkey type with identical capabilities.

### 10.2. New Key Must Be Bound Through Valid Authority

The server verifies the registration response using a protocol-compliant verifier and binds it to:

```text
account_id
rp_scope
recovery_case_id
purpose = REGISTER_REPLACEMENT_ROAMING_CREDENTIAL
candidate_revision
challenge_id
expires_at
```

The purpose above is server-side business state; do not alter standard WebAuthn values such as the ceremony type in client data.

A credential ID must not overwrite another account's binding or revive a revoked credential via a side door. Server data and appropriately scoped unique constraints must enforce this.

### 10.3. Transports Are Connection Hints

Collected transports can help the client locate the authenticator on subsequent uses. However:

- Do not use transports as proof of identity or authority.
- Do not infer that credentials of two accounts belong to the same person because both use NFC.
- Do not treat a missing transport hint as proof of a fake credential.
- Do not treat a user switching from USB to NFC as creating a new credential.

Options and results must be encoded and decoded according to protocol; JSON over HTTP is not automatically equivalent to the binary structures used by browser APIs.

### 10.4. Verifying Usability of the New Credential

The illustrative design stores the new credential in a pending state and then requires a separate assertion using that exact credential.

The server verifies the ceremony per specification, including challenge, origin, RP ID, signature, and appropriate user verification requirements. Do not trust a frontend flag claiming the user touched the key or entered a PIN. [W3C WebAuthn, Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion)

The activation endpoint may only be used by a recovery context authorized for the candidate. Pending credentials do not participate in the normal sign-in path.

This test step is a design choice to verify usability. It does not replace verifying recovery authority and does not claim every product must split endpoints the same way.

## 11. Commit, Anti-Replay, and Concurrency Handling

### 11.1. State to Re-Verify

The completion decision must bind:

- Exact account and RP scope.
- Valid, active case.
- Exact affected credentials and versions.
- Exact candidate, public key, and revision.
- Authorizing evidence still accepted.
- Matching policy version or rules for handling policy changes.
- No authoritative hold or competing completed case.

Do not check `approved = true` alone.

### 11.2. Illustrative Transaction

```text
BEGIN

Lock account
Lock recovery case and decision
Lock affected credentials in consistent order
Lock candidate and candidate proof

Verify:
    caller holds matching recovery capability
    decision matches action, scope, account, and case
    case/decision/proof have not expired
    candidate revision and public key have not changed
    candidate has successful usability proof per policy
    evidence and security state remain valid
    old credentials match ID, version, and handled scope
    new credential does not conflict with another binding

Activate new credential
Revoke old credentials in decision
Increment security/session version per granted scope
Consume decision and close case
Revoke unused challenges and recovery capability
Write audit and outbox

COMMIT
```

Disabling the lost credential may already have occurred prior to this transaction. If enrollment fails, do not automatically roll back an executed loss-report decision.

### 11.3. Consuming Single-Use Tokens

Registration challenges, activation challenges, and recovery tokens serve different roles. Each type requires corresponding lifetimes, scopes, and anti-replay state.

If a recovery code is used as evidence, consume the code and record the verification outcome in an operation with atomic guarantees. Do not require re-entering the already-consumed code at commit; use the recorded outcome for that exact case if still valid.

Two requests presenting the same code or two cases replacing the same credential must not produce two unintended independent authorities. Row locking, optimistic locking, and data constraints must be applied appropriately.

### 11.4. Retries After Lost Responses

If the server committed but the client lost the response, retries should return the stored state or result by an appropriately scoped idempotency key.

Do not create an extra credential, generate a new decision, or re-enable the old key merely because the user clicked retry.

If the application has not yet issued a new session after commit, the user can sign in with the activated credential via the normal flow. There is no need to recover the lost credential to work around a response error.

## 12. RP Revocation Differs from Resetting a Physical Key

### 12.1. Revoking a Credential

Revocation at the RP means the credential binding is no longer accepted at that RP. The private key may still remain on the authenticator if the device has not been reset or deleted.

A valid signature from a revoked credential must still be rejected. Cryptographic verification does not replace binding-state checks.

### 12.2. Resetting an Authenticator

A reset is an operation on the authenticator or a device application per manufacturer documentation. It may affect credentials for many websites, not only the account being recovered.

Therefore, when a user still has the key but forgot the PIN:

1. Identify the exact key type and problem.
2. Check alternative access paths for important accounts.
3. Understand the scope of data that will be lost per device documentation.
4. Perform the reset only within an appropriate procedure.
5. Re-register credentials for the RPs needed.

This lesson does not provide a universal reset command because devices and applications behave differently. A service also cannot remotely reset a lost key merely by deleting its public key.

### 12.3. Recovered Keys

If a credential was revoked, plugging the key back in does not automatically restore privileges. The user may need to register a new credential through an authorized path, if the product allows it.

If the state was only temporary suspension, restoration must go through a separate branch with appropriate checks. Do not flip to active simply because a valid assertion unexpectedly arrives.

For a key that was out of the user's control for a period of time, whether to continue using the device depends on risk policy and authenticator type; finding it does not automatically mean the incident is over.

## 13. Sessions and Derived Privileges

### 13.1. A Lost Key Does Not Necessarily Hold Client Sessions

A roaming key typically performs authentication, while sessions reside in browsers or applications. If only an isolated physical key is lost, one cannot automatically conclude all client sessions were stolen.

Conversely, if a bag containing both the key and a signed-in laptop is lost, the incident scope is wider. The system must address client sessions and secrets, not only the key's credential.

### 13.2. Revocation Based on Evidence and Policy

Scopes to consider:

| Subject | What to verify |
| --- | --- |
| Sessions created by the lost credential | Whether revocation or re-authentication is required per policy |
| Sessions on a lost client | To what extent they can be identified and revoked |
| Refresh tokens | Whether truly invalidated or merely hidden from device display |
| Recovery session | Holds only limited authority and must terminate after use |
| Other password-reset or enrollment tokens | Whether unintended access paths remain open |
| Notification channels | Whether still trustworthy if a client holding email was also lost |

There is no need to sign out the entire account automatically on an unverified loss report. A substantiated incident decision may require broader scope.

### 13.3. Revocation Effectiveness in Distributed Systems

Caches of public keys or credential states must receive the change. Events should carry credential ID, version, and effective timestamp; consumers must process idempotently and prevent stale events from restoring privileges.

For access tokens verified offline, revoking a credential does not immediately expire already-issued tokens. Appropriate session version, revocation, introspection, or lifetime mechanisms are required.

If propagation delay is not eliminated, documentation and UI must accurately reflect limits. Never claim all privileges on a lost device vanished simply because one credential row changed status.

## 14. Abuse Prevention, Privacy, and Support

### 14.1. Attacks Through the Recovery Branch

| Risk | Required control |
| --- | --- |
| Outsider reports loss to lock out victim | Verify loss-reporting authority, rate limits, and impact scope |
| Stolen session registers attacker's key | Re-authentication or appropriate recovery evidence |
| Support trusts key photo or serial number | Verify account authority evidence per policy |
| Presenting a new attested key to claim an account | Separate authenticator properties from recovery authority |
| Replaying registration or activation results | Single-use challenge bound to case and candidate revision |
| Using a revoked key to approve a new key | Check current state on all authentication paths |
| Downgrading UV or skipping MFA to bypass compatibility error | Use approved branches; do not silently alter policy |
| Creating unlimited cases or challenges | Rate limits by account, case, source, and cost |
| Using another session's link or QR | Scoped, time-limited capability with explicit approval check |
| Stale case completes after a security change | Check version and re-evaluate |

IP, location, User-Agent, and key model can serve as risk signals. They do not replace authority evidence. Moving to another computer is normal behavior for a roaming authenticator and is not by itself a sign of fraud.

### 14.2. Data That Must Not Be Requested or Exposed

Do not request:

- Private keys or secret backups from the key.
- Authenticator PINs via chat, email, or phone support.
- Raw recovery codes for staff to paste into tickets.
- Listing all accounts using a key in a public API.
- Photos or personal data that do not resolve missing conclusions.

Before the caller is authorized, do not expose full credential lists, device names, or sensitive account metadata from a username alone.

### 14.3. Logs and Operational Authority

Illustrative events:

```text
ROAMING_AUTHENTICATOR_ISSUE_REPORTED
ROAMING_CREDENTIAL_SUSPENDED
BACKUP_AUTHENTICATOR_VERIFIED
ROAMING_RECOVERY_AUTHORIZED
REPLACEMENT_CREDENTIAL_REGISTERED
REPLACEMENT_CREDENTIAL_PROVED
ROAMING_CREDENTIAL_REVOKED
ROAMING_RECOVERY_COMPLETED
RELATED_SESSIONS_REVOKED
```

Record case ID, credential ref, verifier or reviewer, policy version, before/after versions, and reason codes according to access controls. Never log PINs, session cookies, or recovery tokens.

Reviewers must clearly see which actions are permitted and which evidence is missing. If exceptions exist, use an authorized and audited branch; do not provide an unconditional force-approve button.

Two people looking at the same photo of a key do not constitute two independent pieces of identity evidence. Dual control primarily reduces privilege abuse and process bypassing; it does not turn weak data into strong data.

## 15. End-to-End Examples

### 15.1. Backup Key Remains

Minh registered K1 and K2 at service R. Each key has its own credential; K2 is stored separately from K1.

1. Minh loses K1, while K2 remains.
2. Minh uses K2 on a trusted client, meeting all authentication requirements.
3. The server records evidence from credential C2.
4. Minh selects C1 corresponding to the lost key and approves authorized handling.
5. The server suspends or revokes C1 and inspects related sessions per policy.
6. Minh registers K3 to restore redundancy.
7. The server verifies registration, tests C3 authentication, and activates only after commit.
8. C2 remains an accepted independent credential.

K3 does not receive K1's private key. Minh never needs to give K2's PIN to the service.

### 15.2. New Key Purchased, Not Yet Registered

Lan loses the only key and buys a new key of the same model.

Having the same form factor or AAGUID does not let Lan sign in. Lan must use a supported recovery method to obtain authority to register a new credential. If insufficient evidence remains, the account may not be recoverable yet.

This explains why registering backup authenticators before an incident is more valuable than merely keeping an unconfigured spare device.

### 15.3. Not an Authenticator Loss

Ha switches to a phone without a compatible USB port and thinks the key is broken. After using a compatible client or a transport supported by the key, the old credential authenticates normally.

There is no reason to automatically delete credentials or reset the authenticator in this case. If the old phone was lost, sessions on the old phone still need separate handling.

### 15.4. Reset Due to Forgotten PIN

Phuc still has the key but cannot use it due to a PIN issue. If a reset per device documentation is necessary, Phuc must understand that associated credentials may lose usability and require re-registration.

Setting a new PIN after a reset does not make old server-side public keys automatically accept a new private key. Old bindings must be handled and new credentials registered through proper authority.

## 16. Scenarios to Verify During Implementation

| Scenario | Expected outcome |
| --- | --- |
| Lost client, registered key still available | Can use a compatible client through the normal authentication flow |
| USB error or timeout | Do not automatically revoke credential or lower authentication requirements |
| Key only supports second-factor role | Do not automatically treat as a passkey meeting all conditions |
| Key touched, but UV not satisfied when required by policy | Do not accept as user verification |
| Registered backup key satisfying requirements | Can grant management authority per policy |
| New key of same model, unregistered | Do not grant account authority |
| Another account's credential produces a valid assertion | Do not bind to the target account |
| Old session attempts to delete MFA or add key | Still check sensitive action requirements; do not trust a lone session |
| Only newly self-entered email verified | Insufficient authority to recover the old account |
| Registration result replayed | Do not create candidate or binding a second time |
| Untested candidate | Does not appear in the normal login path |
| Candidate changes after approval | Proof and decision for wrong revision are invalidated |
| Two cases simultaneously handle lost credential | Detect version change and re-evaluate |
| Enrollment fails after C1 was suspended | C1 does not automatically reactivate |
| Revoked credential still produces valid signature | Rejected due to binding state |
| Key found after revocation | Authority is not automatically restored |
| Physical key reset | Do not treat as merely changing a PIN at one website |
| Revocation at RP R | Do not claim credentials were deleted across all RPs |
| Old access token still unexpired | Apply the architecture's revocation mechanism or stated limits |
| Commit response lost | Retry returns stored result; do not register credential another time |
| Stale event arrives after revocation | Do not restore active status |
| Reviewer encounters insufficient evidence | Do not grant authority simply because user describes urgency |
| Logs and tickets inspected | Contain no PINs, private keys, or sensitive tokens |
| Mandatory verification service down | Keep insufficient or waiting status; do not silently skip checks |

Roaming authenticator recovery succeeds when the user has an accepted means to authenticate, the lost credential has been handled within the proper scope, and post-incident privileges are controlled. Carrying a key to another client maintains access; account recovery authority must still originate from clearly established evidence and decisions.
