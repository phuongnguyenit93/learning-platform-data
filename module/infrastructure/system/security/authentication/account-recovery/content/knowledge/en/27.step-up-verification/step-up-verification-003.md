# Step-Up Factor Selection in Account Recovery

**Step-up factor selection** is the process of choosing an authenticator or combination of evidence to verify a requester before a sensitive operation. In the `SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY` module, this problem arises when a user loses their password, MFA, passkey, or authentication device and wants to regain control of their account.

A sound selection must satisfy three conditions simultaneously: suitable for the operation, still usable in the recovery situation, and not reliant on a source suspected of compromise. Simply displaying a list of "email, SMS, TOTP, passkey" and letting the user pick freely does not constitute a secure selection policy.

This lesson focuses on how to determine eligible options, evaluate dependencies between pieces of evidence, and handle cases where no suitable factor remains.

## 1. Selecting a Verification Option, Not Just a Technology

Distinguish the following concepts before building a list of options:

| Concept | Meaning | Example |
| --- | --- | --- |
| Authentication factor | Category of evidence regarding something you know, have, or are. | Password; possession/use of a cryptographic key; biometric factor verified via an appropriate mechanism. |
| Authenticator | Means performing the proof of one or more factors. | Security key, OTP app, device-integrated authenticator. |
| Delivery channel | Path transmitting requests or codes. | SMS, email, authenticator app connection. |
| Recovery evidence | Evidence accepted in a process to regain account control. | Previously issued recovery code or an identity re-proofing result per workflow. |
| Risk signal | Information supporting the decision on what extra controls are needed. | New device, SIM swap, unusual location. |
| Verification option | Combination of evidence and usage conditions for an action. | Freshly verified password combined with TOTP from a still-secure authenticator. |

One authenticator can implement multiple factors. Conversely, two input screens might merely re-check the same factor or the same control source.

For example:

- A password and another PIN both checked by the server are still two secrets in the "something you know" category.
- A cryptographic key unlocked by PIN or biometrics can be a multi-factor authenticator if the mechanism and verification result meet requirements.
- A familiar IP helps assess context, but it does not replace an authentication factor.

NIST requires two different factor types for authentication at AAL2 and clearly separates fraud signals from authentication factors. Assigning an AAL also depends on the entire process, authenticator, and verifier. [NIST SP 800-63B-4 — Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/)

## 2. Start from the Operation to Protect

The same account may require different options for different actions.

| Action | What to Clarify Before Selecting Factors |
| --- | --- |
| Set new password | What other authenticators does the user still have? How far does the password reset token's authority extend? |
| Replace lost TOTP | Is there another registered authenticator or an appropriate combination of recovery evidence? |
| Remove passkey | Is the last authenticator being removed? Is the key or sync account suspected of compromise? |
| Change recovery email | Is the current email channel still trustworthy? By what process is the new channel confirmed? |
| Issue new recovery codes | Who will have recovery capability after issuance? How are old codes handled? |
| Recover a privileged account | Are there separate requirements for phishing resistance, device lock, or approval? |

A password reset link might only authorize setting a password. Do not infer that anyone who opens that link is also authorized to replace all MFA methods.

The option must be bound to the **target account, action type, and specific request**. Option selection can happen early in the flow; the decision to accept evidence must be re-checked before executing the change.

## 3. Required Inputs

The backend needs to assemble the following data groups within permitted processing scope:

1. **Protection requirements:** sensitivity of the action, required authentication level, phishing-resistance requirement, evidence freshness, and post-verification permission scope.
2. **Authenticator inventory:** authenticators and recovery evidence bound to the account, their statuses, and relevant enrollment history.
3. **Incident context:** what the user claims to have lost, whether there are signs of password exposure, phone loss, email takeover, or sync account compromise.
4. **Current usability:** which authenticators remain in the user's possession, which protocols the browser supports, and whether required connectivity exists.
5. **Collected evidence:** which authenticators have already been verified in the current request, by what method, and at what time.
6. **Operational constraints:** attempt limits, request expiration, verification service health, and support paths.

Do not conflate the following states:

- **Registered:** the system has a record of the authenticator.
- **Usable:** the authenticator is capable of completing the current challenge.
- **Verified:** the backend has accepted a valid response.
- **Eligible for the action:** the verified evidence satisfies the operation's policy.

For example, a browser reporting WebAuthn support only proves technical capability. It does not prove an eligible passkey exists or that the user controls that passkey.

A user declaring a lost phone can suppress proposing authenticators on that phone in the current request. An unverified claim should not automatically lead to deleting or revoking all authenticators on the account, as outsiders could abuse that to lock out the owner.

## 4. Filter Mandatory Conditions Before Ranking

Selection has two distinct phases.

### 4.1. Identify Eligible Options

An option is considered only if it passes the corresponding mandatory conditions:

- The authenticator was bound to the exact account via an accepted process.
- The authenticator is not revoked, suspended, or flagged unusable in the current situation.
- The evidence source does not fall within a suspected compromise scope that policy requires excluding.
- Security properties satisfy the action's requirements.
- The evidence combination meets required factor and independence conditions.
- Verification can be executed in the current environment.
- An authenticator newly created by this unverified request itself is not used to prove authority to execute the request.

Some properties are only known for certain after receiving the response, such as whether user verification actually occurred during a WebAuthn authentication. In that case, the option is proposed conditionally; the backend must check the condition when verifying the response.

### 4.2. Rank Among Eligible Options

After filtering, options can be prioritized by:

- Alignment with the threat being mitigated.
- Reduced dependence on potentially exposed sources.
- User completion likelihood.
- Accessibility for users with disabilities.
- Step count and processing time.
- Stability of the channel or service.

Do not sum these criteria into a total score to compensate for a missing mandatory condition. A convenient option cannot compensate for missing a phishing-resistance requirement.

If no eligible options remain, transitioning to another recovery process or waiting for review is a valid outcome. Never fabricate a weaker option just so the list always contains at least one choice.

## 5. Comparing Common Authenticators and Evidence

This table supports analysis; it is not an AAL certification table or universal ranking for all services.

| Authenticator or Evidence | What Can It Contribute? | Points to Consider When Selecting |
| --- | --- | --- |
| Current password | Evidence of a secret bound to the account; can supplement a possession factor. | Unsuitable to re-request when password is forgotten; do not use as sole trust basis when password exposure is suspected. |
| Usable WebAuthn security key | Proves use of a registered key via protocol bound to the RP. | Check whether user verification or only user presence occurred; do not infer properties solely from USB or NFC form factor. |
| Synced passkey | May remain available on another device after losing one device. | Consider risk to the sync account, user verification status, and key exportability requirements. |
| TOTP from another authenticator | Can supplement possession evidence in an appropriate option. | Codes can be phished in real time; consider where the seed is stored or synced. |
| Push via registered app | Can confirm possession/use of a bound app or device. | Must know protocol and activation method; a plain "Approve" button is vulnerable to push bombing. |
| SMS or voice call to registered number | Can participate in options permitted by policy. | Consider number hijacking, SIM swapping, number recycling, and code delivery capability. |
| Saved recovery code | Pre-established recovery evidence. | Must be active, unused, and satisfy the combination required by policy. |
| Recovery code sent to established address | Proves ability to receive codes at the corresponding recovery channel. | Depends on channel security and address change history. |
| Identity re-proofing | Can support recovery workflows anchored to established identity. | Must have a baseline to match against the account and a proper workflow; an arbitrary ID photo does not prove account ownership. |

OWASP emphasizes that factors must be independent and MFA-replacement flows must be protected commensurately with account takeover risk. [OWASP Multifactor Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Multifactor_Authentication_Cheat_Sheet.html)

The UI phrase "backup code" does not specify whether it is a recovery code or an authenticator using a lookup secret. The backend model must classify it by issuance process, verification mechanism, and post-use privileges.

## 6. Evaluating Dependencies Between Pieces of Evidence

Counting methods is insufficient to determine whether a combination reduces risk.

Ask: **Which pieces of evidence could a single incident or a single control source expose simultaneously?**

| Illustrative Combination | Dependency to Examine | Consequence for Selection |
| --- | --- | --- |
| Two codes sent to the same mailbox | Both depend on mailbox access. | Do not treat as two independent sources. |
| TOTP and SMS both on the lost phone | Both affected by the device loss incident. | Do not propose if no longer safely usable. |
| Password and TOTP stored together in a sync vault suspected of compromise | Attacker may obtain both from one source. | Exclude or require evidence outside that scope per policy. |
| Two passkeys sharing one sync account | May both be impacted by sync account takeover. | Do not automatically treat two credential IDs as two independent control domains. |
| Separately stored backup security key and an authenticator on the lost device | Likely separated in storage and management source. | Evaluate the backup key by its actual properties and enrollment history. |

Two different factor types can still share a risk of being compromised together. Conversely, residing on the same device does not automatically render every MFA mechanism useless: authenticator protection boundaries and activation processes still matter.

**Control domains** can be modeled to support decisions—for example, device, sync account, mailbox, or mobile carrier managing the phone number. This is a risk assessment model, not a replacement for authentication factor categories.

The server does not always know where users store recovery codes or whether credentials share a sync vault. When data is unclear, record it as unknown and apply a correspondingly cautious policy; do not assert independence merely from method names.

## 7. Distinctions When Choosing Passkeys or WebAuthn Keys

### 7.1. User Presence Differs from User Verification

- **User presence (UP):** interaction with the authenticator, such as touching a key.
- **User verification (UV):** the authenticator performs local verification, such as by PIN or biometrics.

If an option relies on UV, the backend must require and verify the appropriate result. A device "supporting fingerprint" does not prove the current authentication used UV.

WebAuthn Level 3 also tracks `uvInitialized` in the credential record. Do not treat the first occurrence of `UV=1` on a credential without an established UV trust relationship as an already established additional factor. [W3C WebAuthn Level 3 — Credential Record](https://www.w3.org/TR/webauthn-3/#credential-record)

User-submitted form values like `usedBiometric=true` have no value as a substitute for a verifier-checked result.

### 7.2. Synced Authenticators and Device-Bound Authenticators Have Different Properties

Synced passkeys offer usability benefits when a device is lost, but the sync account's recovery path must also be evaluated.

NIST permits syncable authenticators to support AAL2 when relevant requirements are met; key-exporting sync mechanisms do not meet AAL3's non-exportability requirement. Do not assign assurance solely from the "passkey" label. [NIST SP 800-63B-4 — Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)

Backup eligibility and backup state flags provide information about backup capability and backup status. Do not use them alone to conclude all hardware properties or compliance levels.

### 7.3. Registered Capability Differs from Authentication Outcome

Records may indicate an authenticator supports UV. The backend still needs to verify the current authentication, which credential actually answered, and which account that credential belongs to.

A WebAuthn verifier must perform full protocol checks such as challenge, origin, RP ID, signature, and mandatory conditions. Use a maintained server library rather than checking a single flag yourself. [OWASP Passkey Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Passkey_Security_Cheat_Sheet.html#verify-the-authentication-response)

In factor selection, "phishing-resistant capability" is meaningful only when the entire corresponding verification is performed properly.

## 8. Email, SMS, and OTP Must Be Placed in Their Proper Roles

A short-lived code is not automatically suitable evidence for every action.

According to NIST, email cannot be used as out-of-band authentication; address confirmation codes and issued recovery codes via email fall under a different scope. PSTN is a restricted mechanism requiring checks for signals such as SIM swaps or number porting. Manually entered OTPs are not considered phishing-resistant. [NIST SP 800-63B-4 — Authenticator and Verifier Requirements](https://pages.nist.gov/800-63-4/sp800-63b/authenticators/)

From these distinctions, the design must explicitly document:

- Whether email is being used to confirm an address, deliver a recovery code, or serve as a product login method.
- Whether a combination meets **recovery policy** conditions or only suffices to open the next step.
- Whether other evidence depends on the same mailbox or phone number.
- Whether the account is in a situation of suspected email or number hijacking.

For example, a code sent to a number just changed using an old session must not become the sole basis to remove prior MFA. Whoever controlled the session could have added their own number.

When an operation's policy requires phishing resistance, swapping a passkey for TOTP or SMS because "users find it easier" alters the security protections. If a dedicated recovery path is needed, that path must be defined along with its conditions, permission limits, and approval responsibilities.

## 9. When Factors Are Lost, Transition Properly to Recovery Policy

Routine step-up uses remaining authenticators capable of meeting requirements. When required authenticators are gone, the system must select an allowed **recovery option** rather than continuing to demand the lost factor.

For example, NIST sets options for recovering accounts with authentication capability up to AAL2: two recovery codes from different methods; one recovery code combined with a single-factor authenticator bound to the account; or identity re-proofing when the account has been identity-proofed. Two codes in the same saved code set do not automatically become two different methods. [NIST SP 800-63B-4 — Recovery at AAL2](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery-at-aal2)

Do not mechanically apply this example to accounts with different requirements. Nor infer that completing recovery equates to performing a login at the corresponding AAL.

In particular, an authenticator newly enrolled in a recovery flow can be tested to confirm it works. That result does not by itself justify authorizing the recovery: the requester could have created that new authenticator themselves.

A waiting period or out-of-band notification can support fraud control. They do not by themselves replace evidence required by policy.

## 10. Record Model to Support Selection

The example below is an illustrative record for a credential already on the account:

```json
{
  "authenticatorId": "credential-42",
  "subjectId": "account-123",
  "kind": "WEBAUTHN",
  "state": "ACTIVE",
  "boundAt": "2026-09-18T08:00:00Z",
  "bindingEvidenceRef": "binding-event-17",
  "capabilities": {
    "userVerification": "SUPPORTED",
    "keyExportability": "UNKNOWN"
  },
  "lastObserved": {
    "userVerified": true,
    "backupEligible": true,
    "backupState": true
  },
  "uvTrustState": "ESTABLISHED",
  "controlDomainAssessment": "PARTIALLY_KNOWN",
  "compromiseAssessment": "NO_KNOWN_INDICATOR",
  "capabilityEvidenceRef": "credential-evidence-42"
}
```

This is not a standard schema. Field names simply illustrate information the system needs to distinguish.

Several usage principles:

- `bindingEvidenceRef` points to the basis for binding the credential; having a registration date alone is insufficient to prove the registration was valid.
- `lastObserved` is a past observation, not a substitute for the current challenge's result.
- `UNKNOWN` must be treated as lacking evidence for that property.
- `NO_KNOWN_INDICATOR` does not mean the authenticator is guaranteed uncompromised.
- Client-supplied information must be used only according to its trust level; never let the client decide `state`, strength, or ownership.
- Records must be updatable upon revocation, verified loss reports, or new incident intelligence.

Critical properties like non-exportable keys must have a policy-appropriate basis. Do not infer such properties from device names, user-agent strings, or user-defined labels.

## 11. Selection and Execution Workflow

```mermaid
flowchart TD
    A["Identify account, action, and requirements"] --> B["Read action policy"]
    B --> C["Read authenticator records and incident context"]
    C --> D["Exclude ineligible authenticators"]
    D --> E["Build policy-permitted evidence combinations"]
    E --> F["Check mandatory conditions and dependencies"]
    F --> G{"Valid options remain?"}
    G -->|Yes| H["Rank and allow selection among permitted options"]
    H --> I["Issue challenge bound to option and action"]
    I --> J["Verify response on backend"]
    J --> K{"Actual evidence meets requirements?"}
    K -->|Yes| L["Re-read state and verify execution authorization"]
    L --> M["Execute the exact approved operation"]
    K -->|No| N["Retry within limits or re-evaluate options"]
    G -->|No| O["Alternative recovery process or support queue"]
```

Pseudocode for selection:

```text
selectVerificationPlans(serverContext, request):
    requirements = policy.requirementsFor(request.action, request.subjectId)
    inventory = loadAuthenticatorInventory(request.subjectId)
    incident = loadIncidentContext(serverContext, request)

    candidates = filterByBindingStateAndIncident(inventory, incident)
    allowedRoutes = policy.routesFor(requirements, incident)
    plans = buildPlansFromAllowedRoutes(candidates, allowedRoutes)

    plans = keepOnlyPlansMeetingMandatoryConditions(
        plans,
        requirements,
        serverVerifiedEvidenceFor(request)
    )

    if plans.isEmpty():
        return policy.nextRecoveryState(requirements, incident)

    return rankEligiblePlans(plans, requirements, usabilityContext())
```

`buildPlansFromAllowedRoutes` builds combinations along policy-defined paths. It does not arbitrarily pair any two items and treat them as two factors.

Selection results should be stored server-side and referenced via an unpredictable `planId`. A plan may contain:

- Target account and action.
- Credentials or evidence types permitted to participate.
- Unknown conditions that must be confirmed upon receiving the response.
- Policy version, expiration, and request context.
- Maximum permission scope upon completion.

Upon receiving the response, the backend verifies the exact chosen evidence type and evaluates the **actual outcome**. Before execution, re-read relevant state to detect recently revoked credentials, policy changes, or accounts flagged for suspected compromise.

Do not trust `method=passkey` or `assurance=high` sent by the client. A valid UI selection is not authentication evidence.

## 12. Selection Examples with a Specific Account

Suppose an account has the following authenticators prior to an incident:

| Illustrative ID | Authenticator | Known Context |
| --- | --- | --- |
| P | Password | No compromise indicators. |
| T | TOTP on phone | May be unusable if the phone is lost. |
| K | Backup security key | Registered beforehand, has UV and valid binding history. |
| S | Synced passkey | Available on another computer; security level also depends on sync account context. |
| R | Saved recovery code | Unused, issued prior to the incident. |
| E | Recovery email | Previously established, usable for recovery paths permitted by the service. |

The following decisions are examples of a single service's policy; they are not universal rules for every system.

### Scenario A: Phone Lost, Backup Key Remains

The user wants to replace TOTP. The backend excludes T from the request's options because the user no longer has access to the phone.

If K meets the operation's requirements and UV is verified, the service may prioritize K. Do not force the user to enter TOTP from the lost device before allowing K.

Possession of K must still be proven via a fresh challenge, not by picking a label "my key" from a list.

### Scenario B: Password Forgotten, Suitable Authenticator Remains

P is unavailable. If K or S can perform authentication satisfying policy, do not force the user to prove the very forgotten password to use them.

The backend must still evaluate actual properties and security status of each credential. "Has a passkey" does not automatically settle the outcome.

### Scenario C: Sync Account Suspected of Compromise

S is excluded from options requiring evidence outside the suspected domain. If R is also stored in that same sync account and this is known, R does not provide an isolated source of evidence as intended.

K can be a candidate if stored separately and without related indicators. If no option meeting policy remains, transition to an alternative recovery path.

Do not compensate for S by asking two extra security questions easily guessed from public information.

### Scenario D: Only Password and Recovery Code Remain

The service may offer a recovery path using P with R when that combination meets the account's requirements and has no invalidating indicators.

This is a choice under recovery policy, not a reason to treat R as a TOTP code or automatically elevate the current session to full privileges.

After R is used successfully, the system must prevent reuse. Subsequent steps open only within the approved request scope.

### Scenario E: No Eligible Evidence Remains

If the user has none of P, T, K, S, R and does not qualify for recovery via E, the system should not allow adding a new email and sending a code there to prove ownership.

The outcome may be waiting for verification under a support workflow or denying automated recovery. Support workflows must have clear criteria; a staff member's verbal confirmation does not replace evidence.

## 13. Controlling Option Switching

A "Try another way" button should list only options the backend has permitted for the current request.

Example of a bug to avoid:

```text
Passkey unusable
    -> Switch to SMS without policy check
    -> Remove all MFA
```

An attacker can intentionally make the strong option fail to get downgraded to a weaker option.

The handling path must have the following properties:

- Every option switch preserves the action's protection requirements or transitions to a separate approved recovery process.
- Attempt limits apply at an appropriate account or request level, not only to the newly created challenge.
- Switching from TOTP to SMS does not clear the history of failed attempts.
- Every challenge is bound to an option, account, and request; do not accept a valid code from a different request.
- When a request is cancelled, completed, or expired, related execution grants are handled consistently.
- Errors in SMS, push, or identity verification services do not trigger a control-bypass path.

With single-use evidence, consume it consistently with workflow state to block concurrent requests. If a user is interrupted after a successful step, resuming must rely on a valid backend-managed context.

## 14. UI Design and Support Paths

Users need to understand what they are verifying for, while being able to report that a proposed authenticator is no longer usable.

Example message:

> Verify to replace your authenticator app. Use a registered security key or choose a supported recovery option.

Messages do not need to explain risk-scoring algorithms, database types, or internal details of the policy engine.

Choices that aid completion:

- Display the recommended option alongside other eligible options.
- Provide a lost-authenticator choice and an appropriate continuation path.
- Support PINs when the authenticator allows, rather than forcing biometrics.
- Do not assume everyone can receive SMS or owns a smartphone.
- Clearly state when starting over is required due to expiration.
- Identify official support channels to avoid leading users to fake pages.

Before eligibility to view account details is established, do not publicly expose the full authenticator list, email addresses, or phone numbers. Partially masking addresses can still leak information if the API allows bulk querying.

Support staff need to see which options are allowed, which evidence is missing, and their authority bounds. Never permit bypassing controls with a free-text note like "called and confirmed."

## 15. Permissions and Sessions After Completing an Option

Selecting the right factor only matters if the privileges granted afterward are appropriately restricted.

A design may allow a user who completed a recovery option to:

1. Set up a replacement authenticator within the exact request.
2. Confirm the new authenticator works.
3. Finalize the security update per policy.
4. Sign in again with the new configuration before using regular functions.

Do not issue a full session by default just for entering a valid recovery code. Nor keep an indefinite `stepUpPassed=true` flag to unlock all changes.

When compromise is suspected, also address sessions, refresh tokens, and related authenticators an attacker may still control. Notifying established channels helps the account owner detect unauthorized changes, though the notification itself is not verification evidence.

## 16. Monitoring Selection Quality

Observe why options were recommended and which option users actually completed with.

| Observable Data | Evaluation Value |
| --- | --- |
| Count of requests with no eligible option | Identifies lack of backup authenticators or policies mismatched with user groups. |
| Completion rate by recommended option | Compares usability of options in the same context. |
| Escalation rate to support | Assesses dependence on manual handling. |
| Authenticator exclusion reasons | Distinguishes device loss, revocation, insufficient properties, and service errors. |
| Option switches and attempt-limit errors | Detects UI loops or downgrade-probing behavior. |
| Unauthorized change reports after recovery | Correlates with investigations to assess residual takeover risk. |

Do not log password values, OTPs, recovery codes, private keys, or session cookies for analytics. Store only event references, evidence types, and outcomes per data protection policy.

A useful decision record must show the **operation**, **mandatory requirements**, **permitted combinations**, **selection rationale**, **actual verification conditions**, and **final granted permissions**. The tables, diagrams, and pseudocode in this lesson are study models; applying a specific standard requires checking all corresponding requirements.
