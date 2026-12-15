# Assurance requirement

## 1. What is an assurance requirement?

An **assurance requirement** is a requirement specifying the level of confidence and evidence needed before a system accepts an identity, an authentication event, or an assertion transferred between systems. It answers the question: how confident must the system be that the requester claiming access is indeed the registered principal, controls a valid authenticator, and is performing the action in the right context?

An application should not demand the same level of verification for every action. Viewing a public help page may not require login. Viewing a personal profile requires a valid session. Changing a password, adding a passkey, changing a recovery email, granting administrative privileges, or transferring funds requires stronger, fresher evidence bound to the specific action.

Assurance is not merely counting factors. Two steps may rely on the same factor, the same device, or an already compromised session. An authentication attempt may use a password and OTP yet remain vulnerable to phishing; a passkey may resist phishing better, but the resulting session may persist for too long. An assurance requirement must describe the required properties, how they are verified, how long they remain valid, and the consequences when they are not met.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, assurance requirements connect credentials, passwords, MFA, passkeys, certificates, tokens, sessions, identity proofing, federation, step-up, and account recovery. Designers need to translate an action's risk level into enforceable and testable policy.

After this lesson, learners can:

- Distinguish identity assurance, authentication assurance, and federation assurance.
- Explain IAL, AAL, and FAL in frameworks such as NIST SP 800-63.
- Translate risk classifications into concrete authentication requirements.
- Evaluate phishing resistance, replay resistance, user verification, and authenticator binding.
- Define freshness, reauthentication, and step-up requirements.
- Evaluate passkeys, passwords, OTPs, certificates, and workload credentials against a threat model.
- Build policies for sessions, federation, recovery, and sensitive transactions.
- Handle assurance downgrades, missing evidence, and dependency outages.
- Record authentication context without blindly trusting client-asserted claims.
- Design a test matrix and audit evidence for each assurance requirement.

## 2. Assurance is not a single score

The term assurance can be used broadly in security architecture, but frameworks define distinct dimensions. A system needs to be explicit about what it is demanding evidence for.

Three dimensions commonly referenced in the NIST SP 800-63 series:

- **Identity Assurance Level (IAL):** the level of confidence in the identity proofing and verification process when establishing or binding an identity to a real person.
- **Authentication Assurance Level (AAL):** the level of confidence in the authentication process at a point in time, based on the authenticator, how it is used, and related controls.
- **Federation Assurance Level (FAL):** the level of protection when an Identity Provider conveys an assertion or authentication information to a Relying Party via federation.

These three dimensions answer different questions. A person may have undergone high-assurance identity proofing yet currently be using a weak or stale session. A login may use a strong authenticator, yet the federated assertion is transmitted with inadequate protection. A passkey can prove control over a credential, but does not by itself prove the proofing level under which initial identity attributes were verified.

| Assurance dimension | Question | Evidence examples |
| --- | --- | --- |
| IAL | How reliably has the identity been proven? | Proofing process, evidence verification, binding to subject |
| AAL | How strong is this authentication event? | Authenticator, factors, user verification, phishing/replay resistance |
| FAL | How well is the federated assertion protected? | Signature, audience, recipient, transaction binding, assertion protection |

Do not sum IAL + AAL + FAL into a single score. A requirement may set separate thresholds for each dimension or not require one of them. For example, an internal API authenticating a workload may require assurance of the client key and workload identity without needing an individual's IAL.

### 2.1. Assurance frameworks and applicable versions

NIST SP 800-63 is a widely referenced set of guidelines on digital identity. Organizations may also need to comply with industry standards, regulations, system profiles, or internal policies. Always specify the applicable version and profile because definitions, authenticator options, and implementation requirements can be updated.

Do not treat AAL/IAL/FAL names as marketing labels to self-assign to a product. Map against the normative requirements of the organization's accepted version, credential types, operational procedures, and actual evidence. An assurance claim requires scope, owner, evidence, and a review date.

## 3. Separating identity proofing from authentication

Identity proofing and authentication typically occur at different times.

**Identity proofing** establishes the link between a person and an identity in the system. Depending on risk, the process may verify documents, authoritative data sources, the person's presence, or verification via an authoritative organization.

**Authentication** checks whether the current requester controls an authenticator bound to the principal. It may use a password, passkey, certificate, security key, or another method per policy.

Example:
1. A user completes identity proofing when opening an account.
2. The system binds one or more authenticators to the account.
3. Subsequent logins verify the authenticator.
4. When the user loses an authenticator, recovery may require re-proofing or alternative evidence.
5. When the user changes identifying information, the system may require additional proofing.

A passkey login does not automatically raise IAL. A document check does not automatically give subsequent sessions a high AAL. An assurance requirement must state which dimension is being satisfied and what evidence supports the conclusion.

## 4. Authentication assurance: what makes an authentication stronger?

AAL is not simply the number of screens or prompts. Properties to consider include:

- Number and types of factors proven.
- Independence between factors.
- Resistance to phishing and verifier impersonation.
- Resistance to replay.
- Proof of possession of the authenticator.
- User verification or user presence as required.
- Protection of secrets/private keys.
- Binding of the authenticator to the account and device.
- How enrollment, rotation, revocation, and recovery are managed.
- Freshness of the authentication event and session.
- Protection of the transport channel and transaction context.

### 4.1. Factor count is not enough

Three traditional factor categories:
- Knowledge: something the user knows, such as a password or PIN.
- Possession: something the user has/controls, such as a security key or a device holding a private key.
- Inherence: biometric characteristics, such as a fingerprint or face.

Two different passwords are still the same knowledge factor. A password and security questions also typically rely on knowledge. Two OTPs sent to the same phone may not create two independent factors. A single compromised device can undermine multiple factors at once.

When evaluating MFA, ask whether each factor is independent across credential source, device, channel, and threats. Counting prompts is no substitute for analyzing independence.

### 4.2. Possession and proof-of-possession

A token value stored in a file does not by itself prove the device controls a private key. Proof-of-possession typically uses a signature or MAC over a challenge to prove the requester has the ability to use the key.

The server must verify:
- The registered public key or shared-key reference.
- A server-generated challenge that is unexpired and unused.
- Signature/MAC matching the expected algorithm and key.
- Correct audience, issuer, client, and transaction context.
- The key has not been revoked.
- The request is bound to the right principal and action.

### 4.3. User presence and user verification

User presence indicates user action or presence according to the authenticator's mechanism. User verification indicates the authenticator verified the user via a supported method, such as biometrics or a PIN.

These two properties are not synonymous. In WebAuthn, a relying party can check the User Present and User Verified flags in authenticator data per policy. Do not infer that every assertion involved biometrics merely because user verification succeeded.

## 5. IAL: requirements for identity proofing

IAL focuses on the process of establishing identity, the quality of evidence, and the confidence in the link between a real person and an account.

Design questions:
- Does the system need to know who this person is, or is a pseudonymous account sufficient?
- Does identity affect rights, obligations, or valuable assets?
- Which evidence sources are trustworthy and valid?
- Is verification of documents, independent data sources, addresses, or issuing organizations required?
- Is it necessary to verify that the applicant is the rightful subject of the evidence?
- Does the process resist forgery, deepfakes, or synthetic identities?
- How long is proofing data retained and who can view it?
- Are there error-correction, appeals, and re-proofing processes?

### 5.1. Avoid excessive proofing collection

Not every service needs a legal name, date of birth, or identity documents. If a product only needs an account to store non-sensitive preferences, demanding strong proofing may be disproportionate and create unnecessary sensitive data.

Conversely, financial services, legal entitlements, or identity-bound operations may require proofing per applicable standards. Decisions must be based on impact, obligations, and threat model, not mere convenience.

### 5.2. Proofing lifecycle

IAL is not necessarily immutable across the account lifecycle. Define when:
- Evidence expires or is revoked.
- Identity attributes change.
- There are indicators of identity fraud.
- An account is transferred or merged.
- Recovery requires re-verification.
- A user requests information correction.

Do not treat a scan stored years ago as permanent proof if the underlying source may be revoked or the identity has changed.

## 6. FAL: requirements for federation

Federation allows an Identity Provider (IdP) to authenticate a principal and pass an assertion to a Relying Party (RP). The RP must trust the issuer and validate the assertion in context.

FAL focuses on how assertions are created, sent, bound, and protected. Questions include:
- Does the RP verify the signature and issuer?
- Are audience/recipient correct for the RP?
- Does the assertion have a short lifetime and transaction binding?
- Is it protected against replay and substitution?
- Is the assertion protected from exposure or tampering in transit?
- Does the RP verify state/nonce/correlation with the initial request?
- Are released attributes minimized?
- How are logout, account disablement, and revocation propagated?

### 6.1. OIDC and SAML

In OpenID Connect, the RP validates the ID Token per protocol: signature, issuer, audience, expiry, nonce if sent, and relevant claims. OAuth access tokens are for accessing resource servers; do not confuse an access token with an ID Token.

In SAML, the service provider validates signature, issuer, audience restriction, recipient, destination, time conditions, subject confirmation, and request correlation per profile. Do not simply parse XML and trust its contents.

Both protocols require accurate configuration and maintained libraries. Do not write custom parsers or disable checks to work around compatibility issues.

### 6.2. Federation assurance does not replace AAL

An RP may receive an assertion stating that the user was authenticated at a certain level or context. The RP should only trust that claim when:
- The IdP is in the trust configuration.
- The assertion is validated per protocol.
- The authentication context is mapped per agreement.
- The authentication time is sufficiently fresh.
- The issuer actually enforces the claimed property.
- The RP policy accepts that assurance level.

A valid signature chain only proves the assertion came from the corresponding issuer and was not altered; it does not by itself prove what strong method the issuer used if context claims are untrusted or mappings are unclear.

## 7. Translating risk into assurance requirements

Start from the action and the impact if it is abused. Do not start with a list of technologies and try to find places to use them.

Risk factors:
- Value of the asset or data.
- Sensitivity level and potential for harm.
- Reversibility of the action.
- Impact on other users or other tenants.
- Likelihood an attacker possesses stolen credentials.
- Phishing, malware, device theft, and insider threats.
- Time to detect and ability to recover.
- Legal or contractual obligations.
- Tolerance for service disruption.

### 7.1. Example matrix

| Action | Impact if compromised | Illustrative assurance requirement |
| --- | --- | --- |
| Read public content | Low | No identity required; rate limit per abuse policy |
| View personal data | Medium/high depending on data | Valid session, correct audience/scope, appropriate freshness |
| Update routine profile | Medium | Current authentication and CSRF protection if cookie-based |
| Change password | High | Reauthentication or step-up, post-change session/credential lifecycle handling |
| Add/remove MFA or passkey | High | Strong recent authentication, proof-of-possession or existing factor, notification |
| Change recovery email/phone | High | Step-up, verify new channel, alert old channel, and risk-based delay |
| Grant admin privileges | Very high | Phishing-resistant authentication, recent verification, approval, and audit |
| High-value funds transfer | Very high | Strong user verification, transaction binding, and independent authorization |
| Service-to-service write | High | Workload identity, key protection, narrow audience/scope, and rotation |
| Change trust configuration | Very high | Privileged step-up, dual control, and durable audit |

These are directional examples, not standard assurance levels applicable to every organization. Organizations must classify data/actions and map to specific frameworks, policies, and obligations.

### 7.2. An assurance matrix must have controlled exceptions

A policy may permit different authenticators if they satisfy the same required properties. For example, a passkey with user verification or a hardware security key may be alternative choices for a phishing-resistant action. SMS OTP may be acceptable in a lower-risk flow, but must not be silently used in place of a mandatory phishing-resistant method.

Explicitly record:
- Permitted authenticators.
- Prohibited authenticators.
- Fallbacks.
- Alternative evidence.
- Step-up conditions.
- Exception approvers.
- Exception duration and review date.

## 8. Evaluating passwords, OTPs, passkeys, and certificates

| Method | Primary evidence | Strong properties | Limitations to evaluate |
| --- | --- | --- | --- |
| Password | Knowledge secret checked by verifier | Easy to deploy, ubiquitous | Phishing, reuse, stuffing, offline guessing after verifier leak |
| SMS OTP | Code sent to phone number | Adds phone-channel possession in some threat models | SIM swap, SS7/interception, phishing, delivery dependency |
| TOTP | Code generated from shared secret and time | Independent of SMS delivery | Real-time phishing, seed theft, clock window and replay within window if uncontrolled |
| Push approval | User approves challenge on device | Good UX, can display context | MFA fatigue, prompt confusion, device compromise |
| FIDO/WebAuthn passkey | Public-key assertion bound to RP/origin | Phishing resistance, challenge-response, optional UV | Enrollment/recovery, synced vs device-bound, platform assurance |
| Hardware security key | Private key on authenticator | Proof of possession, phishing-resistant per protocol/config | Device loss, enrollment, and recovery |
| Client certificate | Private key proving client identity | Strong for machine/client authentication | Key protection, issuance, SAN mapping, revocation, and lifecycle |
| HMAC API key | Shared secret signing request | Can bind method/path/body/time/nonce | Secret distribution, replay without nonce, rotation, and attribution |

Do not assign an AAL solely from a method's name. Assurance depends on implementation, authenticator type, enrollment, verifier, channel, user verification, phishing/replay resistance, and the applied framework.

### 8.1. Is Password + OTP sufficient?

MFA can reduce risk when one factor is exposed, but does not by itself guarantee phishing resistance. An attacker can use a reverse-proxy phishing setup to relay both the password and OTP in real time. If an action requires phishing resistance, an authenticator and flow with that property—such as WebAuthn/FIDO with proper origin/RP ID per policy—are required.

### 8.2. Does a passkey automatically meet every requirement?

Passkeys can provide phishing-resistant public-key authentication, but you must verify:
- Is user verification required and verified?
- Does the credential belong to the correct RP ID?
- Is the challenge fresh and one-time?
- Is the public key/credential bound to the right principal?
- Is the credential synced or device-bound per policy?
- Is attestation necessary and how is it evaluated?
- Do recovery and account linking weaken trust?
- Does the subsequently issued session have appropriate expiry/revocation?

## 9. Phishing resistance and verifier binding

An assurance requirement may mandate phishing-resistant authentication. This is a property of the protocol and authenticator, not a UI checkbox.

Phishing-resistant authentication binds the proof to the legitimate verifier or relying party, making the credential difficult to replay on a spoofed origin. WebAuthn/FIDO achieves this binding through RP ID/origin and challenge signing per the protocol.

Testing:
- Credentials are not accepted at a spoofed origin.
- RP ID mismatches are rejected.
- Challenges are bound to the exact transaction and client.
- Assertions from one RP cannot be used for another RP.
- Redirects/callbacks do not break transaction correlation.
- Recovery does not allow an attacker to register a new authenticator via a weak flow.

Do not claim password + OTP is phishing-resistant merely because there are two factors. Do not use a UI domain warning as a substitute for verifier binding.

## 10. Replay resistance and freshness

Replay resistance ensures an old proof cannot be reused to create a new authentication or action. Freshness determines whether the evidence is recent enough relative to policy.

Mechanisms:
- Server-generated nonce/challenge.
- One-time tokens and atomic consumption.
- Timestamps with a validity window.
- Sequence numbers or counters when supported by the protocol.
- Token expiry and audience binding.
- Request signatures bound to method/path/body.
- Refresh token rotation and reuse detection.
- Transaction digests bound to action contents.

A challenge with a valid signature can still be replayed if the server does not track consumed state or check expiry. A token with an `exp` in the future may still fail freshness requirements for a sensitive action if the authentication time is too old.

### 10.1. Freshness is more than token expiry

Distinguish:
- Token validity: does the token have a valid signature/claims and is it unexpired?
- Authentication freshness: how recently did the user authenticate?
- Session freshness: how recently was the session created or re-verified?
- Transaction freshness: was the proof created for the exact current transaction?

Do not infer a new `auth_time` from a refreshed token if the refresh did not perform a new user authentication.

## 11. User verification, authenticator assurance, and device binding

User verification confirms the authenticator verified the user via its mechanism. Device binding ties a credential or key to a specific device/client. Policy must distinguish these two properties.

Examples:
- Passkey with UV: the authenticator performed user verification per protocol.
- Client certificate: proves the client holds the private key, but does not necessarily prove a human is operating it.
- Workload identity: authenticates a service/process, not a human user.
- Local biometric unlock: unlocks a key on the device; the server only knows the outcome if the flow produces trustworthy proof.
- Device attestation: may provide information about the device/key environment, but requires a trust model and privacy review.

Do not use a mere device fingerprint as proof-of-possession. Do not treat a known device as proof that the account holder is present.

## 12. Session assurance and authentication context

After login, a session can outlive the initial authentication event. Assurance requirements must specify which context the session inherits and when reauthentication is required.

Context information may include:
- Principal and issuer.
- Authentication method.
- Authenticator/factor category.
- Authentication time.
- User verification status.
- Phishing resistance property.
- Assurance profile/level.
- Client/device reference.
- Session creation time.
- Step-up time.
- Policy version.
- Federation issuer/context if applicable.

Do not trust context self-reported by the client. Context must be generated by the authentication service or received from a trusted issuer and verified.

### 12.1. Idle and absolute timeouts

Sessions should have idle timeouts and absolute lifetimes based on risk. A continuously active session should not persist indefinitely if policy requires reauthentication after a maximum interval.

For sensitive actions, the recent-authentication requirement may be shorter than the session lifetime. The session remains active but no longer has sufficient freshness for that action.

### 12.2. Reauthentication

Reauthentication verifies the user again before or during an action. Policy must define:
- When it is required.
- Which authenticators are permitted.
- Minimum assurance level.
- Freshness window.
- Whether transaction binding is required.
- Whether the result applies to a single action or multiple actions.
- When the context expires.

Do not treat the user unlocking their phone screen as remote reauthentication if the server does not receive evidence accepted by policy.

## 13. Step-up authentication

Step-up elevates assurance prior to an action carrying higher risk than the current context. It must be triggered by policy and bound to the right principal/action.

Example:
1. A user logs in with password and TOTP to view routine data.
2. The user requests to add a passkey or change a recovery email.
3. Policy identifies that the action requires phishing-resistant recent authentication.
4. The server creates a challenge bound to the account, action, and transaction.
5. The user completes the passkey or an accepted authenticator.
6. The server verifies the assertion and updates the context.
7. The action is independently authorized and audited.

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as Application
    participant P as Policy Engine
    participant I as Authenticator
    U->>A: Request sensitive action
    A->>P: Evaluate current context and action
    P-->>A: Step-up required
    A->>I: Start fresh challenge
    I->>U: Verify user
    U->>I: Complete verification
    I-->>A: Signed assertion
    A->>P: Evaluate verified evidence
    P-->>A: Permit or deny
    A-->>U: Action result
~~~

### 13.1. Step-up is not authorization

Stronger authentication does not automatically grant permission. After step-up, the server must still check ownership, tenant, role, scope, transaction limits, and business rules. An admin who just reauthenticated is still not permitted to modify resources outside their scope.

### 13.2. Preventing step-up downgrade

If policy requires a passkey or hardware key, do not automatically fall back to SMS/email when the authenticator times out. Fallbacks must be predefined, carry equivalent assurance, or require separate recovery/approval.

## 14. Transaction binding for sensitive actions

For payments, funds transfers, payee changes, privilege grants, or recovery method changes, merely verifying the user recently may not suffice. The proof should bind to the transaction contents.

Transaction binding may include:
- Transaction ID.
- Amount and currency.
- Recipient/destination.
- Resource and action.
- Policy version.
- Nonce/challenge.
- Expiry.
- Principal/client context.

The server builds a canonical digest of the transaction contents and requires the authenticator to sign the challenge or transaction digest per the designed protocol. Upon receiving the proof, the server compares the digest against the pending transaction and consumes the challenge atomically.

Do not let the client decide what content was signed. Do not allow amount or destination changes after user confirmation without requiring fresh confirmation.

## 15. Federation assurance and claim mapping

When receiving an assertion from an IdP, the RP must map the authentication context to internal policy. Not every claim string corresponds to the same assurance level.

Manage:
- List of trusted issuers.
- Metadata and signing key rotation.
- Audience and recipient.
- Authentication context/class.
- Authentication time.
- MFA/UV claim semantics.
- LoA/AAL mapping per agreement.
- Assertion expiry and replay state.
- User/subject identifier.
- Attribute release policy.
- Logout/revocation semantics.

### 15.1. Do not trust unsubstantiated claims

If an IdP sends the claim `mfa=true`, the RP needs to know:
- How is MFA defined at the IdP?
- Are the factors independent?
- Is there phishing resistance?
- Is there user verification?
- Does the claim reflect the current auth event or account state?
- Has the issuer been assessed and governed by agreement?

Without a trustworthy mapping, do not elevate assurance solely from a claim name.

### 15.2. Authentication time and max_age

OIDC can use `auth_time` and `max_age` to verify the most recent authentication. The RP must validate the token and claims per protocol. Token refresh does not necessarily create a new authentication event; do not artificially update `auth_time` to bypass freshness requirements.

## 16. Workload and service-to-service assurance

Not every principal is human. Workload identities require assurance suited to the service-to-service threat model.

Requirements may include:
- Securely managed private keys or workload credentials.
- Mutual TLS or signed tokens per profile.
- Narrow issuer/audience.
- Short-lived credentials.
- Rotation and revocation.
- Request binding or proof-of-possession.
- Workload identity attestation if needed.
- Least privilege per service/action.
- Auditing and workload ownership.

Do not require human MFA for a service account in the conventional sense. Instead, verify workload provenance, key protection, runtime identity, issuance, and permissions. Do not use long-lived static API keys when short-lived workload credentials can be used.

## 17. Recovery and assurance continuity

Recovery can weaken assurance if an attacker uses an easily compromised channel to replace an authenticator. Processes must maintain appropriate confidence after a user loses a device or factor.

Define:
- Alternative evidence when an authenticator is lost.
- Whether identity re-proofing is required.
- Recovery delays for high-risk actions.
- Notifications to verified channels.
- Revocation of old authenticators and related sessions.
- Post-recovery step-up.
- Restriction window for certain actions after recovery.
- Support-assisted recovery and dual control.
- Auditing, disputes, and rollback.

Do not treat an email reset link as equivalent to a phishing-resistant passkey. Do not allow a weaker recovery channel to silently restore the authority of a strong authenticator.

### 17.1. Recovery events can reduce trust

After recovery, policy may:
- Revoke all sessions.
- Require re-login.
- Restrict recovery/financial changes for a cooling-off period.
- Require enrolling a new authenticator.
- Send notifications and open a dispute window.
- Require additional step-up.

Measures must be risk-based and avoid creating unnecessary barriers for legitimate users.

## 18. Assurance requirements as policy

Requirements should be represented as evaluable data, not only described in documentation.

An illustrative policy:

~~~yaml
policy_id: sensitive-recovery-change
subject:
  type: human
action:
  name: change_recovery_contact
  resource: account.security_settings
minimum_assurance:
  authentication_profile: phishing_resistant
  user_verification: required
  max_authentication_age_seconds: 300
  replay_resistance: required
  transaction_binding: required
allowed_authenticators:
  - webauthn_passkey
  - hardware_security_key
federation:
  trusted_issuers:
    - approved-enterprise-idp
  minimum_context: approved_recent_authentication
session:
  must_be_active: true
  revoke_on_completion: according_to_policy
fallback:
  mode: recovery_workflow
  silent_downgrade: false
audit:
  required: true
  include_secret_material: false
~~~

This is a conceptual example, not a standard schema. Field names, enums, and representation must match the actual policy engine.

### 18.1. Policy evaluation input

The PDP may receive:
- Subject/principal and tenant.
- Action/resource.
- Current authentication context.
- Credential type and assurance attributes.
- Authentication time.
- Session status.
- Risk signals.
- Federation issuer/context.
- Device/workload posture.
- Policy version.

The PDP must return a reasoned outcome:
- Permit.
- Deny.
- Step-up required.
- Reauthentication required.
- Recovery required.
- Indeterminate/dependency unavailable.

Indeterminate is not permit. The client must not send an assurance level and expect the server to trust that value.

### 18.2. Policy versioning

When assurance requirements change, versioning and a migration plan are needed. Sessions created under an old policy may require reauthentication or be accepted during a transition period. Record the policy version that made the decision for investigations.

## 19. Assurance failure and downgrade handling

A request may fail requirements because:
- The authenticator is not permitted.
- User verification is missing.
- Authentication is too old.
- Challenge expired or was replayed.
- Untrusted issuer.
- Insufficient federation context.
- Key is revoked.
- Session has expired.
- Device/workload evidence is stale.
- Policy engine cannot reach a decision.

The system must distinguish:
- **Deny:** evidence was evaluated and failed.
- **Step-up:** can be satisfied by a stronger authenticator.
- **Reauthentication:** context is stale or insufficiently fresh.
- **Recovery:** authenticator is no longer usable.
- **Indeterminate:** required dependencies or evidence are unavailable.

Do not automatically lower assurance to improve conversion. If a fallback exists, specify conditions, action scope, approvers, and time limits. For critical actions, deny until fresh evidence is available.

## 20. Logging, auditing, and privacy of assurance

Auditing must prove policy enforcement without storing secrets.

May record:
- Principal reference.
- Action/resource category.
- Authentication method category.
- Evaluated assurance profile/level.
- User verification/phishing resistance flags per trusted evidence.
- Authentication time and freshness result.
- Issuer reference.
- Policy ID/version.
- Decision: permit/deny/step-up/indeterminate.
- Reason code.
- Correlation/transaction reference.
- Timestamp and actor.

Do not record:
- Passwords, OTPs, recovery codes.
- Private keys or raw tokens.
- Biometric templates/images.
- Full WebAuthn assertions unless required.
- Session cookies or reset links.

Assurance claims can be sensitive data because they describe account security posture. Restrict visibility, retention, and linkability. Do not use user or session identifiers as metric labels.

## 21. Testing assurance requirements

| Test case | Expected result |
| --- | --- |
| Public action requiring no identity | Login not forced outside policy |
| Read personal data with valid session | Permit if audience, scope, and authorization match |
| Expired session | Reauthenticate |
| Authentication past max age | Step-up/reauth per action |
| Password-only for phishing-resistant action | Deny or require appropriate authenticator |
| Password + OTP subjected to phishing relay | Do not claim phishing-resistant requirement met |
| Passkey with wrong RP ID/origin | Reject assertion |
| Passkey missing UV when policy requires it | Reject |
| Already used challenge | Reject replay |
| Expired challenge | Reject |
| Modified transaction body | Digest/binding mismatch |
| Revoked credential | Reject |
| Device key for wrong principal | Reject |
| Expired/revoked certificate | Reject |
| Wrong issuer/audience | Reject |
| OIDC nonce/state mismatch | Reject callback |
| Unmapped federation context | Do not elevate assurance |
| Token refresh without new login | Do not artificially refresh authentication time |
| Recovery via weak channel | Do not silently restore high assurance |
| Recovery completed | Revoke/limit sessions and notify per policy |
| PDP indeterminate | Do not default to permit |
| Missing risk signal | Do not treat as low risk |
| Clock skew | Freshness/expiry handled per defined tolerance |
| Workload key rotation | Old/new key overlap per policy |
| Policy version changed | Old sessions/context handled per migration |
| Audit inspection | Decision evidence present, no secrets |
| Client self-asserts high AAL | Server ignores untrusted claim |
| Successful step-up | New context bound to exact action and transaction |

### 21.1. Testing by assurance dimension

Separate tests:
- IAL: proofing sources, evidence validation, identity binding, re-proofing, and corrections.
- AAL: authenticators, factor independence, user verification, phishing/replay resistance, freshness, and lifecycle.
- FAL: issuers, signatures, audiences, recipients, assertion expiry, correlation, and replay.

Do not use a single login pass/fail test to conclude all three dimensions are satisfied.

### 21.2. Negative and downgrade testing

Intentionally supply missing, stale, wrong-issuer, wrong-audience, wrong-RP-ID evidence, replayed tokens, or disallowed factors. Verify the server returns the expected outcome with no side effects. Also test dependency timeouts to ensure unknown never becomes permit.

### 21.3. UX and accessibility testing

Assurance policies must provide completion paths for legitimate users:
- Authenticator unavailable.
- Lost security key.
- New device.
- Users needing assistive technologies.
- Network/provider outages.
- Account recovery.

Measure completion rate, false denials, recovery time, and support burden. Accessibility does not mean silently lowering security requirements; select appropriate authenticators/fallbacks and review them.

## 22. Example: assurance requirements for funds transfer

A financial application lets users view balances after logging in. Transferring funds to a new recipient has higher impact and requires fresh, phishing-resistant assurance with transaction binding.

Flow:
1. User logs in and receives a session with server-stored context.
2. User initiates a transfer order.
3. Policy engine classifies the new recipient and amount exceeding threshold.
4. Policy requires a phishing-resistant authenticator, user verification, and authentication freshness.
5. Server generates a challenge bound to principal, transaction ID, amount, currency, and recipient.
6. User verifies using an accepted passkey/security key.
7. Server validates assertion, challenge, RP ID/origin, UV, credential status, and transaction digest.
8. Authorization checks balance, ownership, limits, sanctions/fraud policy, and permissions.
9. Transaction is committed idempotently.
10. Audit records assurance profile, policy version, decision, and transaction reference.
11. Notification is sent per policy.

~~~mermaid
flowchart TD
    A[User requests transfer] --> B[Classify action and risk]
    B --> C{Assurance already sufficient and fresh?}
    C -- No --> D[Require step-up]
    D --> E[Phishing-resistant authenticator + UV]
    E --> F[Verify challenge and transaction binding]
    C -- Yes --> G[Check current context]
    F --> H{Evidence valid?}
    G --> H
    H -- No --> X[Deny or recover]
    H -- Yes --> I[Authorization and business controls]
    I --> J{Permit?}
    J -- No --> X
    J -- Yes --> K[Commit transaction and audit]
~~~

A valid passkey assertion does not by itself authorize a funds transfer. It only provides authentication evidence; authorization and business controls must still be enforced.

## 23. Review checklist

| Question | Sign of good design |
| --- | --- |
| Are assurance dimensions defined? | IAL, AAL, FAL separated |
| Are framework/version specified? | Standard/profile and owner identified |
| Is risk tied to actions? | Impact matrix and specific requirements |
| Is factor independence evaluated? | Not just counting prompts |
| Is phishing resistance verified? | Verifier/RP binding and appropriate authenticator |
| Is replay resistance sufficient? | One-time challenge, expiry, and atomic consumption |
| Is user verification distinguished? | UV distinct from UP and biometric disclosure |
| Is authenticator lifecycle managed? | Enrollment, rotation, revocation, and recovery |
| Does session have a freshness policy? | Idle/absolute timeouts and max auth age |
| Does step-up have action binding? | New context bound to principal/action/transaction |
| Are federation issuers trusted? | Signature, issuer, audience, and context mapping |
| Does recovery avoid downgrade? | Proofing, delay, notification, and audit |
| Do workload identities have their own profile? | Keys, issuer, audience, scope, and rotation |
| Does policy have clear outcomes? | Permit/deny/step-up/recovery/indeterminate |
| Does unknown become permit? | No |
| Does audit have sufficient evidence? | Policy version, method, result, and reason |
| Is privacy protected? | No secret/biometric logging and clear retention |
| Are there negative tests? | Replay, stale, wrong issuer, wrong RP, and revoked keys |
| Are UX/accessibility measured? | False denials, completion, and recovery time |

### Self-check scenarios

**Scenario 1:** A user completed high-assurance identity proofing. Can all subsequent logins automatically be considered high authentication assurance?

**Answer:** No. IAL describes the confidence of identity proofing; AAL describes the authentication event. The current authenticator and session must be evaluated.

**Scenario 2:** Login requires password and OTP. Can it automatically be claimed as phishing-resistant?

**Answer:** No. OTP can be relayed in real-time phishing. If an action requires phishing resistance, an authenticator/protocol with appropriate verifier binding is needed.

**Scenario 3:** An RP receives an ID Token with a valid signature and claim `mfa=true`. Is that enough to accept high assurance?

**Answer:** Not yet. The issuer must be trusted, audience/expiry/nonce validated, and MFA claim semantics understood per agreement. A signature does not by itself verify how the IdP performed MFA.

**Scenario 4:** An access token is successfully refreshed. Should authentication time be updated to the refresh timestamp?

**Answer:** Not automatically. A refresh token exchange is not necessarily a new user authentication. Keep `auth_time` reflecting the actual authentication event.

**Scenario 5:** A valid passkey assertion is submitted for a funds transfer. Can authorization be skipped?

**Answer:** No. The assertion proves the credential signed the challenge per protocol. The server still checks permissions, ownership, balance, limits, and transaction policy.

**Scenario 6:** An MFA provider times out during step-up. Can SMS fallback be used even though policy requires phishing resistance?

**Answer:** Not silently. Only use a policy-approved fallback with equivalent properties; otherwise, deny temporarily or run controlled recovery.

**Scenario 7:** Account recovery completes via an email link. Is the prior high assurance automatically preserved?

**Answer:** No. Recovery is a trust transition. Evaluate proofing, revoke old authenticators/sessions, and re-establish assurance per policy.

**Scenario 8:** A service account signs a JWT with a private key. Should human AAL be assigned to the workload?

**Answer:** No. Use a dedicated workload identity assurance profile evaluating key protection, issuer, audience, scope, rotation, and runtime binding.

## 24. Key takeaways

**Assurance requirements translate an action's risk level into enforceable and testable authentication evidence requirements.** Separate IAL for identity proofing, AAL for authentication, and FAL for federation. Do not sum dimensions into a single score, and do not infer assurance merely from factor counts, product names, or client-asserted claims.

A policy must specify permitted authenticators, phishing/replay resistance, user verification, freshness, session lifetime, step-up, transaction binding, federation trust, recovery, and behavior when evidence is missing. Strong authentication does not replace authorization; a valid passkey does not by itself permit a transaction. Record policy version and decision evidence without storing secrets. Test positive, negative, downgrade, replay, outage, recovery, and accessibility scenarios to ensure assurance is maintained across the entire account lifecycle.
