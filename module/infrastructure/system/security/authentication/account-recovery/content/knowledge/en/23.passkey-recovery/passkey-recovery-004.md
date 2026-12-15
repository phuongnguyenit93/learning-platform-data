# Passkey Synchronization Trust

## 1. How Does Passkey Syncing Change the Recovery Problem?

A user loses their phone yet still signs in on a new phone thanks to a synced passkey. To them, this is a successful recovery. To the application, the observed event may simply be a sign-in using a previously registered credential.

That is the central issue of **passkey synchronization trust**: the application must decide how far to trust credential storage, synchronization, and passkey recovery managed by another party.

In secure account recovery design, syncing reduces how often users must contact support when losing a device. However, the design team must still answer: who can bring the key onto a new device, what evidence permits that, and what control does the application retain if the sync account is compromised?

This lesson frames those questions within account recovery when losing passwords, MFA, passkeys, or authentication devices. The focus is on maintaining appropriate assurance when users regain passkey usability and preventing access restoration from becoming an account-takeover path.

After this lesson, learners should be able to:

- Distinguish credential synchronization from application account recovery.
- Identify trust boundaries and common points of failure among backup methods.
- Use WebAuthn signals within actual server observability limits.
- Design post-login privileges, additional evidence, and incident response commensurate with risk.

## 2. Distinguishing Four Activities Often Conflated

**Relying Party (RP)** is the application or service accepting passkey sign-ins. **Passkey provider** is the party managing passkeys for the user. **Sync fabric** is the mechanism delivering credential data to authorized devices.

| Activity | What is happening | Question the RP must address |
|---|---|---|
| Passkey synchronization | A credential becomes usable in another environment via the provider's mechanism | Does the application's policy accept this type of credential? |
| Provider recovery | The user regains access to the provider's account or credential vault | Does this external workflow introduce additional attack paths? |
| RP recovery | The application accepts substitute evidence and authorizes re-establishing access | Is the evidence sufficient to re-link identity and grant privileges? |
| Cross-device sign-in | One device assists authentication for a sign-in on another device | Did the device displaying the application actually receive a copy of the key? |

FIDO describes cross-device authentication as using a passkey on one device to sign in on another device. Therefore, scanning a QR code with a phone does not by itself prove the passkey was synced to the computer. [Source: FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/).

For example, Lan can use a phone to sign in on a borrowed computer and then sign out. Product design should not label that computer a “passkey-storing device,” nor automatically add the computer to a long-term trusted-device list.

## 3. Trust Boundaries Extend Beyond the Application

The following diagram is a conceptual model. The arrow from the sync vault to the device represents delivery of protected data according to the provider's design, not sending private keys to the RP.

```mermaid
flowchart LR
    subgraph P[Provider-managed domain]
        PA[Provider account]
        PR[Provider recovery workflow]
        SF[Protected sync vault]
        PR --> PA
        PA --> SF
    end
    subgraph U[User environment]
        D1[Existing device]
        D2[Newly authorized device]
        D1 <--> SF
        SF <--> D2
    end
    subgraph R[RP-managed domain]
        V[WebAuthn verification]
        A[Authorization and session policy]
        RC[RP account recovery]
        V --> A
        RC --> A
    end
    D2 -->|Assertion| V
```

The risks of this model can be analyzed through three layers of questions:

1. **Who can use the credential?** Examine device unlocking, credential vault protection, and software permissions on the device.
2. **Who can bring the credential to another environment?** Examine adding devices, sharing, importing, or exporting if supported by the product, along with related recovery paths.
3. **What is the authenticated user allowed to do?** Examine session privileges, sensitive security operations, and reversibility of changes.

A system focusing solely on the first layer will miss attackers obtaining credentials through recovery workflows. A system focusing solely on the provider will miss attackers using existing sessions to add their own credentials.

This is the lesson's analytical model. It helps locate paths leading to the same privilege rather than attaching a single “secure” label to an entire ecosystem.

## 4. Sync Vault Encryption and Recovering Decryption Access

When evaluating a provider, separate two questions: how data is protected at rest and what conditions allow a new device to use that data.

For example, Apple describes iCloud Keychain as using end-to-end encryption; new devices can join via an existing device or keychain recovery. Google describes decrypting synced passkeys in a new environment as requiring Google Account sign-in plus an Android screen lock or Google Password Manager PIN. These are product-specific mechanisms that must be re-verified during implementation. [Sources: Apple — About the security of passkeys](https://support.apple.com/en-ie/102195), [Google — Passkey support on Android and Chrome](https://developers.google.com/identity/passkeys/supported-environments).

From those examples, avoid two overly broad conclusions:

- “Knowing the cloud password guarantees obtaining all passkeys.” That conclusion overlooks additional protection layers.
- “Having end-to-end encryption means the recovery workflow cannot be abused.” That conclusion overlooks conditions for re-issuing decryption access and endpoint device security.

The table below is a set of design questions to assess provider dependencies. The RP does not necessarily have visibility to verify every item during a single sign-in.

| Evaluation point | Specific question | Implication for recovery flow |
|---|---|---|
| Adding a device | What old device, additional secret, or approval form is required? | Identifies paths delivering credentials to others |
| Losing all devices | What evidence does the user still have to reclaim the credential vault? | Identifies the last-resort recovery path |
| Changing recovery evidence | Who can change the PIN, recovery contact, or related methods? | Detects potential attacker privilege consolidation |
| Credential sharing and transfer | To whom else can access be granted, and how? | Assesses the scope of parties able to authenticate |
| Device revocation | How do blocking future sync and handling existing data differ? | Avoids promising revocation beyond practical capability |
| Losing service or account | Are alternative access plans prepared? | Reduces account lockouts when the provider is unavailable |

In enterprise environments, document evaluation evidence, decision owners, and review schedules. For public applications where users choose their own provider, design policies tolerant of lacking detailed visibility into the credential storage side.

## 5. Backup Signals in WebAuthn

In authenticator data, **BE — Backup Eligibility** indicates eligibility for backup, fixed for the credential; **BS — Backup State** indicates the backup state reported by the authenticator, which can change. [Source: W3C WebAuthn — Credential Backup State](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup).

| BE | BS | Interpretation |
|---|---|---|
| 0 | 0 | Not backup-eligible |
| 1 | 0 | Eligible, not yet reported backed up |
| 1 | 1 | Eligible, reported backed up |
| 0 | 1 | Invalid combination |

These flags are not a list of devices holding keys, cloud account names, or proof of a specific recovery event. Only use values obtained through protocol verification; do not trust self-reported JSON fields. [Source: W3C WebAuthn — Verifying an Authentication Assertion](https://www.w3.org/TR/webauthn-3/#sctn-verifying-assertion).

**Design consequence:** the RP should avoid setting a `safeToRecover=true` attribute from backup state alone. A single status bit cannot represent an entire business decision about who controls the account.

Similarly, user-entered device names like “My Phone” should be treated as UI labels. If proof of an organization-managed device is required, demand separate evidence matching the device management system.

## 6. Things the RP Should Not Infer from a Sign-In

FIDO notes that passkey recovery at a provider is not visible to the RP through the normal authentication flow. Enterprise guidance also recommends evaluating the protection and recovery mechanisms of the credential manager. [Source: FIDO Alliance — High Assurance Enterprise FIDO Authentication, Section 2.3](https://fidoalliance.org/wp-content/uploads/2023/06/FIDO-EDWG-Spring-2023_Paper-5_High-Assurance-Enterprise-FINAL5.docx-1.pdf).

Therefore, clearly distinguish in the data model:

| Information | How to handle in design |
|---|---|
| RP just completed its own recovery | Record a deterministic event linked to the recovery case |
| Unusual sign-in signals observed | Record risk observation with source and confidence |
| User states they just recovered their cloud account | Record user claim; do not yet treat as independent evidence |
| No recovery data from provider | Record as unknown |

For example, naming a field `providerRecoveryDetected` simply because a new browser appeared will mislead operations teams about the evidence. A name like `newBrowserContextObserved` more accurately describes what the system actually observed.

An unfamiliar IP address can appear when a user changes networks. A familiar IP address can also come from an attacker using the victim's environment. These signals help select next handling steps, but should not replace authentication evidence.

### Limits of the Signature Counter

Some authenticators return a counter of 0; counters are also not a reliable way to count devices holding a synced credential. Store and process counters according to the WebAuthn library in use, and evaluate alerts in context. [Source: SimpleWebAuthn — Server, counter section](https://simplewebauthn.dev/docs/packages/server).

Do not fix compatibility issues by skipping signature, origin, or challenge checks. If a library rejects a credential type, understand the cause and supported configuration before changing policy.

## 7. Selecting Assurance Level by Privilege Type

NIST SP 800-63B-4 permits syncable authenticators to support AAL2 when corresponding conditions are met, including protecting sync fabric access. Synchronization's key-export capability does not satisfy AAL3's non-exportability requirement. An AAL level cannot be inferred from the label “passkey” alone. [Source: NIST — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/).

This is a reference standard within NIST's scope of applicability, not a claim that every application must enforce the same policy. For a specific product, start from the harm that could occur if privileges are wrongly granted.

| Illustrative privilege | Selectable policy | Rationale |
|---|---|---|
| Reading personal learning content | Accept synced passkeys under normal sign-in policy | Avoid unnecessary account lockouts |
| Changing recovery email | Require recent authentication and verify change conditions | This change affects the account recovery path |
| Adding a passkey after RP recovery | Permit only with a purpose-specific recovery grant | Avoid turning a temporary session into security admin authority |
| Critical infrastructure administration | May require organization-managed credentials and devices | Tighter lifecycle and usage-scope controls needed |

The rows above are illustrative lesson policies. Selection must suit the user base, practical requirements, and support capacity when devices are lost.

Do not add SMS to every passkey use and assume the overall setup is automatically safer. Evaluate phishing susceptibility, common failure points, and whether users are pushed onto more attackable recovery paths.

## 8. Backup Evidence Must Be Evaluated by Dependency Domain

Two methods with different interfaces are not necessarily two independent pieces of evidence.

Suppose Minh has:

- The application's passkey in a sync vault.
- The recovery email's password in that same vault.
- The application's TOTP in that same manager.
- A photo of recovery codes in cloud storage accessible by the same account.

If one incident exposes this entire domain, all four methods may be affected together. Counting the number of methods will overestimate takeover resistance.

One planning technique is to draw a dependency graph:

```text
Sync account A
  ├── Application passkey
  ├── Email password
  ├── TOTP
  └── Copy of recovery codes

Backup security key B, stored separately
  └── Pre-registered application credential
```

In this example, B can provide an additional backup domain if using or recovering B does not loop back to depend on A. This is an analysis of a hypothetical scenario, not a conclusion that all security keys share the same properties.

Especially avoid loops:

```text
To recover the passkey vault → must open email.
To open email → must use a passkey inside the lost vault.
```

This loop causes account lockout even when each individual method appears strong. When guiding users to prepare backups, test usability under a scenario where all everyday devices are lost.

If the RP cannot verify which independent domain a method belongs to, represent that uncertainty. Do not automatically grant high trust merely because two credentials have different IDs or two devices have different names.

## 9. Designing Three Access-Handling Branches

### 9.1. Old Passkey Still Works, No Significant Incident Signals

When a user has a valid passkey on a new environment, the application can process it as a sign-in under published policy. Do not force them to create a recovery request just because they changed phones.

For server verification, foundational checks include challenge, RP ID, origin, signature, and user presence or user verification requirements. Challenges must be random, time-limited, and non-reusable. If policy requires user verification, the server must check the corresponding result. [Source: Google — Server-side passkey authentication](https://developers.google.com/identity/passkeys/developer-guides/server-authentication).

At the application layer, a design can:

1. Create a distinct login context per attempt so two tabs do not overwrite each other's state.
2. Bind the context to the ongoing session or authentication transaction.
3. Assess risk based on the target action, not solely the login outcome.
4. Issue a new session per policy and record the authentication method.
5. Require a separate check when the user modifies recovery settings.

### 9.2. Valid Passkey, but Signs of Compromise

For example: the user reported losing an unlocked device, and the account then sees a sequence of requests to change email and delete backup methods.

A valid signature remains useful evidence, yet policy must account for the possibility that someone else is using the credential. Sensitive security operations can be temporarily restricted, evidence from a pre-registered independent domain required, or the case routed to incident response.

Do not ask for a re-signature with that exact same credential and treat it as a second independent piece of evidence. A fresh authentication can satisfy freshness requirements, but does not resolve doubts about credential control.

### 9.3. No Accepted Passkey or Authentication Method Remains

At this point, enter RP recovery. A reference design includes:

1. Rate-limited recovery case creation, non-enumerating responses, and purposeful evidence collection.
2. Accepting single-use recovery codes, pre-registered evidence, or a risk-appropriate verification workflow.
3. Issuing only a narrow grant for replacing the credential, with a short lifetime and bound to the recovery case.
4. Verifying registration of the new credential; only upon success advance according to policy.
5. Handling old credentials, sessions, and tokens per incident assessment; notify via pre-established channels.

If using recovery tokens, store the hash of a random secret bound to user, purpose, and expiration, and consume it atomically. Never log tokens or expose them via redirects and analytics tools. This is a lesson implementation recommendation, not a passkey sync mechanism.

## 10. Illustrating Separation of Authentication and Authorization in Java

The code below is **pseudocode for the authorization decision layer**, not a WebAuthn verifier or a specific library's API. The `VerifiedContext` input is constructed solely by the backend after the library completes verification and checks account binding, credential status, and transaction conditions. Never deserialize this type directly from a request.

```java
enum Action {
    READ_PROFILE,
    CHANGE_RECOVERY_EMAIL,
    ENROLL_REPLACEMENT_PASSKEY
}

enum Decision {
    ALLOW,
    REQUIRE_FRESH_AUTHENTICATION,
    REQUIRE_INDEPENDENT_EVIDENCE,
    REQUIRE_RECOVERY_GRANT,
    HOLD_FOR_INCIDENT_RESPONSE
}

record VerifiedContext(
    boolean unresolvedCompromise,
    boolean independentEvidenceAccepted,
    boolean rpRecoveryInProgress,
    boolean replacementEnrollmentGrantValid,
    boolean freshAuthenticationMeetsPolicy
) {}

Decision authorize(Action action, VerifiedContext context) {
    if (context.unresolvedCompromise()
            && !context.independentEvidenceAccepted()) {
        return Decision.HOLD_FOR_INCIDENT_RESPONSE;
    }

    if (context.rpRecoveryInProgress()) {
        if (action == Action.ENROLL_REPLACEMENT_PASSKEY
                && context.replacementEnrollmentGrantValid()) {
            return Decision.ALLOW;
        }
        return Decision.REQUIRE_RECOVERY_GRANT;
    }

    if (action == Action.READ_PROFILE) {
        return Decision.ALLOW;
    }

    if (!context.freshAuthenticationMeetsPolicy()) {
        return Decision.REQUIRE_FRESH_AUTHENTICATION;
    }

    if (!context.independentEvidenceAccepted()) {
        return Decision.REQUIRE_INDEPENDENT_EVIDENCE;
    }

    return Decision.ALLOW;
}
```

This example intentionally chooses a strict policy for security changes. Not every application needs independent evidence for every passkey addition. The lesson is that each decision must have explicit inputs and clear handling paths when the user does not meet them.

Conditions for safely integrating the pseudocode:

- `independentEvidenceAccepted` is a backend verification result under the defined dependency model, not a user-checked option.
- `freshAuthenticationMeetsPolicy` reflects timestamp, method, and established assurance level; checking timestamp alone is insufficient.
- Replacement enrollment grants must match the user, recovery case, and operation. The executing endpoint must re-check and atomically consume the grant alongside required state transitions.
- `ALLOW` for enrollment only authorizes starting or completing a valid ceremony at the endpoint; it does not mean accepting any arbitrary public key submitted by the client.
- New requests must check current revocation status. Do not keep stale cached authority after an incident case locks the account.

There is no `if (backedUp) return ALLOW` condition. Backup information may serve a separate credential policy, but does not replace recovery, incident, and operation-authorization checks.

## 11. Revocation When Sync Vault Exposure Is Suspected

Distinguish device loss, session exposure, and credential-storage-domain exposure. They may demand different handling scopes.

A response plan for suspected compromise of a credential storage domain may include:

1. Establish an independent communication path and evidence before granting authority to modify security settings.
2. Block affected credentials at the RP while handling related refresh tokens and sessions commensurate with incident severity.
3. Review passkeys, emails, phone numbers, or authorized apps added during the suspected window.
4. Register replacement credentials in an environment already rendered safe.
5. Re-issue recovery codes if needed and invalidate still-valid recovery grants tied to the incident.
6. Audit sensitive activities following the potential intrusion.

If multiple copies share the same RP-revoked credential, the RP must reject use of that credential. Blocking at the application does not mean deleting keys across all provider devices. The UI should describe the exact scope: “This method is no longer accepted to sign in to the application.”

Immediately re-registering a passkey into the still-suspected environment without addressing the attacker's access can recreate the incident. Replacement sequencing must weigh both account protection and the risk of locking out the legitimate user; no single revocation order fits every scenario.

## 12. User Experience and Operational Observability

### 12.1. Guiding Based on What the User Still Has

A support screen can guide the user through options:

- “I can still use my passkey on another device.”
- “I have a security key or prepared recovery code.”
- “I have no remaining usable method.”
- “I suspect someone else is using my account.”

These options select the right flow without requiring the user to understand BE, BS, or protocol names. Nor should they be asked to send unlock PINs, provider passwords, or credential vault backups to support staff.

If suggesting the user recover their credential vault at the provider, explain that success is not guaranteed and does not replace application account protection workflows when compromise is suspected.

### 12.2. Logs Must Reflect Actually Observed Evidence

The example event below is an application-specific model:

```json
{
  "eventType": "SECURITY_CHANGE_HELD",
  "accountRef": "internal-account-reference",
  "credentialRef": "internal-credential-reference",
  "targetAction": "CHANGE_RECOVERY_EMAIL",
  "rpRecoveryInProgress": false,
  "providerRecoveryKnowledge": "UNKNOWN",
  "riskReason": "UNRESOLVED_ACCOUNT_COMPROMISE",
  "decision": "REQUIRE_INDEPENDENT_EVIDENCE",
  "policyVersion": "example-v1"
}
```

Log enough to explain decisions and investigate, while limiting read permissions and retention periods. Never log recovery secrets, cookies, refresh tokens, or full unnecessary personal details.

Useful metrics for operating policy:

| Metric | Question to answer |
|---|---|
| Rate of entering RP recovery | Are syncing and backup methods reducing lockouts? |
| Completion rate after additional evidence prompt | Is the policy viable for legitimate users? |
| Security changes right after recovery | Is anomalous privilege consolidation occurring? |
| Complaints about unauthorized operations | Which branches are granting authority too easily? |
| Incident handling time | Does support have sufficient information and appropriate tools? |

Metrics should be read alongside account types and harm levels. A high completion rate accompanied by rising account takeovers is not a good outcome.

## 13. Three Design Scenarios

### Scenario A — Phone Switch, Credential Remains Usable

Ha switches phones. The passkey becomes available after Ha completes the provider's setup. The application receives valid authentication, there is no incident record, and the user simply wants to continue studying.

A reasonable design can permit sign-in under normal policy while keeping separate checks for changing security settings. There is no need to issue an RP recovery token or force Ha to re-verify identity merely for switching devices.

### Scenario B — Attacker Gains Access to Use the Credential Vault

Suppose an attacker bypassed the provider's necessary protections and can use the victim's passkey. The attacker signs in and requests to change the recovery email.

Under this assumption, requiring a re-signature with the same passkey does not create a new evidence domain. A policy suitable for high-value accounts can hold the change, require a pre-registered independent method, and notify via the old channel. The changing API itself must be blocked, not only the UI button hidden.

This scenario does not assume that merely knowing a cloud password is enough to pull off the attack.

### Scenario C — Loss of Both Devices and Provider Access

Tuan can no longer use a passkey anywhere and cannot recover the sync vault. Tuan still holds a previously issued offline recovery code.

The RP can verify the recovery code per policy, consume it once, and issue a grant to register a replacement credential. The session for this step must be scoped strictly to that purpose; do not simultaneously allow changing email, exporting data, or deleting all old evidence.

If Tuan also lost the recovery code, the system must have pre-designed next steps: appropriate additional verification or controlled support. Knowing publicly visible account facts does not by itself constitute sufficiently strong evidence.

## 14. Design Self-Assessment Questions

1. If a provider lets a new device use a credential, is the RP inferring anything beyond the data received?
2. If a user loses their entire sync account, are backup methods still genuinely accessible?
3. Does evidence used to change recovery settings share a single point of failure with the suspected passkey?
4. Can a recovery grant be reused, applied to the wrong account, or used to call out-of-scope endpoints?
5. After credential revocation, which sessions and refresh tokens still retain privileges?
6. Can users continue using the application for low-risk needs without immediately receiving security-modification authority?
7. Can support distinguish what was observed, what the user claimed, and what remains unknown?

A good design must answer both how to help legitimate users return and how to prevent an attacker controlling one credential domain from consolidating access. Passkey synchronization is part of the answer; recovery and authorization decisions still need to be designed at the account level.
