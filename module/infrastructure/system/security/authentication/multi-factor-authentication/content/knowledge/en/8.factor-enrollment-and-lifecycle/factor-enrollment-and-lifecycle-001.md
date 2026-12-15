# MFA Bootstrap and Identity Verification Before Enrollment

An account that has never enabled multi-factor authentication (MFA) wants to enroll an authenticator app or a passkey. The service must decide **who is allowed to bind the first authenticator to the account**. If an attacker creates or hijacks a session first and enrolls their own device, MFA can inadvertently **protect the attacker's access** instead of protecting the legitimate account holder.

Therefore, **MFA bootstrap is establishing a trust relationship**, not merely displaying a QR code or an "Add passkey" button. The service must know **which account** it is enrolling for, **what evidence justifies trusting the requester**, whether the new authenticator is genuinely under the control of an authorized person, and what recovery paths remain.

This lesson belongs to the **Factor Enrollment and Lifecycle** chapter in the Multi-Factor Authentication module. The content covers general security principles, independent of any specific programming language, operating system, or product.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **identity proofing**, **account authentication**, and **authenticator enrollment/binding**.
2. Explain the *bootstrap trust* problem: why the first factor cannot be guaranteed solely by the factor currently pending enrollment.
3. Design MFA enrollment conditions for general user accounts, organization employees, and privileged accounts according to **risk level**.
4. Describe secure enrollment flows for **TOTP, passkey/WebAuthn, security keys, and communication-channel methods**, without confusing phone/email checks with human identity proofing.
5. Identify attack paths such as **pre-enrollment by an attacker, session hijacking to add a factor, stealing invitation links, cross-account enrollment, and factor replacement via support staff**.
6. Define requirements for **challenges, expiration, pending/active states, reauthentication, replay protection, privacy, and auditing**.
7. Build a test matrix to prove that **MFA takes effect only after successful enrollment verification** and that no factor addition path is weaker than policy.

## 2. Three Different Questions in One Enrollment Workflow

| Question | Corresponding Process | Common Evidence | Does Not Automatically Prove |
| --- | --- | --- | --- |
| **Who is this in the context of the service?** | Identity proofing / verifying the entity granted an account | Vetted records, HR relationship, risk-appropriate identity workflow | That person currently controls the enrolling device |
| **Does the requester have access to the existing account?** | Account authentication | Password, existing authenticator, trusted session, and reauthentication conditions | Real-world identity has been proven at a high level |
| **Is the new authenticator bound to the right account and actually usable?** | Enrollment/binding | TOTP verification code, WebAuthn registration, proof of authenticator control | The enrollee is definitely the legitimate owner if the previous step was flawed |

A workflow is strong only when **all three questions required for the service are addressed at the appropriate level**. It is possible to verify with complete accuracy that a new security key is under the operator's control, yet still **bind that key to someone else's account** because the initial enrollment authorization check was skipped.

### 2.1. Email Verification Is Not Always Identity Proofing

Someone who enters the correct code sent to an email address primarily proves **access to that code/mailbox at that moment**. This is useful for verifying a contact address, but **does not by itself confirm** that the user is a specific real-world individual, a hired employee, or the rightful owner of an existing enterprise account.

Similarly, an SMS code confirms the ability to receive messages at a phone number, **not** legal identity or permanent ownership of that number. Stronger conclusions require additional evidence aligned with the objective and risk model.

### 2.2. Not Every System Needs Government ID Checks

A service that permits pseudonyms and handles no sensitive data may only need to verify control of the newly created account and set up an appropriate sign-in factor. Conversely, financial systems, HR systems, or administrative accounts may require **an identity verification process with a higher assurance level**.

**Rule:** require a verification level **commensurate with the account type and potential harm**; do not default to collecting ID document photos just because MFA is turned on, nor use email verification as a substitute for identity proofing when policy demands real-identity vetting.

## 3. The Root Problem: Where Does Initial Trust Come From?

When enrolling the first factor, the account **does not yet have that factor available to authenticate the enrollee**. This is the *bootstrap trust* problem.

~~~text
                 Subject requesting enrollment
                             |
                             v
                   Existing account?
                       /         \
                     No           Yes
                      |           |
                      v           v
              Establish account   Verify requester strongly
              and ownership       enough relative to current
              per policy          account state
                      \           /
                       \         /
                        v       v
                Allow creation of authenticator
                enrollment request
                             |
                             v
                 Prove control of the
                 new authenticator
                             |
                             v
                   Bind to right account
                      and activate
~~~

For new accounts, the **initial source of trust** may be the account creation and contact-address verification flow. For employees, the source of trust may be a verified HR roster and onboarding handoff process. For privileged accounts, the source of trust may require **independent approval, organization-managed devices, or in-person verification**.

**Avoid circular reasoning:** "MFA is already enrolled, so the enrollee must be the real owner," when the enrollment step itself had no trustworthy source of trust to prove that right.

## 4. Initial Enrollment, Adding a Factor, Replacing a Factor, and Recovery Differ

| Scenario | What Is Happening | Characteristic Risk | Controls to Consider |
| --- | --- | --- | --- |
| **Initial MFA enrollment** | No strong bound authenticator exists yet to serve as evidence | Attacker seizes the bootstrap moment | Verify enrollment authority via initial trust source and policy |
| **Adding a second authenticator** | Account already has a strong factor | Session hijacker adds their own device | Require reauthentication/step-up using existing factor |
| **Replacing an authenticator** | User switches phones or replaces a key | Old factor may still be active or exposed | Verify subject, manage overlap, and revoke properly |
| **Losing all authenticators** | Cannot use old factors to prove authority | Attacker fakes a recovery request | Independent identity recovery flow, audited with matching controls |
| **New employee** | Account is provisioned before start date | Wrong person intercepts invitation or claims to be the employee | Connect to verified HR records and secure handoff |
| **Administrative account** | Holds high-impact privileges | A single enrollment flaw leads to privilege takeover | Multi-layer approval, strong authenticators, monitoring, and restricted recovery |

**Key point:** already being signed into an account does not automatically permit adding any new factor without additional checks. A session might have been issued long ago, on a device that is no longer secure, or through a weak initial method.

## 5. Threat Modeling Before Designing Enrollment

Start with the attacker's goal:

~~~text
Goal: bind an attacker-controlled authenticator
      to the victim's account
|
+-- A. Compromise initial source of trust
|    +-- Pre-create account using someone else's identifier
|    +-- Intercept or forward activation invitations
|    +-- Gain access to recovery email/phone number
|
+-- B. Hijack active signed-in flow
|    +-- Use leaked password / hijacked session
|    +-- Exploit sessions that do not require reauthentication
|    +-- Enroll into another currently open account by mistake
|
+-- C. Compromise new authenticator verification step
|    +-- Copy QR code containing TOTP seed
|    +-- Alter account/credential binding
|    +-- Reuse an expired registration request
|
+-- D. Bypass via support/recovery
     +-- Request MFA removal using easily guessed details
     +-- Enroll new key via email/weak path
     +-- Impersonate an administrator or support agent
~~~

Assessment must answer **at which step the system can no longer distinguish the legitimate user from an attacker**. Increasing OTP or signature algorithm strength alone will not fix **verifying the wrong enrolling subject**.

### 5.1. Four Boundaries to Protect

1. **Identity/account source:** authoritative record and eligibility to be issued an account.
2. **Session authorized to enroll:** who, using which method, and whether authentication was recent.
3. **Channel introducing the authenticator into the account:** challenge, seed, QR, device, browser/origin.
4. **State store at the verifier:** from incomplete requests to active credentials, along with logs and binding-modification permissions.

## 6. Risk-Based Identity Verification

**Identity proofing** is the process of establishing confidence that identity attributes are bound to the right single subject. **Authentication** is checking whether the current subject can use an authenticator already bound to the account. The two processes are related but have different objectives.

| Account Type | Potentially Suitable Initial Proofing Source | Should Not Rely Solely On |
| --- | --- | --- |
| **Low-risk self-registered account** | Account creation flow, email/endpoint verification, and confirmation that the user actively initiates MFA enrollment | Claiming legal identity is verified solely from email |
| **Customer with sensitive assets/data** | Know-your-customer or account-holder verification per applicable obligations/policy | An email address or phone number that can easily change hands |
| **Internal employee** | Vetted HR record, provisioned employee ID/account, handoff via official channel | A message saying "I'm a new employee" or public employee ID |
| **Contractor/partner** | Authorized sponsor, contract record, and identity provisioning workflow | Self-declared organization affiliation |
| **Privileged administrator** | Verified identity source, accountable approval, and device/key issuance workflow | A forwardable invitation email or an unverified ticket |

**No single combination of ID documents, phone calls, or in-person checks is inherently right for every organization.** Specific methods must comply with legal requirements, personal data protection, accessibility, and the assurance standards adopted by the organization.

### 6.1. Distinguishing IAL and AAL

In digital identity guidance frameworks such as the NIST Digital Identity Guidelines:

- **Identity Assurance Level (IAL)** relates to the confidence of the identity proofing process.
- **Authentication Assurance Level (AAL)** relates to the confidence of the mechanism authenticating the accessing party.

An account may be strongly protected with a passkey yet created from a legally unvetted pseudonym; that **does not make IAL high**. Conversely, a thoroughly vetted identity record that uses only a weak password at sign-in **does not create high AAL**.

When compliance claims are needed, compare against **the exact standard version, authenticator type, and entire workflow**; do not self-assign IAL/AAL by counting documents or login buttons.

## 7. MFA Bootstrap Flow from a New Account

Example general workflow:

~~~text
1. User requests account creation or activation
                         |
                         v
2. Service establishes/checks identity or account
   eligibility per risk policy
                         |
                         v
3. User authenticates in a session permitted to enroll;
   service checks account ID and onboarding state
                         |
                         v
4. Create unique, short-lived enrollment request
   bound to account, authenticator type, and session
                         |
                         v
5. New authenticator generates/receives secret or key,
   presents proof demonstrating successful setup
                         |
                         v
6. Verifier checks proof, unused state,
   expiration, challenge, and enrollment authority
                         |
                         v
7. Record binding to right account, ACTIVE, and audit
                         |
                         v
8. Issue/enroll secure backup method,
   notify of change, and test subsequent sign-in
~~~

**Before step 7, MFA should not be considered active.** Seeing a QR code or a "Device added" modal on the client is not proof that the verifier has succeeded in verification and recorded the binding to the right account.

### 7.1. Minimum Prerequisites

- The account **exists and is eligible for activation**; it is not locked or under ownership dispute.
- The session requesting enrollment has **authentication grounds and trust level appropriate** to the account context.
- The user sees the **account, organization, and authenticator type** being added.
- Sensitive data is transmitted over protected channels, free of forwarding or cross-account binding flaws.
- Incomplete enrollment states **must not be usable for sign-in**.
- There is a plan to handle failure, expiration, and cancellation without leaving ambiguous bindings behind.

## 8. Bootstrap Invitations: Do Not Turn Invite Links into "Master Keys"

Organizations may send **invitation links or codes** for new employees to set up an authentication method. An invitation is only a **component for transferring bootstrap authorization**, not high-level identity proof on its own.

A good invitation should:

1. Be issued **from an approved account provisioning workflow**.
2. Be bound to **the exact account ID, tenant, purpose, and enrollment scope**.
3. Have an **unpredictable value**, an appropriately short lifetime, and single-use state.
4. Be delivered through an appropriate channel, with policies limiting forwarding and detecting misuse.
5. When used, have the system **additionally verify** attributes according to risk; do not treat link possession as the entire proof.
6. Never expose tokens in logs, publicly shared URLs, analytics tools, or support tickets.
7. Be **revocable and reissuable** when a token is misdirected or suspected exposed.

### 8.1. Example Planning Record — Not a Specific API

~~~yaml
# Illustrative data model only, not a product standard format
enrollment_invitation:
  invitation_id: "invite-example-019"
  target_account_id: "<verified-account-id>"
  tenant_id: "<organization>"
  purpose: "initial_mfa_enrollment"
  requested_authenticator: "phishing_resistant"
  state: "pending"
  expires_at: "<server-time>"
  single_use: true
  required_proofing_policy: "<policy-reference>"
~~~

Do not store **real secret tokens** in readable form in records or examples. Server records must verify state, expiration, target account, and caller permissions; never trust fields that a client can modify itself.

### 8.2. What to Do If an Invitation Is Sent to the Wrong Recipient?

Do not merely send another email saying "please ignore the old link." You must **invalidate the old invitation in the issuing system**, check whether it was already used to enroll any authenticator, investigate anomalous bindings, and issue a new invitation through an appropriate verification workflow.

## 9. Enrollment Session: Recent Authentication and Proper Authority

**Enrollment is a sensitive operation** because it grants future sign-in capability. An existing signed-in session is not necessarily strong enough evidence to add an authenticator.

Controls to consider:

| Control | Purpose |
| --- | --- |
| **Recent authentication / step-up** | The user has just re-verified via a sufficiently strong method, not merely relying on an old cookie |
| **Operation authorization** | Only the account owner or an authorized support role via a dedicated process may add factors |
| **Account/tenant binding** | Do not bind a credential created in session A to account B |
| **CSRF and session protection** | Prevent third parties from triggering unintended account changes |
| **Expiration and nonce/challenge** | Prevent reuse of old enrollment requests |
| **Consistent transactional state** | Do not mark active if proof of possession has not passed |
| **Enhanced approval** | Privileged accounts or replacing the final factor may require additional controls |

For accounts that **have never had MFA**, there may not yet be a strong factor for step-up. In that case, the workflow must rely on **the initial trust source designed for bootstrap** (such as a vetted onboarding workflow and a scoped temporary session), rather than demanding an unenrolled factor or silently dropping all controls.

### 9.1. Preventing Abuse of Hijacked Sessions

If a user signed in long ago and an attacker steals the session cookie, an "Add MFA" screen without reauthentication can create a persistent account takeover path. Defenses include:

- Require policy-defined reauthentication when adding/removing/replacing authenticators.
- Evaluate device, session, and anomalous activity signals before permitting binding.
- Notify of changes via pre-registered channels; allow rapid reporting.
- Revoke sessions and new credentials if unauthorized enrollment is detected.

**Reauthentication** must also have a trustworthy context; asking a user to tap approve on an unfamiliar push notification is not a secure solution.

## 10. Enrollment State Machine: Pending Is Not Yet Active

An auditable design should clearly describe the request lifecycle:

~~~text
NOT_STARTED
     |
     v
ELIGIBILITY_AND_IDENTITY_CHECK
     |
     v
PENDING_AUTHENTICATOR
     |             \
     |              +----> EXPIRED / CANCELLED
     v
PROOF_VERIFIED
     |
     v
BOUND_TO_ACCOUNT
     |
     v
ACTIVE ----> REVOKED / REPLACED
~~~

While a new account is in `PENDING_AUTHENTICATOR`:

- Do not record "MFA enabled" before checks complete.
- Do not allow unactivated credentials to sign in.
- Do not allow the user to arbitrarily switch target accounts mid-flow.
- Do not retain unused seeds/challenges indefinitely.
- On communication failure or mid-flow cancellation, enforce **state cleanup rules** and a safe way to restart.

### 10.1. Guarding Against Concurrent Requests

Suppose two tabs or two browsers simultaneously enroll MFA for the same account. The system must know **which request**, **which authenticator**, and **which evidence** correspond; do not grab "the most recent valid code" and bind arbitrarily.

The transition from pending to active should be checked **once and consistently**, preventing an old response from being reused to create two credentials or causing out-of-sync state updates across multiple nodes.

## 11. TOTP Enrollment: Protecting the Seed and Proving Setup

With TOTP (*time-based one-time password*), the server and authenticator must hold a **shared root secret**. During enrollment:

1. The verifier generates a **sufficiently random new seed**, dedicated to that authenticator/account by design.
2. The seed is delivered over a protected channel, typically as a provisioning QR/URI within a **valid enrollment session**.
3. The user configures the TOTP app on an authorized device.
4. The app generates a code from the seed and time; the user enters the verification code.
5. The verifier validates the code against the seed, time window, attempt limit, and request state.
6. **Only after successful verification** does the verifier activate the TOTP binding for the account and announce completion.

~~~text
Account A                     Authenticator
  |                                  |
  |--- QR/seed K_A in session ------>|
  |                                  | Store K_A
  |<--------- Code TOTP(K_A,t) ------|
  |                                  |
  |-- Check K_A + account A -------->|
  |                                  |
  |       PASS?  -> binding ACTIVE   |
~~~

**Scanning a QR code is not proof of successful enrollment.** A code verification step and verifier-side binding write are required.

### 11.1. Mistakes to Prevent

- **Seed/QR leaking into screenshots, logs, telemetry, or tickets:** anyone keeping a copy of the seed can generate future codes.
- **Reusing one seed across multiple accounts** or across unauthorized enrollment attempts: increases compromise blast radius and risks misbinding.
- **Account A's TOTP code activating B:** severe binding flaw.
- **No attempt limits:** short codes can be brute-forced.
- **Reusing the same code outside policy:** weakens single-use guarantees.
- **Not revoking exposed/expired pending seeds:** makes state hard to control.

A valid TOTP code proves the ability to **generate/receive codes from the seed**, not that only a single phone holds the seed. Therefore, TOTP app backup/sync policies must be evaluated separately.

## 12. Passkey/FIDO2 Key Enrollment: Proving Key Creation and Correct RP Binding

Passkey/WebAuthn uses **public-key cryptography**. The authenticator generates a key pair corresponding to the service; the verifier typically stores the **public key** and credential ID without needing to receive the private key.

Conceptual enrollment flow:

~~~text
User eligible for enrollment
                 |
                 v
RP generates fresh challenge + RP ID + policy
                 |
                 v
Browser/app invokes authenticator
                 |
                 v
Authenticator creates matching credential
and performs UP/UV as required
                 |
                 v
Returns registration data (attestation object /
client data) to RP
                 |
                 v
RP verifies challenge, origin, RP ID,
credential, UP/UV, attestation if required
                 |
                 v
Store public key + credential ID on
right account; activate & audit
~~~

**Note:** this is an **educational diagram**, not a replacement for full WebAuthn verification procedures. Real implementations should use vetted libraries/protocols and policies suited to the authenticator type.

### 12.1. UP, UV, Biometrics, and Attestation

- **User Presence (UP):** indicates presence or interaction per the authenticator mechanism; does not by itself prove the user entered a PIN or passed a biometric check.
- **User Verification (UV):** the authenticator verifies the user locally (e.g., PIN or biometrics) and includes the corresponding attribute in evidence for the RP to verify per policy.
- **Attestation:** in appropriate cases, can assist in verifying authenticator type/properties. Does not by itself prove the identity of the enrolling person or that only one copy of the key exists.

**Local biometrics do not mean the service must collect raw face/fingerprint images.** With passkeys, the RP typically verifies protocol data and UV, while biometric data is processed by the device mechanism by design.

### 12.2. Synced Passkeys vs. Device-Bound Passkeys

A passkey can be **synced** across multiple devices via a provider's mechanism; another credential can be protected as **device-bound**. Both can produce valid WebAuthn assertions, but their recovery boundaries differ:

| Characteristic | Device-Bound Credential | Syncable Credential |
| --- | --- | --- |
| Availability on another device | Typically restricted by design | Possible after sync/recovery |
| Losing one device | May need backup credential/re-enrollment | May still be usable on another device |
| Additional risk | Device, key protection, physical replacement | Sync account, permission to add devices, recovery |
| What must not be assumed | "Impossible to compromise" | "No longer phishing-resistant" or "seed/key is definitely leaked" |

When a service requires **non-syncable credentials or enterprise-managed devices**, corresponding verification mechanisms and policies must exist. Do not use the label "passkey" or a device icon to assume requirements are met.

### 12.3. Preventing Credentials from Being Bound to the Wrong Account

Enrollment needs server-side binding to:

- **Account ID/tenant** whose enrollment authority has been established.
- **Challenge** specific to the current request and unused.
- Permitted **RP ID and origin**.
- Validated **Credential ID/public key**; handle duplicate IDs according to policy.
- **Enrollment state and authentication level** prior to activation.

Do not allow the browser to send an arbitrary `target_account_id` and have the RP bind this session's key to another account.

## 13. Enrolling Communication-Channel Methods: SMS, Voice, Email, and Push

**Proving access to a delivery channel** is not by itself proof of legal identity or independent possession of an authenticator.

| Method | What Is Verified During Setup | Limitations to Understand |
| --- | --- | --- |
| **SMS OTP** | Ability to receive a code at the registered number at the time of testing | SIM swap, number porting, message forwarding, phishing |
| **Voice call** | Ability to receive a code via a call to the target number | Call forwarding, voicemail, network risks |
| **Email code/link** | Ability to access the mailbox or token sent there | Email may be the same recovery channel or compromised |
| **Push app** | Depending on design, checks app/credential on registered device and confirmation response | Successful push delivery or tapping a button alone is not strong proof on its own |

### 13.1. SMS/Email Are Often Useful but Must Be Assigned the Right Role

Email verification is very useful for confirming a **contact address**. However, if email also allows password reset and MFA changes, using that same email as an "independent second factor" can create a **common point of dependency**.

SMS may play a role for certain user groups, but is constrained by telecom infrastructure, number porting, and code forwarding. For sensitive accounts, consider **phishing-resistant cryptographic authenticators** rather than assuming SMS/email provides sufficient assurance.

### 13.2. Push App Enrollment Must Prove Control

A push token is data for **delivering notifications**, not self-evident proof of who owns the device. The workflow must:

1. Link the **app/device or credential** to the account via a valid enrollment session.
2. Include a challenge/confirmation request and protected response bound to the exact account.
3. Protect token re-issuance, device replacement, and new app activation.
4. Never treat "notification delivered" or "user opened banner" as completing MFA enrollment.

## 14. Enrollment UI: Users Must Know What They Are Enrolling

A good screen should clearly show:

> **Add a sign-in method to your account**  
> Account: **n***@example.invalid**  
> Organization: **Operations Division**  
> Method: **Security key or passkey**  
> You are allowing this method to sign in to the account above in the future. Continue only if you initiated this action.

Recommended UX requirements:

- Distinguish **initial MFA enrollment**, **adding a backup method**, and **replacing a lost method**.
- Display the exact **account/tenant**, not merely "Register security."
- Explain what the new MFA method permits; do not present adding an authenticator as a low-risk routine action.
- Confirm success **only after backend verification and activation**.
- Provide a **Cancel / Report unauthorized action** button and clear support channel.
- Protect QR codes, recovery codes, and sensitive data from lock screens, screenshots/logs, or unnecessary sharing.
- Support accessibility; do not force a specific biometric or proprietary device if policy offers suitable alternatives.

A self-declared device name like "My Phone" **is not proof** that the device is genuinely controlled by the account owner.

## 15. Start with Backup Factors and Recovery Right at Enrollment

An "MFA enrolled successfully" experience without preparing for device loss can push users toward **weak recovery paths** later.

### 15.1. Backup Options

Depending on account type, consider:

- Enrolling an **independent second authenticator** with appropriate protection.
- Issuing sufficiently random **single-use recovery codes**, instructing the user to store them safely.
- Providing a recovery flow with requester verification, auditing, and notifications.
- Guiding users on how to revoke or replace authenticators when a device is lost, a number changes, or a secret is suspected exposed.

**Do not assume** one synced passkey across three devices equals three independent credentials. It may be **one copied/synced credential** sharing reliance on the same key-management ecosystem.

### 15.2. Recovery Is a High-Risk Enrollment Event

When old factors are lost, you cannot always require the user to prove authority using the lost factor itself. Instead, a **pre-designed recovery path** is needed, verifying identity/ownership commensurate with risk and controlling new credential enrollment.

Never allow someone to call the helpdesk, read a few easily found details, and **remove all MFA** on a privileged account. If support staff are involved, implement separation of duties, independent approval when needed, audit logging, and alerting to the account holder.

### 15.3. Recovery Codes Are Not "Default Second MFA"

Recovery codes are typically **single-use secrets** for emergencies. They must be protected, usage-limited, and revoked after use. **Do not assume** a paper code or a file stored alongside passwords is an independent possession factor. Evaluate recovery codes according to **their recovery role and risk acceptance policy**.

## 16. Examples of Three Context-Based Bootstrap Policies

### 16.1. Low-Risk Personal Account

A user self-creates an account with email, confirms mailbox access, signs into a newly created session, and enrolls a passkey or TOTP.

**May be appropriate** when the service accepts pseudonymous accounts and risk is low. The system must:

- Not label email verification as **legal identity vetting**.
- Ensure the session requesting enrollment originates from a valid account creation workflow.
- Verify new possession/credential proof before activation.
- Provide appropriate recovery and enrollment success notification.

### 16.2. New Employee at an Organization

The organization already has an approved HR record. IT/IdP creates the employee account, delivers the invitation via a controlled onboarding workflow, and requires authenticator enrollment before accessing sensitive systems.

**Points to prove:**

1. The account was created from a **valid HR source**, bound to the right individual.
2. Invitations cannot be forwarded so any arbitrary person seizes enrollment rights.
3. The person performing enrollment **has passed onboarding verification** per policy.
4. The credential is bound to the **right identity/tenant**, not confused with a personal account or another organization.
5. The account receives corresponding privileges only after MFA is enrolled and tested successfully.

### 16.3. Privileged Administrative Account

Administrators have permissions to modify critical systems. The workflow may require:

- Verifying eligibility/subject provisioned by a trusted identity management source.
- Independent approval or supervision during the key issuance session.
- Phishing-resistant cryptographic authenticators with commensurate key protection and UV/activation method.
- Managed backup keys and audited break-glass procedures.
- Disallowing weak email/SMS recovery from automatically removing mandatory factors.

**Do not impose heavy privileged-account workflows on every ordinary account**; align assurance levels with policy and risk impact.

## 17. Integration with IdP, SSO, and External Identity Systems

In organizations using Single Sign-On (SSO), application services may rely on an **Identity Provider (IdP)** for sign-in and MFA management. However, **the IdP itself must also have a trustworthy enrollment workflow**.

Questions to answer:

- **Where is the authoritative identity stored?** HR, customer management system, or IdP?
- Does the application receive **information about authentication level** and verify it against requirements, or only know "SSO succeeded"?
- When the IdP adds or removes an authenticator, do relying applications need to **revoke sessions** or require step-up again?
- If a user belongs to multiple **tenants/organizations**, could enrollment be bound to the wrong one?
- Does the **joiner–mover–leaver** process update bindings and privileges?
- If access to the IdP or source account is lost, does the IdP's recovery mechanism become a **system-wide bypass**?

**Federation does not automatically create strong identity or strong MFA.** Trustworthiness depends on how the IdP verifies and enrolls authenticators, what attributes/assertions the RP validates, and post-login session handling policies.

## 18. Revocation, Replacement, and Post-Enrollment Notification

After initial bootstrap, MFA enters a continuous lifecycle:

~~~text
REGISTERED -> ACTIVE -> USED -> ROTATED/REPLACED -> REVOKED
                 |                       |
                 |                       v
                 |             New authenticator enrollment
                 |
                 v
             LOST/COMPROMISED
                 |
                 v
          Recovery + revoke old
~~~

Items to manage:

1. **Adding a factor:** verify authority from a sufficiently strongly authenticated session.
2. **Changing devices:** determine whether the old seed/credential might still remain on another device.
3. **Losing a device:** revoke the specific credential at the service and review issued sessions.
4. **Changing phone/email:** re-verify because this modifies a communication/recovery channel.
5. **Removing the last factor:** avoid accidentally locking out access or lowering security below policy.
6. **Account holder leaving the organization:** disable access and handle associated authenticators/sessions.

**Revoking a credential does not automatically revoke previously issued sessions.** For synced passkeys, removing one from a device also does not mean the service has rejected the credential across all copies. Runbooks must state the exact scope of each action.

## 19. Auditing and Privacy

A well-audited enrollment event must let investigators determine **who requested it, which account, based on what evidence, which credential was activated, and who approved it** without leaking secrets.

| Field to Record | Purpose | Notes |
| --- | --- | --- |
| Account/tenant and identity source | Identify binding target | Restrict viewing access to identity data |
| Operation type | Initial/add/replace/recovery | Avoid conflating factor change with initial setup |
| Timestamp, request ID, status | Reconstruct processing sequence and detect replay | Do not store tokens/challenges in exploitable form |
| Pre-enrollment verification method | Prove enrollment prerequisites were met | Do not record passwords, OTPs, or raw biometrics |
| Authenticator/credential reference | Track binding and revocation | Never store private keys or seeds in logs |
| Device/risk context when appropriate | Investigate anomalous behavior | Distinguish verified data from self-declared values |
| Approver or recovery workflow | Accountability | Appropriate access control and retention period |
| Activation/notification outcome | Confirm final state | Notification does not equal proof the user saw it |

Do not collect ID documents, facial photos, or biometric data unless genuinely required for identity proofing. If identity vetting is required, data processing must have a **clear purpose, protection, access controls, and retention limits per applicable policy/law**.

## 20. Enrollment Test Matrix in Authorized Environments

| ID | Scenario | Expected Result |
| --- | --- | --- |
| **T1** | Eligible user enrolls MFA for the first time | Request created for right account/tenant; activated only after authenticator proof |
| **T2** | TOTP QR displayed but verification code not yet entered | MFA remains pending, not considered active |
| **T3** | Incorrect TOTP code or attempts exceeded | Not activated; attempt limits enforced and event logged |
| **T4** | Invalid, old, or expired WebAuthn challenge | Binding not created |
| **T5** | WebAuthn registration from invalid origin/RP | Verifier rejects |
| **T6** | Policy requires UV but authenticator does not satisfy it | Credential not activated per policy |
| **T7** | Enrollment request issued for A but attempted to bind to B | Rejected; A/B bindings unchanged |
| **T8** | An invitation reused after completion | Reuse rejected |
| **T9** | Invitation revoked or expired | Enrollment disallowed; rejection logged |
| **T10** | Two tabs initiate enrollment in parallel | No mixing of seeds, challenges, or credentials between requests |
| **T11** | Adding factor from old session failing recent-auth/step-up | Re-verification prompted or rejected |
| **T12** | User cancels mid-flow | No ambiguous active credential remains |
| **T13** | Adding new key to privileged account lacking approval | Not activated until policy satisfied |
| **T14** | Email/SMS verified but legal identity falls short | Not labeled high identity-proofed or granted high-IAL privileges |
| **T15** | Recovery without old factor | Passes only through independent recovery policy, audited and notified |
| **T16** | Revoking a mistakenly enrolled factor | Old credential rejected; check sessions and privileges |
| **T17** | Push device receives notification without approval proof | Enrollment remains incomplete |
| **T18** | Multiple tenants share same email identifier | Not mistakenly enrolled into another tenant |

Test only on **authorized lab accounts, devices, and environments**; never attempt to enroll into someone else's account. When checking results, inspect **verifier-side state data** and credential usability, not just a UI success banner.

### 20.1. Invariants to Maintain

- **No verified enrollment authority** -> no active binding created.
- **No valid proof from new authenticator** -> enrollment remains pending or fails.
- **Proof for account A** -> cannot activate for account B.
- **Expired or consumed challenge/token** -> cannot reactivate.
- **Removing MFA or enrolling new via recovery** -> must go through corresponding policy, never swapped for an easier flow.
- **Successful factor addition** -> audited and notified, without outputting secrets.
- **Credential revocation** -> never assume all existing sessions/tokens have ended.

## 21. Three Real-World Scenarios and How to Handle Them

### Scenario A — Pre-Enrollment Before Account Owner Onboards

A new hire's email was known in advance. An attacker uses that email to create an account with the same identifier on a system that fails to check the authoritative record, then binds their own TOTP. When the real employee starts work, the service shows "MFA already enabled."

**Root cause:** the system equated **self-declared email / temporary control** with **an approved HR account relationship**. The MFA code generator worked correctly, but **the binding was placed on the wrong subject**.

**Remediation:** check the authoritative identity source, block privilege grants prior to onboarding verification, investigate the added credential, revoke the wrong binding, reissue the enrollment request from a trusted source, and audit the event.

### Scenario B — Session Hijacked Then Passkey Added

A user has had MFA enabled for a long time, yet the service allows adding passkeys using only a session cookie. An active session is hijacked and the attacker enrolls a new credential.

**Root cause:** treating **a session that once signed in successfully** as sufficient evidence for an operation with long-term impact.

**Remediation:** require commensurate recent-auth/step-up before adding credentials, check risk context, notify of changes, and provide a mechanism to revoke new credentials if unconfirmed by the account holder.

### Scenario C — Lost Device and Helpdesk Removes MFA Too Easily

An administrator reports a lost key. Support staff only ask for date of birth and department name, remove all factors, and email a link to enroll a new key.

**Root cause:** recovery was designed much weaker than strong-key sign-in. Attackers can **bypass MFA** rather than breaking the key.

**Remediation:** recovery workflow with sufficiently strong ownership verification, role-appropriate approval, auditing, notifications, session revocation, and new credential issuance over a protected channel.

## 22. Implementation and Operations Checklist

### Before Enrollment

- [ ] Clearly define account type, identity source, and assurance-level policy.
- [ ] Distinguish email/phone verification from human identity vetting.
- [ ] Know whether this is **initial enrollment, adding a factor, replacing a factor, or recovery**.
- [ ] Verify requester has authority to enroll for the **exact account/tenant**.
- [ ] Require recent-auth/step-up or an approved alternative bootstrap mechanism.
- [ ] Clearly communicate the impact of adding an authenticator.

### During Enrollment

- [ ] Requests/challenges have expiration, are unpredictable, and prevent reuse.
- [ ] Seeds/QRs, public keys/credentials, and tokens cannot be bound to the wrong account.
- [ ] TOTP becomes active only after verifying a code computed from the seed.
- [ ] WebAuthn verifies challenge, origin, RP ID, UP/UV, and applicable policy.
- [ ] Push/SMS/email are properly classified regarding evidence type and limitations.
- [ ] Never leak seeds, private keys, OTPs, or recovery codes in logs/tickets.
- [ ] Pending states grant no sign-in rights and have cleanup mechanisms on error.

### After Enrollment

- [ ] Active credentials are verified with a valid usage test.
- [ ] Users receive notifications of factor enrollment or change.
- [ ] Risk-appropriate secure backup/recovery methods exist.
- [ ] Auditing traces operation type, account, credential, and policy.
- [ ] Ability exists to revoke credentials and handle sessions if unauthorized enrollment is suspected.
- [ ] Device replacement workflows do not silently downgrade required assurance levels.

## 23. Practice Exercises

**Exercise 1 — Choosing Initial Trust Sources.** A forum not requiring legal identity, an HR records system, and an administrative console all need MFA. Write appropriate pre-enrollment verification policies for each type, avoiding a one-size-fits-all process.

**Exercise 2 — Bootstrap Diagram.** Draw a TOTP enrollment state machine covering authorization checks, seed issuance, pending, code verification, active, expired, and revoked. Clearly mark when the system is permitted to display "MFA enabled."

**Exercise 3 — Distinguishing Evidence.** Compare email verification, an SMS OTP, and WebAuthn registration: what does each prove, what does it not prove, and what prerequisites are needed before binding to an account?

**Exercise 4 — Enrollment from an Old Session.** A user signed in on a public computer a week ago; the session has not expired. The system lets them add a FIDO key without reauthenticating. List the risks and propose controls.

**Exercise 5 — Test Plan.** Pick six cases from Section 20, write test IDs, preconditions, lab actions, expected backend states, and audit evidence to record.

**Exercise 6 — Secure Recovery.** An employee loses all authenticators. Design a process for re-verification, approval, old credential revocation, session revocation, new issuance, and post-recovery notification.

## 24. Self-Check Questions

**Q:** Does successful email verification mean the enrollee's legal identity has been proven?

**A:** Not yet. It primarily proves access to the email/code sent to that email. Real-world identity verification requires processes aligned with objectives, risks, and applicable standards.

**Q:** Why can't an unenrolled TOTP be used to verify who is authorized to enroll that TOTP?

**A:** Because no trusted binding exists yet between the seed, account, and subject. Another **initial source of trust** must authorize enrollment before verifying that the new authenticator is configured properly.

**Q:** Does scanning a TOTP QR code mean MFA is already active?

**A:** No. The verifier must verify a code or appropriate setup proof and complete binding; prior to that, enrollment must remain pending.

**Q:** Must every account present government ID documents before enabling MFA?

**A:** No. Identity verification level depends on service requirements. Low-risk pseudonymous accounts may not need legal vetting, whereas accounts with sensitive privileges/assets may require stronger verification sources.

**Q:** If an account already signed in with MFA, does adding a passkey require no further check?

**A:** Not by default. Sessions can be old or hijacked; adding an authenticator is a sensitive operation requiring recent-auth/step-up or equivalent policy controls.

**Q:** During WebAuthn registration, must the verifier receive the private key?

**A:** No. The authenticator holds the private key; the verifier stores the public key/credential ID and validates registration data per protocol along with the requester's authority to bind the credential.

**Q:** Why can weak recovery nullify strong MFA?

**A:** If an impersonator can remove MFA and add an authenticator through a weak support channel, they never need to defeat the original sign-in factor. Recovery must be controlled like a sensitive privilege grant.

**Q:** Why must the right tenant be checked when the same email exists across multiple organizations?

**A:** Because credentials must be linked to the exact account/scope. Sharing an email address does not permit binding authenticators across distinct tenants or identities.

**Q:** Is it enough for the system to store only "MFA enabled" without storing enrollment evidence?

**A:** Insufficient for auditing and incident response. Secure references to the credential, operation type, timestamp, verification authority, outcome, and state must be stored; never store seeds, private keys, or live OTPs in logs.

## 25. Summary

**MFA bootstrap** is not a single technical action but a chain of **establishing trust**:

1. **Establish the right subject/account:** identity source and vetting level commensurate with risk.
2. **Authorize the right person to enroll:** appropriate session, permissions, and bootstrap evidence or reauthentication.
3. **Prove the new authenticator:** TOTP needs seed verification via code; WebAuthn needs registration data, challenge, RP/origin, and policy checks.
4. **Bind to the right account:** prevent cross-tenant binding, challenge replay, expired requests, and ambiguous pending states.
5. **Activate with auditing:** declare MFA active only once the verifier completes binding, with notifications and backup methods.
6. **Protect the entire lifecycle:** adding, replacing, losing, revoking, and recovering must maintain appropriate assurance.

**Remember:** **MFA protects an account only when the authenticator is enrolled for the right authorized person.** Verifying email access is not legal identity proofing; scanning a QR does not complete enrollment; an old signed-in session does not inherently grant permission to add new factors. Enforce **identity/authorization checks before binding**, verify the new authenticator before activation, and protect recovery paths so MFA does not become a shield for an attacker who already seized the account.
