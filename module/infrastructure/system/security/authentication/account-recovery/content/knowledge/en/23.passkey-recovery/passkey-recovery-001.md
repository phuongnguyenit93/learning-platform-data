# Passkey Loss Scenarios

## 1. Losing a Device Does Not Always Mean Losing Every Passkey

In the **Passkey Recovery** chapter, **Passkey loss scenarios** refer to identifying the situations in which a user can no longer use a registered passkey, and then selecting the appropriate handling path. The same message “I lost my passkey” may mean losing a phone, losing a security key, being unable to open a passkey manager, forgetting how to unlock locally, or simply that the browser has not displayed the credential yet.

Within the scope of `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY`, this classification helps protect users who lose their password, MFA, passkey, or authentication device without creating an easily hijacked recovery path. Decisions must consider account evidence, compromise risk, recovery code authority, and active sessions.

For example, Ha and Dung both lose their phones:

- Ha can still use a synced passkey on a secure computer. If the service still accepts that credential and authentication requirements are met, Ha can sign in using the usable passkey.
- Dung only has one passkey bound to the lost phone and has no remaining sign-in method that satisfies policy. Dung needs an account recovery path designed for method loss.

The two users experience the same hardware incident but are in different authentication states. Neither should be forced through a single “reset passkey via email” button, nor should it be promised that buying a new device will automatically recover every passkey.

The goal of this lesson is to determine **which capability is lost, what evidence remains, and which privileges may already be held by someone else**. The flows and examples below are reference designs, not a guarantee of a specific provider's recovery capabilities.

## 2. Three Layers to Distinguish Before Assessing Loss

### 2.1. Service-Side Credential Records and Authenticator-Managed Keys

A passkey uses a cryptographic key pair for authentication. The service, or relying party (RP), stores the credential record and public key; the authenticator or credential management system retains the ability to use the private key.

`credential_id` helps the RP identify the credential bound to the account. It is not the private key and does not by itself prove sign-in authority. Renaming a passkey, knowing the account email, or sending the credential ID back to the user does not recreate the ability to sign with a lost private key.

In the standard passkey model, an RP cannot derive a private key from a public key to “resend the passkey.” A recovery flow at the service typically grants authority to bind a **new credential** after verifying the account, rather than retrieving an old private key from the RP's database.

### 2.2. Device-Bound Passkeys and Synced Passkeys

FIDO distinguishes passkeys bound to a single device from passkeys synced through a provider. This difference determines how losing one device can affect the ability to use a credential. [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/).

| Type | When one device is lost | Additional checks needed |
|---|---|---|
| Device-bound passkey | The ability to use the credential may be lost with that device | Are there other registered credentials or a recovery path? |
| Synced passkey | The credential may still be usable on another device or recoverable via the provider | Does the user still have access to the sync system and meet recovery conditions? |
| Undetermined | Not enough basis to choose a handling path from the device name alone | Is there verified data and a valid sign-in to cross-check? |

An account may have multiple passkeys registered of different types. The entire account should not be tagged with a single label such as “synced-passkey account.”

### 2.3. Passkey Provider and Account at the RP

A passkey provider may manage syncing, vault unlocking, or restoring credential usability. The RP decides which credentials are accepted for its own account.

```mermaid
flowchart LR
    U[User] --> D[Device or authenticator]
    D --> K[Ability to use private key]
    S[Sync provider if any] --> K
    K --> A[Authentication response to RP]
    A --> R[RP verifies credential and account]
    R --> P[Access according to policy]
```

Regaining access to a provider account does not automatically grant access at every RP. The RP must still receive and verify a valid response from an allowed credential. Conversely, recovering an account at one RP does not automatically unlock the provider's passkey vault.

## 3. Distinguishing Three Types of Handling Actions

### 3.1. Reusing an Accessible Credential

If the user can still use an accepted passkey, including via another device or after sync recovery, this can still be a sign-in using an existing credential.

The system must not skip signature and credential status verification simply because the user claims to have recovered their vault. A credential already revoked by the RP must not automatically be accepted again when a copy appears on a new machine.

### 3.2. Adding or Replacing a Credential After Sufficiently Authorized Authentication

If the user still has a registered method that meets the requirements for passkey management actions, they can re-authenticate and then bind a new credential. It is not always necessary to go through the full all-methods-lost recovery path.

However, “still signed in” and “authorized to add a passkey” are two different conclusions. An old session, a low-assurance session, or a session showing signs of compromise may require additional evidence.

### 3.3. Account Recovery When Required Authentication Capability Is Lost

NIST describes account recovery as regaining access after losing control of the authenticators required for the desired authentication level; afterward, the user can bind a new authenticator. [NIST — Account recovery](https://pages.nist.gov/800-63-4/sp800-63b.html#account-recovery).

The recovery path requires policy-accepted evidence, such as a combination of recovery codes, a remaining method, a pre-established recovery contact, or identity proofing consistent with the original record. A single code is not inherently sufficient for every account.

Beyond these three action types, there is also **incident response**: blocking privileges currently held by an adversary and reviewing unauthorized changes. A user may need to both sign in or recover access and perform containment; one does not replace the other.

## 4. Gathering Sufficient Context Without Immediately Trusting Claims

### 4.1. Triage Questions

| Information group | What to determine | Data limitations |
|---|---|---|
| Event | Lost, broken, switched device, deleted credential, unable to unlock, or suspected compromise? | User claims guide support; they do not yet grant authority |
| Credential storage location | Which device, security key, or sync provider? | Display names may be user-defined |
| Remaining capabilities | Which devices, passkeys, or methods are still usable? | Must actually authenticate, not merely ask the user yes or no |
| Sync provider | Can the vault or provider recovery path still be opened? | Do not ask for the provider's password or unlock code to be sent to the RP |
| Current session | Which sessions exist, when were they authenticated, and by what method? | Having a session does not prove the device is safe |
| Risk | Was the device stolen, email changed, or did unfamiliar credentials or sessions appear? | Detecting no signals does not guarantee no compromise |
| Recovery evidence | Are there backup codes or pre-established independent evidence? | Do not turn a newly self-entered email or phone number into historical evidence |

Do not ask users to send photos of private keys, recovery codes, authenticator PINs, or passkey vault passwords through support tickets. Secrets must only be presented through verification flows designed for that exact purpose.

### 4.2. BE and BS Are Not a List of Existing Copies

WebAuthn uses backup eligibility (BE) and backup state (BS) to describe a credential's backup capability and backup state. BE does not change after credential creation, whereas BS can change. [W3C WebAuthn — Credential backup state](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup).

Values recorded by the RP can assist triage, but they do not prove that the user can currently open their sync account, still has a safe machine, or still has a usable copy. Nor should a client-reported `backedUp=true` field outside protocol verification results be trusted.

### 4.3. Do Not Use UI Errors to Conclude a Credential Is Lost

A missing passkey picker, a timeout, or a `NotAllowedError` can occur under many circumstances. It does not by itself prove that the private key was deleted or that the account has no passkeys.

If information is insufficient, keep the status undetermined and provide safe diagnostic steps. Do not automatically revoke all credentials after a user dismisses a dialog once.

## 5. Device Lost, but a Suitable Authentication Path Remains

### 5.1. Scenario A: Device Holding a Device-Bound Passkey Is Lost, Another Passkey Remains

Hai loses computer D1, where credential C1 is stored. The account still has C2 on a separately stored security key, and C2 is still permitted by the service.

A possible handling path is:

1. Hai signs in using C2 in accordance with the account's authentication requirements.
2. The system checks passkey management privileges and risk level before allowing a new credential to be added.
3. C1 is suspended or revoked according to the lost-device assessment, along with any related sessions and privileges requiring handling.
4. Hai registers C3 on the new device and verifies that C3 works via a fresh authentication.

This is not copying C1 from the server to the new machine. C3 is a new authentication binding. The label “backup key” only has meaning if the credential on that key is already registered and still usable for the exact account.

Hai should not be forced to use an email reset and delete a safe C2 just because D1 was reported lost. Conversely, if D1 was stolen, C2 still working does not eliminate the need to block D1's privileges.

### 5.2. Scenario B: One Machine Is Lost, a Synced Passkey Still Works on Another Machine

Linh loses phone D1, but passkey C still works on previously synced computer D2. D2 sends a valid assertion and the RP confirms C is still active.

Linh can continue through the normal sign-in path if policy is satisfied. Afterward, the D1 incident must be assessed, sessions reviewed, and credential revocation scope considered.

If C is the same credential synced across both D1 and D2, revoking C at the RP may cause C to stop working on D2 as well. Do not describe that action as “only deleting the copy on D1” when the RP has no mechanism to distinguish individual copies.

If C must be replaced due to compromise risk, prepare an appropriately authorized replacement credential or access path, while not delaying containment of a privilege identified as dangerous just to preserve convenience.

### 5.3. Scenario C: Only an Active Session Remains

Thao cannot use a passkey, but a browser on another machine still has an active sign-in session. This session can help Thao reach the support page or initiate management, but it is not necessarily sufficient to bind a new passkey.

An adversary who stole a cookie could be in a similar state. If the “add passkey” endpoint only requires any session, the adversary could create their own credential and maintain access after the cookie is revoked.

The system needs to evaluate the session's freshness, authentication method, and risk state, and then require additional evidence or an appropriate recovery path. Do not label a “trusted device” as an automatic bypass for all sensitive actions.

## 6. Synced Passkey Cannot Be Recovered for Use

### 6.1. Scenario D: All Devices Lost and Provider Inaccessible

Nam uses a synced passkey, but the phone, computer, and provider account unlock methods are all inaccessible. Nam's email, SMS, and recovery code vault were also on the same lost phone.

Syncing mitigates some forms of device loss, but recoverability still depends on accessing the provider and that system's conditions. FIDO also notes losing access to a provider or moving to an unsupported environment as reasons why alternative paths remain necessary. [FIDO Alliance — Synced passkey deployment, Section 2.2](https://fidoalliance.org/wp-content/uploads/2024/05/Synced-Passkey-Deployment_-Emerging-Practices-for-Consumer-Use-Cases_2024-Final.pdf#page=6).

There are two separate branches:

- If Nam recovers the ability to use the credential via the provider, the RP still performs normal authentication and checks that the credential remains accepted.
- If Nam cannot recover it via the provider but has RP account recovery evidence, Nam goes through that path to be authorized to bind a new credential.

The RP does not ask Nam to provide vault unlock codes to RP staff. Nor does it accept an email stating “I recovered my sync account” as substitute evidence for an assertion or prescribed recovery evidence.

### 6.2. Scenario E: Switching Ecosystems or Changing Passkey Managers

Quynh still has the old machine, but switched to a new device that cannot yet use the provider storing the passkey. The fact that C is missing from the new machine's UI does not mean C was destroyed.

If the credential on the old machine still works and the environment supports it, the user can sign in from the other device and then register a new credential with the appropriate provider. FIDO describes cross-device authentication as a way to use a credential on another device to sign in, without requiring the RP to hold private keys. [FIDO Alliance — Cross-device authentication](https://fidoalliance.org/passkeys/).

That flow requires the device holding the credential to still be usable and practical support conditions to be met. Do not give “scan the code with your old phone” as the sole resolution path to someone who just lost that very phone.

Transferring or exporting credentials between providers depends on supported capabilities. Do not promise that every passkey migrates automatically when switching machines, and do not ask users to export private keys to arbitrary files or send them to support.

### 6.3. Scenario F: Suspected Compromise of the Sync Provider

If there is evidence that the sync account was controlled by someone else, the fact that the user just recovered a copy is not enough to conclude the incident is over. Potentially affected credentials and the sessions created from them must be assessed.

If a decision is made to replace credentials, the source and path for the new registration must also be examined. Immediately creating a new passkey into the same environment still controlled by the adversary may preserve the adversary's access path.

The RP's scope is managing credentials and privileges within its own service. Blocking access at the provider, removing devices from the sync vault, and handling other RPs are separate responsibilities that do not automatically complete after a recovery at this RP.

## 7. Credential Still Exists, but Cannot Be Unlocked or Used

### 7.1. Scenario G: Forgotten PIN, Biometrics Unusable, or Authenticator Locked

A user may still hold the device but be unable to complete the local unlock step. The authenticator PIN, vault unlock password, and RP account password may be different secrets.

The RP does not verify account ownership by asking the user to send their PIN or biometric images. The user should be directed to the official device or provider procedure, while offering another registered method if available.

Do not recommend resetting the authenticator or wiping vault data as a first troubleshooting step. Depending on the environment, that action may destroy remaining credentials or affect many other accounts.

If unlocking through supported paths is impossible and no other method meets requirements, the user must be classified as having lost method usability, even though the hardware is still in their hands.

### 7.2. Scenario H: Deleted Credential, Device Reset, or Reinstalled Environment

An RP-side record may still exist while the user has deleted the credential from storage. Conversely, an entry still visible in a passkey manager may reference a credential already revoked by the RP.

The two sides have related lifecycles, but full automatic synchronization across all operations must not be assumed. An entry still appearing does not prove sign-in will succeed; the RP still holding the public key does not recover a private key that is no longer accessible.

The user must authenticate with a remaining valid path or complete recovery to create a new credential. Do not overwrite the public key of an old record with client-submitted data just to make passkey names in the UI match again.

For planned device changes, the sign-in path on the new environment should be tested before wiping the old environment. For suspected compromise, containment decisions must still be prioritized by risk, without waiting for the user to finish every convenience action.

### 7.3. Scenario I: Passkey Not Shown Due to Context or Integration Issues

The user may have selected the wrong account in the manager, used a different browser profile, opened a page outside the proper RP context, or encountered a service configuration bug. Lack of client support can also make an authentication path unusable.

This is why **not found in the UI** must be separated from **no usable credential remains**. Initial support steps can check the official domain, selected account and provider, and environment capabilities according to current documentation.

Do not weaken origin or RP ID checks to “help users get their passkey back.” If multiple accounts simultaneously fail to sign in after a deployment, investigate a service incident instead of telling everyone to delete their credentials and recover their identity.

Public error messages must avoid disclosing which passkeys a specific account has. Detailed diagnostic data should only appear in an authorized user context or appropriate operational tools.

## 8. Loss of Authentication Hardware or Suspected Use by Someone Else

### 8.1. Scenario J: Loss of a Roaming Security Key

A passkey on a device-bound security key may become unusable if that key is lost or broken. Buying a key of the same model does not recreate credentials generated on the old key.

If the user has a backup key, verify whether the backup key already has its own registered credential for that exact account. Two keys with the same product label do not automatically constitute two authentication paths accepted by the RP.

If no other path meets requirements, the user must recover according to policy. In organizations with requirements on authenticator type or managed devices, the replacement credential must also meet the corresponding requirements; support must not waive policy simply because the old key was lost.

### 8.2. Scenario K: Device Stolen or Unlocked Without Authorization

Losing a device does not prove an adversary can use every passkey on it, but safety cannot be concluded merely because the device has a PIN or biometrics. An adversary might know how to unlock it or might hold an already signed-in session that requires no new passkey assertion.

The system must assess separately:

- Which credentials could be used and their revocation scope.
- Which sessions, refresh tokens, MFA remember-me markers, and approval grants remain valid.
- Which email channels, phone numbers, or sync vaults may also have been compromised.
- Whether any new credentials, recovery channels, or grants were recently added without authorization.

Revoking a credential blocks future authentications using that credential under the RP's enforcement mechanism. It does not automatically terminate previously issued sessions, delete downloaded data, or revoke grants at other services.

### 8.3. Scenario L: Credential Deleted or Replaced by Someone Else

A user reports “my passkey disappeared,” but the cause may be that an adversary had a session, deleted the user's credential, and added the adversary's credential. This is a post-suspected-compromise recovery scenario, not merely adding an extra passkey for convenience.

After verifying the account owner, security changes and residual privileges must be reviewed. The recovery path should not rely solely on an email or phone number that was changed during the same sequence of events.

A new passkey successfully registered for the user does not automatically invalidate the adversary's credential. Decisions to remove unauthorized privileges must be executed and recorded separately within the appropriate response plan.

## 9. No Passkey or Sufficiently Trustworthy Alternative Evidence Remains

### 9.1. Scenario M: Loss of All Required Methods

Ngoc loses the only passkey, has no policy-compliant password, has no remaining established recovery channel, and has not retained any recovery codes. The account may never have been bound to a verified real-world identity.

In this situation, the system cannot guarantee account recovery. A new email address, a new phone number, or identity documents submitted for the first time do not by themselves establish a trustworthy link to the subject who previously owned the account.

If an identity proofing or cross-checking workflow appropriate to the model and initial data exists, it can be executed according to policy. If there is insufficient evidence to make a decision, a valid outcome may be that recovery cannot yet be completed or cannot be completed at all.

Do not invent security questions, skip verification, or favor whoever tells a more convincing story to work around missing evidence. The outcome must be explained clearly without disclosing account data to an unverified requester.

### 9.2. Having a Fallback Does Not Mean Waiving All Guarantees

An account that previously did not use a password should not automatically receive a new password set by support staff simply because the passkey is unusable. An email link or SMS code also carries only the authority defined by policy, and does not inherently substitute for all recovery requirements.

OWASP emphasizes that reset or factor-replacement paths can become a way to bypass MFA if weakly designed; appropriate methods must consider the application's context and risk. [OWASP — Resetting MFA](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html#resetting-mfa).

Do not merely rename an email reset flow to “secure passkey recovery” and treat it as having the same phishing resistance as a valid passkey authentication. The actual trustworthiness and privileges granted by the recovery path must be evaluated.

## 10. Decision Diagram for Selecting a Handling Path

### 10.1. Classifying Capability and Risk Independently

```mermaid
flowchart TD
    A[User cannot use passkey] --> B[Gather context and check usage errors]
    B --> C{Policy-compliant method remains?}
    C -->|Yes| D[Authenticate with remaining valid method]
    C -->|Undetermined| E[Check supported device, vault, and environment]
    E --> C
    C -->|No| F{Accepted recovery evidence exists?}
    F -->|Yes| G[Limited recovery then bind new credential]
    F -->|Insufficient| H[Continue verification or do not complete]
    D --> I[Manage and replace credential under current authority]
    B --> R{Suspected privilege compromise?}
    R -->|Yes| S[Contain and review per evidence, in parallel with regaining access]
```

The provider recovery branch may end with a usable credential, returning to the normal authentication path. It is not a client-side outcome that allows skipping RP checks.

The diagram does not require waiting until browser troubleshooting finishes before containing a credential that already has evidence of compromise. Actual sequencing must consider urgency and verified authority.

### 10.2. Server-Side Routing Rules

```text
choosePasskeyLossRoute(verifiedAccountContext, observations):
    assessCompromiseAndStartAuthorizedContainmentIfRequired()

    if a current ceremony satisfies the required authentication policy:
        return AUTHENTICATE_AND_MANAGE_CREDENTIALS

    if observations only indicate unsupported client or incomplete selection:
        return SAFE_DIAGNOSTICS_WITHOUT_RESETTING_CREDENTIALS

    if accepted recovery evidence satisfies this account's recovery policy:
        return LIMITED_RECOVERY_AND_NEW_CREDENTIAL_BINDING

    return MORE_EVIDENCE_OR_NO_RECOVERY
```

`observations` must not grant authority on their own. User-reported fields such as `lostDevice=true`, `synced=true`, or `providerRecovered=true` only help select guidance text; they do not replace a ceremony or evidence set accepted by the server.

## 11. From Recovery to Binding a New Passkey

### 11.1. Using a Limited Recovery Grant

Once sufficient evidence is obtained, the system can issue an internal recovery state or a narrowly scoped grant. For example:

```text
passkey_recovery_grant:
  grant_id
  account_id
  identity_scope
  recovery_transaction_id
  purpose = ENROLL_REPLACEMENT_PASSKEY
  accepted_evidence_reference
  expected_security_version
  expires_at
  consumed_at
```

This grant is not by itself a full session to view all data, transfer funds, arbitrarily change email, or delete all credentials. Permitted actions must match the collected evidence.

If a token is presented through the client, it must have unpredictability, time bounds, an explicit purpose, and replay protection. Knowing a support transaction ID does not equate to holding recovery authority.

### 11.2. Binding the Right Credential to the Right Account

Registering a new passkey requires an authorized account context and server-side verification. OWASP recommends binding registration to the intended account, requiring appropriate authentication before replacing a passkey, and using a maintained WebAuthn library. [OWASP — Secure passkey registration](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#secure-passkey-registration).

Do not take the target account from a newly entered email submitted by the client during the registration step. Nor should you reassign the binding of a credential already belonging to another account to resolve a duplicate error or wrong account selection.

The server must verify challenge, origin, RP ID, response type, and UP/UV conditions according to policy; UP and UV have different meanings. An authenticator supporting UV does not replace the RP requiring and verifying the necessary condition. [W3C WebAuthn — Relying party operations](https://www.w3.org/TR/webauthn-3/#sctn-rp-operations).

### 11.3. Final State Checks and Race-Condition Prevention

When the new credential is written, verify that the grant is still valid, unconsumed, bound to the right account, and matches the right security version. A cancelled request or revoked source authority must not complete simply because the registration challenge has not yet expired.

Consuming recovery authority, binding the new credential, and recording the event must share a consistent boundary. Retrying after a lost response must not create an additional recovery grant or multiple bindings outside policy.

If the user intends to use the new credential for subsequent sign-ins, a fresh assertion can be required to test usability. Successful registration does not automatically prove that every intended browser or device has received a copy.

## 12. Reviewing the Account After Loss or Suspected Compromise

### 12.1. Separating Lost Credentials from Still-Safe Credentials

A single device loss does not always require deleting all passkeys, but credentials determined to be no longer safe must be assessed and handled. Revocation scope must be explicit, especially when a credential has multiple synced copies.

Do not keep a credential identified as compromised merely to spare the user disruption. At the same time, do not delete unrelated safe credentials just because the UI cannot distinguish two machine names.

### 12.2. Reviewing Sessions and Recovery Channels

Sessions and refresh tokens created before the incident have their own lifecycles. Depending on the risk conclusion, revoke affected privileges or broaden handling to the entire account, then inspect email addresses, phone numbers, backup codes, and newly added methods.

Pending recovery proofs or links may also be held by an adversary. They must be invalidated according to the current security state rather than simply waiting for natural expiration in every scenario.

OWASP recommends that when account compromise is suspected, pre-established independent evidence be used, unauthorized changes reviewed, and existing sessions as well as recovery privileges handled. [OWASP — Account recovery after suspected compromise](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html#account-recovery-after-suspected-compromise).

### 12.3. Accurate Event Notifications

Notifications must reflect what actually happened: new credential registered, specific credential revoked, recovery completed, or under review. Do not send a template saying “all devices are now safe” just because a new passkey was created.

Notification channels are chosen according to policy and still-appropriate conditions. Do not include secrets, recovery codes, or links that automatically strip all protections in notifications; someone reading a compromised mailbox should not receive additional account privileges.

## 13. Do Not Treat Multiple Copies as Multiple Independent Backup Paths

### 13.1. Counting Dependencies Instead of Only Counting Devices

Three devices sharing one sync vault may help when one machine breaks, yet they still all depend on access to a single provider account. Email, SMS, recovery codes, and passkeys stored on the same phone can also become unavailable simultaneously.

| Backup configuration | What it can help with | Remaining point of concentration |
|---|---|---|
| One synced credential across two machines | One machine breaks or is lost | Sync vault account and policy |
| Two separate credentials residing on the same machine | Some credential binding errors | Loss or compromise of that same machine |
| Registered security key stored separately | Loss of primary everyday device | Availability and safekeeping of the backup key |
| Recovery codes stored outside the primary device | Loss of device and some access channels | Secret leaked, lost, or insufficient under policy |
| An email only accessible via the same lost passkey | Provides no independent path when the whole chain locks | Dependency loop between email and passkey |

Quantity alone does not create assurance. It is necessary to check whether the paths share the same loss event, can be compromised together, or require the same secret to unlock.

### 13.2. Preparing Before an Incident Occurs

A product can support registering multiple credentials, explain dependency types, provide accepted recovery methods, and let users test backup paths. Every user need not be forced into the same configuration, but they need help understanding the consequences of losing their primary device.

Backup codes must be stored and used through appropriate flows, without asking users to paste them into tickets or analytics stores. If a code is single-use, the system must consume it atomically and handle re-issuance according to policy.

Preventive guidance is not an excuse to shift blame or abandon support once a user has lost their methods. The handling path must still rely on remaining evidence and the system's practical limits.

## 14. UI, Support, and Operational Data

### 14.1. Ask About Capabilities, Not Cryptographic Terminology

Ask “Can you still sign in with a passkey on another device?” or “Can you still open where your passkey is stored?” instead of forcing users to identify BE, BS, or authenticator types themselves.

Support options must reflect realistic capabilities. If the user selects that no devices remain, avoid repeating an instruction requiring the old device without providing a next branch.

Do not ask users to delete credentials, sign out everywhere, or reset their vault before triage, because those actions can destroy still-usable evidence. If emergency revocation is needed due to suspected compromise, explain it and execute it with proper authority.

### 14.2. Do Not Turn Passkey Support Into an Account Enumeration Tool

Public entry points should avoid revealing which passkeys, which providers, or which backup methods a specific user has. A message such as “this email has two synced passkeys” can feed data to an adversary.

Rate-limit recovery requests, code deliveries, and evidence attempts across appropriate dimensions. Do not allow an unverified “I lost my passkey” action to delete credentials or indefinitely lock another user's account.

Support staff need scoped privileges and evidence-recording procedures. A convincing story, a familiar location, or an old device name is supporting context only, not a substitute for authorization conditions.

### 14.3. Logging Events Without Collecting Secrets

A record may include the request identifier, internal account once properly identified, scenario type, remaining usable methods, verified evidence sources, risk conclusion, and changed privileges.

Do not store private keys, PINs, OTPs, plaintext recovery codes, or session cookies in logs. Provider information and device history also require appropriate access scoping and retention periods.

Metrics can distinguish usage errors from actual method loss, recovery paths used, insufficient-evidence outcomes, and post-recovery incidents. Do not optimize completion rates by weakening verification requirements.

## 15. Three Decision-Comparison Examples

### 15.1. Planned Device Replacement

Vy still has the old machine and can use credential C1. The new machine does not display C1 because it cannot yet use the current provider.

Vy follows the supported path to sign in with C1, verifies management authority, and registers C2 for the right account on the new environment. After verifying C2 and assessing what scope to keep, Vy handles the credential and session on the old machine according to policy.

There is no need to create an all-methods-lost event just because the new machine does not yet have the credential. Nor is adding C2 called recovering C1's private key.

### 15.2. Synced Phone Lost, Safe Machine Remains

Ha loses D1 while C remains on D2. Ha can sign in, but there are signs D1 was unlocked without authorization.

The system uses verified authority to contain affected sessions and methods. If C must be revoked, the system explains that doing so may stop C from working on D2 as well, then coordinates registering a replacement credential using the still-safe environment according to policy.

Being able to sign in again is not enough to declare the lost-device incident resolved.

### 15.3. Only Passkey Lost and All Recovery Paths Co-Located

Dung only has C1 on a phone, and email as well as backup codes are only accessible from that phone. The phone is lost, and no other independent evidence satisfies RP policy.

The system can guide Dung to try the provider's official recovery path if applicable, or continue the designed account-proofing process. A new email from Dung is not enough to immediately bind C2 to the old account.

If no identity link or sufficiently trustworthy evidence exists, the system reports that it cannot yet complete recovery. No RP-held copy of the private key exists to resend in this model.

## 16. Behavioral Criteria for Implementers to Verify

| Scenario | Expected behavior |
|---|---|
| One machine lost, passkey still usable on a safe machine | Allow policy-compliant authentication; do not automatically force a full account reset |
| Only device-bound passkey is no longer accessible | Use an alternative or recovery path; do not promise private key retrieval from the RP |
| Credential is synced, but provider cannot be opened | Do not assume the user is guaranteed to recover it |
| Multiple copies exist in the same vault | Do not treat them as multiple independent recovery paths |
| Only an old session remains | Check authority to add credentials; do not assume a session suffices for all actions |
| Forgotten PIN or unusable biometrics | Do not collect local secrets via support or perform arbitrary destructive resets as a first step |
| Passkey not shown or `NotAllowedError` occurs | Do not automatically conclude the credential is lost and revoke everything |
| Credential still in manager, but revoked by RP | Do not accept it again just because a copy appears |
| RP still has public key, but private key is inaccessible | Do not interpret that record as a private key backup |
| Switching providers or ecosystems | Check actual supported capabilities; do not promise every credential migrates automatically |
| Security key lost | A key of the same model does not automatically replace the lost credential |
| Device stolen | Review related credentials, sessions, and privileges according to risk |
| A synced credential is revoked | Explain the scope of impact on copies of the same credential |
| Recovery channel was recently changed in the incident | Do not use it as the sole historical evidence |
| OTP received at a newly self-entered email or number | Do not automatically grant authority to replace the old account's passkey |
| Insufficient evidence on an account without matching identity link | Do not promise support can unlock it |
| Recovery grant expired, already used, or wrong account | Do not allow binding a new credential |
| Protocol-valid registration response without account authority | Do not write credential binding |
| Two recovery completion requests run concurrently | Do not consume one authority multiple times or produce out-of-policy side effects |
| New passkey created after incident | Do not automatically assume all adversary sessions and credentials have been revoked |

These are design and verification criteria for an implemented system, not test results of a specific product.

The decision record for each case must describe the resource no longer accessible, remaining authentication capabilities, sync dependencies, recovery evidence, suspected compromise level, and privileges to change. Accurate classification guides users to the appropriate handling path while preventing a lost-passkey claim from becoming a way to bypass the very protections passkeys are meant to provide.
