# Passkey Recovery Limitations — Limits of Passkey-Based Account Recovery

## 1. Objectives and Scope

In the **Passkey Recovery** chapter of the **SECURITY_AUTHENTICATION_ACCOUNT_RECOVERY** module, a critical question is: when a user loses a device, loses access to a passkey provider, or has no authentication methods left, what can the system actually recover?

Passkeys help protect the authentication path with public-key cryptography. The ability to regain account access still depends on credential storage, backup means, verification policy, and incident scope. A strong sign-in path can still be bypassed if the recovery branch allows someone with insufficient evidence to register a new credential.

This lesson helps readers:

- Distinguish recovering a credential from re-granting account access.
- Identify limits of syncing, backups, and ecosystem switching.
- Evaluate evidence the RP can verify versus things the RP cannot yet know.
- Explain why legitimate users still sometimes cannot recover access.
- Design states, recovery authority, and notifications aligned with practical limits.
- Control credentials, sessions, and recovery methods after an incident.

**Relying Party, abbreviated RP**, is the service accepting passkeys to authenticate accounts. **Passkey provider** manages storage and, if supported, synchronization of credentials. One organization may fulfill multiple roles, yet each role's privileges and secrets must still be kept distinct.

The models, states, and pseudocode in this lesson are illustrative design analyses. They are not standard WebAuthn APIs, do not establish an AAL assurance level, and do not substitute for checking policies applicable to a product.

## 2. “Passkey Recovery” Can Refer to Different Outcomes

### 2.1. Four Outcomes to Separate

| Outcome | What is actually accomplished | What cannot yet be inferred |
| --- | --- | --- |
| Reusing an active credential | An available authenticator generates valid authentication evidence | That all lost devices have been disabled |
| Restoring a credential copy | Provider or backup mechanism brings a stored credential back into a usable environment | That the user was granted an independent credential at the RP |
| Recovering account access | RP accepts evidence per policy then permits binding a new authenticator | That the old private key was recreated |
| Recovering encrypted data | Regaining keys or ability to decrypt application data | That signing back in alone suffices to read all old data |

For example, a user logs back into a note-taking service yet still loses the decryption key for private notes. The UI can accurately report that sign-in access was restored, while separately explaining the undecryptable data.

Conversely, a passkey synced to another machine may still be the same credential the RP already knew. More usable devices do not mean the RP gained an extra independent binding to revoke separately.

### 2.2. The RP Has No Button to Reset an Old Private Key

In the public-key authentication model, the RP uses the registered public key to verify evidence from the authenticator. The public key and credential ID are not backups of the private key.

With secure cryptography and implementation, the RP cannot compute the private key from the public key. RP database backups restore bindings and server-side state; they do not restore missing secrets on the authenticator.

If the only copy of an unrecoverable private key is lost, the ability to continue signing with that key is also lost. The remaining path, if supported by the product, is proving recovery authority to register another credential.

Designing a separate service that holds secret copies changes the key management model and trust boundaries. Never assume an RP holds such copies simply because the service supports passkeys.

## 3. Limits Depend on How Credentials Are Stored

### 3.1. Credential Bound to a Single Device

Consider a credential usable only on the original authenticator with no secret-recovery mechanism:

1. The authenticator breaks or is lost.
2. The RP still holds the public key and binding.
3. The user no longer has a device capable of producing an assertion with that credential.
4. Keeping the server-side RP data row does not recreate signing capability.

A pre-registered backup key lets the user authenticate with a different credential. Buying a same-model device after the incident does not bring back the old device's private key.

“Same provider account,” “same device model,” or “same user fingerprint” also does not automatically turn a new authenticator into a registered authenticator.

### 3.2. Backup-Eligible or Synced Credentials

Syncing can reduce the risk of losing access when one device breaks. It adds dependent conditions:

- The necessary credential copy was successfully saved or synced.
- The user still satisfies the provider's vault-unlock or recovery conditions.
- The new environment can use that provider and corresponding credential.
- The provider account has not been disabled in a way that blocks recovery.
- The credential remains accepted by the RP and meets current policy.

This list is an incident-analysis model, not a universal procedure across all providers. Different products use trusted devices, unlock secrets, recovery keys, or varying combinations of conditions.

Signing into a cloud account and decrypting a passkey vault are two capabilities that must be checked separately. Specifically, when the vault is protected by a secret the provider does not hold, resetting the account password may not suffice to open old data.

### 3.3. Multiple Credentials Do Not Guarantee Independent Redundancy

Suppose an RP has two credentials C1 and C2, yet both reside in the same vault P:

~~~text
Account at RP
    C1 -> vault P
    C2 -> vault P

Incident: user loses the ability to unlock vault P
Likely outcome: neither C1 nor C2 can be used
~~~

Two cryptographically independent credentials can still fail together due to a shared dependency. Two devices using the same vault can also lose access together if both require a lost recovery condition.

Therefore, redundancy design must identify **which event disables each access path**, rather than merely counting devices or rows in the passkey list.

## 4. Backup Flags Provide Signals, Not Recovery Guarantees

WebAuthn defines two flags in authenticator data:

| BE | BS | Meaning |
| --- | --- | --- |
| 0 | 0 | Single-device credential |
| 1 | 0 | Backup-eligible credential, not currently reported backed up |
| 1 | 1 | Backup-eligible credential, reported backed up |
| 0 | 1 | Invalid combination |

BE is a fixed property of the credential; BS can change. The RP must process values from protocol-verified responses. [W3C WebAuthn, Credential Backup State](https://www.w3.org/TR/webauthn-3/#sctn-credential-backup)

From a recoverability design perspective, a single BS observation does not fully answer:

- Whether the user still knows the secret needed to open the backup.
- Whether the provider permits recovery in the specific incident.
- Whether the new device is compatible with that credential vault.
- How long it will take the user to regain usability.
- Whether the credential copy is currently outside the user's control.

Do not use a `backed_up = true` column to display “account recovery guaranteed.” A protocol signal and a service guarantee are two conclusions with different scopes.

An unrefreshed historical record also does not reliably describe the current state of the passkey vault. Historical info can assist when advising on backup setup, but is insufficient to grant recovery authority on its own.

## 5. Provider Dependencies and Recovery Loops

### 5.1. Recoverability Has Multiple Layers

~~~mermaid
flowchart TD
    A["Want to access account at RP"] --> B["Need accepted credential"]
    B --> C["Credential remains on usable device"]
    B --> D["Credential in sync vault"]
    D --> E["Need to open or recover vault"]
    E --> F["Need provider trust conditions"]
    A --> G["Or use recovery branch at RP"]
    G --> H["Need policy-accepted evidence"]
~~~

The diagram illustrates potential dependencies. It does not require every sign-in to contact the provider; a credential already present and usable on a device can continue working even while a sync service is experiencing an outage.

The RP controls its own recovery branch, yet typically lacks authority to bypass another provider's decryption or vault recovery conditions.

### 5.2. Recovery Loops Between Email and Passkey Vault

Example of a problematic setup:

~~~text
To open vault P:
    need verification code sent to email E

To sign in to email E:
    need passkey only inside vault P

Only device lost:
    no usable credential copy remains outside the loop
~~~

Both P and E have “recovery” features, yet their combination can still leave no starting point.

A recovery code stored inside the very locked vault provides no escape path either. A backup path is only useful if the user can reach it during the incident it is meant to address.

When guiding setup, products should help users check one concrete question: “If I lose access to this vault, where do I get the required evidence?” Never ask users to send storage locations or actual secrets to support staff.

### 5.3. Provider Recovery Can Widen Incident Scope

If a vault holds passkeys for many RPs, unlocking the vault can affect many accounts. Conversely, changing a credential at one RP does not address vault unlock privileges or credentials at other RPs.

NIST dedicates guidance to protecting the sync fabric, including access control and risks from restoring access to the sync environment. [NIST SP 800-63B-4, Syncable Authenticators](https://pages.nist.gov/800-63-4/sp800-63b/syncable/)

Accordingly, when vault compromise is suspected, remediation scope must include the sync source. Merely creating a new passkey and letting it flow into a vault still controlled by someone else can recreate the attacker's access path.

## 6. Limits of Device Switching and Ecosystem Migration

### 6.1. Cross-Device Authentication Needs a Usable Credential

FIDO describes cross-device authentication as using a passkey on one device to sign in on another device, possibly via a QR flow. This uses an existing credential, rather than recreating lost secrets. [FIDO Alliance, Passkeys — Cross-Device Authentication](https://fidoalliance.org/passkeys/)

Design consequences:

- If all devices holding the credential are unusable, a new QR code does not supply missing evidence.
- A sign-in via phone does not prove the laptop received a copy of the passkey.
- After signing in on a new device, binding a new credential still requires appropriate authenticator-management authority.
- Users need clarity on which account they are authenticating and what action they are approving.

### 6.2. Protocol Standards Do Not Guarantee All Vaults Exchange Data

An RP supporting WebAuthn and a vault supporting passkey import or export are two different capabilities. Portability also depends on provider, platform, version, credential type, and organizational policy.

If a product offers migration features, verify both export and import directions. Do not use one provider's guide to promise that every passkey transfers across every ecosystem.

For credentials lacking a suitable migration path, users may need to use a remaining valid access path to register a credential in the new environment. If that access path is also lost, switching phones becomes an account recovery problem.

### 6.3. Usage Errors Do Not Mean Lost Secrets

Not seeing a passkey in the UI can stem from:

- Selecting the wrong vault or wrong account.
- The current client lacking support for the required transport.
- Device or organizational policy blocking that method.
- The RP requiring a characteristic the authenticator does not meet.
- The credential having been revoked at the RP.

Error messages must guide users to identify the incident type before initiating security changes. A single timeout is no basis for automatically deleting credentials, dropping user verification, or immediately falling back to a weaker branch.

## 7. The RP Sees Cryptographic Evidence, Not Full Control History

### 7.1. Limits of a Valid Assertion

The server-side verifier checks conditions like challenge, RP ID, origin, signature, and user presence or verification requirements. Verification must follow protocol and actual policy; a frontend-sent success flag does not replace the verifier. [Google for Developers, Server-side passkey authentication](https://developers.google.com/identity/passkeys/developer-guides/server-authentication)

Afterward, the system still decides which privileges to grant. For instance, a valid assertion for C1 may suffice for normal login yet require freshness, incident-status, and policy checks before replacing all recovery methods.

Specifically, when two parties can both use the same credential that slipped outside control, a valid signature does not distinguish which party is the rightful account owner.

### 7.2. User Verification Does Not Re-Identify the Account Owner

In recovery design, separate:

- **Verification at the authenticator:** the operator satisfies the local unlock mechanism.
- **Authentication with the RP:** a credential with a valid binding satisfies the ceremony.
- **Recovery authority verification:** evidence accepted by policy for the intended action.
- **Human identity proofing:** linking the requester to an established identity, if the service has such a model.

One cannot take “unlocked with biometrics” and auto-fill every remaining conclusion.

For example, an actor who hijacked vault unlock access and brought the credential onto their device can satisfy that device's local unlock step. The RP must address the credential-control incident; demanding another touch or unlock does not fix the root incident.

### 7.3. Metadata Does Not Replace Account Authority Evidence

User-assigned passkey names, transport types, or model names can help select credentials or explain incidents. They do not grant authority to alter bindings.

Similarly, hardware properties of a new authenticator may matter for credential-acceptance policy. Possessing policy-compliant hardware does not prove the holder has authority to add a credential to the target account.

For environments needing stronger proven device properties, suitable evidence sources and verification methods must be designed. Never turn descriptive metadata into identity conclusions.

## 8. Limits of Substitute Evidence

### 8.1. Communication Channels Only Prove Their Own Scope

| Fact | Conclusion it can support | Missing conclusion |
| --- | --- | --- |
| Receiving a code at established email | Currently has access to that email channel | Channel is uncompromised and sufficient for the full action |
| Verifying a newly self-entered email | Can reach the new email | Relationship to the old account |
| Answering public information | Knows facts about the account | Has authority to manage the account |
| Holding an old session | Can present a still-accepted session secret | Session is unstolen and authorizes replacing authenticators |
| Presenting a valid recovery code | Holds evidence under the code-issuing branch | Satisfies the entire combination required by policy |
| Providing a real ID photo | May provide evidence of an identity | That identity binds to the target account on a trustworthy basis |

A short-lived email link can still be used by someone who hijacked the email. Anti-replay prevents token reuse; it does not re-verify who controls the channel.

Likewise, bundling multiple questions derived from the same exposed data does not create independent evidence sources.

### 8.2. “Submit ID Documents to Reclaim the Account” Cannot Always Apply

Pseudonymous accounts may never have been linked to a legal identity. Submitting documents post-incident may prove a person exists, yet fails to prove that person owns the disputed pseudonymous account.

NIST distinguishes recovery via pre-arranged methods from repeating identity proofing. The reproofing branch must tie back to a previously established identity; accounts never identity-proofed lack this reproofing path. [NIST SP 800-63B-4, Account Recovery](https://pages.nist.gov/800-63-4/sp800-63b/events/#recovery)

In specific products, enterprise admin authority or legal processes may create another authority source. That source must be explicitly described and controlled, rather than disguised as a passkey assertion or routine recovery.

### 8.3. Manual Review Has Limits

Support staff can examine records, spot contradictions, and act within authority. They cannot fabricate certain ownership out of a persuasive story alone.

Two reviewers looking at the same weak fact can reduce the risk of one person bypassing procedure. That organization does not turn weak data into stronger evidence of account ownership.

Policy must include outcomes such as “insufficient evidence” or “cannot recover via supported methods.” Time pressure, customer value, and urgency displayed by the requester do not create authority to register a new passkey.

## 9. Limits of Assurance Levels and Post-Recovery Privileges

### 9.1. Successful Recovery Must Be Interpreted Under Selected Policy

An account may allow reading ordinary content after a recovery branch, while requiring additional conditions before changing organization ownership, modifying payout details, or managing privileged credentials.

Permissions must be defined during design. Never let the frontend infer that a `recovered` state implies all sensitive actions are permitted.

If a weak replacement path allowed adding the requester's passkey, that new passkey can work cleanly per protocol in later logins. However, the flawed enrollment authorization origin still persists.

Asking that person to authenticate again with that exact newly issued passkey does not re-verify original account ownership.

### 9.2. The Label “Passkey” Does Not Establish AAL

NIST requires AAL3 to use non-exportable private keys and disallows syncable authenticators at that level. Satisfying a single isolated property is not enough to claim the entire flow achieves AAL3. [NIST SP 800-63B-4, Authentication Assurance Levels](https://pages.nist.gov/800-63-4/sp800-63b/aal/#aal3)

For recovery, evaluate separately:

1. Which evidence permits initiating and completing recovery.
2. Which properties of the new authenticator are verified.
3. Which conditions the new authentication ceremony satisfies.
4. What privileges and usage conditions the issued session holds.
5. What sensitive actions additionally require.

If a product defines internal risk tiers like “standard” and “privileged,” use their exact names. Never relabel them AAL2 or AAL3 without fully evaluating the requirements of that framework.

## 10. Revoking a Credential Has Narrower Scope Than “Wiping Device Access”

### 10.1. A Synced Credential Can Be Used from Many Places

Consider C1 used on both a phone and a laptop via the same synced credential copy:

~~~text
RP:
    C1 -> public key PK1 -> account A

Usage environments:
    phone capable of using C1
    laptop capable of using C1

Revoking C1 at RP:
    RP rejects C1, regardless of which environment sent the assertion
~~~

From the bare C1 binding, the RP does not have a distinct credential ID for each physical copy. Without an additional trustworthy mechanism to distinguish devices, a product cannot promise “revoke only the copy on the lost phone” by updating one shared credential row.

Session metadata or device management mechanisms may add action scope, yet each mechanism's real capabilities must be evaluated. Never infer per-copy revocation from the fact that a credential is syncable.

### 10.2. Revocation Planes Must Be Handled Separately

| Operation | Direct scope | What else must be examined |
| --- | --- | --- |
| Revoke binding at RP | RP stops accepting credential | Already-issued sessions and tokens |
| Delete passkey entry in a vault | Changes data per vault mechanism | Binding status at RP and other copies |
| Sign out provider account on device | Changes privileges at provider | Application sessions and credential validity at RP |
| Revoke a session | Prevents continued use of that session per server mechanism | Re-login paths via still-active credentials |
| Replace passkey at RP A | Changes authentication means at A | Credentials at RP B, RP C, and sync source |

The product must accurately describe enforced effects, including propagation delays. An access token still accepted at another service can remain valid if the architecture only checks signatures and expiration without checking revocation state.

### 10.3. Recovery Does Not Reclaim Exposed Data

If an actor downloaded content, exported secrets, or created other access grants before the incident was blocked, replacing passkeys does not take back the data copies they already hold.

Handling scope may cover refresh tokens, API keys, authorized apps, recovery channels, and new credentials that appeared during the compromise window. Each type must be inspected according to incident evidence and policy.

Once there is evidence of credential exposure, do not delay disabling acceptance just to wait for the user to finish replacement enrollment. Loss-reporting and revocation authority must still be verified to stop outsiders from locking victims' accounts.

## 11. Account Recovery Does Not Guarantee Recovering Encrypted Data

An application may use data keys wrapped by a separate secret or an authenticator-bound mechanism. In that model, there are two questions:

~~~text
Who does the server allow to access the account?
Who can decrypt stored data?
~~~

The server can solve the first question via a recovery workflow while still lacking cryptographic material to solve the second.

Design must determine upfront:

- Where data keys are generated, held, and backed up.
- Whether recovery keys, decryption-sharing, or approved escrow exist.
- Through what mechanism adding a new authenticator can unlock old data.
- Whether resetting the encryption vault destroys old content.
- At what point users must be warned about data loss.

This is part of application encryption design, not an automatic feature of WebAuthn recovery flows.

If all decryption key copies and valid recovery paths are lost, the product must reflect potential permanent data loss. Never promise “support will unlock everything” when the security model does not permit it.

## 12. Designing Decisions Under Recovery Limits

### 12.1. Classifying by What Remains Available

| Situation | Appropriate handling | Limit to uphold |
| --- | --- | --- |
| Compliant credential remains | Re-authenticate, manage methods under authority | Check credential and session remain accepted |
| Only sync lost, local credential still usable | Use supported local path | Do not assume account reset is needed |
| Provider vault recovery needed | Direct to corresponding official process | RP cannot bypass vault conditions itself |
| Supported recovery evidence exists | Handle per defined branch and scope | Do not drop other required evidence components |
| Verification dependency failing | Wait, controlled retry, or use another supported branch | Do not accept by default when verification fails |
| No eligible evidence remains | Keep insufficient state or close per policy | Do not add credentials merely because no easier option exists |
| Grounds that vault or device is compromised | Combine recovery with incident response | Do not treat replacing one passkey as ending all risk |

### 12.2. Illustrative State Model

~~~mermaid
stateDiagram-v2
    [*] --> REQUESTED
    REQUESTED --> COLLECTING_EVIDENCE
    COLLECTING_EVIDENCE --> WAITING_FOR_DEPENDENCY: Required service unavailable
    WAITING_FOR_DEPENDENCY --> COLLECTING_EVIDENCE: Verification available again
    COLLECTING_EVIDENCE --> RECOVERY_AUTHORIZED: Sufficient evidence per policy
    COLLECTING_EVIDENCE --> CANNOT_RECOVER_UNDER_POLICY: No supported branch satisfied
    RECOVERY_AUTHORIZED --> REPLACEMENT_PENDING
    REPLACEMENT_PENDING --> COMPLETED: Valid checks and commit
    RECOVERY_AUTHORIZED --> EXPIRED
    REPLACEMENT_PENDING --> EXPIRED
    COMPLETED --> [*]
    EXPIRED --> [*]
    CANNOT_RECOVER_UNDER_POLICY --> [*]
~~~

`REQUESTED` only means the request was received. It grants no authority to view passkey lists, lock the account, or change contact channels.

`WAITING_FOR_DEPENDENCY` differs from concluding the requester is ineligible. Switching to another branch requires that branch to have a pre-approved policy.

`CANNOT_RECOVER_UNDER_POLICY` is a case outcome under current policy and available evidence. This outcome does not prove the requester is definitely an attacker; legitimate users can also lack remaining accepted evidence.

Internal states can be more detailed than public responses. Before verifying authority, responses should avoid disclosing account existence, passkey types, or established recovery methods.

### 12.3. Decision Pseudocode

~~~text
evaluateRecovery(case, now):
    if case is no longer valid:
        return EXPIRED

    if a usable credential exists and satisfies action policy:
        require authentication via valid ceremony
        continue authorized authenticator-management branch

    if mandatory verifier is unavailable:
        return WAITING_FOR_DEPENDENCY

    verify evidence bound to exact account, case, purpose, and expiration
    evaluate conditions of supported recovery branch

    if evidence is insufficient:
        return NEED_MORE_ACCEPTED_EVIDENCE

    if no branch can be satisfied under policy:
        return CANNOT_RECOVER_UNDER_POLICY

    create limited recovery authority for the exact action
    return RECOVERY_AUTHORIZED
~~~

The pseudocode illustrates business decision ordering. It does not yet include the WebAuthn verifier, transactions, concurrency handling, or secret storage of a complete implementation.

Do not use a low risk score as an automatic substitute for mandatory evidence. A familiar IP or device looking like an old device can inform assessment, yet spoofing, sharing, or compromise must still be considered.

## 13. Risk-Reduction Measures and Each Measure's Limits

### 13.1. Single-Use Tokens Protect Using Already-Granted Authority

In a recovery design, a short-lived token can convey authority to continue a case or register a replacement credential. The token must bind to account, case, purpose, and expiration; consumption must prevent replay and handle concurrency.

OWASP recommends recovery tokens have secure randomness, secure storage, expiration, and single use. That guidance targets password resets; applying it to passkey recovery must preserve the new flow's explicit authorization model. [OWASP, Forgot Password Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Forgot_Password_Cheat_Sheet.html)

Limit to remember: a good token protects an issued decision, yet cannot fix a flawed authorization decision made upfront.

For example, if the system sends a token to a new email self-entered by an outsider, making the token longer or expiring faster still does not prove a relationship to the target account.

### 13.2. Waiting Periods Create Detection Opportunities

A waiting window can help the account owner receive alerts or operations teams review signals. It does not generate additional evidence about the requester on its own.

Policy must specify:

- When the waiting period starts counting.
- Whether changing evidence or candidate requires re-evaluation.
- Who has authority to dispute, pause, and reopen the case.
- What remaining conditions are needed to complete after the waiting period ends.

Never transition from “insufficient evidence” to “verified” merely because a timer expired.

### 13.3. Notifications Depend on Still-Trusted Channels

Sending alerts can help detect unauthorized recovery. If email resides on the lost device or the email itself was hijacked, the legitimate owner might miss the alert while the attacker reads it.

Therefore, successful notification delivery does not equate to user approval. Dispute mechanisms must also be protected so outsiders cannot cancel or lock legitimate cases.

### 13.4. Rate Limits Reduce Abuse, Not Verify Account Owners

Rate limits by account, request source, case, and verification cost curb brute-forcing, spam, and overload. Design must avoid letting an external source exhaust limits in a way that locks out the account owner for extended periods.

A request passing a CAPTCHA or staying below rate limits is still just a request. Anti-bot outcomes do not replace recovery authority evidence.

### 13.5. Verifying the New Credential Only Proves Usability

A design may require an assertion with the newly registered credential before activation. This step catches usability errors, yet unauthorized actors can also successfully use a passkey they created.

Before commit, re-verify at least:

- Recovery authority remains valid and properly scoped.
- Candidate is the credential registered, verified, and approved for this case.
- Account and credential versions have not changed outside decided terms.
- No incident or authoritative hold requires re-evaluation.
- Authority consumption, credential activation, and outcome persistence are consistent.

A recovery session only needs privileges serving that flow. Never pre-issue a full application session letting the requester enter settings pages and bypass remaining conditions.

## 14. UI and Support Must Reflect Actual Capabilities

### 14.1. Promises That Need More Accurate Wording

| Misleading phrasing | More accurate phrasing |
| --- | --- |
| “Passkeys can always be recovered when you lose your phone” | “Regaining access depends on usable passkeys or recovery methods you have set up” |
| “Backed up, so your account is definitely safe” | “Credential is reported backed up; verify you still meet conditions to use or recover your vault” |
| “Scan QR to recreate a lost passkey” | “Use an active passkey on another device if this method is supported” |
| “Deleting a passkey signs out all devices” | “This credential will stop being accepted; sessions and tokens are handled per displayed scope” |
| “Setting a new passkey restores all data” | “Sign-in access and data decryption capability may require separate steps” |
| “Send ID documents and support will unlock the account” | “Support will review methods and evidence accepted under policy” |

### 14.2. Guidance While Access Still Exists

Reducing access-loss risk can start before an incident:

1. Help users understand where their passkeys are managed.
2. Explain which backup paths are set up and their scope.
3. Encourage testing backup usability under safe conditions.
4. Remind users to check shared dependencies across email, passkey vaults, and recovery codes.
5. Clearly disclose cases where the product does not support recovery.

Testing backups should never require deleting the primary method. Never collect private keys, device PINs, or raw recovery codes into support tickets merely to prove the user “prepared.”

### 14.3. What Support Can Still Do When Recovery Is Not Possible

A case lacking sufficient evidence can still be supported by:

- Explaining which methods the product actually accepts.
- Distinguishing compatibility bugs, provider failures, and lost authentication methods.
- Directing to official provider procedures without collecting vault secrets.
- Taking incident reports and applying measures within authorized scope.
- Explaining the outcome and appeal or evidence-addition paths if policy allows.

There is no guarantee every case will succeed. One can guarantee clear workflows, data protection, and consistent application of criteria.

## 15. Applied Examples

### 15.1. Phone Lost, Credential Remains on Laptop

Minh has C1 synced and still usable on a trusted laptop. When the phone is lost, Minh signs in using C1 on the laptop.

The remaining sign-in capability gives Minh an authentication path. It neither proves the phone lost the ability to use the credential nor revokes sessions on the phone.

If the incident decision requires revoking C1, the RP must explain the impact across all authentications using C1. Minh may need to set up another credential under valid authority before or during replacement, depending on urgency and policy.

When exposure is substantiated, disabling acceptance must roll out promptly; re-registration convenience is no reason to leave an exposed credential active.

### 15.2. Loss of All Paths to the Same Vault

Lan has two devices and two credentials at the RP, yet all depend on vault P. Both devices become unusable; Lan also lost the secret needed to recover P.

The RP holds only public keys. Lan has no other accepted recovery method and the account was not bound to a reproofable identity.

In this model, the RP lacks sufficient evidence to distinguish Lan from someone else knowing public account facts. The outcome may be unrecoverable under policy, even though Lan is the genuine owner.

Adding review steps or extending waiting periods does not conjure missing cryptographic paths or evidence.

### 15.3. Passkey Vault Compromised

Ha discovers an actor gained access to use the vault containing C1. Ha still keeps an independent registered backup key C2 at the RP.

Handling flow to consider:

1. Use C2 and required conditions to verify management authority.
2. Disable affected credentials per incident decision.
3. Inspect sessions, tokens, recovery channels, and newly added credentials during the suspected compromise window.
4. Restore control of the vault or choose a new storage location accepted by policy.
5. Register a replacement credential through valid authority and verify usability.

If only step 5 is performed and the new credential lands back in the still-compromised vault, the actor may retain an access method. Recovering the credential at the RP and restoring the vault's trust boundary must be coordinated.

## 16. Scenarios to Verify During Implementation

| Scenario | Expected outcome |
| --- | --- |
| Only public key remains, sole private key lost | No capability to recreate private key from RP data |
| BE equals 1, BS equals 0 | Do not display as backed up or guaranteed recoverable |
| BE equals 0, BS equals 1 | Invalid response handled per protocol verifier |
| BS was once 1, but user lost vault unlock conditions | Do not treat backup signal as proof of successful recovery |
| Two credentials depend on one locked vault | Recognize shared dependency rather than counting as two usable paths |
| Vault and email form a recovery loop | Guidance reflects there is no starting point |
| Sync service failing, yet local credential remains usable | Still evaluate valid local authentication path |
| No usable credential remains, user scans a new QR | Do not automatically grant account authority |
| Newly self-entered email verified | Insufficient to replace old account's binding |
| ID documents provided, yet account lacks matching identity link | Do not automatically conclude account ownership |
| Valid assertion using a revoked credential | Rejected due to binding state |
| One credential used across multiple devices | Revocation reflects credential scope; do not promise revoking a single copy |
| Credential revoked, yet old access token remains valid | Enforce designed session/token mechanism and publish actual limits |
| New credential added into still-compromised vault | Do not mark incident root cause resolved |
| Waiting period expired, yet evidence remains missing | Do not automatically grant recovery authority |
| Mandatory verification provider failing | Wait or use another valid branch; do not accept by default |
| Two requests both use recovery token | Take effect only once within granted scope |
| Candidate changed after authority issued | Re-verify binding and decision against matching revision |
| Only login restored, data decryption key still lost | Display account access and data readability separately |
| Requester lacks sufficient evidence | Do not leak account details and do not issue full session |
| Logs and tickets inspected | Contain no PINs, private keys, session secrets, or raw recovery tokens |

## 17. Key Takeaways

- Passkeys support strong authentication; recoverability still depends on key storage models and substitute evidence.
- Public keys at the RP are not private key backups, and RP data backups do not recreate lost secrets.
- Syncing protects against some device losses while adding dependencies on vaults, unlock conditions, and provider workflows.
- Device counts, credential counts, and backup path independence are distinct quantities.
- Backup flags, valid assertions, and single-use tokens each have their own proof scope.
- Credential revocation, session revocation, vault re-securing, and encrypted data recovery must each be handled within their own scope.
- When all supported paths are lost, being unable to recover can be a real boundary of the chosen model. Products must explain that boundary before incidents and apply consistent processes when incidents occur.
