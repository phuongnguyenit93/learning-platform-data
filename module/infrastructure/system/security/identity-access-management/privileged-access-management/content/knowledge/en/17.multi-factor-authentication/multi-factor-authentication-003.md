# Phishing-Resistant MFA

## 1. Phishing Resistance Must Be a Property of the Protocol

In privileged access management (PAM), a single successful sign-in can lead to opening administrative sessions, using credentials in a vault, or granting temporary permissions on sensitive infrastructure. Therefore, it is necessary to examine not only whether the user performed MFA, but also how the protocol prevents a spoofed party from obtaining authentication evidence usable against the real service.

According to NIST, phishing resistance is the ability of a protocol to protect secrets and valid authentication outputs from an impersonated verifier without relying on user vigilance. Manually entered OTP codes are not considered phishing-resistant because they can be relayed to another authentication attempt. [NIST SP 800-63B-4, Phishing Resistance](https://pages.nist.gov/800-63-4/sp800-63b.html#phishing-resistance)

In the PAM context, the design question is:

> If an administrator is led to a spoofed page, what mechanism prevents the evidence they generate there from being used to sign in to the real system?

This is a different requirement from using strong passwords, one-time codes, or adding another confirmation screen. Those measures can be useful in their own threat models, but the label "MFA" is not enough to conclude a protocol is phishing-resistant.

This lesson belongs to the MFA chapter and focuses on human authentication before using special privileges. The PAM design sections below serve as a reference model for combining authentication with least privilege, JIT/JEA, vaulting, session monitoring, and revocation; they are not configuration for a specific product.

## 2. Why Adding Another Verification Step May Still Be Insufficient

Distinguish two scenarios:

| Scenario | Protection Question |
|---|---|
| Attacker knows the password but lacks the additional factor | What is needed to block sign-in using only the exposed password? |
| User is interacting with a spoofed service | Can the authentication evidence be used on their behalf at the real service? |

A short-lived code reduces the window of use, but it does not inherently bind the code to the right receiving service. Similarly, an ordinary confirmation prompt can be unintentionally approved by a user without appropriate protocol mechanisms.

For PAM, evaluation should follow each actual method and configuration:

- Which method is used to enter the IdP or PAM?
- Which verifier is the evidence bound to?
- Can the user fall back to a weaker method on the same access path?
- How are adding, replacing, or recovering authentication factors protected?
- After authentication, how are sessions and permissions controlled?

An MFA program should not be evaluated solely by how many users have enrolled a device. A user who holds a good key yet is still allowed to use an older login path for the same administrative privilege may not yet be protected according to policy goals.

Replay resistance must also be distinguished from phishing resistance. Preventing reuse of an old message does not prove the evidence cannot be relayed in real time while still valid.

## 3. How WebAuthn Protects the Relationship with the Service

WebAuthn uses public-key credentials scoped to a relying party (RP). The service stores the public key; authentication produces evidence using the corresponding private key. The RP verifies the challenge, origin, RP ID, and signature per the protocol. A site on a spoofed domain cannot implicitly use the credential of the real RP. [W3C WebAuthn — Relying Party Operations](https://www.w3.org/TR/webauthn-3/#sctn-rp-operations)

Three concepts to understand:

| Concept | Meaning in Design |
|---|---|
| RP | Service executing the WebAuthn protocol and verifying credentials |
| Authenticator | Component creating or using credentials to satisfy authentication |
| Browser/client | Intermediary component executing WebAuthn within the service context |

If PAM signs in through an IdP, the IdP may act as the WebAuthn RP. PAM then receives the outcome from the IdP via a federation protocol. A credential created for the IdP should not be interpreted as automatically enrolled directly at every PAM application.

An illustrative authentication flow:

```mermaid
sequenceDiagram
    participant U as Administrator
    participant B as Browser
    participant A as Authenticator
    participant I as IdP / WebAuthn RP
    participant P as PAM
    U->>P: Request entry to admin path
    P->>I: Request authentication per policy
    I->>B: Challenge and authentication options
    B->>A: Request use of matching credential
    A->>U: Verification interaction per method
    A-->>B: Assertion
    B->>I: Send assertion
    I->>I: Verify protocol and policy
    I-->>P: Protected federation result
    P->>P: Verify evidence and current permissions
```

In the WebAuthn flow, the assertion is signed with the private key of the registered credential; the server checks it against the previously stored public key. The challenge and RP details participate in verifying that authentication attempt. [Yubico — WebAuthn Client Authentication](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/WebAuthn_Client_Authentication.html)

For PAM, the design implication of this mechanism is that both the authentication point and the transport of the outcome to the authorization point must be protected. A solid check at the IdP cannot compensate for PAM accepting forged evidence or skipping mandatory conditions.

## 4. Touching a Key Differs from User Verification

WebAuthn distinguishes:

- **User presence — UP:** an interaction showing presence, such as touching the authenticator.
- **User verification — UV:** the authenticator verifies the user using a mechanism such as a PIN or biometrics.

Touching a key does not automatically mean a PIN or biometric was checked. When policy requires UV, it must request and verify the corresponding result. [Yubico — User Presence vs User Verification](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/User_Presence_vs_User_Verification.html)

This directly impacts whether a flow can be called MFA:

| Implementation | Consideration |
|---|---|
| Password and security key | Are there two appropriate factor types and does the protocol actually satisfy policy? |
| Cryptographic credential unlocked by PIN or biometrics | Is there UV evidence verified via an accepted mechanism? |
| Touch-only key without requiring UV | Cannot infer that an additional user verification factor occurred |
| Two touches on the same key | Does not automatically create two independent factors |

For the PAM flow illustrated in this lesson, the organization chooses to require a phishing-resistant credential with UV for activating sensitive administrative privileges. That is a policy choice of the model, not a claim that every deployment must use the exact same UI experience.

Client-side configuration is only part of it. The server must verify the protected result within the protocol. Do not trust a field like `user_verified: true` submitted directly by the UI.

An authenticator shared among multiple people also does not establish traceable individual identity. The organization must still manage ownership, linked accounts, and accountability for usage.

## 5. Passkeys, Security Keys, and Storage Properties

A passkey is a FIDO credential for passwordless authentication. Passkeys can be synced across devices or bound to a single device. Users can unlock credential usage via PIN or biometrics on the device; biometric data is not sent to websites like a password. [FIDO Alliance — Passkeys](https://fidoalliance.org/passkeys/)

When selecting a method for PAM, evaluate multiple properties rather than selecting by name alone:

| Property | Question to Answer |
|---|---|
| Where credential is held | Is the credential in an authenticator, platform, or sync system? |
| Exportability or sync | By what mechanism can it appear on another device? |
| UV | Which verification mechanisms are accepted and how are they checked? |
| Enrollment | Who is permitted to add credentials to privileged accounts? |
| Recovery | If a device is lost, by what path does the user regain access? |
| Organizational management | Can it be inventoried, revoked, and lifecycle-managed? |
| Usability | Does it work with admin workstations and actual access channels? |

Two options may both resist phishing at the protocol layer yet have different storage and recovery models. For instance, a synced credential introduces the need to evaluate the associated sync account and system; a device-bound credential requires a fallback plan for lost devices.

Do not assume every device with a USB port uses a phishing-resistant protocol, or that any arbitrary passkey satisfies all requirements for non-exportable keys. When targeting a specific authentication assurance level, evaluate every criterion of that level rather than only the technology name.

For high-privilege accounts, policy may restrict allowed authenticator types and storage mechanisms. The system needs technical grounds to enforce that restriction. A user naming a key "hardware key" is not evidence of credential properties.

## 6. Credential Enrollment Is a Privileged Operation

### 6.1. Right Person, Right Account

If a party who compromised a weak session can add their authenticator to an admin account, they can then use a strong method to sign in under the wrong identity. The quality of the enrollment step is therefore part of the quality of the whole system.

A PAM model can require:

1. Verifying identity and permission to enroll for the exact account.
2. Requiring appropriate current authentication before adding a credential.
3. Applying an initial issuance workflow if the user does not yet have an authenticator.
4. Binding the credential to an authoritative subject reference.
5. Logging the enrollment event, actor, and verification method used.
6. Notifying through an appropriate channel when a credential is added to the account.

In WebAuthn implementations, the server stores a credential record after verifying registration per the protocol. A key's display label only helps users recognize it and does not replace registration verification. [Yubico — WebAuthn Client Registration](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/WebAuthn_Client_Registration.html)

### 6.2. Attestation Does Not Replace All Device Checks

Attestation can provide information about authenticator provenance or characteristics to support RP policy. Using it requires an appropriate trust model and verification method. [Yubico — Attestation](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/Attestation.html)

In PAM design, do not infer from attestation alone that the admin workstation is secure, the user holds the right role, or the device satisfies all operational conditions. Those questions require separate data sources and controls.

If restricting authenticators to a certain class is required, define what evidence suffices, how missing evidence is handled, and who can modify policy. Do not use UI presentation options in place of verifiable enforcement.

### 6.3. Backup Credentials Must Be Inventoried

A separate backup authenticator may be issued to an administrator. It must be tracked for who it belongs to, how it is stored, when it may be used, and how it is revoked.

Do not turn a backup device into a shared key used by multiple people to sign in to the same account. A backup inventory also needs appropriate physical access controls or handover procedures, since a backup device is a path to administrative privileges.

## 7. Server-Side Verification and Passing Assurance to PAM

### 7.1. Not Just Checking the Signature

When PAM or the IdP acts directly as the WebAuthn RP, assertion verification must follow the complete corresponding procedure, including credential-to-account binding, challenge, service context, signature, and user verification conditions. Use server components that properly implement the protocol rather than piecing together an isolated signature check. [Yubico — WebAuthn Server Authentication](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/WebAuthn_Server_Authentication.html)

For a custom-built PAM system, design decisions also include:

- Which interactive session and purpose the challenge was issued for.
- Processing expiration, used state, and replay prevention.
- Selecting the right credential record and subject.
- Handling allowed origins and RP IDs.
- Recording failures without leaking unnecessary account details.
- Updating state so two concurrent requests do not produce unintended outcomes.

This list does not replace the specification. A handler that verifies a signature while ignoring context could accept evidence not meant for the ongoing authentication attempt.

### 7.2. When PAM Uses Federation

PAM must verify results from the right IdP and for the right receiving application. NIST specifies requirements for audience restriction and replay protection on federation assertions. [NIST SP 800-63C-4 — Assertions](https://pages.nist.gov/800-63-4/sp800-63c.html#assertions)

In this lesson's model, the integration contract must also clarify:

| Data | What PAM Must Understand |
|---|---|
| Issuer and subject | Who asserts and which identity is asserted? |
| Audience | Is the evidence intended for this PAM? |
| Method or assurance level | Does it satisfy the required authentication class? |
| Authentication timestamp | When did the relevant authentication take place? |
| Evidence expiration | Is it still accepted at verification time? |
| Session context | Does the result belong to the exact ongoing interaction? |

Claim names and value meanings depend on the protocol and integration contract. No generic `mfa` string suffices to prove phishing resistance, UV, freshness, and credential type.

In this design, PAM uses a mapping table controlled by authorized administrators. Unknown values or missing evidence are never automatically promoted to the highest level. If step-up is needed, PAM asks the IdP to perform the required authentication class and verifies the returned result.

### 7.3. Separating Authentication Events from Re-Login via Existing Sessions

Returning from an IdP can rely on an already-existing SSO session. A newly issued token also does not prove the user just reauthenticated using the required method.

Therefore, freshness must be defined by a meaningful authentication event in the integration contract, not merely when PAM received a response or refreshed a cookie. This is a critical enforcement choice when opening JIT privileges.

## 8. Step-Up Bound to Sensitive Operations

Not every dashboard view needs to require a fresh authenticator interaction. However, actions such as activating a production grant, reading a secret, or modifying PAM policy may need strong and sufficiently fresh evidence.

A step-up model can operate as follows:

1. PAM checks the user's authorization for the proposed action.
2. PAM determines the required method and freshness per policy.
3. If existing evidence is insufficient, PAM creates a new authentication transaction.
4. The transaction is bound server-side to the subject, session, and pending operation.
5. After authentication, PAM re-verifies the evidence and current authorization state.
6. PAM allows only the matching operation to proceed within the specified time limit.

Standard WebAuthn output is not automatically a business signature confirming every task detail. If PAM wants to bind a step-up to a request, resource, and action, the application must manage that relationship explicitly; do not assume the user viewed and approved transaction contents solely because they authenticated.

A server-side state description might look like:

```yaml
step_up_ref: su-maintenance-341
subject_ref: principal-oncall-17
pam_session_ref: pam-session-884
pending_operation:
  type: activate_grant
  grant_ref: grant-payments-diag-341
  request_revision: 3
required_authentication:
  policy_ref: privileged-phishing-resistant-with-uv-v2
  maximum_age_seconds: 300
transaction:
  state: pending
  expires_at: "2026-11-26T14:05:00+07:00"
  successful_use_limit: 1
```

This is mock data for application state, not standard WebAuthn fields or directly usable IdP configuration. These values must be generated and verified by an authoritative party.

If during step-up the grant is revoked or the request changes revision, completing authentication does not restore the previous permission. Strong authentication only proves what the authentication protocol and policy actually guarantee; it does not create authorization on its own.

## 9. Example: Activating a Production Diagnostic Session

### 9.1. Illustrative Policy

An on-call engineer is granted permission to read restricted status and operational logs on a payments application host. The target account and profile are designed per JEA; the credential is used by the broker through the vault.

The organization chooses these conditions:

| Condition | Illustrative Value |
|---|---|
| Subject | Personal identity permitted to use the grant |
| Authentication at activation | Phishing-resistant class with verified UV |
| Freshness | No older than 5 minutes at activation time |
| Device | Meets defined management conditions |
| Activation window | 14:00 until before 14:10, 2026-11-26, UTC+07:00 |
| Session | One session, maximum 15 minutes |
| Absolute access deadline | 14:30 |
| Channel and evidence | Via designated broker, recording mandatory |
| Secret | User not permitted to read target password |

These limits are design decisions in the example, not mandatory WebAuthn time thresholds.

### 9.2. Permitted Sequence

At 14:02, the engineer completes authentication satisfying the required class. At 14:03, PAM verifies the grant, freshness, subject, and other conditions, then allows session activation.

The session deadline is 14:18 per the 15-minute duration, before the absolute deadline of 14:30. The fact that authentication evidence later exceeds 5 minutes does not automatically mean the session must terminate at 14:07: in this example, the 5-minute threshold applies at activation time. If the organization wants reauthentication or re-evaluation mid-session, that policy must be defined separately.

The broker uses the properly scoped credential. PAM logs the link between the authentication event, grant, and session, without placing private keys, PINs, or session tokens into the audit log.

### 9.3. Cases That Must Be Blocked or Handled Separately

- The user only has generic "MFA passed" evidence and PAM cannot determine the required class.
- The relevant authentication has exceeded the freshness threshold at activation time.
- The IdP returns a result for a subject different from the grantee.
- The grant is revoked while the user is completing step-up.
- The user attempts to use the step-up result for a different grant outside the permitted transaction.
- The mandatory recorder is unavailable.
- The user demands to read the secret when the grant only allows opening a session.

In each case, the system must accurately reflect the cause and handling flow. Do not automatically switch to a broader access path just to finish the task.

## 10. Protection Boundaries: What Risks Remain?

### 10.1. Endpoints and Post-Login Sessions

Phishing resistance at the authentication step does not mean the admin workstation cannot be compromised. A controlled endpoint can expose displayed data or interfere with post-login work.

Therefore, PAM design still needs workstation management, session protection, privilege boundaries, and data controls. Possessing a good authenticator must not be assumed to make all endpoint activity trustworthy.

Similarly, cookies, tokens, and session-maintenance channels must be protected. If a login credential is hard to steal via a fake page yet the application session can still be abused via another path, the organization must address that risk at the session layer.

### 10.2. Authorized Users Performing Wrong Tasks

A properly authenticated user can still choose the wrong resource, act outside procedure, or intentionally abuse permissions. MFA does not validate the correctness of every command they execute.

Hence, combine it with approvals, least privilege, action restrictions, JIT windows, session monitoring, and outcome reconciliation. Specifically, do not use MFA success as an excuse to issue a full-privilege shell when a task only requires diagnostics.

### 10.3. Target Credentials and Bypass Paths

If users can retrieve an administrative password and sign in directly outside the broker, requiring a strong method at the PAM portal does not cover that password-based path.

Inventory actual administrative paths: consoles, VPN, SSH, RDP, APIs, cloud systems, and local accounts relevant to the infrastructure. The goal is to know which paths are governed by policy, which are exceptions, and how to restrict privileges outside controlled paths.

For workloads, do not force an unattended service to use a staff member's PIN to mimic MFA. Workload identities, short-lived credentials, and service authorization are a separate design that must integrate properly with PAM.

## 11. Recovery, Lost Authenticators, and Avoiding Protection Downgrades

### 11.1. Recovery Is an Access Path That Must Be Designed

When a user loses all authenticators, the system still needs a responsible way to handle it. One option is registering a backup authenticator in advance; other recovery options must be evaluated based on risk. [Yubico — Account Recovery](https://developers.yubico.com/WebAuthn/WebAuthn_Developer_Guide/Account_Recovery.html)

In this lesson's PAM model, three tasks can be separated:

| Task | Scope Considered |
|---|---|
| Identity recovery | Verify who is requesting to regain the account |
| Authenticator re-enrollment | Permit creating a new credential per procedure |
| Privileged access | Activated only when authorization and authentication policies are satisfied |

Do not assume a recovery code or a helpdesk verification simultaneously permits production administration. A recovery session may have restricted functionality and not yet be usable for privileged operations.

### 11.2. Do Not Let Fallbacks Defeat Policy Goals

If the same account can always select "use OTP instead" to access all production privileges, an actor can choose that path instead of the mandatory method. Therefore, fallbacks must be defined by privilege type and condition, not merely convenience.

Method changes, PIN resets, or adding devices require appropriate workflows and evidence. Helpdesk is also a party capable of impacting special privileges; recovery support permissions must be controlled.

If break-glass exists when the IdP or MFA path fails, it must be a pre-prepared path with clear subject, scope, time limits, alerting, and post-audit. Do not automatically activate broad privileges simply because of an authentication error.

### 11.3. Multi-Layer Revocation

When an authenticator is lost or suspected of abuse, determine which credential records are affected and who has authority to disable them. If authentication happens at the IdP, the procedure must act on the IdP rather than merely deleting a device label in PAM.

At the same time, policy must consider IdP sessions, PAM sessions, pending grants, and running administrative sessions. Removing a login method does not automatically prove all those objects have ended.

For credentials with multiple copies under a sync model, understand the actual revocation scope. Do not assume disabling one device automatically eliminates every copy or every session. Results must be confirmed from the relevant enforcement points.

## 12. Deploying to PAM with Measurable Scope

A rollout roadmap can begin with administrators of a lab system or a resource set with clear owners, then expand based on operational evidence.

### 12.1. Inventory Authentication Paths and Privilege Paths

Document privileged accounts, involved IdPs, access channels, permitted authenticator types, recovery procedures, and applications not yet receiving necessary authentication context.

Do not inventory only users who possess passkeys. Inventory every path that can lead them to administrative privilege, including fallback paths and support accounts.

### 12.2. Define Verifiable Policies

Instead of "enable MFA for admins", a clearer objective can be:

> Every activation of a production grant under the selected profile must have authentication evidence at the specified class, sufficiently fresh, from a trusted IdP; grants and sessions remain subject to separate limits.

Policies must state how to handle missing claims, an IdP failing to satisfy step-up, users lacking sufficient enrolled methods, and service outages. Missing data must never be treated as satisfied.

### 12.3. Prepare Operations Before Broad Rollout

Provide guides for enrollment, backup authenticator usage, loss reporting, recovery handling, and verify workstations or access channels requiring support. Administrators need to understand which services they are expected to authenticate to and how to report unusual interactions.

Training remains helpful, yet it does not replace protocol properties. The goal is for the system to protect properly even when users do not spot a fake page.

### 12.4. Measure Both Effectiveness and Availability

Track the rate of activations actually meeting policy, denials due to insufficient evidence, frequency of recovery use, device loss incidents, and time to confirm revocation.

Do not use the number of MFA prompt appearances as the sole metric. A system that prompts often without checking proper context may still fail to achieve its goal.

## 13. Evidence to Retain

A privilege activation event should correlate:

- Verified subject and issuer of the authentication result.
- Method classification per integration contract.
- Time of authentication and time PAM evaluated freshness.
- Policy reference, version, and evaluation outcome.
- Step-up transaction if applicable.
- Request, grant, resource, session, and actual actor.
- Related grant, denial, expiration, or revocation outcomes.

If credential references must be retained for investigation, restrict viewing permissions and purpose of use. Do not log PINs, private keys, recovery codes, session cookies, or usable tokens.

Audits should distinguish "authentication met requirements", "permission granted", and "session opened". The three events can have different outcomes. A successful authentication whose grant was revoked must still result in denial of privilege use.

Logs must also reflect unconfirmed parts of a revocation. Merely sending a session-termination command is not enough to record that all access has ended.

## 14. Practicing in an Authorized Environment

Practice can be conducted using a lab RP/IdP and a test PAM path with accounts lacking production privileges. The checks below focus on desired behavior without needing to stage an actual phishing campaign.

| Lab Scenario | Result to Verify |
|---|---|
| Valid credential, UV, and context satisfying policy | Authentication succeeds; privilege grant still passes separate checks |
| Missing UV in a mandatory flow | Evidence is not treated as meeting the required class |
| Stale or already-used challenge | Does not create a new valid use |
| Unaccepted origin or RP context | Verification fails |
| Federation result with wrong audience or subject | PAM rejects usage |
| Strong but stale evidence | Requires step-up or denies per policy |
| Grant revoked during authentication | Grant activation is not allowed |
| Recovery session only | Does not automatically hold production privileges |
| Credential revoked | That credential cannot perform new authentications; existing sessions handled per policy |
| Mandatory recorder fails | Does not automatically fall back to a direct path |

If using virtual authenticators in a lab, results verify integration logic but do not prove hardware characteristics, key storage, or real-world issuance workflows.

Practice output should be an evidence chain from authentication to grant decision and session outcome. Reviewers should see not only "MFA succeeded", but also which method was accepted, which context was verified, and which actual permissions were allowed.
