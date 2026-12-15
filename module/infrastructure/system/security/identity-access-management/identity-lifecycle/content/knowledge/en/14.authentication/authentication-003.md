# Authenticators in Authentication and the IAM Identity Lifecycle

## 1. What is an Authenticator?

In **Identity and Access Management (IAM)**, an *authenticator* is **a means or secret that a subject controls and uses to prove control over an identity during authentication**. An authenticator can be a password, OTP generator device, authenticator app, FIDO2 security key, passkey, smart card containing cryptographic keys, or a private key managed by a workload.

For example, when Linh logs into a system via an **Identity Provider (IdP)**:

1. Linh declares her identity or selects an account.
2. The IdP requests one or more authenticators that have been **bound to Linh's identity**.
3. Linh uses the authenticator to respond to the challenge.
4. The IdP checks the evidence, authenticator status, and login policy.
5. If all conditions pass, the IdP creates a session or issues authentication data for applications using **Single Sign-On (SSO)**.

Here, the **authenticator is the means used to prove**, whereas **authentication** is the process of verifying the evidence and deciding whether to accept the login. Within the identity lifecycle module, the goal is to know how to enroll, bind, govern, verify, and revoke authenticators across employee **Joiner–Mover–Leaver** events.

### Distinguishing commonly confused concepts

| Concept | Meaning | Example |
| --- | --- | --- |
| **Identity** | Digital identity record managed by IAM | Employee Linh's identity |
| **Authenticator** | Means/secret for a subject to prove control | Passkey or OTP device |
| **Authentication factor** | Category of evidence represented by the authenticator | Knowledge, possession, biometric characteristic |
| **Credential** | Information linking an identity to an authenticator or proving access, depending on context | FIDO public key record, certificate, hashed password |
| **Verifier** | Component verifying authentication evidence | IdP, authentication server |
| **Authentication assertion** | Message confirming an authentication event to a relying party | OIDC ID token or SAML assertion |
| **Access token** | Credential for requesting access to an API/resource server | OAuth access token |
| **Authorization** | Decision on which actions are allowed on which resources | Allowed only to read Project A reports |

Someone can **authenticate successfully** yet still be denied access to a resource. Conversely, a system may hold valid entitlements yet must deny login because the authenticator was revoked or fails MFA policy.

## 2. Three Authentication Factor Groups and Their Limits

Factors are commonly divided into:

| Factor | Security Question | Examples | Typical Risks |
| --- | --- | --- | --- |
| **Something you know** — knowledge | What secret does the user know? | Password, standalone PIN used for authentication | Phished, leaked, reused, or guessed |
| **Something you have** — possession | What object/key does the user control? | FIDO2 key, phone holding keys, OTP device | Lost device, unauthorized handoff, secret cloning in some designs |
| **Something you are** — biometrics | What characteristic of the user is verified? | Fingerprint, face on supported devices | Error rates, sensor spoofing, privacy, hard to change if data leaks |

**Multi-Factor Authentication (MFA)** requires evidence from **at least two independent factors** by authentication design. Using a password plus a security question still typically belongs to *something you know*, and does not become MFA. Two OTP codes generated on two apps also do not necessarily represent two different factor types.

With **passkeys/WebAuthn**, a device possessing a private key and requiring **user verification** via PIN or local biometrics can provide multi-factor authentication depending on authenticator characteristics and verifier policy. If only possession of the key is used **without requiring user verification**, it should not by default be recorded as satisfying MFA. Inspect the actual properties of the authentication event rather than inferring from the label "passkey."

**Biometrics** are typically used to unlock an authenticator on a device. Simply seeing an app display a fingerprint prompt does not prove a remote system was authenticated using a phishing-resistant protocol; one must examine the entire flow, device, keys, challenge, and what the verifier validates.

## 3. Common Types of Authenticators

| Type | Usage | Strengths | Limits and Notes |
| --- | --- | --- | --- |
| **Memorized secret** | User enters a password or passphrase | Ubiquitous, requires no specialized hardware | Vulnerable to phishing/reuse; needs rate limiting, secure storage |
| **TOTP/HOTP OTP app** | App or device generates one-time codes | Can serve as an additional factor without SMS | Codes can be phished in real time; needs replay protection |
| **SMS/voice OTP** | Code sent to a phone number | Easy to deploy for some user groups | SIM swap, number porting, interception, network dependency; not phishing-resistant |
| **Push authenticator** | Device notifies request, user approves | Convenient experience | Push fatigue and accidental approval; should verify context/challenge |
| **FIDO2/WebAuthn security key** | Private key signs challenge bound to RP/origin | Phishing-resistant when properly deployed and verified | Requires lost-key plan, backup enrollment, UV check when policy requires |
| **Platform passkey** | WebAuthn key used on device/synced by provider | Convenient, asymmetric keys, origin-bound phishing resistance | Requires understanding sync type, device management, recovery, and UV properties |
| **Smart card/digital certificate** | Proves possession of private key via suitable protocol | Hardware-backed key protection, meets high policies | Requires PKI governance, certificates, revocation, drivers, and hardware |
| **Recovery code** | Recovery code issued at enrollment | Assists when primary authenticator is lost | Must be stored and used very restrictively; not a default weak fallback |

Do not rank all authenticators in one simplistic order for every scenario. Consider **required assurance level, phishing resistance, key protection, availability, recoverability, deployment cost, and user population**.

### 3.1. Passwords

A password is a *memorized secret*. Verifiers should not store plaintext passwords; they must use dedicated salted password hashing with suitable configuration, alongside brute-force controls and breached-password detection. Password reset flows must verify the right subject, as attackers often seek takeover through **account recovery** rather than just the login page.

Passwords can be a component of MFA, yet **are not phishing-resistant**: users can still be tricked into entering them on spoofed sites.

### 3.2. OTP and push

With TOTP, the authenticator and verifier typically share a secret, generating codes based on time. With HOTP, codes are counter-based. Verifiers must enforce acceptance windows, attempt limits, code reuse prevention, and protection of verification secrets. OTP codes can be relayed immediately by an attacker to the real site and therefore **are not considered phishing-resistant**.

Simple push approvals with an "Approve" button carry the risk of users approving out of persistent annoyance. Variants requiring users to enter a displayed number or confirm login context can reduce accidental approvals, yet **do not automatically achieve phishing resistance equivalent to WebAuthn**.

### 3.3. FIDO2/WebAuthn and passkeys

With WebAuthn, the authenticator creates or uses an **asymmetric key pair** for a relying party (RP). The RP stores the public key, while the private key is protected by the authenticator. At login, the authenticator signs the challenge and appropriate context data; the RP validates the signature, challenge, RP ID/origin, and policy conditions.

Phishing resistance stems from **binding to the RP/origin and a verified challenge protocol**, not merely because the user used a fingerprint. A spoofed site with a different origin cannot ask the authenticator to produce valid evidence for the real RP if WebAuthn conditions are properly enforced.

Passkeys can be **bound to a single device** or **synced across devices** depending on the authenticator and ecosystem. These two types have different operational and recovery characteristics. When policy mandates keys reside in managed hardware or remain non-exportable, verify the appropriate authenticator type; do not rely on the display name "passkey."

## 4. Authentication Flow and the Role of the Authenticator

~~~mermaid
sequenceDiagram
    participant U as User
    participant Auth as Authenticator
    participant IdP as IdP / Verifier
    participant App as App / RP
    U->>App: Request login
    App->>IdP: Redirect to authenticate via SSO
    IdP->>IdP: Check account and policy
    IdP-->>U: Request evidence / challenge
    U->>Auth: Unlock or use authenticator
    Auth-->>IdP: Protocol-compliant authentication evidence
    IdP->>IdP: Verify evidence, status, and assurance level
    IdP-->>App: Authentication result / assertion
    App->>App: Verify assertion, create session
    U->>App: Request resource
    App->>App: Check permission at resource
~~~

The diagram illustrates logical responsibilities, not actual OIDC/SAML/WebAuthn configurations. **An authenticator is not an application access token.** A FIDO2 key proves key control at login; subsequently issued tokens and sessions have their own lifecycles requiring separate governance and revocation during Leaver.

## 5. Three Critical Security Properties of an Authenticator

### 5.1. Phishing resistance

*Phishing resistance* is the ability of an authentication method and protocol to prevent login evidence from being relayed through a spoofed verifier to log into the real verifier. Passwords, OTPs, and many push flows lack this property; WebAuthn with proper RP ID/origin checks can provide it.

**MFA does not automatically mean phishing-resistant MFA.** A policy checking only "two steps completed" may accept password + OTP, even though both can be phished in real time.

### 5.2. Protection of the secret or key

An authenticator must protect the material needed to prove control: password, OTP seed, or private key. Assess whether keys can be exported, are hardware-protected, are synced, and whether device loss or account sync shifts trust boundaries.

### 5.3. Binding to the right identity

A strong authenticator **mistakenly bound to the wrong account** still causes severe incidents. IAM must govern *binding* between identity/account and authenticator via authoritative verification processes, storing status and change history. Never use email or device name as sole proof that an authenticator belongs to the right subject.

## 6. Authenticator Binding: Linking the Means to the Identity

**Authenticator binding** is the process of establishing and recording that an authenticator is permitted to authenticate a specific account/identity. This step is sensitive because if an attacker manages to add their own authenticator to a victim's account, they can retain login access even after a password change.

A typical enrollment flow:

1. **Verify identity and eligibility:** HRIS or sponsor confirms the subject; IdP/IAM links the right identity to the account.
2. **Verify the requester:** require an appropriately authenticated session, step-up, bootstrap workflow, or approved out-of-band identity proofing.
3. **Register authenticator:** generate or import required data per protocol; for WebAuthn, receive and verify credential public key; for TOTP, protect the shared seed.
4. **Verify proof of possession:** the authenticator must complete an authentication/registration challenge to prove usability.
5. **Evaluate policy:** is this authenticator type allowed for this role, organization, and risk level? Is user verification or attestation required?
6. **Persist relationship:** link credential ID to account, authenticator type, policy, state, timestamp, and approval source.
7. **Notify and audit:** inform the subject about the new authenticator via an appropriate channel; log the event to detect unauthorized changes.

**Attestation** can be used in some deployments to evaluate authenticator type or properties, but not every environment requires or can rely on attestation. Avoid treating missing attestation as an absolute failure if policy permits authenticators that do not provide it.

## 7. Authenticator Lifecycle: From Issuance to Revocation

Do not treat an authenticator as a set-and-forget onboarding configuration. It has its own lifecycle tied to identity and device status.

~~~mermaid
flowchart TD
    A["HR source / verified identity"] --> B["Select method per policy"]
    B --> C["Enrollment and binding"]
    C --> D["Verify possession / user verification"]
    D --> E["Authenticator ACTIVE"]
    E --> F["Usage and monitoring"]
    F --> G{"Change event?"}
    G -->|"No"| F
    G -->|"Lost device / suspected exposure"| H["Suspend or revoke"]
    G -->|"Device / policy change"| I["Verified replacement enrollment"]
    G -->|"Mover / Leaver"| J["Re-evaluate scope and status"]
    I --> E
    J -->|"Still valid"| E
    J -->|"No longer valid"| H
    H --> K["Unbind, revoke sessions/tokens if needed"]
    K --> L["Reconciliation and audit"]
~~~

Illustrative statuses may include *PENDING_BINDING*, *ACTIVE*, *SUSPENDED*, *REVOKED*, and *REPLACED*. Actual states depend on the system, yet it must clearly define **when the verifier must deny** and block revoked authenticators from continuing to authenticate.

### Replacement does not automatically inherit trust

If an employee changes phones, removing the old authenticator and adding a new one must be checked according to risk. Do not allow changing a phone number or adding a passkey solely through an email link significantly weaker than the active authentication method without extra safeguards.

## 8. Authenticators in Joiner–Mover–Leaver

| Phase | Event | Required Actions for Authenticators |
| --- | --- | --- |
| **Joiner** | New identity verified, account provisioned | Select appropriate type, secure bootstrap, bind, verify operation, store recovery plan |
| **Mover** | Role, organization, or privilege change | Re-evaluate MFA, phishing resistance, and device requirements; perform step-up or issue compliant authenticator |
| **Leaver** | Employment relationship ends | Disable account per policy, revoke org-managed bindings/credentials, and handle live sessions/tokens |
| **Lost/stolen** | Device misplaced or suspected compromise | Lock/revoke authenticator, review sessions and tokens, replace via verified flow |
| **Rehire** | Former member returns under new relationship | Re-verify identity and permissions; never auto-re-enable revoked authenticators/sessions |

### Joiner

For new hires, the requirement "enroll MFA" must include concrete criteria: was the person issued the right authenticator type, is binding complete, can they log in per policy, and **must a backup authenticator be enrolled**? Accounts created prior to start date can be prepared but must remain restricted until the permitted milestone.

### Mover

Suppose an engineer moves into a production infrastructure admin role. Having TOTP on a regular account **is insufficient to confirm** compliance with the new policy if the system requires phishing-resistant or managed hardware authenticators for privileges. The Mover flow must re-evaluate methods and, if needed, require additional enrollment before granting admin rights, while revoking old-privilege roles and sessions where policy requires.

### Leaver

When an employee leaves, locking the IdP account can block new authentications, yet **access tokens, refresh tokens, SSO sessions, or local app sessions** may remain valid. The Leaver flow must handle those layers at issuers and enforcement points, and verify revoked authenticators cannot re-authenticate.

If one person holds **two valid employment relationships** and only one ends, compute access scope per contract/organization before locking a shared identity. Do not mistakenly revoke valid access for the ongoing relationship.

## 9. MFA, Risk Policy, and Step-Up

Appropriate authenticators depend on **resource and action risk levels**. Logging in to read routine internal announcements may carry different requirements than approving payments, exporting sensitive data, or changing production configurations.

| Context | Illustrative Policy | What to Verify |
| --- | --- | --- |
| Routine internal app access | Risk-approved authenticator | Right subject, active binding |
| Sensitive data access | Appropriate MFA, device and session conditions | Not just stale claims; genuinely valid resource permissions |
| Privileged administration | Phishing-resistant method and step-up per policy | Authenticator, session, and privileged account meet requirements |
| Enrolling a new authenticator | Step-up or suitable identity proofing flow | Prevent takeover via enrollment |
| Recovery after losing all devices | Approved recovery process with audit | No weak shortcuts nullifying MFA |
| Workload calling API | Machine credential, short-lived key/cert, or federation | Right workload/owner/scope, not human OTPs |

**Step-up authentication** requests extra authentication when risk or action sensitivity increases. Applications may need to inspect authentication event attributes like login time, assurance level, or methods used. In OIDC, claims such as *amr*, *acr*, and *auth_time* can assist depending on IdP and integration contract, yet assurance should never be inferred from an undefined or unverified label.

## 10. Authenticator Validation at the Verifier

### 10.1. Passwords and OTP codes

Verifiers must rate-limit failed attempts, handle time drift or counter windows within accepted bounds, prevent OTP code replay where applicable, and protect verification data. Passwords must be hashed with dedicated password algorithms, salts, cost configurations, and suitable login defenses.

For TOTP, codes are derived from a secret seed shared with the verifier. If the seed leaks, an attacker can generate valid codes. Thus, seeds must be protected during enrollment, transit, storage, and replacement lifecycles; never log QR codes containing seeds or place seeds in documentation.

### 10.2. WebAuthn

For WebAuthn, the relying party must check **challenge, origin, RP ID, signature, credential ID, credential status, and user presence/user verification flags when required by policy**. Using proper protocol libraries and reliable RP ID configuration is essential.

Never validate only "signature is valid" while skipping origin/challenge: doing so can forfeit the protocol's phishing or replay resistance. Nor should **user presence** be conflated with **user verification**; the two signals carry different meanings.

### 10.3. Certificates and private keys

If using smart cards or client certificates, the verifier must check trust chains, intended key usage, validity periods, revocation status per policy, and proof that the person/device controls the private key. An unexpired certificate may still need rejection if revoked or no longer assigned to a valid identity.

## 11. Enrolling and Changing Authenticators Is a Sensitive Operation

Adding, deleting, or swapping authenticators can lead to account takeover if executed by an attacker. Controls are needed for:

- **Who can add or remove:** a subject who proved control, an authorized admin, or a valid recovery workflow.
- **Enrollment conditions:** require step-up or extra identity proofing when risk is high; do not rely solely on a stale old login session.
- **Change notifications:** notify the subject about new, removed, or replaced authenticators via an appropriate channel.
- **Safe cooling-off / hold window:** when suspicious changes are detected, enforce temporary lock, investigation, and confirmation procedures.
- **Separation of duties:** recovery support staff must not self-grant extra admin roles outside authorization flows.
- **Audit evidence:** record type, timestamp, binding method, approval, and status; never store secret keys or OTP codes.

An authenticator marked *ACTIVE* should carry evidence that enrollment completed properly per protocol. A record showing merely "enrollment link sent" does not prove the subject can actually use the authenticator.

## 12. Account Recovery and Lost Authenticators

**Account recovery** is a vital part of the authenticator lifecycle. If users lose a phone or security key, the organization needs a way to issue a replacement while preventing attackers from abusing recovery to bypass MFA.

| Scenario | Sound Approach |
| --- | --- |
| Trusted backup authenticator available | Use backup means per policy to verify and enroll replacement |
| Lost only device | Apply risk-appropriate recovery/identity proofing workflow with clear accountability |
| Signs of stolen device | Lock/revoke old authenticator, check sessions/tokens and anomalous activity |
| Phone number changed | Do not assume new number proves account ownership; verify per policy |
| Post-Leaver recovery | Perform only with valid justification and new Joiner/rehire flow; never auto-restore old access |

**The recovery path is often the weakest link if protected far less rigorously than primary login.** Do not restore access merely because a support caller knows full name, email, date of birth, or employee ID. Such details may be leaked or easily gathered.

Every recovery code, single-use link, or reset action needs expiration, retry limits, and revocation mechanisms where appropriate. Support personnel do not need to know users' passwords, OTP seeds, private keys, or recovery codes.

## 13. IdP, SSO, SCIM, and Their Relation to Authenticators

The **IdP** typically manages authentication methods and MFA policies, yet applications may maintain separate local authenticators or sessions. In **SSO**, an application receives authentication results from the IdP; it must verify issuer, audience, signature, expiration, nonce or state per protocol, and session security conditions.

**SCIM (System for Cross-domain Identity Management)** is widely used to provision and deprovision users/groups. **SCIM does not itself define enrolling, verifying, or revoking every authenticator.** An application may support SCIM to disable accounts while still retaining independent sessions, API keys, or authenticators requiring separate API/process handling.

| Component | Contribution to Authenticators | Limitations |
| --- | --- | --- |
| **HRIS / sponsor source** | Confirms person, status, start/end dates | Does not store evidence of every login |
| **IAM governance** | Orchestrates lifecycle, auditing, role-based policies | Needs actual verified outcomes from IdP/apps |
| **IdP / verifier** | Binds authenticators, checks challenges, MFA, state | May not manage local SaaS authenticators |
| **SSO/OIDC/SAML** | Conveys authentication results to apps | Does not replace resource authorization controls |
| **SCIM/API provisioning** | Syncs accounts, groups, status where supported | Does not guarantee revocation of tokens/sessions or MFA devices |
| **Application / resource server** | Evaluates sessions, tokens, permissions, and policies | May retain local sessions/credentials after IdP disables account |

When a user is a **Mover**, role attributes in the IdP may change while previously issued SSO tokens still hold old claims. When a **Leaver**, blocking login at the IdP is insufficient to prove all app sessions are invalidated. Must verify refresh, revocation, session invalidation, and effective permissions at target systems.

## 14. Authenticators for Service Accounts and Workload Identities

An automated task should not rely on an employee's phone or OTP to stay running. **Workload identities** require machine authentication mechanisms such as private keys, certificates, managed machine passwords, client credentials, or **federated workload identities** through a trusted platform. Specific choices and requirements depend on environment and policy.

For example, a CI/CD service deploying Project Atlas must authenticate to cloud APIs. A sound design might include:

1. Each workload/environment has a dedicated identity and **owner team**.
2. The runtime platform issues or supports short-lived credentials, optionally using federation to avoid long-lived secrets.
3. Tokens or certificates carry only necessary audience, scope, and role.
4. IAM records workload–organization–application–owner relationships and reviews them when operations teams change.
5. When a workload shuts down or credentials are suspected exposed, perform revocation and reconcile at target systems.

If the employee responsible for a workload leaves, do not necessarily delete a live production service immediately. **Transfer ownership, revoke personal privileges, and rotate credentials that person may have known**, following proper operational procedures. Unowned service accounts are residual risks requiring review.

## 15. Authenticator Data Model and Audit Evidence

Systems can store a **metadata** record about authenticators to manage their lifecycle. The JSON below is illustrative only, not an official schema of any IdP or FIDO2 implementation:

~~~json
{
  "authenticatorId": "auth-902",
  "identityId": "iam-id-482",
  "accountRef": "idp-account-482",
  "type": "webauthn-public-key",
  "credentialReference": "public-credential-ref-902",
  "status": "ACTIVE",
  "phishingResistant": true,
  "userVerificationRequired": true,
  "boundAt": "2026-11-23T09:30:00+07:00",
  "bindingMethod": "verified-enrollment",
  "policyVersion": "authentication-policy-v4",
  "owner": "iam-identity-482",
  "lastVerifiedAt": "2026-11-23T09:32:00+07:00"
}
~~~

In real implementations, fields like *phishingResistant* or *userVerificationRequired* must reflect **verified capabilities and policy**, not client-self-declared labels. **Never store private keys, TOTP seeds, recovery codes, plaintext passwords, or live tokens** in audit records. For WebAuthn, servers typically store the credential public key alongside metadata and state; exact storage is managed by authentication libraries and platforms.

Events that should leave an audit trail: enrollment started, binding completed, authentication success/failure, addition/deletion, suspension, recovery, device replacement, revocation, and post-execution verification. Logs should capture timestamp, actor, client/context, and state, avoiding biometrics or secrets usable for impersonation.

## 16. Reconciling Authenticators with Identity and Access

**Account reconciliation** does more than compare accounts across HRIS, IdP, and apps. It must verify whether authenticators are bound to valid identities/accounts and properly revoked when HR sources change.

| Discrepancy | Risk | How to Check |
| --- | --- | --- |
| Authenticator ACTIVE for a Leaver identity | New login or recovery paths may remain open | Cross-check HR state, IdP, binding list, and apps |
| Privileged Mover only has non-compliant methods | Admin account lacks appropriate authentication | Evaluate role/assurance and require enrollment/step-up |
| Authenticator bound to wrong identity | Takeover or unauthorized access | Check binding source, identity correlation, change history |
| No backup authenticator left | Account lockout risk, hard-to-control recovery | Review backup plans per policy |
| Lost authenticator still ACTIVE | Others could use it if device/key is obtained | Revoke, review sessions/tokens, enroll replacement |
| Service account relying on Leaver's personal credential | Residual access or outage upon revocation | Migrate to workload identity, govern owner and secrets |

**Completion evidence** is verified readback state at the verifier/IdP or target application. A "disable authenticator" command sent successfully only proves the request was queued, not that every node or linked application stopped accepting the credential.

## 17. Common Misconceptions and Implementation Pitfalls

### "Having OTP means phishing-resistant"

False. OTP codes can be relayed immediately by attackers to the legitimate site. If phishing resistance is required, choose a method and protocol providing that property, such as properly implemented WebAuthn.

### "Having fingerprint means sufficient MFA"

Cannot be concluded from the UI alone. Must know whether biometrics unlock a device-bound private key or perform only a local check, whether user verification is proven to the verifier, and what policy requires.

### "IdP account locked means no sessions remain"

Not guaranteed. App sessions, access tokens, refresh tokens, and PATs can have independent lifecycles; Leavers must inspect and revoke per actual mechanisms.

### "MFA always means two code-entry screens"

False. A multi-factor authenticator can combine hardware key possession with local PIN/biometrics when the verifier validates the required properties. Evaluate actual factors rather than UI step count.

### "Having recovery email makes resets definitely safe"

Not by default. Email accounts can be hijacked; recovery must meet appropriate assurance, abuse prevention, and audit requirements.

### "Every app shares the exact same MFA from the IdP"

Not necessarily. Some apps have local accounts, login bypasses, API keys, or separate admin paths. Must inventory and protect all authentication paths, especially privileged accounts.

## 18. Practice Scenario: Role Transfer and Lost Security Key

**Context:** Mai works as an analyst with an SSO account, enrolled with password and TOTP. Starting Dec 01, Mai transfers to cloud operations, requiring production administrative privileges. Internal policy mandates a **phishing-resistant authenticator** for privileged accounts.

**First request:** Mai already has TOTP; can admin rights be granted immediately?

**Analysis:** TOTP can provide an additional factor yet is not phishing-resistant. IAM must check policy, require Mai to enroll a compliant authenticator for privileged accounts, and verify binding before granting or activating the admin role.

**Second request:** Mai enrolls a WebAuthn security key, but loses it a week later.

**Handling:** Retain or revoke permissions per risk policy, immediately lock/revoke the lost credential, check for anomalous activity and live sessions/tokens; use a backup authenticator or approved identity proofing flow to enroll a new key. Never allow support staff to add a new key to an admin account solely on email verification.

**Third request:** Mai transfers out of cloud operations three months later.

**Handling:** Mover must revoke admin roles/entitlements and re-evaluate the need for privileged accounts, sessions/tokens. Regular-account authenticators may remain if identity stays valid and policy allows, while admin-specific authenticators or separate privileged accounts may need disabling.

**Fourth request:** Mai leaves the company completely.

**Handling:** Leaver must block new logins, revoke appropriate bindings, and terminate sessions/tokens at both IdP and apps; check local access paths and transfer workloads owned by Mai. A deleted binding in the IdP does not itself prove issued access tokens are no longer accepted by APIs.

## 19. Authenticator Design and Operations Checklist

| Question | Required Evidence |
| --- | --- |
| Which authenticator type and which factors does it satisfy? | Method type, key protection, user verification requirements |
| Is it phishing-resistant per policy? | Protocol, RP/origin/challenge, how verifier validates |
| Who is allowed to enroll and for which identity? | Identity source, proofing steps, step-up, approvals |
| Did binding succeed? | Credential ID, challenge outcome, actual status |
| Are backup or recovery options available? | Approved workflow, matching security level, audit |
| Are retry limits and replay prevention enforced? | Controls at verifier, OTP/password/session |
| Are IdP and local apps consistent? | Authenticator, SSO, session, and MFA per policy |
| Does Mover change security requirements? | Re-evaluated assurance and step-up before granting access |
| Did Leaver disable the right access paths? | Authenticators, accounts, tokens, sessions, and target permissions |
| Are service accounts/workloads governed separately? | Owner, machine credentials, scope, lifetime, and revocation |
| Are secrets logged anywhere? | Logs free of seeds, OTPs, private keys, or live tokens |
| Are reconciliation and exceptions handled? | Readback, discrepancies, owner, deadline, and remediation outcome |

## 20. Summary

An **authenticator** is the means or secret a subject uses to prove control over an identity during **authentication**. Security depends not just on whether the method is strong or weak, but also on **correct identity binding, verifier validation, phishing resistance, recovery procedures, session management, and revocation when no longer valid**.

In **Joiner–Mover–Leaver**, IAM must bind authenticators to the right person at Joiner, re-evaluate MFA/phishing-resistance requirements at Mover, and invalidate related authentication paths, tokens, and sessions at Leaver. **HRIS** supplies lifecycle grounds; **IdP and SSO** support central authentication; **SCIM** assists with user/group management; **RBAC/ABAC** governs resource permissions; and workload identities and service accounts require dedicated credential workflows. Reconciling status at target systems and retaining audit evidence helps minimize **residual access**.
