# AAL3

A user may have MFA enabled yet still be tricked into entering a code on a fake site. A system may deploy security keys yet allow account recovery via a much weaker path. An application may receive a token stating "MFA" without knowing which method was used or whether that result is still fresh enough.

These scenarios demonstrate that authentication assurance level is not decided by the number of login screens or a device name.

**Authentication Assurance Level 3 — AAL3** is the high authentication assurance level in the NIST framework chosen for this lesson. It ties to a set of requirements covering authenticators, cryptographic protocols, multiple factors, verifier impersonation resistance, and lifecycle management. A product labeled "hardware" or "MFA" is insufficient to self-assign the AAL3 label.

## 1. Scope and the Question AAL3 Answers

### 1.1. State Standard, Version, and Profile Explicitly

This lesson explains AAL3 from the architectural perspective of **NIST SP 800-63-3**, where authentication requirements are presented in the SP 800-63B guidance of the corresponding document suite.

This lesson is not an exhaustive compliance checklist. When deploying under another revision or profile, corresponding requirements must be re-determined—especially for authenticators, cryptographic validation, session limits, and federation mechanisms.

An assurance label should carry basis metadata such as:

```text
Framework: applicable framework
Version: version
Profile: deployment requirement set if any
Level: evaluated level
Basis: source and basis of the result
```

Do not treat a `3` value in a configuration as proof that the system has achieved level 3.

### 1.2. AAL Focuses on Authentication

AAL relates to confidence that the accessing party controls the authenticators bound to the account per appropriate processes.

It does not by itself prove:

- The user's legal name.
- Current employment status.
- Authority to represent an organization.
- Permission to read a specific resource.
- That all devices or post-login sessions cannot be compromised.

Questions about real-world identity, access permissions, devices, and sessions require separate bases.

### 1.3. Distinguishing AAL, IAL, and FAL

| Assurance Dimension | Focus | Example Question |
|---|---|---|
| IAL | Identity proofing per applicable framework | Through which process was the account bound to the claimed identity? |
| AAL | Authentication and authenticator control | To what level does this access prove control of the authenticator? |
| FAL | Assurance in identity federation | How is the authentication result conveyed and used across a federation relationship? |

The dimensions are related but do not substitute for one another.

An account can use strong authentication without the application collecting legal names. Conversely, a proofed account still needs login and recovery protection.

Do not automatically require or infer IAL3 simply because a feature requires AAL3. Selecting levels must rely on system requirements and the applicable framework.

## 2. Core Properties of AAL3

Within the SP 800-63-3 scope of this lesson, AAL3 is not merely "adding one more factor" to an arbitrary method.

### 2.1. Authentication via Cryptographic Protocol

The authenticating party must provide appropriate cryptographic proof of control over a key bound to the account.

Conceptual model:

```text
Verifier generates fresh challenge
    ↓
Authenticator uses secret key per protocol
    ↓
Verifier checks evidence against registered key or relationship
    ↓
Accept or reject authentication attempt
```

Challenges and protocol bindings help prevent reuse of old evidence. Resending a static string does not share the same properties.

However, having a signature is insufficient. The signature must belong to the exact expected protocol, transaction, account, and recipient.

### 2.2. Appropriate Factors and Hardware

AAL3 in this scope requires multiple factors and the use of hardware-based authenticators under accepted configurations.

Factors may be combined within a single multi-factor authenticator or via a suitable combination. Not every configuration needs the same interface or the same number of devices.

What matters is proving the necessary factors and properties, not counting interaction steps.

For example:

- Touching a device does not necessarily check a knowledge or biometric factor.
- Two passwords do not automatically become two independent factor types.
- Having a hardware device does not mean every protocol the device executes is phishing-resistant.
- A multi-factor authenticator may perform local checks, yet the verifier still needs to verify results via supported mechanisms.

### 2.3. Keys Protected with the Right Properties

A crucial architectural requirement is protecting authentication keys via hardware and controls matching the target level.

One must know where keys are generated and stored, how they can be exported or copied, which software can request key usage, and what activation controls apply.

A private key file on disk does not inherently share the same properties as a key protected by a hardware authenticator.

If a mechanism permits exporting or syncing keys, it must not be assumed to satisfy the key protection requirements of an AAL3 profile. That model must be evaluated accurately.

### 2.4. Verifier Impersonation Resistance

**Verifier impersonation resistance** is a critical property of AAL3 in this lesson's scope: authentication evidence is bound so that it cannot simply be relayed to a fake verifier and used as if at the real verifier.

A user may be tricked into interacting with a fake site. Protocols resisting this form of impersonation help prevent the authenticator from producing evidence usable successfully at the wrong recipient.

HTTPS protects the connection to a domain, yet a phishing site can also have HTTPS for its domain. Merely seeing a secure-connection icon is insufficient to conclude one is authenticating with the exact intended service.

### 2.5. The Entire Deployment Must Satisfy Requirements

Beyond visible traits, the framework includes requirements covering cryptography, authenticators, verifiers, lifecycle management, and sessions.

Conditions regarding cryptographic modules or validation must be cross-checked against the exact revision and profile. Do not infer that a device with a compatible UI meets all requirements.

This lesson focuses on explaining the line of reasoning; it does not substitute for inspecting technical dossiers and full deployment requirements.

## 3. Why "MFA" Is Insufficient to Conclude AAL3

### 3.1. Passwords and One-Time Codes Have Limits

A password combined with a one-time code can form a multi-factor flow under an appropriate design. Yet if the user can enter both into a fake site and the code is relayed, that flow lacks the verifier impersonation resistance needed for AAL3.

Short code lifetimes or single-use limits do not prevent relaying while the code remains valid.

A hardware token merely displaying an OTP code also does not automatically become a phishing-resistant cryptographic protocol. How evidence binds to the recipient must be evaluated.

### 3.2. Multiple Confirmation Prompts Are Not More Factors

An application might ask for a password, send a code, prompt to click confirm, and ask extra profile information.

Increasing step counts does not make a flow achieve AAL3. Some information may share the same factor type, be self-asserted, or be easily relayed.

Extra steps also cannot compensate for protocols or key management lacking mandatory properties.

### 3.3. Biometrics Are Not Real-World Identity

A local biometric check can be used to activate an authenticator under an appropriate design. It does not automatically tell the RP that the user is an individual with a specific legal name.

Must distinguish:

- Local user check or activation.
- Cryptographic evidence received by the verifier.
- Identity proofing results binding the account to a claimed identity.

Do not log "Correctly identified Nguyễn Lan" simply because the device reported a successful biometric check.

## 4. Security Keys, Passkeys, and Signals to Understand Correctly

### 4.1. Technology Names Are Not Assurance Levels

WebAuthn and related mechanisms can support binding authentication to RP scope and origin per protocol design.

To evaluate a deployment, one still needs to know:

- What actual type the authenticator is.
- How keys are protected.
- Which activation factor or mechanism is checked.
- Whether the verifier checks exact evidence and protocol conditions.
- Whether the enrollment, recovery, and governance model satisfies the profile.
- Whether applicable validation requirements are met.

Do not assign AAL3 to everything the UI calls a "passkey" or "security key".

### 4.2. User Presence and User Verification Have Different Meanings

A touch may indicate the user is present or intends to interact within the protocol context. It does not necessarily check a PIN or biometric.

Checking the user via local PIN or biometrics carries separate requirements and outcomes.

The verifier must check signals according to protocol and profile rules, rather than merely seeing the authenticator return a signed response.

### 4.3. Backups Do Not Necessarily Require Copying the Same Key

Backup authenticators can be designed by enrolling separate authenticators per policy. Each authenticator has its own keys and managed lifecycle.

This differs from exporting the same key to every device.

Backup authenticator count does not create an "AAL4" level. It supports continuity and recovery if each authenticator and management process meets relevant requirements.

## 5. Evaluating an Actual Authentication Event

### 5.1. From Policy to Transaction

The system must define the required profile before accepting results. An illustrative configuration:

```text
Internal profile: privileged-hardware-authentication
Reference framework: NIST SP 800-63-3
Target level: AAL3

Evidence groups to evaluate:
  authenticator and key protection properties
  authentication factors and activation mechanism
  protocol and verifier binding
  enrollment status, revocation, and lifecycle management
  applicable cryptographic and validation requirements
  session and reauthentication policy
```

An internal profile does not by itself prove standard compliance. It must be mapped and operated properly.

The client must not self-send `aal=3` or `hardware=true` and have the server accept that label.

### 5.2. Illustrative Flow Using a Cryptographic Authenticator

```mermaid
sequenceDiagram
    participant U as User
    participant A as Authenticator
    participant V as Verifier
    participant P as Application and PEP
    U->>V: Initiate authentication or step-up
    V->>V: Create transaction and time-limited challenge
    V-->>U: Send request per protocol
    U->>A: Activate via required mechanism
    A-->>U: Generate protocol-bound cryptographic evidence
    U->>V: Return evidence
    V->>V: Verify evidence, transaction, and credential
    V->>V: Evaluate profile actually satisfied
    V-->>P: Provide trusted authentication context
    P->>P: Check freshness, permissions, and resource
```

The diagram does not mean every UI operation is directly signed by the authenticator. If an application needs to confirm specific transaction contents, that is an additional requirement that must be explicitly designed.

### 5.3. Checking via an Appropriate Protocol Library

For an illustrative WebAuthn deployment, the verifier must check bindings such as challenge, origin, RP scope, cryptographic evidence, registered credential, and policy-required signals.

Those checks should be performed by supported libraries and mechanisms under proper configuration. Do not self-verify by looking at a `success=true` field in browser-sent JSON.

If using attestation or metadata as a basis for authenticator type and properties, verify sources, trust chains, and appropriate acceptance policies. Self-asserted device labels do not replace that basis.

Even when protocol evidence is valid, the system must still determine whether the deployment meets the AAL3 profile. Valid evidence from an out-of-profile authenticator is not automatically elevated.

### 5.4. Pseudocode Separating Cryptographic Verification from Assurance Evaluation

```text
function finishStrongAuthentication(request):
    transaction = consumeBoundAuthenticationTransaction(request)
    if transaction is missing or expired:
        rejectAndStop()

    candidateCredential = resolveCandidateRegisteredCredential(
        request,
        transaction
    )

    if candidateCredential is missing or revoked:
        rejectAndStop()

    verification = authenticationLibrary.verifyResponse(
        response = request,
        expectedTransaction = transaction,
        registeredCredential = candidateCredential,
        verifierConfiguration = trustedVerifierConfiguration()
    )

    if verification is not valid:
        recordAuthenticationFailureWithoutSecrets()
        rejectAndStop()

    account = resolveAccountFromVerifiedCredential(candidateCredential)
    if account is disabled:
        denyAndStop()

    if transaction is stepUp and account does not match transaction.subject:
        rejectAndStop()

    achievedProfile = assurancePolicy.evaluate(
        verifiedEvent = verification,
        credentialEvidence = candidateCredential.assuranceEvidence,
        lifecycleState = candidateCredential.lifecycleState,
        verifierState = trustedVerifierState()
    )

    if achievedProfile does not satisfy transaction.requiredProfile:
        rejectOrStartAnAppropriateNewFlow()

    authenticationContext = createTrustedAuthenticationContext(
        account = account,
        achievedProfile = achievedProfile,
        authenticatedAt = currentTrustedTime()
    )

    establishOrReplaceSessionContext(authenticationContext)
    recordAuthenticationResult(account, achievedProfile)
```

This is responsibility pseudocode, not an API of a specific library or a full compliance verification process.

Looking up a candidate credential does not yet prove identity. Identity is established only after evidence is verified against an appropriate registered binding.

Achieved profile is computed from actual evidence. Do not treat the profile requested by the client as the completed profile.

## 6. Using AAL3 in Access Decisions

### 6.1. Permissions and Authentication Level Must Both Be Satisfied

A sensitive operation might have a policy:

```text
Allow changing authorization configuration when:
  account is active
  and subject has appropriate permission within resource scope
  and authentication profile meets the defined AAL3 requirement
  and authentication event is still fresh enough per policy
  and other business conditions are satisfied
```

Completing AAL3 does not grant an administrative role. Someone lacking permissions must still be denied after strong authentication.

Conversely, an administrator with the appropriate role may need step-up if the current session does not meet authentication requirements.

The PEP is where those conditions are enforced before the operation occurs.

### 6.2. Having a Strong Authenticator on the Account Does Not Mean the Session Uses It

An account may have multiple methods enrolled. If the user logs in using a weaker method, the application must not assign AAL3 merely because the account owns a hardware key.

Must distinguish:

```text
Capability:
  account can perform a strong method

Event:
  which method and conditions were actually satisfied

Session:
  which context is currently active and valid
```

A `security_key_registered=true` field only states capability or registration state; it does not prove the current event.

### 6.3. Step-Up Must Preserve the Exact Subject and Transaction Intent

When an active session needs additional authentication, the step-up transaction must bind to the exact account and context.

Do not accept a user authenticating another account and attaching that strong level to the old session.

After successful step-up, the application must re-evaluate permissions and resource state. While the user was authenticating, a role may have been revoked or the resource may have changed.

If protecting a specific action, the application must prevent target parameters or resources from changing after the authentication step. Do not assume AAL3 automatically signs and confirms all business data.

### 6.4. Number of Confirmations Does Not Replace Permission Decisions

Requiring users to touch a key multiple times does not fix a wrong-tenant policy or overly broad administrative privileges.

Least privilege must still constrain subject, action, resource, and privilege duration per the system's model.

AAL3 provides one piece of security basis; it does not make the remaining parts optional.

## 7. Registering, Replacing, and Recovering Authenticators

### 7.1. Key Registration Is a Security Operation

If an attacker hijacks a weak session and is allowed to freely register their own key onto the account, subsequent cryptographic authentications will be valid yet belong to an unauthorized person.

Binding authenticators to the exact subscriber/account, enrollment conditions, and authority to make changes must be controlled.

Depending on the profile, existing sufficient authentication, recovery workflows, or other accepted controls may be needed. Do not skip this requirement simply because the new authenticator has strong hardware properties.

### 7.2. Managing Backup Authenticators

Backup authenticators must be pre-registered and managed per policy.

A backup mechanism can preserve authentication properties when each authenticator and binding workflow meets requirements. However, a weaker backup path must not silently retain the AAL3 label.

For example, if a user loses a key and accesses via another method, the system must record the profile actually satisfied. Sensitive permissions are unlocked only when conditions are met.

Recovery usability and assurance requirements must be solved via explicit design, not an immutable assurance label.

### 7.3. Support Staff Must Not Arbitrarily Bypass Constraints

A support call or easily known profile info is insufficient to issue a new authenticator capable of controlling a privileged account.

Defined procedures, operator controls, appropriate verification steps, and change audit trails are required.

If recovery has not re-established sufficient basis, the system can restrict permissions per policy until necessary requirements are completed. Do not grant sensitive permissions just to let a user "log in temporarily."

### 7.4. Revocation Is Not Just Removing a Device from the UI

When an authenticator is lost or suspected compromised, inspect:

- Credential status at the verifier.
- Sessions created using that credential.
- Related refresh tokens and access tokens.
- Ability to receive or bind new authenticators.
- Activated special privileges.
- Federated systems that received earlier authentication results.

Disabling a credential blocks new sign-ins, yet does not implicitly terminate all issued sessions.

Clear revocation mechanisms and timing bounds are needed. Removing a device name in the UI does not prove all related access paths have stopped.

## 8. Sessions, Reauthentication, and SSO

### 8.1. Authentication Results Must Retain Proper Context

After an authentication event, applications typically create sessions so users do not repeat the entire protocol for every request.

Context may need to store:

- Authenticated subject.
- Profile actually achieved and basis.
- Authentication timestamp.
- Session constraints and timeouts.
- Credential or event reference for revocation if needed.
- Source providing the result.

Storing this does not replace session protection requirements. If a cookie or bearer token is stolen, others can exploit the granted context within the mechanism's scope.

HTTPS, cookies/tokens, session hijacking protection, session termination, and related controls must be managed per architecture.

### 8.2. Session Lifetimes Differ from Token Lifetimes

A token can expire while an application session persists, or a session can be terminated before a token reaches expiration.

AAL3 policy under the applicable revision must translate into appropriate overall limits, inactivity limits, and reauthentication conditions.

Do not allow continuous token refreshing to extend an old authentication result indefinitely.

Similarly, do not treat a fresh token as proof that the user just touched a key or re-performed required factors.

### 8.3. Distinguishing Issuance Time from Authentication Time

In federated identity systems, token issuance time is not necessarily when the user just authenticated.

The RP must use verified data with appropriate semantics for freshness requirements. Do not take `iat` and assume it represents a fresh user authentication.

If initiating a reauthentication flow, the RP must verify the outcome meets its requested condition. Redirecting to an IdP and returning does not prove a hardware authenticator was just used.

### 8.4. RPs Need Clear Assurance Contracts

An RP receiving results from an IdP needs to know:

- Which profiles the IdP is trusted for.
- Which standard and revision the profile belongs to.
- Which claims or fields carry the result.
- How issuer, recipient, and transaction bindings are verified.
- How methods and authentication time are interpreted.
- Session limits and cross-system revocation.

An `acr` string containing the number 3 does not automatically mean AAL3. An `amr` string containing "mfa" also does not prove full compliance.

If an RP relies on an IdP to confirm the achieved level, appropriate basis and responsibility must support that trust. RPs do not directly observe the user's authenticator in every architecture.

FAL and federation protocol validation are separate parts that must meet requirements. Strong user authentication does not fix an RP accepting tokens with the wrong audience or binding the wrong account.

### 8.5. An HSM Signing Tokens Does Not Mean Users Achieve AAL3

An IdP may protect token-signing keys with hardware. That relates to protecting the IdP's keys and the results it issues.

It does not state which method the user authenticated with.

Must distinguish:

```text
IdP's token-signing key
    → protects result issuance per IdP mechanisms

User's authentication key
    → participates in proving authenticator control

A service's workload permissions
    → software identity problem
```

Do not use "the system has an HSM" to assign AAL3 to all users or all services.

## 9. What AAL3 Protects Against and Remaining Limits

### 9.1. Risks Addressed by Specific Properties

Conceptual relationships:

| Risk | Related Property or Control |
|---|---|
| Copying and reusing old evidence | Challenges, freshness, and protocol bindings |
| Impersonating verifier to capture evidence for elsewhere | Verifier impersonation-resistant protocol |
| Stealing easily copyable software secrets | Hardware key protection and appropriate controls |
| Losing only one factor | Multi-factor configuration meeting profile |
| Attaching an attacker's key to an account | Controlling authenticator registration and replacement |
| Recovering account via a weaker path | Recovery process not falsifying assurance labels |

Each property solves a group of risks. Do not use one control to conclude all other risks have disappeared.

### 9.2. Does Not Replace Application and Endpoint Protection

AAL3 does not automatically prevent:

- Deliberate abuse by an authorized person.
- Wrong-tenant policies or overly broad permissions.
- Applications modified to bypass checks.
- Devices or browsers compromised in ways beyond authenticator capabilities.
- Data exfiltrated after legitimate access.
- Improperly protected post-authentication sessions.
- Business transactions having parameters tampered at the application layer.

Least privilege, separation of duties, session controls, endpoint protection, and auditing must still be maintained.

Protocol phishing resistance also does not mean a user cannot be tricked into performing a harmful operation on the real application itself. Authenticating the right subject and confirming business intent remain separate analyses.

## 10. Data Models and Auditing

### 10.1. Storing Achieved Levels with Basis

An illustrative structure for context after evaluation:

```json
{
  "subject_account_id": "account-2048",
  "authentication_event_ref": "authentication-event-71f",
  "assurance_basis": {
    "framework": "NIST_SP_800_63",
    "version": "3",
    "local_profile": "privileged-hardware-authentication",
    "evaluated_level": "AAL3"
  },
  "authenticated_at": "2026-10-01T08:00:00Z",
  "credential_ref": "credential-28a",
  "context_source": "trusted-verifier"
}
```

The schema only illustrates representation. The `evaluated_level` field should only be written when a suitable process and basis exist for the entire target level; the field's presence does not prove it.

Do not let clients set these values. If results arrive from an IdP, validate and map per accepted contracts.

### 10.2. Separating Enrollment, Authentication, and Permission Usage

Distinct events may include:

- Authenticator enrollment.
- Credential replacement or revocation.
- Authentication start and completion.
- Failure to meet required profile.
- Step-up success.
- Session expiration or cancellation.
- Sensitive operations allowed or denied.

Successful key registration is not a strong authentication event for all subsequent sessions. Step-up success is also not a permission grant for all operations.

Logs must preserve these distinctions alongside request IDs or appropriate event references.

### 10.3. Minimizing Sensitive Data in Logs

Do not log:

- Private keys or activation secrets.
- PINs.
- Biometric templates.
- Recovery codes.
- Session cookies or full access tokens.
- Full technical authenticator payloads when only a reference is needed.

In a local biometrics model, the RP does not need to collect biometric templates just to record that an authentication condition was satisfied.

Attestation or device references can create sensitive linkable data. Store and share only what is needed, with appropriate access permissions and retention limits.

### 10.4. Controlling Assurance Configurations

Changes that can degrade assurance levels include:

- Permitting new authenticator types.
- Dropping protocol binding checks.
- Changing metadata sources or trust configurations.
- Accepting a different recovery flow.
- Altering claim-to-assurance-level mappings.
- Relaxing session timeouts or reauthentication rules.
- Allowing new key registration from an insufficiently substantiated context.

These changes require owners, audit trails, and impact assessments. Profile names should not remain unchanged while their contents no longer satisfy the declared level.

## 11. Examples and Reasoning

### 11.1. Hardware OTP Token

A user has a handheld device displaying a one-time code and types the code into a website.

**Analysis:** hardware exists, yet the protocol must be inspected. If the code can be entered into a fake verifier and relayed, one cannot rely solely on the device to conclude AAL3 verifier impersonation resistance is satisfied.

### 11.2. Security Key Enrolled, Logged In via Another Method

An account has a security key, yet the current session was created via a fallback method not meeting the target profile.

**Analysis:** record only the level actually achieved. For operations requiring AAL3, an appropriate flow is needed before granting access. Account capability does not replace the session event.

### 11.3. Passkey with a Key-Syncing Model

An application supports a credential syncable across devices.

**Analysis:** key export, copying, and protection models must be evaluated against the applicable profile. Do not assign AAL3 merely because the UI calls it a passkey or it resists certain phishing types.

Phishing resistance and hardware/key-protection requirements are properties that must be satisfied concurrently when required by the target level.

### 11.4. IdP Issues a New Token Without Reauthentication

The RP receives a new token, yet the user did not re-execute the authentication method.

**Analysis:** the new token may reflect an existing session. The RP must not use issuance time to assume a fresh authentication event. Timestamp, profile, and contract conditions must be verified.

### 11.5. Recovery via a Weak Channel Yet Retaining AAL3

A user loses a key. Support lets them into the account via another confirmation step and keeps the AAL3 label on the session.

**Analysis:** the label no longer reflects the actual basis. Appropriate recovery procedures and permission restrictions are needed until target-level requirements are re-satisfied.

### 11.6. AAL3 Succeeds Without Resource Permissions

Lan completes authentication under an AAL3 profile yet requests permission changes in a tenant she does not administer.

**Analysis:** deny per authorization. Strong authentication does not create missing memberships or permissions.

## 12. Common Design Mistakes

| Mistake | Consequence | Appropriate Design |
|---|---|---|
| Counting MFA steps to assign AAL3 | Overlooks protocol and authenticator properties | Evaluate the entire profile per version |
| Having hardware is enough | Confuses OTP, key storage, and impersonation-resistant protocols | Verify each required property |
| Having a signature makes all results trustworthy | Accepts evidence for wrong transaction or recipient | Check full protocol bindings |
| Trusting assurance flags from client | Self-elevates authentication level | Build context from trusted verifiers |
| Key registered means every session is AAL3 | Assigns wrong actual method | Record and use per-event outcomes |
| Treating token refresh as fresh auth | Extends freshness without basis | Maintain authentication timestamps and reauthentication policy |
| Weak recovery flow without changing label | Bypass to take over privileged accounts | Manage recovery per target level requirements |
| Confusing token-signing HSM with user authenticators | Assigns assurance at wrong layer | Separate IdP keys, user credentials, and workloads |
| AAL3 grants admin permissions automatically | Breaks authorization boundaries | Check roles, scopes, and resources separately |
| Revoking keys while ignoring sessions | Old access persists | Design revocation across related contexts |

## 13. Design Questions You Must Be Able to Answer

1. Under which standard, version, and profile is AAL3 applied?
2. Which specific properties do the authenticator and protocol satisfy?
3. How are keys generated, protected, activated, and whether they can be copied?
4. What factors are actually verified?
5. By which mechanisms does the verifier resist impersonation and evidence reuse?
6. From where is evidence of authenticator type, validation, and lifecycle managed?
7. How are achieved results of each authentication event generated and protected?
8. Does step-up bind to the exact subject and remain fresh enough for the operation?
9. Do registration, replacement, and recovery preserve the right assurance level?
10. Within what timeframe does credential revocation impact sessions and tokens?
11. If using SSO, which claims and profiles does the RP trust, under which contract?
12. Are roles, memberships, and resource permissions verified independently?

## 14. Key Takeaways

Within the NIST SP 800-63-3 scope of this lesson, AAL3 demands a set of properties covering cryptographic authentication, multiple factors, hardware-based authenticators, and verifier impersonation resistance, along with corresponding deployment and lifecycle requirements.

MFA, hardware keys, passkeys, or HSMs are not by themselves AAL3 certifications. Achieved levels must rely on authenticators, protocols, authentication events, management workflows, and the profile actually satisfied.

AAL3 does not replace IAL, FAL, or authorization. Systems still need session protection, recovery, freshness checks, least privilege, and sufficient basis recorded to explain who authenticated and how before executing operations.
